# Phân biệt phối hợp tập trung với phối hợp qua các sự kiện

Một quy trình nghiệp vụ thường cần nhiều thành phần cộng tác. Ví dụ, khi xác nhận đơn hàng, hệ thống có thể phải kiểm tra tồn kho, thu tiền, tạo yêu cầu giao hàng và gửi thông báo. Các thành phần cần biết khi nào công việc bắt đầu, kết quả nào đã xảy ra và bước tiếp theo nên được thực hiện.

Có hai cách tổ chức phối hợp phổ biến. **Phối hợp tập trung (orchestration)** dùng một thành phần điều phối để quyết định thứ tự gọi, xử lý kết quả và điều khiển toàn bộ quy trình. **Phối hợp qua sự kiện (event-based choreography)** để mỗi thành phần phản ứng với sự kiện mà nó quan tâm; không có một coordinator duy nhất nắm toàn bộ chuỗi xử lý.

Hai cách đều có thể tạo hệ thống liên kết lỏng, nhưng giảm và chuyển phụ thuộc theo những hướng khác nhau. Orchestration làm rõ luồng điều khiển nhưng gắn quy trình vào coordinator và các hợp đồng mà nó gọi. Choreography giảm việc gọi trực tiếp giữa các thành phần nhưng tăng phụ thuộc vào schema sự kiện, thời gian giao nhận, thứ tự xử lý và khả năng quan sát luồng phân tán.

Sau bài học, người học có thể phân biệt hai cách phối hợp, phân tích loại liên kết và chi phí của từng cách, chọn mô hình phù hợp với yêu cầu nhất quán và vận hành, đồng thời thiết kế kiểm thử cho quy trình nhiều thành phần.

## 1. Phối hợp tập trung (orchestration) là gì?

Trong orchestration, một thành phần điều phối nắm trình tự của use case. Nó gọi các collaborator qua API hoặc port, nhận kết quả, quyết định bước tiếp theo và xử lý lỗi hoặc bù trừ khi cần.

Ví dụ, `PlaceOrderWorkflow` có thể điều phối quy trình:

1. Kiểm tra đơn hàng hợp lệ.
2. Yêu cầu kho giữ hàng.
3. Yêu cầu cổng thanh toán thu tiền.
4. Tạo yêu cầu giao hàng.
5. Đánh dấu đơn hàng đã xác nhận.

Nếu thanh toán bị từ chối sau khi kho đã giữ hàng, coordinator biết cần giải phóng reservation. Trình tự và quy tắc bù trừ được thể hiện tại một nơi.

```mermaid
flowchart TD
    Client[Client] --> O[Order Workflow / Orchestrator]
    O --> I[Inventory Port]
    O --> P[Payment Port]
    O --> S[Shipping Port]
    O --> R[Order Repository]
```

Mũi tên thể hiện coordinator chủ động gọi các năng lực khác. Các service không cần tự tìm hoặc gọi trực tiếp lẫn nhau để hoàn thành cùng một use case.

### 1.1. Ví dụ orchestration

```java
class PlaceOrderWorkflow {
    private final InventoryPort inventory;
    private final PaymentPort payments;
    private final ShippingPort shipping;
    private final OrderRepository orders;

    PlaceOrderWorkflow(
        InventoryPort inventory,
        PaymentPort payments,
        ShippingPort shipping,
        OrderRepository orders
    ) {
        this.inventory = inventory;
        this.payments = payments;
        this.shipping = shipping;
        this.orders = orders;
    }

    OrderResult place(PlaceOrderCommand command) {
        Reservation reservation = inventory.reserve(
            command.sku(), command.quantity()
        );

        try {
            PaymentResult payment = payments.charge(
                command.orderId(), command.total()
            );
            if (!payment.approved()) {
                inventory.release(reservation.id());
                return OrderResult.paymentRejected();
            }

            Shipment shipment = shipping.create(
                command.orderId(), command.destination()
            );
            orders.markConfirmed(
                command.orderId(), payment.reference(), shipment.id()
            );
            return OrderResult.confirmed(shipment.id());
        } catch (RuntimeException ex) {
            inventory.release(reservation.id());
            throw ex;
        }
    }
}
```

Đây là ví dụ rút gọn để minh họa vai trò điều phối. Trong hệ thống thực tế, coordinator cần xử lý trạng thái từng bước, timeout, lỗi không xác định, retry và compensation có tính idempotent. Nếu các bước đi qua nhiều service hoặc không thể nằm trong một transaction chung, quy trình có thể cần được lưu trạng thái và tiếp tục sau khi tiến trình khởi động lại.

Đoạn code chưa triển khai đầy đủ mọi compensation: nếu thanh toán đã thành công nhưng tạo shipment thất bại, workflow cần hoàn tiền; nếu shipment đã được tạo nhưng bước xác nhận đơn thất bại, cần hủy hoặc xử lý shipment theo chính sách nghiệp vụ. Mỗi hành động bù trừ cần có mã tham chiếu và khả năng xử lý lặp an toàn.

### 1.2. Điểm mạnh của orchestration

- Luồng nghiệp vụ và thứ tự các bước dễ tìm thấy tại một nơi.
- Dễ thể hiện điều kiện rẽ nhánh, kết quả đồng bộ và chính sách bù trừ.
- Có thể kiểm thử use case bằng cách thay các port bằng fake.
- Dễ trả lời câu hỏi “quy trình hiện đang ở bước nào?” nếu coordinator lưu trạng thái rõ ràng.
- Phù hợp với quy trình có nhiều quyết định tập trung hoặc cần phản hồi kết quả cho caller ngay.

### 1.3. Chi phí và rủi ro

- Coordinator phải biết các bước và hợp đồng của nhiều collaborator; nó có thể trở thành điểm tập trung thay đổi.
- Nếu mọi quy tắc nghiệp vụ đều bị đưa vào coordinator, lớp này dễ phình to và trở thành nơi chứa quá nhiều trách nhiệm.
- Coordinator có thể là điểm nghẽn hoặc điểm lỗi nếu không được thiết kế để mở rộng và khôi phục.
- Các lời gọi đồng bộ tạo phụ thuộc về thời gian: một collaborator chậm có thể kéo dài toàn bộ request.
- Nếu coordinator gọi trực tiếp các lớp cụ thể hoặc kiểu dữ liệu của nhà cung cấp, orchestration không tự động tạo liên kết lỏng.

Orchestration nên phụ thuộc vào các port có ý nghĩa nghiệp vụ. Việc triển khai từng port có thể nằm ở adapter riêng, được cung cấp qua Dependency Injection.

## 2. Phối hợp qua sự kiện (event-based choreography) là gì?

Trong choreography, mỗi thành phần tự thực hiện trách nhiệm của mình và phát hoặc tiêu thụ sự kiện theo hợp đồng. Một thành phần phát sự kiện về điều đã xảy ra; các thành phần quan tâm đăng ký nhận và quyết định hành động tiếp theo.

Ví dụ:

- Order service xác nhận đơn và phát `OrderPlaced`.
- Inventory service nhận `OrderPlaced`, giữ hàng và phát `InventoryReserved` hoặc `InventoryReservationFailed`.
- Payment service nhận `InventoryReserved`, thu tiền và phát `PaymentAuthorized` hoặc `PaymentRejected`.
- Shipping service nhận `PaymentAuthorized`, tạo lô giao hàng và phát `ShipmentCreated`.
- Notification service nhận các sự kiện phù hợp để gửi thông báo.

```mermaid
flowchart TD
    O[Order Service] -->|OrderPlaced| B[(Event Broker)]
    B --> I[Inventory Service]
    I -->|InventoryReserved / ReservationFailed| B
    B --> P[Payment Service]
    P -->|PaymentAuthorized / PaymentRejected| B
    B --> S[Shipping Service]
    S -->|ShipmentCreated| B
    B --> N[Notification Service]
```

Sơ đồ thể hiện luồng sự kiện khái quát. Trong triển khai thực tế, mỗi consumer chỉ nhận những loại event mà nó đăng ký; không phải mọi event đều được gửi đến mọi service.

### 2.1. Ví dụ consumer phản ứng với sự kiện

```java
record OrderPlaced(
    String eventId,
    String orderId,
    String sku,
    int quantity
) {}

class InventoryEventHandler {
    private final InventoryPort inventory;
    private final EventOutbox outbox;

    @Transactional
    void on(OrderPlaced event) {
        if (alreadyProcessed(event.eventId())) {
            return;
        }

        ReservationResult result = inventory.reserve(
            event.orderId(), event.sku(), event.quantity()
        );

        if (result.accepted()) {
            outbox.append(new InventoryReserved(
                event.eventId(), event.orderId(), result.reservationId()
            ));
        } else {
            outbox.append(new InventoryReservationFailed(
                event.eventId(), event.orderId(), result.reason()
            ));
        }
        markProcessed(event.eventId());
    }

    private boolean alreadyProcessed(String eventId) {
        // Kiểm tra inbox/deduplication store...
        return false;
    }

    private void markProcessed(String eventId) {
        // Lưu dấu đã xử lý cùng kết quả...
    }
}
```

Trong ví dụ, cập nhật tồn kho, ghi event vào outbox và đánh dấu event đầu vào đã xử lý được thực hiện trong cùng transaction cục bộ. Một outbox relay phát event sau khi transaction commit. Consumer biết schema và ngữ nghĩa của event mà nó nhận, nhưng không cần biết service nào khác sẽ nhận event tiếp theo. Nó hoàn thành trách nhiệm cục bộ và công bố kết quả dưới dạng một sự kiện mới.

### 2.2. Điểm mạnh của choreography

- Publisher không cần gọi trực tiếp hoặc biết danh sách subscriber.
- Có thể thêm consumer mới mà không sửa publisher nếu hợp đồng event vẫn đáp ứng nhu cầu.
- Các consumer có thể xử lý độc lập và mở rộng theo tải riêng.
- Công việc bất đồng bộ giúp publisher không phải chờ mọi consumer hoàn tất.
- Hữu ích khi nhiều năng lực phản ứng độc lập với một sự kiện nghiệp vụ.

### 2.3. Chi phí và rủi ro

- Luồng quy trình không nằm tại một nơi; người vận hành phải lần theo nhiều handler và event.
- Schema event trở thành hợp đồng cần versioning và duy trì tương thích.
- Giao nhận thường có thể trùng lặp; consumer cần idempotency và xử lý retry.
- Event có thể đến trễ hoặc sai thứ tự; hệ thống cần quy tắc cho trạng thái đến muộn.
- Trạng thái giữa các service có thể nhất quán cuối cùng thay vì nhất quán ngay lập tức.
- Lỗi một consumer có thể không hiển thị trực tiếp cho publisher; cần tracing, metric, dead-letter và quy trình phục hồi.

Choreography giảm phụ thuộc gọi trực tiếp, nhưng không xóa phụ thuộc. Nó chuyển nhiều phụ thuộc sang event schema, quy tắc thời gian, giao nhận và phối hợp vận hành.

## 3. Phân biệt command và event

Command và event đều có thể được truyền qua message broker, nhưng mang ý nghĩa khác nhau.

| Khía cạnh | Command | Event |
|---|---|---|
| Ý nghĩa | Yêu cầu một hành động | Thông báo một điều đã xảy ra |
| Cách đặt tên | Mệnh lệnh: `ReserveInventory`, `AuthorizePayment` | Quá khứ: `InventoryReserved`, `PaymentAuthorized` |
| Người nhận | Thường có một owner chịu trách nhiệm xử lý | Có thể có nhiều subscriber quan tâm |
| Kết quả | Có thể cần chấp nhận/từ chối hoặc trả kết quả | Consumer phản ứng độc lập; kết quả thường là event khác |
| Trách nhiệm | Bên gửi chọn năng lực đích hoặc endpoint command | Publisher không cần biết subscriber cụ thể |

Không nên đặt một yêu cầu chưa xảy ra thành event. Ví dụ, `PaymentRequested` có thể là event nếu nó mô tả một yêu cầu đã được ghi nhận trong hệ thống; còn `AuthorizePayment` là command yêu cầu payment service thực hiện hành động. Tên và hợp đồng cần làm rõ ngữ nghĩa để consumer không nhầm lẫn.

## 4. So sánh trực tiếp hai cách phối hợp

| Tiêu chí | Orchestration tập trung | Choreography qua sự kiện |
|---|---|---|
| Nơi điều khiển luồng | Một coordinator/workflow | Phân tán trong các consumer và quy tắc event |
| Quan hệ gọi | Coordinator gọi các collaborator | Publisher phát event; subscriber tự phản ứng |
| Mức biết lẫn nhau | Coordinator biết các port và bước cần điều phối | Publisher ít biết subscriber; consumer biết event schema |
| Thứ tự xử lý | Được thể hiện rõ trong coordinator | Hình thành từ quan hệ event và trạng thái từng consumer |
| Phản hồi | Thường thuận lợi cho kết quả đồng bộ | Thường bất đồng bộ; kết quả có thể đến qua event khác |
| Nhất quán | Có thể điều phối các bước rõ ràng; transaction phân tán vẫn cần xử lý riêng | Thường eventual consistency giữa các service |
| Quan sát | Dễ lần theo workflow nếu có state machine/log | Cần correlation, distributed tracing và công cụ theo dõi event |
| Mở rộng consumer | Thêm collaborator có thể cần cập nhật coordinator | Có thể thêm subscriber mà không sửa publisher nếu contract đủ |
| Chi phí chính | Coordinator phình to, phụ thuộc vào các port và thứ tự gọi | Event versioning, retry, idempotency, ordering và vận hành broker |
| Phù hợp | Quy trình có thứ tự/nhánh/compensation rõ và cần một nơi điều phối | Nhiều bên phản ứng độc lập, xử lý bất đồng bộ và mở rộng subscriber |

Không có mô hình nào luôn tốt hơn. Quyết định phụ thuộc vào loại quy trình, yêu cầu nhất quán, mức độ cần phản hồi ngay và khả năng vận hành hệ thống phân tán.

## 5. Khác biệt về loại liên kết

### 5.1. Orchestration giảm liên kết trực tiếp giữa các service

Nếu trước đó `OrderService` gọi trực tiếp `InventoryService`, `PaymentService` và `ShippingService`, một coordinator riêng có thể tập trung trình tự vào một use case. Các service không cần biết lẫn nhau; coordinator phụ thuộc vào các port của chúng.

Tuy vậy, coordinator biết những năng lực nào cần gọi và kết quả nào quyết định bước tiếp theo. Khi quy trình thay đổi, coordinator có thể phải sửa. Đây là phụ thuộc có chủ đích vào chính sách điều phối, cần được giữ trong một application service hoặc workflow có trách nhiệm rõ.

### 5.2. Choreography giảm phụ thuộc về lời gọi nhưng tăng phụ thuộc về hợp đồng sự kiện

Publisher không biết subscriber nào đang hoạt động. Nhưng subscriber vẫn phụ thuộc vào tên event, trường dữ liệu, ngữ nghĩa, version và thời điểm event được phát. Nếu publisher đổi `OrderPlaced` hoặc bỏ trường `customerId`, các consumer có thể bị ảnh hưởng.

Ngoài ra, consumer có thể phụ thuộc vào điều kiện thời gian như “event A phải đến trước event B” hoặc “event này sẽ được phát sau khi transaction commit”. Những giả định đó là temporal coupling và cần được mô tả/kiểm thử.

## 6. Nhất quán và transaction

Orchestration không đồng nghĩa với một transaction ACID bao trùm tất cả service. Nếu coordinator gọi ba service có database riêng, mỗi service thường commit transaction của mình. Một lỗi ở bước sau có thể xảy ra sau khi bước trước đã commit.

Choreography cũng thường có transaction cục bộ trong từng consumer. Các event được xử lý dần, nên trạng thái tổng thể có thể chuyển qua nhiều trạng thái trung gian trước khi đạt kết quả cuối.

Với quy trình phân tán, cần quyết định:

- **Nguồn sự thật:** service nào sở hữu trạng thái nghiệp vụ nào?
- **Ranh giới transaction:** thao tác nào phải nguyên tử trong một service?
- **Trạng thái trung gian:** consumer và người dùng có thể quan sát những trạng thái nào?
- **Compensation:** nếu bước sau thất bại, hành động nào cần được bù trừ?
- **Idempotency:** cùng một command/event được giao lại có tạo tác động lặp không?
- **Timeout và retry:** khi không biết service kia đã xử lý hay chưa, bên gọi tiếp tục thế nào?

Không nên giữ transaction database mở trong khi chờ một dịch vụ mạng hoặc subscriber xử lý. Thay vào đó, dùng transaction cục bộ, lưu trạng thái workflow và compensation phù hợp.

## 7. Saga: quản lý quy trình nhiều transaction

Saga là cách tổ chức một quy trình phân tán thành chuỗi transaction cục bộ. Mỗi bước commit trong service sở hữu dữ liệu; nếu quy trình không thể tiếp tục, một hành động bù trừ được thực hiện để đưa nghiệp vụ về trạng thái chấp nhận được.

Saga có thể được điều phối tập trung hoặc phối hợp qua sự kiện:

- **Orchestrated saga:** coordinator lưu trạng thái và gửi command cho từng bước; nó quyết định bước tiếp theo hoặc compensation.
- **Choreographed saga:** mỗi service phát event sau transaction của mình; service tiếp theo phản ứng và tiếp tục quy trình.

Ví dụ giữ hàng và thu tiền:

| Bước | Thành công | Nếu thất bại |
|---|---|---|
| Giữ hàng | Phát `InventoryReserved` | Đánh dấu đơn không đủ hàng |
| Thu tiền | Phát `PaymentAuthorized` | Gửi yêu cầu giải phóng reservation |
| Tạo giao hàng | Phát `ShipmentCreated` | Hoàn tiền hoặc đưa đơn vào xử lý ngoại lệ theo chính sách |

Compensation không phải lúc nào cũng đảo ngược vật lý một hành động. Nếu email đã gửi, không thể “thu hồi” email; hệ thống có thể gửi thông báo đính chính. Hãy mô tả kết quả nghiệp vụ có thể đạt được thay vì giả định mọi hành động đều rollback hoàn hảo.

## 8. Tính idempotent, retry và giao nhận event

Trong hệ thống message, consumer có thể nhận cùng event nhiều lần do retry, timeout hoặc broker giao lại sau khi consumer đã xử lý nhưng chưa xác nhận message. Vì vậy, handler nên idempotent: xử lý lặp cùng một event không tạo tác động nghiệp vụ lặp.

Một cách phổ biến là dùng `eventId` và inbox/deduplication store. Việc ghi dấu đã xử lý và cập nhật trạng thái nghiệp vụ cần được phối hợp trong cùng transaction cục bộ khi có thể.

Publisher cũng cần tránh tình huống database commit nhưng event không được phát, hoặc event được phát trước khi dữ liệu commit. Transactional Outbox lưu event trong cùng transaction với thay đổi nghiệp vụ; một publisher riêng gửi các bản ghi outbox đến broker và đánh dấu đã phát. Consumer vẫn cần idempotency vì việc gửi có thể lặp.

Retry cần có giới hạn, backoff và phân loại lỗi:

- Lỗi tạm thời như timeout hoặc broker unavailable có thể thử lại.
- Lỗi dữ liệu hoặc contract không hợp lệ thường không tự hết khi retry.
- Event vượt quá số lần retry cần được đưa vào dead-letter hoặc hàng đợi xử lý ngoại lệ.
- Cần có công cụ replay có kiểm soát và ghi nhận người thực hiện.

## 9. Thứ tự, phiên bản và tính tương thích của event

Event có thể đến sai thứ tự hoặc đến sau khi trạng thái đã tiến triển. Nếu thứ tự có ý nghĩa, cần xác định khóa ordering, sequence number hoặc version của aggregate. Consumer nên phát hiện event cũ, event bị thiếu và chuyển trạng thái không hợp lệ.

Schema event cũng là hợp đồng công khai. Khi thay đổi:

1. Ưu tiên bổ sung trường tùy chọn với mặc định tương thích.
2. Consumer bỏ qua trường chưa dùng nếu contract cho phép.
3. Không đổi ý nghĩa một trường hiện có mà không có kế hoạch versioning.
4. Duy trì consumer cũ trong thời gian chuyển tiếp nếu event được nhiều hệ thống sử dụng.
5. Kiểm thử producer và consumer với các phiên bản schema cần hỗ trợ.

Không nên phát toàn bộ entity lưu trữ làm event. Event cần phản ánh điều đã xảy ra và dữ liệu mà consumer được phép sử dụng; nó không nên làm lộ schema database, quan hệ ORM hoặc trường nội bộ.

## 10. Khả năng quan sát: một luồng tập trung và một luồng phân tán

Orchestration có lợi thế là có thể ghi lại trạng thái workflow tại một nơi. Nhưng nếu coordinator chỉ log từng lời gọi mà không lưu bước hiện tại, timeout và kết quả compensation, việc khôi phục vẫn khó.

Choreography cần công cụ theo dõi xuyên nhiều service. Tối thiểu nên có:

- `correlationId` hoặc trace ID được truyền qua command và event.
- `eventId`, aggregate ID và timestamp để định danh, truy vết và phát hiện trùng lặp.
- Log có cấu trúc về nhận event, bắt đầu xử lý, thành công, retry và dead-letter.
- Metric về độ trễ consumer, độ dài backlog, tỷ lệ retry và số event bị lỗi.
- Distributed tracing hoặc sơ đồ workflow để thấy chuỗi xử lý xuyên service.
- Cơ chế tra cứu trạng thái cuối cùng và các bước còn chờ.

Nếu không có quan sát phù hợp, choreography có thể tạo một hệ thống khó gỡ lỗi hơn đáng kể dù các thành phần ít biết nhau hơn.

## 11. Kiểm thử orchestration và choreography

### 11.1. Kiểm thử orchestration

- Unit test coordinator bằng fake port để xác minh thứ tự gọi, nhánh thành công và nhánh lỗi.
- Kiểm tra compensation khi một bước thất bại sau khi bước trước đã hoàn tất.
- Kiểm tra timeout, retry và phục hồi từ trạng thái workflow đã lưu.
- Contract test cho từng port để bảo đảm adapter đáp ứng hợp đồng mà coordinator sử dụng.

### 11.2. Kiểm thử choreography

- Unit test từng event handler với event hợp lệ, không hợp lệ và event lặp.
- Contract test schema event giữa producer và consumer.
- Integration test với broker để xác minh ack, retry, ordering và dead-letter.
- Kiểm thử idempotency khi cùng `eventId` được gửi nhiều lần.
- Kiểm thử phục hồi khi consumer dừng sau khi cập nhật database nhưng trước khi ack.
- Kiểm thử luồng saga để xác minh compensation và trạng thái cuối.

### 11.3. Kiểm thử quy trình đầu-cuối

Kiểm thử end-to-end nên tập trung vào một số luồng nghiệp vụ quan trọng, bao gồm thành công và lỗi đại diện. Không nên chỉ dựa vào end-to-end vì test loại này chậm và khó chẩn đoán. Unit test và contract test bảo vệ từng ranh giới; integration test xác minh broker/database; end-to-end xác nhận các thành phần phối hợp đúng trong môi trường gần thực tế.

## 12. Khi nào nên chọn orchestration?

Orchestration thường phù hợp khi:

- Quy trình có thứ tự bước, điều kiện rẽ nhánh hoặc compensation rõ.
- Một use case cần tổng hợp kết quả từ nhiều năng lực trước khi trả lời caller.
- Cần xem trạng thái tiến trình tại một nơi để hỗ trợ vận hành.
- Nghiệp vụ có một coordinator tự nhiên, chẳng hạn workflow phê duyệt hoặc quy trình onboarding.
- Số bước và quan hệ phụ thuộc cần được quản lý tường minh.

Hãy tránh để coordinator trở thành nơi sở hữu dữ liệu của mọi service. Nó điều phối, còn mỗi service vẫn sở hữu trạng thái và quy tắc của mình.

## 13. Khi nào nên chọn choreography qua sự kiện?

Choreography thường phù hợp khi:

- Nhiều consumer phản ứng độc lập với một sự kiện nghiệp vụ.
- Publisher không cần biết ai đang quan tâm hoặc có thể xuất hiện consumer mới.
- Công việc có thể xử lý bất đồng bộ và chấp nhận trạng thái trung gian.
- Các service cần mở rộng hoặc triển khai độc lập.
- Việc phát sự kiện là một phần tự nhiên của nghiệp vụ, chẳng hạn `OrderPlaced`, `PaymentSettled` hoặc `CustomerAddressChanged`.

Hãy thận trọng khi một quy trình có nhiều nhánh phụ thuộc lẫn nhau nhưng không có nơi thể hiện trạng thái tổng thể. Nếu người vận hành phải dựng lại quy trình từ hàng chục event handler, một orchestrator có thể rõ ràng hơn.

## 14. Mô hình kết hợp

Orchestration và choreography không loại trừ nhau. Một workflow có thể điều phối các bước cốt lõi, sau đó phát event để các consumer phụ trợ phản ứng độc lập.

Ví dụ, `PlaceOrderWorkflow` điều phối giữ hàng, thu tiền và xác nhận đơn vì các bước này quyết định kết quả use case. Sau khi đơn được xác nhận, hệ thống phát `OrderConfirmed` để email, analytics và loyalty xử lý độc lập.

Mô hình kết hợp giữ luồng quan trọng dễ theo dõi, đồng thời tránh để coordinator phải gọi trực tiếp mọi consumer phụ trợ. Cần xác định event nào là kết quả nghiệp vụ đã commit và consumer nào chỉ cần nhận thông báo sau đó.

## 15. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Hướng xử lý |
|---|---|---|
| Coordinator chứa toàn bộ quy tắc của mọi service | Coordinator phình to và trở thành điểm thay đổi tập trung | Giữ quy tắc tại service sở hữu; coordinator chỉ điều phối use case |
| Choreography không có trạng thái quy trình | Khó biết quy trình đang ở đâu hoặc cần phục hồi thế nào | Lưu trạng thái saga/workflow hoặc bổ sung coordinator |
| Dùng event cho yêu cầu cần phản hồi đồng bộ | Caller không biết kết quả khi cần quyết định ngay | Dùng command/API hoặc mô hình request-reply phù hợp |
| Consumer không idempotent | Event giao lặp tạo cập nhật hoặc thanh toán lặp | Dùng event ID, inbox/deduplication và transaction cục bộ |
| Phát event trước khi dữ liệu commit | Consumer thấy sự kiện cho thay đổi chưa tồn tại | Dùng transactional outbox hoặc cơ chế tương đương |
| Event chứa entity hoặc schema database | Consumer phụ thuộc vào chi tiết lưu trữ | Thiết kế event theo ý nghĩa nghiệp vụ |
| Không có correlation ID | Khó truy vết một quy trình xuyên service | Truyền trace/correlation context qua event |
| Retry vô hạn mọi lỗi | Poison message chiếm tài nguyên và lặp vô tận | Phân loại lỗi, giới hạn retry và dead-letter |

## 16. Quy trình lựa chọn mô hình phối hợp

Khi thiết kế một quy trình nhiều thành phần, hãy thực hiện:

1. **Vẽ các bước nghiệp vụ.** Ghi rõ đầu vào, kết quả, nhánh lỗi và trạng thái cuối cần đạt.
2. **Xác định quyền sở hữu.** Mỗi dữ liệu và bất biến thuộc service nào?
3. **Xác định yêu cầu phản hồi.** Caller cần kết quả ngay hay có thể nhận kết quả bất đồng bộ?
4. **Đánh giá phụ thuộc thứ tự.** Các bước phải chạy tuần tự hay có thể phản ứng độc lập?
5. **Chọn nơi điều khiển.** Dùng coordinator nếu cần một nơi quản lý trình tự; dùng event nếu các consumer phản ứng độc lập.
6. **Định nghĩa hợp đồng.** Command, API và event phải có ngữ nghĩa, schema, lỗi và chính sách version rõ.
7. **Thiết kế phục hồi.** Xác định timeout, retry, idempotency, compensation và dead-letter.
8. **Thiết kế khả năng quan sát.** Correlation ID, trạng thái workflow, log, metric và tracing.
9. **Kiểm thử ranh giới.** Unit, contract, integration và một số end-to-end test cho luồng quan trọng.
10. **Đánh giá lại độ phức tạp.** Nếu event hoặc coordinator tạo thêm nhiều khái niệm mà không giải quyết một loại phụ thuộc cụ thể, chọn cách đơn giản hơn.

## 17. Checklist tự đánh giá

- Luồng nghiệp vụ có cần một coordinator nắm thứ tự và quyết định bước tiếp theo không?
- Các consumer có thực sự phản ứng độc lập với một sự kiện đã xảy ra không?
- Caller có cần kết quả đồng bộ hay chấp nhận eventual consistency?
- Ai sở hữu trạng thái và bất biến của từng bước?
- Coordinator có chỉ điều phối hay đang ôm cả trách nhiệm của các service?
- Event có được thiết kế theo ngữ nghĩa nghiệp vụ và không làm lộ entity lưu trữ không?
- Consumer có idempotent và xử lý được event trùng, trễ hoặc sai thứ tự không?
- Có transactional outbox/inbox hoặc cơ chế tương đương khi cần không?
- Có correlation ID, tracing, retry policy và dead-letter handling không?
- Đã kiểm thử compensation, phục hồi và các trạng thái trung gian chưa?

## Kết luận

Phối hợp tập trung dùng coordinator để điều khiển trình tự, nhánh và compensation; nó giúp luồng nghiệp vụ dễ thấy nhưng làm coordinator phụ thuộc vào các hợp đồng cộng tác và có nguy cơ tập trung quá nhiều trách nhiệm. Phối hợp qua sự kiện để các thành phần phản ứng độc lập, giảm gọi trực tiếp và hỗ trợ mở rộng consumer; đổi lại, hệ thống phải quản lý event schema, giao nhận bất đồng bộ, idempotency, ordering, eventual consistency và tracing. Có thể kết hợp hai cách: điều phối tập trung phần quyết định kết quả cốt lõi và phát event cho các phản ứng phụ trợ. Lựa chọn đúng dựa trên quyền sở hữu, yêu cầu nhất quán, thời gian phản hồi, khả năng phục hồi và chi phí vận hành thực tế.
