# Nhận diện event bus toàn cục che giấu đồ thị phụ thuộc

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích vì sao event bus toàn cục làm giảm tham chiếu trực tiếp nhưng có thể che khuất đồ thị cộng tác thực tế.
- Phân biệt event bus trong tiến trình với message broker và event-driven architecture.
- Nhận diện phụ thuộc ẩn qua topic string, wildcard subscription, reflection, global singleton và service locator.
- Phân tích coupling về contract, timing, ordering, lifecycle, transaction và side effect giữa publisher với subscriber.
- Thiết kế event contract có owner, schema, semantics và phạm vi sử dụng rõ.
- Dùng catalog, architecture test, contract test và distributed tracing để làm đồ thị sự kiện có thể quan sát.
- Chuyển một event bus quá rộng sang port, event channel hoặc subscription có phạm vi rõ mà vẫn giữ được tính bất đồng bộ cần thiết.

## 1. Event bus toàn cục trông có vẻ giảm coupling như thế nào?

Trong giao tiếp trực tiếp, publisher gọi một collaborator cụ thể:

~~~java
orderService.confirm(orderId);
inventoryService.reserve(orderId, lines);
notificationService.sendOrderConfirmed(orderId);
~~~

Publisher biết tên và API của từng service. Khi thêm một consumer, publisher thường phải biết thêm một dependency hoặc một bước gọi mới.

Event bus thay lời gọi trực tiếp bằng việc phát một sự kiện:

~~~java
eventBus.publish(new OrderConfirmed(orderId));
~~~

Các subscriber đăng ký nhận sự kiện ở nơi khác:

~~~java
eventBus.subscribe(OrderConfirmed.class, inventoryHandler::onConfirmed);
eventBus.subscribe(OrderConfirmed.class, notificationHandler::onConfirmed);
~~~

Publisher không cần import InventoryHandler hoặc NotificationHandler. Đây là lợi ích thực tế: producer có thể công bố một sự kiện mà không cần biết từng consumer.

Tuy nhiên, các consumer vẫn tồn tại và vẫn tạo ra quan hệ cộng tác. Chúng chỉ được tìm thấy qua registry, cấu hình, topic, annotation hoặc runtime discovery thay vì một lời gọi hiển thị trong source code.

~~~mermaid
flowchart LR
    P[Order Service] -->|publish OrderConfirmed| B[Global Event Bus]
    B --> I[Inventory Handler]
    B --> N[Notification Handler]
    B --> A[Analytics Handler]
    B --> F[Fraud Monitor]
~~~

Nếu một developer chỉ đọc Order Service, họ thấy một lệnh publish và có thể nghĩ rằng use case đã hoàn tất. Nhưng sự kiện có thể kích hoạt nhiều side effect ở nhiều module mà không hiện ra tại điểm gọi.

Đây là vấn đề chính của event bus toàn cục: **giảm coupling trực tiếp nhưng có thể làm đồ thị phụ thuộc trở nên khó nhìn thấy, khó kiểm soát và khó thay đổi**.

## 2. Đồ thị phụ thuộc không biến mất khi đổi lời gọi thành event

Một đồ thị phụ thuộc mô tả thành phần nào cần thông tin hoặc hành vi từ thành phần nào. Với event-driven communication, quan hệ đó vẫn có thể tồn tại:

- Publisher phụ thuộc vào event schema và semantics.
- Subscriber phụ thuộc vào event schema, ý nghĩa và thời điểm phát.
- Subscriber có thể phụ thuộc vào thứ tự event hoặc sự tồn tại của subscriber khác.
- Workflow phụ thuộc vào việc tất cả handler quan trọng đã hoàn tất hay chưa.
- Vận hành phụ thuộc vào broker, retry policy, dead-letter handling và monitoring.

Vì vậy, event bus chỉ thay đổi cách biểu diễn và thực thi dependency. Nếu không công bố ai phát event, ai nghe, ai sở hữu contract và side effect nào xảy ra, dependency graph trở thành implicit (ẩn).

### 2.1. Coupling trực tiếp và coupling ẩn

| Dạng cộng tác | Quan hệ hiển thị | Kiến thức consumer/provider cần biết |
| --- | --- | --- |
| Gọi service trực tiếp | Import, constructor injection hoặc method call | Tên API, input/output và lifecycle của collaborator. |
| Event bus cục bộ có khai báo | Event type, publisher port và subscription được wiring rõ | Event contract, consumer đã khai báo và semantics xử lý. |
| Event bus toàn cục với topic string | Chỉ thấy publish một chuỗi hoặc payload chung | Phải tìm registry, scan annotation hoặc cấu hình runtime để biết subscriber. |
| Broker dùng wildcard subscription | Publisher thấy topic, subscriber có thể tự động nhận nhiều topic | Phải hiểu pattern routing và schema registry để biết fan-out. |

Event có thể giảm tham chiếu compile-time nhưng vẫn tạo coupling về semantics, timing và side effect. Một hệ thống liên kết lỏng cần giữ các quan hệ này có thể hiểu và kiểm tra được.

### 2.2. Phân biệt dependency graph và call graph

Call graph cho biết method nào gọi method nào. Dependency graph rộng hơn: nó còn bao gồm kiểu dữ liệu, contract, cấu hình, event, dữ liệu dùng chung và lifecycle.

Một event subscriber có thể không được gọi trực tiếp bởi publisher, nhưng publisher vẫn phụ thuộc vào việc event được định nghĩa và phát đúng nghĩa. Subscriber phụ thuộc vào contract và các điều kiện phát event. Đó là quan hệ phụ thuộc dù không có call edge.

## 3. Event bus toàn cục là gì?

Event bus là một cơ chế nhận event từ publisher rồi định tuyến đến một hoặc nhiều subscriber. Một event bus được xem là toàn cục khi nhiều module hoặc toàn bộ ứng dụng có thể truy cập cùng một registry/instance và đăng ký hoặc phát các event không bị giới hạn bởi boundary rõ ràng.

Dấu hiệu thường gặp:

- Một singleton tĩnh có thể truy cập từ mọi nơi.
- Một EventBus hoặc EventPublisher chung cho tất cả domain.
- Topic là chuỗi tự do như order.created hoặc user.updated.
- Subscriber được tự động phát hiện qua annotation hoặc classpath scanning.
- Wildcard subscription nhận nhiều loại event.
- Payload chung dạng Map, Object hoặc JSON không có contract type rõ.
- Không có catalog thể hiện publisher, subscriber, owner và side effect.

Không phải mọi event bus dùng chung đều xấu. Trong một ứng dụng nhỏ, một registry có phạm vi rõ và event contract tốt có thể đơn giản hóa giao tiếp. Rủi ro tăng khi bus trở thành kênh toàn cục cho mọi module mà không có ownership, quy tắc subscription hoặc công cụ quan sát.

## 4. Phân biệt event bus trong tiến trình và message broker

Các hệ thống dùng cùng thuật ngữ event bus cho những cơ chế có semantics rất khác nhau.

| Đặc điểm | In-process event bus | Message broker |
| --- | --- | --- |
| Phạm vi | Một process hoặc application context | Giao tiếp giữa process/service, thường qua mạng |
| Delivery | Theo implementation; có thể đồng bộ hoặc bất đồng bộ | Theo broker, subscription và delivery configuration |
| Durability | Thường không bền qua process restart nếu chỉ lưu trong memory | Có thể bền nếu cấu hình persistence phù hợp |
| Retry | Do event bus hoặc application tự thực hiện | Có thể có retry, redelivery và dead-letter |
| Ordering | Phụ thuộc thread/executor và cách dispatch | Phụ thuộc partition, key, queue và broker semantics |
| Transaction | Thường nằm trong process; không tự atomic với database | Cần outbox/inbox hoặc cơ chế tích hợp tương ứng |
| Failure | Handler lỗi có thể ảnh hưởng publisher hoặc executor | Lỗi có thể được retry, redeliver hoặc đưa vào dead-letter |

Spring ApplicationEventPublisher thường dùng cho event trong cùng ApplicationContext. Listener đồng bộ là hành vi mặc định phổ biến nếu không cấu hình async executor; @Async hoặc cơ chế listener khác có thể thay đổi điều đó. Application event trong bộ nhớ không tự tạo durable delivery và không thay thế message broker khi cần giao tiếp qua process hoặc phục hồi sau restart.

Message broker có thể giúp tách deploy và scale, nhưng cũng không tự loại bỏ coupling. Producer và consumer vẫn phải thống nhất event schema, semantics, versioning, ordering và retry.

## 5. Các cơ chế khiến đồ thị phụ thuộc bị che giấu

### 5.1. Global singleton hoặc static event bus

Ví dụ:

~~~java
public final class GlobalEvents {
    public static final EventBus BUS = new EventBus();
}

class OrderService {
    void confirm(Order order) {
        order.confirm();
        GlobalEvents.BUS.publish("order.confirmed", order);
    }
}
~~~

Bất kỳ class nào cũng có thể publish hoặc subscribe mà không cần khai báo dependency trong constructor. Khi đọc OrderService, không thấy nó đang phụ thuộc vào hệ thống event toàn cục hoặc module nào sẽ phản ứng.

Static global state còn gây khó khăn cho test isolation: subscription từ test trước có thể còn tồn tại, thứ tự chạy test ảnh hưởng kết quả và registry có thể giữ reference đến object đã hết vòng đời.

### 5.2. Topic string và tên event tự do

Ví dụ:

~~~java
eventBus.publish("order.confirmed", payload);
~~~

Producer và subscriber phải thống nhất chính xác chuỗi. Compiler không phát hiện typo, rename hoặc schema mismatch. Một topic string có thể được tạo ở nhiều file và không có một owner duy nhất.

Topic string cũng có thể mang semantics mơ hồ. order.updated có thể có nghĩa cập nhật địa chỉ, thay đổi trạng thái, thay đổi thanh toán hoặc chỉnh sửa ghi chú. Subscriber phải đoán mình cần xử lý trường hợp nào.

### 5.3. Wildcard và catch-all subscription

Ví dụ:

~~~java
eventBus.subscribe("order.*", handler);
eventBus.subscribe("*", auditHandler);
~~~

Wildcard làm fan-out khó đoán. Khi một team thêm event mới, handler cũ có thể tự động nhận event mà không có review về khả năng tương thích hoặc side effect.

Catch-all handler đặc biệt nguy hiểm nếu nó parse payload chung và thực hiện hành động dựa trên tên topic. Một thay đổi ở event không liên quan có thể làm handler lỗi hoặc kích hoạt tác dụng phụ ngoài dự kiến.

### 5.4. Reflection và auto-discovery

Framework có thể tìm tất cả method có @EventListener hoặc đăng ký subscriber qua classpath scanning. Cách này tiện lợi, nhưng quan hệ publisher-subscriber không luôn hiện rõ tại nơi wiring.

Khi một module được thêm vào classpath, subscriber mới có thể tự động xuất hiện và thay đổi fan-out. Một lần deploy có thể làm workflow thay đổi dù producer không sửa.

Auto-discovery có thể dùng tốt nếu catalog và công cụ phân tích cho biết subscription thực tế. Nếu không, nó biến đồ thị thành một đặc tính chỉ biết được khi ứng dụng chạy.

### 5.5. Payload chung và schema không có owner

Ví dụ:

~~~java
eventBus.publish("domain.event", Map.of(
    "type", "order.confirmed",
    "id", order.id(),
    "status", order.status().name()
));
~~~

Map hoặc Object chung không mô tả contract rõ. Consumer có thể phụ thuộc vào key, kiểu runtime, field tùy chọn và quy tắc serialization không được kiểm tra.

Nếu không có owner của schema, producer và subscriber có thể cùng thay đổi payload theo cách không tương thích. Lỗi chỉ xuất hiện khi một nhánh runtime nhận dữ liệu mới.

## 6. Các dạng coupling mà event bus không tự loại bỏ

### 6.1. Contract coupling

Producer và subscriber cùng phụ thuộc vào tên event, schema và semantics. Đổi field, enum hoặc ý nghĩa của event có thể làm consumer lỗi.

Ví dụ, OrderConfirmed trước đây chỉ phát sau khi payment đã capture. Sau đó producer đổi để phát ngay khi order được tạo, trước thanh toán. Subscriber Shipping có thể tạo shipment quá sớm dù schema không đổi.

### 6.2. Temporal coupling

Consumer có thể giả định event đến trong một khoảng thời gian hoặc một trạng thái nhất định.

Ví dụ, màn hình hiển thị “đã giữ hàng” sau khi phát OrderSubmitted, dù InventoryReserved chưa đến. Nếu consumer dựa vào thời điểm phát thay vì kết quả xác nhận, nó đang có temporal coupling.

### 6.3. Ordering coupling

Một subscriber có thể yêu cầu OrderCreated đến trước OrderConfirmed. Nếu bus hoặc broker không bảo đảm ordering trong phạm vi cần thiết, consumer có thể nhận trạng thái sai trình tự.

Không nên giả định ordering toàn cục. Cần xác định phạm vi thứ tự: theo aggregate ID, partition, key hoặc workflow.

### 6.4. Lifecycle coupling

Một subscriber có thể phải đăng ký trước khi publisher phát event đầu tiên. Nếu đăng ký xảy ra sau startup hoặc bị gỡ khi context reload, event có thể bị bỏ lỡ trong bus không durable.

### 6.5. Transaction coupling

Producer có thể commit database rồi publish event thất bại, hoặc publish thành công trong khi database rollback. Event bus trong memory không tự giải quyết khoảng trống này.

Với event cần phát cùng transaction nghiệp vụ, transactional outbox giúp lưu business change và outbox record trong cùng local transaction; publisher có thể retry sau đó. Consumer thường vẫn cần idempotency vì message có thể được giao lặp.

### 6.6. Operational coupling

Một subscriber chậm hoặc lỗi có thể làm tăng queue, chiếm thread hoặc ảnh hưởng publisher tùy cách bus dispatch. Nếu bus toàn cục dùng chung executor, một handler nặng có thể làm trễ handler không liên quan.

### 6.7. Security coupling

Event payload có thể chứa dữ liệu mà mọi subscriber không cần hoặc không được phép xem. Một global bus với payload quá rộng làm tăng phạm vi dữ liệu được chia sẻ.

Event contract cần nguyên tắc data minimization: chỉ đưa dữ liệu subscriber cần, tránh secret và PII không cần thiết, kiểm soát quyền subscribe ở boundary thích hợp.

## 7. Event name không phải hợp đồng đầy đủ

Tên event nên mô tả một sự kiện đã xảy ra, thường dùng dạng quá khứ như OrderSubmitted hoặc PaymentCaptured. Nhưng tên tốt vẫn chưa đủ để consumer hiểu đúng.

Một event contract cần mô tả:

- Owner và bounded context phát event.
- Điều kiện nghiệp vụ khiến event được phát.
- Event biểu diễn sự thật nào và thời điểm nào.
- Event ID, aggregate ID và version.
- Schema và semantics của từng field.
- Field nào bắt buộc, tùy chọn hoặc có thể bổ sung.
- Quy tắc versioning và compatibility.
- Ordering và delivery guarantee có phạm vi nào.
- Subscriber được phép làm gì hoặc không được suy luận gì từ event.
- Dữ liệu nhạy cảm và chính sách lưu giữ.

Ví dụ:

~~~java
public record OrderSubmitted(
    UUID eventId,
    String orderId,
    long aggregateVersion,
    Instant occurredAt,
    List<OrderLineSnapshot> lines
) {}

public record OrderLineSnapshot(
    String sku,
    int quantity
) {}
~~~

Event này diễn đạt rằng đơn hàng đã được gửi vào workflow. Nó không tự khẳng định tồn kho đã được giữ, thanh toán đã thành công hoặc shipment đã được tạo.

Consumer phải dùng đúng semantics. Nếu cần kết quả giữ hàng, hãy chờ InventoryReserved hoặc gọi capability có hợp đồng rõ thay vì suy diễn từ OrderSubmitted.

## 8. Cách event bus toàn cục tạo fan-out không dự kiến

Giả sử ban đầu OrderConfirmed có hai subscriber: InventoryHandler và NotificationHandler. Sau một lần deploy, module Analytics được thêm vào classpath và tự động đăng ký OrderConfirmedListener. Một lần publish giờ kích hoạt thêm một side effect.

~~~mermaid
flowchart TD
    P[OrderConfirmed publisher] --> B[Global bus]
    B --> I[Inventory reservation]
    B --> N[Customer notification]
    B --> A[Analytics projection]
    B --> S[Shipping request]
    B --> R[Risk review]
~~~

Publisher không biết số consumer tăng từ hai lên năm. Việc thêm một subscriber có thể:

- Tăng latency nếu dispatch đồng bộ.
- Tăng queue hoặc thread pressure nếu dispatch bất đồng bộ.
- Tạo thêm side effect như gửi email hoặc tạo shipment.
- Thay đổi thứ tự xử lý hoặc số lượng retry.
- Làm lộ dữ liệu cho module không cần dữ liệu đó.
- Tạo phụ thuộc mới vào schema và timing.

Không phải fan-out lớn nào cũng sai. Event có thể được thiết kế để nhiều consumer độc lập phản ứng. Vấn đề là fan-out phải có chủ đích, được ghi nhận và kiểm thử.

## 9. Feedback loop và chu trình sự kiện

Event bus có thể tạo vòng phản hồi dù không có import cycle:

~~~mermaid
flowchart LR
    A[Order handler] -->|OrderUpdated| B[Inventory handler]
    B -->|InventoryAdjusted| C[Order handler]
    C -->|OrderUpdated| A
~~~

Ví dụ:

1. OrderUpdated làm Inventory recalculation.
2. InventoryAdjusted làm Order cập nhật trạng thái.
3. Order lại phát OrderUpdated.
4. Vòng tiếp tục nếu không có điều kiện dừng hoặc event được phân biệt.

Các nguyên nhân phổ biến:

- Handler phát lại cùng event mà không kiểm tra thay đổi thực sự.
- Event mô tả trạng thái hiện tại nhưng consumer ghi lại chính trạng thái đó.
- Không có causation ID hoặc workflow state.
- Consumer xử lý event duplicate như một thay đổi mới.
- Wildcard subscriber nghe cả event do chính nó phát.

### 9.1. Kiểm soát vòng phản hồi

- Phân biệt command (yêu cầu làm việc) với event (sự việc đã xảy ra).
- Mỗi event có event ID ổn định.
- Dùng causation ID và correlation ID để truy nguồn.
- Consumer idempotent và lưu dấu message đã xử lý.
- Chỉ phát event mới khi có state transition thực sự.
- Quy định owner của mỗi state và không để nhiều consumer cùng ghi một nguồn dữ liệu.
- Dùng version để từ chối event cũ hoặc cập nhật không hợp lệ.

Không nên thêm một cờ boolean chung để chặn mọi event lặp mà không hiểu nguồn vòng lặp. Hãy xác định chu trình và quy tắc nghiệp vụ khiến nó phát sinh.

## 10. Làm đồ thị publisher-subscriber trở nên nhìn thấy được

Một hệ thống dùng event bus cần một cách trả lời nhanh:

- Ai phát event?
- Ai đang subscribe?
- Subscriber chạy trong process nào?
- Subscriber có side effect gì?
- Event được xử lý đồng bộ hay bất đồng bộ?
- Có thứ tự nào được bảo đảm?
- Retry, dead-letter và duplicate được xử lý ra sao?
- Ai sở hữu schema và duyệt thay đổi?

### 10.1. Event catalog

Event catalog là danh mục contract và subscription. Có thể lưu trong tài liệu kiến trúc hoặc metadata được kiểm tra tự động.

| Event | Producer/owner | Subscriber | Tác dụng chính | Ghi chú |
| --- | --- | --- | --- | --- |
| OrderSubmitted | Order | Inventory | Tạo reservation request | Không có nghĩa đã giữ hàng. |
| InventoryReserved | Inventory | Order workflow | Cập nhật tiến trình | Gắn order ID và version. |
| PaymentCaptured | Payment | Order, Ledger | Cập nhật thanh toán và sổ cái | Chỉ phát sau xác nhận capture. |
| OrderCancelled | Order | Inventory, Notification | Release reservation và thông báo | Consumer phải idempotent. |

Catalog nên thể hiện subscriber thực tế, không chỉ subscriber dự kiến. Nếu dùng auto-discovery, có thể sinh danh sách từ runtime registry và so sánh với danh mục được review.

### 10.2. Subscription declaration

Thay vì subscriber tự đăng ký ở bất kỳ đâu, có thể khai báo rõ ở module wiring hoặc composition root:

~~~java
@Configuration
class OrderEventConfiguration {

    @Bean
    ApplicationListener<OrderSubmitted> inventorySubscription(
        InventoryReservationHandler handler
    ) {
        return handler::onOrderSubmitted;
    }
}
~~~

Đây là ví dụ minh họa cách khai báo listener. Cấu hình thực tế tùy framework và loại event bus. Mục tiêu là để reviewer nhìn thấy module nào nhận event và dependency nào được inject.

### 10.3. Bounded event channel

Nếu nhiều domain dùng một bus toàn cục, cân nhắc giới hạn channel theo context hoặc capability:

- OrderEvents cho event thuộc vòng đời đơn hàng.
- InventoryEvents cho event thuộc tồn kho.
- PaymentEvents cho event thuộc thanh toán.

Một channel có scope giúp xác định owner và giới hạn subscription. Tuy nhiên, chỉ đổi tên global bus thành nhiều interface không đủ nếu implementation vẫn cho phép mọi module đăng ký wildcard không kiểm soát.

### 10.4. Subscription inventory trong CI

Có thể tạo kiểm tra hoặc báo cáo xác minh:

- Event contract có owner và version.
- Subscriber mới được khai báo trong module wiring.
- Module không subscribe event ngoài phạm vi được phép.
- Không có wildcard subscription ngoài danh sách ngoại lệ.
- Event schema thay đổi có contract test hoặc compatibility check.

Mục tiêu là làm thay đổi đồ thị subscriber trở thành một thay đổi có thể review trong pull request.

## 11. Khi nào nên dùng explicit port thay vì event bus?

Event phù hợp khi publisher công bố một sự kiện và nhiều consumer có thể phản ứng độc lập. Nhưng nếu consumer cần kết quả ngay để quyết định tiếp tục hay dừng, một port đồng bộ thường rõ hơn.

| Nhu cầu | Cơ chế phù hợp hơn | Lý do |
| --- | --- | --- |
| Cần kết quả ngay để hoàn tất use case | Explicit port/method call | Caller biết ai được gọi và nhận kết quả. |
| Nhiều consumer độc lập phản ứng sau khi sự việc xảy ra | Event contract | Producer không cần điều phối từng consumer. |
| Workflow dài qua nhiều service | Saga/orchestrator hoặc event workflow | Cần trạng thái bền vững, timeout và compensation. |
| Thông báo nội bộ trong một module | Scoped in-process event | Giữ phạm vi nhỏ và dễ kiểm thử. |
| Giao tiếp qua process hoặc cần durability | Message broker với outbox/inbox | Hỗ trợ delivery và phục hồi phù hợp. |
| Consumer cần đọc dữ liệu hiện tại | Query port/read model | Event không thay thế API truy vấn. |

Đừng dùng event bus chỉ vì muốn loại bỏ mọi constructor dependency. Một dependency tường minh thường dễ hiểu và dễ kiểm thử hơn một subscriber ẩn nếu use case thực sự cần kết quả của collaborator đó.

## 12. Ví dụ refactor từ global bus sang contract có scope

### 12.1. Thiết kế ban đầu

~~~java
public final class GlobalBus {
    private static final Map<String, List<Consumer<Object>>> HANDLERS =
        new ConcurrentHashMap<>();

    public static void subscribe(
        String topic,
        Consumer<Object> handler
    ) {
        HANDLERS.computeIfAbsent(topic, key -> new CopyOnWriteArrayList<>())
            .add(handler);
    }

    public static void publish(String topic, Object payload) {
        HANDLERS.getOrDefault(topic, List.of())
            .forEach(handler -> handler.accept(payload));
    }
}
~~~

Producer:

~~~java
GlobalBus.publish("order.confirmed", order);
~~~

Subscriber:

~~~java
GlobalBus.subscribe("order.confirmed", payload -> {
    Order order = (Order) payload;
    inventory.reserve(order.getId(), order.getLines());
});
~~~

Các vấn đề:

- Topic là string và payload là Object.
- Không có compile-time contract.
- Global static state làm subscription khó cô lập trong test.
- Consumer có thể nhận entity mutable và truy cập dữ liệu nội bộ.
- Không thấy subscription ở constructor hoặc wiring của producer.
- Không rõ handler có thể ném exception, chạy lâu hoặc phát event tiếp hay không.

### 12.2. Tạo event contract rõ

~~~java
public record OrderSubmitted(
    UUID eventId,
    String orderId,
    long version,
    Instant occurredAt,
    List<OrderLineSnapshot> lines
) {}

public record OrderLineSnapshot(String sku, int quantity) {}
~~~

Event chứa snapshot tối thiểu cần cho subscriber, không gửi toàn bộ Order aggregate.

### 12.3. Dùng publisher port có scope

~~~java
public interface OrderEventPublisher {
    void publish(OrderSubmitted event);
}
~~~

Application use case phụ thuộc vào capability công bố event thuộc phạm vi Order:

~~~java
class OrderApplicationService {
    private final OrderRepository orders;
    private final OrderEventPublisher events;

    OrderApplicationService(
        OrderRepository orders,
        OrderEventPublisher events
    ) {
        this.orders = orders;
        this.events = events;
    }

    void submit(String orderId) {
        Order order = orders.getRequired(orderId);
        order.submit();
        orders.save(order);

        events.publish(toSubmittedEvent(order));
    }
}
~~~

Trong hệ thống cần bảo đảm event không mất sau commit, implementation của OrderEventPublisher có thể ghi outbox trong cùng transaction thay vì publish trực tiếp vào bus trong memory.

### 12.4. Khai báo subscriber ở boundary

~~~java
class InventoryOrderSubmittedHandler {
    private final InventoryReservation reservation;

    InventoryOrderSubmittedHandler(InventoryReservation reservation) {
        this.reservation = reservation;
    }

    void on(OrderSubmitted event) {
        reservation.reserve(
            new ReserveInventoryCommand(event.orderId(), event.lines())
        );
    }
}
~~~

Handler chỉ phụ thuộc event contract và capability Inventory. Việc đăng ký handler cần được khai báo trong composition root hoặc module integration để đồ thị publisher-subscriber có thể review.

### 12.5. Lưu ý transaction

Ví dụ gọi publish sau orders.save() chỉ minh họa luồng. Nếu save và publish không nằm trong cùng một cơ chế transaction, có thể xảy ra:

- Order commit nhưng event không được publish.
- Event được publish nhưng transaction Order rollback.

Với sự kiện cần phát bền vững, hãy ghi event vào outbox cùng transaction của Order rồi để publisher nền chuyển tiếp. Consumer cần inbox/idempotency để xử lý duplicate.

## 13. Kiểm thử event bus và đồ thị phụ thuộc

### 13.1. Test publisher contract

Kiểm tra producer phát đúng event khi và chỉ khi điều kiện nghiệp vụ xảy ra:

- OrderSubmitted chỉ phát sau transition hợp lệ.
- Event có order ID, version và event ID.
- Không phát event khi transaction bị rollback.
- Payload không chứa thông tin nhạy cảm không cần thiết.

### 13.2. Test subscriber độc lập

Kiểm tra handler:

- Xử lý event hợp lệ.
- Bỏ qua hoặc từ chối event không hỗ trợ theo contract.
- Idempotent khi nhận duplicate.
- Xử lý event cũ hoặc version thấp hơn.
- Không tạo feedback loop ngoài ý muốn.
- Xử lý lỗi và retry theo chính sách.

### 13.3. Contract compatibility test

Khi event schema thay đổi, kiểm tra producer và consumer:

- Field bắt buộc không bị xóa mà không có migration.
- Consumer cũ xử lý được field mới nếu contract cam kết backward compatibility.
- Enum hoặc status mới có fallback an toàn.
- Schema version và event version được hiểu đúng.

### 13.4. Test fan-out

Một integration test có thể xác minh subscriber được đăng ký đúng cho event:

- Event X chỉ kích hoạt các handler đã khai báo.
- Module không được phép không tự động nhận event qua wildcard.
- Một subscriber mới làm thay đổi catalog và phải được review.
- Event không được gửi nhầm sang handler chỉ vì trùng tên string.

### 13.5. Test lifecycle và isolation

Với in-process bus:

- Subscription được đăng ký và gỡ đúng lifecycle.
- Test context không giữ handler từ context trước.
- Handler chạy đồng bộ hay bất đồng bộ theo cấu hình mong đợi.
- Exception từ handler có semantics được xác định.
- Queue hoặc executor có giới hạn và shutdown đúng cách.

## 14. Quan sát và vận hành đồ thị sự kiện

Để hiểu tác động của một event, cần truy vết được cả producer và subscriber.

Các thông tin hữu ích:

- Event ID: định danh một lần phát.
- Correlation ID: liên kết nhiều event trong cùng workflow.
- Causation ID: cho biết event hoặc command nào gây ra event hiện tại.
- Aggregate ID và version: theo dõi thứ tự thay đổi của một entity.
- Producer name và schema version.
- Consumer name và handler result.
- Publish time, consume time và processing duration.

Các metric nên theo dõi:

- Số event được phát theo loại.
- Số subscriber thực tế theo event.
- Event processing lag.
- Handler error và retry count.
- Duplicate delivery.
- Dead-letter count.
- Queue depth hoặc executor saturation.
- Số workflow bị kẹt ở trạng thái chờ event.

Với in-process bus, log và trace có thể ghi nhận publisher, handler và duration. Với broker, dùng distributed tracing để liên kết producer span với consumer span qua message headers hoặc trace context.

Không ghi toàn bộ payload vào log nếu có PII, token hoặc dữ liệu thanh toán. Dùng event ID, correlation ID và các trường đã được cho phép để điều tra.

## 15. Quy trình đánh giá và refactor event bus toàn cục

1. **Tìm mọi điểm publish:** tìm global singleton, topic string, event publisher, annotation và dynamic registration.
2. **Liệt kê subscriber thực tế:** kiểm tra source, configuration, runtime registry và classpath scanning.
3. **Vẽ đồ thị:** ghi producer, event, subscriber, side effect và dependency tiếp theo.
4. **Xác định owner:** module nào sở hữu event schema, dữ liệu và trạng thái?
5. **Đánh giá fan-out:** subscriber nào là bắt buộc, tùy chọn hoặc chỉ phục vụ analytics?
6. **Kiểm tra semantics:** event được phát sau điều kiện nào, có ordering và durability gì?
7. **Tìm feedback loop:** subscriber nào phát event khác có thể kích hoạt producer ban đầu?
8. **Phân loại giao tiếp:** phần nào cần explicit port, phần nào phù hợp với event, phần nào cần broker.
9. **Tạo event contract:** type, ID, version, timestamp, payload tối thiểu và semantics.
10. **Khai báo subscription:** đặt registration ở module wiring/composition root và ghi catalog.
11. **Thêm kiểm thử:** contract, fan-out, duplicate, ordering, lifecycle và failure modes.
12. **Chuyển từng publisher/subscriber:** thay global topic bằng contract có scope; chạy song song có kiểm soát nếu cần.
13. **Xóa đường cũ:** chỉ sau khi xác nhận không còn subscriber hoặc publisher phụ thuộc vào global bus.
14. **Theo dõi runtime:** so sánh event count, lag, retry và side effect trước/sau refactor.

Không nên thay toàn bộ bus trong một lần nếu nhiều module phụ thuộc vào nó. Có thể chuyển theo từng event family, nhưng cần tránh publish đồng thời hai bản event gây duplicate side effect.

## 16. Khi nào event bus toàn cục vẫn có thể chấp nhận?

Một bus dùng chung có thể hợp lý khi:

- Ứng dụng nhỏ và có một phạm vi deploy.
- Event chỉ là notification nội bộ, không mang workflow phức tạp.
- Số subscriber ít và được khai báo rõ.
- Payload có type và owner cụ thể.
- Không yêu cầu durable delivery hoặc phục hồi qua restart.
- Có test đảm bảo subscription, lifecycle và failure semantics.

Khi hệ thống mở rộng, có nhiều bounded context hoặc nhiều team deploy độc lập, nên giới hạn event channel và ownership rõ hơn. Đừng biến global bus thành nơi mọi module gửi mọi loại message mà không có contract.

## 17. Những sai lầm thường gặp

**Cho rằng event bus loại bỏ dependency.** Nó loại bỏ một số lời gọi trực tiếp nhưng vẫn có contract, timing, ordering và side-effect dependency. Hãy ghi nhận đồ thị publisher-subscriber.

**Dùng topic string không có owner.** Typo và schema mismatch không được compiler phát hiện. Dùng event type/schema có version và catalog.

**Cho phép wildcard subscription tùy ý.** Fan-out thay đổi khi có event mới. Khai báo subscription rõ và kiểm tra thay đổi trong CI.

**Dùng payload Object hoặc entity mutable.** Consumer bị gắn với object graph và trạng thái nội bộ. Dùng event DTO bất biến, tối thiểu.

**Coi in-process event như durable message.** Process restart có thể làm mất event. Dùng outbox và broker khi cần delivery bền vững.

**Giả định handler chạy đồng bộ hoặc theo thứ tự.** Semantics phụ thuộc implementation và executor. Công bố và kiểm thử timing/ordering.

**Không xử lý duplicate hoặc feedback loop.** Event có thể được phát lại hoặc kích hoạt vòng phản hồi. Dùng event ID, causation ID, version và idempotency.

**Để một subscriber toàn cục làm quá nhiều việc.** Handler trở thành điểm tập trung side effect và coupling. Chia capability theo owner và mục đích.

**Ẩn dependency qua auto-discovery mà không có inventory.** Thêm classpath có thể thêm consumer mới. Sinh subscription catalog và review fan-out.

**Chuyển mọi method call thành event.** Nếu caller cần kết quả ngay, event có thể làm use case khó hiểu và khó phục hồi. Dùng explicit port cho yêu cầu đồng bộ.

## 18. Checklist review

- Bus có phải singleton/global registry mà mọi module đều có thể truy cập không?
- Publisher có biết event type và semantics rõ ràng không?
- Subscriber được khai báo ở đâu và có thể liệt kê đầy đủ không?
- Có wildcard, catch-all hoặc auto-discovery làm fan-out khó dự đoán không?
- Event schema có owner, version, event ID và semantics không?
- Payload có chứa entity, object graph hoặc dữ liệu nhạy cảm không cần thiết không?
- Subscriber có phụ thuộc vào timing, ordering hoặc side effect của subscriber khác không?
- In-process bus có bị nhầm với durable message broker không?
- Transactional outbox/inbox có cần thiết để tránh mất hoặc xử lý lặp event không?
- Có feedback loop hoặc event cycle nào không?
- Correlation ID, causation ID và aggregate version có hỗ trợ truy vết không?
- Contract, fan-out, lifecycle và failure tests có bảo vệ boundary không?
- Có phần nào cần explicit port thay vì event bus không?
- Thay đổi subscriber có được nhìn thấy và review trong CI không?

Event bus toàn cục có thể làm producer ít biết về consumer, nhưng không tự làm các quan hệ cộng tác biến mất. Nếu subscription, schema, timing và side effect không được công bố, hệ thống chỉ chuyển dependency từ source code sang runtime registry. Hãy giữ event contract có owner, làm fan-out nhìn thấy được, giới hạn scope của channel và kiểm thử cả publisher lẫn subscriber. Dùng event cho phản ứng độc lập và explicit port cho nhu cầu cần kết quả rõ; cách chọn đúng giúp giảm tham chiếu trực tiếp mà vẫn giữ đồ thị phụ thuộc có thể hiểu, vận hành và thay đổi an toàn.
