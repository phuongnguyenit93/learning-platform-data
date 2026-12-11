# Phân tích sự kiện ứng dụng, transaction và thứ tự thực thi

Bài học này thuộc module SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING, trong chương **Java và Spring**. Module hướng dẫn thiết kế thành phần liên kết lỏng nhằm giảm tác động dây chuyền khi thay đổi triển khai, trong khi vẫn giữ hợp đồng cộng tác rõ ràng. Người học nhận diện phụ thuộc chặt, dùng encapsulation, Dependency Inversion, dependency injection và kiểm thử ranh giới để cải thiện khả năng bảo trì. Bài học này phân tích cách sự kiện ứng dụng tương tác với transaction và thứ tự thực thi trong Spring, giúp chọn đúng thời điểm xử lý, giữ tính nhất quán dữ liệu và tránh phụ thuộc ngầm vào thứ tự listener.

## 1. Sự kiện ứng dụng biểu diễn điều gì?

Application event là thông điệp mô tả một điều đã xảy ra trong ứng dụng. Ví dụ:

- Đơn hàng đã được tạo.
- Kho đã giữ hàng thành công.
- Thanh toán đã được xác nhận.
- Hồ sơ khách hàng đã được cập nhật.
- Một tài liệu đã được phê duyệt.

Sự kiện thường được đặt tên ở thì quá khứ vì nó mô tả một sự thật đã xảy ra, chẳng hạn OrderPlaced hoặc PaymentAuthorized. Consumer có thể phản ứng với sự kiện bằng cách gửi thông báo, cập nhật read model, ghi audit hoặc khởi chạy quy trình tiếp theo.

Sự kiện giúp producer không cần gọi trực tiếp từng consumer. Producer công bố một sự kiện theo contract; các listener quan tâm có thể đăng ký xử lý. Điều này giảm coupling trực tiếp, nhưng tạo ra các câu hỏi mới về thời điểm phát, transaction, lỗi và thứ tự xử lý.

Sự kiện không tự động bảo đảm bất đồng bộ, bền vững hoặc giao nhận đúng một lần. Những thuộc tính đó phụ thuộc publisher, event multicaster, transaction boundary, broker và thiết kế consumer.

## 2. Phân biệt command, query và event

Ba khái niệm này có mục đích khác nhau:

| Loại | Ý nghĩa | Ai quyết định xử lý? | Ví dụ |
| --- | --- | --- | --- |
| Command | Yêu cầu một hành động được thực hiện | Receiver có thẩm quyền chấp nhận hoặc từ chối | PlaceOrder, SendInvoice |
| Query | Yêu cầu đọc dữ liệu | Query handler trả kết quả | GetOrderDetails |
| Event | Thông báo một sự thật đã xảy ra | Zero hoặc nhiều consumer quan tâm | OrderPlaced |

Command thường có một logical owner và có thể bị từ chối vì validation hoặc business rule. Event mô tả điều đã xảy ra; consumer không nên sửa ý nghĩa của sự kiện đã phát.

Không nên đặt tên event như một mệnh lệnh tương lai. OrderShouldBeCreated giống command hơn OrderCreated. Phân biệt rõ giúp caller hiểu liệu thông điệp là yêu cầu cần xử lý hay sự thật đã được commit.

## 3. Application event và domain event

Domain event mô tả một sự kiện có ý nghĩa trong mô hình nghiệp vụ, ví dụ OrderPlaced hoặc CreditLimitExceeded. Application event có thể rộng hơn, dùng để phối hợp các phần trong ứng dụng, ví dụ ReportExportRequested hoặc CacheRefreshScheduled.

Hai khái niệm có thể trùng nhau trong hệ thống nhỏ, nhưng cần phân biệt ownership:

- Domain model quyết định sự kiện nghiệp vụ nào đã xảy ra.
- Application layer điều phối việc lưu aggregate và công bố sự kiện.
- Infrastructure adapter quyết định sự kiện được chuyển qua Spring event bus, outbox, broker hoặc cơ chế khác.

Không nên để domain entity phụ thuộc trực tiếp vào ApplicationEventPublisher hoặc Spring annotation. Domain có thể ghi nhận domain event như dữ liệu thuần; application layer lấy các event đó và chuyển sang cơ chế phân phối.

## 4. Thiết kế event contract rõ ràng

Một event nên chứa dữ liệu cần thiết để consumer hiểu sự kiện mà không phải đọc trạng thái nội bộ của producer. Ví dụ:

~~~java
import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
    UUID eventId,
    UUID orderId,
    long aggregateVersion,
    Instant occurredAt,
    String customerId
) {}
~~~

Các trường thường hữu ích:

- Event ID duy nhất để nhận diện và chống xử lý trùng.
- Aggregate ID hoặc business key để xác định đối tượng nghiệp vụ.
- Aggregate version hoặc sequence để phát hiện thứ tự.
- Thời điểm sự kiện xảy ra, theo một clock được quy định.
- Payload tối thiểu đủ cho consumer thực hiện contract.
- Correlation ID hoặc causation ID nếu cần truy vết chuỗi hành động.

Tránh đưa toàn bộ entity hoặc ORM object vào event. Entity có thể chứa lazy proxy, trạng thái mutable, quan hệ vòng hoặc dữ liệu nhạy cảm. Event nên là payload bất biến, độc lập với persistence mapping.

Không nên dựa vào event object để truyền tham chiếu đến transaction, EntityManager, request context hoặc service bean. Những đối tượng đó không phải dữ liệu sự kiện và không an toàn khi event được xử lý bất đồng bộ.

## 5. Transaction boundary quyết định sự kiện có đáng tin hay không

Giả sử use case tạo đơn hàng và sau đó phát OrderPlaced. Có hai thao tác cần phối hợp:

1. Lưu trạng thái đơn hàng.
2. Công bố sự kiện để consumer gửi email hoặc cập nhật hệ thống khác.

Nếu event được phát trước khi transaction commit, consumer có thể nhìn thấy sự kiện trong khi đơn hàng cuối cùng rollback. Nếu đợi commit rồi mới phát, tiến trình có thể dừng sau commit nhưng trước khi gửi event, khiến đơn hàng tồn tại mà consumer không bao giờ nhận được thông báo.

~~~mermaid
sequenceDiagram
    participant U as Use case
    participant DB as Database
    participant E as Event listener
    U->>DB: Save order
    U->>E: Publish OrderPlaced
    Note over U,DB: Transaction still open
    U->>DB: Commit
    E->>E: Perform follow-up work
~~~

Sơ đồ mô tả vị trí phát event và commit; hành vi listener cụ thể phụ thuộc loại listener. Spring listener thường có thể chạy ngay khi publish, còn transactional event listener đăng ký xử lý ở phase được chọn.

Điều cần xác định là event đại diện cho:

- Một thay đổi đã được lưu bền vững.
- Một ý định sẽ được thực hiện.
- Một bước xử lý đang diễn ra nhưng chưa commit.

Nếu event nói OrderPlaced, consumer thường kỳ vọng đơn hàng đã được commit. Vì vậy, thời điểm xử lý phải phù hợp với semantics này.

## 6. Spring ApplicationEventPublisher mặc định không có nghĩa là async

ApplicationEventPublisher.publishEvent() gửi event đến Spring event multicaster. Với cấu hình mặc định phổ biến, listener được gọi đồng bộ trên thread đang publish event. Lời gọi publishEvent thường không trả về cho đến khi các listener đồng bộ hoàn tất.

Điều này có một hệ quả quan trọng: nếu gọi publishEvent() bên trong phương thức @Transactional, listener đồng bộ thông thường có thể chạy trước khi transaction commit. Nếu listener gọi database, nó có thể tham gia cùng transaction hiện tại; nếu listener gọi HTTP hoặc gửi email, side effect bên ngoài có thể xảy ra trước khi transaction rollback.

Tên “event” không đồng nghĩa với message broker, background job hay fire-and-forget. Hãy xác minh event multicaster có executor hay không và listener có @Async hay không trước khi kết luận về thứ tự hoặc thread thực thi.

## 7. Transactional event listener và các phase

Spring cung cấp @TransactionalEventListener để gắn listener với vòng đời transaction. Các phase chính:

| Phase | Thời điểm | Trường hợp sử dụng |
| --- | --- | --- |
| BEFORE_COMMIT | Ngay trước khi transaction commit | Kiểm tra hoặc ghi dữ liệu cần nằm trong transaction hiện tại |
| AFTER_COMMIT | Sau khi transaction commit thành công | Phản ứng với thay đổi đã commit |
| AFTER_ROLLBACK | Sau khi transaction rollback | Audit hoặc xử lý hậu quả của rollback |
| AFTER_COMPLETION | Sau khi transaction hoàn tất, dù commit hay rollback | Cleanup hoặc quan sát kết quả hoàn tất |

Nếu không chỉ định phase, mặc định là AFTER_COMMIT. Listener chỉ được kích hoạt khi có transaction đang hoạt động gắn với event publication. Nếu không có transaction, listener mặc định không chạy; thuộc tính fallbackExecution có thể thay đổi hành vi này, nhưng cần quyết định rõ vì semantics khi đó khác với listener gắn vào transaction.

Không chọn phase chỉ theo tên. Hãy xem listener có cần thay đổi dữ liệu trong transaction hiện tại, chỉ phản ứng sau commit, hay phải chạy sau cả commit và rollback.

## 8. Ví dụ công bố event trong use case

Application service lưu đơn hàng và công bố sự kiện trong cùng transaction:

~~~java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PlaceOrderService {
    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    public PlaceOrderService(
        OrderRepository orders,
        ApplicationEventPublisher events
    ) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public OrderId place(PlaceOrder command) {
        Order order = Order.place(command);
        orders.save(order);

        events.publishEvent(new OrderPlaced(
            order.eventId(),
            order.id().value(),
            order.version(),
            order.placedAt(),
            order.customerId().value()
        ));

        return order.id();
    }
}
~~~

Trong ví dụ này, publisher chỉ phát một event object trong process. Nó chưa bảo đảm event được lưu bền vững. Listener dùng @TransactionalEventListener có thể trì hoãn việc xử lý đến phase tương ứng.

Nếu transaction rollback, listener AFTER_COMMIT sẽ không được gọi. Nhưng nếu process dừng sau commit trước khi callback chạy, event trong bộ nhớ có thể bị mất. Khi yêu cầu không được mất event, cần cơ chế bền vững như transactional outbox.

## 9. AFTER_COMMIT cho tác dụng phụ dựa trên dữ liệu đã commit

Ví dụ listener gửi yêu cầu thông báo sau khi đơn hàng đã commit:

~~~java
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class OrderNotificationListener {
    private final NotificationService notifications;

    public OrderNotificationListener(NotificationService notifications) {
        this.notifications = notifications;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderPlaced event) {
        notifications.requestOrderConfirmation(event.orderId());
    }
}
~~~

Listener chỉ chạy sau commit thành công. Đây là lựa chọn phù hợp khi tác dụng phụ chỉ có ý nghĩa nếu dữ liệu nguồn đã commit.

Tuy nhiên, AFTER_COMMIT không biến callback thành một message bền vững. Nếu ứng dụng crash đúng lúc giữa commit và xử lý callback, event có thể không được xử lý. Nếu gửi email thất bại, transaction tạo đơn hàng đã commit và không thể rollback chỉ bằng cách ném exception từ listener.

Do đó, dùng AFTER_COMMIT cho tác vụ có thể chấp nhận best-effort hoặc có cơ chế retry/đối soát riêng. Với yêu cầu giao event đáng tin cậy, cân nhắc outbox.

## 10. Ghi dữ liệu trong AFTER_COMMIT cần transaction mới

Sau khi transaction commit, các resource của transaction có thể vẫn được truy cập trong callback, nhưng các thao tác ghi bổ sung không được bảo đảm commit như một transaction mới. Nếu listener cần ghi trạng thái giao hàng, audit hoặc notification request, hãy gọi một service bean có transaction riêng.

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class NotificationRequestService {
    private final NotificationRequestRepository requests;

    public NotificationRequestService(NotificationRequestRepository requests) {
        this.requests = requests;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void record(OrderPlaced event) {
        requests.save(NotificationRequest.pending(event.eventId(), event.orderId()));
    }
}
~~~

Listener gọi bean này qua proxy Spring:

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void on(OrderPlaced event) {
    notificationRequestService.record(event);
}
~~~

REQUIRES_NEW yêu cầu một transaction mới độc lập. Đặt phương thức transactional trong bean riêng giúp lời gọi đi qua proxy. Nếu gọi một phương thức REQUIRES_NEW khác trên cùng object bằng self-invocation, proxy thường không chặn được lời gọi và propagation có thể không được áp dụng như mong đợi.

## 11. BEFORE_COMMIT và tác động đến transaction

BEFORE_COMMIT phù hợp cho công việc cần hoàn tất trước khi transaction commit và có thể tham gia cùng transaction hiện tại. Ví dụ kiểm tra invariant bổ sung hoặc ghi một bản ghi phụ trong cùng database transaction.

~~~java
@Component
public class OrderInvariantListener {
    private final OrderAuditRepository audit;

    public OrderInvariantListener(OrderAuditRepository audit) {
        this.audit = audit;
    }

    @TransactionalEventListener(phase = TransactionPhase.BEFORE_COMMIT)
    public void beforeCommit(OrderPlaced event) {
        audit.recordOrderPlaced(event.orderId(), event.aggregateVersion());
    }
}
~~~

Nếu listener ném exception trước commit, transaction có thể rollback. Điều này hữu ích khi audit record là một phần bắt buộc của cùng thay đổi dữ liệu.

Không dùng BEFORE_COMMIT để gọi một hệ thống bên ngoài mà không có compensation. Nếu HTTP request thành công nhưng database commit thất bại, hệ thống bên ngoài đã nhận side effect trong khi transaction nguồn không tồn tại. Ghi outbox trong transaction rồi gửi sau commit thường an toàn hơn.

## 12. AFTER_ROLLBACK và AFTER_COMPLETION

AFTER_ROLLBACK được gọi khi transaction rollback. Nó có thể dùng để ghi metric, audit lỗi hoặc giải phóng tài nguyên phụ. Không nên dùng nó để phát một event thành công như OrderPlaced.

AFTER_COMPLETION chạy sau khi transaction hoàn tất, bất kể kết quả commit hay rollback. Listener có thể kiểm tra trạng thái completion nếu cần phân biệt kết quả.

Các phase này không thay thế exception handling. Nếu use case ném exception, caller vẫn cần nhận hoặc xử lý lỗi theo hợp đồng. Listener AFTER_ROLLBACK chỉ là hook vòng đời transaction, không phải nơi duy nhất để log lỗi hoặc khôi phục nghiệp vụ.

## 13. Thứ tự thực thi của nhiều listener

Nếu nhiều listener cùng nghe một event, thứ tự thực thi có thể ảnh hưởng kết quả khi chúng có phụ thuộc dữ liệu hoặc side effect.

Spring hỗ trợ @Order để sắp xếp thứ tự listener trong cùng cơ chế dispatch:

~~~java
import org.springframework.core.annotation.Order;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class FirstOrderListener {
    @Order(10)
    @EventListener
    public void on(OrderPlaced event) {
        // xử lý trước listener có order lớn hơn
    }
}

@Component
public class SecondOrderListener {
    @Order(20)
    @EventListener
    public void on(OrderPlaced event) {
        // xử lý sau listener có order nhỏ hơn
    }
}
~~~

@Order điều khiển thứ tự gọi listener theo cơ chế dispatch tương ứng; nó không bảo đảm hoàn tất theo thứ tự nếu listener chạy bất đồng bộ. Nếu hai listener độc lập, tốt hơn nên để chúng không phụ thuộc thứ tự. Nếu nghiệp vụ cần một bước xảy ra trước bước khác, mô hình hóa dependency đó bằng workflow/use case rõ ràng thay vì dựa vào thứ tự đăng ký bean.

Không dùng @Order như một cơ chế orchestration phân tán. Nó không tạo transaction chung giữa các listener, không bảo đảm rollback các side effect đã thực hiện và không kiểm soát thứ tự giữa các instance của nhiều service.

## 14. Synchronous listener và asynchronous listener

Listener đồng bộ thường chạy trên thread gọi publishEvent. Điều này có nghĩa:

- Producer có thể chờ listener hoàn tất.
- Exception từ listener đồng bộ có thể quay về caller, tùy phase và dispatch path.
- Listener có thể dùng cùng transaction nếu được gọi khi transaction đang mở.
- Latency của use case có thể tăng theo thời gian listener.

Listener bất đồng bộ chạy trên executor khác, ví dụ dùng @Async:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
public class AsyncConfiguration {
    @Bean
    ThreadPoolTaskExecutor applicationEventExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("application-event-");
        return executor;
    }
}
~~~

~~~java
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class SearchIndexListener {
    @Async("applicationEventExecutor")
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderPlaced event) {
        // cập nhật search index
    }
}
~~~

Async làm caller không phải đợi phần xử lý listener hoàn tất, nhưng thêm queue/executor, concurrency và failure handling. Nếu listener chạy trên thread khác, transaction imperative của thread publish không tự truyền sang thread listener. Nếu listener cần ghi dữ liệu, nó phải có transaction boundary riêng.

Executor cần được cấu hình có giới hạn queue và overload policy. Một executor không giới hạn có thể tích lũy task vô hạn khi consumer chậm. Cần metrics cho active threads, queue depth, rejected tasks và task duration.

## 15. Async không bảo đảm thứ tự hoàn tất

Giả sử hai event E1 và E2 được publish theo thứ tự. Executor có thể chạy listener xử lý E2 trước khi listener xử lý E1 hoàn tất. Nếu có nhiều worker, thứ tự hoàn tất có thể khác thứ tự gửi.

Ngay cả khi listener được schedule theo thứ tự, thời gian xử lý khác nhau vẫn làm completion order thay đổi. Vì vậy:

- Không dựa vào @Order để bảo đảm completion order của @Async listener.
- Không giả định nhiều event cùng aggregate được xử lý tuần tự nếu executor có nhiều worker.
- Nếu cần thứ tự, partition theo aggregate ID hoặc dùng serial executor/queue có ordering phù hợp.
- Gắn aggregate version/sequence vào event để consumer phát hiện sự kiện đến sai thứ tự.
- Thiết kế consumer idempotent và có thể xử lý duplicate.

Nếu công việc bắt buộc tuần tự, một workflow hoặc message broker có ordering guarantee theo key thường rõ ràng hơn việc tự tạo chuỗi listener async trong process.

## 16. Transactional outbox giải quyết khoảng trống commit và publish

AFTER_COMMIT listener có một khoảng trống: database đã commit nhưng event chưa được chuyển đến broker. Nếu process crash trong khoảng này, event có thể mất.

Transactional outbox ghi thay đổi nghiệp vụ và bản ghi event vào cùng một database transaction:

~~~mermaid
sequenceDiagram
    participant U as Use case
    participant DB as Database
    participant O as Outbox dispatcher
    participant B as Broker
    U->>DB: Insert order
    U->>DB: Insert outbox event
    U->>DB: Commit both
    O->>DB: Read pending outbox rows
    O->>B: Publish event
    O->>DB: Mark row as sent
~~~

Nếu transaction rollback, cả order và outbox row đều rollback. Nếu commit thành công, outbox row tồn tại để dispatcher gửi lại sau khi process phục hồi.

Ví dụ ghi outbox:

~~~java
@Transactional
public OrderId place(PlaceOrder command) {
    Order order = Order.place(command);
    orders.save(order);

    OrderPlaced event = OrderPlaced.from(order);
    outbox.save(OutboxMessage.pending(event));

    return order.id();
}
~~~

Dispatcher đọc các row chưa gửi và publish lên broker. Việc đánh dấu sent cần được thiết kế cẩn thận vì publish broker và cập nhật database không nằm trong cùng transaction phân tán. Nếu publish thành công nhưng process crash trước khi mark sent, dispatcher có thể gửi lại. Vì vậy, outbox thường cung cấp giao nhận at-least-once; consumer phải idempotent.

Không đánh dấu sent trước khi publish, vì crash sau khi mark nhưng trước khi publish có thể làm mất event. Cần có lease/lock, retry, dead-letter hoặc trạng thái lỗi để dispatcher không giữ row mãi.

## 17. Consumer idempotency và duplicate events

Trong hệ thống phân tán, duplicate có thể xảy ra khi broker giao lại message, dispatcher gửi lại sau crash hoặc consumer xử lý xong nhưng chưa kịp acknowledge.

Consumer có thể dùng eventId làm khóa idempotency:

~~~java
import org.springframework.transaction.annotation.Transactional;

@Transactional
public void handle(OrderPlaced event) {
    if (processedEvents.exists(event.eventId())) {
        return;
    }

    notificationRequests.createIfAbsent(event.eventId(), event.orderId());
    processedEvents.record(event.eventId());
}
~~~

Hai thao tác tạo request và ghi processed event cần nằm trong cùng transaction cục bộ để không tạo khoảng trống. Nếu consumer gọi hệ thống ngoài, dùng idempotency key mà provider hỗ trợ hoặc ghi command/outbox tiếp theo.

Không nên chỉ lưu eventId trong bộ nhớ hoặc cache có thể mất khi restart nếu cần chống duplicate lâu dài. Bảng processed-event cần unique constraint trên eventId; khi hai consumer cạnh tranh xử lý cùng event, database phải bảo vệ thao tác ghi và consumer cần coi duplicate-key tương ứng là event đã được xử lý. Cơ chế này bền vững hơn việc chỉ kiểm tra trước bằng một câu exists vì hai transaction có thể cùng thấy kết quả chưa tồn tại.

## 18. Ordering giữa các event của cùng aggregate

Nếu OrderPlaced version 1 và OrderCancelled version 2 được phát cho cùng đơn hàng, consumer có thể cần xử lý theo thứ tự. Event có aggregateVersion giúp phát hiện gap hoặc đảo thứ tự.

Các chiến lược:

- Broker partition key theo aggregate ID để các event cùng aggregate đi vào cùng partition.
- Consumer xử lý tuần tự trong một partition nếu broker bảo đảm thứ tự giao.
- Lưu version đã xử lý và từ chối hoặc trì hoãn event có version vượt quá version mong đợi.
- Dùng snapshot hoặc replay để phục hồi khi bị thiếu event.

Ordering guarantee thường chỉ có phạm vi nhất định, ví dụ trong một partition hoặc một producer session. Không nên giả định thứ tự toàn cục giữa các aggregate hoặc giữa các topic.

Nếu event độc lập, không cần ép thứ tự. Việc tạo một global sequence có thể làm giảm throughput và tạo bottleneck không cần thiết.

## 19. Transaction propagation và event listener

Transaction propagation quyết định một phương thức tham gia transaction hiện tại hay tạo transaction mới:

| Propagation | Hành vi phổ biến | Lưu ý |
| --- | --- | --- |
| REQUIRED | Tham gia transaction hiện có; nếu chưa có thì tạo mới | Mặc định thường dùng cho use case |
| REQUIRES_NEW | Tạm treo transaction hiện tại và tạo transaction mới | Hữu ích cho ghi độc lập sau commit; có chi phí và semantics riêng |
| SUPPORTS | Tham gia nếu có; nếu không thì chạy không transaction | Cần cẩn thận với code giả định có transaction |
| MANDATORY | Yêu cầu caller đã mở transaction | Ném lỗi nếu không có transaction |
| NOT_SUPPORTED | Tạm treo transaction hiện tại và chạy không transaction | Dùng khi thao tác không nên giữ transaction |

Với AFTER_COMMIT listener, transaction gốc đã hoàn tất. Nếu listener gọi một service @Transactional mặc định REQUIRED, cần hiểu rằng không còn transaction đang hoạt động để tham gia; tài nguyên cũ có thể vẫn gắn với callback trong quá trình completion. Khi cần một transaction ghi mới rõ ràng, dùng REQUIRES_NEW trên một bean được gọi qua proxy.

Không nên đặt transaction annotation rồi giả định nó luôn hoạt động. Spring proxy thường chỉ intercept lời gọi đi qua proxy; self-invocation trong cùng bean có thể bỏ qua interception. Kiểm thử integration cần xác minh boundary thật.

## 20. Exception và lỗi trong từng phase

Hành vi khi listener lỗi phụ thuộc phase và sync/async:

| Listener | Nếu ném exception | Transaction nguồn |
| --- | --- | --- |
| Synchronous @EventListener khi publish trong transaction | Có thể truyền exception về caller | Có thể rollback nếu exception thoát khỏi transaction boundary |
| @TransactionalEventListener BEFORE_COMMIT | Lỗi xảy ra trước commit | Có thể làm transaction rollback |
| @TransactionalEventListener AFTER_COMMIT | Lỗi xảy ra sau khi đã commit | Không thể rollback thay đổi đã commit |
| @TransactionalEventListener AFTER_ROLLBACK | Lỗi xảy ra sau rollback | Không khôi phục transaction đã rollback |
| Async listener | Lỗi ở thread/executor khác | Không truyền ngược để rollback transaction nguồn |

Không nên dựa vào exception của AFTER_COMMIT để quyết định transaction tạo order thành công hay không. Đơn hàng đã commit; nếu gửi email lỗi, cần retry/đối soát hoặc ghi trạng thái thông báo thất bại.

Với async listener, cấu hình AsyncUncaughtExceptionHandler hoặc cơ chế quan sát task failure. Nếu dùng Future/CompletableFuture, caller cần theo dõi completion theo contract. Không nuốt exception khiến công việc thất bại mà không có metric hoặc retry.

## 21. Kiểm thử phase và thứ tự thực thi

Kiểm thử event/transaction cần xác minh thời điểm, không chỉ xác minh listener có được gọi:

- Commit thành công thì AFTER_COMMIT listener được gọi.
- Rollback thì AFTER_COMMIT listener không được gọi.
- BEFORE_COMMIT chạy trước commit và exception có thể rollback transaction.
- AFTER_ROLLBACK chỉ chạy khi rollback.
- Không có transaction thì transactional listener mặc định không chạy nếu fallbackExecution=false.
- Listener async không được giả định chia sẻ transaction hoặc completion order với publisher.
- Duplicate event không tạo tác dụng phụ trùng.
- Outbox row và aggregate được commit/rollback cùng nhau.

Ví dụ kiểm thử với TransactionTemplate:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Instant;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.transaction.support.TransactionTemplate;

AtomicInteger handled = new AtomicInteger();

TransactionTemplate tx = new TransactionTemplate(transactionManager);
tx.executeWithoutResult(status -> {
    eventPublisher.publishEvent(new OrderPlaced(
        UUID.randomUUID(), orderId, 1L, Instant.now(), customerId
    ));
    assertEquals(0, handled.get());
});

assertEquals(1, handled.get());
~~~

Đoạn test giả định listener AFTER_COMMIT tăng handled và transaction manager đã được cấu hình. Test rollback riêng có thể gọi status.setRollbackOnly() rồi xác nhận handled không tăng.

Với async listener, dùng CountDownLatch, Awaitility hoặc completion handle có deadline để đồng bộ test. Tránh Thread.sleep cố định vì nó không chứng minh task đã hoàn tất và thường gây flaky test.

## 22. Kiểm thử outbox và crash window

Outbox cần kiểm thử ở mức integration với database tương thích:

1. Lưu aggregate và outbox row trong cùng transaction rồi commit.
2. Buộc transaction rollback và xác nhận cả hai không tồn tại.
3. Publish event thành công nhưng giả lập dispatcher crash trước khi mark sent; xác nhận event có thể được gửi lại.
4. Gửi lại cùng eventId và xác nhận consumer không tạo tác dụng phụ trùng.
5. Kiểm tra lease/lock để hai dispatcher không xử lý cùng row ngoài semantics cho phép.
6. Kiểm tra retry, dead-letter và cảnh báo khi row tồn tại quá lâu.

Test với fake repository có thể xác minh logic mapping, nhưng không chứng minh atomicity của database transaction. Cần integration test với transaction manager và database thực tế hoặc môi trường tương thích.

## 23. Reactive transaction khác imperative transaction

Trong Spring imperative transaction, context thường gắn với thread. Trong reactive transaction, context được truyền qua Reactor Context thay vì dựa vào ThreadLocal thông thường. Vì vậy, không nên chuyển reactive work sang thread tùy ý rồi kỳ vọng transaction context tự còn nguyên.

Với reactive flow, giữ chuỗi Publisher trong pipeline và dùng reactive transaction operator phù hợp. Khi công bố transactional event trong reactive transaction, cần dùng cơ chế hỗ trợ context của phiên bản Spring đang dùng, chẳng hạn TransactionalEventPublisher khi phù hợp. Không giả định cách dùng ApplicationEventPublisher trong imperative transaction tự động áp dụng y hệt cho reactive transaction.

Đây là điểm cần kiểm tra theo phiên bản Spring và transaction manager cụ thể. Nếu ứng dụng không dùng reactive transaction, không cần thêm reactive abstraction vào thiết kế chỉ vì event listener có thể async.

## 24. Chọn cơ chế theo yêu cầu độ tin cậy

| Yêu cầu | Cơ chế phù hợp | Giới hạn cần hiểu |
| --- | --- | --- |
| Listener nội bộ, nhẹ, chấp nhận chạy cùng thread | @EventListener | Có thể chạy trước commit |
| Chỉ xử lý sau commit trong cùng process | @TransactionalEventListener(AFTER_COMMIT) | Callback không bền vững qua crash |
| Công việc độc lập, không cần caller chờ | Async listener/executor | Không có ordering/completion guarantee mặc định |
| Không được mất thông điệp sau khi dữ liệu commit | Transactional outbox + dispatcher | Thường at-least-once, cần idempotency |
| Cần workflow nhiều bước và trạng thái lâu dài | Durable workflow/message broker | Cần quản lý retry, timeout, compensation và observability |

Không dùng event bus trong process để thay message broker khi cần giao tiếp giữa service độc lập. Spring application event thường là cơ chế nội bộ trong một ApplicationContext, không tự cung cấp durability, replay, partition ordering hoặc delivery acknowledgment.

## 25. Anti-pattern thường gặp

**Cho rằng publishEvent là async:** listener mặc định thường chạy đồng bộ. Xác minh multicaster và executor.

**Phát event thành công trước commit rồi gọi HTTP:** side effect có thể xảy ra dù transaction rollback. Dùng AFTER_COMMIT hoặc outbox theo yêu cầu độ tin cậy.

**Cho rằng AFTER_COMMIT không thể mất event:** process có thể crash sau commit trước callback. Dùng outbox nếu cần bền vững.

**Ghi database trong AFTER_COMMIT mà không có transaction mới:** thao tác ghi có thể không được commit như mong muốn. Gọi service REQUIRES_NEW qua proxy khi cần.

**Dựa vào @Order để điều phối nghiệp vụ:** thứ tự gọi listener không bảo đảm async completion order hoặc rollback side effect. Dùng workflow rõ ràng.

**Giả định event được giao đúng một lần:** retry và crash có thể tạo duplicate. Dùng event ID và consumer idempotency.

**Không mang version/sequence:** consumer khó phát hiện event đảo thứ tự hoặc bị thiếu. Thêm aggregate version khi ordering có ý nghĩa.

**Dùng entity mutable làm event payload:** consumer có thể nhìn thấy dữ liệu thay đổi hoặc proxy persistence. Dùng event DTO bất biến.

**Dùng một executor không giới hạn:** backlog tăng vô hạn khi consumer chậm. Giới hạn thread, queue và overload policy.

**Nuốt exception của async listener:** tác vụ thất bại mà không có tín hiệu. Có retry, logging, metric hoặc dead-letter theo contract.

## 26. Quy trình phân tích event, transaction và execution order

Khi thiết kế một event flow, hãy đi theo trình tự:

1. **Xác định semantics:** event mô tả sự thật nào đã xảy ra và ai sở hữu contract?
2. **Xác định nguồn dữ liệu chuẩn:** aggregate hoặc transaction nào làm cho sự kiện trở thành đúng?
3. **Vẽ timeline:** ghi thứ tự save, publish, commit, listener invocation và external side effect.
4. **Chọn phase:** BEFORE_COMMIT, AFTER_COMMIT, AFTER_ROLLBACK hoặc AFTER_COMPLETION theo semantics.
5. **Chọn execution mode:** synchronous hay asynchronous; ghi rõ thread và transaction context.
6. **Xác định ordering:** event có cần tuần tự theo aggregate hoặc workflow không?
7. **Đánh giá failure window:** process crash, listener exception, timeout, duplicate hoặc rollback có thể xảy ra ở đâu?
8. **Chọn durability:** in-process listener đủ hay cần transactional outbox/broker?
9. **Thiết kế idempotency:** xác định event ID, unique key và cách consumer ghi nhận đã xử lý.
10. **Kiểm thử:** commit/rollback phases, ordering, async completion, duplicate và outbox atomicity.
11. **Quan sát vận hành:** theo dõi listener duration, failures, queue depth, outbox age và retry count.

Với mỗi bước, ghi rõ điều gì được bảo đảm và điều gì chỉ là best-effort. Đừng để caller phải suy đoán từ tên annotation.

## 27. Checklist tự đánh giá

Trước khi phát hành event flow, hãy xác nhận:

- [ ] Event mô tả một sự kiện đã xảy ra và có contract bất biến.
- [ ] Command, query và event được phân biệt đúng.
- [ ] Domain không phụ thuộc trực tiếp Spring event publisher.
- [ ] Event có ID và aggregate version nếu cần deduplication/ordering.
- [ ] Payload không chứa entity/ORM proxy hoặc secret không cần thiết.
- [ ] Transaction boundary và thời điểm commit đã được xác định.
- [ ] Phase của transactional listener phù hợp với semantics.
- [ ] Đã hiểu listener đồng bộ hay async và thread nào thực thi.
- [ ] Không dựa vào @Order để bảo đảm async completion order.
- [ ] Ghi dữ liệu sau commit dùng transaction mới khi cần.
- [ ] Tác dụng phụ bên ngoài không chạy trước commit nếu không có compensation.
- [ ] Outbox được dùng khi yêu cầu event không được mất sau commit.
- [ ] Consumer idempotent và có cách xử lý duplicate.
- [ ] Ordering theo aggregate có version/partition hoặc cơ chế phù hợp.
- [ ] Exception, retry, dead-letter và task rejection được quan sát.
- [ ] Test bao phủ commit, rollback, phase, async, duplicate và crash window.

## 28. Kết luận

Sự kiện ứng dụng giúp producer và consumer cộng tác qua một contract thay vì gọi trực tiếp nhau, nhưng event không tự quyết định transaction, durability hay execution order. Trong Spring, publishEvent thường dispatch đồng bộ theo cấu hình mặc định; @TransactionalEventListener cho phép gắn xử lý với phase của transaction; @Async chuyển công việc sang executor nhưng không mang theo transaction imperative hoặc bảo đảm thứ tự hoàn tất.

Hãy chọn phase dựa trên semantics: BEFORE_COMMIT cho công việc thuộc transaction hiện tại, AFTER_COMMIT cho phản ứng với dữ liệu đã commit, và AFTER_ROLLBACK/AFTER_COMPLETION cho xử lý hậu transaction. Khi event phải được giao bền vững, transactional outbox cùng consumer idempotent đáng tin cậy hơn callback trong bộ nhớ. Ghi rõ timeline, ordering guarantee, retry và failure window rồi kiểm thử chúng ở ranh giới phù hợp để thay đổi implementation không làm thay đổi hành vi cộng tác ngoài ý muốn.
