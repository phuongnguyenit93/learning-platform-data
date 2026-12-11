# Đánh giá gọi trực tiếp hoặc phát sự kiện cho xử lý sau đặt hàng

Khi khách hàng đặt hàng, hệ thống thường cần thực hiện nhiều công việc: giữ tồn kho, authorize thanh toán, tạo yêu cầu giao hàng, gửi email xác nhận, cập nhật điểm thành viên, lập chỉ mục tìm kiếm và ghi nhận dữ liệu phân tích. Những công việc này không có cùng yêu cầu về thời điểm hoàn thành. Một số quyết định ảnh hưởng trực tiếp tới việc đơn hàng có được chấp nhận hay không; một số khác có thể hoàn tất sau khi đơn đã được ghi nhận.

**Gọi trực tiếp (synchronous call) phù hợp khi luồng đặt hàng cần kết quả của một thành phần trước khi đưa ra quyết định hiện tại. Phát sự kiện (event-driven processing) phù hợp khi một sự kiện nghiệp vụ đã xảy ra và các thành phần khác có thể phản ứng sau đó theo hợp đồng bất đồng bộ.** Lựa chọn không dựa trên việc một cách làm mới hơn hoặc ít code hơn. Nó dựa trên invariant nghiệp vụ, trải nghiệm người dùng, độ trễ chấp nhận được, khả năng chịu lỗi và mức tự chủ cần có giữa các thành phần.

Bài học này phân tích tình huống sau đặt hàng trong module **Thiết kế nguyên tắc liên kết lỏng**. Người học sẽ so sánh gọi trực tiếp, phát event và cách kết hợp hai mô hình; xác định công việc nào nằm trên critical path; thiết kế trạng thái trung gian; xử lý dual write, retry và duplicate; rồi đưa ra quyết định có thể giải thích và kiểm chứng.

## 1. Bối cảnh: một đơn hàng cần nhiều công việc sau khi được tạo

Một cửa hàng trực tuyến nhận yêu cầu đặt hàng. Order Service xác thực giỏ hàng, tính tổng tiền và lưu đơn. Sau đó, hệ thống cần phối hợp với các thành phần khác:

| Công việc | Thành phần sở hữu | Kết quả cần biết ngay? |
|---|---|---|
| Kiểm tra và giữ tồn kho | Inventory | Tùy ý nghĩa của trạng thái đơn |
| Authorize thanh toán | Payment | Tùy chính sách chấp nhận đơn |
| Tạo yêu cầu giao hàng | Fulfillment/Shipping | Thường có thể xử lý sau khi đơn đủ điều kiện |
| Gửi email hoặc push notification | Notification | Thường không cần chặn response đặt hàng |
| Cộng điểm thành viên | Loyalty | Có thể xử lý sau, cần chống cộng trùng |
| Cập nhật search index | Search | Thường chấp nhận độ trễ |
| Gửi dữ liệu phân tích | Analytics | Thường xử lý bất đồng bộ |
| Tạo hóa đơn hoặc chứng từ | Billing | Phụ thuộc quy định và thời điểm phát hành |

Tất cả công việc đều có thể quan trọng, nhưng mức độ quan trọng không đồng nghĩa phải hoàn tất trong cùng request HTTP. Cần phân biệt:

- **Điều kiện chấp nhận đơn:** nếu không đạt, hệ thống không được xác nhận đơn ở trạng thái tương ứng.
- **Công việc hậu xử lý:** thực hiện sau khi một sự kiện nghiệp vụ đã xảy ra; lỗi tạm thời không nhất thiết làm thay đổi quyết định chấp nhận ban đầu.
- **Công việc bắt buộc có kết quả trước khi chuyển trạng thái:** có thể xử lý bất đồng bộ nhưng đơn phải ở trạng thái Pending cho tới khi kết quả có.

### 1.1. Ví dụ trạng thái đơn

~~~text
Draft
  -> PendingValidation
  -> PendingPayment
  -> Confirmed
  -> FulfillmentPending
  -> Shipped

Các nhánh thất bại:
  -> Rejected
  -> PaymentFailed
  -> Cancelled
~~~

Trạng thái cần phản ánh đúng điều hệ thống đã xác nhận. Nếu thanh toán mới chỉ được yêu cầu, không hiển thị đơn là Paid. Nếu email chưa gửi, không được coi đó là lý do để chuyển đơn từ Confirmed về Failed nếu email không phải invariant của đơn.

### 1.2. Câu hỏi quyết định

Khi Order Service đã lưu đơn, nên:

1. gọi trực tiếp từng service để thực hiện các công việc tiếp theo và chờ kết quả;
2. phát OrderPlaced để các consumer tự xử lý;
3. hay kết hợp gọi đồng bộ cho quyết định quan trọng với event cho công việc có thể làm sau?

Để trả lời, cần làm rõ ý nghĩa của “đặt hàng thành công”. Thành công có thể nghĩa là hệ thống đã nhận yêu cầu và tạo đơn Pending, hoặc đơn đã được giữ hàng và authorize thanh toán. Hai định nghĩa này dẫn tới thiết kế khác nhau.

## 2. Phân loại công việc theo critical path

Critical path là tập thao tác mà kết quả của chúng cần có trước khi luồng hiện tại có thể hoàn thành hoặc đưa ra quyết định. Không nên đưa mọi công việc sau đặt hàng vào critical path chỉ vì chúng được kích hoạt bởi cùng một request.

### 2.1. Công việc thường cần quyết định trước khi xác nhận

Tùy chính sách kinh doanh, có thể gồm:

- xác thực giá và điều kiện đơn;
- kiểm tra hoặc giữ tồn kho;
- kiểm tra rủi ro;
- authorize thanh toán;
- xác minh giới hạn mua hoặc quyền đặt hàng.

Nếu thiếu một kết quả, đơn có thể phải ở trạng thái Pending thay vì Confirmed. Việc xử lý có thể đồng bộ hoặc bất đồng bộ; điều quan trọng là trạng thái và hợp đồng không tuyên bố hoàn tất quá sớm.

### 2.2. Công việc thường có thể xử lý sau

Các ví dụ thường gặp:

- gửi email xác nhận;
- gửi push notification;
- cập nhật search index;
- gửi sự kiện phân tích;
- cập nhật dashboard;
- đồng bộ dữ liệu sang CRM;
- tính điểm loyalty sau khi điều kiện nghiệp vụ đã đạt.

Những tác vụ này thường không cần chặn response đặt hàng. Tuy vậy, “có thể làm sau” không có nghĩa “có thể mất”. Cần cơ chế giao nhận bền vững, retry, quan sát và xử lý lỗi cuối cùng.

### 2.3. Công việc có thể bất đồng bộ nhưng vẫn là điều kiện nghiệp vụ

Fulfillment có thể cần vài giây hoặc vài phút để xác nhận kho, hãng vận chuyển hoặc lịch giao hàng. Order có thể được tạo trước nhưng ở trạng thái AwaitingFulfillment. Khi nhận kết quả, service mới chuyển trạng thái.

Đây là xử lý bất đồng bộ có điều phối trạng thái, không phải side effect tùy chọn.

### 2.4. Bảng phân loại minh họa

| Tác vụ | Critical path mặc định? | Cách xử lý gợi ý |
|---|---:|---|
| Kiểm tra cấu trúc giỏ và giá | Có | Trong Order Service hoặc truy vấn có hợp đồng rõ |
| Giữ tồn kho | Tùy chính sách xác nhận | Đồng bộ nếu cần quyết định ngay; hoặc reservation workflow bất đồng bộ với Pending |
| Authorize thanh toán | Tùy chính sách chấp nhận | Đồng bộ hoặc workflow bất đồng bộ có trạng thái |
| Gửi email xác nhận | Thường không | Event + consumer Notification |
| Cập nhật search index | Thường không | Event + projection |
| Gửi analytics | Không | Event + consumer Analytics |
| Tạo shipment | Thường là bước sau | Event/command và trạng thái fulfillment |
| Cộng điểm | Tùy thời điểm đủ điều kiện | Event sau mốc nghiệp vụ, idempotent consumer |

## 3. Phương án A: gọi trực tiếp sau khi đặt hàng

Trong phương án này, Order Service gọi các service khác theo thứ tự đã định và chờ response. Cách này dễ theo dõi khi số bước ít và caller cần kết quả ngay.

### 3.1. Luồng gọi trực tiếp

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as Order Service
    participant I as Inventory
    participant P as Payment
    participant F as Fulfillment
    participant N as Notification
    C->>O: PlaceOrder
    O->>O: Validate and save Pending
    O->>I: ReserveInventory
    I-->>O: Reserved
    O->>P: AuthorizePayment
    P-->>O: Authorized
    O->>O: Mark Confirmed
    O->>F: CreateShipment
    F-->>O: ShipmentAccepted
    O->>N: SendConfirmation
    N-->>O: Accepted
    O-->>C: Order result
~~~

Đây là phương án minh họa việc gọi tuần tự mọi dependency để so sánh. Trong thực tế, chỉ giữ các bước cần kết quả trên critical path; notification thường được đưa ra xử lý sau. Mỗi service thường có transaction riêng. Không nên giữ transaction database của Order mở trong suốt các lời gọi mạng tới Inventory, Payment, Fulfillment và Notification.

### 3.2. Ưu điểm

- Caller nhận kết quả của các bước trong cùng request.
- Trình tự xử lý thể hiện rõ trong code.
- Lỗi có thể được trả về trực tiếp nếu bước đó quyết định kết quả hiện tại.
- Ít thành phần vận hành hơn khi chỉ có một vài dependency.
- Dễ debug ở phạm vi nhỏ nếu tracing và error mapping được thiết kế tốt.

### 3.3. Nhược điểm

- Latency cộng dồn qua từng service.
- Order phụ thuộc availability của mọi service trong chuỗi.
- Một dependency chậm có thể làm request đặt hàng timeout.
- Thay đổi trình tự hoặc thêm service làm caller phức tạp hơn.
- Lỗi xảy ra sau khi một service đã commit có thể tạo trạng thái một phần.
- Retry không đúng có thể tạo reservation, payment hoặc shipment trùng.

### 3.4. Latency cộng dồn

Nếu Order gọi tuần tự ba service, thời gian response gần bằng:

\[
T_{request} = T_{order} + T_{inventory} + T_{payment} + T_{other}
\]

Đây là mô hình gần đúng, chưa tính queueing, network overhead, retry và serialization. Nếu các lời gọi độc lập được chạy song song, latency có thể gần với thời gian của lời gọi chậm nhất, nhưng điều đó chỉ hợp lệ khi không có phụ thuộc thứ tự và hệ thống xử lý đúng partial failure.

### 3.5. Availability phụ thuộc chuỗi

Nếu request cần cả Inventory và Payment, xác suất hoàn tất phụ thuộc vào availability của cả hai trong khoảng thời gian đó. Một service ngoài bị lỗi có thể khiến chức năng đặt hàng không hoạt động dù Order Service vẫn khỏe.

Timeout, circuit breaker, bulkhead và fallback giúp giới hạn tác động, nhưng không loại bỏ dependency nghiệp vụ.

## 4. Rủi ro dual write khi gọi sau khi commit

Một lỗi thiết kế phổ biến là lưu đơn trong database rồi gọi trực tiếp service khác:

~~~java
@Transactional
public OrderId placeOrder(PlaceOrder command) {
    Order order = orderRepository.save(Order.create(command));
    paymentClient.authorize(order.id(), order.total());
    notificationClient.sendConfirmation(order.id());
    return order.id();
}
~~~

Đoạn code trên có nhiều vấn đề:

- lời gọi mạng diễn ra trong transaction database;
- transaction có thể giữ lock trong lúc chờ dependency;
- Payment có thể authorize thành công nhưng Order transaction rollback;
- Order commit xong nhưng process crash trước khi gửi notification;
- response timeout không cho biết service đích đã thực hiện side effect hay chưa.

### 4.1. Hai khoảng hở nguy hiểm

**Commit trước, gọi sau:** Order đã được lưu nhưng process crash trước khi gọi Payment hoặc Notification. Công việc hậu xử lý có thể bị bỏ sót.

**Gọi trước, commit sau:** Payment hoặc Inventory đã thực hiện side effect nhưng transaction Order thất bại. Hệ thống cần compensation hoặc đối soát.

### 4.2. Không có transaction annotation nào tự giải quyết dual write

@Transactional thường quản lý transaction của resource được cấu hình cho transaction manager. Nó không tự biến HTTP call hoặc publish lên broker thành một phần atomic của database transaction.

### 4.3. Nếu gọi trực tiếp là lựa chọn bắt buộc

Cần xác định:

- mỗi lời gọi có timeout;
- command có idempotency key ổn định;
- caller có thể truy vấn trạng thái khi response không rõ;
- có compensation cho side effect đã commit;
- có durable workflow state để tiếp tục sau crash;
- có retry policy và giới hạn;
- có runbook đối soát khi kết quả không xác định.

Nếu phải bảo đảm một công việc được thực hiện sau commit, một lời gọi trực tiếp trong memory không đủ bền vững. Có thể dùng outbox/work queue để lưu công việc cần làm, rồi worker gọi service đích.

## 5. Phương án B: phát sự kiện OrderPlaced

Trong phương án event-driven, Order Service công bố sự kiện nghiệp vụ sau khi đơn được ghi nhận. Các consumer đăng ký sự kiện và tự thực hiện công việc thuộc trách nhiệm của mình.

### 5.1. Luồng event

~~~mermaid
flowchart TD
    C["Client"]
    O["Order Service"]
    DB[("Order DB + Outbox")]
    R["Outbox Relay"]
    B[("Event Broker")]
    W["Order Confirmation Workflow"]
    I["Inventory"]
    P["Payment"]
    F["Fulfillment"]
    N["Notification Consumer"]
    A["Analytics Consumer"]
    C --> O
    O --> DB
    DB --> R
    R --> B
    B --> W
    W -->|ReserveInventory| I
    I -->|Reserved or Rejected| W
    W -->|AuthorizePayment| P
    P -->|Authorized or Declined| W
    W -->|CreateShipment| F
    B --> N
    B --> A
~~~

Order Service không cần biết mọi consumer. Nó công bố sự kiện theo hợp đồng; mỗi consumer chịu trách nhiệm xử lý và cập nhật dữ liệu của mình.

Sơ đồ tách Order Confirmation Workflow khỏi các consumer độc lập. Nếu giữ tồn kho phải hoàn tất trước khi authorize thanh toán, workflow owner điều phối thứ tự đó; không để hai consumer tự chạy song song chỉ vì cùng nhận OrderPlaced. Notification và Analytics có thể phản ứng độc lập nếu không có dependency nghiệp vụ giữa chúng.

### 5.2. Ưu điểm

- Caller có thể trả response sớm sau khi Order được ghi nhận.
- Producer không cần biết danh sách consumer cụ thể.
- Consumer có thể scale và deploy độc lập.
- Một consumer lỗi không nhất thiết chặn consumer khác.
- Có thể thêm consumer mới mà không sửa luồng gọi trong Order Service.
- Broker hỗ trợ buffering, retry và xử lý tải không đồng đều.

### 5.3. Nhược điểm

- Trạng thái hoàn tất không xuất hiện ngay lập tức.
- Cần mô hình hóa Pending và các trạng thái trung gian.
- Event có thể giao lặp hoặc đến sai thứ tự.
- Cần quản lý schema, version, retention và compatibility.
- Cần monitoring lag, dead-letter, retry và reconciliation.
- Luồng nghiệp vụ phân tán khó theo dõi nếu thiếu correlation ID và tracing.

### 5.4. Event không xóa coupling

Producer và consumer vẫn phụ thuộc vào:

- tên và ý nghĩa event;
- schema và version;
- quy tắc ordering;
- delivery semantics;
- thời điểm event được phát;
- dữ liệu mà event mang theo.

Event làm giảm coupling gọi trực tiếp và coupling về implementation, nhưng tạo hợp đồng dữ liệu và vận hành. Hợp đồng đó cần được quản lý như API.

## 6. Event nghiệp vụ khác command như thế nào?

Không nên dùng event và command thay thế tùy tiện.

### 6.1. Event mô tả điều đã xảy ra

Ví dụ:

- OrderPlaced;
- OrderConfirmed;
- PaymentAuthorized;
- InventoryReserved;
- ShipmentCreated.

Tên event thường dùng dạng quá khứ vì nó thông báo một sự kiện đã xảy ra. Producer sở hữu quyết định phát event đó.

### 6.2. Command yêu cầu một hành động

Ví dụ:

- ReserveInventory;
- AuthorizePayment;
- CreateShipment;
- CancelOrder.

Command hướng tới một owner hoặc handler có trách nhiệm thực hiện hành động. Nó có thể bị từ chối.

### 6.3. Không phát OrderConfirmed khi mới nhận PlaceOrder

Nếu đơn mới được lưu ở trạng thái PendingPayment, event chính xác có thể là OrderPlaced hoặc OrderPendingPayment. Chỉ phát OrderConfirmed khi điều kiện xác nhận đã đạt.

Consumer không nên phải suy đoán liệu event có nghĩa “đã nhận yêu cầu” hay “mọi điều kiện đã hoàn tất”.

### 6.4. Event chứa dữ liệu gì?

Event nên chứa dữ liệu cần thiết cho consumer và không làm lộ toàn bộ aggregate nội bộ. Có thể gồm:

- event ID;
- event type và version;
- order ID;
- customer reference cần thiết;
- item reference và quantity;
- currency và amount nếu consumer cần;
- occurredAt;
- correlation ID và causation ID.

Tránh đưa dữ liệu cá nhân hoặc bí mật không cần thiết vào event. Nếu consumer cần dữ liệu bổ sung, cân nhắc API query có hợp đồng thay vì phát toàn bộ database record.

## 7. Đảm bảo OrderPlaced không bị mất: Transactional Outbox

Nếu Order Service commit đơn nhưng không publish event, các consumer có thể không bao giờ biết đơn đã được tạo. Transactional Outbox giúp lưu đơn và sự kiện cần phát trong cùng transaction.

### 7.1. Ghi Order và Outbox cùng transaction

~~~java
@Transactional
public OrderId placeOrder(PlaceOrder command) {
    Order order = Order.create(command);
    orderRepository.save(order);

    OrderPlaced event = OrderPlaced.from(order);
    outboxRepository.append(
        OutboxMessage.create(event.eventId(), event)
    );

    return order.id();
}
~~~

Nếu transaction commit, cả Order và OutboxMessage đều tồn tại. Nếu rollback, cả hai đều không tồn tại.

### 7.2. Relay phát event sau commit

Một relay hoặc CDC connector đọc outbox và publish message. Sau khi broker xác nhận nhận message, relay đánh dấu hoặc checkpoint record theo cơ chế đã chọn.

Không nên publish message trực tiếp trước khi database commit rồi giả định transaction sẽ thành công.

### 7.3. Outbox có thể phát trùng

Relay có thể publish thành công rồi crash trước khi lưu checkpoint. Khi chạy lại, nó có thể phát lại event. Vì vậy, Outbox thường bảo đảm giao ít nhất một lần chứ không tự tạo exactly-once end-to-end.

Consumer phải idempotent. Event ID ổn định giúp consumer nhận ra bản giao lặp.

### 7.4. Outbox cần vận hành

Theo dõi:

- số bản ghi chưa publish;
- tuổi của bản ghi cũ nhất;
- publish failure;
- retry count;
- thời gian từ commit tới publish;
- dead-letter hoặc poison event;
- dung lượng và cleanup.

Outbox là một cơ chế bền vững cần owner, alert và quy trình phục hồi.

## 8. Consumer xử lý event an toàn

Một event có thể được giao nhiều lần, consumer có thể crash giữa xử lý, hoặc message đến sai thứ tự. Consumer cần thiết kế cho các trường hợp này.

### 8.1. Idempotent consumer

~~~java
@Transactional
public void handle(OrderPlaced event) {
    if (!inboxRepository.insertIfAbsent(event.eventId())) {
        return;
    }

    loyaltyRepository.awardPendingPoints(
        event.orderId(),
        event.customerId(),
        event.total()
    );
}
~~~

insertIfAbsent cần được thực hiện nguyên tử và có unique constraint trên event ID. Inbox record và thay đổi loyalty phải nằm trong cùng local transaction. Nếu transaction rollback, consumer có thể xử lý lại; nếu commit, bản giao lặp bị bỏ qua.

Nếu consumer gọi một API ngoài hoặc gửi email, transaction database không bảo vệ side effect đó. Cần idempotency key ở dịch vụ đích, outbox riêng hoặc cơ chế chống gửi trùng phù hợp.

### 8.2. Retry có giới hạn

Retry nên phân biệt:

- lỗi tạm thời như timeout hoặc rate limit;
- lỗi cấu hình hoặc xác thực;
- dữ liệu không hợp lệ;
- lỗi nghiệp vụ không thể retry;
- lỗi không xác định cần truy vấn trạng thái.

Dùng backoff, jitter, giới hạn lần thử và dead-letter cho message không thể xử lý tự động.

### 8.3. Ordering và event version

Nếu consumer nhận OrderCancelled trước OrderPlaced do retry hoặc partition khác, nó cần biết cách xử lý. Có thể dùng aggregate sequence/version, partition key theo order ID và state transition có điều kiện.

Không giả định broker bảo đảm thứ tự toàn cục. Hãy hiểu chính xác phạm vi ordering của broker và cấu hình.

### 8.4. Consumer phải kiểm tra trạng thái hiện tại

Một event cũ không nên làm trạng thái mới bị lùi. Consumer có thể kiểm tra aggregate version hoặc chỉ chấp nhận transition hợp lệ. Nếu event đến muộn sau khi đơn đã Cancelled, consumer cần quy tắc nghiệp vụ rõ thay vì áp dụng mù quáng.

## 9. Phương án C: kết hợp gọi trực tiếp và event

Trong nhiều hệ thống, cách hợp lý là giữ các quyết định cần kết quả ngay trên critical path, còn công việc có thể làm sau được phát event.

### 9.1. Luồng hybrid

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as Order Service
    participant I as Inventory
    participant P as Payment
    participant DB as Order DB + Outbox
    participant B as Broker
    participant N as Notification
    participant F as Fulfillment
    C->>O: PlaceOrder
    O->>I: ReserveInventory
    I-->>O: Reserved
    O->>P: AuthorizePayment
    P-->>O: Authorized
    O->>DB: Save Confirmed + OrderConfirmed
    DB-->>O: Commit
    O-->>C: Confirmed
    DB->>B: Relay OrderConfirmed
    B-->>N: Event
    B-->>F: Event
~~~

Ví dụ này giả định việc giữ hàng và authorize thanh toán phải có kết quả trước khi đơn được Confirmed. Nếu một trong hai có thể hoàn tất sau, hãy dùng Pending state và workflow bất đồng bộ.

### 9.2. Không giữ transaction Order mở trong lúc gọi mạng

Một thiết kế thường an toàn hơn:

1. tạo operation/order ở trạng thái Pending;
2. commit trạng thái ban đầu;
3. thực hiện command tới service cần kết quả;
4. ghi nhận kết quả bằng transaction cục bộ mới;
5. phát event tương ứng qua outbox;
6. nếu process crash, durable workflow hoặc reconciliation tiếp tục từ trạng thái đã lưu.

Cách cụ thể phụ thuộc nghiệp vụ. Điểm quan trọng là không giả định một transaction database có thể bao phủ lời gọi HTTP tới service khác.

### 9.3. Tác vụ hậu xử lý dùng event

Sau khi đơn được xác nhận, Order Service phát OrderConfirmed. Notification, Analytics, Search và các consumer khác xử lý độc lập.

Nếu Notification chậm, đơn vẫn Confirmed. Notification cần retry và có thể báo trạng thái gửi riêng. Nếu Fulfillment là điều kiện bắt buộc trước khi đơn chuyển sang ReadyToShip, nó cần workflow và trạng thái riêng.

### 9.4. Hybrid không phải cách gọi mọi nơi

Chỉ dùng lời gọi đồng bộ cho dependency mà kết quả cần trong quyết định hiện tại. Các tác vụ khác nên dùng event hoặc queue bền vững. Nếu một service vừa gọi trực tiếp vừa nhận event cho cùng side effect, cần tránh xử lý trùng và xác định một đường sở hữu duy nhất.

## 10. So sánh ba phương án

| Tiêu chí | Gọi trực tiếp | Event-driven | Hybrid |
|---|---|---|---|
| Response ban đầu | Chờ các bước đồng bộ | Có thể trả sau khi ghi nhận | Chờ phần critical path |
| Latency | Cộng dồn qua dependency | Thấp hơn ở producer | Trung bình theo số bước đồng bộ |
| Coupling runtime | Cao hơn về availability và timing | Thấp hơn về lời gọi trực tiếp | Giới hạn ở critical path |
| Coupling hợp đồng | API command/query | Event schema và semantics | Cả hai, có ranh giới rõ |
| Trạng thái trung gian | Có thể bị che hoặc cần quản lý | Thường phải mô hình hóa | Tùy từng workflow |
| Khả năng mở rộng consumer | Caller cần biết thêm dependency | Thêm consumer độc lập | Tốt cho hậu xử lý |
| Xử lý lỗi | Timeout, retry, compensation | Retry, DLQ, replay, reconciliation | Kết hợp cả hai |
| Độ phức tạp vận hành | Tăng theo call chain | Broker và consumer operations | Cần quản lý hai kiểu giao tiếp |
| Phù hợp | Kết quả cần ngay, ít dependency | Nhiều phản ứng độc lập sau sự kiện | Use case có cả invariant tức thời và side effect sau |

Không có phương án tốt nhất cho mọi đơn hàng. Cần đánh giá từng tác vụ và ý nghĩa của trạng thái mà API trả về.

## 11. Ma trận quyết định theo tác vụ

Hãy dùng các câu hỏi sau:

1. Kết quả có cần trước khi trả response hoặc xác nhận trạng thái không?
2. Nếu xử lý trễ, invariant nào có thể bị vi phạm?
3. Nếu service đích unavailable, có thể chấp nhận trạng thái Pending không?
4. Có thể retry mà không tạo side effect trùng không?
5. Consumer có cần biết ngay kết quả hay chỉ cần nhận thông báo khi sự kiện xảy ra?
6. Có cần nhiều consumer độc lập phản ứng với cùng một sự kiện?
7. Ai sở hữu dữ liệu và trạng thái cuối?
8. Độ trễ tối đa được chấp nhận là bao lâu?

### 11.1. Ví dụ quyết định

| Tác vụ | Quyết định minh họa | Lý do |
|---|---|---|
| Validate giá và coupon | Đồng bộ hoặc trong Order | Cần quyết định số tiền của đơn |
| Reserve inventory | Đồng bộ nếu phải xác nhận ngay; async nếu đơn Pending | Invariant không oversell thuộc Inventory |
| Authorize payment | Đồng bộ hoặc async workflow tùy chính sách | Cần trạng thái thanh toán rõ trước khi xác nhận |
| Send confirmation email | Event | Không cần chặn tạo đơn; có thể retry |
| Search indexing | Event | Có thể stale ngắn hạn |
| Analytics | Event | Không ảnh hưởng quyết định đặt hàng |
| Create shipment | Event/command sau mốc phù hợp | Fulfillment có vòng đời và trạng thái riêng |
| Award loyalty points | Event ở mốc đủ điều kiện | Cần tránh cộng trùng và xử lý hủy/hoàn |

### 11.2. Kiểm tra ngữ nghĩa trước khi phân loại

Tên tác vụ chưa đủ để quyết định. “Tạo hóa đơn” có thể là chứng từ nội bộ tạm thời hoặc hóa đơn pháp lý chỉ được phát hành sau khi có điều kiện nhất định. “Gửi email” có thể là thông báo tiện ích hoặc thông báo bắt buộc theo quy định. Hãy hỏi owner nghiệp vụ về hậu quả khi tác vụ chậm hoặc thất bại.

## 12. Mô hình hóa trạng thái và kết quả cho client

Giao tiếp bất đồng bộ cần hợp đồng response rõ ràng để client không nhầm accepted với completed.

### 12.1. Response khi chỉ mới tiếp nhận

~~~json
{
  "orderId": "ord-123",
  "status": "PENDING_CONFIRMATION",
  "operationId": "op-456"
}
~~~

Response cho biết đơn đã được ghi nhận nhưng quy trình xác nhận chưa hoàn tất. Client có thể poll status endpoint hoặc nhận notification.

### 12.2. Response khi điều kiện xác nhận đã đạt

~~~json
{
  "orderId": "ord-123",
  "status": "CONFIRMED"
}
~~~

Chỉ trả CONFIRMED nếu invariant cần thiết đã được đáp ứng. Không dùng status này chỉ vì Order Service đã publish event.

### 12.3. Operation status

Có thể theo dõi từng bước:

| Operation | Trạng thái ví dụ |
|---|---|
| Inventory reservation | PENDING / RESERVED / REJECTED / UNKNOWN |
| Payment authorization | PENDING / AUTHORIZED / DECLINED / UNKNOWN |
| Notification | PENDING / SENT / RETRYING / FAILED |
| Fulfillment | PENDING / ACCEPTED / REJECTED / COMPLETED |

Không phải tất cả trạng thái phải được phơi ra API công khai. Chọn thông tin client cần để hiểu kết quả và thực hiện hành động tiếp theo.

### 12.4. Timeout và Unknown

Timeout chỉ cho biết caller không nhận được response đúng hạn. Service đích có thể đã commit. Dùng request ID ổn định, idempotency và status query để giải quyết kết quả chưa xác định.

Không tự động tạo command mới với ID khác chỉ vì request trước timeout.

## 13. Bảo đảm tính tin cậy cho event workflow

Phát event chỉ có ích nếu event được lưu, giao, xử lý và quan sát theo cơ chế tin cậy.

### 13.1. Producer responsibility

Producer chịu trách nhiệm:

- phát event đúng sau khi sự kiện nghiệp vụ xảy ra;
- schema có version;
- event ID ổn định;
- timestamp và aggregate version nếu cần;
- không đưa dữ liệu không cần thiết;
- lưu event bền vững trước khi relay;
- công bố semantics và compatibility.

### 13.2. Consumer responsibility

Consumer chịu trách nhiệm:

- kiểm tra schema và version;
- idempotent handling;
- xử lý duplicate và ordering;
- retry lỗi tạm thời;
- chuyển lỗi không thể phục hồi sang DLQ;
- ghi metric và log có correlation ID;
- không sửa trực tiếp dữ liệu owner khác.

### 13.3. Broker responsibility

Broker cung cấp delivery, persistence, partitioning, retention và consumer coordination theo cấu hình. Không giả định mọi broker đều có cùng semantics. Cần đọc đúng cam kết của nền tảng đang dùng.

### 13.4. Exactly-once cần được diễn đạt cẩn thận

Broker có thể cung cấp exactly-once trong một phạm vi nhất định, nhưng side effect tới database hoặc API ngoài thường vẫn cần idempotency. Không nên tuyên bố toàn workflow exactly-once nếu các boundary không cùng tham gia một transaction.

### 13.5. Dead-letter và replay

Message lỗi liên tục cần được lưu cùng lý do, event ID và context đủ để điều tra. Replay phải có kiểm soát để tránh thực hiện side effect lần nữa hoặc áp dụng event cũ lên trạng thái mới.

## 14. Quan sát và vận hành

Gọi trực tiếp và event-driven có kiểu lỗi khác nhau. Cả hai cần tracing và metric, nhưng event workflow cần thêm quan sát backlog và độ trễ.

### 14.1. Metric cho gọi trực tiếp

- latency p50/p95/p99 theo dependency;
- timeout và error rate;
- retry count;
- circuit breaker state;
- connection pool saturation;
- số request bị fail do dependency.

### 14.2. Metric cho event

- outbox backlog;
- publish latency;
- consumer lag;
- processing duration;
- retry và dead-letter count;
- oldest unprocessed event age;
- duplicate rate;
- event-to-state convergence time.

### 14.3. Correlation ID và trace context

Gắn correlation ID hoặc trace context từ request đặt hàng tới event và consumer. Khi có nhiều consumer, trace có thể tách thành các nhánh nhưng vẫn cần liên kết với order ID và operation ID.

Không đưa token, secret hoặc dữ liệu cá nhân vào trace attribute.

### 14.4. Alert theo tác động nghiệp vụ

Alert nên phản ánh điều người dùng hoặc vận hành quan tâm:

- đơn Pending quá lâu;
- thanh toán chưa có kết quả cuối;
- reservation chưa được release;
- notification backlog vượt ngưỡng;
- event consumer không hội tụ;
- outbox relay ngừng tiến triển.

Chỉ alert CPU hoặc broker connection mà không theo dõi trạng thái đơn có thể bỏ lỡ lỗi nghiệp vụ.

## 15. Phân tích các kịch bản lỗi

Đánh giá kiến trúc bằng cách hỏi điều gì xảy ra khi mỗi bước thất bại.

| Kịch bản | Gọi trực tiếp | Event-driven / hybrid |
|---|---|---|
| Order DB commit rồi process crash | Lời gọi sau commit có thể chưa chạy | Outbox giữ event để relay sau |
| Inventory timeout sau khi đã reserve | Kết quả không xác định; query/idempotency/compensation | Consumer retry; command cần idempotency |
| Payment unavailable | Request chờ hoặc fail; có thể để Pending | Workflow tiếp tục retry, đơn ở trạng thái Pending |
| Notification provider lỗi | Có thể kéo chậm request nếu gọi đồng bộ | Consumer retry độc lập |
| Consumer nhận event hai lần | Không áp dụng nếu không dùng event | Inbox/idempotency chống xử lý trùng |
| Event đến sai thứ tự | Không áp dụng theo cùng cách, nhưng response có thể trễ | Aggregate version và state transition kiểm soát |
| Broker unavailable | Không ảnh hưởng nếu không dùng event, trừ khi cần queue | Outbox backlog tăng; alert và relay phục hồi |
| Side effect thành công nhưng response mất | Caller cần truy vấn trạng thái | Consumer cần idempotency và event/result tracking |

### 15.1. Order commit nhưng không có event

Nếu dùng outbox, record event vẫn nằm trong database cùng transaction. Relay có thể publish sau khi broker phục hồi. Nếu không có outbox hoặc durable queue, event có thể bị mất trong khoảng crash.

### 15.2. Consumer xử lý thành công nhưng ACK thất bại

Broker có thể giao lại event. Consumer phải dùng event ID hoặc idempotency key để không cộng điểm, tạo shipment hoặc gửi side effect hai lần.

### 15.3. Payment thành công nhưng Order chưa cập nhật

Payment owner giữ trạng thái authorization. Order cần truy vấn hoặc nhận event để hội tụ. Nếu quá thời hạn, reconciliation xác minh trạng thái và tiếp tục hoặc compensation theo chính sách.

### 15.4. Order bị hủy trong lúc hậu xử lý

Consumer có thể nhận OrderPlaced sau khi Order đã bị hủy. Event cần aggregate version hoặc consumer cần query trạng thái hiện tại trước side effect không thể đảo ngược. Một event Cancelled tiếp theo cũng cần xử lý compensation cho công việc đã bắt đầu.

## 16. Ví dụ thiết kế hybrid với Java

Ví dụ sau minh họa Order Service lưu trạng thái và event cần phát trong một transaction. Phần giữ hàng và thanh toán được biểu diễn như workflow có trạng thái; notification được xử lý sau qua event.

### 16.1. Tạo đơn ở trạng thái chờ

~~~java
@Transactional
public OrderId placeOrder(PlaceOrder command) {
    Order order = Order.pendingConfirmation(command);
    orderRepository.save(order);

    outboxRepository.append(
        OutboxMessage.from(
            OrderPlaced.from(order)
        )
    );

    return order.id();
}
~~~

OrderPlaced thông báo đơn đã được ghi nhận. Nó không khẳng định payment hoặc inventory đã hoàn tất.

### 16.2. Workflow điều phối điều kiện xác nhận

Một workflow handler có thể nhận OrderPlaced, gửi command tới Inventory và Payment theo thứ tự hoặc song song nếu nghiệp vụ cho phép. Mỗi bước có operation ID ổn định và kết quả được lưu.

~~~java
public void startConfirmation(OrderPlaced event) {
    inventory.reserve(
        event.orderId(),
        event.items(),
        event.reservationRequestId()
    );
}
~~~

Đoạn này chỉ minh họa ý tưởng. Nếu Inventory trả response đồng bộ, workflow cần lưu kết quả và xử lý timeout. Nếu dùng command event, kết quả đến qua event và state machine tiếp tục khi nhận được.

### 16.3. Khi các điều kiện đạt

~~~java
@Transactional
public void confirmOrder(OrderId orderId) {
    Order order = orderRepository.getRequired(orderId);
    order.confirm();
    orderRepository.save(order);

    outboxRepository.append(
        OutboxMessage.from(OrderConfirmed.from(order))
    );
}
~~~

OrderConfirmed được ghi cùng transaction với trạng thái Confirmed. Các consumer như Notification và Analytics có thể xử lý độc lập.

### 16.4. Notification consumer

~~~java
public void onOrderConfirmed(OrderConfirmed event) {
    notificationQueue.enqueue(
        event.eventId(),
        ConfirmationMessage.forOrder(event.orderId())
    );
}
~~~

Trong hệ thống thật, enqueue cũng cần durable delivery và idempotency. Nếu Notification Service dùng database riêng, có thể lưu inbox và notification job trong cùng transaction rồi worker gửi tới provider.

### 16.5. Lưu ý về transaction boundary

Không đặt một @Transactional bao quanh toàn bộ chuỗi network calls. Mỗi owner quản lý local transaction của mình. Workflow lưu trạng thái tiến trình và dùng command/event để tiếp tục hoặc compensation.

## 17. Bài tập phân tích quyết định

Với mỗi tác vụ sau, hãy quyết định gọi trực tiếp, event hay hybrid. Ghi rõ lý do và điều kiện:

1. Inventory cần xác nhận giữ hàng trước khi đơn chuyển Confirmed.
2. Payment provider có thể trả Pending và webhook kết quả đến sau.
3. Email xác nhận có thể gửi trễ tối đa một phút.
4. Search index cần cập nhật nhưng màn hình tìm kiếm chấp nhận dữ liệu stale ngắn hạn.
5. Loyalty chỉ cộng điểm khi đơn đã được giao và không bị hoàn.
6. Analytics cần nhận mọi đơn được ghi nhận để tính funnel.

### 17.1. Mẫu bảng quyết định

| Tác vụ | Invariant | Độ trễ cho phép | Lựa chọn | Cơ chế tin cậy |
|---|---|---|---|---|
| Giữ tồn kho | Không oversell | Theo SLA xác nhận đơn | Điền | Điền |
| Payment | Không authorize trùng | Theo chính sách đơn | Điền | Điền |
| Email | Không cần trước response | Ví dụ ≤ 1 phút | Điền | Điền |
| Search | Có thể stale ngắn hạn | Theo SLA tìm kiếm | Điền | Điền |
| Loyalty | Chỉ cộng sau điều kiện đủ | Có thể sau giao hàng | Điền | Điền |
| Analytics | Không làm thay đổi đơn | Xử lý sau | Điền | Điền |

### 17.2. Các câu hỏi cần trả lời

- Đơn được coi là thành công ở trạng thái nào?
- Tác vụ nào có thể fail mà không đổi kết quả đặt hàng?
- Nếu tác vụ bắt buộc thất bại sau khi đơn được tạo, trạng thái nào được lưu?
- Có thể retry an toàn không?
- Ai sở hữu dữ liệu và trạng thái?
- Có cần compensation không?
- Người dùng được thông báo trạng thái pending như thế nào?
- Hệ thống phát hiện backlog hoặc workflow bị kẹt ra sao?

## 18. Tiêu chí chọn phương án

Có thể dùng bảng sau để review quyết định:

| Tiêu chí | Gọi trực tiếp | Event | Hybrid |
|---|---|---|---|
| Cần kết quả ngay | Mạnh | Yếu nếu không chờ event | Mạnh cho phần được chọn |
| Nhiều consumer độc lập | Cần caller phối hợp | Phù hợp | Phù hợp cho hậu xử lý |
| Tác vụ có side effect lặp | Cần idempotency | Cần idempotency | Cần ở cả hai boundary |
| Consumer có availability thấp | Ảnh hưởng caller | Có thể buffer | Chỉ critical dependency ảnh hưởng caller |
| Cần trình tự nhiều bước | Orchestrator/caller | Saga/event workflow | Kết hợp |
| Đội ngũ vận hành broker hạn chế | Đơn giản hơn lúc đầu | Cần năng lực event operations | Cần năng lực cho phần async |
| Chấp nhận pending state | Có thể không cần nếu chờ đủ | Thường cần | Chỉ cho workflow bất đồng bộ |

Đừng chọn event-driven nếu nhóm chưa có cơ chế theo dõi, retry, replay và xử lý duplicate. Đừng chọn gọi trực tiếp chỉ để tránh vận hành broker nếu việc đó tạo critical path dài và làm mọi tác vụ phụ thuộc nhau.

## 19. Những sai lầm thường gặp

### 19.1. Phát event trước khi transaction commit

Consumer có thể xử lý một OrderPlaced trong khi Order transaction rollback. Dùng outbox hoặc cơ chế after-commit bền vững; callback in-memory sau commit vẫn có thể mất nếu process crash.

### 19.2. Gọi mọi service tuần tự trong request

Latency và availability coupling tăng theo số dependency. Phân loại tác vụ và chỉ giữ kết quả cần thiết trong critical path.

### 19.3. Coi response 200 là mọi hậu xử lý đã xong

Nếu API chỉ xác nhận đã ghi đơn, response cần biểu diễn trạng thái đó. Không tuyên bố email, shipment hoặc loyalty đã hoàn tất nếu chúng mới được enqueue.

### 19.4. Dùng event như một command không có owner

Event mô tả điều đã xảy ra. Nếu producer muốn một service thực hiện hành động và cần kết quả, hãy dùng command hoặc workflow contract phù hợp.

### 19.5. Không version event

Consumer release độc lập có thể gặp schema mới. Cần quy tắc tương thích, consumer contract test và kế hoạch deprecation.

### 19.6. Giả định event chỉ giao một lần

Consumer có thể xử lý lặp. Dùng event ID, inbox, unique constraint và idempotency cho side effect.

### 19.7. Không có cách khôi phục khi consumer dừng

Backlog có thể tăng vô hạn hoặc message bị dead-letter. Cần alert, replay và owner vận hành.

### 19.8. Dùng event để che giấu workflow không rõ

Nhiều consumer phản ứng với OrderPlaced nhưng không ai sở hữu trạng thái cuối của quy trình. Nếu cần phối hợp nhiều bước và compensation, cân nhắc Saga orchestration hoặc một workflow owner.

### 19.9. Trộn OrderPlaced và OrderConfirmed

Hai event có semantics khác nhau. Dùng sai event có thể khiến consumer bắt đầu shipment hoặc cộng loyalty trước khi điều kiện nghiệp vụ đạt.

### 19.10. Không xử lý hủy đơn và hoàn tiền

Workflow sau đặt hàng cần định nghĩa điều gì xảy ra nếu đơn bị hủy trong khi payment, inventory hoặc fulfillment đang xử lý. Không giả định các bước đã chạy có thể tự biến mất.

## 20. Quy trình đưa ra quyết định

Khi thiết kế xử lý sau đặt hàng:

1. **Định nghĩa thành công:** tạo đơn, xác nhận đơn hay hoàn tất toàn bộ fulfillment?
2. **Liệt kê tác vụ:** inventory, payment, shipment, notification, loyalty, search và analytics.
3. **Xác định owner:** service nào sở hữu dữ liệu và invariant của mỗi tác vụ?
4. **Phân loại critical path:** kết quả nào cần trước khi trả response hoặc chuyển trạng thái?
5. **Chọn giao tiếp:** gọi trực tiếp, command/event bất đồng bộ hay hybrid.
6. **Đặt transaction boundary:** không giả định HTTP/broker cùng transaction với database.
7. **Bảo vệ dual write:** dùng outbox khi cần lưu thay đổi và event cùng atomic commit.
8. **Định nghĩa state machine:** Pending, Confirmed, Failed, Unknown, Cancelled và trạng thái riêng của từng operation.
9. **Thiết kế idempotency:** request ID, event ID, inbox và unique constraint.
10. **Định nghĩa timeout/retry:** phân loại lỗi, backoff, giới hạn và circuit breaker.
11. **Thiết kế compensation:** release reservation, void/refund hoặc cancel shipment theo semantics nghiệp vụ.
12. **Thiết kế observability:** correlation ID, latency, backlog, lag, retry và trạng thái workflow.
13. **Kiểm thử failure path:** crash, duplicate, timeout, out-of-order, broker outage và partial success.
14. **Đánh giá UX:** response và trạng thái hiển thị có phản ánh đúng điều đã hoàn tất?
15. **Ghi quyết định:** lý do chọn, trade-off, SLO, owner và điều kiện xem xét lại.

## 21. Checklist review

- [ ] Đã định nghĩa chính xác ý nghĩa của “đặt hàng thành công”?
- [ ] Đã phân biệt invariant cần quyết định ngay với hậu xử lý?
- [ ] Mỗi tác vụ có service owner rõ ràng?
- [ ] Lời gọi đồng bộ chỉ nằm trên critical path cần thiết?
- [ ] Không giữ transaction database mở qua network call kéo dài?
- [ ] Order và event cần phát được lưu bền vững bằng outbox hoặc cơ chế tương đương?
- [ ] Event chỉ mô tả sự kiện đã xảy ra và có semantics rõ?
- [ ] Consumer có idempotency và xử lý duplicate?
- [ ] Có timeout, retry, dead-letter và replay?
- [ ] Có trạng thái Pending/Unknown và status query phù hợp?
- [ ] Có xử lý hủy đơn, compensation và reconciliation?
- [ ] Event schema có version và compatibility policy?
- [ ] Có metric cho outbox backlog, consumer lag và thời gian hội tụ?
- [ ] Response API không tuyên bố các tác vụ chưa hoàn tất?
- [ ] Quyết định có giải thích latency, availability, coupling và chi phí vận hành?

## 22. Ghi nhớ

- Không phải mọi công việc sau đặt hàng đều cần hoàn tất trước khi trả response.
- Gọi trực tiếp phù hợp khi caller cần kết quả ngay để bảo vệ invariant hoặc quyết định trạng thái hiện tại.
- Event phù hợp khi một sự kiện nghiệp vụ đã xảy ra và nhiều consumer có thể phản ứng độc lập sau đó.
- Event giảm coupling lời gọi nhưng tạo coupling qua schema, semantics và vận hành.
- Hybrid thường phù hợp khi giữ phần quyết định quan trọng trên critical path và xử lý side effect sau bằng event.
- Không giữ transaction database mở trong lúc chờ nhiều network call.
- Transactional Outbox giảm rủi ro dual write; consumer vẫn cần idempotency vì event có thể giao lặp.
- Pending, Unknown, retry, compensation và reconciliation phải được mô hình hóa rõ.
- Định nghĩa “đặt hàng thành công” trước khi chọn giao tiếp; trạng thái API phải phản ánh đúng điều đã hoàn tất.

Thiết kế tốt không cố biến mọi công việc thành đồng bộ hoặc bất đồng bộ. Nó đặt mỗi quyết định tại service sở hữu invariant, giữ critical path đủ ngắn, và dùng hợp đồng event rõ ràng cho công việc có thể xử lý sau. Nhờ vậy, các thành phần có thể tự chủ hơn mà vẫn bảo đảm đơn hàng được xác nhận đúng và các tác vụ hậu xử lý không bị mất khi hệ thống gặp lỗi.
