# Cho rằng dependency injection tự bảo đảm liên kết lỏng

Dependency Injection (DI) là kỹ thuật cung cấp dependency từ bên ngoài một thành phần, thay vì để thành phần tự tạo hoặc tự tìm dependency đó. DI làm rõ cách khởi tạo, hỗ trợ thay implementation và giúp kiểm thử dễ hơn. Tuy nhiên, **được inject không đồng nghĩa với liên kết lỏng**. Một class vẫn có thể phụ thuộc chặt vào implementation cụ thể, API bị rò chi tiết hạ tầng, trạng thái dùng chung hoặc một chuỗi tương tác dễ vỡ dù mọi dependency đều được truyền qua constructor.

DI giải quyết câu hỏi “ai cung cấp object mà thành phần cần?”. Thiết kế liên kết lỏng còn phải trả lời “thành phần cần biết điều gì về object đó?”, “hợp đồng thuộc về ai?”, “những giả định nào phải giữ đúng?” và “thay đổi implementation có lan sang consumer không?”. Nếu chỉ chuyển `new ConcreteClass()` thành `constructor(ConcreteClass dependency)`, điểm khởi tạo đã được chuyển ra ngoài nhưng coupling kiểu dữ liệu và semantics vẫn còn nguyên.

Trong module thiết kế thành phần liên kết lỏng, DI là một công cụ hỗ trợ Dependency Inversion, encapsulation và kiểm thử ranh giới. Bài học này phân biệt các khái niệm đó, nhận diện những trường hợp DI tạo cảm giác linh hoạt nhưng vẫn để lộ implementation, và trình bày cách thiết kế hợp đồng ổn định để thay đổi triển khai ít tác động dây chuyền.

## 1. DI làm gì và không làm gì?

Một class có dependency khi nó cần cộng tác với một thành phần khác để thực hiện trách nhiệm. DI cung cấp dependency từ bên ngoài qua constructor, method hoặc tham số. Cách này giúp consumer không phải tự khởi tạo collaborator và cho phép composition root chọn implementation.

DI có thể cải thiện:

- **Khả năng thay thế khi khởi tạo:** composition root có thể chọn implementation khác theo môi trường.
- **Khả năng kiểm thử:** test có thể truyền fake hoặc stub thay cho dependency thật.
- **Tính minh bạch:** constructor cho biết những collaborator bắt buộc để object hoạt động.
- **Quản lý vòng đời:** container hoặc composition root có thể quyết định scope và cleanup.

DI tự nó không bảo đảm:

- Consumer chỉ phụ thuộc hợp đồng nhỏ và ổn định.
- Hợp đồng không làm lộ kiểu dữ liệu, exception hoặc annotation của hạ tầng.
- Dependency direction tuân theo Dependency Inversion Principle (DIP).
- Các module có thể được biên dịch, triển khai hoặc thay đổi độc lập.
- Trạng thái được cô lập, thread-safe hoặc có owner rõ ràng.
- Giao tiếp không phụ thuộc thứ tự, thời gian hoặc side effect ngầm.
- Test chỉ kiểm tra hành vi công khai thay vì cấu trúc implementation.

Vì vậy, DI là cơ chế lắp ráp object graph. Chất lượng liên kết phụ thuộc vào abstraction, hợp đồng, ownership, data flow và các giả định giữa những object được lắp ráp.

## 2. Constructor injection một class cụ thể vẫn tạo coupling

Ví dụ sau dùng constructor injection, nhưng `OrderService` vẫn phụ thuộc trực tiếp vào `JdbcOrderRepository`:

```java
public final class OrderService {
    private final JdbcOrderRepository orders;

    public OrderService(JdbcOrderRepository orders) {
        this.orders = orders;
    }

    public void save(Order order) {
        orders.insert(order);
    }
}
```

Một DI container có thể tạo object graph này:

```java
@Bean
OrderService orderService(JdbcOrderRepository repository) {
    return new OrderService(repository);
}
```

Việc tạo repository đã được chuyển ra ngoài, nhưng consumer vẫn biết kiểu JDBC cụ thể và method `insert` của nó. Nếu thay JDBC bằng remote service hoặc document database, chữ ký constructor, test và có thể cả logic của `OrderService` phải thay đổi.

DI đã tách **construction** khỏi **use**, nhưng chưa tách consumer khỏi **implementation contract**. Để giảm coupling, cần xác định đúng nhu cầu của consumer và đặt hợp đồng phù hợp ở ranh giới mà consumer sở hữu.

## 3. Dùng port theo nhu cầu của consumer

Nếu application service chỉ cần lưu đơn, hãy định nghĩa hợp đồng diễn đạt hành vi đó:

```java
public interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(OrderId id);
}
```

Application service phụ thuộc vào port:

```java
public final class OrderService {
    private final OrderRepository orders;

    public OrderService(OrderRepository orders) {
        this.orders = Objects.requireNonNull(orders);
    }

    public void save(Order order) {
        orders.save(order);
    }
}
```

Adapter hạ tầng triển khai port:

```java
public final class JdbcOrderRepository implements OrderRepository {
    private final DataSource dataSource;

    public JdbcOrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    @Override
    public void save(Order order) {
        // Chuyển Order thành câu lệnh JDBC và lưu dữ liệu.
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        // Đọc dữ liệu JDBC và ánh xạ thành Order.
        return Optional.empty();
    }
}
```

Giờ application chỉ biết `OrderRepository`, `Order` và `OrderId`. JDBC, SQL, `DataSource` và mapping nằm trong adapter. Nếu thay implementation, consumer vẫn có thể giữ nguyên miễn là adapter mới đáp ứng cùng hợp đồng.

Port không nên chỉ đổi tên class cụ thể thành interface nhưng vẫn giữ nguyên toàn bộ API hạ tầng. Hợp đồng cần được thiết kế từ nhu cầu nghiệp vụ của consumer.

## 4. Interface không tự động là abstraction tốt

Một interface có thể vẫn làm lộ implementation:

```java
public interface OrderRepository {
    JdbcTemplate jdbcTemplate();
    EntityManager entityManager();
    List<OrderEntity> findEntities(String sql);
}
```

Tên interface nghe có vẻ tổng quát, nhưng consumer vẫn phải biết Spring JDBC, JPA entity và SQL. Implementation khác khó đáp ứng hợp đồng mà không giả lập những khái niệm của công nghệ cũ.

Một hợp đồng phù hợp hơn có thể là:

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

Hợp đồng nên dùng kiểu dữ liệu thuộc domain/application, công bố semantics của kết quả và giữ chi tiết mapping bên trong adapter. Interface chỉ có ích khi nó biểu diễn một ranh giới có ý nghĩa và cho phép consumer cộng tác mà không biết chi tiết không cần thiết.

## 5. Phân biệt DI với Dependency Inversion Principle

Hai khái niệm liên quan nhưng không đồng nghĩa:

| Khái niệm | Câu hỏi chính | Điều nó cung cấp |
|---|---|---|
| Dependency Injection | Ai cung cấp dependency cho object? | Cơ chế truyền object từ bên ngoài |
| Dependency Inversion Principle | Module nào phụ thuộc vào module nào và abstraction thuộc về đâu? | Quy tắc tổ chức hướng phụ thuộc |
| Loose coupling | Consumer cần biết và giả định bao nhiêu về collaborator? | Mục tiêu giảm tác động dây chuyền |
| Encapsulation | Chi tiết nào được giữ bên trong thành phần? | Giới hạn bề mặt kiến thức và quyền truy cập |

Có thể inject một implementation cụ thể mà không đảo hướng phụ thuộc. Có thể tạo interface nhưng đặt interface trong module hạ tầng, khiến module nghiệp vụ vẫn phụ thuộc vào module triển khai. Có thể áp dụng DIP nhưng tạo một abstraction quá rộng, khó sử dụng và vẫn chứa nhiều giả định.

DI hỗ trợ DIP khi composition root lắp implementation ở rìa, còn module chính sách phụ thuộc vào abstraction ổn định mà nó cần. Mục tiêu không phải tạo interface cho mọi class, mà là đặt đúng hợp đồng tại ranh giới có khả năng thay đổi độc lập.

## 6. Đặt abstraction ở phía chính sách cần nó

Giả sử application cần gửi thông báo sau khi đơn được xác nhận. Nếu interface được định nghĩa trong module email infrastructure và application import nó, hướng phụ thuộc vẫn đi từ chính sách tới chi tiết triển khai.

Một cấu trúc có thể là:

```text
orders-domain
  Order
  OrderConfirmed

orders-application
  ConfirmOrderService
  NotificationPort

orders-adapters
  SmtpNotificationAdapter
  PushNotificationAdapter

orders-bootstrap
  ApplicationConfiguration
```

`NotificationPort` thuộc application vì nó diễn đạt nhu cầu của use case. Adapter email hoặc push phụ thuộc vào port để triển khai. Bootstrap biết cả hai phía để lắp ráp.

```java
// orders-application
public interface NotificationPort {
    void sendOrderConfirmed(OrderConfirmation confirmation);
}

// orders-application
public final class ConfirmOrderService {
    private final NotificationPort notifications;

    public ConfirmOrderService(NotificationPort notifications) {
        this.notifications = notifications;
    }
}

// orders-adapters
public final class SmtpNotificationAdapter implements NotificationPort {
    private final SmtpClient smtp;

    public SmtpNotificationAdapter(SmtpClient smtp) {
        this.smtp = smtp;
    }

    @Override
    public void sendOrderConfirmed(OrderConfirmation confirmation) {
        // Chuyển confirmation sang email và gửi qua SMTP.
    }
}
```

Application không cần biết SMTP, template engine hoặc SDK email. Adapter có thể thay đổi các chi tiết đó miễn là vẫn thực hiện đúng hợp đồng `NotificationPort`.

## 7. Composition root là nơi chọn implementation

DI container hoặc composition root nên tập trung việc tạo và nối object graph. Ví dụ với Java thuần:

```java
DataSource dataSource = createDataSource(configuration);
OrderRepository orders = new JdbcOrderRepository(dataSource);
PaymentPort payments = new VendorPaymentAdapter(createPaymentClient(configuration));

PlaceOrderService placeOrder = new PlaceOrderService(orders, payments);
```

`PlaceOrderService` chỉ nhận port. Composition root biết implementation cụ thể vì nó chịu trách nhiệm chọn adapter và scope. Đây là nơi hợp lý để đọc cấu hình, khởi tạo client, chọn implementation theo môi trường và quản lý shutdown.

Nếu service tự gọi `ApplicationContext.getBean(...)`, `Injector.getInstance(...)` hoặc một global registry để lấy dependency, nó đang dùng Service Locator. Dependency trở nên ẩn trong thân hàm và chữ ký constructor không còn cho biết object cần gì.

## 8. Service Locator không phải DI tường minh

Ví dụ:

```java
public final class PlaceOrderService {
    public void place(Order order) {
        OrderRepository orders = ServiceRegistry.get(OrderRepository.class);
        PaymentPort payments = ServiceRegistry.get(PaymentPort.class);
        // Thực hiện use case...
    }
}
```

Service có thể lấy bất kỳ object nào từ registry. Người đọc phải tìm nơi đăng ký, hiểu key, scope và cấu hình runtime mới biết dependency thực sự. Test cũng phải thay đổi registry toàn cục hoặc cài đặt context đặc biệt.

Constructor injection thể hiện dependency rõ hơn:

```java
public final class PlaceOrderService {
    private final OrderRepository orders;
    private final PaymentPort payments;

    public PlaceOrderService(OrderRepository orders, PaymentPort payments) {
        this.orders = Objects.requireNonNull(orders);
        this.payments = Objects.requireNonNull(payments);
    }
}
```

Tuy nhiên, constructor injection chỉ làm rõ các dependency được khai báo. Nếu `PaymentPort` lại gọi global registry, đọc static configuration hoặc phụ thuộc một SDK bị lộ qua DTO, coupling vẫn tồn tại ở các ranh giới khác.

## 9. Hợp đồng có thể bị rò chi tiết qua kiểu dữ liệu

Một interface có thể không nhắc tên vendor trong tên method nhưng vẫn để lộ kiểu vendor:

```java
public interface PaymentPort {
    VendorPaymentResponse charge(VendorPaymentRequest request);
}
```

Consumer phải phụ thuộc SDK vendor để tạo request và đọc response. Khi vendor đổi package, enum hoặc cấu trúc response, mọi consumer bị ảnh hưởng.

Hãy tạo kiểu dữ liệu theo ngôn ngữ của application:

```java
public record ChargeCommand(
    OrderId orderId,
    Money amount,
    String idempotencyKey
) {}

public record ChargeResult(
    ChargeStatus status,
    PaymentReference reference
) {}

public interface PaymentPort {
    ChargeResult charge(ChargeCommand command);
}
```

Adapter chuyển `ChargeCommand` thành request vendor và ánh xạ response vendor về `ChargeResult`. Consumer không phải biết cấu trúc SDK.

Tương tự, tránh để `JdbcEntity`, `EntityManager`, `HttpServletRequest`, `ResponseEntity`, `VendorException` hoặc kiểu transport xuất hiện trong hợp đồng của domain/application nếu chúng không phải một phần có chủ đích của API công khai.

## 10. Interface quá rộng làm tăng số giả định

DI container có thể inject một interface lớn, nhưng consumer vẫn bị gắn với nhiều khả năng không cần dùng:

```java
public interface CustomerPlatform {
    Customer find(String id);
    void save(Customer customer);
    void delete(String id);
    void exportCsv(Path path);
    void synchronizeWithCrm();
    void rebuildSearchIndex();
    void purgeCache();
}
```

Một use case chỉ cần tìm khách hàng lại phải phụ thuộc vào một hợp đồng chứa export, CRM, search và cache. Thay đổi một phần không liên quan có thể buộc tất cả consumer compile lại hoặc kiểm thử lại.

Tách interface theo vai trò của consumer:

```java
public interface CustomerReader {
    Optional<Customer> findById(CustomerId id);
}

public interface CustomerWriter {
    void save(Customer customer);
}
```

Interface Segregation Principle giúp mỗi consumer chỉ phụ thuộc những thao tác cần thiết. Không nên tách máy móc thành interface một method nếu chúng không đại diện cho vai trò hoặc hợp đồng độc lập; hãy chia theo nhu cầu thực tế của consumer.

## 11. Abstraction giả tạo vẫn tạo coupling

Một interface như `Repository<T, ID>` có thể hữu ích cho CRUD phổ biến, nhưng nếu mọi use case phải truyền tên bảng, câu SQL hoặc tên cột, abstraction chỉ che giấu cú pháp chứ không che giấu schema.

Ví dụ:

```java
public interface GenericRepository {
    List<Map<String, Object>> query(String table, String whereClause);
}
```

Consumer vẫn phải biết bảng, cột, kiểu dữ liệu và cú pháp truy vấn. Một abstraction tốt hơn mô tả hành vi có ý nghĩa:

```java
public interface OverdueInvoiceReader {
    List<InvoiceSummary> findOverdueInvoices(LocalDate asOfDate);
}
```

Hợp đồng này diễn đạt nhu cầu của use case, cho phép adapter dùng SQL, API hoặc cache mà không bắt consumer biết cách truy vấn.

## 12. Inject không giải quyết shared mutable state

Một singleton mutable được inject vào nhiều request vẫn là trạng thái dùng chung:

```java
public final class CurrentUserContext {
    private String userId;

    public void setUserId(String userId) {
        this.userId = userId;
    }

    public String getUserId() {
        return userId;
    }
}
```

Nếu DI container tạo một instance duy nhất và inject vào nhiều service/request, một request có thể ghi đè user ID của request khác. Việc inject chỉ làm object được cung cấp rõ ràng; nó không quyết định state có an toàn khi chia sẻ hay không.

Nếu context thuộc request, hãy dùng request scope được framework hỗ trợ hoặc truyền context tường minh qua use case. Nếu object application-scoped cần state dùng chung, xác định quyền ghi, đồng bộ hóa, consistency và cleanup.

## 13. Scope của container có thể tạo coupling về vòng đời

Các scope như singleton, request, session hoặc prototype ảnh hưởng tới cách object được chia sẻ. Chọn scope không phù hợp có thể làm dependency bị giữ lâu hơn mong muốn, rò state hoặc dùng resource đã đóng.

| Scope | Trường hợp thường phù hợp | Rủi ro nếu chọn sai |
|---|---|---|
| Singleton/application | Service stateless, immutable configuration, thread-safe client | Mutable state bị chia sẻ giữa request |
| Request | Context và dữ liệu chỉ thuộc một request | Dependency bị giữ ngoài request nếu capture vào singleton |
| Session | Trạng thái phiên có owner và expiration rõ | Dữ liệu tồn tại lâu, khó thu hồi hoặc rò giữa người dùng |
| Prototype/transient | Object ngắn hạn, có state riêng cho operation | Resource không được owner đóng nếu tạo tùy tiện |

Một singleton có thể phụ thuộc request-scoped object. Container thường cần proxy hoặc provider để phân giải đúng instance theo request. Nếu singleton giữ trực tiếp một instance request-scoped đã được tạo ở startup, scope có thể bị phá vỡ.

Đối với resource như HTTP client, executor hoặc connection pool, cần xác định ai tạo và ai đóng. Không để mỗi consumer tự đóng một dependency dùng chung. Owner lifecycle thường là composition root hoặc container shutdown callback.

## 14. DI không tự loại bỏ temporal coupling

Hai thành phần có thể được inject qua interface nhưng vẫn phải gọi theo thứ tự cứng:

```java
public final class CheckoutService {
    private final InventoryPort inventory;
    private final PaymentPort payment;

    public CheckoutService(InventoryPort inventory, PaymentPort payment) {
        this.inventory = inventory;
        this.payment = payment;
    }

    public void checkout(Order order) {
        inventory.reserve(order);
        payment.charge(order);
        inventory.confirm(order);
    }
}
```

Nếu `payment.charge` thất bại sau khi inventory đã reserve, hệ thống cần hủy reservation hoặc tiếp tục workflow có trạng thái. Nếu `confirm` phải được gọi chỉ sau khi payment đã capture, đó là một giả định về thứ tự và failure semantics. DI không xử lý transaction phân tán, retry, timeout hoặc compensation.

Hãy mô hình hóa workflow và trạng thái chuyển tiếp, xác định hành vi khi mỗi bước thất bại, và dùng event/process manager hoặc saga khi quy trình phân tán yêu cầu. Không nên coi việc inject các port là bằng chứng rằng các thành phần độc lập về thời gian.

## 15. DI không sửa được data coupling

Nếu nhiều consumer cùng dùng một entity hoặc DTO chứa toàn bộ cấu trúc nội bộ, họ vẫn phụ thuộc vào schema của nhau:

```java
public final class CustomerEntity {
    public String id;
    public String passwordHash;
    public String internalRiskScore;
    public String billingTableKey;
    public String status;
}
```

Inject `CustomerRepository` trả `CustomerEntity` khiến consumer biết các field persistence và có thể vô tình sửa dữ liệu không thuộc trách nhiệm.

Hãy trả về model hoặc view phù hợp với consumer:

```java
public record CustomerProfile(
    CustomerId id,
    String displayName,
    CustomerStatus status
) {}

public interface CustomerProfileReader {
    Optional<CustomerProfile> findProfile(CustomerId id);
}
```

Adapter ánh xạ entity lưu trữ sang `CustomerProfile`. Consumer chỉ biết dữ liệu cần thiết. Với thao tác ghi, dùng command hoặc method có ngữ nghĩa để giới hạn field được phép thay đổi.

## 16. DI không tự bảo vệ hướng phụ thuộc ở cấp module

Một module application có thể inject interface `PaymentPort` nhưng vẫn import module adapters để lấy interface đó. Khi đó build graph vẫn đi từ application tới infrastructure.

Ví dụ hướng không mong muốn:

```text
orders-application ---> payment-adapters
```

Hướng phụ thuộc phù hợp hơn:

```text
payment-adapters ---> orders-application (port)
orders-bootstrap ---> orders-application
orders-bootstrap ---> payment-adapters
```

Application sở hữu port; adapter phụ thuộc vào application để triển khai; bootstrap lắp ráp cả hai. Kiểm tra import, build dependencies và architecture test để bảo vệ hướng này.

## 17. Kiểm thử thay thế implementation thay vì chỉ kiểm thử wiring

Một test khởi động DI container và xác minh bean đã được inject chỉ chứng minh wiring hoạt động. Nó chưa chứng minh consumer độc lập với implementation.

Hãy kiểm tra use case với fake port:

```java
final class InMemoryOrderRepository implements OrderRepository {
    private final Map<OrderId, Order> stored = new HashMap<>();

    @Override
    public void save(Order order) {
        stored.put(order.id(), order);
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return Optional.ofNullable(stored.get(id));
    }
}
```

```java
@Test
void orderServiceWorksWithAnAlternativeRepository() {
    OrderRepository repository = new InMemoryOrderRepository();
    OrderService service = new OrderService(repository);

    Order order = anOrder().build();
    service.save(order);

    assertEquals(Optional.of(order), repository.findById(order.id()));
}
```

Test cho thấy consumer dùng được một implementation khác qua cùng hợp đồng. Tuy nhiên, một fake chỉ chứng minh khả năng thay thế ở compile-time và một phần hành vi. Cần contract test để xác minh các implementation thật tuân theo cùng semantics, ví dụ không tìm thấy trả empty, save có transaction phù hợp và dữ liệu được ánh xạ đúng.

## 18. Kiểm thử hợp đồng và ranh giới adapter

Với mỗi port quan trọng, xác định các cam kết mà consumer dựa vào:

- Input validation và đơn vị dữ liệu.
- Kết quả thành công, từ chối và không tìm thấy.
- Exception hoặc lỗi nghiệp vụ được công bố.
- Timeout, retry và idempotency nếu có side effect.
- Transaction và consistency.
- Quyền sở hữu dữ liệu và khả năng mutation.

Chạy cùng contract test cho fake/in-memory implementation và adapter hạ tầng khi có thể. Integration test riêng xác minh JDBC, HTTP hoặc broker thực sự hoạt động. Không mock mọi method nội bộ rồi kết luận rằng hợp đồng đã được bảo vệ.

## 19. Những dấu hiệu DI đang che giấu coupling

| Dấu hiệu | Vấn đề thực tế | Hướng xử lý |
|---|---|---|
| Constructor nhận class `Jdbc...`, `Http...`, `Vendor...` | Consumer phụ thuộc implementation cụ thể | Định nghĩa port theo nhu cầu consumer |
| Interface trả kiểu SDK hoặc ORM | Chi tiết triển khai rò qua hợp đồng | Dùng DTO/domain type và mapping trong adapter |
| Interface có nhiều thao tác không liên quan | Consumer phụ thuộc API quá rộng | Tách theo vai trò và Interface Segregation |
| Service gọi container/registry để lấy bean | Dependency ẩn, Service Locator | Dùng constructor injection |
| Interface nằm trong module hạ tầng | Hướng phụ thuộc vẫn hướng ra ngoài | Đặt port ở phía chính sách cần nó |
| Singleton giữ request/user state | Trạng thái dùng chung không an toàn | Request scope hoặc truyền context tường minh |
| Nhiều port vẫn phải gọi theo thứ tự cứng | Temporal coupling và workflow failure | Mô hình hóa state, timeout và compensation |
| Mọi consumer dùng chung persistence entity | Data coupling và bề mặt mutation lớn | Dùng model/command theo nhu cầu consumer |
| Test chỉ khởi động container | Chỉ kiểm tra wiring | Test use case với fake và contract test |
| Thay adapter vẫn phải sửa nhiều consumer | Hợp đồng chưa cô lập đủ chi tiết | Tìm assumptions, schema leakage và shared state |

Một dấu hiệu đơn lẻ chưa đủ kết luận thiết kế sai. Hãy xem xét trách nhiệm, ownership, phạm vi thay đổi và chi phí của abstraction trước khi refactor.

## 20. Quy trình đánh giá DI có thực sự hỗ trợ liên kết lỏng

Khi review một class hoặc module, thực hiện theo trình tự:

1. **Liệt kê dependency.** Ghi các constructor parameter, method parameter, global lookup và dependency được tạo bên trong.
2. **Phân loại dependency.** Domain abstraction, application port, framework, persistence, transport, SDK hay shared state?
3. **Kiểm tra hợp đồng.** Consumer phải biết kiểu, field, exception, thứ tự và semantics nào?
4. **Kiểm tra ownership.** Abstraction thuộc module nào và ai có quyền thay đổi nó?
5. **Kiểm tra hướng phụ thuộc.** Build graph và import có hướng vào chính sách không?
6. **Kiểm tra scope.** Dependency được chia sẻ trong request, job hay application? Có thread-safe và cleanup đúng không?
7. **Kiểm tra workflow.** Có giả định về thứ tự, timeout, retry hoặc compensation không?
8. **Thử thay implementation.** Tạo fake hoặc adapter thứ hai mà không sửa consumer.
9. **Kiểm tra contract.** Các implementation có cùng đáp ứng semantics đã công bố không?
10. **Đánh giá chi phí.** Abstraction giảm kiến thức và tác động thay đổi nhiều hơn chi phí indirection không?

## 21. Ví dụ tổng hợp: từ DI hình thức tới ranh giới rõ

Thiết kế ban đầu inject một client cụ thể:

```java
public final class RefundService {
    private final VendorRefundClient client;

    public RefundService(VendorRefundClient client) {
        this.client = client;
    }

    public VendorRefundResponse refund(VendorRefundRequest request) {
        return client.refund(request);
    }
}
```

Đây là DI nhưng consumer vẫn phụ thuộc SDK và request/response vendor. Refactor bằng port theo ngôn ngữ application:

```java
public record RefundCommand(
    OrderId orderId,
    Money amount,
    String idempotencyKey
) {}

public record RefundResult(
    RefundStatus status,
    RefundReference reference
) {}

public interface RefundPort {
    RefundResult refund(RefundCommand command);
}

public final class RefundService {
    private final RefundPort refunds;

    public RefundService(RefundPort refunds) {
        this.refunds = Objects.requireNonNull(refunds);
    }

    public RefundResult refundOrder(OrderId orderId, Money amount, String key) {
        return refunds.refund(new RefundCommand(orderId, amount, key));
    }
}
```

Adapter chịu trách nhiệm chuyển đổi sang SDK vendor:

```java
public final class VendorRefundAdapter implements RefundPort {
    private final VendorRefundClient client;

    public VendorRefundAdapter(VendorRefundClient client) {
        this.client = client;
    }

    @Override
    public RefundResult refund(RefundCommand command) {
        VendorRefundRequest request = mapRequest(command);
        VendorRefundResponse response = client.refund(request);
        return mapResult(response);
    }
}
```

Composition root chọn implementation:

```java
RefundPort refunds = new VendorRefundAdapter(createVendorClient(settings));
RefundService refundService = new RefundService(refunds);
```

Sau refactor, application không cần biết SDK, mapping hoặc transport. Adapter vẫn chịu trách nhiệm giữ hợp đồng vendor và cần test riêng. Nếu provider đổi, thay đổi tập trung ở adapter miễn là semantics của `RefundPort` không đổi.

## 22. Checklist tự đánh giá

- Dependency được inject có phải là abstraction phù hợp hay vẫn là class triển khai cụ thể?
- Hợp đồng có để lộ kiểu framework, ORM, transport hoặc SDK vendor không?
- Port có thuộc phía consumer/chính sách cần nó không?
- Interface có nhỏ và tập trung vào một vai trò có ý nghĩa không?
- Consumer có dùng Service Locator hoặc global registry không?
- Scope của dependency có phù hợp với request, job và application lifecycle không?
- Shared mutable state có owner, concurrency policy và quyền ghi rõ ràng không?
- Có temporal coupling, thứ tự gọi hoặc failure semantics chưa được mô tả không?
- Consumer có phụ thuộc persistence entity hoặc object graph nội bộ không?
- Build graph có giữ đúng hướng từ adapter vào port không?
- Test có chạy consumer với implementation thay thế không?
- Contract test có xác minh semantics của từng adapter không?
- Việc thay implementation có làm consumer phải sửa hoặc release đồng thời không?
- Abstraction mang lại lợi ích thực tế lớn hơn chi phí indirection không?

## Kết luận

Dependency injection chỉ bảo đảm dependency được cung cấp từ bên ngoài; nó không tự làm hợp đồng nhỏ, ổn định hoặc độc lập với implementation. Constructor có thể nhận class JDBC cụ thể, interface có thể để lộ SDK, singleton có thể chia sẻ mutable state và các port vẫn có thể bị ràng buộc bởi thứ tự gọi hoặc schema nội bộ. Để DI hỗ trợ liên kết lỏng, hãy đặt port theo nhu cầu của consumer, giữ kiểu dữ liệu và semantics ở mức nghiệp vụ, để adapter cô lập hạ tầng, lắp ráp tại composition root và bảo vệ hợp đồng bằng test. Đánh giá thành công qua khả năng thay implementation mà consumer vẫn giữ nguyên và qua mức độ các giả định triển khai được giới hạn tại đúng ranh giới.
