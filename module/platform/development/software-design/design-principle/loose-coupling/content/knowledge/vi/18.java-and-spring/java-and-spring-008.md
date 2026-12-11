# Tránh tra cứu ApplicationContext từ logic nghiệp vụ

Spring `ApplicationContext` là container quản lý bean, dependency injection và vòng đời của các thành phần trong ứng dụng. Nó phù hợp để lắp ghép object graph ở ranh giới khởi động và cấu hình. Tuy nhiên, nếu một service nghiệp vụ nhận `ApplicationContext` rồi gọi `getBean()` mỗi khi cần collaborator, container đang được dùng như một **Service Locator**. Các phụ thuộc của service trở nên ẩn trong thân phương thức, caller khó biết service cần gì và unit test phải dựng container hoặc mô phỏng cơ chế tra cứu.

Thiết kế liên kết lỏng làm rõ hợp đồng cộng tác: một thành phần công bố dependency bắt buộc qua constructor hoặc một abstraction nghiệp vụ; nơi khởi tạo chịu trách nhiệm cung cấp implementation. Trong ứng dụng Spring, constructor injection thường là lựa chọn mặc định. `ApplicationContext` nên ở phía composition root và các thành phần tích hợp thực sự cần khả năng quản lý container, không nên trở thành một API tra cứu tùy ý bên trong use case.

Sau bài học này, bạn có thể:

- Nhận diện việc dùng `ApplicationContext`, `BeanFactory` hoặc static context holder như Service Locator.
- Giải thích vì sao tra cứu bean trong logic nghiệp vụ tạo hidden dependency và coupling với Spring.
- Chuyển từ tra cứu runtime sang constructor injection và composition root.
- Thiết kế registry/factory có hợp đồng rõ khi cần chọn implementation theo dữ liệu nghiệp vụ.
- Phân biệt nhu cầu lazy/optional thật sự với việc dùng `ObjectProvider` để né thiết kế dependency.
- Kiểm thử service độc lập và kiểm soát việc tầng nghiệp vụ phụ thuộc vào framework.

## 1. Vai trò của ApplicationContext

Trong Spring, `ApplicationContext` là container IoC (Inversion of Control). Nó quản lý việc tạo bean, giải quyết dependency, áp dụng cấu hình, xử lý lifecycle callback và cung cấp các dịch vụ của container như event publication hoặc resource lookup.

Một ứng dụng Spring thường có các thành phần:

- **Business/application logic:** use case, domain service và chính sách nghiệp vụ.
- **Adapters/infrastructure:** repository, HTTP client, message broker adapter và tích hợp hệ thống ngoài.
- **Composition root:** cấu hình hoặc điểm khởi động nơi các implementation được kết nối với nhau.
- **Spring container:** tạo và quản lý các bean theo cấu hình, scope và lifecycle.

```mermaid
flowchart TD
    Boot[Application bootstrap] --> Context[Spring ApplicationContext]
    Context --> Wiring[Bean creation and dependency wiring]
    Wiring --> UseCase[Application service]
    Wiring --> Adapter[Infrastructure adapters]
    UseCase --> Port[Business port/interface]
    Adapter -. implements .-> Port
```

Container là cơ chế lắp ghép. Logic nghiệp vụ cần mô tả điều nó cần để thực hiện use case; nó không cần biết cách Spring tìm bean theo tên, loại hoặc qualifier.

## 2. Tra cứu ApplicationContext biến service thành Service Locator

Một anti-pattern thường gặp là để service tự lấy collaborator từ context:

```java
@Service
final class OrderService implements ApplicationContextAware {
    private ApplicationContext context;

    @Override
    public void setApplicationContext(ApplicationContext context) {
        this.context = context;
    }

    OrderReceipt place(Order order) {
        PaymentGateway gateway = context.getBean(
            order.paymentMethod().beanName(),
            PaymentGateway.class
        );
        return gateway.charge(order);
    }
}
```

Nhìn vào constructor của `OrderService`, ta không thấy nó cần `PaymentGateway` hoặc registry nào. Dependency chỉ xuất hiện khi đọc thân phương thức và tìm hiểu bean name được tạo ở đâu. Nếu bean không được đăng ký hoặc tên bị đổi, lỗi có thể chỉ xuất hiện khi request thực thi nhánh tương ứng.

Việc tra cứu như vậy có các hệ quả:

- **Hidden dependency:** chữ ký của service không thể hiện các collaborator mà nó sử dụng.
- **Coupling với container:** service biết `ApplicationContext` và cách tra cứu bean của Spring.
- **Runtime failure muộn:** thiếu bean hoặc sai tên không nhất thiết được phát hiện khi khởi tạo service.
- **Test khó hơn:** unit test phải dựng Spring context, mock container hoặc tạo một cơ chế locator giả.
- **Khó phân tích phạm vi phụ thuộc:** người đọc không thể biết đầy đủ object graph chỉ từ constructor.
- **Khó tái sử dụng:** service không thể dễ dàng chạy trong một test nhỏ hoặc một ứng dụng không dùng Spring.

`ApplicationContextAware` là một lifecycle callback hợp lệ trong một số thành phần hạ tầng. Vấn đề không nằm ở việc interface này tồn tại, mà ở việc dùng nó để đưa khả năng tra cứu tùy ý vào logic nghiệp vụ.

## 3. Constructor injection làm rõ dependency

Với một dependency cố định, hãy nhận nó qua constructor:

```java
@Service
final class OrderService {
    private final PaymentGateway paymentGateway;
    private final OrderRepository orders;

    OrderService(
        PaymentGateway paymentGateway,
        OrderRepository orders
    ) {
        this.paymentGateway = Objects.requireNonNull(paymentGateway);
        this.orders = Objects.requireNonNull(orders);
    }

    OrderReceipt place(Order order) {
        PaymentResult payment = paymentGateway.charge(
            PaymentRequest.from(order)
        );
        Order confirmed = order.confirm(payment.reference());
        orders.save(confirmed);
        return OrderReceipt.from(confirmed, payment);
    }
}
```

Giờ đây, dependency hiển thị ngay trong constructor. Spring tự tìm bean phù hợp và inject khi tạo `OrderService`; service chỉ làm việc với hợp đồng `PaymentGateway`.

Constructor injection có các lợi ích:

- Phụ thuộc bắt buộc được thể hiện rõ trong API tạo object.
- Object không được tạo thành công nếu thiếu dependency bắt buộc.
- Trường có thể là `final`, giúp bảo vệ tham chiếu sau khi khởi tạo.
- Unit test có thể truyền fake hoặc stub trực tiếp.
- IDE và compiler hỗ trợ refactor khi chữ ký dependency thay đổi.
- Có thể đọc constructor để hiểu nhanh trách nhiệm cộng tác của service.

Với Spring hiện đại, nếu bean chỉ có một constructor thì thường không cần đặt `@Autowired` trên constructor đó. Nếu có nhiều constructor hoặc nhiều candidate cần chọn, dùng cấu hình injection tường minh và qualifier có ý nghĩa.

## 4. Composition root chịu trách nhiệm chọn implementation

Service nghiệp vụ không cần tự tra cứu bean vì Spring đã có nơi làm việc đó: container và cấu hình ứng dụng. Ví dụ, nếu chỉ có một cổng thanh toán mặc định, có thể đăng ký adapter:

```java
@Configuration
class PaymentConfiguration {
    @Bean
    PaymentGateway paymentGateway(PaymentHttpClient client) {
        return new PartnerPaymentAdapter(client);
    }
}
```

Spring tạo `PartnerPaymentAdapter`, quản lý lifecycle của bean và inject nó vào `OrderService`. Business service chỉ biết `PaymentGateway`.

```mermaid
flowchart LR
    Config[PaymentConfiguration] --> Adapter[PartnerPaymentAdapter]
    Adapter -. implements .-> Port[PaymentGateway]
    Container[ApplicationContext] --> Service[OrderService]
    Container --> Adapter
    Service --> Port
```

Nếu đổi nhà cung cấp, cấu hình có thể cung cấp adapter khác miễn là nó đáp ứng cùng hợp đồng. `OrderService` không cần sửa để biết tên bean hoặc class cụ thể.

Composition root có thể phụ thuộc vào framework vì nhiệm vụ của nó chính là lắp ghép ứng dụng. Đặt cấu hình Spring trong package bootstrap/configuration hoặc infrastructure giúp ranh giới framework dễ nhận diện.

## 5. Khi cần chọn một trong nhiều implementation

Không phải mọi dependency đều cố định. Ví dụ, đơn hàng có thể chọn cổng thanh toán theo `PaymentMethod`. Điều đó không có nghĩa `OrderService` cần `ApplicationContext`. Hãy mô hình hóa khả năng lựa chọn thành một hợp đồng có ý nghĩa.

Định nghĩa registry theo ngôn ngữ nghiệp vụ:

```java
interface PaymentGatewayRegistry {
    PaymentGateway forMethod(PaymentMethod method);
}
```

Service nhận registry:

```java
final class OrderService {
    private final PaymentGatewayRegistry gateways;
    private final OrderRepository orders;

    OrderService(
        PaymentGatewayRegistry gateways,
        OrderRepository orders
    ) {
        this.gateways = gateways;
        this.orders = orders;
    }

    OrderReceipt place(Order order) {
        PaymentGateway gateway = gateways.forMethod(order.paymentMethod());
        PaymentResult payment = gateway.charge(PaymentRequest.from(order));
        Order confirmed = order.confirm(payment.reference());
        orders.save(confirmed);
        return OrderReceipt.from(confirmed, payment);
    }
}
```

Một implementation ở phía tích hợp có thể được Spring lắp ghép với các adapter:

```java
@Component
final class ConfiguredPaymentGatewayRegistry implements PaymentGatewayRegistry {
    private final Map<PaymentMethod, PaymentGateway> gateways;

    ConfiguredPaymentGatewayRegistry(
        CardPaymentGateway cardGateway,
        WalletPaymentGateway walletGateway
    ) {
        this.gateways = Map.of(
            PaymentMethod.CARD, cardGateway,
            PaymentMethod.WALLET, walletGateway
        );
    }

    @Override
    public PaymentGateway forMethod(PaymentMethod method) {
        PaymentGateway gateway = gateways.get(method);
        if (gateway == null) {
            throw new UnsupportedPaymentMethodException(method);
        }
        return gateway;
    }
}
```

Registry biết các implementation cụ thể vì nó chịu trách nhiệm ánh xạ lựa chọn sang adapter. `OrderService` chỉ biết abstraction `PaymentGatewayRegistry`. Đây là một ranh giới có tên và hợp đồng rõ, dễ kiểm thử hơn việc để service tự gọi `getBean()` theo chuỗi.

Nếu số implementation lớn hoặc cần plugin động, registry có thể được cấu hình bằng collection các strategy. Cần xác định cách xử lý key trùng, implementation thiếu, lựa chọn không được hỗ trợ và quyền được phép sử dụng từng phương thức.

## 6. Phân biệt registry nghiệp vụ với Service Locator tổng quát

Một registry không tự động tốt chỉ vì nó không mang tên `ApplicationContext`. Nếu nó cung cấp một API tổng quát như `Object resolve(String name)` để mọi service tra cứu mọi class tùy ý, nó vẫn là Service Locator với một lớp vỏ khác.

Registry có ý nghĩa khi:

- Nó biểu diễn một capability cụ thể, chẳng hạn `PaymentGatewayRegistry`.
- Đầu vào là kiểu nghiệp vụ rõ như `PaymentMethod`, không phải tên bean hoặc class name tùy ý.
- Kết quả là hợp đồng cần thiết cho use case.
- Các trường hợp không hỗ trợ được định nghĩa rõ.
- Việc ánh xạ implementation được sở hữu ở một nơi.

Service Locator tổng quát thường có dạng:

```java
interface ServiceLocator {
    <T> T resolve(Class<T> type);
    Object resolve(String key);
}
```

API này cho phép caller lấy bất kỳ object nào tại runtime, nên dependency vẫn ẩn và compiler không thể cho biết một service cần những collaborator nào. Đổi tên thành `BeanRegistry` hoặc `ComponentResolver` không làm vấn đề biến mất.

## 7. `ObjectProvider` và lazy lookup: dùng khi nào?

Spring cung cấp `ObjectProvider<T>` để lấy bean theo nhu cầu, hỗ trợ optional dependency, lazy resolution và nhiều candidate. Nó hữu ích trong hạ tầng hoặc khi có lý do lifecycle thực sự, nhưng nếu dùng rộng rãi trong service nghiệp vụ, nó có thể tạo cùng vấn đề hidden dependency.

Ví dụ cần xem xét kỹ:

```java
@Service
final class ReportService {
    private final ObjectProvider<ExportWriter> writers;

    ReportService(ObjectProvider<ExportWriter> writers) {
        this.writers = writers;
    }

    void export(Report report, String format) {
        ExportWriter writer = writers.getObject(format);
        writer.write(report);
    }
}
```

Trong ví dụ này, service vẫn biết cơ chế lookup của Spring và việc chọn bean dựa trên chuỗi runtime. Nếu lựa chọn định dạng là một quy tắc nghiệp vụ, nên dùng `ExportWriterRegistry` hoặc `ExportFormatPolicy` do ứng dụng sở hữu. Implementation của registry có thể dùng collection bean do Spring inject.

`ObjectProvider` có thể hợp lý ở một adapter/factory nếu:

- Dependency thực sự chỉ cần tạo khi có yêu cầu và chi phí tạo lớn.
- Có nhiều prototype bean cần tạo theo từng lần sử dụng.
- Một integration component cần hỗ trợ bean tùy chọn theo cấu hình.
- Việc trì hoãn khởi tạo là yêu cầu lifecycle, không phải cách né constructor dependency.

Nếu dùng, hãy giới hạn nó ở thành phần sở hữu cơ chế tạo/lắp ghép. Không để `ObjectProvider`, `BeanFactory` hoặc `ApplicationContext` lan vào domain model và use case.

## 8. Optional dependency nên được thể hiện rõ

Một service có thể có collaborator thật sự tùy chọn, chẳng hạn metrics reporter. Có thể thể hiện qua `Optional<T>` hoặc một no-op implementation có chủ đích:

```java
final class OrderService {
    private final OrderRepository orders;
    private final MetricsReporter metrics;

    OrderService(OrderRepository orders, MetricsReporter metrics) {
        this.orders = Objects.requireNonNull(orders);
        this.metrics = Objects.requireNonNull(metrics);
    }

    void save(Order order) {
        orders.save(order);
        metrics.recordOrderSaved();
    }
}
```

Trong cấu hình, `MetricsReporter` có thể được cung cấp bằng `NoOpMetricsReporter` khi metric bị tắt. Như vậy, service vẫn có một collaborator hợp lệ và không phải kiểm tra null hoặc truy vấn container ở mỗi lần gọi.

Nếu thật sự muốn biểu diễn absence, constructor có thể nhận `Optional<MetricsReporter>` và xử lý `ifPresent`. Không nên dùng `ApplicationContext.getBeanProvider()` chỉ để tránh quyết định xem dependency là bắt buộc hay tùy chọn.

## 9. Tránh static ApplicationContext holder

Một biến thể khác là lưu context vào static field để bất kỳ class nào cũng có thể tra cứu:

```java
@Component
final class SpringContextHolder implements ApplicationContextAware {
    private static ApplicationContext context;

    @Override
    public void setApplicationContext(ApplicationContext applicationContext) {
        context = applicationContext;
    }

    static <T> T getBean(Class<T> type) {
        return context.getBean(type);
    }
}
```

Sau đó, code có thể gọi `SpringContextHolder.getBean(PaymentGateway.class)` từ bất kỳ đâu. Cách này làm phụ thuộc ẩn hơn nữa:

- Class không khai báo dependency trong constructor hoặc method.
- Test phụ thuộc vào thứ tự khởi tạo static state và có thể rò rỉ giữa các test.
- Nhiều application context hoặc nhiều classloader có thể làm trạng thái static không còn đúng.
- Việc quản lý scope, lifecycle và shutdown trở nên khó hiểu.
- Code nghiệp vụ bị ràng buộc vào Spring dù chữ ký không thể hiện điều đó.

Không nên tạo static context holder như một cách tiện lợi để lấy bean. Nếu một thành phần cần collaborator, hãy truyền collaborator qua constructor hoặc một abstraction có ý nghĩa.

## 10. Liên hệ với bean lifecycle và proxy của Spring

Spring có thể tạo bean proxy để áp dụng các tính năng như transaction, security, caching hoặc method interception. Việc để Spring quản lý object graph giúp các bean được tạo và bọc theo lifecycle đã cấu hình.

Không nên tự `new` một service được kỳ vọng có các behavior do Spring quản lý:

```java
OrderService service = new OrderService(repository, gateway);
```

Đoạn này có thể phù hợp trong unit test, nhưng nếu dùng trong production để thay thế bean Spring, instance được tạo thủ công không tự động nhận proxy hoặc lifecycle callback của container. Ví dụ, `@Transactional` dựa trên proxy có thể không được áp dụng cho instance đó.

Điều này không phải lý do để business service gọi `ApplicationContext.getBean()` ở mọi phương thức. Cách đúng là để composition root/Spring container quản lý bean và inject nó vào nơi sử dụng. Unit test vẫn có thể tạo service trực tiếp với fake vì test chủ động kiểm soát collaborator và không cần proxy transaction.

Ngoài ra, self-invocation trong cùng bean có thể không đi qua proxy theo cơ chế proxy-based AOP mặc định. Nếu một phương thức cần boundary transaction riêng, hãy thiết kế ranh giới bean/use case phù hợp thay vì dùng ApplicationContext để tự lấy lại chính bean.

## 11. Không dùng tra cứu bean để che giấu circular dependency

Nếu `OrderService` cần `NotificationService` và `NotificationService` lại cần `OrderService`, việc tra cứu một bean muộn qua `ApplicationContext` có thể làm vòng phụ thuộc khó nhìn thấy hơn. Nó không giải quyết nguyên nhân về trách nhiệm.

```mermaid
flowchart LR
    Order[OrderService] --> Notification[NotificationService]
    Notification --> Order
```

Hãy xác định vì sao hai thành phần cần biết nhau. Có thể một use case hoặc event handler nên điều phối quy trình:

```mermaid
flowchart TD
    UseCase[ConfirmOrderUseCase] --> Order[OrderService]
    UseCase --> Event[OrderConfirmed event]
    Event --> Handler[NotificationHandler]
    Handler --> Gateway[NotificationGateway]
```

`OrderService` thực hiện xác nhận đơn và phát sự kiện hoặc trả kết quả. `NotificationHandler` xử lý thông báo dựa trên event. Hai service không cần gọi lẫn nhau.

Nếu dependency thực sự cần lazy resolution vì lifecycle hoặc khởi tạo đắt đỏ, có thể xem xét `@Lazy`/`ObjectProvider` ở boundary phù hợp, nhưng cần hiểu tác động tới lỗi runtime và test. Không nên dùng lazy lookup chỉ để che một dependency cycle do phân chia trách nhiệm chưa tốt.

## 12. Kiểm thử service không cần Spring context

Khi service dùng constructor injection, unit test có thể tạo nó trực tiếp với fake:

```java
@Test
void placesOrderThroughInjectedPaymentGateway() {
    FakePaymentGateway gateway = new FakePaymentGateway(
        PaymentResult.accepted("pay-901")
    );
    InMemoryOrderRepository repository = new InMemoryOrderRepository();
    OrderService service = new OrderService(gateway, repository);

    OrderReceipt receipt = service.place(sampleOrder());

    assertEquals("pay-901", receipt.paymentReference());
    assertTrue(repository.contains(receipt.orderId()));
    assertEquals(1, gateway.chargeCount());
}
```

Test này tập trung vào hành vi nghiệp vụ. Nó không cần khởi động Spring, không cần bean name và không cần mock `ApplicationContext`.

Với thiết kế Service Locator, test thường phải tạo context hoặc mock `getBean()` và cấu hình đúng key. Khi implementation thay đổi tên bean, test cũng phải sửa dù hành vi nghiệp vụ không đổi. Đó là dấu hiệu test đang phụ thuộc vào cơ chế lắp ghép thay vì hợp đồng cộng tác.

Không phải mọi test đều nên bỏ Spring context. Integration test cần xác minh cấu hình component scan, bean wiring, qualifier, scope, proxy và transaction vẫn cần khởi tạo context thật. Hãy dùng đúng mức kiểm thử:

| Mức test | Mục tiêu | Có cần ApplicationContext? |
|---|---|---|
| Unit test service | Quy tắc nghiệp vụ với fake/stub | Không |
| Unit test registry | Ánh xạ domain key sang collaborator | Thường không |
| Spring wiring test | Bean được đăng ký và inject đúng | Có |
| Integration test | Repository, transaction, adapter và proxy phối hợp | Có thể cần |
| Architecture test | Tầng nghiệp vụ không phụ thuộc Spring container API | Không cần runtime context |

## 13. Kiểm thử ranh giới kiến trúc

Một quy tắc kiến trúc có thể ngăn `ApplicationContext` lan vào domain/application layer. Ví dụ, package nghiệp vụ không nên import:

- `org.springframework.context.ApplicationContext`
- `org.springframework.beans.factory.BeanFactory`
- `org.springframework.beans.factory.ObjectProvider`
- `ApplicationContextAware` hoặc một static context holder nội bộ.

Tùy cách tổ chức dự án, application layer có thể dùng annotation Spring như `@Service`. Tuy nhiên, nếu mục tiêu là giữ core độc lập framework, có thể đặt cấu hình bean và annotation ở adapter/configuration layer. Quy tắc cần phản ánh kiến trúc thật của dự án thay vì cấm mọi annotation một cách máy móc.

Architecture test có thể kiểm tra dependency giữa package/module trong CI. Điều quan trọng là bảo đảm hướng phụ thuộc: business logic phụ thuộc vào port của nó; adapter/configuration phụ thuộc vào business contract để triển khai và lắp ghép.

## 14. Những trường hợp ApplicationContext được dùng hợp lý

Không cần loại bỏ `ApplicationContext` khỏi toàn bộ ứng dụng. Nó có vai trò hợp lý ở nơi cần thao tác với container:

- Composition root hoặc cấu hình ứng dụng.
- Infrastructure component cần publish event qua `ApplicationEventPublisher` hoặc tích hợp lifecycle của Spring.
- Plugin/bootstrap infrastructure cần phát hiện module được đăng ký theo một cơ chế có kiểm soát.
- Framework extension hoặc integration library cần tương tác với container theo hợp đồng Spring.
- Công cụ quản trị/diagnostic có nhiệm vụ rõ ràng là quan sát bean hoặc context.

Ngay cả trong các trường hợp này, hãy ưu tiên API hẹp hơn nếu phù hợp. Ví dụ, một publisher chỉ cần `ApplicationEventPublisher`, không cần toàn bộ `ApplicationContext`. Một component cần resource chỉ nên nhận `ResourceLoader` nếu đó là capability thực sự cần thiết.

Nguyên tắc là giới hạn quyền truy cập container ở thành phần sở hữu tích hợp. Đừng chuyển context vào service nghiệp vụ chỉ vì nó đang có sẵn.

## 15. Quy trình refactor từ Service Locator sang injection

Khi gặp `ApplicationContext.getBean()` trong code nghiệp vụ, hãy refactor theo trình tự:

1. **Liệt kê bean được tra cứu.** Tìm các loại bean, key, tên bean và nhánh nghiệp vụ đang sử dụng chúng.
2. **Xác định nhu cầu caller.** Service cần một collaborator cố định, một tập strategy hay một capability được lựa chọn theo dữ liệu?
3. **Chọn abstraction.** Dùng interface trực tiếp cho dependency cố định; dùng registry/factory có ngữ nghĩa cho lựa chọn động.
4. **Đưa dependency vào constructor.** Khai báo required dependency và xác thực tham chiếu ngay khi tạo object.
5. **Chuyển việc ánh xạ vào composition root/adapter.** Để Spring cấu hình bean cụ thể hoặc triển khai registry ở boundary.
6. **Xử lý trường hợp thiếu/không hỗ trợ.** Biểu diễn lỗi miền rõ ràng thay vì để `NoSuchBeanDefinitionException` xuất hiện muộn.
7. **Viết unit test không dùng context.** Truyền fake và xác minh hành vi của service.
8. **Giữ integration test wiring.** Xác minh Spring vẫn tạo đúng bean, qualifier, proxy và scope.
9. **Thêm architecture rule nếu cần.** Ngăn code nghiệp vụ mới sử dụng container API trực tiếp.
10. **Xóa lookup cũ.** Chỉ sau khi mọi caller đã chuyển sang hợp đồng mới.

Không nên chỉ thay `ApplicationContext` bằng một locator tổng quát tự viết. Hãy để chữ ký của service thể hiện chính xác dependency mà nó cần.

## 16. Ví dụ tổng hợp: chọn exporter theo định dạng

Một use case xuất báo cáo hỗ trợ PDF và CSV. Cách làm ban đầu tra cứu bean theo tên:

```java
final class ExportReport {
    private final ApplicationContext context;

    ExportReport(ApplicationContext context) {
        this.context = context;
    }

    void export(Report report, String format) {
        ReportExporter exporter = context.getBean(
            format + "Exporter",
            ReportExporter.class
        );
        exporter.export(report);
    }
}
```

Vấn đề là format từ input được ghép trực tiếp thành bean name. Lựa chọn nghiệp vụ bị phụ thuộc vào quy ước đặt tên bean của Spring; sai format tạo lỗi lookup runtime.

Có thể định nghĩa abstraction:

```java
enum ExportFormat { PDF, CSV }

interface ReportExporter {
    ExportFormat format();
    void export(Report report);
}

interface ReportExporterRegistry {
    ReportExporter forFormat(ExportFormat format);
}
```

`ExportReport` nhận registry:

```java
final class ExportReport {
    private final ReportExporterRegistry exporters;

    ExportReport(ReportExporterRegistry exporters) {
        this.exporters = exporters;
    }

    void export(Report report, ExportFormat format) {
        exporters.forFormat(format).export(report);
    }
}
```

Một adapter Spring có thể nhận các exporter qua constructor và xây dựng map:

```java
@Component
final class SpringReportExporterRegistry implements ReportExporterRegistry {
    private final Map<ExportFormat, ReportExporter> exporters;

    SpringReportExporterRegistry(List<ReportExporter> candidates) {
        EnumMap<ExportFormat, ReportExporter> map =
            new EnumMap<>(ExportFormat.class);
        for (ReportExporter exporter : candidates) {
            ReportExporter previous = map.put(exporter.format(), exporter);
            if (previous != null) {
                throw new IllegalStateException(
                    "Trùng exporter cho " + exporter.format()
                );
            }
        }
        this.exporters = Map.copyOf(map);
    }

    @Override
    public ReportExporter forFormat(ExportFormat format) {
        ReportExporter exporter = exporters.get(format);
        if (exporter == null) {
            throw new UnsupportedExportFormatException(format);
        }
        return exporter;
    }
}
```

Registry được Spring inject danh sách bean, nhưng logic nghiệp vụ chỉ phụ thuộc vào `ReportExporterRegistry`. Có thể unit test registry bằng danh sách implementation giả và test `ExportReport` mà không khởi động Spring.

## 17. Những dấu hiệu cần rà soát

Hãy xem xét lại thiết kế nếu gặp:

- Service nghiệp vụ implement `ApplicationContextAware` chỉ để lấy bean.
- Method gọi `context.getBean()` theo mỗi request hoặc mỗi nhánh xử lý.
- `ApplicationContext` được truyền qua nhiều lớp dù phần lớn lớp không cần API container.
- Static holder cho phép mọi class tra cứu bean toàn cục.
- Bean name hoặc class name được tạo từ dữ liệu nghiệp vụ.
- Unit test phải mock `ApplicationContext` chỉ để cung cấp collaborator.
- `ObjectProvider` được dùng như registry tổng quát mà không có nhu cầu lazy/optional rõ ràng.
- Vòng phụ thuộc được che bằng lookup runtime thay vì xem lại trách nhiệm.
- Một service có thể được khởi tạo dù thiếu dependency bắt buộc và chỉ lỗi khi nhánh hiếm được gọi.

Các dấu hiệu này không đồng nghĩa mọi lookup đều sai. Một thành phần hạ tầng có trách nhiệm quản lý plugin hoặc lifecycle có thể cần API container. Hãy xác định rõ thành phần đó thuộc boundary nào và liệu một abstraction hẹp hơn có thể đáp ứng nhu cầu không.

## 18. Kiểm thử và tiêu chí hoàn thành refactor

Sau refactor, hãy xác minh:

| Kiểm tra | Kết quả mong đợi |
|---|---|
| Constructor của service | Thể hiện đầy đủ dependency bắt buộc |
| Unit test | Tạo service trực tiếp với fake, không cần Spring context |
| Missing dependency | Lỗi xuất hiện ở bước wiring/khởi tạo, không chờ tới request |
| Dynamic selection | Dựa trên kiểu/registry nghiệp vụ, không dựa vào bean name trong use case |
| Spring context test | Bean được inject đúng, không có candidate mơ hồ hoặc thiếu |
| Proxy/lifecycle test | Transaction/security/cache và scope cần thiết vẫn hoạt động |
| Architecture test | Business core không phụ thuộc `ApplicationContext` hoặc locator tổng quát |
| Error behavior | Lựa chọn không hỗ trợ tạo lỗi miền rõ ràng |

Một refactor thành công làm cho object graph dễ đọc, test nghiệp vụ nhanh hơn và việc thay adapter không yêu cầu sửa service. Integration test vẫn bảo vệ cấu hình Spring tại ranh giới của framework.

## Ghi nhớ

`ApplicationContext` là container để lắp ghép và quản lý bean, không nên là nơi logic nghiệp vụ tra cứu collaborator tùy ý. Gọi `getBean()` từ service che giấu dependency, gắn use case vào Spring và khiến lỗi thiếu bean xuất hiện muộn. Hãy dùng constructor injection cho dependency cố định; khi cần lựa chọn động, định nghĩa registry hoặc factory theo ngôn ngữ nghiệp vụ và để adapter/composition root triển khai bằng các bean được Spring inject. Giới hạn `ObjectProvider`, `BeanFactory` và `ApplicationContext` ở boundary có nhu cầu lifecycle hoặc tích hợp thực sự. Unit test nên tạo service trực tiếp với fake; integration test kiểm tra wiring, proxy và scope. Cách tổ chức này giữ hợp đồng cộng tác rõ ràng, giảm coupling với framework và giúp logic nghiệp vụ dễ thay thế, kiểm thử, bảo trì.
