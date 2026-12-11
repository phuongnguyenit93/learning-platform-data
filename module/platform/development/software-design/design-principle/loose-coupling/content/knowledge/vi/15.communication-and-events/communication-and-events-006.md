# Đánh giá yêu cầu truy vấn ngược và liên kết phát sinh sau khi nhận sự kiện

Trong kiến trúc hướng sự kiện, một thành phần phát sự kiện để thông báo rằng một điều gì đó đã xảy ra; các consumer nhận sự kiện và thực hiện công việc thuộc trách nhiệm của mình. Tuy nhiên, sau khi nhận event, consumer đôi khi gọi ngược về dịch vụ phát sự kiện để lấy thêm dữ liệu. Ví dụ, `OrderConfirmed` chỉ chứa `orderId`, nên consumer gửi email gọi `OrderService.getOrder(orderId)` để lấy tên khách hàng, dòng hàng và tổng tiền.

Truy vấn bổ sung có thể là lựa chọn đúng nếu consumer cần dữ liệu mới nhất hoặc chỉ cần một lượng dữ liệu nhỏ mà không nên được phát tán trong event. Nhưng nếu mỗi event đều buộc consumer gọi ngược producer, luồng xử lý lại phụ thuộc vào API, khả năng sẵn sàng, quyền truy cập và mô hình dữ liệu của producer. Một kiến trúc tưởng như bất đồng bộ có thể hình thành liên kết runtime đồng bộ sau event, làm tăng độ trễ, điểm lỗi và tác động dây chuyền.

Vì vậy, cần đánh giá **consumer thực sự cần dữ liệu gì, cần tại thời điểm nào và có thể chấp nhận mức nhất quán nào** trước khi chọn giữa truy vấn ngược, mang dữ liệu trong event hoặc xây dựng projection riêng. Sau bài học này, bạn có thể:

- Phân biệt event chỉ thông báo có thay đổi với event mang đủ dữ liệu cần thiết cho consumer.
- Nhận diện liên kết phát sinh khi consumer truy vấn ngược producer sau khi nhận event.
- Đánh giá freshness, độ trễ, độ sẵn sàng, quyền sở hữu dữ liệu và chi phí truyền tải.
- Chọn giữa query-on-receive, event-carried state transfer và projection/read model.
- Thiết kế consumer chịu được retry, sự kiện trùng lặp, đến sai thứ tự và producer tạm thời không sẵn sàng.
- Kiểm thử hợp đồng sự kiện và hành vi truy vấn bổ sung tại ranh giới.

## 1. Truy vấn ngược sau event tạo ra điều gì?

Giả sử `OrderService` phát `OrderConfirmed` khi một đơn hàng được xác nhận. Consumer `EmailNotificationService` nhận event nhưng chỉ có `orderId`, sau đó gọi API của `OrderService` để lấy thông tin gửi email.

```mermaid
sequenceDiagram
    participant O as OrderService
    participant B as Event Broker
    participant E as EmailNotificationService
    O->>B: Publish OrderConfirmed(orderId)
    B-->>E: Deliver event
    E->>O: GET /orders/{orderId}
    O-->>E: Order details
    E->>E: Compose and send email
```

Luồng này có hai giao tiếp riêng:

- Giao tiếp bất đồng bộ từ producer qua broker tới consumer.
- Giao tiếp truy vấn thường là đồng bộ từ consumer quay lại producer hoặc API do producer sở hữu.

Consumer không chỉ phụ thuộc vào schema của event. Nó còn phụ thuộc vào endpoint truy vấn, xác thực, quyền truy cập, độ trễ, giới hạn tải, phiên bản API và cách producer biểu diễn đơn hàng. Nếu API chậm hoặc ngừng hoạt động, consumer có thể không xử lý được event dù broker đã giao event thành công.

Đây là **liên kết phát sinh sau khi nhận sự kiện**. Nó không nhất thiết sai, nhưng phải được nhận diện và đánh giá như một phụ thuộc kiến trúc thực sự.

## 2. Phân biệt event thông báo và event mang dữ liệu

Hai cách thiết kế event thường gặp có mục đích khác nhau.

**Event thông báo (notification event)** cho biết một sự kiện đã xảy ra và thường chứa định danh cùng metadata tối thiểu. Consumer muốn biết thêm chi tiết thì truy vấn nguồn dữ liệu có thẩm quyền.

```json
{
  "eventType": "OrderConfirmed",
  "eventId": "evt-801",
  "orderId": "ord-204",
  "occurredAt": "2026-12-11T09:30:00Z"
}
```

**Event mang trạng thái (event-carried state transfer)** chứa các dữ kiện mà consumer cần để thực hiện một nhiệm vụ hoặc cập nhật read model. Consumer có thể xử lý event mà không phải gọi ngược producer cho những trường dữ liệu đó.

```json
{
  "eventType": "OrderConfirmed",
  "eventId": "evt-801",
  "schemaVersion": 2,
  "orderId": "ord-204",
  "customer": {
    "displayName": "Nguyen An",
    "email": "an@example.test"
  },
  "confirmedTotal": {
    "amount": "1250000",
    "currency": "VND"
  },
  "occurredAt": "2026-12-11T09:30:00Z"
}
```

Event mang dữ liệu giảm nhu cầu truy vấn ngược, nhưng tăng trách nhiệm quản lý schema, dữ liệu nhạy cảm, kích thước payload và khả năng tương thích. Không nên đưa toàn bộ aggregate vào event chỉ để consumer khỏi truy vấn. Hãy mang những dữ kiện có ý nghĩa và cần thiết cho mục đích công bố.

| Tiêu chí | Event thông báo | Event mang dữ liệu |
|---|---|---|
| Nội dung | ID và metadata tối thiểu | Các dữ kiện consumer cần |
| Nhu cầu truy vấn sau nhận | Thường có nếu consumer cần chi tiết | Có thể giảm hoặc loại bỏ cho các trường đã mang theo |
| Freshness | Truy vấn có thể lấy trạng thái hiện tại | Payload phản ánh snapshot tại thời điểm event |
| Coupling | Phụ thuộc API/query model của producer nếu phải truy vấn | Phụ thuộc schema và ngữ nghĩa event |
| Payload và dữ liệu nhạy cảm | Nhỏ, ít dữ liệu hơn | Có thể lớn hơn, cần chọn lọc và kiểm soát kỹ |
| Phù hợp | Consumer cần trạng thái mới nhất hoặc chỉ cần trigger | Consumer cần xử lý độc lập với snapshot đã công bố |

## 3. Bắt đầu từ nhu cầu của consumer

Không nên chọn kiểu event chỉ dựa vào sở thích của producer. Hãy hỏi consumer cần làm gì sau khi nhận event và dữ liệu nào thực sự cần để hoàn thành việc đó.

Ví dụ với `OrderConfirmed`:

| Consumer | Nhiệm vụ | Dữ liệu có thể cần |
|---|---|---|
| Email notification | Gửi xác nhận theo trạng thái tại thời điểm xác nhận | Email người nhận, tên hiển thị, mã đơn, tổng tiền đã xác nhận |
| Analytics | Cập nhật số liệu theo thời điểm phát sinh | Mã đơn, phân khúc, tổng tiền, tiền tệ, thời điểm |
| Fulfillment | Bắt đầu chuẩn bị giao hàng | Mã đơn, mặt hàng, số lượng, địa chỉ giao hàng cần thiết |
| Customer portal | Hiển thị trạng thái mới nhất | Có thể chỉ cần order ID và truy vấn read model riêng |
| Fraud review | Đánh giá rủi ro theo dữ liệu được phép xử lý | Các đặc trưng rủi ro cần thiết, theo chính sách bảo mật |

Các consumer có nhu cầu khác nhau. Một event tổng quát chứa mọi trường cho mọi consumer có thể làm lộ dữ liệu và khó tiến hóa. Ngược lại, chỉ gửi ID khiến tất cả consumer gọi ngược cùng một API dù nhiều consumer cần cùng một snapshot.

Có thể thiết kế một event domain có các dữ kiện ổn định, hoặc nhiều event theo mục đích nếu các consumer cần ngữ nghĩa và quyền truy cập khác nhau. Việc tách event cần dựa trên ngữ nghĩa nghiệp vụ và quyền sở hữu, không chỉ để tối ưu một consumer đơn lẻ.

## 4. Khi nào truy vấn ngược là hợp lý?

Truy vấn ngược có thể phù hợp khi:

- Consumer cần trạng thái mới nhất tại thời điểm xử lý, không phải snapshot tại lúc event được phát.
- Dữ liệu bổ sung lớn, thay đổi thường xuyên hoặc không phù hợp để phát tán trong event.
- Dữ liệu nhạy cảm chỉ nên được cung cấp cho consumer đã được xác thực và cấp quyền ở thời điểm truy vấn.
- Event chỉ là trigger; consumer có trách nhiệm tự đọc một read model hoặc nguồn dữ liệu phù hợp.
- Consumer có thể xử lý việc query thất bại bằng retry, backoff hoặc trạng thái chờ mà không gây ảnh hưởng không kiểm soát.
- API truy vấn có hợp đồng ổn định và được thiết kế cho kiểu truy cập của consumer.

Ví dụ, `CustomerPortal` nhận `OrderStatusChanged` và cần hiển thị trạng thái hiện tại, kể cả khi có nhiều cập nhật tiếp theo trong lúc event đang nằm trong queue. Truy vấn read model hiện tại có thể phù hợp hơn việc dùng payload cũ để hiển thị trạng thái mới nhất.

Tuy nhiên, nếu consumer cần dữ liệu chính xác tại thời điểm sự kiện xảy ra, query hiện tại có thể trả trạng thái đã thay đổi. Khi đó, event cần mang snapshot hoặc tham chiếu tới một phiên bản bất biến có thể đọc lại.

## 5. Khi nào truy vấn ngược tạo coupling không cần thiết?

Hãy xem xét lại nếu:

- Consumer luôn gọi cùng một API sau mỗi event chỉ để lấy các trường mà producer đã biết tại thời điểm phát event.
- Xử lý event không thể hoàn tất khi producer tạm thời không sẵn sàng.
- Producer phải phục vụ một lượng lớn truy vấn phát sinh từ các consumer, gây tải đột biến sau mỗi đợt event.
- Consumer phụ thuộc vào cấu trúc entity hoặc API nội bộ của producer thay vì một hợp đồng đọc ổn định.
- Một event kích hoạt chuỗi truy vấn đồng bộ qua nhiều service.
- Consumer cần gọi lại producer chỉ để suy ra dữ kiện vốn nên có trong event, chẳng hạn tổng tiền đã xác nhận hoặc loại thay đổi.
- API truy vấn có thể trả dữ liệu mới hơn, làm kết quả xử lý không còn tương ứng với event đã nhận.

Ví dụ, một event `PaymentCaptured` chỉ có `paymentId`; consumer báo cáo gọi API thanh toán để lấy `amount`, `currency`, `merchantId` và `capturedAt`. Nếu các dữ kiện này đã cố định khi thanh toán được capture và báo cáo cần chúng để ghi nhận giao dịch, mang snapshot phù hợp vào event có thể giảm một lượt mạng và giảm phụ thuộc API.

## 6. So sánh ba cách tổ chức dữ liệu

Ngoài query-on-receive và event-carried state transfer, consumer có thể duy trì một projection riêng từ các event đã nhận.

| Cách tổ chức | Cách hoạt động | Lợi ích | Chi phí/rủi ro |
|---|---|---|---|
| Query-on-receive | Nhận event rồi gọi API/read model để lấy dữ liệu | Lấy trạng thái hiện tại; payload event nhỏ | Coupling runtime, phụ thuộc availability, độ trễ và tải query |
| Event-carried state transfer | Event chứa snapshot hoặc các dữ kiện consumer cần | Xử lý độc lập; giảm truy vấn sau event | Payload lớn hơn; schema và dữ liệu phải được quản lý |
| Consumer projection/read model | Consumer cập nhật dữ liệu riêng từ event; truy vấn projection khi cần | Tối ưu truy vấn cho nhu cầu consumer; producer không bị gọi liên tục | Cần quản lý eventual consistency, replay, rebuild và schema |

Không có lựa chọn tốt nhất cho mọi trường hợp. Cần xét freshness, mức nhất quán, số consumer, kích thước dữ liệu, quyền truy cập và khả năng vận hành projection.

## 7. Event-carried state transfer và snapshot tại thời điểm phát

Khi event mang dữ liệu, cần xác định dữ liệu đó đại diện cho thời điểm nào. Ví dụ, `OrderConfirmed` có thể chứa `confirmedTotal` và `shippingAddressAtConfirmation`. Đây là snapshot tại thời điểm đơn được xác nhận.

Sau khi event phát đi, khách hàng có thể thay đổi địa chỉ mặc định hoặc đơn hàng có thể được điều chỉnh qua một quy trình khác. Consumer xử lý event cũ vẫn cần dùng đúng dữ kiện của sự kiện nếu nhiệm vụ là thực hiện hành động dựa trên xác nhận ban đầu.

Một event nên phân biệt rõ:

- **Dữ kiện sự kiện:** điều đã xảy ra và giá trị tại thời điểm đó.
- **Định danh:** ID để tham chiếu aggregate hoặc đối tượng liên quan.
- **Metadata:** event ID, loại sự kiện, phiên bản schema, thời điểm, correlation/causation ID.
- **Dữ liệu tra cứu thêm:** những thông tin không nằm trong snapshot và chỉ được lấy nếu nhiệm vụ cần.

Không nên dùng event để mang các trường không có ý nghĩa ổn định hoặc dữ liệu mà consumer không được phép biết. Cũng không nên để consumer phải suy ra sự kiện đã xảy ra từ trạng thái hiện tại, vì trạng thái có thể đã thay đổi.

## 8. Projection giúp consumer tránh truy vấn ngược lặp lại

Nếu nhiều event cung cấp dữ liệu cần thiết cho một màn hình hoặc quy trình đọc, consumer có thể xây dựng projection riêng.

Ví dụ, `OrderReadModel` tiêu thụ `OrderCreated`, `OrderLineAdded`, `OrderConfirmed` và `OrderCancelled`, rồi duy trì trạng thái đọc phục vụ cổng khách hàng.

```mermaid
flowchart TD
    Producer[Order Service] --> Broker[Event Broker]
    Broker --> Created[OrderCreated]
    Broker --> Confirmed[OrderConfirmed]
    Broker --> Cancelled[OrderCancelled]
    Created --> Projector[Order Projector]
    Confirmed --> Projector
    Cancelled --> Projector
    Projector --> ReadModel[(Order Read Model)]
    Portal[Customer Portal] --> ReadModel
```

Portal truy vấn read model do consumer hoặc nhóm sở hữu projection quản lý. Nó không cần gọi ngược `OrderService` cho mỗi lần đọc. Đổi lại, read model có thể chậm hơn nguồn chính một khoảng thời gian vì event cần được xử lý bất đồng bộ.

Projection cần hỗ trợ:

- Khởi tạo lại từ snapshot hoặc replay event khi cần.
- Xử lý event trùng lặp một cách idempotent.
- Phát hiện hoặc xử lý event đến sai thứ tự theo version/sequence.
- Theo dõi độ trễ cập nhật và trạng thái consumer.
- Tiến hóa schema mà không làm hỏng dữ liệu đã lưu.

## 9. Eventual consistency và yêu cầu freshness

Truy vấn ngay sau khi nhận event không bảo đảm dữ liệu đọc được đã phản ánh event. Có thể event được phát trước khi read replica hoặc projection cập nhật; API query có thể đọc từ replica chậm; hoặc producer phát event trước khi transaction dữ liệu được commit nếu thiết kế không bảo đảm thứ tự.

Hãy phân biệt:

- **Freshness:** dữ liệu mới đến mức nào so với thời điểm hiện tại hoặc event?
- **Consistency:** dữ liệu có phản ánh cùng một trạng thái logic và thứ tự cập nhật không?
- **Completeness:** consumer đã nhận đủ các event cần thiết để xây dựng trạng thái chưa?

Ví dụ, consumer nhận `OrderConfirmed` rồi truy vấn `GET /orders/{id}` nhưng API đọc từ read replica chưa đồng bộ. Consumer có thể nhận trạng thái `PENDING` dù event đã báo `CONFIRMED`. Nếu consumer retry ngay, có thể giải quyết được độ trễ tạm thời nhưng cần giới hạn thời gian và có cách xử lý khi trạng thái không bao giờ xuất hiện.

Nếu consumer cần snapshot chính xác, payload event hoặc một phiên bản bất biến là lựa chọn đáng cân nhắc. Nếu consumer cần trạng thái mới nhất, query có thể đúng nhưng phải xác định nguồn đọc, consistency token/version và cách chờ khi dữ liệu chưa sẵn sàng.

## 10. Chi phí runtime và khả năng chịu lỗi của query-on-receive

Mỗi truy vấn ngược thêm một phụ thuộc runtime. Khi broker giao event, consumer cần cả broker lẫn dịch vụ query hoạt động để hoàn thành xử lý.

Các hệ quả cần đánh giá:

- **Độ trễ:** thời gian xử lý bao gồm thời gian gọi API, xác thực, mạng và parse dữ liệu.
- **Availability:** producer/API query trở thành một điều kiện để consumer hoàn tất event.
- **Tải đột biến:** nhiều event được giao cùng lúc có thể tạo một đợt query lớn về producer.
- **Retry amplification:** consumer retry event và mỗi lần retry lại query, làm tải tăng thêm khi producer đang gặp sự cố.
- **Failure handling:** event có thể bị đưa vào retry queue hoặc dead-letter queue dù bản thân event hợp lệ.
- **Timeout:** consumer có thể không biết query thất bại trước hay sau khi producer đã xử lý request.

Nếu query-on-receive là cần thiết, hãy dùng timeout, retry có giới hạn, exponential backoff và jitter; đặt circuit breaker hoặc bulkhead khi phù hợp; giới hạn concurrency; và có dead-letter/recovery process. Retry chỉ an toàn khi thao tác query không tạo tác dụng phụ hoặc có cơ chế idempotency phù hợp.

## 11. Tránh tạo chuỗi liên kết sau event

Một consumer có thể gọi dịch vụ A để lấy dữ liệu, A lại gọi B, rồi B gọi C. Luồng event bất đồng bộ ban đầu đã tạo thành chuỗi đồng bộ mới.

```mermaid
flowchart LR
    Broker[Broker] --> Consumer[Consumer]
    Consumer --> A[Service A query]
    A --> B[Service B query]
    B --> C[Service C query]
```

Chuỗi này làm tăng số điểm có thể lỗi và khiến thời gian xử lý phụ thuộc vào toàn bộ đường gọi. Nếu một dịch vụ chậm, consumer có thể giữ message lâu hơn, tăng backlog và gây retry dây chuyền.

Các cách giảm liên kết:

- Đưa các dữ kiện cần thiết vào event tại nơi sở hữu sự kiện.
- Tạo projection chuyên biệt từ event để consumer truy vấn cục bộ.
- Dùng một API đọc có hợp đồng rõ ràng và trả đúng dữ liệu consumer cần, thay vì để consumer gọi sâu qua nhiều service.
- Nếu một quy trình cần nhiều bước, dùng process manager/saga hoặc các event tiếp theo để điều phối bất đồng bộ thay vì giữ chuỗi query đồng bộ dài.
- Tránh cho consumer truy cập trực tiếp database của producer để né API; cách đó tạo coupling schema và phá quyền sở hữu dữ liệu.

## 12. Bảo mật và tối thiểu hóa dữ liệu

Đưa nhiều dữ liệu vào event giúp consumer giảm query, nhưng event thường được lưu trong broker, replication, log hoặc hệ thống replay. Vì vậy, payload có thể tồn tại lâu và được nhiều consumer truy cập.

Trước khi đưa dữ liệu vào event, hãy hỏi:

- Consumer nào được phép nhận trường này?
- Dữ liệu có nhạy cảm hoặc thuộc phạm vi riêng tư không?
- Broker, log, dead-letter queue và bản sao có cùng mức bảo vệ không?
- Có thể gửi một token/ID có phạm vi quyền hạn thay vì dữ liệu nhạy cảm không?
- Dữ liệu cần được lưu bao lâu và có thể replay ở môi trường nào?

Truy vấn ngược cũng không tự động an toàn hơn: consumer phải có credential và quyền truy cập API. Nếu query trả cả aggregate lớn, consumer có thể nhìn thấy nhiều dữ liệu hơn nhiệm vụ cần. Dù chọn event payload hay API, hãy áp dụng least privilege và data minimization.

## 13. Schema event và tương thích phiên bản

Khi nhiều consumer phụ thuộc vào event, thay đổi schema có thể ảnh hưởng rộng. Hãy quản lý schema và ngữ nghĩa như một hợp đồng công khai:

- Dùng tên trường có ý nghĩa và kiểu dữ liệu ổn định.
- Phân biệt trường bắt buộc, tùy chọn và giá trị mặc định.
- Thêm trường theo cách tương thích với consumer cũ khi có thể.
- Không đổi ý nghĩa một trường mà giữ nguyên tên/kiểu khiến consumer hiểu sai.
- Có schema version hoặc quy tắc versioning phù hợp với hệ thống.
- Kiểm thử producer và consumer với schema tương thích.
- Tránh đưa kiểu nội bộ của ORM hoặc SDK vào event.

Nếu consumer cần một trường mới, cân nhắc liệu đó là dữ kiện thuộc ngữ nghĩa event hay dữ liệu chỉ dành cho một consumer. Không nên biến event dùng chung thành DTO khổng lồ chứa mọi yêu cầu riêng lẻ. Có thể tạo event chuyên biệt hoặc projection nếu quyền sở hữu và mục đích khác nhau.

## 14. Idempotency, duplicate và thứ tự sự kiện

Broker có thể giao lại event, consumer có thể crash sau khi xử lý xong nhưng trước khi ACK, hoặc query bổ sung có thể timeout dù request đã được xử lý. Consumer cần thiết kế idempotent.

Các kỹ thuật thường dùng:

- Gán `eventId` duy nhất và lưu dấu các event đã xử lý.
- Dùng inbox/deduplication table trong cùng transaction với cập nhật projection khi phù hợp.
- Dùng aggregate version hoặc sequence để phát hiện event cũ, thiếu hoặc đến sai thứ tự.
- Làm cho thao tác cập nhật read model có thể áp dụng lại an toàn.
- Nếu query chỉ đọc, vẫn kiểm soát tải retry và bảo đảm cùng event không tạo side effect lặp ở bước gửi thông báo hoặc thanh toán.

Ví dụ, nếu `OrderConfirmed` được giao hai lần, consumer email cần quyết định có gửi hai email hay không. Lưu `eventId` đã xử lý hoặc dùng idempotency key cho thao tác gửi giúp tránh tác dụng phụ trùng lặp. Việc query ngược thành công không tự giải quyết vấn đề duplicate.

## 15. Bảng quyết định: query, payload hay projection?

Hãy dùng các câu hỏi dưới đây để lựa chọn:

| Câu hỏi | Nếu câu trả lời là “có” | Hướng cần cân nhắc |
|---|---|---|
| Consumer cần trạng thái mới nhất tại thời điểm xử lý? | Snapshot của event có thể đã cũ | Query API/read model ổn định |
| Consumer cần đúng dữ kiện tại thời điểm event xảy ra? | Query hiện tại có thể đã thay đổi | Mang snapshot/dữ kiện trong event |
| Nhiều consumer lặp lại cùng một query? | Producer chịu tải và coupling lặp | Event payload đủ dùng hoặc projection |
| Dữ liệu lớn/nhạy cảm và chỉ một số consumer được phép đọc? | Không nên phát tán rộng | Query có phân quyền hoặc event tham chiếu an toàn |
| Consumer cần truy vấn nhanh, nhiều lần trên dữ liệu tổng hợp? | Query-on-receive có thể tốn kém | Consumer-owned projection/read model |
| Consumer không thể xử lý khi producer tạm ngừng? | Có coupling availability đáng kể | Mang dữ liệu cần thiết hoặc projection |
| Dữ liệu chỉ là trigger và consumer không cần nội dung? | Payload chi tiết không cần thiết | Event thông báo tối thiểu |

Một quyết định tốt có thể kết hợp các cách: event mang một số dữ kiện bất biến; consumer truy vấn thêm một phần dữ liệu nhạy cảm hoặc cần mới nhất; projection lưu các trường phục vụ truy vấn thường xuyên.

## 16. Ví dụ tổng hợp: xử lý `OrderConfirmed`

Giả sử consumer fulfillment cần chuẩn bị giao hàng. Nó cần mã đơn, danh sách mặt hàng và địa chỉ giao hàng đã được khách xác nhận. Địa chỉ có thể thay đổi trong hồ sơ khách hàng sau đó, nên consumer cần đúng địa chỉ tại thời điểm đơn được xác nhận.

Nếu event chỉ chứa `orderId`, fulfillment phải gọi `OrderService` để lấy order. Truy vấn có thể trả địa chỉ mới hơn, hoặc thất bại khi OrderService đang bảo trì. Consumer cũng phụ thuộc vào API chi tiết đơn hàng.

Một event phù hợp hơn có thể chứa snapshot cần thiết:

```json
{
  "eventType": "OrderConfirmed",
  "eventId": "evt-801",
  "schemaVersion": 2,
  "aggregateId": "ord-204",
  "aggregateVersion": 7,
  "orderNumber": "SO-204",
  "items": [
    { "productId": "P-10", "quantity": 2 },
    { "productId": "P-22", "quantity": 1 }
  ],
  "shippingAddress": {
    "recipient": "Nguyen An",
    "street": "12 Example Street",
    "city": "Ho Chi Minh City",
    "postalCode": "700000"
  },
  "occurredAt": "2026-12-11T09:30:00Z"
}
```

Consumer có thể bắt đầu chuẩn bị đơn từ snapshot mà không query ngược. Nếu cần thông tin khác như mô tả sản phẩm hoặc chỉ dẫn kho thay đổi thường xuyên, nó có thể dùng catalog/read model riêng. Việc chọn dữ liệu nào trong event cần cân bằng giữa snapshot đúng thời điểm, payload, bảo mật và quyền sở hữu dữ liệu.

## 17. Quy trình đánh giá trước khi thêm truy vấn ngược

Trước khi viết consumer gọi API sau event, hãy thực hiện:

1. **Mô tả nhiệm vụ consumer.** Nó cần tạo ra kết quả hoặc tác dụng phụ nào sau khi nhận event?
2. **Liệt kê dữ liệu thực sự cần.** Phân biệt dữ kiện tại thời điểm event với dữ liệu cần mới nhất.
3. **Xác định nguồn sở hữu.** Module nào là nguồn có thẩm quyền cho từng trường và ai được phép đọc?
4. **Đánh giá freshness và consistency.** Query có thể trả dữ liệu mới hơn hoặc chưa cập nhật so với event không?
5. **Đếm phụ thuộc runtime.** Query cần bao nhiêu service, API và lượt mạng; lỗi một phần được xử lý ra sao?
6. **So sánh payload và projection.** Có thể đưa snapshot tối thiểu vào event hoặc duy trì read model riêng không?
7. **Kiểm tra bảo mật và versioning.** Payload/query có tiết lộ dữ liệu không cần thiết hoặc làm consumer phụ thuộc schema dễ thay đổi không?
8. **Thiết kế retry và idempotency.** Xử lý duplicate, timeout, event cũ và lỗi tạm thời như thế nào?
9. **Đo và quan sát.** Theo dõi độ trễ xử lý, số query phát sinh, tỷ lệ retry, backlog và lỗi producer.
10. **Viết contract/integration tests.** Xác minh event, query và kết quả xử lý giữ đúng cam kết.

Nếu query ngược vẫn là lựa chọn phù hợp, hãy ghi rõ lý do và cam kết của API. Nếu chỉ truy vấn vì event thiếu các dữ kiện ổn định mà consumer cần, hãy xem xét điều chỉnh payload hoặc tạo projection trước khi nhân rộng mô hình này.

## 18. Kiểm thử và quan sát liên kết sau event

Các loại kiểm thử nên bao gồm:

| Loại kiểm thử | Điều cần xác minh | Ví dụ |
|---|---|---|
| Event contract test | Schema và ngữ nghĩa event đúng | `OrderConfirmed` có event ID, order ID, version và snapshot cần thiết |
| Consumer unit test | Consumer xử lý payload theo đúng nhiệm vụ | Email consumer tạo nội dung từ snapshot, không cần entity producer |
| Query contract test | API/read model trả dữ liệu và consistency theo cam kết | Truy vấn theo order ID trả đúng phiên bản hoặc trạng thái |
| Retry/idempotency test | Giao lại event không lặp side effect | Event ID đã xử lý không gửi email lần hai |
| Integration test | Broker, consumer và nguồn query phối hợp đúng | Producer phát event; consumer xử lý khi query tạm lỗi rồi phục hồi |
| Projection replay test | Rebuild cho kết quả tương đương | Replay event tạo lại trạng thái read model mong đợi |

Trong vận hành, theo dõi ít nhất:

- Thời gian từ `occurredAt` tới lúc consumer xử lý xong.
- Số query phát sinh trên mỗi event và thời gian phản hồi của query.
- Tỷ lệ timeout, retry, dead-letter và event bị bỏ qua do version cũ.
- Backlog và độ trễ projection.
- Tỷ lệ lỗi theo producer, consumer và phiên bản schema.

Nếu một consumer bắt đầu tạo nhiều query hoặc retry tăng mạnh, đó là tín hiệu liên kết runtime có thể đang trở thành điểm nghẽn. Quan sát số liệu giúp quyết định có nên chuyển sang event payload hoặc projection.

## Ghi nhớ

Sau khi nhận event, truy vấn ngược producer có thể cần thiết để lấy trạng thái mới nhất, dữ liệu lớn hoặc dữ liệu cần kiểm soát quyền truy cập. Nhưng nó cũng tạo thêm phụ thuộc runtime vào API, availability, độ trễ, tải và schema của producer. Hãy phân biệt event thông báo với event mang snapshot, bắt đầu từ nhu cầu và thời điểm dữ liệu của consumer, rồi so sánh query-on-receive với event-carried state transfer và projection. Bảo đảm rõ freshness, consistency, bảo mật, versioning, retry và idempotency. Chỉ giữ truy vấn ngược khi nó mang lại giá trị cụ thể và có hợp đồng vận hành rõ; nếu consumer chỉ cần dữ kiện ổn định đã biết lúc phát event, hãy cân nhắc mang dữ liệu tối thiểu trong event để giảm liên kết phát sinh.
