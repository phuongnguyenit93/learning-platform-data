# Phân tích lỗi lan truyền qua lời gọi và tài nguyên dùng chung

Trong một hệ thống gồm nhiều thành phần cộng tác, một lỗi ban đầu có thể vượt khỏi nơi phát sinh và làm hỏng các thành phần khác. Một dịch vụ thanh toán phản hồi chậm có thể giữ các request thread của dịch vụ checkout; thread bị giữ lâu làm cạn thread pool; request mới xếp hàng rồi timeout; các consumer tiếp tục retry và tạo thêm tải lên hệ thống đang gặp sự cố. Một lỗi ở một điểm vì vậy có thể trở thành sự cố diện rộng.

Lỗi cũng có thể lan truyền qua tài nguyên dùng chung. Nhiều thành phần cùng sử dụng một connection pool, cache mutable, hàng đợi, file, lock hoặc object trạng thái. Khi một thành phần giữ tài nguyên quá lâu, sửa dữ liệu không đúng quy tắc hoặc làm hỏng trạng thái dùng chung, các thành phần còn lại có thể bị chặn, đọc dữ liệu sai hoặc không còn khả năng phục vụ.

Thiết kế loose coupling cần xem xét không chỉ phụ thuộc mã nguồn mà cả đường gọi runtime, tài nguyên và trạng thái được chia sẻ. Cô lập lỗi giúp giới hạn phạm vi ảnh hưởng, duy trì phần chức năng còn hoạt động và làm cho hệ thống phục hồi có kiểm soát. Sau bài học này, bạn có thể:

- Lần theo một lỗi từ thành phần khởi phát qua chuỗi lời gọi và tài nguyên dùng chung.
- Phân biệt lỗi cục bộ với lỗi lan truyền do timeout, retry, queue và resource exhaustion.
- Nhận diện các tài nguyên dùng chung có thể trở thành điểm nghẽn hoặc điểm lỗi chung.
- Chọn timeout, deadline, bulkhead, circuit breaker và backpressure phù hợp.
- Giảm tác động của shared mutable state bằng ownership, immutability và đồng bộ có giới hạn.
- Thiết kế fallback, graceful degradation và kiểm thử khả năng cô lập lỗi.

## 1. Lỗi cục bộ và lỗi lan truyền

Một lỗi cục bộ chỉ ảnh hưởng đến thao tác hoặc thành phần phát sinh lỗi. Ví dụ, một yêu cầu tra cứu mã bưu chính không hợp lệ bị từ chối với lỗi validation; các request khác vẫn hoạt động bình thường.

Lỗi lan truyền xảy ra khi thành phần bị lỗi ảnh hưởng đến thành phần phụ thuộc hoặc tài nguyên dùng chung, khiến lỗi vượt ra ngoài phạm vi ban đầu. Ví dụ:

- Dịch vụ khuyến mãi phản hồi chậm khiến checkout giữ thread chờ kết quả.
- Thread pool của checkout cạn kiệt, làm cả các request không cần khuyến mãi cũng không được xử lý.
- Client retry liên tục làm tăng số request đến dịch vụ khuyến mãi.
- Dịch vụ khuyến mãi tiếp tục chậm hơn, tạo vòng khuếch đại tải.

```mermaid
flowchart TD
    A[Promotion service chậm] --> B[Checkout giữ thread chờ]
    B --> C[Checkout thread pool cạn]
    C --> D[Request khác xếp hàng và timeout]
    D --> E[Client retry]
    E --> F[Tải lên Promotion tăng]
    F --> A
```

Một điểm quan trọng là lỗi lan truyền không nhất thiết do bug trực tiếp trong mọi thành phần. Các thành phần có thể đúng theo logic riêng nhưng vẫn bị ảnh hưởng bởi thời gian chờ, giới hạn tài nguyên, thứ tự truy cập hoặc trạng thái chung.

## 2. Phân tích một chuỗi lời gọi đồng bộ

Giả sử một request tạo đơn đi qua các thành phần:

1. `CheckoutController` nhận yêu cầu.
2. `CheckoutService` đọc giỏ hàng.
3. `PromotionClient` lấy chính sách giảm giá.
4. `InventoryClient` kiểm tra tồn kho.
5. `PaymentGateway` thực hiện thanh toán.
6. `OrderRepository` lưu đơn hàng.

```mermaid
flowchart LR
    Client[Client] --> API[Checkout API]
    API --> Cart[Cart Service]
    Cart --> Promo[Promotion Service]
    Promo --> Inventory[Inventory Service]
    Inventory --> Pay[Payment Provider]
    Pay --> DB[(Order Database)]
```

Trong chuỗi gọi đồng bộ, mỗi bước có thể kéo dài thời gian hoàn thành và thêm một điều kiện để request thành công. Nếu mỗi service chờ vô hạn, một dependency treo có thể giữ tài nguyên của tất cả caller phía trên. Nếu các timeout không được phối hợp, request có thể tiếp tục chạy ở tầng dưới sau khi caller đã từ bỏ.

Để phân tích, hãy hỏi:

- Thành phần nào khởi phát lỗi và bằng chứng là gì: exception, timeout, saturation hay dữ liệu sai?
- Các caller nào đang chờ nó và giữ tài nguyên nào trong thời gian chờ?
- Request có deadline tổng thể hay chỉ có timeout riêng ở từng bước?
- Khi lỗi xảy ra, caller retry, fallback, trả lỗi hay tiếp tục với dữ liệu thiếu?
- Có tác vụ hoặc side effect nào đã hoàn tất trước khi lỗi xuất hiện không?
- Những request không liên quan có dùng chung thread pool, connection pool, lock hoặc queue không?

Việc vẽ call graph và đánh dấu tài nguyên bị giữ thường giúp tìm ra đường lan truyền nhanh hơn việc chỉ đọc stack trace của lỗi cuối cùng.

## 3. Timeout và deadline phải được phối hợp

Timeout giới hạn thời gian một thao tác được phép chờ. Deadline là thời điểm cuối cùng mà toàn bộ thao tác còn có giá trị. Mỗi lời gọi lồng nhau nên nhận phần thời gian còn lại từ deadline của request thay vì tự dùng một timeout dài không liên quan.

Ví dụ, API checkout có deadline 2 giây. Nếu bước đọc khuyến mãi đã dùng 1,2 giây, các bước tồn kho và thanh toán chỉ còn tổng cộng 0,8 giây. Nếu mỗi client đều đặt timeout 2 giây riêng, tổng thời gian request có thể vượt xa deadline ban đầu.

```mermaid
flowchart LR
    R[Request deadline: 2.0s] --> P[Promotion: tối đa 0.7s]
    P --> I[Inventory: tối đa 0.5s]
    I --> G[Payment: phần thời gian còn lại]
```

Các con số trong sơ đồ chỉ minh họa cách phân bổ; timeout thực tế cần dựa trên SLO, phân phối độ trễ, đặc tính dependency và thời gian cần cho xử lý nội bộ.

Nguyên tắc thiết kế:

- Đặt timeout cho mọi lời gọi mạng và thao tác có thể chờ tài nguyên.
- Truyền deadline hoặc thời gian còn lại qua các tầng khi giao thức hỗ trợ.
- Đặt timeout của dependency thấp hơn deadline của caller để caller còn thời gian xử lý lỗi và trả response.
- Hủy hoặc ngừng công việc không còn hữu ích khi deadline đã hết, nếu thao tác hỗ trợ cancellation.
- Phân biệt timeout kết nối, timeout đọc response và deadline tổng thể.
- Không coi timeout là bằng chứng chắc chắn rằng thao tác phía server chưa xảy ra.

Điểm cuối đặc biệt quan trọng với thanh toán hoặc ghi dữ liệu: caller có thể timeout sau khi server đã commit. Retry mù quáng có thể tạo side effect trùng lặp. Cần idempotency key, trạng thái giao dịch có thể truy vấn hoặc quy trình đối soát.

## 4. Retry có thể khuếch đại sự cố

Retry hữu ích khi lỗi tạm thời và thao tác có thể thử lại an toàn. Nhưng retry không giới hạn có thể biến một dependency chậm thành một dependency quá tải.

Giả sử 1.000 request đồng thời đều gọi một dịch vụ. Nếu mỗi request thử lại 3 lần khi timeout, dependency có thể nhận tới 4.000 lần gọi cho cùng một lượng nhu cầu ban đầu. Khi nhiều tầng đều retry, số lần gọi có thể tăng theo cấp số nhân.

```mermaid
flowchart TD
    C[1000 request ban đầu] --> R1[Retry tại API: tối đa 3 lần]
    R1 --> R2[Retry tại client service: tối đa 2 lần]
    R2 --> D[Dependency quá tải]
    D --> T[Timeout tăng]
    T --> R1
```

Retry cần được giới hạn và phối hợp:

- Chỉ retry lỗi có khả năng tạm thời, ví dụ một số lỗi kết nối hoặc rate limit theo chính sách.
- Không retry lỗi validation, authorization hoặc lỗi nghiệp vụ không thể tự hết.
- Dùng số lần thử tối đa và exponential backoff.
- Thêm jitter để các client không retry cùng một thời điểm.
- Giới hạn tổng thời gian retry bằng deadline.
- Dùng idempotency hoặc deduplication cho thao tác có side effect.
- Tránh retry ở nhiều tầng nếu không có chủ sở hữu rõ ràng; thường một tầng điều phối nên quyết định chính sách retry.

Nếu dependency đã quá tải, trả lỗi nhanh hoặc dùng fallback có thể an toàn hơn tiếp tục gửi thêm request.

## 5. Thread pool và connection pool là tài nguyên dùng chung

Các pool giới hạn số lượng tài nguyên có thể hoạt động đồng thời. Chúng bảo vệ hệ thống khỏi việc tạo tài nguyên vô hạn, nhưng cũng có thể trở thành điểm lan truyền nếu nhiều loại công việc dùng chung pool.

Ví dụ, một web server có 100 request thread. Nếu 100 request đều chờ một dịch vụ báo cáo chậm, thread pool bị chiếm hết. Một request đăng nhập nhẹ cũng không còn thread để chạy, dù nó không phụ thuộc dịch vụ báo cáo.

Tương tự, nếu một nhóm tác vụ giữ connection database quá lâu, các tác vụ khác không thể lấy connection. Một transaction mở trong khi gọi API bên ngoài có thể giữ connection trong toàn bộ thời gian mạng chờ, làm pool cạn.

Hãy xem xét:

- Thời gian giữ thread/connection/lock cho mỗi thao tác.
- Có giữ connection database trong khi chờ dịch vụ mạng không?
- Pool có được chia theo loại công việc hoặc mức độ quan trọng không?
- Có queue giới hạn hay queue vô hạn?
- Khi pool cạn, hệ thống từ chối nhanh, chờ có giới hạn hay tạo thêm tài nguyên?
- Có metric cho active, idle, pending, wait time và timeout không?

Không nên tăng kích thước pool như cách sửa mặc định. Pool lớn hơn có thể chỉ chuyển điểm nghẽn sang database hoặc dependency bên dưới và làm sự cố khó kiểm soát hơn.

## 6. Shared mutable state tạo đường lan truyền khác

Một số lỗi không lan truyền qua call chain mà qua dữ liệu hoặc trạng thái dùng chung. Nhiều thành phần có thể cùng giữ tham chiếu tới một object mutable, cache, singleton hoặc collection. Một thay đổi sai ở một nơi làm hỏng giả định của các nơi khác.

Ví dụ, một service trả trực tiếp danh sách nội bộ:

```java
final class PricingRules {
    private final List<Rule> rules = new ArrayList<>();

    List<Rule> allRules() {
        return rules;
    }
}
```

Caller có thể xóa hoặc sửa rule trong danh sách mà không qua API kiểm soát của `PricingRules`. Một request có thể làm thay đổi chính sách cho request khác. Nếu nhiều thread cùng truy cập, lỗi còn có thể phụ thuộc vào timing và rất khó tái hiện.

Các cách giảm rủi ro:

- Giữ trạng thái mutable bên trong module sở hữu nó và chỉ công bố thao tác có ý nghĩa.
- Trả collection bất biến hoặc snapshot thay vì tham chiếu mutable nội bộ.
- Dùng value object bất biến cho dữ liệu có thể chia sẻ rộng.
- Tránh lưu dữ liệu theo request trong singleton hoặc Strategy dùng chung.
- Nếu phải chia sẻ mutable state, xác định rõ ownership, synchronization và vòng đời.
- Ưu tiên message passing hoặc cập nhật qua một owner duy nhất khi có thể.

Một read-only view không nhất thiết là snapshot: nội dung có thể vẫn thay đổi khi owner cập nhật collection. Cần chọn semantics rõ ràng cho caller.

## 7. Lock và deadlock có thể kéo nhiều thành phần cùng dừng

Lock bảo vệ invariant khi nhiều thread cập nhật trạng thái chung. Nhưng lock được giữ quá lâu hoặc lấy theo thứ tự không thống nhất có thể tạo deadlock hoặc làm các request xếp hàng.

Ví dụ:

- Thread A giữ lock X và chờ lock Y.
- Thread B giữ lock Y và chờ lock X.
- Cả hai không thể tiếp tục; request khác chờ cùng các lock cũng bị ảnh hưởng.

```mermaid
flowchart LR
    A[Thread A] -->|giữ X, chờ Y| Y[Lock Y]
    B[Thread B] -->|giữ Y, chờ X| X[Lock X]
    X --> A
    Y --> B
```

Để giảm phạm vi ảnh hưởng:

- Giữ critical section ngắn và không thực hiện I/O mạng khi đang giữ lock.
- Quy định thứ tự lấy nhiều lock nhất quán.
- Dùng timeout khi chờ lock nếu phù hợp với ngữ nghĩa.
- Giảm chia sẻ mutable state bằng partitioning hoặc ownership.
- Theo dõi lock wait time, contention và deadlock.
- Không dùng một global lock cho các thao tác không cần phối hợp với nhau.

Timeout khi lấy lock giúp một thread thoát khỏi chờ vô hạn, nhưng caller vẫn cần xử lý trạng thái thao tác và thử lại có kiểm soát.

## 8. Bulkhead: chia tài nguyên để giới hạn phạm vi ảnh hưởng

Bulkhead lấy ý tưởng từ các khoang kín trên tàu: sự cố ở một khoang không làm toàn bộ tàu chìm. Trong phần mềm, bulkhead chia pool, semaphore, queue hoặc giới hạn concurrency theo loại công việc/dependency.

Ví dụ, hệ thống có thể dành pool riêng cho truy vấn báo cáo và pool riêng cho thao tác checkout. Nếu dịch vụ báo cáo chậm, các request báo cáo chỉ làm cạn pool của chính chúng, còn checkout vẫn có tài nguyên để hoạt động.

```mermaid
flowchart TD
    API[Application] --> CP[Checkout bulkhead]
    API --> RP[Reporting bulkhead]
    CP --> Pay[Payment dependency]
    RP --> Report[Reporting dependency]
```

Bulkhead có thể triển khai bằng:

- Thread pool riêng theo nhóm công việc.
- Semaphore giới hạn số lời gọi đồng thời tới một dependency.
- Queue riêng với capacity hữu hạn.
- Connection pool riêng cho workload cần cách ly.
- Rate limit hoặc concurrency limit theo tenant/operation.

Không nên chia pool tùy tiện cho mọi class. Mỗi pool riêng làm tăng chi phí cấu hình, bộ nhớ và vận hành. Hãy chia tại nơi có mức độ quan trọng, đặc tính tải hoặc dependency failure khác nhau.

## 9. Circuit breaker: ngừng gọi dependency đang lỗi

Circuit breaker theo dõi lỗi hoặc timeout của một dependency và tạm ngừng gửi request khi tỷ lệ lỗi vượt ngưỡng. Mục đích là tránh tiếp tục tiêu thụ tài nguyên cho các lời gọi gần như chắc chắn thất bại, đồng thời cho dependency thời gian phục hồi.

Ba trạng thái phổ biến:

- **Closed:** cho phép request đi qua và ghi nhận kết quả.
- **Open:** từ chối nhanh hoặc trả fallback mà không gọi dependency.
- **Half-open:** cho phép một số request thử nghiệm để đánh giá dependency đã phục hồi chưa.

```mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: lỗi vượt ngưỡng
    Open --> HalfOpen: hết thời gian chờ
    HalfOpen --> Closed: request thử thành công
    HalfOpen --> Open: request thử thất bại
```

Circuit breaker cần được cấu hình theo đặc tính dependency. Ngưỡng quá nhạy có thể mở mạch khi có một lỗi đơn lẻ; ngưỡng quá rộng có thể để hệ thống tiếp tục chờ quá lâu. Cần xác định cửa sổ thống kê, số request tối thiểu, thời gian open, số probe half-open và loại lỗi được tính.

Circuit breaker không thay thế timeout. Timeout giới hạn một lời gọi; circuit breaker quyết định có nên gửi lời gọi mới hay không dựa trên lịch sử lỗi. Cả hai thường được dùng cùng nhau.

## 10. Backpressure và queue có giới hạn

Khi producer tạo công việc nhanh hơn consumer xử lý, queue tăng dần. Nếu queue không có giới hạn, hệ thống có thể hết bộ nhớ hoặc giữ công việc lâu đến mức không còn giá trị.

Backpressure là cách điều chỉnh tốc độ phát sinh công việc theo khả năng tiếp nhận/xử lý của downstream. Một số cơ chế:

- Giới hạn queue capacity và từ chối hoặc trì hoãn khi đầy.
- Giới hạn tốc độ gửi bằng rate limiter.
- Giới hạn số message đang xử lý đồng thời.
- Yêu cầu producer giảm tốc hoặc chờ tín hiệu demand nếu giao thức hỗ trợ.
- Gộp hoặc loại bỏ công việc cũ khi semantics cho phép, chẳng hạn chỉ giữ trạng thái mới nhất cho một key.
- Phân loại ưu tiên để công việc quan trọng không bị chặn bởi batch ít quan trọng.

Queue đầy nên tạo ra hành vi rõ ràng: trả lỗi có thể retry, ghi vào durable store, từ chối có kiểm soát hoặc áp dụng chính sách shed load. Không nên âm thầm bỏ message nếu hợp đồng yêu cầu xử lý đầy đủ.

## 11. Graceful degradation và fallback

Khi một dependency không sẵn sàng, hệ thống có thể tiếp tục phục vụ phần chức năng không cần dependency đó. Đây là graceful degradation.

Ví dụ:

- Nếu dịch vụ gợi ý sản phẩm lỗi, trang sản phẩm vẫn hiển thị thông tin cơ bản.
- Nếu dịch vụ phân tích chậm, sự kiện có thể được ghi vào queue để xử lý sau.
- Nếu cache không sẵn sàng, có thể đọc từ nguồn chính trong giới hạn tải phù hợp.
- Nếu dịch vụ định vị không hoạt động, ứng dụng có thể cho phép người dùng nhập địa chỉ thủ công.

Fallback phải giữ ngữ nghĩa an toàn. Không nên trả kết quả giả như thể đã thanh toán thành công khi payment provider không xác nhận. Với thao tác quan trọng, phản hồi “chưa xác định kết quả” hoặc “đang xử lý” có thể an toàn hơn một giá trị mặc định.

Hãy phân loại chức năng:

| Loại chức năng | Khi dependency lỗi | Hành vi có thể phù hợp |
|---|---|---|
| Cốt lõi và bắt buộc | Không thể hoàn thành an toàn | Từ chối nhanh, giữ trạng thái rõ và cho phép thử lại/đối soát |
| Bổ trợ | Có thể bỏ qua tạm thời | Ẩn tính năng hoặc dùng fallback an toàn |
| Có thể xử lý bất đồng bộ | Không cần kết quả ngay | Ghi nhận công việc bền vững và xử lý sau |
| Chỉ đọc, có cache | Dữ liệu cũ vẫn chấp nhận được trong giới hạn | Trả cache kèm thời điểm cập nhật |

## 12. Tài nguyên dùng chung và quyền sở hữu

Để cô lập lỗi, cần biết ai sở hữu tài nguyên và ai được quyền thay đổi hoặc giải phóng nó.

| Tài nguyên | Rủi ro lan truyền | Biện pháp kiểm soát |
|---|---|---|
| Thread pool | Một workload chậm chiếm hết thread | Pool/bulkhead riêng, deadline, queue hữu hạn |
| Database connection pool | Connection bị giữ lâu hoặc rò rỉ | Giới hạn transaction, timeout, close đúng lifecycle, metric pool |
| Shared cache | Dữ liệu sai hoặc cache stampede ảnh hưởng nhiều request | Ownership, TTL, single-flight, giới hạn concurrency |
| Mutable singleton | Request thay đổi trạng thái của request khác | Stateless service, immutable config, state theo request |
| Lock/global mutex | Contention hoặc deadlock | Critical section ngắn, lock ordering, partitioning |
| Message queue | Backlog không giới hạn, consumer lỗi kéo dài | Capacity, backpressure, DLQ, retry policy |
| File hoặc tài nguyên hệ điều hành | Lock file, handle leak, disk đầy | Quản lý vòng đời, quota, timeout và cleanup |

Không phải cứ chia sẻ là xấu. Pool và cache là cơ chế chia sẻ có chủ đích. Vấn đề là thiếu giới hạn, ownership hoặc hành vi khi quá tải/lỗi.

## 13. Lỗi dây chuyền do retry và nhiều tầng timeout

Một anti-pattern thường gặp là mỗi tầng tự đặt timeout và retry mà không biết chính sách của tầng khác. Ví dụ:

- API gateway chờ 5 giây rồi retry hai lần.
- Application service chờ 5 giây rồi retry ba lần.
- SDK dependency chờ 5 giây và tự retry thêm hai lần.

Một thao tác logic có thể tạo ra rất nhiều request vật lý và giữ tài nguyên lâu hơn dự kiến. Nếu các tầng retry đồng thời, tải đỉnh tăng mạnh.

Hãy xác định một deadline tổng thể và phân bổ thời gian cho từng bước. Quy định rõ tầng nào sở hữu retry. Nếu SDK tự retry, cần tính số lần đó vào budget tổng thể và tắt retry trùng ở tầng khác khi cần.

Với thao tác có side effect, retry phải dựa vào idempotency key hoặc trạng thái có thể kiểm tra. Nếu không thể biết lần trước đã commit hay chưa, retry có thể tạo đơn trùng, thanh toán trùng hoặc gửi thông báo lặp.

## 14. Phân biệt lỗi kỹ thuật và lỗi nghiệp vụ

Không phải mọi lỗi đều nên kích hoạt circuit breaker hoặc retry.

| Loại lỗi | Ví dụ | Cách xử lý thường phù hợp |
|---|---|---|
| Lỗi tạm thời | Connection reset, một số lỗi 5xx, timeout | Retry có giới hạn nếu thao tác an toàn; có thể tính vào circuit breaker |
| Lỗi quá tải | HTTP 429, queue đầy, pool cạn | Backpressure, giảm concurrency, tôn trọng retry-after nếu có |
| Lỗi đầu vào | Thiếu trường, định dạng sai | Trả lỗi validation; không retry tự động |
| Lỗi quyền | Unauthorized/forbidden | Xử lý credential/quyền; không retry lặp cùng request |
| Lỗi nghiệp vụ | Không đủ tồn kho, thanh toán bị từ chối | Trả kết quả nghiệp vụ; không xem là lỗi hạ tầng để mở circuit |
| Lỗi trạng thái không xác định | Timeout sau khi gửi lệnh thanh toán | Tra cứu trạng thái/idempotency; không retry mù quáng |

Phân loại sai có thể làm circuit breaker mở vì các lỗi từ chối hợp lệ, hoặc retry liên tục một request chắc chắn thất bại.

## 15. Quan sát đường lan truyền

Để phân tích sự cố, cần dữ liệu liên kết các lời gọi và tài nguyên:

- Distributed trace với trace ID và span cho từng lời gọi downstream.
- Metric latency p50/p95/p99, timeout, retry, error rate và concurrency.
- Pool metric: active/idle connection, pending acquire, thread utilization, queue depth.
- Circuit breaker state, số lần open/half-open và kết quả probe.
- Backlog, consumer lag, dead-letter count và thời gian xử lý message.
- Log có correlation ID, operation ID và dependency name; tránh ghi dữ liệu nhạy cảm.

Khi xem trace, tìm span chậm đầu tiên và xem các span cha đang giữ tài nguyên nào. Nếu nhiều request độc lập cùng chậm ở một dependency, hãy kiểm tra pool hoặc hạ tầng chung. Nếu chỉ một tenant hoặc một loại workload bị ảnh hưởng, xem xét bulkhead và giới hạn tài nguyên theo nhóm.

Không nên chỉ theo dõi tỷ lệ lỗi tổng. Một dịch vụ có thể trả ít lỗi nhưng latency tăng đủ lâu để làm cạn pool ở caller. Saturation và queueing thường là tín hiệu sớm trước khi lỗi bùng phát.

## 16. Kiểm thử khả năng cô lập lỗi

Kiểm thử cần xác minh lỗi ở một dependency không làm sụp đổ các phần không liên quan.

| Loại kiểm thử | Điều cần xác minh | Ví dụ |
|---|---|---|
| Timeout test | Caller ngừng chờ trong giới hạn đã định | Dependency treo; request kết thúc trước deadline |
| Retry test | Số lần retry và backoff đúng chính sách | Lỗi 503 chỉ retry tối đa số lần cho phép |
| Circuit breaker test | Mạch mở và phục hồi đúng | Sau ngưỡng lỗi, lời gọi bị từ chối nhanh; half-open probe thành công thì đóng lại |
| Bulkhead test | Workload lỗi không chiếm tài nguyên của workload khác | Pool báo cáo bão hòa nhưng checkout vẫn xử lý được |
| Shared-state test | Thành phần không sửa trạng thái ngoài quyền sở hữu | Caller không thể thay đổi collection nội bộ qua API đọc |
| Load/saturation test | Queue và pool có giới hạn rõ | Tải vượt capacity tạo backpressure thay vì tăng vô hạn |
| Fault injection/chaos test | Hệ thống giữ hành vi có kiểm soát khi dependency lỗi | Ngắt kết nối một downstream trong môi trường thử nghiệm |

Fault injection cần được thực hiện trong môi trường và phạm vi có kiểm soát. Mục tiêu là xác minh giả thuyết về failure boundary, không tạo sự cố không có giới hạn trong môi trường phục vụ người dùng.

## 17. Ví dụ tổng hợp: cô lập dịch vụ gợi ý sản phẩm

Một trang checkout gọi `RecommendationService` để hiển thị sản phẩm gợi ý. Đây là chức năng bổ trợ; việc tạo đơn không cần kết quả gợi ý.

Thiết kế ban đầu gọi đồng bộ mà không timeout:

```java
List<Product> recommendations = recommendationClient.getFor(customerId);
return checkoutView(order, recommendations);
```

Nếu recommendation chậm, checkout cũng chậm. Có thể cải thiện bằng timeout ngắn, bulkhead riêng và fallback:

```java
List<Product> recommendations;
try {
    recommendations = recommendationClient.getFor(
        customerId,
        Duration.ofMillis(150)
    );
} catch (DependencyUnavailableException ex) {
    recommendations = List.of();
}

return checkoutView(order, recommendations);
```

Trong triển khai thực tế, timeout/circuit breaker/bulkhead nên được đặt ở adapter hoặc resilience layer có thể tái sử dụng, thay vì lặp lại `try/catch` ở mọi controller. Fallback rỗng chỉ hợp lệ vì gợi ý là chức năng bổ trợ; không được áp dụng cách này cho kết quả thanh toán hoặc tồn kho nếu nghiệp vụ cần xác nhận chính xác.

```mermaid
flowchart LR
    Checkout[Checkout] --> Core[Order and payment flow]
    Checkout --> Bulkhead[Recommendation bulkhead]
    Bulkhead --> CB[Circuit breaker]
    CB --> Rec[Recommendation service]
    CB --> Fallback[Empty recommendations]
```

Nếu recommendation lỗi, phần checkout cốt lõi vẫn có thể hoàn tất. Đây là ranh giới cô lập dựa trên mức độ quan trọng của chức năng.

## 18. Quy trình phân tích và giới hạn lỗi lan truyền

Khi đánh giá một luồng cộng tác, hãy thực hiện theo các bước:

1. **Vẽ đường gọi và tài nguyên.** Liệt kê service, client, queue, thread pool, connection pool, cache, lock và trạng thái dùng chung.
2. **Xác định điểm khởi phát.** Phân biệt lỗi code, lỗi dữ liệu, latency, saturation và lỗi hạ tầng.
3. **Theo dấu thời gian chờ.** Xác định timeout/deadline, retry ở từng tầng và tài nguyên bị giữ trong lúc chờ.
4. **Tìm điểm khuếch đại.** Kiểm tra retry storm, queue không giới hạn, pool dùng chung và fan-out lớn.
5. **Xác định failure boundary.** Chọn phần nào cần tiếp tục hoạt động khi dependency lỗi và phần nào phải dừng an toàn.
6. **Chọn cơ chế bảo vệ.** Timeout/deadline, retry có giới hạn, circuit breaker, bulkhead, backpressure hoặc fallback.
7. **Kiểm tra ownership của trạng thái.** Giảm mutable sharing, làm rõ lifecycle và đồng bộ nếu thực sự cần.
8. **Kiểm thử bằng lỗi giả lập.** Làm dependency chậm, ngắt kết nối, làm đầy pool/queue hoặc tạo dữ liệu lỗi trong môi trường kiểm soát.
9. **Đo và quan sát.** Theo dõi latency, saturation, pool usage, queue depth, retry và circuit state.
10. **Diễn tập phục hồi.** Xác minh hệ thống trở lại bình thường sau khi dependency phục hồi và backlog được xử lý có kiểm soát.

Không nên áp dụng mọi pattern resilience cho mọi lời gọi. Chọn cơ chế theo hậu quả nếu dependency không hoạt động, khả năng retry an toàn, SLO và chi phí vận hành.

## Ghi nhớ

Lỗi lan truyền xảy ra khi một thành phần lỗi hoặc chậm làm các caller giữ tài nguyên, làm cạn pool, tạo queue backlog hoặc kích hoạt retry dây chuyền. Shared mutable state, lock và cache cũng có thể đưa lỗi từ một thành phần sang nhiều nơi đang dùng chung. Hãy phân tích call graph cùng tài nguyên bị giữ, đặt timeout và deadline có phối hợp, giới hạn retry, chia pool/queue bằng bulkhead, dùng circuit breaker khi dependency liên tục lỗi và áp dụng backpressure khi downstream không theo kịp. Giảm chia sẻ trạng thái mutable bằng ownership và dữ liệu bất biến; chỉ dùng fallback khi ngữ nghĩa nghiệp vụ cho phép. Trace, metric saturation và fault-injection test giúp xác minh lỗi được giữ trong failure boundary dự kiến và phần chức năng không liên quan vẫn hoạt động.
