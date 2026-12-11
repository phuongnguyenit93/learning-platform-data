# Nhận diện distributed monolith qua yêu cầu phối hợp thực tế

Một hệ thống có nhiều service chưa chắc đã có kiến trúc microservices độc lập. Nếu một thay đổi nhỏ buộc nhiều service phải sửa cùng lúc, các service phải triển khai theo một thứ tự cố định, một request đi qua chuỗi lời gọi đồng bộ dài hoặc nhiều service cùng ghi vào một cơ sở dữ liệu, hệ thống có thể đang vận hành như một **distributed monolith**.

Distributed monolith là hệ thống được chia thành nhiều tiến trình hoặc service triển khai riêng, nhưng các phần vẫn phụ thuộc chặt vào nhau về thay đổi, dữ liệu, runtime hoặc vận hành. Ranh giới triển khai đã được tách ra, trong khi ranh giới trách nhiệm và hợp đồng cộng tác chưa đủ độc lập. Kết quả là nhóm phải phối hợp nhiều nơi giống như thay đổi một ứng dụng lớn, đồng thời phải chịu thêm độ trễ mạng, lỗi phân tán và chi phí vận hành.

Không thể kết luận distributed monolith chỉ bằng số lượng service, việc có lời gọi đồng bộ hay việc dùng chung một nền tảng. Một quy trình nghiệp vụ có thể cần phối hợp nhiều service độc lập. Điều cần xem là **mức phối hợp thực tế mà một thay đổi hoặc một request đòi hỏi**: những thành phần nào phải thay đổi cùng nhau, phải deploy cùng nhau, phải sẵn sàng cùng lúc và phải chia sẻ dữ liệu hoặc trạng thái.

Bài học này giúp nhận diện các dạng coupling thường gặp, thu thập bằng chứng từ release và vận hành, phân biệt distributed monolith với workflow phân tán hợp lệ, rồi chọn hướng xử lý phù hợp với ranh giới nghiệp vụ và chi phí thực tế.

## 1. Distributed monolith là gì?

### 1.1. Tách tiến trình chưa đủ để tạo ra service độc lập

Một service độc lập cần có trách nhiệm rõ, quyền sở hữu dữ liệu phù hợp, hợp đồng cộng tác có thể quản lý và khả năng thay đổi trong phạm vi được xác định. Nó có thể giao tiếp với service khác, nhưng không nên buộc mọi consumer phải biết chi tiết triển khai nội bộ hoặc cùng phát hành mỗi khi một implementation thay đổi.

Distributed monolith thường có các đặc điểm:

- Các service được deploy riêng nhưng một thay đổi thường chạm vào nhiều service.
- Hợp đồng giữa service thay đổi đồng thời hoặc không có chính sách tương thích.
- Request cần nhiều service cùng hoạt động mới hoàn tất, kể cả khi một số bước có thể chạy độc lập.
- Nhiều service đọc/ghi trực tiếp cùng schema hoặc bảng dữ liệu.
- Các nhóm không thể phát hành độc lập vì phải chờ release của nhau.
- Lỗi hoặc chậm ở một service dễ lan qua nhiều service khác.
- Test tích hợp cần dựng gần như toàn bộ hệ thống để kiểm tra một thay đổi nhỏ.

Một hệ thống có thể có mười service nhưng vẫn là một khối triển khai và thay đổi gắn chặt. Ngược lại, một workflow có nhiều bước qua nhiều service vẫn có thể được thiết kế tốt nếu mỗi service sở hữu capability riêng và quy trình phối hợp có hợp đồng, trạng thái và phục hồi rõ ràng.

### 1.2. So sánh với các kiểu kiến trúc khác

| Kiểu kiến trúc | Đặc điểm | Cách thay đổi thường gặp |
|---|---|---|
| Modular monolith | Một đơn vị triển khai, các module có ranh giới nội bộ rõ | Thay đổi module có thể build/deploy cùng ứng dụng; coupling được kiểm soát trong code |
| Microservices có ranh giới tốt | Nhiều service sở hữu capability và dữ liệu riêng, cộng tác qua contract | Nhiều service có thể thay đổi độc lập khi contract tương thích |
| Distributed monolith | Nhiều đơn vị triển khai nhưng coupling buộc phối hợp chặt | Thường phải sửa, kiểm thử hoặc deploy nhiều service cùng nhau |
| Workflow phân tán hợp lệ | Nhiều service tham gia một nghiệp vụ nhưng mỗi service có owner và trạng thái riêng | Điều phối qua command/event, saga hoặc process manager với failure handling rõ |

Distributed monolith không phải tên gọi cho mọi hệ thống có nhiều lời gọi mạng. Nó mô tả khoảng cách giữa ranh giới triển khai và mức độc lập thực tế của các thành phần.

### 1.3. Câu hỏi chẩn đoán cốt lõi

Khi một team cần thay đổi một capability, hãy hỏi:

1. Có thể sửa và kiểm thử service sở hữu capability đó mà không sửa service khác không?
2. Có thể triển khai phiên bản mới mà consumer hiện tại vẫn hoạt động không?
3. Consumer có phụ thuộc vào hợp đồng công khai hay vào schema và chi tiết nội bộ?
4. Một service chậm hoặc lỗi có làm các service không liên quan mất khả năng phục vụ không?
5. Có thể khôi phục một service mà không phải khôi phục đồng thời toàn bộ chuỗi không?
6. Nhóm có thể xác định rõ ai sở hữu dữ liệu và quy tắc nghiệp vụ không?

Nếu nhiều câu trả lời là không, cần xem xét mức coupling thực tế và tìm nguyên nhân cụ thể.

## 2. Nhận diện coupling qua yêu cầu phối hợp thay đổi

### 2.1. Một thay đổi nghiệp vụ luôn kéo theo nhiều service

Một tín hiệu mạnh là một thay đổi chỉ có thể hoàn thành khi nhiều team sửa code ở nhiều service, dù thay đổi bắt nguồn từ một capability cụ thể.

Ví dụ, thêm trường DeliveryInstruction vào quy trình giao hàng nhưng phải sửa:

- Order Service để thêm cột vào bảng order.
- Checkout Service để ghi field mới.
- Shipping Service để đọc field.
- Notification Service để đưa field vào email.
- Reporting Service để cập nhật query.
- API Gateway để chuyển tiếp field.

Một số thay đổi xuyên suốt thực sự cần cập nhật nhiều consumer. Tuy nhiên, nếu mọi consumer phải thay đổi cùng lúc vì schema hoặc model nội bộ bị chia sẻ, ranh giới hợp đồng có thể chưa đúng.

Hãy phân biệt hai trường hợp:

- **Phối hợp có chủ đích:** một capability mới cần producer và consumer cùng hỗ trợ một contract mới; có kế hoạch tương thích và rollout theo giai đoạn.
- **Phối hợp do coupling:** consumer phụ thuộc vào cấu trúc nội bộ, database schema hoặc implementation detail của producer nên không thể nâng cấp độc lập.

### 2.2. Release phải đi theo một chuỗi cố định

Một service có thể deploy riêng trên hạ tầng nhưng thực tế chỉ được phát hành cùng các service khác.

Ví dụ:

~~~text
Release Order API v3
    ↓ bắt buộc trước
Deploy Checkout v3
    ↓ bắt buộc trước
Deploy Shipping v3
    ↓ bắt buộc trước
Deploy Reporting v3
    ↓ cuối cùng mới
Bật feature mới
~~~

Nếu các bước này phải hoàn tất trong một cửa sổ triển khai và không thể rollback độc lập, các service đang có release coupling.

Release coupling có thể đến từ:

- Breaking API hoặc message schema.
- Shared database schema thay đổi không tương thích.
- Consumer phụ thuộc vào field hoặc enum nội bộ.
- Service chỉ hỗ trợ một phiên bản contract.
- Feature flag hoặc cấu hình phải bật đồng thời.
- Không có chiến lược expand-and-contract.
- Test và migration chỉ chạy được khi mọi service cùng phiên bản.

Không phải mọi coordinated release đều là dấu hiệu xấu. Một thay đổi nền tảng hoặc quy trình chuyển đổi dữ liệu lớn có thể cần phối hợp có kế hoạch. Điều đáng quan tâm là sự phối hợp đó có trở thành điều kiện thường xuyên cho các thay đổi nhỏ hay không.

### 2.3. Dùng change coupling để tìm bằng chứng

Có thể xem lịch sử pull request, issue và release:

- Bao nhiêu thay đổi nghiệp vụ thường chạm nhiều service?
- Các service có thường được phát hành trong cùng một đợt không?
- Consumer có phải chờ producer triển khai trước không?
- Một thay đổi ở service A có thường kéo theo hotfix ở service B không?
- Có thể rollback riêng một service không?
- Bao nhiêu release bị trì hoãn do chờ team khác?

Một chỉ số hữu ích là tỷ lệ thay đổi cần phối hợp nhiều service:

\[
ChangeCoordinationRate =
\frac{\text{số thay đổi cần sửa hoặc deploy nhiều service}}
{\text{tổng số thay đổi được khảo sát}}
\]

Chỉ số này cần định nghĩa phạm vi và thời gian khảo sát. Không có ngưỡng chung cho mọi tổ chức; hãy theo dõi xu hướng và phân tích từng nhóm thay đổi.

## 3. Nhận diện coupling qua request và runtime

### 3.1. Chuỗi lời gọi đồng bộ dài

Một request có thể đi qua nhiều service:

~~~mermaid
flowchart TD
    CLIENT[Client] --> GATEWAY[API Gateway]
    GATEWAY --> CHECKOUT[Checkout]
    CHECKOUT --> CUSTOMER[Customer]
    CHECKOUT --> PRICING[Pricing]
    CHECKOUT --> INVENTORY[Inventory]
    CHECKOUT --> PAYMENT[Payment]
    CHECKOUT --> ORDER[Order]
~~~

Nếu Checkout phải gọi lần lượt Customer, Pricing, Inventory, Payment và Order trước khi trả response, thời gian phản hồi và khả năng phục vụ phụ thuộc vào nhiều service.

Với các lời gọi tuần tự, latency tổng có thể gần bằng tổng latency từng bước cộng overhead mạng. Nếu các lời gọi chạy song song, thời gian chờ vẫn bị chi phối bởi dependency chậm nhất và việc quản lý timeout/cancellation phức tạp hơn.

Một chuỗi đồng bộ không tự động là distributed monolith. Có thể cần đồng bộ khi caller cần kết quả để quyết định bước tiếp theo. Dấu hiệu đáng lo là các service bị buộc phải sẵn sàng cùng lúc cho những capability có thể tách khỏi request chính, hoặc thay đổi nội bộ một service làm toàn bộ call chain phải đổi.

### 3.2. Sự cố lan truyền

Nếu một service chậm, caller có thể giữ connection, thread hoặc worker lâu hơn. Khi nhiều service gọi nối tiếp, tải và timeout có thể lan truyền:

~~~mermaid
flowchart TD
    A[Checkout chờ Pricing] --> B[Pricing chờ Catalog]
    B --> C[Catalog chậm]
    C --> D[Request giữ tài nguyên]
    D --> E[Checkout backlog tăng]
    E --> F[Gateway timeout]
~~~

Một sự cố cục bộ có thể trở thành sự cố diện rộng khi thiếu:

- Timeout có deadline tổng.
- Circuit breaker.
- Bulkhead hoặc giới hạn concurrency.
- Retry có backoff và giới hạn.
- Fallback an toàn.
- Queue cho công việc có thể trì hoãn.
- Giám sát latency và dependency health.

Resilience patterns giúp giảm tác động runtime, nhưng không thay thế việc sửa ranh giới nghiệp vụ nếu các service vẫn phải biết quá nhiều về nhau.

### 3.3. Đo độ sâu và mức fan-out của request

Với các luồng quan trọng, ghi nhận:

- Số service tham gia một request.
- Độ sâu call chain đồng bộ.
- Số lời gọi fan-out từ mỗi service.
- Tỷ lệ request thất bại do dependency.
- Latency p95/p99 của từng dependency.
- Tỷ lệ timeout, retry và circuit open.
- Tỷ lệ request có thể hoàn tất dù một capability tùy chọn lỗi.

Distributed tracing giúp dựng call graph thực tế. Cần phân biệt lời gọi bắt buộc với lời gọi hỗ trợ; một request có nhiều span không đồng nghĩa tất cả span đều là coupling không cần thiết.

### 3.4. Phân biệt request-response với workflow nghiệp vụ

Nếu checkout phải nhận quyết định authorization trước khi xác nhận thanh toán, lời gọi đồng bộ hoặc request-response có thể là hợp lý. Nếu checkout chỉ cần thông báo rằng đơn đã xác nhận để analytics cập nhật báo cáo, việc chờ analytics hoàn tất trong request chính thường không cần thiết.

Câu hỏi quan trọng là kết quả của dependency có phải điều kiện để caller hoàn tất nghiệp vụ hay chỉ là tác vụ theo sau.

## 4. Nhận diện coupling qua quyền sở hữu dữ liệu

### 4.1. Nhiều service cùng ghi vào một database schema

Một hệ thống có nhiều service nhưng tất cả cùng ghi trực tiếp vào các bảng chung thường có data coupling mạnh.

~~~mermaid
flowchart TD
    ORDER[Order Service] --> DB[(Shared Database)]
    CHECKOUT[Checkout Service] --> DB
    REPORT[Reporting Service] --> DB
    SUPPORT[Support Service] --> DB
~~~

Khi Order đổi schema, Checkout hoặc Support có thể hỏng dù API của Order không thay đổi. Một service có thể vô tình bỏ qua validation hoặc invariant của owner khi ghi trực tiếp vào bảng.

Dùng chung database server không nhất thiết là vấn đề. Có thể nhiều database/schema độc lập cùng chạy trên một cụm hạ tầng. Điều cần tránh là nhiều service cùng sở hữu và thay đổi cùng dữ liệu nghiệp vụ mà không có owner rõ.

### 4.2. Phân biệt shared infrastructure với shared data ownership

Các trường hợp:

- **Shared infrastructure:** nhiều service dùng cùng cluster database nhưng mỗi service có schema và quyền ghi riêng. Đây là chia sẻ hạ tầng.
- **Shared read model có kiểm soát:** một consumer đọc projection hoặc replica được công bố cho mục đích cụ thể. Đây có thể là hợp đồng đọc hợp lệ.
- **Shared write ownership:** nhiều service trực tiếp ghi vào cùng bảng hoặc cùng aggregate. Đây là dấu hiệu rủi ro cao.
- **Database-as-integration:** service khác truy vấn bảng nội bộ để lấy dữ liệu thay vì dùng API/event contract. Đây là coupling vào persistence model.

Một service nên là owner của dữ liệu và bất biến nghiệp vụ mà nó chịu trách nhiệm. Consumer cần dữ liệu nên dùng API, event hoặc read model được thiết kế rõ.

### 4.3. Dấu hiệu schema coupling

- Consumer import tên bảng, column hoặc ORM entity của service khác.
- Migration của một service làm service khác lỗi.
- Một thay đổi column yêu cầu nhiều service deploy cùng lúc.
- Có nhiều service ghi cùng một aggregate.
- Consumer tự join bảng nội bộ của producer.
- Không thể xác định ai chịu trách nhiệm sửa dữ liệu không hợp lệ.

Khi thấy các dấu hiệu này, hãy lập bản đồ read/write theo service, xác định owner và tìm cách chuyển giao tiếp sang contract hoặc projection.

## 5. Nhận diện coupling qua tổ chức và vận hành

### 5.1. Nhiều service nhưng một nhóm phải hiểu tất cả

Một nhóm có thể sở hữu nhiều service, điều đó không tự động sai. Tuy nhiên, nếu mọi thay đổi đều cần một số ít người hiểu toàn bộ call graph, schema và quy trình release, ranh giới trách nhiệm chưa giúp giảm tải phối hợp.

Dấu hiệu:

- Không có owner rõ cho API hoặc dữ liệu.
- Một team phải review mọi thay đổi ở nhiều service.
- Các nhóm không thể deploy khi team khác vắng mặt.
- Incident cần nhiều nhóm cùng tham gia để tìm một lỗi đơn giản.
- Runbook không chỉ rõ service nào chịu trách nhiệm cho capability.

### 5.2. Team boundary và service boundary không khớp

Nếu mỗi service thuộc một team khác nhau nhưng mọi thay đổi đều cần nhiều team cùng sửa, hệ thống có thể đang tối ưu theo sơ đồ tổ chức thay vì capability nghiệp vụ.

Ngược lại, nhiều service cùng một team có thể vẫn có ranh giới tốt nếu dữ liệu, contract và deploy độc lập. Số team không quyết định coupling, nhưng chi phí phối hợp giữa team là một bằng chứng thực tế cần đo.

### 5.3. Vận hành phải điều phối mọi service cùng lúc

Các dấu hiệu khác:

- Một incident thường ảnh hưởng nhiều service do dependency chain.
- Rollback một service gây lỗi vì service khác đã đổi schema.
- Scale một capability buộc phải scale cả nhóm service.
- Một service không thể chạy test hoặc local development nếu toàn hệ thống không khởi động.
- Health check phụ thuộc vào tất cả downstream service, khiến service bị đánh dấu unhealthy dù capability cốt lõi vẫn hoạt động.

Health check nên phản ánh khả năng phục vụ trách nhiệm chính của service. Dependency tùy chọn có thể được quan sát riêng thay vì làm readiness của toàn service thất bại.

## 6. Ví dụ thực tế: hệ thống đặt hàng có vẻ là microservices

### 6.1. Kiến trúc ban đầu

Giả sử hệ thống có các service:

- Checkout Service.
- Customer Service.
- Pricing Service.
- Inventory Service.
- Payment Service.
- Order Service.
- Notification Service.

Mỗi service có container và pipeline riêng. Tuy nhiên, Checkout đọc trực tiếp customer schema, Pricing truy vấn bảng sản phẩm của Catalog, Order đọc bảng inventory để kiểm tra trạng thái, còn Notification đọc bảng Order để dựng nội dung email.

~~~mermaid
flowchart TD
    CHECKOUT[Checkout] --> CUSTOMER[Customer]
    CHECKOUT --> PRICING[Pricing]
    CHECKOUT --> INVENTORY[Inventory]
    CHECKOUT --> PAYMENT[Payment]
    CHECKOUT --> ORDER[Order]
    ORDER --> NOTIFY[Notification]
    CHECKOUT -. direct SQL .-> CUSTOMERDB[(Customer DB)]
    PRICING -. direct SQL .-> CATALOGDB[(Catalog DB)]
    ORDER -. direct SQL .-> INVENTORYDB[(Inventory DB)]
    NOTIFY -. direct SQL .-> ORDERDB[(Order DB)]
~~~

Các service có endpoint riêng nhưng consumer vẫn phụ thuộc vào database schema và thứ tự triển khai. Thay đổi một field trong Customer có thể cần sửa Checkout; thay đổi Order table có thể cần sửa Notification.

### 6.2. Một thay đổi nhỏ cho thấy coupling

Product muốn thêm chính sách giao hàng theo vùng. Để phát hành, team phải:

1. Thêm field vào Customer database.
2. Sửa Checkout để đọc field mới.
3. Sửa Pricing để tính phí.
4. Sửa Order để lưu kết quả.
5. Sửa Notification để hiển thị phí.
6. Sửa Reporting để phân nhóm doanh thu.
7. Deploy theo thứ tự để tránh consumer đọc schema chưa có.

Đây là bằng chứng release và data coupling. Nếu một thay đổi thuộc chính sách phí giao hàng buộc nhiều service sửa representation nội bộ, ranh giới capability chưa rõ.

### 6.3. Hướng cải thiện

Có thể xác định:

- Customer Service sở hữu hồ sơ khách hàng và công bố địa chỉ theo contract.
- Pricing Service sở hữu quy tắc tính phí theo vùng và trả một quote có thời hạn.
- Order Service sở hữu snapshot các điều kiện được chấp nhận tại thời điểm đặt hàng.
- Checkout điều phối quy trình và lưu trạng thái theo hợp đồng.
- Notification nhận OrderConfirmed event hoặc query qua API công khai, không đọc bảng nội bộ.
- Reporting dùng event/projection riêng phù hợp với nhu cầu báo cáo.

~~~mermaid
flowchart TD
    CHECKOUT[Checkout] --> CUSTOMERAPI[Customer Contract]
    CHECKOUT --> PRICINGAPI[Pricing Contract]
    CHECKOUT --> INVENTORYAPI[Inventory Contract]
    CHECKOUT --> PAYMENTAPI[Payment Contract]
    CHECKOUT --> ORDERAPI[Order Contract]
    ORDERAPI --> EVENT[OrderConfirmed Event]
    EVENT --> NOTIFY[Notification Consumer]
    EVENT --> REPORT[Reporting Projection]
~~~

Hướng này không loại bỏ mọi phối hợp. Checkout vẫn cần các bước bắt buộc để xác nhận đơn. Điểm cải thiện là consumer không truy cập dữ liệu nội bộ, tác vụ theo sau không chặn request chính và các contract có thể tiến hóa theo chính sách tương thích.

## 7. Phân biệt distributed monolith với workflow phân tán hợp lệ

### 7.1. Workflow có nhiều bước bắt buộc vẫn có thể đúng

Một giao dịch đặt hàng có thể cần:

- Giữ hàng.
- Authorize payment.
- Tạo order.
- Xác nhận trạng thái.

Các bước này có quan hệ nghiệp vụ. Nếu một bước thất bại, workflow cần retry, từ chối hoặc compensation. Đây là orchestration có chủ đích, không tự động là distributed monolith.

Điều quan trọng là workflow có owner hoặc process manager rõ, trạng thái có thể quan sát, mỗi service giữ dữ liệu riêng và contract không làm lộ implementation.

### 7.2. Dùng Saga hoặc Process Manager khi quy trình kéo dài

Một saga theo dõi các bước và hành động bù:

~~~mermaid
stateDiagram-v2
    [*] --> RESERVING
    RESERVING --> AUTHORIZING: Reservation succeeded
    RESERVING --> REJECTED: Reservation rejected
    AUTHORIZING --> CONFIRMING: Payment authorized
    AUTHORIZING --> RELEASING: Payment failed
    CONFIRMING --> COMPLETED: Order confirmed
    CONFIRMING --> COMPENSATING: Confirmation failed
    RELEASING --> FAILED: Reservation released
    COMPENSATING --> MANUAL_REVIEW: Compensation unresolved
    COMPENSATING --> FAILED: Compensation completed
~~~

Mỗi bước cần idempotency, deadline và trạng thái phục hồi. Saga không làm quy trình thành atomic transaction; nó quản lý các kết quả từng phần và thao tác bù.

### 7.3. Event-driven không tự động có nghĩa coupling thấp

Một hệ thống phát event nhưng consumer phụ thuộc vào schema không version, yêu cầu mọi consumer deploy cùng lúc hoặc có nhiều event nội bộ bị lộ vẫn có thể coupling chặt.

Event contract cần:

- Ý nghĩa nghiệp vụ rõ.
- Producer và consumer ownership.
- Schema evolution policy.
- Quy tắc xử lý field không biết.
- Idempotency và duplicate handling.
- Retry, dead-letter và replay.
- Correlation/causation ID.
- Quan sát lag và trạng thái consumer.

Chuyển HTTP call thành event mà không định nghĩa semantics và failure handling có thể chỉ chuyển coupling sang một hình thức khó debug hơn.

### 7.4. Đồng bộ không phải lúc nào cũng xấu

Một query cần dữ liệu hiện tại hoặc một quyết định authorization có thể cần request-response. Hãy đánh giá:

- Caller có thực sự cần kết quả ngay không?
- Dependency có phải điều kiện nghiệp vụ bắt buộc không?
- Có thể dùng dữ liệu đã xác nhận hoặc read model không?
- Có deadline tổng và failure behavior không?
- Có thể giữ contract tương thích khi implementation thay đổi không?

Mục tiêu là giảm coupling không cần thiết, không phải loại bỏ mọi lời gọi đồng bộ.

## 8. Bộ bằng chứng để xác định distributed monolith

Không nên dựa vào một chỉ số duy nhất. Thu thập bằng chứng từ thay đổi, runtime, dữ liệu, test và tổ chức.

### 8.1. Change và release evidence

| Câu hỏi | Nguồn bằng chứng |
|---|---|
| Một thay đổi thường sửa bao nhiêu service? | Pull request, commit, issue |
| Có cần deploy đồng thời không? | Release pipeline, deployment history |
| Consumer có phải chờ producer không? | Rollout plan, compatibility policy |
| Rollback có độc lập không? | Incident và rollback records |
| Breaking change có thường xuyên không? | API/schema version history |

### 8.2. Runtime evidence

| Câu hỏi | Nguồn bằng chứng |
|---|---|
| Một request đi qua bao nhiêu service? | Distributed trace |
| Dependency nào làm tăng latency? | Span duration, p95/p99 |
| Lỗi có lan truyền không? | Error trace, timeout, circuit state |
| Service nào thực sự bắt buộc? | Failure injection, fallback test |
| Retry có làm tăng tải không? | Retry count, queue depth |

### 8.3. Data ownership evidence

| Câu hỏi | Nguồn bằng chứng |
|---|---|
| Service nào sở hữu bảng hoặc aggregate? | Schema owner, repository mapping |
| Ai đang ghi vào bảng? | Query logs, database permissions |
| Consumer có truy cập bảng nội bộ không? | SQL search, connection identity |
| Migration ảnh hưởng service nào? | Migration history, deployment plan |
| Có dữ liệu bị sao chép không kiểm soát không? | Data lineage, sync jobs |

### 8.4. Test và team evidence

- Test của một service có cần dựng toàn bộ stack không?
- Có contract test riêng cho producer/consumer không?
- Team nào sở hữu từng capability và API?
- Có thay đổi nào phải chờ nhiều team review?
- Incident có thể được xử lý bởi owner của service không?
- Có runbook và dashboard theo service boundary không?

Kết hợp nhiều nguồn giúp tránh nhầm một quyết định kỹ thuật hợp lý với coupling mang tính hệ thống.

## 9. Ma trận đánh giá mức độ coupling

Có thể dùng ma trận định tính để tổng hợp:

| Chiều đánh giá | Ít coupling | Cần xem xét | Coupling cao |
|---|---|---|---|
| Change | Thay đổi thường nằm trong một owner | Một số thay đổi cần consumer cập nhật | Hầu hết thay đổi phải sửa nhiều service |
| Release | Có thể deploy tương thích độc lập | Có đợt phối hợp theo kế hoạch | Thường phải deploy đồng thời hoặc theo chuỗi |
| Runtime | Dependency bắt buộc được giới hạn | Một số request có fan-out lớn | Call chain sâu, lỗi lan rộng |
| Data | Owner ghi dữ liệu, consumer dùng contract | Có shared read model cần quản lý | Nhiều service ghi/đọc bảng nội bộ chung |
| Contract | Versioning và compatibility rõ | Có breaking change cần điều phối | Contract thay đổi đồng thời, không có transition |
| Test | Có unit/contract/integration theo boundary | Một số test cần nhiều service | Test thay đổi nhỏ phải dựng toàn hệ thống |
| Team | Ownership và on-call rõ | Có vùng trách nhiệm giao nhau | Mọi thay đổi/incident cần nhiều team cùng xử lý |

Ma trận này hỗ trợ thảo luận, không phải một chuẩn chấm điểm tuyệt đối. Ghi lại ví dụ cụ thể cho từng nhận định và xem xu hướng theo thời gian.

## 10. Hướng xử lý theo nguyên nhân

### 10.1. Nếu ranh giới nghiệp vụ chưa ổn định, cân nhắc modular monolith

Không phải mọi module cần deploy độc lập. Nếu các capability luôn thay đổi cùng nhau, cùng một team sở hữu và chưa có lý do rõ để tách runtime, modular monolith có thể đơn giản hơn.

Một modular monolith tốt vẫn có:

- Module ownership.
- Public API rõ.
- Dependency direction được kiểm soát.
- Không truy cập trực tiếp state nội bộ của module khác.
- Architecture tests.
- Test theo module và integration boundary.

Có thể giữ một đơn vị triển khai trong khi cải thiện ranh giới code. Chỉ tách service khi lợi ích về ownership, scale, reliability hoặc release independence đủ lớn.

### 10.2. Nếu consumer phụ thuộc vào schema, chuyển sang contract

- Xác định service owner của dữ liệu.
- Công bố API hoặc event contract phù hợp.
- Chuyển consumer khỏi query bảng nội bộ.
- Dùng DTO/read model cho nhu cầu đọc.
- Bổ sung versioning và compatibility policy.
- Thu hồi quyền ghi trực tiếp vào schema của owner.

Việc chuyển đổi có thể cần giai đoạn song song. Theo dõi consumer còn dùng schema cũ trước khi loại bỏ.

### 10.3. Nếu release coupling cao, dùng expand-and-contract

Một thay đổi schema hoặc API có thể được triển khai theo giai đoạn:

1. **Expand:** thêm field/API mới theo hướng tương thích.
2. **Dual support:** producer hỗ trợ cả contract cũ và mới trong thời gian chuyển đổi.
3. **Migrate consumers:** cập nhật consumer từng nhóm.
4. **Observe:** xác nhận consumer cũ không còn sử dụng.
5. **Contract:** loại bỏ field/API cũ trong một release riêng.

Không xóa field cũ ngay khi producer đã có field mới. Consumer có thể chưa được nâng cấp hoặc có nhiều phiên bản đang chạy đồng thời.

### 10.4. Nếu runtime coupling cao, giảm dependency bắt buộc

- Đặt timeout theo deadline tổng.
- Giới hạn fan-out và concurrency.
- Dùng circuit breaker và bulkhead.
- Tách tác vụ tùy chọn sang queue/event.
- Dùng cache/read model khi freshness cho phép.
- Trả partial response có trạng thái rõ nếu nghiệp vụ chấp nhận.
- Có fallback an toàn và trạng thái UNKNOWN khi kết quả chưa xác định.

Không chuyển một bước bắt buộc sang bất đồng bộ chỉ để giảm latency. Nếu caller cần kết quả để bảo vệ bất biến, giữ nó trong workflow nhưng làm failure semantics rõ.

### 10.5. Nếu team coupling cao, làm rõ ownership

- Gán owner cho capability, dữ liệu và contract.
- Xác định người chịu trách nhiệm khi API thay đổi.
- Tạo quy trình thông báo deprecation.
- Xây runbook và dashboard theo service.
- Cho phép owner deploy và rollback trong compatibility window.
- Giảm các thay đổi phải được một nhóm trung tâm phê duyệt.

Thay đổi cấu trúc team mà không thay đổi quyền sở hữu dữ liệu và hợp đồng thường không giải quyết được coupling kỹ thuật.

## 11. Tránh các phản ứng sai khi phát hiện distributed monolith

### 11.1. Không tách thêm service chỉ để giảm kích thước service

Tách một service thành năm service mới có thể tăng số network hop, deploy unit và failure mode mà không giảm coupling. Hãy xác định capability và owner trước khi tách.

### 11.2. Không chuyển mọi lời gọi thành event

Event phù hợp cho thông báo một sự kiện đã xảy ra hoặc tác vụ bất đồng bộ có thể xử lý sau. Nó không thay thế mọi request-response hoặc command cần kết quả.

### 11.3. Không tạo một shared database lớn hơn để đồng bộ nhanh

Một database chung có thể đơn giản hóa truy vấn trước mắt nhưng làm mất quyền sở hữu dữ liệu. Nếu cần read model chung, hãy công bố schema và semantics rõ, đồng thời giữ một writer owner.

### 11.4. Không tạo API facade chỉ để che nhiều dependency

Một gateway hoặc orchestration service có thể gom nhiều lời gọi nhưng vẫn tạo coupling nếu nó phụ thuộc vào mọi implementation và thay đổi theo tất cả consumer. Facade cần có trách nhiệm nghiệp vụ và hợp đồng rõ.

### 11.5. Không đặt chỉ tiêu độc lập tuyệt đối

Service không thể độc lập với mọi thứ. Một workflow có quan hệ nghiệp vụ thật sẽ cần phối hợp. Mục tiêu là mỗi dependency có lý do, owner và failure behavior rõ ràng, đồng thời consumer không bị buộc biết chi tiết không thuộc hợp đồng.

## 12. Quy trình đánh giá một hệ thống đang nghi distributed monolith

Có thể thực hiện một đợt đánh giá có phạm vi:

1. **Chọn capability:** bắt đầu từ một luồng nghiệp vụ có nhiều service hoặc thường xuyên phải phối hợp release.
2. **Vẽ runtime flow:** ghi các lời gọi đồng bộ, event, queue và dependency bắt buộc.
3. **Vẽ data ownership:** xác định service sở hữu từng aggregate, bảng và read model.
4. **Lấy change sample:** xem một tập thay đổi gần đây và ghi số service/team phải tham gia.
5. **Lấy release sample:** kiểm tra deploy order, rollback và compatibility window.
6. **Đo runtime:** xem trace, latency, timeout, retry, circuit breaker và failure propagation.
7. **Kiểm tra contract:** tìm API/schema version, consumer compatibility và direct database access.
8. **Đánh giá test:** xem thay đổi nhỏ cần dựng bao nhiêu service và boundary nào thiếu contract test.
9. **Xác định nguyên nhân:** change coupling, data coupling, runtime coupling, ownership hay release policy.
10. **Chọn một ranh giới để cải thiện:** ưu tiên nơi có tác động lớn và có owner sẵn sàng.
11. **Thay đổi tăng dần:** contract trước, migrate consumer, quan sát, rồi mới loại bỏ đường cũ.
12. **Đo lại:** so sánh coordination rate, release independence, call chain và failure impact.

Không cần tái kiến trúc toàn bộ hệ thống cùng lúc. Một boundary được cải thiện có thể cung cấp bằng chứng và cách làm cho các capability tiếp theo.

## 13. Kiểm thử tính độc lập sau refactor

### 13.1. Contract test

Kiểm tra producer vẫn đáp ứng schema và semantics đã công bố; consumer có thể xử lý phiên bản contract được hỗ trợ. Với event, kiểm tra schema evolution, field optional và unknown field behavior.

### 13.2. Consumer-driven contract

Consumer có thể công bố những phần API mà nó thực sự dùng. Producer chạy contract test để đảm bảo thay đổi không phá vỡ consumer đã đăng ký. Cách này giúp nhận diện consumer thực tế và giảm việc giữ API không còn dùng.

### 13.3. Architecture test

Tự động kiểm tra:

- Domain không import adapter hoặc vendor SDK.
- Module không truy cập package nội bộ của module khác.
- Không tạo dependency cycle bị cấm.
- Consumer không phụ thuộc vào persistence entity của service khác.
- Dependency chỉ đi qua public API được cho phép.

### 13.4. Failure injection và resilience test

Mô phỏng:

- Một service downstream timeout.
- Một consumer ngừng nhận event.
- Broker tạm thời không sẵn sàng.
- Một dependency trả lỗi rate limit.
- Một service phục hồi sau khi caller đã retry.
- Một message được giao lại.

Xác nhận lỗi được cô lập, trạng thái có thể quan sát và không tạo side effect trùng.

### 13.5. Deployment compatibility test

Chạy các tổ hợp phiên bản được hỗ trợ:

- Producer mới với consumer cũ.
- Producer cũ với consumer mới.
- Schema mới với consumer bỏ qua field chưa biết.
- Rollback producer trong khi consumer vẫn đang chạy phiên bản mới.

Không phải mọi tổ hợp đều phải được hỗ trợ vô thời hạn. Nhưng compatibility window phải được định nghĩa và kiểm thử.

## 14. Các chỉ số theo dõi sau cải thiện

| Chỉ số | Ý nghĩa |
|---|---|
| Change coordination rate | Tỷ lệ thay đổi phải sửa nhiều service |
| Coordinated deployment rate | Tỷ lệ release cần deploy đồng thời |
| Independent rollback rate | Khả năng rollback một service riêng |
| Synchronous call depth | Độ sâu call chain trong request |
| Dependency failure contribution | Tỷ lệ lỗi request do downstream |
| Shared-write count | Số service có quyền ghi vào dữ liệu ngoài ownership |
| Contract breaking frequency | Tần suất breaking change |
| Consumer migration time | Thời gian consumer chuyển sang contract mới |
| Cross-team review count | Số team cần tham gia một thay đổi |
| Incident blast radius | Số capability/service bị ảnh hưởng bởi một lỗi |

Các chỉ số này cần được theo dõi cùng với SLA, latency, chất lượng nghiệp vụ và chi phí vận hành. Giảm số lời gọi hoặc số service thay đổi không có ý nghĩa nếu hệ thống trở nên khó hiểu hoặc mất khả năng bảo vệ bất biến.

## 15. Checklist nhận diện distributed monolith

- [ ] Một thay đổi nhỏ có thường xuyên phải sửa nhiều service không?
- [ ] Các service có phải deploy đồng thời hoặc theo một thứ tự cố định không?
- [ ] Consumer có phụ thuộc vào database schema hoặc ORM entity nội bộ của service khác không?
- [ ] Có nhiều service cùng ghi vào một aggregate hoặc bảng nghiệp vụ không?
- [ ] Request có call chain đồng bộ sâu hoặc fan-out lớn không?
- [ ] Lỗi một dependency có lan rộng sang capability không liên quan không?
- [ ] Service có thể rollback và chạy với phiên bản consumer được hỗ trợ không?
- [ ] Contract có versioning, deprecation và compatibility window không?
- [ ] Event có semantics, idempotency, retry và replay rõ không?
- [ ] Mỗi service có owner dữ liệu, API và vận hành không?
- [ ] Test thay đổi nhỏ có cần dựng gần như toàn bộ hệ thống không?
- [ ] Có bằng chứng từ pull request, release, trace và incident thay vì chỉ dựa vào sơ đồ kiến trúc không?
- [ ] Đã cân nhắc modular monolith nếu chưa có nhu cầu deploy độc lập chưa?
- [ ] Có một kế hoạch cải thiện boundary tăng dần và đo lại kết quả không?

**Kết luận:** Distributed monolith xuất hiện khi các service đã tách về triển khai nhưng vẫn phải phối hợp chặt về thay đổi, release, dữ liệu hoặc runtime. Hãy nhận diện bằng lịch sử thay đổi, deploy, dependency trace, quyền ghi dữ liệu và khả năng phục hồi. Phân biệt workflow phân tán có phối hợp nghiệp vụ hợp lệ với coupling do contract hoặc ownership kém rõ. Khi cần cải thiện, hãy sửa đúng nguyên nhân: làm rõ owner và contract, tách quyền sở hữu dữ liệu, giảm dependency đồng bộ không bắt buộc, bổ sung compatibility và resilience; hoặc giữ hệ thống ở dạng modular monolith nếu đó là ranh giới đơn giản và phù hợp hơn. Mục tiêu là giảm phối hợp bắt buộc và tác động dây chuyền thực tế, không phải đạt một số lượng service nhất định.

