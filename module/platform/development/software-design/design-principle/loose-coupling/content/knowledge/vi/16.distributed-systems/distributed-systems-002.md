# Nhận diện dịch vụ phải luôn sẵn sàng đồng thời

**Chương:** Hệ thống phân tán  
**Phạm vi:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

Một dịch vụ có thể được triển khai, mở rộng và phát hành độc lập nhưng vẫn phụ thuộc chặt vào các dịch vụ khác trong lúc xử lý request. Nếu API của Ordering phải gọi đồng bộ Identity, Inventory, Pricing và Payment trước khi trả kết quả, một dịch vụ trong chuỗi không sẵn sàng có thể làm thao tác đặt hàng thất bại. Các dịch vụ khi đó phải cùng sẵn sàng trong một khoảng thời gian để một chức năng hoàn tất.

Đây là **liên kết về tính sẵn sàng** (*availability coupling*). Nó thường xuất hiện khi một request đồng bộ đi qua nhiều ranh giới mạng, khi một service fan-out tới nhiều dependency, hoặc khi một bước tùy chọn bị đưa vào đường xử lý bắt buộc. Số lượng service độc lập tăng lên không tự động làm hệ thống bền vững hơn; mỗi dependency bắt buộc có thể làm giảm xác suất thành công của luồng và mở rộng phạm vi ảnh hưởng khi có sự cố.

Để giảm mức phụ thuộc về tính sẵn sàng, cần xác định dependency nào thực sự bắt buộc cho từng thao tác, dependency nào chỉ phục vụ trải nghiệm bổ sung, và những nơi có thể dùng dữ liệu cục bộ hoặc xử lý bất đồng bộ. Không phải mọi lời gọi đồng bộ đều sai: các quyết định cần dữ liệu mới hoặc tính nhất quán mạnh có thể phải chờ. Mục tiêu là làm rõ sự đánh đổi, giới hạn phạm vi lỗi và không buộc mọi chức năng phải phụ thuộc vào toàn bộ hệ thống.

## 1. Liên kết về tính sẵn sàng là gì?

Một service có availability coupling với dependency khi khả năng hoàn thành một thao tác của nó phụ thuộc vào việc dependency đó có thể phản hồi đúng hạn và đáp ứng hợp đồng hay không.

Ví dụ, trang chi tiết sản phẩm có thể gọi:

- Catalog để lấy tên và mô tả;
- Pricing để lấy giá hiện tại;
- Recommendation để lấy sản phẩm gợi ý;
- Review để lấy đánh giá;
- Promotion để lấy khuyến mại đang áp dụng.

Nếu API chỉ trả trang khi cả năm dịch vụ phản hồi thành công, các dịch vụ này đều nằm trên đường xử lý bắt buộc. Recommendation hoặc Review có thể chỉ làm nội dung phong phú hơn, nhưng cách thiết kế hiện tại khiến chúng có quyền ngăn toàn bộ trang hiển thị.

Availability coupling có thể tồn tại dù:

- các service có repository và pipeline triển khai riêng;
- mỗi service có autoscaling và health check riêng;
- các nhóm sở hữu service độc lập;
- giao tiếp dùng API có version, hoặc publish/consume message broker đồng bộ ngay trong đường xử lý bắt buộc.

Điều quyết định là dependency trong thời gian chạy. Nếu service A không thể hoàn thành thao tác khi service B không sẵn sàng, A và B bị liên kết về availability đối với thao tác đó.

### 1.1. Phân biệt với phụ thuộc triển khai

Hai service có thể phát hành độc lập nhưng vẫn phải cùng hoạt động để phục vụ một request. Ngược lại, hai module trong cùng một tiến trình có thể được triển khai cùng nhau nhưng không cần phụ thuộc vào nhau trong từng thao tác.

| Loại phụ thuộc | Câu hỏi chính | Ví dụ |
|---|---|---|
| Phụ thuộc mã nguồn | Module nào import hoặc gọi module nào? | Application import một SDK cụ thể |
| Phụ thuộc triển khai | Thành phần có phải phát hành hoặc khởi động cùng nhau không? | Hai service cần một đợt release đồng bộ |
| Phụ thuộc thời gian | Thành phần nào phải được khởi tạo hoặc gọi trước? | Cache phải chờ database nạp dữ liệu |
| Phụ thuộc availability | Một thao tác có thất bại nếu dependency không sẵn sàng không? | Trang sản phẩm không hiển thị vì Recommendation timeout |

Các loại phụ thuộc có thể cùng tồn tại. Một API call đồng bộ tới service khác thường tạo cả phụ thuộc thời gian lẫn availability, nhưng không nhất thiết buộc hai service phải triển khai cùng nhau.

## 2. Nhận diện các dependency nằm trên đường xử lý bắt buộc

Điểm quan trọng là phân tích theo **thao tác nghiệp vụ**, không chỉ theo service. Một service có thể có một endpoint cần dependency X, trong khi endpoint khác vẫn hoạt động khi X lỗi.

### 2.1. Chuỗi gọi đồng bộ

```mermaid
flowchart LR
    CLIENT["Client"] --> API["Product API"]
    API --> CAT["Catalog"]
    CAT --> PRICE["Pricing"]
    PRICE --> PROMO["Promotion"]
    PROMO --> API
    API --> CLIENT
```

Trong chuỗi này, Product API chỉ trả kết quả sau khi các lời gọi bắt buộc hoàn tất. Nếu Promotion không phản hồi trong timeout, API có thể thất bại dù Catalog và Pricing vẫn hoạt động.

Chuỗi càng dài, càng có nhiều điểm mà lỗi hoặc độ trễ có thể làm request không hoàn tất. Một service phụ thuộc gián tiếp cũng nằm trên đường xử lý: Product API gọi Pricing, Pricing gọi Promotion; Product API có availability coupling với Promotion dù không gọi nó trực tiếp.

### 2.2. Fan-out tới nhiều dependency

Một service có thể gọi nhiều dependency song song:

```mermaid
flowchart TD
    CLIENT["Client"] --> API["Dashboard API"]
    API --> ACCOUNT["Account"]
    API --> BILLING["Billing"]
    API --> USAGE["Usage"]
    API --> ALERT["Alert history"]
    ACCOUNT --> API
    BILLING --> API
    USAGE --> API
    ALERT --> API
    API --> CLIENT
```

Gọi song song có thể giảm thời gian chờ so với gọi tuần tự, nhưng nếu mọi kết quả đều bắt buộc thì tất cả dependency vẫn phải sẵn sàng. Một nhánh lỗi vẫn có thể làm cả dashboard thất bại.

### 2.3. Dependency ẩn qua hạ tầng dùng chung

Availability coupling không chỉ đến từ HTTP hoặc RPC. Một thao tác cũng có thể phụ thuộc vào broker nếu phải publish hoặc nhận xác nhận message trước khi hoàn tất. Ngoài ra, các thành phần có thể cùng phụ thuộc vào:

- một database hoặc database cluster;
- một message broker;
- một DNS resolver, identity provider hoặc secrets service;
- một cache trung tâm;
- một vùng mạng, gateway hoặc cloud region;
- một dịch vụ cấp chứng thư hoặc cấu hình.

Nếu database chung ngừng hoạt động, nhiều service độc lập về triển khai có thể cùng mất khả năng xử lý. Khi lập dependency graph, cần ghi nhận cả service-level dependency lẫn hạ tầng chung và failure domain.

## 3. Định lượng ảnh hưởng của nhiều dependency bắt buộc

Khi một thao tác chỉ thành công nếu tất cả dependency bắt buộc đều sẵn sàng, xác suất thành công của thao tác thường thấp hơn xác suất sẵn sàng của từng dependency riêng lẻ.

Nếu các dependency độc lập và thao tác cần tất cả chúng, availability của chuỗi có thể ước lượng bằng tích availability:

\[
A_{chain}=\prod_{i=1}^{n} A_i
\]

Giả sử một API cần đồng thời ba service, mỗi service có availability 99,9%:

\[
0.999\times0.999\times0.999=0.997002999
\]

<text color="secondary" size="sm">Availability ước tính của phần dependency trong chuỗi:</text>

<title size="2xl" color="default" tabularNums>99,70%</title>

Một chuỗi ba dependency có availability riêng lẻ 99,9% chỉ đạt khoảng 99,70% theo giả định độc lập và yêu cầu tất cả cùng sẵn sàng. Đây là phép tính minh họa cho phần dependency; availability thực tế của API còn phụ thuộc chính API, mạng, timeout, retry, tải và các failure domain chung.

### 3.1. Giả định độc lập có giới hạn

Công thức tích chỉ là mô hình đơn giản khi các sự cố độc lập. Trong thực tế, nhiều service có thể cùng chịu một lỗi vùng, một lỗi DNS, một thay đổi cấu hình hoặc một sự cố nhà cung cấp cloud. Khi đó, sự cố có tương quan và phép nhân độc lập có thể đánh giá sai rủi ro.

Availability cũng không chỉ là uptime của tiến trình. Một service có thể báo healthy nhưng phản hồi chậm hơn timeout của caller, trả dữ liệu không hợp lệ hoặc từ chối một phần request. Với một thao tác, cần xét ít nhất:

- khả năng phản hồi trong deadline;
- kết quả đúng theo hợp đồng;
- dependency có đủ capacity khi tải tăng;
- lỗi có được phân loại và phục hồi đúng cách.

### 3.2. Độ trễ tích lũy

Trong chuỗi tuần tự, thời gian chờ có thể gần bằng tổng thời gian các dependency cộng thời gian xử lý nội bộ:

\[
T_{request}\approx T_{local}+\sum_{i=1}^{n}T_i
\]

Gọi song song có thể giảm thời gian chờ gần với dependency chậm nhất, nhưng vẫn chịu deadline và yêu cầu tất cả nhánh hoàn tất nếu mọi nhánh đều bắt buộc. Khi retry, tổng thời gian có thể tăng thêm và làm cạn thread, connection hoặc request slot của caller.

### 3.3. Đọc SLO theo từng thao tác

Availability của một service ở cấp tổng thể có thể che giấu sự khác biệt giữa endpoint. Hãy đo và đặt SLO theo hành vi mà người dùng cần:

- tỷ lệ checkout hoàn tất;
- tỷ lệ xem chi tiết sản phẩm có giá hợp lệ;
- tỷ lệ tìm kiếm trả kết quả trong deadline;
- tỷ lệ gửi thông báo được tiếp nhận;
- độ trễ xử lý sự kiện của consumer.

Không nên cộng hoặc nhân các phần trăm SLO một cách máy móc khi chưa xác định cùng khoảng thời gian đo, định nghĩa thành công, mức tải và mối tương quan lỗi.

## 4. Phân loại dependency theo mức độ bắt buộc

Không phải dependency nào cũng cần được chờ trước khi trả kết quả. Phân loại theo từng use case giúp xác định nơi có thể giảm liên kết.

| Nhóm | Ý nghĩa | Cách xử lý khi dependency lỗi | Ví dụ |
|---|---|---|---|
| Bắt buộc cho tính đúng đắn | Không thể trả kết quả hợp lệ nếu thiếu dependency | Từ chối hoặc báo tạm thời không khả dụng | Xác thực quyền trước khi đọc dữ liệu riêng tư |
| Bắt buộc theo điều kiện | Chỉ cần trong một nhánh nghiệp vụ | Chỉ chờ khi điều kiện đó được chọn | Payment chỉ cần khi khách chọn thanh toán trực tuyến |
| Tùy chọn cho trải nghiệm | Thiếu nó vẫn có thể trả kết quả cốt lõi | Dùng cache/fallback hoặc bỏ phần bổ sung | Recommendation, avatar, review summary |
| Có thể xử lý sau | Tác vụ không cần hoàn tất trong request hiện tại | Ghi nhận công việc và xử lý bất đồng bộ | Email xác nhận, analytics, lập chỉ mục tìm kiếm |
| Có thể dùng dữ liệu cục bộ | Có thể chấp nhận dữ liệu trễ trong giới hạn | Đọc read model hoặc cache có chính sách freshness | Dashboard, danh mục, cấu hình công khai |

Một dependency có thể thuộc nhóm khác nhau ở hai use case. Pricing có thể là bắt buộc khi xác nhận đơn hàng, nhưng với trang sản phẩm có thể hiển thị giá gần nhất đã cache kèm thời điểm cập nhật nếu nghiệp vụ cho phép.

### 4.1. Tránh biến dependency tùy chọn thành dependency bắt buộc

Nếu trang sản phẩm chỉ cần Catalog và Pricing để hiển thị thông tin chính, việc gọi Recommendation đồng bộ trước khi trả response đã mở rộng failure domain không cần thiết. Có thể tải gợi ý riêng, hoặc trả trang trước rồi bổ sung gợi ý bằng request độc lập.

Không nên gắn mọi tiện ích vào cùng một transaction hoặc cùng một request chỉ vì thuận tiện khi triển khai. Hãy xác định phần nào làm thay đổi tính đúng đắn của kết quả và phần nào chỉ cải thiện trải nghiệm.

## 5. Cách phát hiện availability coupling trong hệ thống hiện có

Không chỉ dựa vào sơ đồ kiến trúc hoặc tài liệu. Cần kết hợp call graph, telemetry và thử nghiệm lỗi.

### 5.1. Đọc call graph và đường đi của request

Với từng thao tác quan trọng, ghi lại:

- service nhận request đầu tiên;
- các lời gọi đồng bộ trực tiếp và gián tiếp;
- dependency nào phải phản hồi để caller trả thành công;
- timeout, retry và deadline ở từng bước;
- dependency nào chỉ phục vụ dữ liệu bổ sung;
- hạ tầng dùng chung giữa các dependency.

Một bảng đơn giản có thể làm rõ phạm vi:

| Use case | Dependency | Kiểu giao tiếp | Bắt buộc? | Hành vi khi lỗi |
|---|---|---|---|---|
| Xem sản phẩm | Catalog | HTTP đồng bộ | Có | Không hiển thị trang nếu không có sản phẩm |
| Xem sản phẩm | Pricing | HTTP đồng bộ | Theo chính sách giá | Giá cache hoặc thông báo chưa có giá nếu được phép |
| Xem sản phẩm | Recommendation | HTTP đồng bộ hiện tại | Không | Bỏ phần gợi ý hoặc dùng cache |
| Checkout | Inventory | RPC đồng bộ/đặt chỗ | Có | Không xác nhận đơn khi chưa giữ chỗ hợp lệ |
| Checkout | Payment | RPC đồng bộ/ủy quyền | Có ở phương thức trực tuyến | Giữ trạng thái pending hoặc báo lỗi theo kết quả xác định |
| Đặt hàng | Email | Event bất đồng bộ | Không | Retry qua worker, không chặn kết quả đặt hàng |

### 5.2. Dùng distributed tracing

Trace cho thấy request đi qua service nào, mất bao lâu ở mỗi span và lỗi bắt đầu từ đâu. Tìm những trace có:

- nhiều span RPC tuần tự;
- một span dependency chiếm phần lớn latency;
- retry lặp lại trong cùng request;
- một nhánh tùy chọn kéo dài toàn bộ response;
- lỗi từ một dependency làm nhiều endpoint cùng thất bại.

Trace cần có tên operation và mã correlation phù hợp. Tránh ghi payload nhạy cảm hoặc thông tin xác thực vào span.

### 5.3. Đối chiếu log, metric và incident

Khi một dependency lỗi, xem endpoint nào bị ảnh hưởng, tỷ lệ lỗi thay đổi ra sao và thời gian phục hồi có phụ thuộc vào dependency đó không. Một dependency có thể có uptime tốt nhưng latency tail cao; điều này vẫn tạo availability coupling nếu caller dùng timeout ngắn.

### 5.4. Thử nghiệm lỗi có kiểm soát

Trong môi trường kiểm thử hoặc staging, có thể mô phỏng dependency timeout, từ chối kết nối, trả dữ liệu sai hoặc quá tải. Quan sát xem chức năng nào dừng theo. Thử nghiệm phải có phạm vi, giới hạn tải và kế hoạch dừng rõ ràng; không gây lỗi chủ động trên production nếu chưa có quy trình và phê duyệt phù hợp.

## 6. Giảm dependency bắt buộc bằng xử lý bất đồng bộ

Nếu một tác vụ không cần hoàn tất trước khi trả response, có thể tách nó khỏi request đồng bộ. Event hoặc queue cho phép producer ghi nhận sự kiện và consumer xử lý sau.

Ví dụ, sau khi đơn hàng được xác nhận, Ordering cần bảo đảm sự kiện `OrderConfirmed` được ghi nhận cùng thay đổi đơn hàng. Việc gửi email có thể do Notification consumer xử lý sau:

```mermaid
flowchart TD
    CLIENT["Client"] --> API["Ordering API"]
    API --> ORDER["Lưu đơn hàng"]
    ORDER --> OUTBOX["Ghi outbox trong transaction"]
    API --> RESP["Trả kết quả đặt hàng"]
    OUTBOX --> PUBLISHER["Outbox publisher"]
    PUBLISHER --> BROKER["Event broker"]
    BROKER --> NOTIFY["Notification consumer"]
    NOTIFY --> EMAIL["Email provider"]
```

Nếu Email provider không sẵn sàng, worker có thể retry theo chính sách; API Ordering vẫn trả kết quả đơn hàng đã được xác nhận nếu các điều kiện cốt lõi đã thỏa.

Transactional outbox giúp ghi sự kiện trong cùng transaction với thay đổi nghiệp vụ để tránh khoảng hở giữa commit và publish. Publisher có thể gửi lặp khi không chắc broker đã nhận, vì vậy consumer vẫn cần idempotency. Queue cũng cần giới hạn, retention, dead-letter handling và giám sát lag.

### 6.1. Bất đồng bộ không loại bỏ mọi phụ thuộc

Khi chuyển sang event, consumer vẫn phụ thuộc vào broker để nhận message và vào publisher để duy trì hợp đồng. Hệ thống còn phải xử lý độ trễ, giao nhận lặp, thứ tự và dữ liệu cuối cùng nhất quán.

Nếu người dùng cần biết ngay một thao tác đã được thanh toán hay chưa, không thể chỉ phát event rồi tuyên bố thành công khi chưa có kết quả phù hợp. Có thể trả trạng thái `PENDING` và cung cấp API tra cứu hoặc callback sau, nhưng đó là thay đổi hợp đồng và trải nghiệm cần được thiết kế rõ.

## 7. Giảm dependency đồng bộ bằng dữ liệu cục bộ

Một service đôi khi gọi service khác chỉ để đọc dữ liệu mà nó cần thường xuyên. Nếu dữ liệu có thể chấp nhận độ trễ, consumer có thể duy trì read model hoặc cache riêng.

Ví dụ, Dashboard không nhất thiết gọi Billing, Usage và Alert History mỗi khi người dùng mở trang. Các consumer có thể cập nhật projection riêng từ event và Dashboard đọc dữ liệu cục bộ.

```mermaid
flowchart LR
    BILLING["Billing"] -->|"InvoicePaid"| BROKER["Event broker"]
    USAGE["Usage"] -->|"UsageRecorded"| BROKER
    ALERT["Alert service"] -->|"AlertRaised"| BROKER
    BROKER --> PROJECTOR["Dashboard projector"]
    PROJECTOR --> READ["Dashboard read model"]
    API["Dashboard API"] --> READ
    API --> CLIENT["Client"]
```

Dashboard không cần mọi service nguồn sẵn sàng tại thời điểm đọc. Đổi lại, dữ liệu có thể trễ và read model phải được đồng bộ, đối soát và phục hồi khi consumer bị gián đoạn.

### 7.1. Đặt giới hạn freshness

Cache hoặc read model cần công bố:

- dữ liệu được cập nhật theo cơ chế nào;
- độ trễ tối đa có thể chấp nhận;
- thời điểm cập nhật gần nhất;
- hành vi khi dữ liệu quá cũ;
- cách phát hiện và sửa sai lệch.

Với số dư tài khoản, quyền truy cập hoặc trạng thái thanh toán dùng để quyết định giao dịch, dữ liệu cũ có thể gây hậu quả nghiêm trọng. Không nên dùng cache stale nếu nghiệp vụ yêu cầu kiểm tra trạng thái hiện tại.

### 7.2. Tránh tạo read model không có chủ sở hữu

Consumer sở hữu cấu trúc read model của mình và chịu trách nhiệm cập nhật, replay, versioning và đối soát. Publisher sở hữu event contract. Không để consumer đọc trực tiếp bảng nội bộ của publisher chỉ để tránh một API call, vì khi đó phụ thuộc cấu trúc và quyền sở hữu dữ liệu vẫn còn.

## 8. Graceful degradation và fallback

Khi dependency tùy chọn không sẵn sàng, service có thể tiếp tục phục vụ phần cốt lõi với trải nghiệm suy giảm có kiểm soát.

Ví dụ trang sản phẩm có thể:

- hiển thị thông tin Catalog và giá đã được xác nhận;
- bỏ khu vực Recommendation nếu service gợi ý lỗi;
- dùng review summary cache kèm thời điểm cập nhật;
- hiển thị rõ khi giá hiện tại chưa thể xác minh thay vì dùng một giá mặc định gây hiểu nhầm.

Ví dụ Python rút gọn:

```python
import asyncio


async def product_page(product_id, catalog, pricing, recommendations, rec_cache):
    product = await asyncio.wait_for(
        catalog.get_product(product_id),
        timeout=0.4,
    )
    price = await asyncio.wait_for(
        pricing.get_current_price(product_id),
        timeout=0.5,
    )

    try:
        suggested = await asyncio.wait_for(
            recommendations.for_product(product_id),
            timeout=0.15,
        )
    except (TimeoutError, RecommendationUnavailable):
        suggested = rec_cache.get_recent(product_id) or []

    return ProductPage(product=product, price=price, recommendations=suggested)
```

Trong ví dụ, Catalog và Pricing là dependency bắt buộc để tạo phần kết quả cốt lõi; Recommendation là tùy chọn và có fallback. Timeout được đặt theo ngân sách của request, không chờ vô hạn. Mã thực tế cần dùng exception phù hợp với HTTP client/runtime, xác định cache freshness và ghi metric cho trạng thái degraded.

### 8.1. Fallback phải giữ đúng ngữ nghĩa

Fallback không được biến lỗi thành dữ liệu có vẻ hợp lệ nhưng sai. Một số nguyên tắc:

- Không thay giá chưa xác minh bằng `0` nếu `0` có nghĩa là miễn phí.
- Không cho phép truy cập khi dịch vụ xác thực lỗi nếu chính sách yêu cầu fail-closed.
- Không đánh dấu thanh toán thành công khi payment provider timeout.
- Có thể bỏ recommendation hoặc hiển thị dữ liệu cache nếu người dùng được thông báo rõ mức độ mới.
- Có thể dùng kết quả đã xác minh trước đó nếu hợp đồng quy định thời hạn sử dụng và phạm vi.

Graceful degradation chỉ phù hợp khi hệ thống có thể cung cấp kết quả suy giảm nhưng vẫn đúng và an toàn.

## 9. Timeout, circuit breaker, bulkhead và retry

Khi vẫn cần gọi đồng bộ, hãy giới hạn cách dependency có thể ảnh hưởng caller.

### 9.1. Timeout và deadline

Mọi lời gọi mạng cần timeout hữu hạn. Deadline tổng của request phải được chia cho các bước, để một dependency không dùng hết toàn bộ thời gian mà caller cần cho những bước còn lại.

Nếu request có deadline 1 giây, không nên để ba dependency mỗi dependency chờ 1 giây rồi mới trả. Cần phân bổ ngân sách, tính cả thời gian xử lý nội bộ và serialization.

### 9.2. Circuit breaker

Circuit breaker tạm ngừng gọi dependency khi tỷ lệ lỗi hoặc timeout vượt ngưỡng. Sau một khoảng chờ, nó cho phép một số probe để kiểm tra dependency đã phục hồi chưa.

Circuit breaker giúp ngăn caller liên tục tạo tải lên dependency đang lỗi và giảm thời gian chờ. Nó không tự tạo fallback; caller vẫn cần xác định trả lỗi, dùng cache hay bỏ tính năng.

### 9.3. Bulkhead

Bulkhead giới hạn tài nguyên dành cho từng dependency hoặc nhóm công việc. Nếu Recommendation bị treo, nó không nên chiếm hết connection hoặc worker thread khiến API Catalog cũng không xử lý được.

Có thể dùng pool, semaphore, queue hoặc giới hạn concurrency riêng. Các giới hạn cần dựa trên capacity thực tế và được quan sát để tránh tạo hàng đợi quá lớn.

### 9.4. Retry có điều kiện

Retry chỉ phù hợp với lỗi tạm thời và thao tác có thể lặp an toàn hoặc có idempotency key. Retry cần giới hạn số lần, backoff và jitter. Retry ở nhiều tầng cùng lúc có thể nhân số request lên rất nhanh.

Không retry lỗi xác thực, lỗi dữ liệu hoặc lỗi nghiệp vụ có thể sửa từ đầu vào. Với timeout của thao tác ghi, kết quả có thể chưa xác định; cần tra cứu hoặc dùng idempotency key trước khi gửi lại.

### 9.5. Load shedding và backpressure

Khi hệ thống quá tải, từ chối sớm một số request không thiết yếu có thể bảo vệ chức năng cốt lõi. Queue cần giới hạn dung lượng và consumer cần xử lý backpressure. Nếu tiếp tục nhận việc nhanh hơn khả năng xử lý, độ trễ và bộ nhớ sẽ tăng cho đến khi hệ thống suy sụp.

## 10. Khi nào phải giữ dependency đồng bộ?

Không phải dependency nào cũng có thể chuyển thành event hoặc cache. Một số thao tác cần xác minh mới để bảo đảm tính đúng đắn.

| Nhu cầu | Vì sao có thể cần đồng bộ | Hướng thiết kế |
|---|---|---|
| Kiểm tra quyền truy cập dữ liệu nhạy cảm | Quyết định phải dựa trên quyền hợp lệ theo chính sách hiện tại | Gọi identity/authorization với deadline rõ; cân nhắc cache quyền chỉ khi có giới hạn freshness và thu hồi phù hợp |
| Giữ chỗ tồn kho trước khi xác nhận | Cần tránh bán vượt số lượng | Dùng thao tác reserve có tính nguyên tử hoặc reservation token; quản lý timeout và bù trừ |
| Ủy quyền thanh toán | Caller cần biết trạng thái giao dịch để quyết định bước tiếp theo | Dùng payment contract rõ trạng thái pending/unknown; idempotency và đối soát |
| Kiểm tra hạn mức tín dụng hiện tại | Dữ liệu cũ có thể cho phép giao dịch vượt giới hạn | Giữ kiểm tra ở nơi sở hữu hạn mức hoặc dùng cơ chế reservation có consistency phù hợp |
| Hiển thị gợi ý cá nhân hóa | Thường không quyết định tính đúng đắn của thao tác chính | Có thể xử lý bất đồng bộ hoặc fallback cache |

Nếu một quyết định cần nhiều service cùng tham gia trong một quy trình dài, có thể dùng saga hoặc workflow orchestration. Saga tách transaction phân tán thành các bước cục bộ và hành động bù trừ; nó không cung cấp một transaction ACID duy nhất trên nhiều service. Cần thiết kế trạng thái trung gian và cách phục hồi rõ ràng.

## 11. Ví dụ thiết kế lại một trang sản phẩm

### 11.1. Thiết kế có availability coupling cao

Trang sản phẩm chỉ trả về khi Catalog, Pricing, Promotion, Recommendation và Review đều phản hồi. Recommendation gặp sự cố khiến người dùng không xem được tên và giá sản phẩm.

```mermaid
flowchart LR
    CLIENT["Client"] --> API["Product API"]
    API --> CAT["Catalog"]
    API --> PRICE["Pricing"]
    API --> PROMO["Promotion"]
    API --> REC["Recommendation"]
    API --> REVIEW["Review"]
    CAT --> API
    PRICE --> API
    PROMO --> API
    REC --> API
    REVIEW --> API
    API --> CLIENT
```

### 11.2. Thiết kế phân loại dependency

Sau khi phân tích, nhóm xác định:

- Catalog là bắt buộc để xác định sản phẩm.
- Pricing là bắt buộc nếu cần hiển thị giá có hiệu lực tại thời điểm xem; nếu nghiệp vụ cho phép, có thể dùng giá cache trong thời hạn được công bố.
- Promotion có thể được tính cùng Pricing hoặc cung cấp dữ liệu riêng; cần tránh áp dụng khuyến mại cũ mà không thông báo.
- Recommendation là tùy chọn.
- Review summary có thể lấy từ read model được cập nhật bất đồng bộ.

```mermaid
flowchart TD
    CLIENT["Client"] --> API["Product API"]
    API --> CAT["Catalog - required"]
    API --> PRICE["Pricing - required by policy"]
    API -.-> REC["Recommendation - optional"]
    API --> READ["Review read model"]
    REC -.-> FALLBACK["Cache / omit section"]
    READ --> API
    CAT --> API
    PRICE --> API
    API --> CLIENT
```

Trang vẫn có thể trả thông tin cốt lõi khi Recommendation không sẵn sàng. Review summary được đọc từ read model với freshness rõ ràng. Pricing vẫn được kiểm tra theo chính sách vì hiển thị giá sai có thể gây hậu quả nghiệp vụ.

### 11.3. Đo lường sau khi thay đổi

So sánh trước và sau bằng các chỉ số:

- tỷ lệ trang sản phẩm hoàn tất;
- tỷ lệ lỗi và timeout theo dependency;
- p95/p99 latency của Product API;
- tỷ lệ response ở trạng thái degraded;
- tuổi dữ liệu review và giá cache;
- tỷ lệ recommendation fallback;
- số request bị retry hoặc circuit breaker từ chối.

Một thay đổi tốt cần giảm phạm vi lỗi nhưng vẫn giữ đúng ngữ nghĩa của dữ liệu cốt lõi. Không nên tối ưu uptime bằng cách trả response thành công nhưng chứa giá hoặc trạng thái không đáng tin cậy.

## 12. Quy trình đánh giá availability coupling

Khi thiết kế một use case mới hoặc điều tra một incident, thực hiện các bước sau:

1. **Chọn thao tác cụ thể.** Xác định endpoint hoặc hành động nghiệp vụ mà người dùng cần hoàn thành.
2. **Lập dependency graph.** Ghi nhận lời gọi trực tiếp, gián tiếp và hạ tầng chung.
3. **Phân loại từng dependency.** Bắt buộc, bắt buộc theo điều kiện, tùy chọn, có thể xử lý sau hoặc có thể dùng dữ liệu cục bộ.
4. **Xác định điều kiện thành công.** Nêu rõ phản hồi đúng hạn, trạng thái hợp lệ, freshness và tính nhất quán cần thiết.
5. **Định lượng ảnh hưởng.** Dùng SLO, trace, latency và lịch sử incident; ghi rõ giả định về tương quan lỗi.
6. **Tách phần không cần đồng bộ.** Xem xét event, queue, outbox, read model hoặc cache có giới hạn freshness.
7. **Giới hạn tác động của dependency còn lại.** Dùng timeout, deadline, circuit breaker, bulkhead, retry có điều kiện và backpressure.
8. **Định nghĩa degraded behavior.** Nêu rõ dữ liệu nào có thể bỏ, dùng cache hoặc trả trạng thái pending; không làm sai quyết định nghiệp vụ.
9. **Kiểm thử lỗi.** Mô phỏng timeout, unavailable, dữ liệu lỗi và quá tải trong môi trường kiểm soát.
10. **Theo dõi và rà soát.** Quan sát SLO theo use case, trạng thái degraded, consumer lag và các dependency mới được thêm vào.

Một câu hỏi hữu ích trong review là: *Nếu dependency này không phản hồi trong vài giây tới, thao tác nào thực sự không thể hoàn thành đúng?* Câu trả lời giúp phân biệt dependency thiết yếu với phần tiện ích đang vô tình chặn cả request.

## 13. Kết luận

Các service có thể được triển khai độc lập nhưng vẫn phải sẵn sàng đồng thời khi một request gọi chúng đồng bộ. Chuỗi dependency và fan-out làm tăng số điểm lỗi, tích lũy độ trễ và mở rộng failure domain. Availability của một luồng phụ thuộc vào các dependency bắt buộc và các giả định về tính độc lập của sự cố.

Hãy đánh giá theo từng use case, phân biệt dependency bắt buộc với tùy chọn, chuyển tác vụ không cần phản hồi tức thời sang xử lý bất đồng bộ và dùng dữ liệu cục bộ khi freshness cho phép. Với dependency vẫn cần gọi đồng bộ, giới hạn deadline, retry và tài nguyên; thiết kế fallback đúng ngữ nghĩa và đo lường ở cấp thao tác. Cách tiếp cận này giảm số thành phần phải cùng sẵn sàng cho mọi chức năng, đồng thời giữ các quyết định nghiệp vụ quan trọng dựa trên dữ liệu đủ tin cậy.
