# Truyền container, context hoặc đối tượng tổng hợp cho mọi thành phần

Dependency Injection giúp một thành phần nhận đúng collaborator mà nó cần thông qua constructor, method hoặc factory. Nhưng nếu mọi thành phần đều nhận toàn bộ DI container, application context, request context hoặc một đối tượng tổng hợp chứa hàng chục dependency, ranh giới phụ thuộc sẽ trở nên mờ. Một lớp có thể âm thầm lấy thêm service, repository, client hoặc cấu hình bất cứ lúc nào. Người đọc khó biết lớp thực sự cần gì, test phải dựng cả một hệ thống lớn và thay đổi ở container có thể lan tới nhiều thành phần.

Đây là một sai lầm thường gặp khi áp dụng Dependency Injection: thay vì khai báo các dependency cụ thể, code truyền một túi đối tượng tổng quát rồi để từng thành phần tự tìm thứ mình muốn. Cách làm đó thường biến Dependency Injection thành Service Locator, làm lộ cấu trúc khởi tạo và mở rộng quyền truy cập quá mức.

Không phải mọi context object hay parameter object đều xấu. Một đối tượng biểu diễn một khái niệm nghiệp vụ thống nhất, hoặc một context hẹp cần được truyền xuyên suốt một thao tác, có thể làm API rõ hơn. Vấn đề nằm ở việc dùng một đối tượng tổng hợp không có giới hạn trách nhiệm để thay thế các hợp đồng phụ thuộc cụ thể.

## 1. Nhận diện túi phụ thuộc tổng quát

Giả sử một ứng dụng có container chứa toàn bộ dịch vụ:

~~~java
public final class ApplicationContainer {
    public OrderRepository orderRepository() { ... }
    public PaymentPort paymentPort() { ... }
    public EmailSender emailSender() { ... }
    public PricingService pricingService() { ... }
    public InventoryPort inventoryPort() { ... }
    public AuditLogger auditLogger() { ... }
    public FeatureFlags featureFlags() { ... }
}
~~~

Một lớp nhận container:

~~~java
public final class CheckoutService {
    private final ApplicationContainer container;

    public CheckoutService(ApplicationContainer container) {
        this.container = container;
    }

    public CheckoutResult checkout(CheckoutCommand command) {
        var orders = container.orderRepository();
        var payment = container.paymentPort();
        var pricing = container.pricingService();
        var inventory = container.inventoryPort();
        // Thực hiện use case
        ...
    }
}
~~~

Chữ ký constructor chỉ cho biết CheckoutService cần ApplicationContainer. Nó không cho biết service cần repository, payment, pricing hay inventory. Người đọc phải mở implementation để tìm các dependency thật. Nếu ngày mai lớp gọi thêm emailSender hoặc featureFlags, constructor vẫn không thay đổi và hợp đồng phụ thuộc không thể hiện sự mở rộng.

Một biểu hiện tương tự là truyền một object có tên như AppContext, ServiceContext, GlobalContext, RuntimeContext hoặc Dependencies vào hầu hết constructor. Nếu object đó chứa nhiều capability không liên quan và mỗi lớp chỉ lấy một vài thuộc tính khác nhau, nó đang hoạt động như một túi phụ thuộc.

Các dấu hiệu thường gặp:

- Nhiều lớp có constructor nhận cùng một container hoặc context rất lớn.
- Lớp gọi getter hoặc lookup theo tên để tự tìm service lúc chạy.
- Thêm dependency mới không làm thay đổi chữ ký constructor của consumer.
- Test phải tạo một context giả chứa nhiều dependency không liên quan.
- Một lớp có thể truy cập database, network, clock, filesystem hoặc feature flag dù trách nhiệm của nó không cần tất cả.
- Object tổng hợp thay đổi thường xuyên vì nhiều nhóm thêm trường hoặc service vào đó.
- Khó xác định dependency nào bắt buộc, dependency nào tùy chọn và dependency nào chỉ được dùng trong một nhánh.

## 2. Vì sao truyền container làm tăng coupling?

### Che giấu dependency thực tế

Constructor injection thông thường thể hiện trực tiếp các collaborator:

~~~java
public CheckoutService(
        OrderRepository orders,
        PaymentPort payments,
        PricingPolicy pricing
) {
    ...
}
~~~

Người đọc biết lớp phụ thuộc vào ba hợp đồng. Khi một dependency được thêm hoặc bỏ, thay đổi xuất hiện ở chữ ký constructor và các nơi khởi tạo. Đây là thông tin hữu ích: nó cho thấy trách nhiệm của lớp đang thay đổi.

Nếu chỉ truyền container, sự phụ thuộc thực tế bị ẩn sau getter. Một lớp có thể tăng quyền truy cập mà không làm API bộc lộ sự mở rộng đó.

### Tạo liên kết với cơ chế khởi tạo

Container thường thuộc composition root hoặc framework runtime. Nếu domain/application class nhận container, logic nghiệp vụ đã biết về cơ chế wiring của ứng dụng. Thay Spring bằng một container khác, thay cách khởi tạo hoặc chạy use case trong một test nhỏ có thể đòi hỏi thay đổi nhiều lớp.

### Mở rộng phạm vi quyền truy cập

Một lớp chỉ cần đọc giá sản phẩm nhưng nhận container chứa payment, email, user administration và database có thể truy cập nhiều capability hơn mức cần thiết. Điều này làm code khó kiểm soát và tăng rủi ro gọi nhầm tác động phụ.

### Làm mờ ownership và vòng đời

Container có thể giữ singleton, request-scoped object, prototype hoặc tài nguyên có vòng đời riêng. Khi mọi lớp tự lấy dependency, khó xác định ai chịu trách nhiệm đóng tài nguyên, xử lý transaction, quản lý scope hoặc đảm bảo một request không dùng nhầm state của request khác.

### Làm test phức tạp

Một unit test cho PricingService không nên cần khởi tạo toàn bộ application context. Nếu lớp nhận container, test có thể phải dựng một container giả, mock nhiều getter hoặc chạy Spring context chỉ để cung cấp một collaborator.

## 3. Dependency Injection và Service Locator khác nhau ở đâu?

Hai cách tiếp cận đều có thể tạo đối tượng từ các dependency bên ngoài, nhưng quyền tìm dependency được đặt ở nơi khác nhau.

**Dependency Injection:** consumer khai báo các hợp đồng cần dùng; composition root hoặc framework cung cấp implementation.

**Service Locator:** consumer nhận một locator rồi tự yêu cầu locator trả về service khi cần.

Ví dụ Service Locator:

~~~java
public final class ReceiptService {
    private final ServiceLocator locator;

    public ReceiptService(ServiceLocator locator) {
        this.locator = locator;
    }

    public void issue(Order order) {
        EmailSender email = locator.get(EmailSender.class);
        TemplateRenderer renderer = locator.get(TemplateRenderer.class);
        ...
    }
}
~~~

Ví dụ Dependency Injection:

~~~java
public final class ReceiptService {
    private final EmailSender email;
    private final TemplateRenderer renderer;

    public ReceiptService(
            EmailSender email,
            TemplateRenderer renderer
    ) {
        this.email = email;
        this.renderer = renderer;
    }

    public void issue(Order order) {
        String body = renderer.render(order);
        email.send(order.customerEmail(), body);
    }
}
~~~

Trong ví dụ thứ hai, dependencies được nhìn thấy ngay ở API. Service không cần biết ai tạo chúng hoặc container nào quản lý chúng.

| Tiêu chí | Dependency Injection | Service Locator/container được truyền vào |
| --- | --- | --- |
| Nơi khai báo dependency | Constructor hoặc method signature | Bên trong implementation qua lookup |
| Khả năng đọc hợp đồng | Cao, nhìn thấy collaborator cụ thể | Thấp, phải tìm getter hoặc key |
| Unit test | Cung cấp trực tiếp fake/stub | Cần locator hoặc container giả |
| Quyền truy cập | Chỉ nhận capability cần thiết | Có thể lấy thêm nhiều capability |
| Thay đổi dependency | Thể hiện ở API của consumer | Có thể bị che giấu sau container |
| Framework coupling | Consumer có thể độc lập framework | Consumer thường biết locator/context |

Service Locator không phải lúc nào cũng vô dụng. Một số plugin runtime hoặc hệ thống mở rộng thật sự cần tra cứu capability động. Tuy nhiên, đây phải là nhu cầu rõ ràng ở ranh giới phù hợp, không phải cách mặc định để mọi class lấy dependency.

## 4. Đặt container ở composition root

Container có vai trò hợp lý tại nơi xây dựng object graph. Đây thường là composition root: điểm tập trung khởi tạo ứng dụng, đăng ký implementation và kết nối các port.

~~~mermaid
flowchart TB
    C[Composition Root / DI Container]
    C --> A[CheckoutService]
    C --> B[OrderRepository Adapter]
    C --> D[Payment Adapter]
    C --> E[Pricing Policy]
    A --> B
    A --> D
    A --> E
~~~

Container biết các implementation cụ thể và cách chúng được tạo. CheckoutService chỉ biết OrderRepository, PaymentPort và PricingPolicy. Khi đổi JPA repository sang adapter khác, composition root thay binding; use case không cần biết container hoặc công nghệ mới.

Với Spring, cấu hình bean và component scanning có thể nằm ở lớp cấu hình:

~~~java
@Configuration
class CheckoutConfiguration {
    @Bean
    CheckoutService checkoutService(
            OrderRepository orders,
            PaymentPort payments,
            PricingPolicy pricing
    ) {
        return new CheckoutService(orders, payments, pricing);
    }
}
~~~

Application service không cần inject ApplicationContext:

~~~java
@Service
public final class CheckoutService {
    private final OrderRepository orders;
    private final PaymentPort payments;
    private final PricingPolicy pricing;

    public CheckoutService(
            OrderRepository orders,
            PaymentPort payments,
            PricingPolicy pricing
    ) {
        this.orders = orders;
        this.payments = payments;
        this.pricing = pricing;
    }
}
~~~

Spring có thể tự động tạo bean qua constructor injection. Ví dụ cấu hình tường minh chỉ nhằm thể hiện điểm ghép nối. Không cần tạo một lớp container thủ công nếu framework đã đảm nhiệm composition root; điều cần giữ là container không bị truyền vào business component.

## 5. Chỉ truyền dependency mà thành phần thực sự cần

Một lớp nên nhận các capability tối thiểu để thực hiện trách nhiệm của nó. Nếu service cần lưu đơn và yêu cầu thanh toán, hãy truyền hai port tương ứng. Không truyền toàn bộ application context chỉ vì nó có sẵn.

Ví dụ:

~~~java
public final class CheckoutService {
    private final OrderRepository orders;
    private final PaymentPort payments;

    public CheckoutService(
            OrderRepository orders,
            PaymentPort payments
    ) {
        this.orders = orders;
        this.payments = payments;
    }
}
~~~

Một thành phần khác chỉ cần đọc giá có thể nhận một interface hẹp:

~~~java
public interface ProductPriceQuery {
    Money currentPrice(ProductId productId);
}

public final class CartTotalCalculator {
    private final ProductPriceQuery prices;

    public CartTotalCalculator(ProductPriceQuery prices) {
        this.prices = prices;
    }
}
~~~

CartTotalCalculator không cần OrderRepository, PaymentPort hoặc EmailSender. Nếu một implementation hiện tại cung cấp tất cả các interface này, consumer vẫn chỉ phụ thuộc vào ProductPriceQuery.

Đây là cách kết hợp Dependency Inversion với Interface Segregation: consumer phụ thuộc vào hợp đồng hẹp phục vụ trách nhiệm của nó.

## 6. Khi nhiều dependency thực sự tạo thành một nhóm có ý nghĩa

Có lúc một lớp cần nhiều giá trị liên quan và việc truyền từng tham số riêng làm chữ ký dài, khó hiểu. Khi đó, parameter object có thể hợp lý nếu nó đại diện cho một khái niệm thống nhất.

Ví dụ, một yêu cầu gửi thông báo có thể chứa người nhận, ngôn ngữ và nội dung:

~~~java
public record NotificationRequest(
        Recipient recipient,
        Locale locale,
        NotificationContent content
) {}

public interface NotificationSender {
    DeliveryResult send(NotificationRequest request);
}
~~~

NotificationRequest là dữ liệu của một thao tác gửi thông báo. Nó có ngữ nghĩa rõ, bất biến và được truyền như một đơn vị. Đây không phải túi service vì nó không cho consumer tra cứu các capability tùy ý.

Một parameter object tốt thường có các đặc điểm:

- Các trường cùng mô tả một khái niệm hoặc một thao tác.
- Tên kiểu thể hiện mục đích, không phải tên chung như Everything hoặc GlobalContext.
- Dữ liệu có tính nhất quán và có thể kiểm tra khi tạo.
- Phạm vi và vòng đời rõ.
- Không chứa service locator, application context hoặc một bản đồ object tùy ý.

Nếu object chỉ gom các dependency không liên quan để giảm số tham số constructor, đó là dependency bundle chứ không phải parameter object có cohesion.

## 7. Khi nào context object là hợp lý?

Một context object có thể hữu ích khi một số dữ liệu xuyên suốt cùng một thao tác và cần được truyền qua nhiều ranh giới. Ví dụ:

- Request ID hoặc correlation ID để liên kết log và trace.
- Locale hoặc time zone đã xác định cho một yêu cầu.
- Tenant ID trong một thao tác đa tenant.
- Deadline hoặc cancellation signal của một công việc.
- Principal hoặc thông tin authorization đã được xác thực.

Tuy nhiên, cần phân biệt context dữ liệu hẹp với container chứa dịch vụ.

Ví dụ một context bất biến:

~~~java
public record RequestMetadata(
        RequestId requestId,
        TenantId tenantId,
        Locale locale,
        Instant deadline
) {}
~~~

Một service có thể nhận metadata khi những trường đó thực sự ảnh hưởng tới hành vi:

~~~java
public final class InvoiceQuery {
    private final InvoiceRepository invoices;

    public InvoiceQuery(InvoiceRepository invoices) {
        this.invoices = invoices;
    }

    public InvoiceView find(
            InvoiceId id,
            RequestMetadata metadata
    ) {
        // Dùng tenantId để giới hạn phạm vi dữ liệu;
        // requestId và deadline có thể phục vụ tracing/timeout.
        ...
    }
}
~~~

Không nên truyền context vào mọi method chỉ để tiện log. Nếu một lớp không cần locale, tenant, deadline hoặc request ID cho hành vi hay quan sát được của nó, đừng làm chữ ký phụ thuộc vào các trường đó. Tracing có thể được thực hiện bằng instrumentation hoặc một abstraction hẹp tại ranh giới.

### Context object cần có quy tắc rõ

- **Immutable:** tránh thay đổi tenant, principal hoặc deadline giữa quá trình xử lý.
- **Explicit scope:** xác định context thuộc request, message hay job.
- **Minimal:** chỉ chứa dữ liệu thật sự xuyên suốt thao tác.
- **No service lookup:** không có getter trả về repository, client hoặc application service.
- **Safe propagation:** không đưa credential hoặc dữ liệu nhạy cảm vào context chỉ vì dễ truyền.
- **No accidental global state:** không lưu request context trong singleton mutable dùng chung giữa các request.

## 8. Tránh đối tượng tổng hợp quá rộng

Một class tên ExecutionContext có thể bắt đầu với request ID, sau đó được thêm tenant, user, database session, transaction manager, feature flags, repositories, HTTP client, cache và event publisher. Khi đó, context trở thành một service locator trá hình.

~~~java
public final class ExecutionContext {
    public RequestId requestId() { ... }
    public TenantId tenantId() { ... }
    public OrderRepository orders() { ... }
    public PaymentPort payments() { ... }
    public EmailSender email() { ... }
    public DataSource dataSource() { ... }
    public FeatureFlags flags() { ... }
    public Clock clock() { ... }
}
~~~

Một thành phần nhận ExecutionContext có thể sử dụng mọi thứ trong danh sách. Các thay đổi ở bất kỳ capability nào cũng có thể ảnh hưởng đến người dùng context. Tên gọi context làm cho object trông như dữ liệu chung, nhưng bản chất là một container.

Hãy chia theo loại trách nhiệm:

- Dependency được inject riêng qua interface.
- Request metadata là value object bất biến.
- Transaction boundary được quản lý bởi application/infrastructure.
- Cấu hình được bind vào một kiểu cấu hình nhỏ, chỉ truyền tới component cần nó.
- Feature flag được truy cập qua một port hẹp khi use case thực sự cần.

Không chia một context lớn thành nhiều context khác cũng lớn. Mỗi object nên có một mục đích và tập consumer phù hợp.

## 9. Truyền cấu hình: gom theo trách nhiệm, không gom toàn bộ ứng dụng

Configuration object có thể là cách tốt để gom những giá trị liên quan:

~~~java
public record PaymentClientSettings(
        URI endpoint,
        Duration connectTimeout,
        Duration readTimeout,
        int maxAttempts
) {}
~~~

Payment adapter nhận PaymentClientSettings cùng HTTP client cần thiết:

~~~java
public final class HttpPaymentAdapter implements PaymentPort {
    private final HttpClient http;
    private final PaymentClientSettings settings;

    public HttpPaymentAdapter(
            HttpClient http,
            PaymentClientSettings settings
    ) {
        this.http = http;
        this.settings = settings;
    }
}
~~~

Không truyền toàn bộ ApplicationProperties vào mọi class. Cấu hình có thể chứa database password, SMTP secret, feature flags và endpoint của nhiều hệ thống; mỗi thành phần chỉ nên nhận phần cấu hình mà nó cần.

Nên xác thực cấu hình tại lúc bind hoặc khởi tạo. Ví dụ, timeout phải dương và maxAttempts phải lớn hơn hoặc bằng một. Điều đó tránh để component nhận một object cấu hình không hợp lệ rồi tự xử lý mỗi nơi một cách khác nhau.

## 10. Dependency theo vòng đời và scope

Container thường quản lý các scope như singleton, request, session hoặc prototype. Truyền container vào class để tự lấy object có thể làm mờ vòng đời và tạo lỗi concurrency.

Ví dụ nguy hiểm:

~~~java
public final class OrderProcessor {
    private final ApplicationContext context;

    public void process(OrderId id) {
        RequestContext request =
                context.getBean(RequestContext.class);
        ...
    }
}
~~~

Nếu OrderProcessor là singleton và RequestContext là request-scoped, việc tra cứu cần cơ chế proxy hoặc scope handling cụ thể. Nếu context bị lưu vào field hoặc tái sử dụng sai cách, dữ liệu request có thể rò rỉ giữa các luồng.

Một cách rõ hơn là truyền metadata theo lời gọi:

~~~java
public final class OrderProcessor {
    private final OrderRepository orders;

    public void process(OrderId id, RequestMetadata metadata) {
        ...
    }
}
~~~

Hoặc nếu request-scoped dependency thực sự là một capability, inject một interface proxy có hợp đồng rõ và chỉ dùng tại adapter phù hợp. Không để mọi domain/application class tự tra cứu scope từ container.

Đối với resource cần đóng như stream, connection hoặc transaction, vòng đời nên được sở hữu bởi abstraction quản lý resource hoặc framework boundary. Đừng trả một container tổng quát để mọi class tự tạo và đóng resource.

## 11. Trường hợp cần tra cứu dependency động

Một số ứng dụng cần chọn implementation tại runtime, ví dụ plugin theo loại file, strategy theo payment provider hoặc handler theo event type. Điều đó không buộc phải truyền toàn bộ container.

Có thể dùng registry hẹp:

~~~java
public interface PaymentProviderRegistry {
    PaymentPort providerFor(PaymentMethod method);
}
~~~

Consumer phụ thuộc vào một capability duy nhất: tìm PaymentPort theo PaymentMethod. Registry có thể được implement ở infrastructure và xây dựng từ danh sách provider tại composition root.

~~~java
public final class MapPaymentProviderRegistry
        implements PaymentProviderRegistry {
    private final Map<PaymentMethod, PaymentPort> providers;

    public MapPaymentProviderRegistry(
            Map<PaymentMethod, PaymentPort> providers
    ) {
        this.providers = Map.copyOf(providers);
    }

    @Override
    public PaymentPort providerFor(PaymentMethod method) {
        PaymentPort provider = providers.get(method);
        if (provider == null) {
            throw new UnsupportedPaymentMethodException(method);
        }
        return provider;
    }
}
~~~

Đây là một abstraction cụ thể với lookup có mục đích, không phải locator tổng quát có thể trả về mọi service. Nó có thể được test bằng map nhỏ và không làm consumer biết Spring ApplicationContext.

Nếu plugin được nạp từ module ngoài tại runtime, điểm tra cứu nên được giới hạn ở plugin host hoặc adapter. Không lan cơ chế dynamic lookup vào toàn bộ domain.

## 12. Tách dependency graph khỏi logic nghiệp vụ

Composition root nên là nơi biết cách kết nối implementation:

~~~java
public final class ApplicationBootstrap {
    public CheckoutUseCase checkoutUseCase(DataSource dataSource) {
        OrderRepository orders =
                new JdbcOrderRepository(dataSource);
        PaymentPort payments =
                new HttpPaymentAdapter(HttpClient.newHttpClient());
        PricingPolicy pricing = new StandardPricingPolicy();

        return new CheckoutService(orders, payments, pricing);
    }
}
~~~

Application service chỉ biết các interface:

~~~java
public final class CheckoutService implements CheckoutUseCase {
    private final OrderRepository orders;
    private final PaymentPort payments;
    private final PricingPolicy pricing;

    public CheckoutService(
            OrderRepository orders,
            PaymentPort payments,
            PricingPolicy pricing
    ) {
        this.orders = orders;
        this.payments = payments;
        this.pricing = pricing;
    }
}
~~~

Nếu đổi JDBC sang JPA, chỉ composition root hoặc module cấu hình phải chọn adapter mới. Nếu đổi payment provider, một adapter khác được ghép vào cùng port. Dependency graph được xây dựng ở rìa; logic nghiệp vụ không tự đi tìm các node trong graph.

## 13. Tác động đến kiểm thử

Một lớp nhận container tổng quát thường khó test vì test phải cung cấp một object giả có nhiều getter:

~~~java
ApplicationContainer container = mock(ApplicationContainer.class);
when(container.orderRepository()).thenReturn(orderRepository);
when(container.paymentPort()).thenReturn(paymentPort);
when(container.pricingService()).thenReturn(pricing);
when(container.inventoryPort()).thenReturn(inventory);
~~~

Khi consumer chuyển sang constructor injection với ba dependency thực tế, test đơn giản hơn:

~~~java
CheckoutService service = new CheckoutService(
        fakeOrderRepository,
        fakePaymentPort,
        fixedPricingPolicy
);
~~~

Lợi ích:

- Test cho biết chính xác lớp cần gì.
- Không cần dựng framework context để kiểm tra logic.
- Fake chỉ cài đặt hợp đồng cần dùng.
- Có thể kiểm tra từng nhánh lỗi bằng cách thay một collaborator.
- Khi dependency mới được thêm, compiler buộc các điểm khởi tạo phải cập nhật.

Đừng biến test thành lý do để truyền một context giả vào production class. Nếu test cần truy cập private field hoặc phải mock container, hãy xem lại API của lớp và ranh giới dependency.

## 14. Tác động đến bảo mật và capability

Một dependency đại diện cho quyền thực hiện một hành động. Repository có thể đọc hoặc ghi dữ liệu; PaymentPort có thể yêu cầu thu tiền; EmailSender có thể gửi thông tin ra ngoài. Truyền container toàn cục cho một thành phần đồng nghĩa trao cho nó khả năng truy cập nhiều quyền hơn trách nhiệm cần thiết.

Thiết kế theo capability:

- Một lớp chỉ nhận port cho hành động mà nó được phép thực hiện.
- Query-only component nhận interface chỉ đọc thay vì repository có cả write methods.
- Một use case không cần gửi email thì không nhận EmailSender.
- Không đưa secret, token hoặc credential vào context chung.
- Authorization được kiểm tra ở ranh giới thích hợp; không dựa vào việc class không gọi một getter.

Interface hẹp không thay thế authorization, nhưng giúp giới hạn quyền ở mức cấu trúc code và làm ý định rõ hơn.

## 15. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Truyền DI container vào mọi service | Dependency thực tế bị che giấu | Constructor injection với port cụ thể |
| Dùng ApplicationContext để lookup bean trong business logic | Logic phụ thuộc framework và Service Locator | Để lookup ở composition root hoặc registry hẹp |
| Tạo GlobalContext chứa mọi service | Mọi thành phần có quá nhiều capability | Tách dependency, metadata và config theo trách nhiệm |
| Dùng parameter object để gom service không liên quan | Chữ ký ngắn nhưng coupling vẫn rộng | Chỉ gom dữ liệu có cùng ngữ nghĩa |
| Truyền request context vào mọi method | API nhiễu và tăng phụ thuộc dữ liệu request | Chỉ truyền context tới nơi thực sự cần |
| Lưu request-scoped data trong singleton | Có thể rò rỉ state giữa request | Truyền immutable metadata theo lời gọi hoặc dùng scope đúng |
| Inject toàn bộ configuration properties | Component thấy secret và cấu hình không liên quan | Tạo settings nhỏ theo adapter |
| Dùng locator tổng quát cho plugin | Lookup tùy ý, khó test và khó quản lý vòng đời | Registry chuyên biệt theo capability |
| Mock toàn bộ container trong unit test | Test nặng và khó đọc | Cung cấp fake cho dependency thực tế |

## 16. Quy trình rà soát một context hoặc dependency bundle

Khi thấy một constructor hoặc method nhận container/context/Dependencies object, hãy đánh giá theo các bước:

1. **Liệt kê capability được sử dụng.** Tìm tất cả getter, lookup key và method được gọi trên object tổng hợp.
2. **Xác định consumer thực tế.** Mỗi class đang dùng phần nào và vì sao?
3. **Phân loại thành phần.** Tách service, port, dữ liệu request, configuration, resource và metadata.
4. **Đánh giá cohesion.** Các trường có cùng mô tả một khái niệm hoặc một thao tác không?
5. **Chọn hợp đồng hẹp.** Tạo hoặc dùng interface chỉ chứa hành vi mà consumer cần.
6. **Đưa wiring về composition root.** Container tạo object graph và truyền implementation qua constructor.
7. **Truyền context có chọn lọc.** Chỉ chuyển metadata cần thiết qua những ranh giới thực sự sử dụng nó.
8. **Kiểm tra scope và lifecycle.** Xác nhận request data, transaction và resource không bị giữ sai vòng đời.
9. **Viết test không cần container.** Dùng fake/stub cho các port và kiểm tra hành vi quan sát được.
10. **Đo phạm vi thay đổi.** Khi thêm một dependency, xem có bao nhiêu class hoặc package phải biết về nó.

Checklist review:

- Constructor có khai báo rõ các collaborator cần thiết không?
- Consumer có nhận một container chỉ để gọi getter không?
- Context object có chứa service hoặc locator không?
- Parameter object có gom các giá trị cùng ngữ nghĩa không?
- Có dependency nào không được sử dụng trong class không?
- Một lớp có thể truy cập capability vượt trách nhiệm của nó không?
- Request metadata có immutable và có scope rõ không?
- Cấu hình có được giới hạn theo adapter không?
- Lookup động có được đặt sau một registry hẹp không?
- Unit test có thể tạo consumer mà không khởi động application context không?

## 17. Kết luận

Truyền container, application context hoặc một đối tượng tổng hợp cho mọi thành phần làm dependency thực tế bị ẩn, mở rộng quyền truy cập và gắn logic với cơ chế khởi tạo. Nó thường biến Dependency Injection thành Service Locator và khiến test, refactor cùng quản lý vòng đời khó hơn.

Hãy để container ở composition root, khai báo collaborator qua constructor hoặc method injection và dùng interface hẹp theo trách nhiệm. Chỉ dùng parameter object cho dữ liệu có cùng ngữ nghĩa; chỉ dùng context object khi metadata thực sự cần đi xuyên suốt thao tác và có scope rõ. Một dependency graph được ghép ở ranh giới giúp từng thành phần biết đúng những gì nó cần, từ đó giảm coupling và làm thay đổi nội bộ ít lan truyền.
