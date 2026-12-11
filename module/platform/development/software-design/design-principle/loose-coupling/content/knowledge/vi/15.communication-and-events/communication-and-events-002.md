# Thiết kế sự kiện diễn đạt điều đã xảy ra trong nghiệp vụ

## Mục tiêu

Trong một hệ thống có nhiều thành phần, một thành phần thường cần thông báo cho thành phần khác biết rằng trạng thái nghiệp vụ đã thay đổi. Nếu bên phát phải gọi trực tiếp từng bên nhận, nó sẽ biết quá nhiều về cấu trúc hệ thống, thời điểm hoạt động và cách triển khai của các consumer. Một thay đổi trong danh sách consumer có thể buộc bên phát phải sửa và triển khai lại.

Sự kiện nghiệp vụ (business event) cung cấp một hợp đồng giao tiếp khác: nó diễn đạt **một điều đã xảy ra** trong miền nghiệp vụ. Bên phát công bố sự kiện theo một hợp đồng có ý nghĩa; các consumer quan tâm có thể tiếp nhận và phản ứng độc lập. Ví dụ, `OrderPlaced` diễn đạt rằng một đơn hàng đã được đặt thành công. Nó không yêu cầu một consumer cụ thể phải làm gì.

Cách diễn đạt này rất quan trọng. Sự kiện mô tả sự thật đã xảy ra, còn command mô tả ý định hoặc yêu cầu cần thực hiện. Khi giữ được ranh giới đó, các thành phần có thể cộng tác qua thông tin nghiệp vụ rõ ràng mà không cần phụ thuộc trực tiếp vào nhau.

Bài học này giải thích cách đặt tên, chọn payload, xác định quyền sở hữu, công bố và tiến hóa sự kiện. Trọng tâm là thiết kế sự kiện như một hợp đồng ổn định, có ngữ nghĩa rõ ràng và giúp giảm liên kết giữa bên phát với các consumer.

Sau bài học, bạn có thể:

- Phân biệt event, command, query và trạng thái hiện tại.
- Đặt tên sự kiện dưới dạng sự thật nghiệp vụ đã xảy ra.
- Chọn payload đủ để consumer hiểu sự kiện mà không làm lộ toàn bộ mô hình nội bộ.
- Phân biệt domain event với integration event.
- Xác định thời điểm phát sự kiện, định danh, thứ tự và metadata cần thiết.
- Thiết kế consumer xử lý sự kiện lặp, đến trễ hoặc sai thứ tự.
- Giữ hợp đồng sự kiện tương thích khi schema và nghiệp vụ thay đổi.

## 1. Sự kiện diễn đạt sự thật đã xảy ra

Một sự kiện trả lời câu hỏi: **Điều gì đã xảy ra trong nghiệp vụ?** Nó mô tả một sự thật mà bên phát có thể xác nhận tại một thời điểm.

Ví dụ:

- `OrderPlaced`: một đơn hàng đã được đặt.
- `PaymentAuthorized`: một khoản thanh toán đã được cấp phép.
- `StockReserved`: một lượng hàng đã được giữ.
- `InvoiceIssued`: một hóa đơn đã được phát hành.
- `ShipmentDispatched`: một lô hàng đã được gửi đi.
- `CustomerAddressChanged`: địa chỉ của khách hàng đã thay đổi.

Tên sự kiện thường dùng thì quá khứ hoặc cách diễn đạt thể hiện kết quả đã hoàn tất. Tên này giúp người đọc hiểu rằng sự kiện là một sự thật nghiệp vụ, không phải lời yêu cầu thực hiện hành động.

Ví dụ, `OrderPlaced` nói rằng đơn hàng đã được đặt. Consumer có thể dùng sự kiện đó để gửi email xác nhận, cập nhật read model, ghi nhận phân tích hoặc khởi động một quy trình khác. Bên phát không cần biết consumer nào sẽ làm việc gì.

Một sự kiện cần có ý nghĩa độc lập với một công nghệ cụ thể. Tên `KafkaMessageReceived` mô tả cách truyền tải; `OrderPlaced` mô tả sự thật nghiệp vụ. Có thể đổi broker hoặc giao thức mà không phải đổi ý nghĩa sự kiện.

## 2. Phân biệt event, command, query và state

Bốn khái niệm thường xuất hiện cùng nhau nhưng có mục đích khác nhau:

| Khái niệm | Câu hỏi trả lời | Ví dụ | Ý nghĩa |
|---|---|---|---|
| Command | Muốn hệ thống làm gì? | `PlaceOrder` | Yêu cầu hoặc ý định cần được xử lý |
| Event | Điều gì đã xảy ra? | `OrderPlaced` | Sự thật đã được xác nhận |
| Query | Muốn biết điều gì? | `GetOrderSummary` | Yêu cầu đọc thông tin |
| State | Hiện tại đối tượng đang ở trạng thái nào? | `OrderStatus=PLACED` | Biểu diễn trạng thái tại một thời điểm |

Luồng đơn giản:

~~~mermaid
flowchart LR
    C[PlaceOrder command] --> H[Order handler]
    H --> V[Validate and save order]
    V --> E[OrderPlaced event]
    E --> N[Notification consumer]
    E --> R[Read model consumer]
    E --> A[Analytics consumer]
~~~

Command có thể bị từ chối. Nếu kiểm tra tồn kho thất bại, `PlaceOrder` không tạo ra sự thật `OrderPlaced`. Thay vào đó, hệ thống có thể trả kết quả từ chối hoặc công bố một sự kiện khác nếu miền nghiệp vụ cần ghi nhận việc từ chối.

Không nên phát `OrderPlaced` ngay khi nhận command. Sự kiện chỉ được công bố sau khi điều kiện nghiệp vụ đã được thỏa mãn và trạng thái tương ứng được xác nhận theo hợp đồng.

Query yêu cầu dữ liệu hiện tại; nó không ra lệnh thay đổi. State mô tả trạng thái đang được lưu. Event mô tả một thay đổi hoặc sự thật đã xảy ra. Một sự kiện có thể được dùng để cập nhật state của consumer, nhưng bản thân event không phải snapshot đầy đủ của đối tượng.

## 3. Đặt tên theo sự thật nghiệp vụ, không theo thao tác kỹ thuật

Tên sự kiện cần mô tả kết quả có ý nghĩa trong miền. Một số ví dụ:

| Tên chưa rõ hoặc mang tính mệnh lệnh | Tên sự kiện rõ hơn | Vì sao |
|---|---|---|
| `CreateOrder` | `OrderCreated` hoặc `OrderPlaced` | Phân biệt thao tác yêu cầu với kết quả đã xảy ra |
| `SendEmail` | `WelcomeEmailRequested` hoặc `CustomerRegistered` | Gửi email là hành động của consumer; đăng ký là sự thật nghiệp vụ |
| `UpdateStatus` | `OrderStatusChanged` | Nêu rõ điều gì đã thay đổi |
| `ProcessPayment` | `PaymentAuthorized` hoặc `PaymentCaptured` | Phân biệt các giai đoạn thanh toán |
| `HandleShipment` | `ShipmentDispatched` | Diễn đạt kết quả vận chuyển |
| `DataChanged` | `CustomerAddressChanged` | Xác định đối tượng và sự thay đổi cụ thể |

Không phải mọi event đều cần dùng hậu tố `Created` hoặc `Changed`. Hãy chọn thuật ngữ quen thuộc của miền. Ví dụ, `OrderPlaced` có thể chính xác hơn `OrderCreated` nếu “đặt hàng” là một sự kiện nghiệp vụ riêng sau khi giỏ hàng được xác nhận.

Tránh tên quá chung như `SomethingHappened`, `DataUpdated` hoặc `ProcessCompleted`. Consumer sẽ phải đọc nhiều trường hoặc dựa vào kiến thức ngoài hợp đồng để hiểu sự kiện nói về điều gì.

Cũng tránh tên gắn với một consumer như `SendWarehouseEmail`. Sự kiện nên phản ánh điều xảy ra trong miền, còn consumer quyết định phản ứng. Khi thêm một consumer mới, bên phát không cần đổi tên hay tạo sự kiện chỉ dành cho consumer đó.

## 4. Một sự kiện nên đại diện cho một sự thật có thể xác nhận

Một sự kiện tốt có phạm vi rõ. Nó không gộp nhiều sự thật độc lập chỉ vì chúng thường xảy ra cùng nhau.

Ví dụ, khi đơn hàng được đặt, hệ thống có thể phát `OrderPlaced`. Sau đó thanh toán được cấp phép và kho giữ hàng. Nếu các bước này có thể thành công hoặc thất bại độc lập, nên biểu diễn các kết quả riêng:

- `OrderPlaced`
- `PaymentAuthorized`
- `StockReserved`

Không nên phát một sự kiện `OrderFullyProcessed` nếu nó không có định nghĩa nghiệp vụ chính xác hoặc được phát trước khi mọi điều kiện hoàn tất. Tên quá rộng khiến consumer khó biết điều gì đã được xác nhận.

Ngược lại, không nên tạo sự kiện cho mọi thay đổi kỹ thuật nhỏ. Việc đổi tên biến, cập nhật cache hoặc thay chỉ mục cơ sở dữ liệu thường không phải sự thật nghiệp vụ cần công bố.

Hãy hỏi:

1. Một người hiểu nghiệp vụ có thể giải thích sự kiện này mà không cần biết kiến trúc không?
2. Sự kiện có một điều kiện rõ để xác định khi nào nó trở thành sự thật không?
3. Consumer có thể phản ứng độc lập mà không phải suy đoán ý nghĩa không?
4. Nếu một phần của quy trình thất bại, sự kiện này có còn đúng không?
5. Sự kiện có thể được phát lại hoặc đọc sau nhiều tháng mà vẫn hiểu được không?

## 5. Thiết kế payload đủ nghĩa và ổn định

Payload là dữ liệu mang theo sự kiện. Nó cần đủ để consumer hiểu sự thật và thực hiện trách nhiệm của mình, nhưng không nên sao chép toàn bộ aggregate hoặc entity nội bộ.

Ví dụ, `OrderPlaced` có thể chứa:

~~~java
public record OrderPlaced(
    UUID eventId,
    OrderId orderId,
    CustomerId customerId,
    Money total,
    Instant occurredAt,
    int orderVersion
) {}
~~~

Các trường này cung cấp định danh đơn hàng, khách hàng, tổng tiền, thời điểm sự kiện và phiên bản liên quan. Consumer gửi thông báo có thể dùng định danh để tra cứu thêm chi tiết nếu hợp đồng cho phép; consumer phân tích có thể dùng tổng tiền và thời điểm.

Một payload cần được đánh giá theo các câu hỏi:

- Consumer cần dữ liệu nào để xử lý đúng?
- Dữ liệu nào có thể tra cứu an toàn qua API của chủ sở hữu?
- Dữ liệu nào cần là snapshot vì giá trị hiện tại có thể đã khác lúc sự kiện xảy ra?
- Có trường nào chỉ phục vụ triển khai nội bộ và không nên công bố?
- Có dữ liệu cá nhân hoặc nhạy cảm nào cần loại bỏ hoặc giảm thiểu?
- Đơn vị, tiền tệ, múi giờ và quy tắc null có được định nghĩa rõ không?

Ví dụ, nếu sự kiện ghi nhận một khoản thanh toán đã được thu, số tiền và tiền tệ tại thời điểm thu có thể cần nằm trong payload. Nếu consumer chỉ tra cứu tổng tiền hiện tại của đơn hàng, nó có thể nhận một giá trị đã thay đổi sau đó và hiểu sai lịch sử.

### 5.1. Tránh gửi toàn bộ entity hoặc aggregate

Một thiết kế dễ gây liên kết chặt là serialize toàn bộ entity:

~~~java
record OrderPlaced(OrderEntity order) {}
~~~

Consumer khi đó có thể phụ thuộc vào cấu trúc nội bộ, lazy relationship, annotation ORM, trường riêng tư hoặc quy tắc serialization của bên phát. Khi aggregate thay đổi, nhiều consumer có thể bị ảnh hưởng dù họ chỉ cần một vài trường.

Thay vào đó, định nghĩa payload sự kiện riêng:

~~~java
record OrderPlaced(
    UUID eventId,
    String orderNumber,
    CustomerId customerId,
    Money total,
    Instant occurredAt
) {}
~~~

Payload sự kiện là hợp đồng trao đổi. Nó nên ổn định theo ngữ nghĩa nghiệp vụ và được quản lý độc lập với cấu trúc lưu trữ.

### 5.2. Tránh payload quá ít thông tin

Payload chỉ chứa một ID có thể buộc consumer gọi lại API nguồn cho mọi sự kiện. Điều này đôi khi phù hợp để bảo vệ dữ liệu nhạy cảm hoặc giảm trùng lặp, nhưng cũng có thể tạo coupling thời gian: consumer chỉ xử lý được khi API nguồn còn sẵn sàng và dữ liệu chưa bị thay đổi.

Hãy phân biệt dữ liệu cần để hiểu sự kiện tại thời điểm phát với dữ liệu chi tiết có thể truy vấn sau. Payload đủ nghĩa thường chứa các giá trị quan trọng cho sự thật lịch sử, còn dữ liệu dài hoặc nhạy cảm có thể được lấy qua một hợp đồng đọc riêng.

## 6. Phân biệt domain event và integration event

Domain event và integration event liên quan nhưng không nhất thiết là cùng một kiểu dữ liệu.

**Domain event** diễn đạt một sự thật trong mô hình miền, thường được dùng bên trong ranh giới của một domain hoặc bounded context. Nó có thể chứa kiểu miền và thuật ngữ phù hợp với mô hình nội bộ.

**Integration event** là hợp đồng được công bố cho hệ thống hoặc bounded context khác. Nó cần ổn định, có phiên bản và tránh làm lộ cấu trúc nội bộ của bên phát.

Ví dụ:

~~~java
// Domain event nội bộ
record OrderSubmitted(
    OrderId id,
    CustomerId customer,
    Money total
) {}

// Integration event công bố ra ngoài
record OrderPlacedV1(
    String eventId,
    String orderReference,
    String customerReference,
    long totalMinorUnits,
    String currency,
    Instant occurredAt
) {}
~~~

Một handler trong application có thể chuyển domain event thành integration event. Việc ánh xạ này cho phép miền nội bộ thay đổi tên kiểu, cấu trúc aggregate hoặc quy tắc mà không buộc consumer bên ngoài thay đổi theo.

Không phải hệ thống nào cũng cần hai lớp event. Với một ứng dụng nhỏ, một hợp đồng có thể đủ. Khi có nhiều bounded context hoặc consumer độc lập, việc tách event nội bộ khỏi event công bố giúp kiểm soát schema và quyền sở hữu tốt hơn.

## 7. Xác định ai sở hữu và được phép phát sự kiện

Sự kiện cần có một chủ sở hữu rõ ràng. Thông thường, thành phần sở hữu trạng thái nghiệp vụ cũng là nơi xác nhận và phát sự kiện về thay đổi đó.

Ví dụ, dịch vụ đơn hàng sở hữu trạng thái đơn. Nó có quyền xác nhận đơn đã được đặt và công bố `OrderPlaced`. Dịch vụ thông báo không nên tự phát `OrderPlaced` chỉ vì nó đã gửi email thành công. Email là kết quả của consumer, không phải nguồn sự thật về việc đặt hàng.

Quyền sở hữu rõ giúp trả lời:

- Thành phần nào có thẩm quyền xác nhận sự kiện?
- Điều kiện nghiệp vụ nào phải đúng trước khi phát?
- Thành phần nào chịu trách nhiệm về schema và tài liệu?
- Ai quyết định thay đổi có tương thích không?
- Khi sự kiện sai hoặc cần sửa, ai công bố sự kiện hiệu chỉnh?

Consumer có thể phát sự kiện riêng về kết quả do nó sở hữu. Ví dụ, sau khi nhận `OrderPlaced` và gửi email thành công, dịch vụ thông báo có thể công bố `NotificationDelivered` nếu việc giao thông báo là một sự thật mà các thành phần khác cần biết.

Không nên để nhiều thành phần cùng phát một sự kiện có cùng ý nghĩa nếu không có quy tắc phân quyền. Nhiều nguồn phát làm consumer khó xác định nguồn có thẩm quyền và có thể tạo bản ghi trùng lặp hoặc mâu thuẫn.

## 8. Phát sự kiện đúng thời điểm và tránh thông báo sự thật chưa được lưu

Một vấn đề quan trọng là thời điểm phát sự kiện so với thời điểm lưu trạng thái. Nếu hệ thống phát sự kiện trước khi giao dịch ghi dữ liệu thành công, consumer có thể nhận một sự thật mà nguồn không bao giờ lưu.

Ví dụ:

1. Dịch vụ đơn hàng tạo đơn.
2. Nó phát `OrderPlaced` ra broker.
3. Giao dịch cơ sở dữ liệu thất bại.
4. Consumer đã gửi email xác nhận dù đơn hàng không tồn tại.

Để tránh tình huống này, có thể dùng Transactional Outbox:

~~~mermaid
flowchart TD
    C[PlaceOrder command] --> T[Database transaction]
    T --> O[Save order]
    T --> B[Save outbox event]
    O --> COMMIT[Commit transaction]
    B --> COMMIT
    COMMIT --> P[Outbox publisher]
    P --> MQ[Message broker]
    MQ --> N[Consumers]
~~~

Trong cùng một giao dịch cơ sở dữ liệu, hệ thống lưu trạng thái nghiệp vụ và bản ghi outbox. Sau khi commit, publisher đọc outbox và gửi sự kiện đến broker. Như vậy, trạng thái và ý định công bố sự kiện được lưu nguyên tử trong cùng nguồn giao dịch.

Outbox publisher có thể gửi lại một sự kiện nếu không chắc broker đã nhận. Vì vậy, consumer vẫn cần idempotency. Outbox giảm nguy cơ mất sự kiện giữa commit và publish, nhưng không tự bảo đảm mỗi consumer chỉ nhận đúng một lần.

Nếu dùng một cơ chế khác, hợp đồng vẫn cần trả lời: khi ghi thất bại thì có sự kiện không? Khi publish thất bại thì sự kiện được lưu ở đâu? Có thể retry và phát lại như thế nào?

## 9. Định danh, thời điểm và thứ tự sự kiện

Sự kiện thường cần metadata để consumer nhận diện, sắp xếp và theo dõi.

Một phong bì sự kiện có thể gồm:

~~~java
record EventEnvelope<T>(
    UUID eventId,
    String eventType,
    int schemaVersion,
    Instant occurredAt,
    Instant publishedAt,
    String aggregateId,
    long aggregateVersion,
    String correlationId,
    String causationId,
    T payload
) {}
~~~

Ý nghĩa:

- `eventId`: định danh duy nhất của lần phát sự kiện, hỗ trợ phát hiện trùng.
- `eventType`: loại sự kiện, ví dụ `OrderPlaced`.
- `schemaVersion`: phiên bản cấu trúc hợp đồng.
- `occurredAt`: thời điểm sự thật nghiệp vụ xảy ra.
- `publishedAt`: thời điểm sự kiện được đưa ra hệ thống truyền tải.
- `aggregateId`: định danh thực thể hoặc aggregate liên quan.
- `aggregateVersion`: phiên bản trạng thái nguồn sau thay đổi.
- `correlationId`: liên kết các thông điệp cùng một quy trình.
- `causationId`: xác định thông điệp hoặc sự kiện dẫn đến sự kiện này.

Không phải event nào cũng cần mọi trường. Hãy chọn metadata phù hợp với cách consumer xử lý và hệ thống quan sát. Không dùng thời điểm publish thay cho thời điểm nghiệp vụ xảy ra, vì hàng đợi có thể bị trễ hoặc sự kiện có thể được phát lại.

### 9.1. Không giả định thứ tự toàn cục

Nhiều hệ thống phân tán chỉ bảo đảm thứ tự trong một partition hoặc một khóa, không bảo đảm thứ tự toàn cục giữa mọi sự kiện. Consumer có thể nhận `OrderShipped` trước `OrderPlaced` nếu thiết kế truyền tải hoặc nhiều producer không giữ thứ tự cần thiết.

Nếu thứ tự theo từng đơn hàng là quan trọng:

- Dùng order ID làm partition key phù hợp.
- Gắn aggregate version vào sự kiện.
- Consumer kiểm tra version trước khi áp dụng.
- Có chính sách cho sự kiện đến sớm hoặc bị thiếu.
- Không dùng timestamp đơn thuần để suy ra thứ tự tuyệt đối giữa các nguồn.

Nếu consumer nhận version 8 rồi version 7, nó không nên ghi đè projection mới bằng dữ liệu cũ. Consumer có thể bỏ qua sự kiện cũ nếu logic cho phép, hoặc đưa vào luồng xử lý lại khi cần.

## 10. Consumer phản ứng với sự kiện mà không chiếm quyền sở hữu nguồn

Consumer nhận sự kiện để thực hiện trách nhiệm riêng của nó. Ví dụ, khi nhận `OrderPlaced`:

- Notification service gửi xác nhận cho khách hàng.
- Read model consumer cập nhật danh sách đơn hàng.
- Analytics consumer ghi nhận số liệu đặt hàng.
- Fulfillment service bắt đầu quy trình chuẩn bị hàng nếu chính sách cho phép.

Bên phát không cần biết danh sách consumer. Nó chỉ cần công bố sự kiện theo hợp đồng đã thống nhất.

Một consumer không nên sửa trực tiếp dữ liệu nội bộ của producer. Nếu cần thay đổi trạng thái đơn hàng, nó gửi command đến API hoặc cổng được công bố bởi dịch vụ đơn hàng. Sự kiện là thông tin về điều đã xảy ra; nó không cấp quyền ghi vào nguồn dữ liệu của bên phát.

Luồng cộng tác:

~~~mermaid
flowchart LR
    O[Order service] -->|OrderPlaced| B[Event broker]
    B --> N[Notification service]
    B --> R[Read model]
    B --> F[Fulfillment service]
    F -->|ReserveStock command| I[Inventory service]
    I -->|StockReserved| B
~~~

Cách tổ chức này giảm liên kết trực tiếp nhưng không loại bỏ mọi phụ thuộc. Consumer vẫn phụ thuộc vào ngữ nghĩa và schema sự kiện. Vì vậy, hợp đồng cần được quản lý cẩn thận và không nên thay đổi tùy tiện.

## 11. Consumer cần xử lý sự kiện lặp và phát lại

Trong hệ thống truyền tải bất đồng bộ, một consumer có thể nhận cùng sự kiện nhiều lần. Ví dụ, consumer xử lý xong nhưng chết trước khi xác nhận offset hoặc ack; broker gửi lại sự kiện.

Một consumer nên được thiết kế idempotent: xử lý lại cùng một event không tạo thêm tác dụng nghiệp vụ không mong muốn.

Các cách thường dùng:

- Lưu `eventId` đã xử lý cùng với kết quả cập nhật trong một giao dịch.
- Dùng unique constraint trên event ID hoặc cặp consumer/event.
- Cập nhật projection theo aggregate version để bỏ qua phiên bản đã áp dụng.
- Dùng idempotency key khi gọi dịch vụ bên ngoài.
- Thiết kế phép cập nhật có thể xác định từ trạng thái đích thay vì cộng dồn không kiểm soát.

Ví dụ bảng nhận sự kiện:

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Việc ghi nhận event đã xử lý và cập nhật dữ liệu consumer nên nằm trong cùng giao dịch. Nếu chỉ lưu dấu đã xử lý trước rồi cập nhật dữ liệu thất bại, consumer có thể bỏ qua sự kiện ở lần phát lại.

Phát lại sự kiện hữu ích khi xây dựng lại read model hoặc sửa lỗi consumer. Nhưng cần xác định replay có gửi lại email, thu tiền hoặc tạo tác dụng phụ bên ngoài hay không. Consumer nên phân biệt cập nhật projection có thể replay với hành động bên ngoài cần idempotency hoặc chế độ replay riêng.

## 12. Tiến hóa schema sự kiện mà không phá consumer

Sự kiện có thể được nhiều consumer sử dụng và lưu trữ lâu dài. Thay đổi schema có thể ảnh hưởng consumer đã triển khai phiên bản cũ.

Một số quy tắc hữu ích:

- Thêm trường mới theo cách tương thích, có quy tắc mặc định rõ.
- Tránh đổi kiểu, đơn vị hoặc ý nghĩa của trường đang dùng.
- Không tái sử dụng tên trường cũ cho ý nghĩa mới.
- Xác định cách consumer xử lý trường chưa biết.
- Định nghĩa phiên bản schema và thời gian hỗ trợ phiên bản cũ.
- Dùng contract test để xác nhận producer và consumer tương thích.
- Nếu thay đổi ngữ nghĩa phá vỡ, tạo event version mới hoặc event type mới và có kế hoạch chuyển đổi.

Ví dụ, trường `total` ban đầu có nghĩa là tổng tiền sau giảm giá và có đơn vị VND. Không nên đổi nó thành tổng trước giảm giá mà vẫn giữ tên và kiểu. Dù schema không thay đổi về cấu trúc, ngữ nghĩa đã thay đổi và consumer có thể tính toán sai.

Thêm trường `discountAmount` có thể tương thích nếu consumer cũ bỏ qua trường chưa biết và producer giữ nguyên ý nghĩa của `total`. Nhưng nếu consumer bắt buộc phải biết discountAmount để xử lý đúng, cần cân nhắc phiên bản hợp đồng mới hoặc chiến lược rollout đồng bộ.

## 13. Sự kiện là hợp đồng dữ liệu: bảo vệ quyền riêng tư và bảo mật

Sự kiện thường được lưu trong broker, log, dead-letter queue hoặc kho lưu trữ để phát lại. Vì vậy, dữ liệu được công bố có thể tồn tại lâu và được nhiều hệ thống truy cập.

Hãy áp dụng nguyên tắc tối thiểu hóa dữ liệu:

- Chỉ đưa trường consumer thực sự cần.
- Tránh mật khẩu, access token, bí mật xác thực hoặc dữ liệu thanh toán nhạy cảm.
- Cân nhắc dùng định danh tham chiếu thay vì sao chép thông tin cá nhân.
- Nếu cần snapshot chứa dữ liệu cá nhân, xác định căn cứ sử dụng, thời hạn lưu và quyền truy cập.
- Phân loại sự kiện theo độ nhạy và kiểm soát consumer được phép nhận.
- Không ghi toàn bộ payload vào log chỉ để thuận tiện debug.
- Có quy trình xử lý dữ liệu khi cần xóa, ẩn danh hoặc đáp ứng yêu cầu pháp lý.

Một event có thể được nhiều consumer nhận, nên quyền truy cập cần được giới hạn theo topic, event type hoặc tenant nếu kiến trúc yêu cầu. Không nên xem broker nội bộ là vùng tin cậy tuyệt đối.

## 14. Những sai lầm thường gặp

**Đặt tên event như command.** `CreateOrder` là yêu cầu; `OrderPlaced` là sự thật đã xảy ra. Hãy dùng tên phản ánh kết quả.

**Phát sự kiện trước khi trạng thái được xác nhận.** Consumer có thể hành động dựa trên sự thật không tồn tại. Hãy đồng bộ commit và ý định publish bằng outbox hoặc cơ chế tương đương.

**Gửi toàn bộ aggregate.** Consumer bị ràng buộc vào cấu trúc nội bộ và mọi thay đổi schema. Hãy thiết kế payload riêng theo hợp đồng.

**Payload chỉ có ID cho mọi trường hợp.** Consumer có thể phụ thuộc vào API nguồn và đọc một trạng thái đã thay đổi. Hãy mang theo snapshot tối thiểu cần thiết cho sự thật lịch sử.

**Để consumer sửa dữ liệu producer trực tiếp.** Điều này phá quyền sở hữu. Hãy gửi command qua hợp đồng được công bố.

**Giả định broker chỉ giao một lần.** Consumer có thể nhận lại sự kiện. Hãy dùng idempotency và xử lý trùng.

**Dùng timestamp để bảo đảm thứ tự toàn cục.** Đồng hồ có thể lệch và hệ thống truyền tải có thể phân vùng. Hãy dùng version và khóa thứ tự phù hợp.

**Thay đổi ý nghĩa trường mà không đổi phiên bản.** Consumer có thể tiếp tục chạy nhưng hiểu sai dữ liệu. Hãy quản lý schema và ngữ nghĩa như một hợp đồng.

**Tạo event cho mọi thay đổi kỹ thuật.** Quá nhiều sự kiện không có ý nghĩa nghiệp vụ làm tăng gánh nặng consumer. Chỉ công bố sự thật mà bên khác cần biết.

## 15. Quy trình thiết kế một sự kiện nghiệp vụ

Khi cần công bố một thay đổi, hãy thực hiện theo trình tự:

1. **Nêu sự thật:** viết một câu ở thì quá khứ mô tả điều đã xảy ra.
2. **Xác định chủ sở hữu:** thành phần nào có thẩm quyền xác nhận sự thật đó?
3. **Đặt tên:** dùng thuật ngữ nghiệp vụ rõ ràng, tránh tên kỹ thuật hoặc mệnh lệnh.
4. **Xác định điều kiện phát:** trạng thái nào đã được commit và bất biến nào đã được bảo đảm?
5. **Liệt kê consumer:** ai cần biết sự thật này và họ dùng nó để làm gì?
6. **Thiết kế payload:** chọn dữ liệu đủ nghĩa, đơn vị rõ và không lộ mô hình nội bộ.
7. **Thêm metadata:** event ID, thời điểm, version và correlation nếu cần.
8. **Chọn cơ chế publish:** đảm bảo sự kiện không tách rời khỏi thay đổi nguồn.
9. **Quy định retry và thứ tự:** consumer xử lý duplicate, out-of-order và replay ra sao?
10. **Quản lý tiến hóa:** xác định quy tắc tương thích, version và contract test.

Một bản mô tả ngắn có thể gồm:

| Thuộc tính | Ví dụ |
|---|---|
| Event type | `OrderPlaced` |
| Owner | Order service |
| Fact | Đơn hàng đã được xác nhận và lưu thành công |
| Trigger | Giao dịch tạo đơn commit |
| Payload | Order ID, customer ID, total, currency, occurredAt |
| Identity | eventId duy nhất |
| Ordering | aggregateVersion theo Order ID |
| Delivery | Có thể at-least-once; consumer phải idempotent |
| Evolution | Thêm trường tương thích; thay đổi ngữ nghĩa cần version mới |
| Consumers | Notification, read model, analytics |

## Kết luận

Sự kiện nghiệp vụ nên diễn đạt một sự thật đã xảy ra, được xác nhận bởi thành phần sở hữu trạng thái. Tên ở thì quá khứ, payload có ngữ nghĩa và đủ dữ liệu, metadata phù hợp cùng quy tắc tiến hóa rõ ràng giúp consumer hiểu sự kiện mà không phụ thuộc vào cấu trúc nội bộ của producer. Khi kết hợp công bố an toàn, idempotency, xử lý thứ tự và contract test, sự kiện trở thành một hợp đồng cộng tác ổn định. Producer có thể công bố sự thật một lần; các consumer phản ứng theo trách nhiệm riêng mà không cần producer biết hoặc gọi trực tiếp từng consumer.
