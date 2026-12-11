# Giới hạn phụ thuộc vào annotation và API framework

## Mục tiêu

Java và Spring cung cấp nhiều tiện ích để xây dựng ứng dụng: dependency injection, quản lý giao dịch, web endpoint, persistence, validation, serialization và cấu hình. Annotation như @Service, @Transactional, @Entity và @RestController giúp giảm mã lặp, nhưng cũng là một dạng phụ thuộc. Khi annotation và API framework xuất hiện xuyên suốt domain model, hợp đồng ứng dụng và logic nghiệp vụ, thiết kế có thể bị khóa vào một công nghệ cụ thể.

Mục tiêu không phải cấm mọi annotation. Mục tiêu là đặt phụ thuộc framework ở nơi chúng phục vụ tích hợp và wiring rõ ràng, thường là composition root, adapter và lớp giao tiếp. Domain và hợp đồng ứng dụng nên thể hiện quy tắc, dữ liệu và khả năng mà hệ thống cần, không buộc consumer hiểu cách Spring khởi tạo hoặc quản lý chúng.

Sau bài học, bạn có thể nhận diện annotation và API framework đang rò rỉ qua ranh giới module; phân biệt domain, application, adapter và composition root; giữ domain model độc lập với Spring; đặt annotation web, persistence, validation và transaction đúng vị trí; dùng constructor injection và port/adapter; kiểm thử logic nghiệp vụ không cần Spring context; và đánh giá ngoại lệ thực dụng mà không tạo abstraction dư thừa.

## 1. Annotation cũng là một phụ thuộc

Annotation trông giống metadata, nhưng framework đọc chúng để quyết định cách khởi tạo, proxy, serialize, validate hoặc lưu đối tượng. Khi một lớp dùng annotation Spring, nó phụ thuộc Spring ở mức compile-time hoặc runtime.

~~~java
@Service
@Transactional
public class OrderService {
    // Business rules and persistence calls
}
~~~

Lớp này phụ thuộc Spring để được phát hiện như một bean và được bọc trong transaction proxy. Nếu đây là application service trong ứng dụng Spring, lựa chọn đó có thể thực dụng. Nhưng nếu logic bên trong cũng truy cập trực tiếp ApplicationContext, Environment, JdbcTemplate hoặc kiểu Spring Data, phụ thuộc đã lan sâu hơn annotation.

Phân biệt ba trường hợp:

- **Phụ thuộc có chủ đích:** lớp ở rìa tích hợp cần framework để nhận HTTP request, ánh xạ entity hoặc cấu hình bean.
- **Phụ thuộc xuyên lớp:** domain object hoặc quy tắc nghiệp vụ nhập kiểu Spring, kế thừa lớp framework hoặc dựa vào lifecycle của framework.
- **Phụ thuộc ẩn:** lớp tự lấy bean từ container, đọc global context hoặc gọi API tĩnh khiến dependency không thể hiện trong constructor.

Một annotation đơn lẻ không tự động làm thiết kế xấu. Cần xem vị trí, vai trò của lớp và chi phí khi thay đổi.

## 2. Phân định các lớp trong ứng dụng Java/Spring

Một cách tổ chức thường dùng là tách ứng dụng thành các vùng trách nhiệm:

~~~mermaid
flowchart TD
    W[Web adapter: Controller, DTO, validation] --> A[Application: use cases and ports]
    A --> D[Domain: entities, value objects, policies]
    A --> P[Outbound ports]
    P --> R[Adapters: JPA, HTTP clients, messaging]
    C[Composition root: Spring configuration] -. wires .-> W
    C -. wires .-> A
    C -. wires .-> R
~~~

- **Domain:** mô hình và quy tắc nghiệp vụ; nên dùng Java thuần khi có thể.
- **Application:** điều phối use case và định nghĩa các port mà use case cần.
- **Adapter:** chuyển đổi giữa hợp đồng ứng dụng và công nghệ bên ngoài như HTTP, JPA, broker hoặc filesystem.
- **Composition root:** tạo và kết nối implementation, thường dùng Spring configuration và dependency injection.
- **Web boundary:** nhận request, xác thực định dạng, ánh xạ DTO và trả response.

Sơ đồ không bắt buộc mọi dự án phải có nhiều module hoặc package riêng. Nó giúp xác định hướng phụ thuộc: framework có thể điều khiển cách adapter được tạo, nhưng quy tắc domain không cần biết Spring tồn tại.

## 3. Giữ domain model độc lập với Spring

Domain model biểu diễn khái niệm và bất biến nghiệp vụ. Nó không nên cần Spring container để tạo hoặc thực thi.

~~~java
public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines;
    private OrderStatus status;

    public Order(OrderId id, List<OrderLine> lines) {
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Order must contain a line");
        }
        this.id = id;
        this.lines = List.copyOf(lines);
        this.status = OrderStatus.DRAFT;
    }

    public void place() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only draft orders can be placed");
        }
        status = OrderStatus.PLACED;
    }

    public OrderId id() {
        return id;
    }
}
~~~

Lớp này không cần @Component, @Autowired, @Entity hoặc ApplicationContext. Nó có thể được tạo trực tiếp trong unit test và giữ bất biến nghiệp vụ ngay cả khi ứng dụng đổi framework.

Dấu hiệu domain bị framework chi phối:

- Entity kế thừa lớp base của framework chỉ để nhận ID hoặc lifecycle.
- Constructor bị giới hạn vì ORM yêu cầu một dạng khởi tạo cụ thể.
- Quy tắc nghiệp vụ chạy trong callback như PrePersist hoặc PostLoad.
- Domain object gọi repository bằng cách lấy bean từ container.
- Value object cần annotation serialization hoặc validation để giữ bất biến.
- Unit test phải khởi động Spring context chỉ để kiểm tra một quy tắc đơn giản.

Không phải dự án nào cũng cần domain model phong phú. Với CRUD đơn giản, dùng JPA entity làm mô hình ứng dụng có thể hợp lý. Khi logic nghiệp vụ cần độc lập, hãy cân nhắc tách mô hình miền khỏi persistence mapping thay vì để ORM quyết định cấu trúc domain.

## 4. Tách JPA entity khỏi domain entity khi có lợi ích thực tế

JPA cung cấp annotation như Entity, Id, Column, OneToMany và yêu cầu mapping theo quy tắc persistence. Nếu domain object dùng trực tiếp các annotation này, nó phải tuân thủ các giới hạn của ORM.

Có thể dùng persistence model riêng:

~~~java
@Entity
@Table(name = "orders")
class OrderJpaEntity {
    @Id
    private UUID id;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    protected OrderJpaEntity() {}

    static OrderJpaEntity fromDomain(Order order) {
        OrderJpaEntity entity = new OrderJpaEntity();
        entity.id = order.id().value();
        entity.status = order.status();
        return entity;
    }

    Order toDomain() {
        return Order.restore(new OrderId(id), status);
    }
}
~~~

Adapter lưu trữ ánh xạ giữa hai mô hình:

~~~java
@Repository
final class JpaOrderRepository implements OrderRepository {
    private final SpringDataOrderRepository data;

    JpaOrderRepository(SpringDataOrderRepository data) {
        this.data = data;
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return data.findById(id.value()).map(OrderJpaEntity::toDomain);
    }

    @Override
    public void save(Order order) {
        data.save(OrderJpaEntity.fromDomain(order));
    }
}
~~~

Hợp đồng thuộc về ứng dụng:

~~~java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
~~~

Application service chỉ biết OrderRepository, không biết JpaRepository, EntityManager hay entity persistence.

Việc tách có chi phí ánh xạ, thêm lớp và có thể cần xử lý quan hệ phức tạp. Nó phù hợp khi domain có quy tắc quan trọng, persistence schema thường thay đổi, nhiều adapter cần dùng cùng mô hình hoặc cần kiểm thử domain độc lập. Với ứng dụng CRUD nhỏ, lợi ích có thể không bù chi phí.

## 5. Đặt annotation Spring ở adapter và composition root

Các annotation thường có vị trí tự nhiên ở rìa ứng dụng:

| Annotation/API | Vị trí thường phù hợp | Lý do |
|---|---|---|
| @RestController, @RequestMapping | Web adapter | Gắn endpoint HTTP với controller |
| @RequestBody, @PathVariable | Web adapter | Ánh xạ giao thức vào request |
| @Entity, @Table, @Column | Persistence adapter | Ánh xạ dữ liệu lưu trữ |
| @Repository | Persistence adapter | Đăng ký adapter với container |
| @Component, @Configuration, @Bean | Composition root hoặc adapter | Tạo và kết nối implementation |
| @KafkaListener | Messaging adapter | Nhận thông điệp từ broker |
| @Scheduled | Adapter/job boundary | Kích hoạt tác vụ theo lịch |
| @Validated | Ranh giới nhận dữ liệu | Kiểm tra đầu vào theo hợp đồng |
| @Transactional | Ranh giới use case hoặc adapter phù hợp | Xác định phạm vi giao dịch |

Một controller có thể dùng Spring mà không làm domain phụ thuộc Spring:

~~~java
@RestController
@RequestMapping("/orders")
final class OrderController {
    private final PlaceOrderUseCase placeOrder;

    OrderController(PlaceOrderUseCase placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping
    OrderResponse place(@Valid @RequestBody PlaceOrderRequest request) {
        OrderResult result = placeOrder.execute(
            new PlaceOrderCommand(request.customerId(), request.lines())
        );
        return OrderResponse.from(result);
    }
}
~~~

Controller chuyển HTTP request thành command ứng dụng. Nó không chứa quy tắc tính tổng tiền hoặc thay đổi trạng thái đơn hàng.

Điểm quan trọng là dependency direction: application không cần import org.springframework chỉ vì web adapter được triển khai bằng Spring.

## 6. Dùng constructor injection và port thay vì Service Locator

Constructor injection làm dependency hiển thị rõ:

~~~java
@Service
final class PlaceOrderService implements PlaceOrderUseCase {
    private final OrderRepository orders;
    private final PaymentPort payments;

    PlaceOrderService(OrderRepository orders, PaymentPort payments) {
        this.orders = orders;
        this.payments = payments;
    }

    @Override
    public OrderResult execute(PlaceOrderCommand command) {
        // Coordinate domain behavior and outbound ports
        return null;
    }
}
~~~

Spring có thể tạo implementation và truyền vào constructor. Application service không cần tự tìm bean:

~~~java
// Avoid hiding dependencies inside the use case
final class PlaceOrderService {
    OrderResult execute(PlaceOrderCommand command) {
        PaymentPort payments =
            ApplicationContextProvider.getBean(PaymentPort.class);
        return null;
    }
}
~~~

Service Locator làm dependency ẩn, buộc test thiết lập container hoặc global state và khiến việc hiểu constructor không còn đủ để biết lớp cần gì.

Một port nên diễn đạt khả năng mà application cần, không sao chép toàn bộ API của framework. PaymentPort không nên trả ResponseEntity, WebClientResponseException hoặc kiểu request của SDK thanh toán nếu đó không phải ngôn ngữ nghiệp vụ.

## 7. Cẩn trọng với API framework trong chữ ký nghiệp vụ

Khi kiểu framework xuất hiện trong chữ ký public của application hoặc domain, consumer bị kéo theo framework.

Ví dụ phụ thuộc không cần thiết:

~~~java
public interface OrderUseCase {
    ResponseEntity<OrderDto> place(HttpServletRequest request);
}
~~~

Use case không nên biết HTTP status, header hoặc servlet request. Thay vào đó:

~~~java
public interface PlaceOrderUseCase {
    OrderResult execute(PlaceOrderCommand command);
}
~~~

Web adapter chịu trách nhiệm chuyển OrderResult thành HTTP response:

~~~java
ResponseEntity<OrderResponse> toHttp(OrderResult result) {
    return switch (result) {
        case OrderAccepted accepted ->
            ResponseEntity.status(201).body(
                OrderResponse.from(accepted.order())
            );
        case OrderRejected rejected ->
            ResponseEntity.unprocessableEntity().body(
                OrderResponse.rejected(rejected.reason())
            );
    };
}
~~~

Tương tự, application service không nên trả Page<Entity>, JpaSpecificationExecutor, MultipartFile hoặc WebClient nếu use case chỉ cần một hợp đồng trung lập. Có thể tạo kiểu ứng dụng nhỏ như PageRequest, PageResult, UploadContent hoặc OrderResult, rồi adapter chuyển đổi sang kiểu framework.

Không cần bọc mọi kiểu Java chuẩn. List, Optional, UUID, Instant và các kiểu dữ liệu phổ thông thường không tạo coupling framework.

## 8. Đặt validation đúng ranh giới

Spring Validation và Jakarta Bean Validation cung cấp annotation như NotNull, NotBlank, Size hoặc Valid. Chúng hữu ích để kiểm tra cấu trúc đầu vào ở ranh giới HTTP.

~~~java
public record PlaceOrderRequest(
    @NotBlank String customerId,
    @NotEmpty List<@Valid OrderLineRequest> lines
) {}
~~~

Controller nhận DTO đã được kiểm tra định dạng. Sau đó application vẫn phải bảo vệ quy tắc nghiệp vụ:

~~~java
public record OrderLine(ProductId productId, int quantity) {
    public OrderLine {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }
}
~~~

Validation có hai mục đích khác nhau:

- **Kiểm tra cấu trúc đầu vào:** field có tồn tại, chuỗi có rỗng, định dạng có hợp lệ. Có thể đặt ở web boundary.
- **Bảo vệ bất biến nghiệp vụ:** số lượng phải dương, đơn đã thanh toán không thể hủy theo quy tắc hiện hành. Phải được bảo đảm trong domain/application, kể cả khi request không đi qua HTTP.

Nếu domain dùng annotation Bean Validation, nó sẽ phụ thuộc vào validation API. Điều này có thể chấp nhận nếu dự án chủ ý dùng Jakarta Validation như một chuẩn chung, nhưng không nên để quy tắc cốt lõi chỉ được thực thi khi một adapter gọi validator. Bất biến phải được bảo vệ ở nơi sở hữu trạng thái.

## 9. Đánh giá @Transactional và ranh giới giao dịch

@Transactional là annotation Spring phổ biến và thường hữu ích trên application service. Nó tạo transaction boundary thông qua cơ chế proxy của Spring. Tuy nhiên, cần hiểu tradeoff thay vì đặt annotation tùy tiện ở mọi phương thức.

~~~java
@Service
final class PlaceOrderService implements PlaceOrderUseCase {
    private final OrderRepository orders;

    PlaceOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Override
    @Transactional
    public OrderResult execute(PlaceOrderCommand command) {
        // Load, apply domain rules, and persist
        return null;
    }
}
~~~

Điểm cần cân nhắc:

- Application service là nơi điều phối use case, vì vậy transaction boundary ở đây có thể dễ hiểu.
- Domain entity không nên mở hoặc commit transaction.
- Repository adapter có thể tham gia transaction hiện có.
- Annotation proxy có thể không áp dụng khi một phương thức gọi nội bộ phương thức khác trong cùng instance.
- Kiểu proxy, visibility và cấu hình framework ảnh hưởng cách annotation được thực thi.
- Transaction database không tự bao trùm một HTTP call hoặc message broker bên ngoài.

Nếu mục tiêu là làm application độc lập Spring, có thể định nghĩa abstraction transaction hoặc Unit of Work do application sở hữu, rồi cung cấp adapter Spring. Nhưng abstraction này cũng có chi phí và không nên tạo nếu ứng dụng chỉ có một cách triển khai, không cần kiểm thử hay thay thế riêng và nhóm chấp nhận Spring là nền tảng chính.

Chọn một ranh giới nhất quán, ghi rõ giả định về transaction và kiểm thử tích hợp ở adapter. Không đặt @Transactional trên domain object chỉ để tiện gọi repository.

## 10. Tránh gọi trực tiếp API Spring từ domain và application

Một số API có thể khiến coupling lan rộng:

- ApplicationContext hoặc BeanFactory để tự tìm bean.
- Environment để đọc cấu hình trực tiếp trong quy tắc nghiệp vụ.
- JdbcTemplate, EntityManager hoặc JpaRepository trong domain.
- RestTemplate hoặc WebClient trực tiếp trong use case.
- HttpServletRequest hoặc ResponseEntity trong hợp đồng ứng dụng.
- ApplicationEventPublisher trong domain entity.
- SecurityContextHolder để domain tự tìm người dùng hiện tại.

Thay thế bằng dependency tường minh hoặc dữ liệu được truyền qua hợp đồng:

| Nhu cầu | Cách giảm coupling |
|---|---|
| Đọc cấu hình nghiệp vụ | Bind cấu hình thành value object rồi truyền vào application |
| Lấy người dùng hiện tại | Truyền ActorId hoặc UserContext qua use case |
| Gửi HTTP | Định nghĩa port, triển khai bằng WebClient adapter |
| Truy vấn database | Định nghĩa repository port, triển khai bằng JPA/JDBC adapter |
| Phát event | Application/domain event và publisher adapter |
| Lấy thời gian | Clock hoặc TimeProvider được inject |
| Gửi file | Kiểu nội dung ứng dụng, adapter xử lý MultipartFile hoặc storage SDK |

Ví dụ, domain không gọi SecurityContextHolder. Web adapter lấy principal đã xác thực và chuyển thành actor:

~~~java
placeOrder.execute(
    new PlaceOrderCommand(actorId, request.lines())
);
~~~

Như vậy, domain có thể được gọi từ HTTP, message consumer, batch job hoặc test mà không cần Spring Security context.

## 11. Đừng thay annotation bằng abstraction cho mọi thứ

Giảm coupling không có nghĩa tạo interface cho mọi lớp hoặc bọc mọi API framework bằng một tầng tự chế.

Một abstraction đáng có khi:

- Nó bảo vệ một hợp đồng mà application sở hữu.
- Có nhiều implementation hoặc khả năng thay thế thực tế.
- Nó cô lập SDK, framework hoặc hạ tầng có thể thay đổi độc lập.
- Nó cho phép kiểm thử một chính sách mà không dựng hạ tầng.
- Nó thể hiện vai trò cộng tác rõ hơn API framework.

Một abstraction ít giá trị khi:

- Nó chỉ đổi tên một lớp Spring mà không che giấu chi tiết nào.
- Chỉ có một consumer và một implementation ổn định trong cùng module.
- Nó sao chép nguyên xi toàn bộ phương thức framework.
- Nó tạo thêm cấu hình và mapping nhưng không giảm phạm vi thay đổi.

Không nhất thiết tạo StringProvider chỉ để bọc String, hoặc ListWrapper để tránh dùng collection Java. Hãy tạo port khi có khả năng bên ngoài thực sự cần được cô lập, chẳng hạn PaymentPort, OrderRepository hoặc NotificationPort.

## 12. Kiểm thử không cần Spring context khi kiểm tra logic thuần

Khi domain và application không phụ thuộc Spring, unit test có thể tạo đối tượng trực tiếp:

~~~java
@Test
void placingAnOrderChangesItsStatus() {
    Order order = new Order(
        new OrderId(UUID.randomUUID()),
        List.of(sampleLine())
    );

    order.place();

    assertEquals(OrderStatus.PLACED, order.status());
}
~~~

Application service có thể được kiểm thử bằng fake port:

~~~java
@Test
void savesOrderWhenPaymentIsAuthorized() {
    InMemoryOrderRepository orders = new InMemoryOrderRepository();
    StubPaymentPort payments = StubPaymentPort.authorized();

    PlaceOrderService service = new PlaceOrderService(orders, payments);
    OrderResult result = service.execute(sampleCommand());

    assertTrue(result.accepted());
    assertEquals(1, orders.savedCount());
}
~~~

Không cần SpringBootTest để kiểm tra phép tính, quy tắc trạng thái hoặc điều phối đơn giản. Spring context phù hợp cho integration test cần xác minh wiring, transaction, serialization, validation hoặc cấu hình bean.

Có thể chia kiểm thử:

- **Domain unit test:** kiểm tra bất biến và quy tắc thuần Java.
- **Application unit test:** dùng fake cho port để kiểm tra use case.
- **Adapter integration test:** xác nhận JPA, HTTP client, broker hoặc framework mapping.
- **Spring context test:** xác nhận bean wiring và cấu hình có chủ đích.
- **Architecture test:** ngăn package domain/application import org.springframework nếu đó là ranh giới của dự án.

Một test phải khởi động toàn bộ Spring context chỉ để kiểm tra một quy tắc đơn giản có thể là dấu hiệu framework đã lan quá sâu hoặc test đang ở sai tầng.

## 13. Quản lý cấu hình và lifecycle ở composition root

Application không nên đọc trực tiếp Environment hoặc Value annotation ở nhiều nơi. Bind cấu hình tại rìa thành một object có kiểu và xác thực rõ:

~~~java
@ConfigurationProperties(prefix = "payment")
public record PaymentProperties(
    URI endpoint,
    Duration timeout,
    int maxAttempts
) {}
~~~

Cấu hình Spring tạo adapter:

~~~java
@Configuration
@EnableConfigurationProperties(PaymentProperties.class)
class PaymentConfiguration {
    @Bean
    PaymentPort paymentPort(
        PaymentProperties properties,
        WebClient.Builder builder
    ) {
        WebClient client = builder
            .baseUrl(properties.endpoint().toString())
            .build();

        return new HttpPaymentAdapter(
            client,
            properties.timeout(),
            properties.maxAttempts()
        );
    }
}
~~~

Application chỉ nhận PaymentPort. Nó không cần biết endpoint, WebClient hay cách Spring bind YAML.

Lifecycle cũng nên được quản lý ở rìa. Connection pool, HTTP client, scheduler và listener có thể cần khởi tạo/đóng theo lifecycle của framework. Domain object không nên tự mở socket, tạo thread hoặc đăng ký listener toàn cục.

## 14. Từng bước giảm framework coupling trong code hiện có

Không cần tách toàn bộ ứng dụng trong một lần. Có thể tiến hành theo từng ranh giới:

1. **Tìm kiểu framework trong chữ ký:** rà package Spring, servlet, JPA, Hibernate, WebClient và annotation trong domain/application.
2. **Xác định vai trò lớp:** controller, use case, domain policy, persistence adapter hay configuration.
3. **Tách logic thuần:** chuyển quy tắc nghiệp vụ ra khỏi controller, entity callback hoặc repository implementation.
4. **Định nghĩa hợp đồng phía consumer:** tạo port nhỏ cho khả năng mà application cần.
5. **Tạo adapter:** chuyển đổi API framework sang hợp đồng trung lập.
6. **Chuyển wiring về composition root:** dùng constructor injection và cấu hình Spring.
7. **Tách persistence model nếu có lợi:** mapping giữa JPA entity và domain object.
8. **Kiểm thử ở đúng tầng:** unit test domain/application và integration test adapter.
9. **Giảm API rò rỉ:** thay kiểu framework trong DTO/hợp đồng ứng dụng bằng kiểu phù hợp.
10. **Xóa abstraction dư:** chỉ giữ ranh giới thực sự bảo vệ thay đổi.

Ví dụ, khi chuyển từ controller gọi trực tiếp Spring Data repository sang use case:

~~~mermaid
flowchart TD
    A[Before: Controller] --> B[Spring Data Repository]
    C[After: Controller] --> D[PlaceOrderUseCase]
    D --> E[OrderRepository port]
    E --> F[JpaOrderRepository adapter]
    G[Spring configuration] -. wires .-> D
    G -. wires .-> F
~~~

Thực hiện từng bước giúp giữ hệ thống chạy được trong suốt quá trình chuyển đổi và giới hạn phạm vi review.

## 15. Những sai lầm thường gặp

**Cấm mọi annotation trong mọi lớp.** Annotation ở controller, adapter hoặc composition root là cách tích hợp framework bình thường. Hãy đánh giá ranh giới và mục đích.

**Đặt Entity annotation trên mọi domain object theo thói quen.** Điều này có thể buộc mô hình nghiệp vụ tuân thủ yêu cầu ORM. Tách persistence model khi domain cần độc lập.

**Dùng ApplicationContext như Service Locator.** Dependency trở nên ẩn và unit test khó tạo đối tượng trực tiếp. Dùng constructor injection.

**Đưa ResponseEntity hoặc HttpServletRequest vào use case.** Application bị gắn với giao thức HTTP. Dùng command, result và adapter chuyển đổi.

**Dùng Transactional annotation ở mọi phương thức.** Transaction boundary trở nên khó hiểu và có thể không hoạt động như mong đợi qua self-invocation. Đặt ranh giới theo use case và hiểu cơ chế proxy.

**Chuyển mọi annotation thành interface tự tạo.** Abstraction dư thừa làm tăng lớp và mapping. Chỉ tạo port khi nó bảo vệ khả năng hoặc thay đổi có ý nghĩa.

**Chỉ kiểm thử qua SpringBootTest.** Test chậm và khó định vị lỗi nếu logic thuần cũng cần container. Tách unit test và integration test theo trách nhiệm.

**Để domain tự lấy cấu hình, thời gian hoặc user context từ framework.** Truyền các giá trị cần thiết qua constructor hoặc command, và dùng abstraction nhỏ khi cần.

**Tách domain và JPA entity mà không có lợi ích rõ.** Mapping kép làm tăng chi phí. Chọn mức tách phù hợp với độ phức tạp nghiệp vụ và khả năng thay đổi của persistence.

## Kết luận

Annotation và API framework là chi tiết triển khai hữu ích, nhưng cần được giới hạn ở ranh giới nơi chúng thực sự phục vụ tích hợp và wiring. Domain model nên bảo vệ quy tắc nghiệp vụ bằng Java thuần; application nên phụ thuộc vào port và kiểu dữ liệu có ý nghĩa; adapter chuyển đổi sang Spring, JPA, HTTP hoặc messaging; composition root kết nối implementation. Đánh giá từng annotation theo tác động đến kiểm thử, thay đổi và khả năng thay thế, đồng thời tránh tạo abstraction chỉ để che tên framework. Cách phân định này giúp nâng cấp framework hoặc thay đổi hạ tầng ít lan sang logic nghiệp vụ hơn.
