# Đánh đổi giữa tự chủ dữ liệu với nhất quán và giao dịch

Khi chia một hệ thống thành nhiều module hoặc dịch vụ, mỗi thành phần cần có quyền sở hữu dữ liệu đủ rõ để có thể thay đổi và triển khai theo nhịp riêng. Nhưng dữ liệu nghiệp vụ thường liên quan đến nhau. Một đơn hàng cần kiểm tra tồn kho, thanh toán và vận chuyển; một tài khoản cần bảo đảm số dư không âm; một lượt đặt chỗ cần tránh hai người cùng chiếm một chỗ. Nếu mỗi dịch vụ tự quản lý dữ liệu, việc phối hợp các thay đổi có thể tạo ra độ trễ, trạng thái trung gian và khả năng thất bại một phần.

**Tự chủ dữ liệu và nhất quán dữ liệu là hai mục tiêu cần được cân bằng theo invariant nghiệp vụ.** Tăng quyền tự chủ thường làm giảm truy cập trực tiếp vào dữ liệu của thành phần khác và giảm phụ thuộc triển khai. Đổi lại, một quy trình xuyên nhiều thành phần có thể không còn nằm trong một transaction ACID duy nhất. Hệ thống cần lựa chọn giữa giao dịch cục bộ, lời gọi đồng bộ, sự kiện bất đồng bộ, Saga, read model hoặc một cơ chế phối hợp khác.

Bài học này giải thích quyền sở hữu dữ liệu, các mức nhất quán, ranh giới transaction và những lựa chọn kiến trúc khi dữ liệu trải qua nhiều thành phần. Người học sẽ biết xác định invariant cần bảo vệ, chọn cơ chế phù hợp, xử lý trạng thái trung gian, thiết kế idempotency và đánh giá tác động vận hành. Mục tiêu của thiết kế liên kết lỏng là để mỗi thành phần kiểm soát dữ liệu của mình trong khi hợp đồng cộng tác giữa các thành phần vẫn rõ ràng.

## 1. Tự chủ dữ liệu là gì?

Tự chủ dữ liệu (data autonomy) là khả năng một module hoặc dịch vụ kiểm soát mô hình dữ liệu, quy tắc ghi, vòng đời, schema và cách thay đổi dữ liệu thuộc trách nhiệm của nó. Thành phần sở hữu dữ liệu quyết định cách lưu trữ và bảo vệ invariant nội bộ, đồng thời công bố cách các thành phần khác được phép đọc hoặc yêu cầu thay đổi.

### 1.1. Quyền sở hữu không chỉ là sở hữu một database

Một service có thể dùng chung một cụm database vật lý nhưng vẫn sở hữu riêng schema hoặc tập bảng của nó. Ngược lại, hai service có database riêng nhưng cùng dựa vào một file dữ liệu, một cache mutable hoặc một quy trình ghi ngoài luồng vẫn có thể bị coupling.

Quyền sở hữu cần làm rõ:

- ai có quyền ghi dữ liệu;
- ai định nghĩa schema và migration;
- ai duy trì invariant;
- ai quyết định retention và archival;
- ai công bố event hoặc API;
- ai chịu trách nhiệm khi dữ liệu sai hoặc không đồng bộ.

### 1.2. Dịch vụ sở hữu dữ liệu cần kiểm soát đường ghi

Ví dụ, Payment Service sở hữu giao dịch thanh toán. Order Service không nên cập nhật trực tiếp cột payment_status trong bảng giao dịch. Nó gửi yêu cầu hoặc xử lý event theo hợp đồng mà Payment công bố.

Nếu nhiều service cùng ghi một bảng, không có một owner duy nhất để kiểm soát invariant. Thay đổi schema hoặc logic có thể buộc nhiều nhóm phối hợp release.

### 1.3. Tự chủ dữ liệu không đồng nghĩa không chia sẻ dữ liệu

Các thành phần vẫn có thể chia sẻ thông tin qua:

- API truy vấn;
- command hoặc request;
- domain event;
- read model hoặc projection;
- snapshot dữ liệu được công bố;
- báo cáo hoặc data warehouse.

Điểm quan trọng là consumer nhận dữ liệu qua hợp đồng và biết độ mới, nguồn gốc, quyền sử dụng cũng như giới hạn nhất quán của nó.

### 1.4. Quyền sở hữu dữ liệu giúp giảm coupling

Khi schema nội bộ được bảo vệ, owner có thể đổi bảng, index, ORM, partition hoặc cách lưu trữ mà không buộc consumer sửa theo. Consumer phụ thuộc vào ý nghĩa và hợp đồng được công bố thay vì chi tiết triển khai.

## 2. Nhất quán dữ liệu là gì?

Nhất quán (consistency) có nhiều nghĩa trong hệ thống phần mềm. Cần xác định đang nói tới tính nhất quán của invariant nghiệp vụ, tính nhất quán giao dịch, hay việc các bản sao dữ liệu nhìn thấy cùng một giá trị.

### 2.1. Invariant nghiệp vụ

Invariant là điều kiện phải luôn đúng theo quy tắc nghiệp vụ. Ví dụ:

- số dư tài khoản không được âm;
- một chỗ ngồi chỉ được bán cho một đơn hàng;
- tổng số lượng đã phân bổ không vượt quá tồn kho có thể bán;
- một khoản thanh toán không được capture hai lần;
- một hóa đơn đã phát hành không được thay đổi tổng tiền tùy ý.

Invariant có thể chỉ liên quan một aggregate hoặc trải qua nhiều dịch vụ. Phạm vi của invariant quyết định nơi cần kiểm soát đồng bộ.

### 2.2. Consistency trong ACID

Trong một transaction cơ sở dữ liệu, ACID có nghĩa:

- **Atomicity:** các thay đổi trong transaction cùng commit hoặc cùng rollback;
- **Consistency:** transaction giữ các constraint và invariant mà database/application bảo vệ;
- **Isolation:** các transaction đồng thời không nhìn thấy trạng thái trung gian theo mức cô lập được chọn;
- **Durability:** dữ liệu đã commit được lưu bền vững theo cam kết của hệ thống.

ACID không tự bảo đảm mọi invariant phân tán nếu chúng nằm ngoài transaction boundary.

### 2.3. Consistency giữa các bản sao

Một service có thể cập nhật nguồn dữ liệu chính rồi phát event để các read model khác cập nhật. Trong khoảng thời gian giữa hai bước, các bản sao có thể khác nhau.

Đây là eventual consistency: nếu hệ thống tiếp tục hoạt động và event được xử lý thành công, các bản sao sẽ hội tụ sau một khoảng thời gian. Nó không có nghĩa dữ liệu được phép sai vô thời hạn; cần có giới hạn độ trễ, retry và cơ chế sửa sai.

### 2.4. Consistency cần được định nghĩa theo góc nhìn consumer

Một màn hình có thể chấp nhận số liệu tồn kho chậm vài giây. Một lệnh trừ tiền không thể dựa vào số dư cũ nếu điều đó cho phép chi tiêu vượt quá số dư.

Không nên chọn strong consistency hoặc eventual consistency chỉ theo sở thích công nghệ. Hãy xác định hành động nào cần dữ liệu mới nhất và hậu quả khi dữ liệu trễ.

## 3. Transaction boundary và phạm vi ACID

Transaction boundary là phạm vi các thay đổi được bảo vệ như một đơn vị commit/rollback. Boundary càng rộng qua nhiều thành phần, mức phối hợp và coupling vận hành càng tăng.

### 3.1. Transaction cục bộ

Một service thường có thể thực hiện transaction trong database mà nó sở hữu:

~~~java
@Transactional
public OrderId placeOrder(PlaceOrder command) {
    Order order = Order.create(command);
    orderRepository.save(order);
    outboxRepository.add(OrderPlaced.from(order));
    return order.id();
}
~~~

Order và outbox record được ghi trong cùng một transaction. Nếu commit thất bại, cả hai thay đổi đều rollback. Nếu commit thành công, event có thể được relay sau đó.

### 3.2. Transaction không tự mở rộng qua message broker

Một annotation transaction trên method không tự làm cho database commit và message publish trở thành một hành động atomic. Nếu database commit rồi publish thất bại, hệ thống có thể mất event. Nếu publish thành công nhưng database rollback, consumer có thể nhận một event không tương ứng với trạng thái đã commit.

Transactional Outbox giải quyết khoảng hở phổ biến này bằng cách lưu event vào cùng transaction với dữ liệu, sau đó một relay riêng gửi event.

### 3.3. Transaction xuyên nhiều database

Một transaction cần cập nhật database của Order và Inventory có thể đòi hỏi distributed transaction hoặc một quy trình phối hợp. Việc này làm tăng phụ thuộc vào transaction coordinator, network, driver, database và khả năng hỗ trợ XA/2PC.

Không phải mọi database hoặc dịch vụ ngoài đều tham gia được cùng transaction. Một API HTTP hoặc payment provider thường không thể rollback bằng database transaction của ứng dụng.

### 3.4. Transaction rộng làm tăng coupling

Khi nhiều service phải cùng tham gia một commit:

- các thành phần phải có mặt và phản hồi trong thời gian transaction;
- lỗi mạng có thể làm cả giao dịch bị treo hoặc rollback;
- thời gian giữ lock tăng;
- nâng cấp hoặc triển khai độc lập khó hơn;
- recovery và điều tra phức tạp hơn.

Vì vậy, transaction boundary nên nhỏ nhất có thể mà vẫn bảo vệ đúng invariant.

## 4. Phối hợp đồng bộ khi cần kết quả ngay

Một cách phối hợp là caller gọi service sở hữu dữ liệu và chờ kết quả trước khi tiếp tục. Cần phân biệt lời gọi đồng bộ với strong consistency: đồng bộ chỉ mô tả caller chờ response trong cùng luồng; nó không tự bảo đảm dữ liệu được đọc từ nguồn mới nhất, cũng không tạo một transaction ACID xuyên nhiều service. Semantics nhất quán phụ thuộc vào cách service owner thực hiện ghi, đọc, replication và trả kết quả.

### 4.1. Ví dụ kiểm tra tồn kho đồng bộ

Order Service gửi ReserveInventory tới Inventory Service và chỉ xác nhận đơn khi nhận được kết quả giữ hàng.

~~~mermaid
sequenceDiagram
    participant O as Order Service
    participant I as Inventory Service
    O->>I: Reserve(orderId, items)
    I->>I: Check and reserve in local transaction
    I-->>O: Reserved(reservationId)
    O->>O: Confirm order in local transaction
~~~

Lời gọi đồng bộ giúp caller nhận kết quả giữ hàng ngay trong request nếu Inventory phản hồi. Inventory có thể thực thi invariant tồn kho trong transaction riêng của nó. Caller vẫn cần xử lý timeout và trường hợp response bị mất sau khi reservation đã commit.

### 4.2. Không có một transaction ACID xuyên hai service

Sau khi Inventory commit reservation, Order có thể gặp lỗi trước khi ghi nhận đơn. Reservation đã tồn tại nhưng caller chưa biết kết quả. Đây là một tình huống thất bại một phần cần được xử lý bằng idempotency, truy vấn trạng thái, timeout policy hoặc compensation.

### 4.3. Availability coupling

Nếu Order cần gọi Inventory đồng bộ để hoàn tất request, Inventory trở thành dependency về availability và latency của đường đi đó. Khi Inventory chậm hoặc unavailable, Order có thể không hoàn tất use case.

Đây là một đánh đổi có thể chấp nhận nếu việc xác nhận tồn kho cần kết quả tức thì. Cần timeout, bulkhead, circuit breaker và trải nghiệm lỗi phù hợp.

### 4.4. Khi nào synchronous check phù hợp?

Thường phù hợp khi:

- caller cần quyết định ngay;
- invariant không thể chờ hội tụ;
- API có latency và availability phù hợp;
- hành vi khi timeout được định nghĩa;
- kết quả có thể truy vấn hoặc lặp lại an toàn.

Không nên dùng lời gọi đồng bộ chỉ vì nó dễ viết hơn khi nghiệp vụ thực sự chấp nhận xử lý bất đồng bộ.

## 5. Eventual consistency và xử lý bất đồng bộ

Với eventual consistency, một service cập nhật dữ liệu thuộc sở hữu của nó rồi phát sự kiện để thành phần khác cập nhật trạng thái liên quan.

### 5.1. Ví dụ đơn hàng và thanh toán

Order Service tạo đơn ở trạng thái PendingPayment và phát OrderPlaced. Payment Service nhận event, tạo yêu cầu thanh toán và phát PaymentAuthorized hoặc PaymentDeclined. Order Service cập nhật trạng thái theo event.

~~~mermaid
sequenceDiagram
    participant O as Order Service
    participant B as Broker
    participant P as Payment Service
    O->>O: Save PendingPayment + Outbox
    O-->>B: OrderPlaced
    B-->>P: OrderPlaced
    P->>P: Create payment in local transaction
    P-->>B: PaymentAuthorized or PaymentDeclined
    B-->>O: Payment result event
    O->>O: Update order status
~~~

Mỗi service giữ transaction cục bộ và sở hữu dữ liệu của mình. Trong khoảng thời gian chờ event, trạng thái đơn là PendingPayment.

### 5.2. Trạng thái trung gian phải được mô hình hóa

Không nên giả định một command bất đồng bộ trả về thành công cuối cùng ngay khi được nhận. API có thể trả Accepted cùng operation ID, sau đó caller truy vấn trạng thái hoặc nhận notification.

Các trạng thái như Pending, Processing, Authorized, Declined, Cancelled và Unknown cần ý nghĩa rõ. UI và consumer phải biết trạng thái nào là tạm thời, trạng thái nào là cuối cùng.

### 5.3. Độ trễ hội tụ là một thuộc tính cần đo

Hệ thống nên định nghĩa:

- độ trễ event bình thường và tối đa mục tiêu;
- thời gian một operation có thể ở trạng thái pending;
- retry và backoff;
- cách phát hiện consumer lag;
- cảnh báo khi event bị kẹt;
- quy trình đối soát và replay.

Nếu không đo, eventual consistency có thể trở thành dữ liệu stale không ai nhận ra.

### 5.4. UX phải phản ánh độ nhất quán

Một màn hình có thể hiển thị “Đang xử lý thanh toán” thay vì báo đơn đã hoàn tất. Một báo cáo có thể ghi thời điểm cập nhật gần nhất. Consumer cần biết dữ liệu là snapshot hay trạng thái mới nhất.

Không nên che trạng thái pending bằng cách hiển thị một kết quả cuối cùng chưa được xác nhận.

## 6. Database per service và shared database

Database per service là cách tổ chức quyền sở hữu dữ liệu: mỗi service kiểm soát kho dữ liệu riêng và các service khác truy cập qua hợp đồng. Nó không nhất thiết yêu cầu mỗi service có một máy chủ database vật lý riêng.

### 6.1. Shared database với nhiều writer

~~~mermaid
flowchart TD
    A["Order Service"]
    B["Payment Service"]
    C["Inventory Service"]
    DB[("Shared Database")]
    A --> DB
    B --> DB
    C --> DB
~~~

Khi nhiều service cùng ghi vào schema hoặc bảng của nhau, ownership bị mờ. Một migration có thể phá nhiều consumer; logic nghiệp vụ có thể được thực hiện ở nhiều nơi; quyền truy cập khó giới hạn.

### 6.2. Shared database với schema ownership rõ

Một cụm database có thể chứa schema riêng cho từng service. Quyền truy cập database chỉ cho phép service owner ghi schema của nó; service khác dùng API hoặc read model.

Điều này có thể là bước chuyển tiếp thực tế trước khi tách database vật lý. Nhưng cần bảo đảm quyền, migration và hợp đồng không bị biến thành shared schema ngầm.

### 6.3. Database riêng tăng tự chủ nhưng tăng chi phí vận hành

Mỗi service có thể cần:

- migration pipeline;
- backup và restore;
- monitoring;
- connection pool;
- credential và quyền;
- retention và archival;
- capacity planning;
- disaster recovery.

Nếu hệ thống có nhiều module nhỏ và một nhóm vận hành hạn chế, tách database vật lý cho mọi module có thể làm tăng chi phí nhiều hơn lợi ích. Logical ownership rõ có thể là bước đầu hợp lý.

### 6.4. Read model không phải quyền ghi chung

Một service có thể công bố dữ liệu qua projection hoặc read replica để consumer truy vấn. Consumer chỉ đọc bản sao được công bố, không được cập nhật nguồn dữ liệu owner.

Read model có thể stale và cần ghi rõ độ trễ, nguồn dữ liệu, thời điểm cập nhật và quy tắc rebuild.

## 7. Giữ transaction cục bộ bằng Transactional Outbox

Transactional Outbox là mẫu thiết kế giúp cập nhật dữ liệu và ghi nhận sự kiện cần phát trong cùng transaction của một service.

### 7.1. Vấn đề dual write

Một đoạn code thường gặp:

~~~java
@Transactional
public void confirmOrder(Order order) {
    orderRepository.save(order);
    eventPublisher.publish(OrderConfirmed.from(order));
}
~~~

Nếu database commit nhưng publish thất bại, consumer không nhận được event. Nếu publish thành công nhưng database rollback, event mô tả trạng thái chưa tồn tại. Hai hệ thống không cùng transaction nên dual write có thể tạo trạng thái không nhất quán.

### 7.2. Ghi outbox cùng transaction

~~~java
@Transactional
public void confirmOrder(Order order) {
    order.confirm();
    orderRepository.save(order);

    OutboxMessage message = OutboxMessage.create(
        EventId.random(),
        "OrderConfirmed",
        OrderConfirmed.from(order)
    );
    outboxRepository.save(message);
}
~~~

Order và OutboxMessage commit hoặc rollback cùng nhau. Một relay đọc các bản ghi chưa gửi và publish lên broker.

### 7.3. Relay có thể gửi lặp

Relay có thể gửi message rồi crash trước khi đánh dấu đã gửi. Khi khởi động lại, nó có thể gửi lại message. Vì vậy, Outbox thường cung cấp at-least-once delivery; consumer cần idempotency hoặc deduplication.

Không nên giả định một message được publish đúng một lần chỉ vì có outbox.

### 7.4. Theo dõi outbox

Các chỉ số hữu ích:

- số message pending;
- tuổi của message cũ nhất;
- publish failure;
- retry count;
- thời gian từ commit tới publish;
- số message bị poison hoặc chuyển dead-letter.

Outbox cũng cần chính sách cleanup, retention và xử lý message không thể gửi.

## 8. Inbox, idempotency và xử lý message lặp

Message broker và relay có thể giao một event nhiều lần. Consumer cần xử lý lặp an toàn.

### 8.1. Inbox pattern

Consumer lưu event ID đã xử lý cùng với thay đổi dữ liệu của nó trong một transaction cục bộ:

~~~java
@Transactional
public void handle(OrderPlaced event) {
    // insertIfAbsent is atomic and event_id has a unique constraint.
    if (!inboxRepository.insertIfAbsent(event.eventId())) {
        return;
    }

    paymentRepository.createPendingPayment(event.orderId());
}
~~~

insertIfAbsent thực hiện insert có kiểm soát xung đột bằng unique constraint trên event ID. Nếu transaction commit, cả thay đổi payment và inbox record được lưu. Nếu rollback, cả hai cùng rollback. Khi event được giao lại, thao tác insert trả về false và consumer bỏ qua duplicate. Cách triển khai cụ thể có thể dùng INSERT ... ON CONFLICT DO NOTHING hoặc cơ chế tương đương của database.

### 8.2. Idempotency key

Với API command, caller có thể gửi request ID ổn định. Service owner lưu kết quả theo key để request lặp không tạo side effect thứ hai.

Idempotency cần xác định:

- phạm vi key;
- thời gian lưu;
- cùng key nhưng payload khác xử lý thế nào;
- request đang xử lý có kết quả gì;
- dữ liệu nào được trả lại khi retry.

### 8.3. Idempotent không có nghĩa mọi thao tác lặp đều vô hại

Một handler có thể idempotent về trạng thái database nhưng vẫn gửi email hai lần hoặc gọi provider hai lần nếu side effect nằm ngoài transaction. Cần deduplicate hoặc quản lý side effect riêng.

### 8.4. Event ordering

Nếu hai event cùng aggregate đến sai thứ tự, consumer có thể ghi đè trạng thái mới bằng trạng thái cũ. Có thể dùng aggregate version, sequence number hoặc optimistic concurrency để phát hiện event cũ.

Không nên dựa vào ordering toàn cục nếu broker chỉ bảo đảm ordering trong một partition hoặc key cụ thể.

## 9. Saga cho quy trình xuyên nhiều dịch vụ

Khi một use case gồm nhiều transaction cục bộ, Saga mô hình hóa chuỗi bước và cách xử lý khi một bước thất bại.

### 9.1. Ví dụ đặt hàng

Một quy trình có thể gồm:

1. tạo đơn Pending;
2. giữ tồn kho;
3. authorize thanh toán;
4. xác nhận đơn;
5. phát yêu cầu giao hàng.

Mỗi bước commit trong service sở hữu dữ liệu. Nếu một bước thất bại, Saga điều phối hành động tiếp theo hoặc compensation.

~~~mermaid
flowchart TD
    A["Create Pending Order"]
    B["Reserve Inventory"]
    C["Authorize Payment"]
    D["Confirm Order"]
    E["Request Shipment"]
    F["Release Inventory"]
    G["Void / Refund Payment"]
    H["Mark Order Failed"]
    A --> B --> C --> D --> E
    B -->|Failure| H
    C -->|Failure| F
    F --> H
    D -->|Failure| G
    G --> F
    F --> H
~~~

Sơ đồ là ví dụ đơn giản; thứ tự compensation phải theo trạng thái thực tế và capability của từng service.

### 9.2. Compensation không phải rollback vật lý

Nếu payment đã capture, refund là một giao dịch mới chứ không xóa giao dịch capture. Nếu hàng đã được gửi, không thể giả định chỉ cần đổi trạng thái đơn là hàng tự quay lại.

Compensation phải được định nghĩa theo nghiệp vụ, có thể thất bại và cần retry hoặc can thiệp thủ công.

### 9.3. Orchestration

Một orchestrator giữ trạng thái Saga và gửi command tới các service. Cách này giúp thấy rõ trình tự, timeout và compensation, nhưng tạo một thành phần điều phối có trách nhiệm và dependency riêng.

Orchestrator không nên sở hữu dữ liệu nội bộ của participant. Nó chỉ quản lý tiến trình phối hợp và trạng thái Saga.

### 9.4. Choreography

Trong choreography, service phản ứng với event của service khác và phát event tiếp theo. Cách này giảm điều phối tập trung nhưng luồng nghiệp vụ có thể khó lần theo khi nhiều event và consumer tương tác.

Cần event naming, correlation ID, tracing, ownership và tài liệu luồng rõ ràng.

### 9.5. Chọn theo độ phức tạp

Một quy trình hai bước đơn giản có thể dùng choreography. Một quy trình nhiều nhánh, timeout và compensation có thể dễ kiểm soát hơn với orchestration. Không nên chọn chỉ theo xu hướng.

## 10. Đánh đổi giữa nhất quán mạnh và eventual consistency

Không có một mức consistency phù hợp cho mọi dữ liệu. Có thể dùng nhiều mức trong cùng hệ thống tùy invariant.

| Tiêu chí | Phối hợp đồng bộ với kết quả nhất quán theo hợp đồng | Phối hợp bất đồng bộ và eventual consistency |
|---|---|---|
| Kết quả cho caller | Có response trong request; semantics đọc/ghi do hợp đồng quy định | Thường nhận trạng thái accepted/pending rồi nhận kết quả sau |
| Độ trễ | Phụ thuộc các service trong đường gọi | Có thể trả lời nhanh, xử lý sau |
| Availability | Bị ảnh hưởng bởi dependency đồng bộ trong critical path | Có thể tiếp tục nhận command nếu thiết kế cho phép |
| Trạng thái trung gian | Ít lộ hơn với caller, nhưng vẫn có lỗi một phần | Phải mô hình hóa rõ |
| Recovery | Timeout, retry, query trạng thái | Retry event, replay, reconciliation |
| Coupling | Tăng coupling về latency và availability | Tăng coupling qua schema/event và vận hành |
| Phù hợp | Caller cần kết quả ngay và owner có thể bảo vệ invariant đồng bộ | Workflow chấp nhận độ trễ hội tụ |

Lời gọi đồng bộ và strong consistency không phải hai tên gọi cho cùng một cơ chế. Một API đồng bộ có thể đọc từ replica trễ; ngược lại, một hệ thống event-driven vẫn có thể bảo vệ invariant cục bộ bằng transaction mạnh tại owner.

### 10.1. Strong consistency có chi phí

Lời gọi đồng bộ tạo dependency trong critical path. Caller phải xử lý timeout, lỗi mạng và trường hợp kết quả không xác định. Nếu chain gồm nhiều service, xác suất một dependency chậm hoặc lỗi tăng.

### 10.2. Eventual consistency có chi phí

Hệ thống cần state machine, event versioning, idempotency, retry, dead-letter, reconciliation và UX cho pending. Người vận hành cần theo dõi lag và message failure.

### 10.3. Không nên chọn eventual consistency cho invariant không thể bù trừ

Nếu hai request đồng thời có thể cùng chiếm một chỗ duy nhất, eventual consistency đơn thuần có thể tạo oversell. Cần atomic reservation hoặc cơ chế concurrency control tại owner của inventory.

### 10.4. Không nên dùng strong consistency cho mọi read

Một dashboard tổng hợp có thể chấp nhận dữ liệu trễ vài giây. Gọi nhiều service đồng bộ cho mỗi lần refresh có thể tăng latency và availability coupling mà không tạo giá trị nghiệp vụ tương xứng.

## 11. CQRS và read model để giảm coupling truy vấn

Command Query Responsibility Segregation (CQRS) tách mô hình xử lý thay đổi khỏi mô hình đọc khi nhu cầu của chúng khác nhau.

### 11.1. Write model do owner kiểm soát

Service sở hữu aggregate và invariant. Command đi vào service owner, được xác thực và cập nhật trong local transaction.

### 11.2. Read model được xây từ event hoặc projection

Một consumer có thể xây projection phục vụ màn hình hoặc báo cáo. Projection chỉ chứa dữ liệu cần thiết cho truy vấn và có thể được rebuild từ nguồn sự kiện nếu thiết kế hỗ trợ.

### 11.3. Read model có độ trễ

Consumer cần biết projection được cập nhật bất đồng bộ. Nếu người dùng vừa tạo đơn rồi mở màn hình chi tiết, màn hình có thể chưa thấy dữ liệu ngay.

Có thể dùng read-your-writes token, truy vấn tạm thời tới owner hoặc hiển thị trạng thái đang cập nhật. Không nên âm thầm giả định projection luôn mới nhất.

### 11.4. Read model không nên trở thành nguồn ghi thứ hai

Nếu consumer bắt đầu cập nhật projection rồi coi nó là nguồn sự thật cho nghiệp vụ, hệ thống có thể có hai owner cho cùng dữ liệu. Phải phân biệt projection phục vụ query với nguồn dữ liệu có thẩm quyền.

## 12. Định nghĩa invariant và đặt nó tại đúng owner

Quyết định consistency nên bắt đầu từ invariant, sau đó xác định nơi có đủ dữ liệu và quyền để bảo vệ invariant đó.

### 12.1. Invariant cục bộ

Ví dụ: một đơn hàng không được có tổng tiền âm. Nếu Order sở hữu các dòng đơn và quy tắc tính tiền, invariant nên được kiểm tra trong Order domain và transaction của Order.

### 12.2. Invariant thuộc một service

Ví dụ: số dư không được âm. Account Service sở hữu số dư và phải thực hiện kiểm tra cùng cập nhật trong một transaction có concurrency control phù hợp.

### 12.3. Invariant xuyên dịch vụ

Ví dụ: đơn chỉ được xác nhận sau khi tồn kho được giữ và thanh toán được authorize. Không thể giả định một local transaction của Order tự bảo vệ dữ liệu Inventory và Payment.

Có thể dùng Saga để điều phối các bước, nhưng cần định nghĩa:

- trạng thái trung gian;
- điều kiện thành công;
- timeout;
- compensation;
- trạng thái cuối;
- reconciliation khi không thể tự phục hồi.

### 12.4. Không chuyển invariant sang consumer

Nếu Order đọc trực tiếp bảng Inventory rồi tự quyết định trừ tồn, Inventory không còn sở hữu invariant. Hãy gửi command tới Inventory để owner thực thi reservation.

## 13. Xử lý timeout và kết quả chưa xác định

Một lỗi mạng không cho biết chắc chắn thao tác đã thất bại. Request có thể đã được service nhận và commit trước khi response bị mất.

### 13.1. Không coi timeout là rollback

Ví dụ, Payment Service đã authorize giao dịch nhưng response không đến Order. Nếu Order retry bằng một request mới, có thể tạo giao dịch thứ hai.

### 13.2. Dùng request ID ổn định

Mỗi business command cần một idempotency key ổn định qua retry. Service owner lưu kết quả hoặc trạng thái xử lý để cùng request không tạo side effect lặp.

### 13.3. Truy vấn trạng thái

Khi kết quả chưa xác định, caller có thể truy vấn theo request ID hoặc operation ID. Không tạo command mới chỉ vì chưa nhận được response.

### 13.4. Retry có giới hạn

Retry cần:

- phân biệt lỗi retryable và non-retryable;
- backoff và jitter;
- giới hạn số lần;
- timeout tổng;
- idempotency;
- circuit breaker khi dependency lỗi kéo dài.

Retry không có giới hạn có thể khuếch đại sự cố và làm tăng tải lên service đang gặp vấn đề.

## 14. Reconciliation và sửa sai

Trong hệ thống eventual consistency, retry không phải lúc nào cũng đủ. Một event có thể bị dead-letter, một consumer có thể xử lý sai hoặc hai nguồn dữ liệu có thể lệch nhau.

### 14.1. Reconciliation là gì?

Reconciliation là quy trình đối chiếu trạng thái giữa các nguồn có liên quan, phát hiện chênh lệch và đưa hệ thống về trạng thái được chấp nhận theo quy tắc nghiệp vụ.

Ví dụ:

- Order đang PendingPayment quá lâu;
- Payment provider báo Authorized;
- Order chưa nhận PaymentAuthorized event.

Một reconciliation job có thể truy vấn trạng thái Payment theo payment ID rồi cập nhật Order qua hợp đồng phù hợp.

### 14.2. Không dùng job sửa dữ liệu trực tiếp xuyên owner

Job đối soát nên gọi API hoặc phát command tới service sở hữu dữ liệu cần sửa. Nếu job ghi thẳng vào bảng của service khác, nó tạo đường ghi ngoài ownership và có thể bỏ qua invariant.

### 14.3. Có audit và khả năng tái chạy

Reconciliation cần ghi:

- đối tượng được kiểm tra;
- trạng thái trước/sau;
- nguồn bằng chứng;
- hành động đã thực hiện;
- correlation ID;
- lỗi và retry;
- người phê duyệt nếu cần thao tác thủ công.

Job phải idempotent hoặc có cơ chế tránh thực hiện compensation hai lần.

## 15. Lựa chọn giữa các chiến lược phối hợp

Không có một mẫu duy nhất giải quyết mọi nhu cầu. Hãy chọn theo invariant, độ trễ, mức độ tự chủ và chi phí vận hành.

| Chiến lược | Khi phù hợp | Đánh đổi chính |
|---|---|---|
| Một local ACID transaction | Dữ liệu và invariant thuộc cùng owner | Phạm vi transaction cục bộ |
| Synchronous API | Caller cần quyết định ngay | Latency và availability coupling |
| Transactional Outbox | Cần ghi dữ liệu và phát event đáng tin cậy | Relay, duplicate và vận hành outbox |
| Eventual consistency | Chấp nhận trạng thái trung gian và hội tụ | Retry, lag, reconciliation và UX |
| Saga orchestration | Workflow nhiều bước, nhiều nhánh | Orchestrator và trạng thái tiến trình |
| Saga choreography | Quy trình event-driven tương đối đơn giản | Luồng phân tán khó lần theo |
| CQRS/read model | Nhu cầu đọc khác mô hình ghi | Projection stale và rebuild |
| Distributed transaction | Có yêu cầu atomic xuyên resource và hạ tầng hỗ trợ | Coordinator, lock, availability và vận hành phức tạp |

### 15.1. Distributed transaction không phải lựa chọn mặc định

Two-phase commit có thể cung cấp atomic commit giữa resource manager hỗ trợ giao thức. Nhưng coordinator và participant cần phối hợp; lỗi mạng hoặc coordinator có thể khiến transaction ở trạng thái chờ. Nhiều dịch vụ HTTP và provider bên ngoài không tham gia XA.

Chỉ cân nhắc khi yêu cầu atomicity thật sự cần thiết, các hệ thống hỗ trợ, phạm vi participant nhỏ và nhóm có khả năng vận hành, khôi phục.

### 15.2. Một hệ thống có thể kết hợp nhiều chiến lược

Ví dụ:

- Account Service dùng local transaction để giữ invariant số dư;
- API đồng bộ kiểm tra hạn mức trước một giao dịch;
- Outbox phát AccountDebited;
- Reporting cập nhật read model bất đồng bộ;
- Saga điều phối thanh toán và giao hàng.

Mỗi boundary dùng cơ chế phù hợp với invariant của nó.

## 16. Ví dụ: đặt hàng, giữ kho và thanh toán

Một use case tạo đơn có ba owner:

- Order Service sở hữu đơn hàng;
- Inventory Service sở hữu số lượng và reservation;
- Payment Service sở hữu authorization/capture.

### 16.1. Phân định dữ liệu

| Dữ liệu | Owner | Consumer được phép |
|---|---|---|
| Order status và order lines | Order | Payment, Inventory qua command/event cần thiết |
| Available stock và reservation | Inventory | Order qua reserve/release API hoặc event |
| Payment status và provider reference | Payment | Order qua payment command/event |
| Order summary cho dashboard | Read model/reporting | Các consumer đọc theo hợp đồng |

### 16.2. Xác định invariant

- Inventory không cho reservation vượt lượng có thể giữ.
- Payment không tạo hai authorization cho cùng request ID.
- Order chỉ xác nhận khi các điều kiện nghiệp vụ cần thiết đã đạt.
- Một reservation không được giữ vô hạn nếu thanh toán không hoàn tất.

### 16.3. Quy trình Saga minh họa

1. Order tạo Pending và phát OrderPlaced qua outbox.
2. Inventory nhận event, giữ hàng và phát InventoryReserved hoặc InventoryRejected.
3. Nếu giữ hàng thất bại, Order chuyển sang Rejected hoặc OutOfStock.
4. Nếu giữ hàng thành công, Payment nhận command authorize.
5. Payment phát PaymentAuthorized hoặc PaymentDeclined.
6. Nếu authorize thành công, Order chuyển Confirmed và phát OrderConfirmed.
7. Nếu authorize thất bại, Inventory nhận ReleaseReservation; Order chuyển PaymentFailed sau khi trạng thái được xử lý.

### 16.4. Trạng thái thất bại giữa chừng

Nếu Payment đã authorize nhưng Order không nhận event, Saga có thể vẫn ở trạng thái pending. Reconciliation truy vấn Payment theo ID để xác định kết quả, sau đó tiếp tục hoặc compensation.

Nếu Inventory đã release nhưng event bị giao lặp, consumer cần idempotency để không làm giảm tồn kho hai lần.

### 16.5. Trải nghiệm người dùng

API tạo đơn có thể trả operation ID và trạng thái Pending. Client có thể poll hoặc nhận notification khi đơn chuyển trạng thái. Không nên trả “đã xác nhận” trước khi điều kiện xác nhận thực sự hoàn tất.

## 17. Đánh giá chi phí và rủi ro vận hành

Tự chủ dữ liệu có thể giảm coupling lúc phát triển nhưng tăng công việc vận hành. Cần đưa chi phí đó vào quyết định.

### 17.1. Chi phí của dữ liệu phân tán

- nhiều database và schema;
- nhiều migration;
- backup/restore riêng;
- monitoring và alert;
- message broker và consumer;
- retry, dead-letter và replay;
- reconciliation;
- distributed tracing;
- xử lý incident xuyên nhiều team.

### 17.2. Chi phí của shared database

- thay đổi schema cần phối hợp;
- quyền ghi khó phân định;
- migration có thể ảnh hưởng nhiều service;
- logic nghiệp vụ có thể bị sao chép;
- khó triển khai hoặc thay database độc lập;
- một sự cố database ảnh hưởng nhiều thành phần.

### 17.3. Chi phí của synchronous coupling

- dependency phải sẵn sàng trong critical path;
- latency cộng dồn;
- timeout và retry;
- circuit breaker và bulkhead;
- xử lý kết quả chưa xác định;
- test tích hợp nhiều service.

### 17.4. Chi phí của eventual consistency

- state machine và trạng thái trung gian;
- event schema/versioning;
- idempotency và deduplication;
- outbox/inbox;
- monitoring lag;
- reconciliation;
- UX cho pending và eventual update.

### 17.5. So sánh tổng chi phí

Không chỉ so sánh số lượng database hoặc số API. Hãy tính cả:

- thời gian phát triển;
- số nhóm cần phối hợp;
- độ phức tạp deploy;
- khả năng khôi phục;
- chi phí điều tra;
- rủi ro dữ liệu;
- chi phí tuân thủ và bảo mật.

## 18. Các sai lầm thường gặp

### 18.1. Tách database nhưng không tách ownership

Hai service có database riêng nhưng vẫn cùng sửa dữ liệu qua batch hoặc shared credential. Quyền sở hữu chỉ tồn tại trên sơ đồ.

### 18.2. Dùng shared database như API

Consumer đọc và ghi bảng nội bộ vì thuận tiện. Schema trở thành hợp đồng ngầm và mọi migration cần phối hợp.

### 18.3. Chọn eventual consistency cho mọi thứ

Một số invariant như không bán vượt tồn kho cần được bảo vệ ngay tại owner. Eventual consistency không tự ngăn race condition.

### 18.4. Chọn synchronous call cho mọi truy vấn

Dashboard hoặc báo cáo có thể chấp nhận read model stale. Gọi nhiều service mỗi lần đọc tạo latency và availability coupling không cần thiết.

### 18.5. Coi event publish là hoàn tất nghiệp vụ

Event được publish có thể chỉ có nghĩa một bước đã hoàn tất. Consumer cần biết sự kiện đó là OrderPlaced, PaymentAuthorized hay OrderConfirmed. Tên event phải phản ánh sự kiện nghiệp vụ đã xảy ra.

### 18.6. Không mô hình hóa trạng thái pending

Nếu hệ thống chỉ có Success và Failure, timeout hoặc xử lý bất đồng bộ có thể bị gán sai. Cần trạng thái chưa xác định hoặc đang xử lý khi phù hợp.

### 18.7. Dùng retry không có idempotency

Retry sau timeout có thể tạo giao dịch hoặc side effect trùng. Idempotency phải được bảo vệ tại service thực hiện tác vụ.

### 18.8. Compensation được xem như rollback

Refund, release reservation hoặc cancel shipment là hành động nghiệp vụ mới và có thể thất bại. Chúng cần retry, audit và xử lý ngoại lệ.

### 18.9. Không có reconciliation

Dead-letter hoặc mất consumer có thể khiến trạng thái lệch kéo dài. Cần cơ chế phát hiện và đối soát.

### 18.10. Chọn distributed transaction chỉ để tránh thiết kế trạng thái

Distributed transaction có chi phí hạ tầng và availability. Nó không thay thế việc xác định owner, contract, timeout và recovery.

### 18.11. Read model trở thành nguồn sự thật thứ hai

Consumer sửa projection rồi dùng nó để quyết định invariant thay cho owner. Điều này làm ownership mờ và có thể tạo dữ liệu mâu thuẫn.

## 19. Quy trình lựa chọn consistency và transaction boundary

Khi thiết kế một workflow có dữ liệu thuộc nhiều thành phần, hãy đi theo trình tự:

1. **Liệt kê dữ liệu:** xác định từng aggregate, bảng và nguồn sự thật.
2. **Chỉ định owner:** ai có quyền ghi và giữ invariant?
3. **Viết invariant:** điều kiện nào không được vi phạm?
4. **Xác định phạm vi invariant:** cục bộ trong một owner hay xuyên nhiều owner?
5. **Phân loại hành động:** cần kết quả ngay hay chấp nhận xử lý bất đồng bộ?
6. **Đặt transaction boundary:** giữ thay đổi cục bộ trong transaction nhỏ nhất đủ bảo vệ invariant.
7. **Chọn hợp đồng phối hợp:** command, query, event hoặc read model.
8. **Xử lý dual write:** cân nhắc outbox/inbox khi database và broker cần phối hợp.
9. **Thiết kế trạng thái:** pending, success, failure, unknown và compensation.
10. **Thiết kế idempotency:** bảo vệ retry và duplicate.
11. **Định nghĩa recovery:** retry, dead-letter, replay, reconciliation và manual intervention.
12. **Đo độ trễ:** đặt SLO cho event lag và thời gian hoàn tất workflow.
13. **Kiểm thử failure path:** timeout, crash, duplicate, out-of-order và partial failure.
14. **Đánh giá vận hành:** monitoring, tracing, ownership và runbook.
15. **Review trade-off:** so sánh lợi ích tự chủ với chi phí consistency và vận hành.

## 20. Checklist review thiết kế

Trước khi chọn shared database, database per service, synchronous API hoặc event-driven workflow, hãy hỏi:

- [ ] Mỗi tập dữ liệu có owner rõ ràng?
- [ ] Ai có quyền ghi và ai chỉ được đọc?
- [ ] Invariant nào cần được bảo vệ ngay lập tức?
- [ ] Invariant nằm trong một service hay xuyên nhiều owner?
- [ ] Transaction boundary có đang mở rộng qua network không?
- [ ] Consumer có chấp nhận dữ liệu stale không?
- [ ] Trạng thái pending và unknown được biểu diễn thế nào?
- [ ] API đồng bộ có timeout và availability budget phù hợp?
- [ ] Event có schema, version, semantics và owner?
- [ ] Dual write được xử lý bằng outbox hoặc cơ chế tương đương?
- [ ] Consumer có idempotency và deduplication?
- [ ] Ordering và consistency của read model được xác định?
- [ ] Saga có compensation và recovery rõ?
- [ ] Có reconciliation cho trạng thái không hội tụ?
- [ ] Có thể thay đổi schema mà không buộc nhiều service release cùng lúc?
- [ ] Chi phí vận hành có phù hợp năng lực nhóm?

## 21. Ghi nhớ

- Tự chủ dữ liệu là quyền kiểm soát schema, ghi dữ liệu, invariant và vòng đời, không chỉ là một database riêng.
- Invariant nghiệp vụ cần được đặt tại owner có đủ dữ liệu và quyền để bảo vệ nó.
- Local ACID transaction bảo vệ thay đổi trong một transaction boundary; nó không tự bao phủ message broker hoặc service bên ngoài.
- Synchronous API cho kết quả trực tiếp nhưng tạo coupling về latency và availability.
- Eventual consistency tăng quyền tự chủ nhưng cần trạng thái trung gian, retry, idempotency, monitoring và reconciliation.
- Transactional Outbox giúp phối hợp database commit với việc phát event; consumer vẫn cần xử lý duplicate.
- Saga phối hợp các transaction cục bộ; compensation là hành động nghiệp vụ mới chứ không phải rollback vật lý.
- CQRS/read model hỗ trợ truy vấn và giảm coupling đọc nhưng có độ trễ và không thay nguồn dữ liệu có thẩm quyền.
- Chọn mức consistency theo invariant và hậu quả nghiệp vụ, không áp dụng một chiến lược cho toàn hệ thống.

Thiết kế tốt đặt dữ liệu và invariant tại owner phù hợp, giữ transaction cục bộ khi có thể, và công bố hợp đồng phối hợp với mức nhất quán rõ ràng. Nhờ đó, các thành phần có thể tự chủ thay đổi trong khi hệ thống vẫn kiểm soát được trạng thái trung gian, lỗi một phần và tính đúng đắn của nghiệp vụ.
