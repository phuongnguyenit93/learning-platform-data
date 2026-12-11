# Lựa chọn gọi trực tiếp, lệnh, truy vấn và sự kiện theo nhu cầu

Các thành phần trong một ứng dụng cần trao đổi để hoàn thành nghiệp vụ. Một thành phần có thể gọi trực tiếp phương thức của thành phần khác, gửi một **lệnh** (*command*) yêu cầu thực hiện công việc, gửi một **truy vấn** (*query*) để lấy thông tin hoặc phát một **sự kiện** (*event*) thông báo điều gì đã xảy ra. Những cách giao tiếp này có đặc điểm và mức độ phụ thuộc khác nhau.

Chọn sai cách giao tiếp có thể làm hệ thống liên kết chặt theo thời gian chạy, luồng điều khiển hoặc cấu trúc dữ liệu. Ví dụ, một quy trình chỉ cần thông báo rằng đơn hàng đã được xác nhận nhưng lại gọi trực tiếp từng dịch vụ email, phân tích và kho vận. Khi một dịch vụ phụ trợ gặp sự cố, quy trình chính có thể bị ảnh hưởng. Ngược lại, phát sự kiện cho một thao tác cần kết quả ngay có thể khiến bên gọi không biết thao tác có thành công hay không.

Thiết kế liên kết lỏng đòi hỏi lựa chọn cơ chế theo nhu cầu nghiệp vụ: ai cần yêu cầu hành động, ai cần đọc dữ liệu, ai cần biết một việc đã xảy ra, kết quả cần ngay hay có thể xử lý sau. Bài học này phân biệt gọi trực tiếp, command, query và event; chỉ ra các dạng phụ thuộc và hướng dẫn chọn cách cộng tác phù hợp.

## 1. Bốn cách giao tiếp thường gặp

### Gọi trực tiếp (direct call)

Một thành phần gọi phương thức hoặc API của thành phần khác và thường nhận kết quả ngay trong cùng luồng thực thi.

~~~java
PaymentResult result = paymentService.charge(orderId, amount);
~~~

Caller biết đối tượng hoặc hợp đồng mà nó gọi, biết thao tác cần thực hiện và thường phải chờ lời gọi hoàn tất. Cách này phù hợp khi caller cần kết quả để quyết định bước tiếp theo hoặc khi hai thành phần thuộc cùng một ranh giới ứng dụng.

### Lệnh (command)

Command là một thông điệp diễn đạt yêu cầu thực hiện một hành động. Nó thường dùng tên mang ý nghĩa mệnh lệnh, chẳng hạn `ReserveInventory`, `CancelOrder` hoặc `SendInvoice`.

~~~java
ReserveInventory command =
        new ReserveInventory(orderId, productId, quantity);

inventoryCommandHandler.handle(command);
~~~

Command có một ý định rõ và thường có một bên chịu trách nhiệm xử lý. Nó có thể được gửi trực tiếp đến handler hoặc đưa qua hàng đợi. Vì vậy, command là cách mô hình hóa yêu cầu; nó không nhất thiết đồng nghĩa với giao tiếp bất đồng bộ.

### Truy vấn (query)

Query yêu cầu thông tin và không chủ đích làm thay đổi trạng thái nghiệp vụ.

~~~java
OrderSummary summary =
        orderQueryService.findSummary(orderId);
~~~

Query thường trả về một giá trị, DTO hoặc kết quả tìm kiếm. Tách query khỏi command giúp người đọc biết thao tác nào thay đổi trạng thái và thao tác nào chỉ đọc dữ liệu.

### Sự kiện (event)

Event thông báo một việc đã xảy ra, thường dùng tên ở thì quá khứ như `OrderConfirmed`, `PaymentCaptured` hoặc `InventoryReserved`.

~~~java
eventPublisher.publish(
        new OrderConfirmed(orderId, customerId, total));
~~~

Event mô tả một sự kiện đã được xác nhận trong miền nghiệp vụ. Bên phát không nhất thiết biết tất cả subscriber hoặc cách họ xử lý. Một hay nhiều thành phần có thể đăng ký nhận event để thực hiện công việc liên quan.

| Cơ chế | Ý nghĩa chính | Quan hệ với bên nhận | Kết quả thường gặp |
|---|---|---|---|
| Gọi trực tiếp | Gọi một thao tác cụ thể | Caller biết hợp đồng/đối tượng được gọi | Giá trị trả về hoặc lỗi ngay |
| Command | Yêu cầu thực hiện một hành động | Có một handler chịu trách nhiệm | Kết quả xử lý hoặc xác nhận tiếp nhận |
| Query | Yêu cầu thông tin | Có một query handler hoặc nguồn đọc | Dữ liệu cần trả lời |
| Event | Thông báo một việc đã xảy ra | Có thể nhiều subscriber; publisher không cần biết từng subscriber | Không nhất thiết có kết quả đồng bộ cho publisher |

Các khái niệm này có thể kết hợp. Một command có thể được gửi bằng lời gọi trực tiếp hoặc qua message broker; một query có thể gọi trực tiếp một query handler; một event thường được phát qua event bus hoặc broker. Hãy phân biệt **ý nghĩa thông điệp** với **cơ chế vận chuyển**.

## 2. Gọi trực tiếp khi cần kết quả trong cùng luồng

Gọi trực tiếp phù hợp khi thành phần gọi cần biết kết quả để tiếp tục hoặc dừng quy trình hiện tại.

Ví dụ, khi xác nhận đơn hàng, ứng dụng cần biết kho có thể giữ đủ hàng hay không trước khi tiếp tục:

~~~java
ReservationResult result =
        inventory.reserve(orderId, productId, quantity);

if (result.accepted()) {
    order.markInventoryReserved();
} else {
    order.markWaitingForStock();
}
~~~

Lời gọi trực tiếp có những lợi ích:

- Luồng điều khiển dễ theo dõi từ caller đến callee.
- Kết quả và lỗi có thể được xử lý ngay.
- Không cần broker hoặc hạ tầng message cho một tương tác đơn giản.
- Có thể dùng abstraction và dependency injection để thay implementation trong test.

Tuy nhiên, lời gọi trực tiếp tạo ra phụ thuộc lúc chạy. Caller thường phải chờ callee phản hồi; nếu callee chậm hoặc không khả dụng, thời gian và độ tin cậy của caller bị ảnh hưởng. Nếu một use case gọi tuần tự nhiều dịch vụ, độ trễ có thể cộng dồn.

Gọi trực tiếp không nhất thiết tạo liên kết chặt. Nếu caller phụ thuộc vào một port ổn định, dữ liệu trao đổi vừa đủ và lỗi được định nghĩa rõ, hai thành phần vẫn có thể thay implementation độc lập. Ngược lại, một lời gọi qua interface nhưng làm lộ entity nội bộ hoặc exception riêng của nhà cung cấp vẫn có thể tạo phụ thuộc đáng kể.

### Khi nào nên gọi trực tiếp?

- Caller cần kết quả để đưa ra quyết định ngay.
- Công việc thuộc cùng quy trình đồng bộ và có giới hạn thời gian rõ.
- Bên nhận là một collaborator ổn định với hợp đồng nhỏ.
- Việc thêm hàng đợi sẽ tạo độ phức tạp không cần thiết.
- Lỗi của bên nhận cần được phản ánh trực tiếp cho caller.

Nếu thao tác không cần kết quả ngay và bên phát chỉ muốn thông báo một thay đổi đã xảy ra, event có thể phù hợp hơn.

## 3. Dùng command để thể hiện yêu cầu thay đổi trạng thái

Command diễn đạt một ý định có thể làm thay đổi trạng thái hoặc kích hoạt một hành động. Ví dụ:

- `PlaceOrder`: tạo đơn hàng.
- `ReserveInventory`: giữ số lượng hàng.
- `CancelSubscription`: hủy thuê bao.
- `CapturePayment`: ghi nhận thanh toán.
- `ChangeDeliveryAddress`: thay đổi địa chỉ giao hàng.

Một command nên mô tả điều caller muốn hệ thống thực hiện, thay vì mô tả chi tiết kỹ thuật bên trong. Nó thường chứa định danh và dữ liệu tối thiểu để handler thực hiện yêu cầu.

~~~java
record ReserveInventory(
        OrderId orderId,
        ProductId productId,
        int quantity,
        String requestId) {
}

final class ReserveInventoryHandler {
    private final InventoryRepository inventory;

    ReserveInventoryHandler(InventoryRepository inventory) {
        this.inventory = inventory;
    }

    ReservationResult handle(ReserveInventory command) {
        InventoryItem item = inventory.get(command.productId());

        return item.reserve(
                command.orderId(),
                command.quantity(),
                command.requestId());
    }
}
~~~

Command handler kiểm tra quy tắc và thực hiện hành động. Caller không cần biết cấu trúc lưu trữ tồn kho, nhưng cần hiểu kết quả mà hợp đồng của command trả về.

### Command đồng bộ và command bất đồng bộ

Command có thể được xử lý theo hai cách:

- **Đồng bộ:** caller gọi handler và nhận kết quả ngay. Cách này gần với direct call nhưng thông điệp command giúp mô hình hóa ý định và tách API của use case khỏi caller.
- **Bất đồng bộ:** caller gửi command vào queue hoặc broker; handler xử lý sau. Caller có thể nhận mã tiếp nhận hoặc định danh công việc thay vì kết quả cuối cùng.

Không nên chọn bất đồng bộ chỉ vì command được đóng gói thành một message. Cần xác định caller có cần kết quả cuối cùng ngay không, ai chịu trách nhiệm theo dõi công việc và cách xử lý khi command bị gửi trùng hoặc xử lý thất bại.

### Command cần quy tắc idempotency khi có thể gửi lại

Trong hệ thống bất đồng bộ, message có thể được giao lại sau timeout hoặc lỗi tạm thời. Một command có thể đến handler nhiều lần. Nếu hành động không được bảo vệ, gửi lại `CapturePayment` có thể gây thu tiền hai lần.

Có thể dùng request ID hoặc idempotency key:

~~~java
record CapturePayment(
        OrderId orderId,
        Money amount,
        String idempotencyKey) {
}
~~~

Handler hoặc dịch vụ sở hữu nghiệp vụ cần bảo đảm cùng một yêu cầu được xử lý lặp lại theo quy tắc an toàn. Idempotency không chỉ là lưu một chuỗi khóa; cần xác định phạm vi duy nhất, thời hạn lưu, kết quả trả lại khi trùng và cách xử lý khi hai request cùng khóa đến đồng thời.

## 4. Dùng query để đọc mà không tạo tác động phụ

Query diễn đạt câu hỏi mà caller cần trả lời. Ví dụ:

- Đơn hàng hiện đang ở trạng thái nào?
- Số lượng có thể bán là bao nhiêu?
- Một khách hàng có đủ điều kiện nhận ưu đãi không?
- Lịch giao hàng dự kiến là ngày nào?

Một query nên trả về dữ liệu phù hợp với mục đích đọc:

~~~java
record OrderSummary(
        OrderId orderId,
        OrderStatus status,
        Money total,
        Instant createdAt) {
}

interface OrderQueries {
    Optional<OrderSummary> findSummary(OrderId orderId);
}
~~~

Query không nên thay đổi trạng thái nghiệp vụ. Việc tách query khỏi command mang lại các lợi ích:

- Caller có thể nhận biết rõ thao tác chỉ đọc.
- Query có thể dùng DTO đọc mà không làm lộ entity hoặc cấu trúc lưu trữ.
- Có thể tối ưu truy vấn và mô hình đọc độc lập với cách ghi.
- Test dễ xác định dữ liệu đầu vào và kết quả cần kiểm tra.

### Query không nên trở thành command trá hình

Một phương thức tên `getOrder()` nhưng bên trong tự sửa trạng thái, gửi email hoặc kích hoạt thanh toán sẽ làm hợp đồng khó hiểu. Tương tự, một query có tác động phụ như cập nhật `lastViewedAt` cần được xem xét và mô tả rõ; nếu đó là hành động nghiệp vụ có ý nghĩa, có thể tách thành command riêng.

Query cũng cần xác định độ mới dữ liệu. Nếu đọc từ read replica hoặc projection được cập nhật bất đồng bộ, kết quả có thể chậm hơn nguồn ghi. Hợp đồng nên nói rõ mức nhất quán mà caller có thể dựa vào, nhất là khi query được dùng để quyết định một thao tác tiếp theo.

## 5. Dùng event để thông báo điều đã xảy ra

Event phù hợp khi một thành phần đã hoàn tất hoặc ghi nhận một thay đổi và các thành phần khác có thể quan tâm độc lập.

Ví dụ, sau khi đơn hàng được xác nhận, hệ thống phát `OrderConfirmed`. Những subscriber khác có thể:

- Gửi email xác nhận.
- Cập nhật chỉ mục tìm kiếm.
- Gửi yêu cầu chuẩn bị hàng.
- Cập nhật dữ liệu phân tích.
- Ghi nhận thông tin cho hệ thống chăm sóc khách hàng.

Publisher không cần gọi trực tiếp từng dịch vụ này:

~~~java
record OrderConfirmed(
        OrderId orderId,
        CustomerId customerId,
        Money total,
        Instant occurredAt,
        int schemaVersion) {
}

final class ConfirmOrderService {
    private final OrderRepository orders;
    private final OrderEventPublisher events;
    private final Clock clock;

    ConfirmOrderService(
            OrderRepository orders,
            OrderEventPublisher events,
            Clock clock) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    void confirm(OrderId orderId) {
        Order order = orders.get(orderId);
        Instant occurredAt = clock.instant();
        order.confirm(occurredAt);
        orders.save(order);

        events.publish(new OrderConfirmed(
                order.id(),
                order.customerId(),
                order.total(),
                occurredAt,
                1));
    }
}
~~~

Publisher phát thông tin rằng đơn hàng đã được xác nhận. Nó không yêu cầu subscriber phải thực hiện một hành động cụ thể để việc xác nhận được coi là thành công. Subscriber tự quyết định cách phản ứng theo trách nhiệm của mình.

Event giúp giảm phụ thuộc trực tiếp vào các subscriber, nhưng không làm mất mọi phụ thuộc. Publisher và consumer vẫn cần thống nhất schema, ý nghĩa, version, định danh, thời điểm phát và các cam kết giao nhận. Event contract cần được quản lý như một API.

### Event khác command ở ý nghĩa

So sánh:

~~~text
Command: SendOrderConfirmationEmail
Ý nghĩa: Hãy gửi email xác nhận đơn hàng.

Event: OrderConfirmed
Ý nghĩa: Đơn hàng đã được xác nhận.
~~~

Command yêu cầu một bên thực hiện hành động. Event thông báo một sự thật đã xảy ra. Nếu publisher phát event tên `SendEmail` và mong một subscriber nhất định thực hiện lệnh, đó có thể là command được gửi qua broker, không phải event nghiệp vụ.

Đặt tên đúng giúp bên nhận hiểu liệu nó có trách nhiệm xử lý một yêu cầu hay chỉ phản ứng với một sự kiện.

## 6. Domain event và integration event

Trong thiết kế miền, **domain event** mô tả một sự kiện có ý nghĩa bên trong miền nghiệp vụ, chẳng hạn `OrderConfirmed` hoặc `CreditLimitExceeded`. Nó có thể được dùng trong cùng một bounded context để tách các quy tắc phản ứng khỏi nơi phát sinh sự kiện.

**Integration event** được công bố qua ranh giới giữa các module, service hoặc hệ thống để thông báo một thay đổi cho bên ngoài. Nó cần có hợp đồng ổn định, dữ liệu tự chứa ở mức cần thiết và chính sách tương thích phiên bản.

Hai loại event có thể liên quan nhưng không nhất thiết giống hệt nhau. Một domain event có thể chứa tham chiếu hoặc kiểu dữ liệu nội bộ không phù hợp để công bố ra ngoài. Adapter hoặc lớp ứng dụng có thể chuyển nó thành integration event:

~~~java
record OrderConfirmedDomainEvent(
        OrderId orderId,
        CustomerId customerId,
        Money total) {
}

record OrderConfirmedIntegrationEvent(
        String eventId,
        String orderNumber,
        String customerNumber,
        long totalMinorUnits,
        String currency,
        Instant occurredAt,
        int schemaVersion) {
}
~~~

Integration event nên tránh làm lộ entity, class hoặc cấu trúc lưu trữ nội bộ. Các mã định danh, đơn vị tiền, timestamp và version cần được định nghĩa rõ. Consumer không nên phải tải toàn bộ entity của publisher để hiểu event.

## 7. So sánh mức độ phụ thuộc và đặc điểm vận hành

| Tiêu chí | Gọi trực tiếp | Command | Query | Event |
|---|---|---|---|---|
| Mục đích | Gọi một thao tác | Yêu cầu hành động | Lấy thông tin | Thông báo sự kiện |
| Thay đổi trạng thái | Có thể có | Thường có | Không nên | Publisher đã ghi nhận thay đổi |
| Số bên nhận | Thường xác định | Thường một handler có trách nhiệm | Thường một query handler | Có thể nhiều subscriber |
| Kết quả đồng bộ | Thường có | Có hoặc không tùy cách vận chuyển | Thường có | Thường không trả kết quả xử lý cuối |
| Phụ thuộc thời gian | Caller chờ callee | Tùy đồng bộ/bất đồng bộ | Caller chờ kết quả | Consumer có thể xử lý sau |
| Nhất quán | Theo lời gọi và transaction liên quan | Theo cách xử lý command | Phụ thuộc nguồn đọc | Thường eventual consistency |
| Rủi ro chính | Độ trễ và tính sẵn sàng lan truyền | Gửi trùng, từ chối, timeout | Dữ liệu cũ hoặc query quá rộng | Giao nhận, thứ tự, trùng lặp và schema |

Không có một cơ chế luôn tốt hơn. Gọi trực tiếp có thể đơn giản và đúng khi cần kết quả ngay. Command làm rõ yêu cầu hành động. Query làm rõ nhu cầu đọc. Event phù hợp với thông báo và phản ứng độc lập. Một hệ thống có thể dùng cả bốn ở những ranh giới khác nhau.

## 8. Chọn cơ chế theo câu hỏi nghiệp vụ

Có thể bắt đầu bằng bốn câu hỏi:

1. **Bạn cần yêu cầu một hành động hay chỉ thông báo điều đã xảy ra?** Nếu yêu cầu hành động, cân nhắc command; nếu thông báo sự kiện đã xảy ra, cân nhắc event.
2. **Bạn cần dữ liệu trả lời hay cần thay đổi trạng thái?** Nếu chỉ cần thông tin, dùng query; nếu cần thay đổi trạng thái, dùng command.
3. **Bạn cần kết quả ngay trong cùng quy trình không?** Nếu có, lời gọi trực tiếp hoặc command đồng bộ có thể phù hợp. Nếu không, command bất đồng bộ hoặc event có thể phù hợp.
4. **Bên phát có cần biết cụ thể bên nhận là ai không?** Nếu cần một collaborator xác định, direct call/port có thể rõ ràng hơn. Nếu nhiều bên có thể quan tâm độc lập, event giúp giảm phụ thuộc vào danh sách subscriber.

Bảng gợi ý:

| Nhu cầu | Cơ chế thường phù hợp | Lý do |
|---|---|---|
| Kiểm tra số dư trước khi cho phép thao tác | Query hoặc direct call qua port | Caller cần câu trả lời để quyết định |
| Yêu cầu giữ hàng | Command đồng bộ hoặc bất đồng bộ | Đây là yêu cầu thay đổi trạng thái |
| Thông báo đơn hàng đã được xác nhận | Event | Các thành phần khác có thể phản ứng độc lập |
| Tính giá vận chuyển để hiển thị trước khi đặt hàng | Query | Cần một báo giá, chưa tạo cam kết đặt dịch vụ |
| Yêu cầu nhà cung cấp tạo nhãn vận chuyển | Command | Một hành động cụ thể cần được thực hiện |
| Cập nhật chỉ mục tìm kiếm sau khi sản phẩm đổi | Event | Search consumer phản ứng với thay đổi |
| Lấy cấu hình cần thiết để thực thi một use case | Query hoặc dependency đã tiêm | Không nên phát event chỉ để lấy câu trả lời ngay |

### Ví dụ luồng đặt hàng

Một luồng có thể kết hợp nhiều cơ chế:

~~~mermaid
sequenceDiagram
    participant API as Order API
    participant App as Order Use Case
    participant Inv as Inventory Port
    participant DB as Order Repository
    participant Bus as Event Broker
    participant Mail as Email Consumer
    participant Search as Search Consumer

    API->>App: PlaceOrder command
    App->>Inv: ReserveInventory command/call
    Inv-->>App: ReservationResult
    App->>DB: Save confirmed order
    App->>Bus: OrderConfirmed event
    App-->>API: Order result
    Bus-->>Mail: OrderConfirmed
    Bus-->>Search: OrderConfirmed
~~~

Trong ví dụ, ứng dụng cần kết quả giữ hàng trước khi xác định trạng thái đơn nên gọi inventory qua một hợp đồng có kết quả. Sau khi lưu thay đổi, nó phát `OrderConfirmed` để các consumer độc lập xử lý email hoặc cập nhật dữ liệu phụ trợ.

Sơ đồ chỉ minh họa ý tưởng. Nếu việc giữ hàng và tạo đơn nằm ở hai dịch vụ với giao dịch riêng, cần thiết kế quy trình phân tán, bù trừ hoặc saga phù hợp. Không nên giả định một lời gọi qua mạng và một lần ghi database tạo thành một transaction nguyên tử.

## 9. Giao tiếp đồng bộ: giới hạn thời gian và lỗi lan truyền

Với lời gọi trực tiếp hoặc command đồng bộ, caller phụ thuộc vào thời gian phản hồi và khả năng sẵn sàng của callee. Một số biện pháp giúp kiểm soát ranh giới:

- **Timeout:** đặt giới hạn thời gian chờ theo mục đích nghiệp vụ.
- **Retry có điều kiện:** chỉ thử lại khi thao tác an toàn hoặc có idempotency.
- **Circuit breaker:** tạm ngừng gọi khi bên nhận liên tục lỗi để tránh làm cạn tài nguyên.
- **Bulkhead:** giới hạn concurrency của từng tích hợp để một dependency không chiếm hết thread/connection.
- **Fallback có ý nghĩa:** chỉ dùng khi kết quả thay thế không làm sai nghiệp vụ.
- **Lỗi có cấu trúc:** phân biệt từ chối nghiệp vụ, lỗi tạm thời, timeout và lỗi không xác định.

Timeout không luôn có nghĩa thao tác chưa được thực hiện. Ví dụ, request thanh toán có thể đã đến nhà cung cấp và được xử lý, nhưng response bị mất. Caller không nên tự động gửi lại với một request mới. Cần idempotency key hoặc query đối soát để xác định kết quả.

Đừng biến mọi lỗi thành một kết quả chung. Hợp đồng cần giúp caller quyết định có thể thử lại, chờ xử lý hay thông báo kết quả chưa xác định.

## 10. Giao tiếp bất đồng bộ: giao nhận, trùng lặp và thứ tự

Event và command qua broker thường giúp tách thời điểm xử lý giữa publisher và consumer. Nhưng giao tiếp bất đồng bộ đưa vào các vấn đề vận hành mới:

### Giao nhận ít nhất một lần và xử lý trùng

Nhiều broker và cấu hình consumer sử dụng mô hình giao ít nhất một lần (*at-least-once*). Consumer có thể nhận lại cùng một message nếu xử lý xong nhưng chưa xác nhận hoặc bị lỗi trong quá trình ack.

Consumer nên idempotent: xử lý lại cùng event không tạo tác động nghiệp vụ lặp ngoài ý muốn. Có thể lưu event ID đã xử lý, dùng khóa duy nhất ở cơ sở dữ liệu hoặc thiết kế cập nhật có điều kiện.

### Thứ tự message

Broker có thể bảo đảm thứ tự trong một partition hoặc nhóm khóa, nhưng không nhất thiết bảo đảm thứ tự toàn cục. Nếu hai event của cùng đơn hàng cần được xử lý theo thứ tự, hãy dùng khóa phân vùng phù hợp, sequence number hoặc kiểm tra version của aggregate.

### Retry và dead-letter queue

Message lỗi tạm thời có thể được retry với giới hạn và backoff. Message không thể xử lý sau số lần thử quy định có thể được chuyển vào dead-letter queue để điều tra. Cần có quy trình phát lại sau khi khắc phục và tránh bỏ qua lỗi âm thầm.

### Correlation và trace

Gắn event ID, correlation ID và causation ID giúp nối các bước xử lý của một quy trình qua nhiều service. Những metadata này hỗ trợ quan sát mà không cần để consumer phụ thuộc trực tiếp vào publisher.

## 11. Bảo đảm ghi dữ liệu và phát event nhất quán

Một lỗi thường gặp là ghi database rồi phát event:

~~~java
orderRepository.save(order);
eventPublisher.publish(new OrderConfirmed(...));
~~~

Nếu database commit thành công nhưng broker không nhận được event, trạng thái đã thay đổi mà subscriber không biết. Nếu phát event trước khi commit rồi giao dịch database thất bại, subscriber có thể xử lý một sự kiện chưa thực sự xảy ra.

Một cách phổ biến để giảm khoảng trống này là **Transactional Outbox**:

1. Trong cùng giao dịch database, lưu thay đổi nghiệp vụ và một bản ghi outbox.
2. Một publisher riêng đọc các bản ghi outbox chưa gửi.
3. Publisher gửi event đến broker.
4. Sau khi gửi thành công, đánh dấu bản ghi đã phát hoặc lưu checkpoint.
5. Consumer vẫn phải xử lý trùng lặp an toàn vì publisher có thể gửi lại khi không chắc broker đã nhận.

Sơ đồ:

~~~mermaid
flowchart TD
    UC[Application Use Case] --> TX[Database Transaction]
    TX --> ORD[(Order Table)]
    TX --> OUT[(Outbox Table)]
    OUT --> PUB[Outbox Publisher]
    PUB --> BROKER[(Message Broker)]
    BROKER --> CON[Consumer]
    CON --> IDEM[Idempotent Handler]
~~~

Outbox giúp việc lưu thay đổi nghiệp vụ và ý định phát event được commit cùng nhau trong một database transaction. Nó không tự tạo exactly-once end-to-end; publisher và consumer vẫn cần xử lý giao nhận lặp, retry và theo dõi lỗi.

## 12. Thiết kế hợp đồng command, query và event

Mỗi loại thông điệp nên có hợp đồng vừa đủ và rõ ràng.

### Command

- Tên diễn đạt hành động cần thực hiện.
- Có định danh request hoặc idempotency key khi cần chống lặp.
- Đầu vào chứa dữ liệu cần để handler xử lý, không mang theo entity hoặc object nội bộ lớn.
- Kết quả hoặc xác nhận tiếp nhận được định nghĩa rõ.
- Quy tắc lỗi, retry và quyền thực hiện được công bố.

### Query

- Tên diễn đạt câu hỏi hoặc dữ liệu cần lấy.
- Trả về DTO hoặc view model phù hợp với caller.
- Không tạo side effect nghiệp vụ ngoài cam kết.
- Định nghĩa phân trang, sắp xếp, lọc và quyền truy cập.
- Công bố mức độ mới của dữ liệu nếu đọc từ projection hoặc replica.

### Event

- Tên mô tả sự kiện đã xảy ra, thường ở thì quá khứ.
- Có event ID, thời điểm xảy ra và schema version khi phù hợp.
- Dữ liệu đủ để consumer hiểu sự kiện hoặc tra cứu theo hợp đồng đã định nghĩa.
- Không để lộ class, entity hoặc cấu trúc database nội bộ.
- Có chính sách tương thích schema và xử lý giá trị chưa biết.
- Xác định thứ tự, giao nhận, retry và khả năng xử lý trùng.

Ví dụ event hợp đồng:

~~~json
{
  "eventId": "evt-8f2c",
  "eventType": "OrderConfirmed",
  "schemaVersion": 1,
  "occurredAt": "2026-12-11T10:00:00Z",
  "correlationId": "corr-91a7",
  "data": {
    "orderId": "ORD-1001",
    "customerId": "CUS-204",
    "totalMinorUnits": 4900,
    "currency": "USD"
  }
}
~~~

Ví dụ dùng timestamp UTC và đơn vị tiền nhỏ nhất để minh họa hợp đồng. Hệ thống thực tế cần định nghĩa chính xác quy tắc tiền tệ, độ chính xác, định dạng timestamp, trường bắt buộc và cách tiến hóa schema.

## 13. Tránh các cách giao tiếp làm rò rỉ chi tiết nội bộ

Dù chọn direct call, command, query hay event, hợp đồng vẫn cần giới hạn phụ thuộc dữ liệu.

Những dấu hiệu cần xem lại:

- Gửi toàn bộ entity ORM qua message.
- Trả về object có thể sửa trực tiếp trạng thái của thành phần khác.
- Dùng tên bảng, tên class hoặc tên exception của provider làm mã giao tiếp.
- Đưa các trường không liên quan vào command vì object nguồn có sẵn.
- Dùng event để yêu cầu một subscriber cụ thể thực hiện hành động nhưng không định nghĩa trách nhiệm xử lý.
- Để consumer gọi ngược publisher nhiều lần chỉ để lấy những trường cần thiết, tạo một chuỗi phụ thuộc mạng.
- Dùng một event tổng quát như `DataChanged` mà không có ngữ nghĩa đủ rõ.

Hãy trao đổi dữ liệu có ý nghĩa nghiệp vụ, dùng DTO hoặc event contract ổn định và đặt việc chuyển đổi tại adapter. Nếu consumer cần dữ liệu bổ sung, hãy cân nhắc cung cấp một query contract phù hợp hoặc đưa phần dữ liệu cần thiết vào event khi có lý do và chính sách dữ liệu cho phép.

## 14. Những sai lầm thường gặp khi lựa chọn cơ chế

- **Dùng event cho mọi tương tác:** caller cần kết quả ngay nhưng phải theo dõi một quy trình bất đồng bộ phức tạp.
- **Gọi trực tiếp mọi subscriber:** publisher biết danh sách dịch vụ phụ trợ và bị ảnh hưởng khi một dịch vụ chậm hoặc lỗi.
- **Dùng command để thông báo sự thật đã xảy ra:** bên nhận hiểu nhầm thông điệp là yêu cầu phải thực hiện hành động.
- **Dùng event để ra lệnh cho một consumer duy nhất mà không gọi đúng tên:** hợp đồng che giấu trách nhiệm và semantics của command.
- **Dùng query có side effect:** người gọi tưởng chỉ đọc nhưng trạng thái nghiệp vụ bị thay đổi.
- **Cho rằng broker tự giải quyết độ tin cậy:** vẫn cần idempotency, retry, ordering, outbox và giám sát.
- **Phát event trước khi transaction commit:** consumer có thể thấy dữ liệu chưa được xác nhận.
- **Không định nghĩa độ mới của query:** caller có thể ra quyết định dựa trên projection cũ.
- **Truyền entity hoặc DTO quá rộng:** consumer bị ràng buộc vào mô hình nội bộ của publisher.
- **Không quản lý schema event:** thay đổi field hoặc enum có thể làm consumer cũ lỗi.
- **Bỏ qua timeout không xác định:** thử lại command không an toàn có thể tạo tác động lặp.

## 15. Quy trình chọn cách giao tiếp

Khi thiết kế ranh giới giữa hai thành phần, hãy đi theo các bước sau:

1. **Mô tả nhu cầu bằng một câu:** bên gọi muốn yêu cầu hành động, lấy thông tin hay thông báo một sự kiện đã xảy ra?
2. **Xác định ai sở hữu hành động/dữ liệu:** thành phần nào chịu trách nhiệm về quy tắc và trạng thái?
3. **Xác định nhu cầu kết quả:** caller cần kết quả cuối ngay, chỉ cần xác nhận tiếp nhận hay không cần phản hồi?
4. **Chọn cơ chế:** direct call, command, query hoặc event theo semantics; sau đó mới chọn vận chuyển đồng bộ hay bất đồng bộ.
5. **Thiết kế hợp đồng nhỏ:** đầu vào, đầu ra, mã lỗi, version và dữ liệu cần thiết.
6. **Đánh giá phụ thuộc thời gian:** timeout, retry, availability, ordering và eventual consistency.
7. **Xác định giao nhận:** idempotency, ack, retry, dead-letter và outbox nếu dùng message.
8. **Kiểm thử ranh giới:** kiểm tra hành vi, lỗi, message trùng, schema cũ/mới và mức nhất quán.
9. **Theo dõi khi vận hành:** latency, queue lag, retry, consumer failure và độ trễ cập nhật dữ liệu.

## 16. Checklist

- [ ] Thông điệp thể hiện đúng ý nghĩa: yêu cầu hành động, hỏi dữ liệu hay thông báo sự kiện đã xảy ra.
- [ ] Gọi trực tiếp chỉ được dùng khi cần collaborator/kết quả trong luồng và có timeout/lỗi phù hợp.
- [ ] Command có một handler chịu trách nhiệm và quy tắc xử lý trùng khi cần.
- [ ] Query chỉ đọc và trả về dữ liệu vừa đủ cho caller.
- [ ] Event có tên, schema, version và dữ liệu nghiệp vụ rõ ràng.
- [ ] Publisher không cần biết danh sách subscriber khi phát event.
- [ ] Đã xác định nhu cầu đồng bộ hay bất đồng bộ dựa trên yêu cầu kết quả.
- [ ] Có chính sách retry, idempotency, ordering và dead-letter phù hợp.
- [ ] Ghi database và phát event được phối hợp bằng outbox khi cần bảo đảm không mất thông báo sau commit.
- [ ] Mức độ mới của dữ liệu query/event projection được công bố.
- [ ] Không để lộ entity, exception hoặc cấu trúc lưu trữ nội bộ qua hợp đồng.
- [ ] Có contract test cho provider, handler và consumer.

Lựa chọn gọi trực tiếp, command, query và event theo nhu cầu giúp các thành phần cộng tác với mức phụ thuộc phù hợp. Gọi trực tiếp hỗ trợ quyết định cần kết quả ngay; command thể hiện yêu cầu hành động; query trả lời câu hỏi mà không thay đổi trạng thái; event thông báo sự kiện để các bên quan tâm phản ứng độc lập. Khi chọn đúng semantics, thiết kế hợp đồng vừa đủ và quản lý giao nhận, lỗi cùng tính nhất quán, hệ thống có thể giảm phụ thuộc giữa các thành phần mà vẫn giữ được luồng nghiệp vụ rõ ràng.

