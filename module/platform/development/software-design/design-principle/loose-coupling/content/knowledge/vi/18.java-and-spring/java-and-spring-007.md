# Thiết kế composition root và cấu hình bean trong Spring

Dependency Injection (DI) giúp một thành phần nhận các phụ thuộc cần thiết từ bên ngoài thay vì tự tạo chúng. Trong ứng dụng Java dùng Spring, container tạo đối tượng, quản lý vòng đời và kết nối các phụ thuộc thông qua bean. DI chỉ phát huy tác dụng khi việc lắp ráp được đặt ở một nơi có chủ đích và các bean được cấu hình theo đúng ranh giới trách nhiệm.

**Composition root là điểm tập trung nơi ứng dụng được lắp ráp: các implementation cụ thể được tạo, cấu hình và kết nối với các abstraction mà phần nghiệp vụ sử dụng.** Trong Spring, composition root thường được thể hiện bằng lớp cấu hình **@Configuration**, các phương thức **@Bean**, cơ chế component scanning và cấu hình khởi động của application context.

Nếu mọi service tự tạo SDK, repository hoặc client trong constructor, phụ thuộc triển khai sẽ lan vào mã nghiệp vụ. Nếu một lớp nghiệp vụ gọi **ApplicationContext.getBean()** để tự tìm dependency, container trở thành Service Locator và mối quan hệ cộng tác bị che giấu. Nếu cấu hình bean rải rác không có quy tắc, việc thay implementation, kiểm thử hoặc chạy theo môi trường cũng trở nên khó kiểm soát.

Bài học này trình bày cách thiết kế composition root trong Spring, chọn giữa **@Component** và **@Bean**, lắp ráp port với adapter, cấu hình properties và profiles, xử lý nhiều implementation, quản lý vòng đời bean, tránh Service Locator và kiểm thử cấu hình để bảo vệ tính liên kết lỏng.

## 1. Composition root là gì?

Composition root là điểm ở rìa ứng dụng nơi các đối tượng cụ thể được kết hợp thành một đồ thị phụ thuộc hoàn chỉnh. Nó biết implementation nào được dùng, cần cấu hình gì và thành phần nào nhận thành phần nào.

Ví dụ ứng dụng thanh toán có:

- **CheckoutService:** điều phối quy trình checkout.
- **PaymentPort:** hợp đồng mà Checkout cần.
- **ProviderPaymentAdapter:** implementation gọi API nhà cung cấp.
- **ProviderClient:** SDK hoặc HTTP client cụ thể.
- **PaymentProperties:** cấu hình endpoint, timeout và secret reference.

CheckoutService chỉ cần PaymentPort. Composition root quyết định dùng ProviderPaymentAdapter và cấu hình ProviderClient ra sao.

~~~mermaid
flowchart TD
    A["Spring Application"]
    B["Composition Root / Configuration"]
    C["CheckoutService"]
    D["PaymentPort"]
    E["ProviderPaymentAdapter"]
    F["ProviderClient"]
    G["External Payment API"]
    A --> B
    B --> C
    B --> E
    B --> F
    C --> D
    D -. "implemented by" .-> E
    E --> F
    F --> G
~~~

Composition root là nơi hợp lý để biết về implementation cụ thể. Nếu CheckoutService tự khởi tạo ProviderPaymentAdapter, chi tiết lắp ráp đã đi vào phần nghiệp vụ và làm giảm khả năng thay thế.

### 1.1. Vì sao cần một điểm lắp ráp?

Một ứng dụng có nhiều đối tượng phụ thuộc lẫn nhau. Nếu mỗi lớp tự tạo dependency, đồ thị đối tượng bị phân tán:

~~~java
public class CheckoutService {
    private final PaymentPort paymentPort =
        new ProviderPaymentAdapter(new ProviderClient("https://pay.example"));
}
~~~

Lớp này biết adapter cụ thể, client cụ thể, endpoint, cách khởi tạo và có thể cả credential hoặc timeout. Khi thay provider hoặc cấu hình môi trường, mã Checkout phải đổi dù chính sách checkout không thay đổi.

Với composition root, Checkout chỉ khai báo nhu cầu:

~~~java
public class CheckoutService {
    private final PaymentPort paymentPort;

    public CheckoutService(PaymentPort paymentPort) {
        this.paymentPort = paymentPort;
    }
}
~~~

Một cấu hình ở rìa tạo ProviderPaymentAdapter và truyền nó vào CheckoutService. Chính sách nghiệp vụ không cần biết implementation nào được chọn.

### 1.2. Composition root không phải nơi chứa nghiệp vụ

Composition root chịu trách nhiệm:

- chọn implementation;
- tạo và cấu hình client;
- kết nối các port với adapter;
- quản lý bean scope và lifecycle;
- chọn cấu hình theo môi trường;
- thiết lập các decorator hoặc proxy hạ tầng.

Nó không nên quyết định đơn hàng nào được xác nhận, khách hàng có đủ điều kiện hoàn tiền không, giá nào được áp dụng hoặc quy trình nghiệp vụ phải chuyển trạng thái ra sao. Những quyết định đó thuộc domain hoặc application service.

### 1.3. Spring ApplicationContext là container, không phải API nghiệp vụ

Spring IoC container quản lý bean và dependency graph. Các lớp ứng dụng nên nhận dependency qua constructor hoặc abstraction. Chúng không cần biết ApplicationContext tồn tại.

Khi một service nhận PaymentPort qua constructor, dependency hiển thị trong chữ ký và dễ kiểm thử. Khi service gọi context.getBean(PaymentPort.class), dependency bị ẩn trong thân phương thức và lớp trở thành nơi tự tra cứu thành phần.

## 2. Spring quản lý bean như thế nào?

Bean là đối tượng được Spring IoC container khởi tạo, cấu hình và quản lý. Container xây dựng dependency graph dựa trên metadata từ component scanning, **@Configuration**, **@Bean**, auto-configuration và các cơ chế đăng ký bean khác.

### 2.1. Constructor injection

Constructor injection truyền dependency bắt buộc qua constructor:

~~~java
@Service
public class CheckoutService {
    private final PaymentPort paymentPort;
    private final OrderRepository orderRepository;

    public CheckoutService(
            PaymentPort paymentPort,
            OrderRepository orderRepository) {
        this.paymentPort = paymentPort;
        this.orderRepository = orderRepository;
    }
}
~~~

Ưu điểm:

- dependency bắt buộc được nhìn thấy ngay trong API tạo đối tượng;
- trường có thể là final;
- đối tượng không được tạo ở trạng thái thiếu dependency;
- unit test có thể truyền fake trực tiếp;
- giảm nguy cơ phụ thuộc bị thay đổi sau khi khởi tạo.

Với một constructor duy nhất, Spring có thể tự dùng constructor đó mà không cần **@Autowired** trên constructor trong các phiên bản Spring hiện đại.

### 2.2. @Component và stereotype annotations

Spring có thể phát hiện lớp qua component scanning:

~~~java
@Service
public class CheckoutService {
    private final PaymentPort paymentPort;

    public CheckoutService(PaymentPort paymentPort) {
        this.paymentPort = paymentPort;
    }
}
~~~

Các stereotype thường gặp:

- **@Component:** thành phần Spring tổng quát;
- **@Service:** thành phần thuộc application/service layer;
- **@Repository:** thành phần truy cập dữ liệu, có thể tham gia exception translation;
- **@Controller** hoặc **@RestController:** thành phần tiếp nhận HTTP request.

Các annotation này đánh dấu lớp để Spring phát hiện. Chúng không tự giải quyết thiết kế phụ thuộc. Một lớp có @Service vẫn có thể phụ thuộc chặt vào SDK, static singleton hoặc database schema của module khác.

### 2.3. @Configuration và @Bean

Khi cần kiểm soát cách tạo đối tượng, dùng cấu hình tường minh:

~~~java
@Configuration(proxyBeanMethods = false)
public class PaymentConfiguration {

    @Bean
    ProviderClient providerClient(PaymentProperties properties) {
        return new ProviderClient(
            properties.baseUrl(),
            properties.connectTimeout(),
            properties.readTimeout()
        );
    }

    @Bean
    PaymentPort paymentPort(
            ProviderClient providerClient,
            PaymentProperties properties) {
        return new ProviderPaymentAdapter(
            providerClient,
            properties.merchantAccount()
        );
    }
}
~~~

Phương thức @Bean mô tả cách tạo bean và có thể nhận dependency từ container qua tham số. Cách này phù hợp với thư viện bên thứ ba không có @Component, implementation cần constructor đặc biệt, adapter cần cấu hình rõ, nhiều implementation được chọn theo môi trường hoặc khi muốn composition root thể hiện trực tiếp đồ thị phụ thuộc.

**@Configuration(proxyBeanMethods = false)** phù hợp khi các phương thức bean nhận dependency qua tham số thay vì gọi trực tiếp phương thức @Bean khác. Cách này tránh phụ thuộc vào cơ chế proxy để bảo đảm cùng một instance.

### 2.4. Chọn @Component hay @Bean

| Trường hợp | Lựa chọn thường phù hợp |
|---|---|
| Lớp do ứng dụng sở hữu, đơn giản, tự mô tả | @Component, @Service, @Repository |
| Lớp thư viện bên thứ ba | @Bean |
| Cần truyền cấu hình hoặc factory đặc biệt | @Bean |
| Cần chọn implementation theo profile/condition | @Bean hoặc cấu hình có điều kiện |
| Muốn nhìn rõ wiring tại composition root | @Configuration + @Bean |
| Lớp nghiệp vụ cần dependency | Constructor injection, không tự tạo bean |

Không có yêu cầu phải dùng một phong cách cho toàn bộ ứng dụng. Điều quan trọng là biết bean được đăng ký ở đâu và không để cách tạo dependency rò rỉ vào nghiệp vụ.

## 3. Lắp ráp port và adapter

Trong kiến trúc hướng port và adapter, application layer định nghĩa abstraction cần thiết; adapter ở rìa thực hiện abstraction đó bằng công nghệ cụ thể.

### 3.1. Định nghĩa port trong application/domain boundary

~~~java
public interface PaymentPort {
    AuthorizationResult authorize(PaymentAuthorization request);
    CaptureResult capture(AuthorizationId authorizationId, Money amount);
}
~~~

Các kiểu PaymentAuthorization, AuthorizationResult, AuthorizationId và Money thuộc hợp đồng ứng dụng. Không nên dùng kiểu request hoặc response từ SDK của provider trong chữ ký này.

### 3.2. Implementation ở adapter

~~~java
public final class ProviderPaymentAdapter implements PaymentPort {
    private final ProviderClient client;
    private final ProviderCustomerMapper customerMapper;

    public ProviderPaymentAdapter(
            ProviderClient client,
            ProviderCustomerMapper customerMapper) {
        this.client = client;
        this.customerMapper = customerMapper;
    }

    @Override
    public AuthorizationResult authorize(PaymentAuthorization request) {
        ProviderRequest providerRequest = new ProviderRequest(
            customerMapper.toProviderId(request.customerId()),
            toMinorUnits(request.amount()),
            request.amount().currency()
        );

        ProviderResponse response = client.authorize(providerRequest);
        return ProviderPaymentMapper.toApplicationResult(response);
    }
}
~~~

Adapter biết ProviderClient và kiểu của provider. CheckoutService không biết chúng.

### 3.3. Wiring trong composition root

~~~java
@Configuration(proxyBeanMethods = false)
public class PaymentConfiguration {

    @Bean
    ProviderCustomerMapper providerCustomerMapper(
            CustomerReferenceRepository references) {
        return new ProviderCustomerMapper(references);
    }

    @Bean
    PaymentPort paymentPort(
            ProviderClient client,
            ProviderCustomerMapper mapper) {
        return new ProviderPaymentAdapter(client, mapper);
    }
}
~~~

Container cung cấp implementation PaymentPort cho CheckoutService. Nếu cần chuyển sang SandboxPaymentAdapter hoặc một provider khác, thay đổi tập trung ở cấu hình hoặc module tích hợp.

### 3.4. Hướng phụ thuộc

~~~mermaid
flowchart LR
    A["Application Service"]
    P["PaymentPort"]
    D["Provider Adapter"]
    S["Provider SDK"]
    A --> P
    D -. "implements" .-> P
    D --> S
~~~

Application phụ thuộc abstraction. Adapter phụ thuộc abstraction và công nghệ ngoài. Composition root biết cả hai để lắp ráp.

### 3.5. Không đặt port trong package SDK

Nếu PaymentPort được định nghĩa trong package provider adapter, application phải import package triển khai để lấy abstraction. Điều đó đảo ngược hướng phụ thuộc.

Đặt port gần phía sử dụng hoặc trong module application có quyền sở hữu hợp đồng. Adapter import port và cung cấp implementation. Vị trí package nên phản ánh quyền sở hữu và hướng phụ thuộc.

## 4. Cấu hình bean rõ ràng và dễ đọc

Một composition root tốt làm rõ implementation nào được dùng và dependency được tạo ra như thế nào.

### 4.1. Một cấu hình cho một vùng trách nhiệm

Có thể tách cấu hình theo adapter hoặc module:

~~~text
configuration/
    ApplicationConfiguration.java
    PaymentConfiguration.java
    PersistenceConfiguration.java
    MessagingConfiguration.java
    SecurityConfiguration.java
~~~

PaymentConfiguration chỉ nên lắp ráp thành phần thanh toán. Nó không cần biết cách tạo mọi repository hoặc cấu hình bảo mật của toàn ứng dụng.

Phân chia theo trách nhiệm giúp review thay đổi và kiểm thử context theo phạm vi.

### 4.2. Tránh cấu hình bean rải rác không có quy ước

Nếu một bean được đăng ký đồng thời qua component scan, @Import, factory và auto-configuration không rõ ràng, có thể xuất hiện nhiều bean cùng type, implementation bị chọn ngoài ý muốn, cấu hình môi trường ghi đè nhau, test context khác production context và khó biết bean được tạo từ đâu.

Hãy xác định convention: bean nào dùng component scan, bean nào được tạo ở configuration, package nào được scan và nơi nào chọn implementation.

### 4.3. Không gọi phương thức @Bean như factory tùy tiện

Trong @Configuration mặc định có proxy, lời gọi giữa các phương thức @Bean được container điều phối để trả về bean instance. Nếu dùng proxyBeanMethods = false, gọi trực tiếp phương thức Java có thể tạo instance mới.

Thiết kế rõ hơn là nhận dependency qua tham số:

~~~java
@Configuration(proxyBeanMethods = false)
class AppConfiguration {
    @Bean
    ProviderClient providerClient(PaymentProperties properties) {
        return new ProviderClient(properties.baseUrl());
    }

    @Bean
    PaymentPort paymentPort(ProviderClient client) {
        return new ProviderPaymentAdapter(client);
    }
}
~~~

Không tự gọi providerClient(properties) từ phương thức paymentPort. Hãy để container giải quyết dependency.

### 4.4. Tránh cấu hình quá lớn

Một lớp cấu hình hàng trăm bean từ nhiều bounded context sẽ khó đọc và dễ trở thành điểm tập trung mọi thay đổi. Có thể chia thành các configuration class nhỏ, sau đó import chúng ở application entry point.

Tuy nhiên, không cần một file cấu hình cho mỗi bean. Chia theo nhóm trách nhiệm và ranh giới triển khai.

## 5. Binding cấu hình bằng @ConfigurationProperties

Các giá trị thay đổi theo môi trường như endpoint, timeout, tên secret hoặc giới hạn retry không nên được hard-code trong application service.

### 5.1. Định nghĩa properties có kiểu

Ví dụ với record:

~~~java
@ConfigurationProperties(prefix = "app.payment")
public record PaymentProperties(
    URI baseUrl,
    Duration connectTimeout,
    Duration readTimeout,
    String merchantAccount,
    String apiKeySecretName
) {}
~~~

Kích hoạt binding:

~~~java
@Configuration
@EnableConfigurationProperties(PaymentProperties.class)
public class PaymentConfiguration {
    // bean definitions
}
~~~

Hoặc dùng @ConfigurationPropertiesScan tại application entry point nếu dự án tổ chức scan theo convention.

### 5.2. Cấu hình trong application.yml

~~~yaml
app:
  payment:
    base-url: https://sandbox.payment.example
    connect-timeout: 500ms
    read-timeout: 2s
    merchant-account: demo-merchant
    api-key-secret-name: payment/api-key
~~~

Giá trị trên chỉ minh họa. Secret thực tế nên được lấy từ secret manager hoặc cơ chế bảo mật của môi trường, không lưu credential thật trong repository.

### 5.3. Validate cấu hình ngay khi khởi động

Một cấu hình sai nên khiến application fail fast trước khi nhận traffic:

~~~java
@ConfigurationProperties(prefix = "app.payment")
@Validated
public record PaymentProperties(
    @NotNull URI baseUrl,
    @NotNull Duration connectTimeout,
    @NotNull Duration readTimeout,
    @NotBlank String merchantAccount,
    @NotBlank String apiKeySecretName
) {
    @AssertTrue(message = "timeouts must be positive")
    public boolean isTimeoutsPositive() {
        return connectTimeout != null
            && readTimeout != null
            && !connectTimeout.isNegative()
            && !connectTimeout.isZero()
            && !readTimeout.isNegative()
            && !readTimeout.isZero();
    }
}
~~~

Tùy phiên bản Spring Boot và validation provider, cần thêm dependency validation phù hợp. Validation nên kiểm tra cả giá trị và quan hệ giữa các giá trị.

### 5.4. Tách cấu hình khỏi bí mật

Không nên lưu API key thật trong application.yml. Thay vào đó, cấu hình tên secret hoặc sử dụng integration của secret manager. Adapter nhận credential từ một thành phần hạ tầng có trách nhiệm và không đưa secret vào DTO nghiệp vụ, log hoặc exception công khai.

### 5.5. Cấu hình không phải chính sách nghiệp vụ tùy tiện

Timeout, endpoint và pool size là cấu hình vận hành. Ngưỡng nghiệp vụ như số lần thanh toán tối đa hoặc giới hạn hoàn tiền có thể là policy thuộc miền, dù chúng có thể được điều chỉnh bằng cấu hình. Hãy xác định ai sở hữu ý nghĩa và quy tắc kiểm tra của từng giá trị.

## 6. Profiles và chọn implementation theo môi trường

Spring Profiles cho phép đăng ký bean hoặc cấu hình chỉ trong một số môi trường. Đây là cách thường dùng để chọn adapter thật, sandbox hoặc fake trong test.

### 6.1. @Profile cho implementation

~~~java
@Configuration(proxyBeanMethods = false)
@Profile("payment-sandbox")
class SandboxPaymentConfiguration {
    @Bean
    PaymentPort paymentPort(SandboxPaymentClient client) {
        return new SandboxPaymentAdapter(client);
    }
}
~~~

Production có thể có cấu hình khác:

~~~java
@Configuration(proxyBeanMethods = false)
@Profile("payment-provider")
class ProviderPaymentConfiguration {
    @Bean
    PaymentPort paymentPort(ProviderClient client) {
        return new ProviderPaymentAdapter(client);
    }
}
~~~

Chỉ nên có một cấu hình hoạt động cung cấp PaymentPort trong một context. Nếu không có profile nào hoặc có nhiều profile cùng đăng ký một bean không phân biệt, ứng dụng có thể không khởi động hoặc chọn sai implementation.

### 6.2. Profiles không phải cơ chế phân quyền

Profile chọn cấu hình lúc khởi động, không thay thế authorization. Không dựa vào việc một profile không được bật để bảo vệ endpoint hoặc dữ liệu nhạy cảm.

### 6.3. Không mặc định dùng fake trong production

Một fake hoặc no-op adapter có thể hữu ích trong test, demo hoặc local development. Cấu hình production nên fail fast nếu thiếu implementation bắt buộc, thay vì âm thầm dùng fake khiến thao tác thanh toán hoặc lưu trữ không thực hiện.

### 6.4. Dùng property hoặc condition khi cần chọn theo cấu hình

@ConditionalOnProperty có thể đăng ký bean dựa trên property:

~~~java
@Configuration(proxyBeanMethods = false)
class PaymentAdapterConfiguration {

    @Bean
    @ConditionalOnProperty(
        prefix = "app.payment",
        name = "provider",
        havingValue = "acme"
    )
    PaymentPort acmePaymentPort(ProviderClient client) {
        return new ProviderPaymentAdapter(client);
    }
}
~~~

Giá trị app.payment.provider nên được validate và chỉ nhận tập giá trị được hỗ trợ. Không dùng string tùy ý để tải class hoặc tạo implementation bằng reflection mà không có kiểm soát.

## 7. Nhiều bean cùng interface: @Qualifier và @Primary

Một ứng dụng có thể có nhiều implementation của cùng port: provider thật, sandbox, fake, hoặc nhiều adapter theo khu vực.

### 7.1. Vấn đề nhiều candidate

~~~java
@Component
class CardPaymentAdapter implements PaymentPort { ... }

@Component
class WalletPaymentAdapter implements PaymentPort { ... }
~~~

Nếu một service nhận PaymentPort, Spring không biết chọn bean nào nếu không có quy tắc phân giải. Context có thể lỗi vì NoUniqueBeanDefinitionException.

### 7.2. Dùng @Qualifier

~~~java
@Configuration(proxyBeanMethods = false)
class PaymentConfiguration {
    @Bean
    @Qualifier("card")
    PaymentPort cardPaymentPort(CardProviderClient client) {
        return new CardPaymentAdapter(client);
    }

    @Bean
    @Qualifier("wallet")
    PaymentPort walletPaymentPort(WalletClient client) {
        return new WalletPaymentAdapter(client);
    }
}
~~~

Caller cần lựa chọn rõ:

~~~java
public CheckoutService(@Qualifier("card") PaymentPort paymentPort) {
    this.paymentPort = paymentPort;
}
~~~

Nếu việc lựa chọn provider là quyết định nghiệp vụ tại runtime, không nên inject một bean cố định rồi để service tự dò container. Có thể inject một registry hoặc factory được định nghĩa rõ với API theo nhu cầu, hoặc thiết kế một port có trách nhiệm định tuyến.

### 7.3. Dùng @Primary

@Primary đánh dấu bean ưu tiên khi có nhiều candidate cùng type:

~~~java
@Bean
@Primary
PaymentPort defaultPaymentPort(ProviderClient client) {
    return new ProviderPaymentAdapter(client);
}
~~~

Đây là lựa chọn phù hợp khi có một implementation mặc định rõ ràng. Không dùng @Primary để che giấu việc hệ thống có nhiều implementation mà caller cần phân biệt theo ngữ nghĩa.

### 7.4. Tránh bean name dựa vào chi tiết khó hiểu

Tên qualifier nên phản ánh vai trò hoặc lựa chọn có ý nghĩa, ví dụ primaryPayment, regionalPayment hoặc sandboxPayment. Tránh tên chung như service1 hoặc impl2.

Nếu một interface có nhiều implementation vì chúng phục vụ các capability khác nhau, hãy xem xét tách port theo vai trò thay vì gom tất cả vào một interface lớn.

## 8. Factory và strategy khi cần chọn implementation lúc chạy

Một số hệ thống chọn adapter dựa trên tenant, loại phương thức thanh toán hoặc khu vực. Việc lựa chọn nên được biểu diễn bằng một abstraction có ý nghĩa thay vì Service Locator.

### 8.1. Factory có hợp đồng rõ

~~~java
public interface PaymentPortResolver {
    PaymentPort forAccount(PaymentAccountId accountId);
}
~~~

Implementation resolver có thể nhận một tập adapter đã được Spring inject:

~~~java
@Component
public class DefaultPaymentPortResolver implements PaymentPortResolver {
    private final Map<String, PaymentPort> providers;
    private final PaymentAccountRegistry accounts;

    public DefaultPaymentPortResolver(
            Map<String, PaymentPort> providers,
            PaymentAccountRegistry accounts) {
        this.providers = providers;
        this.accounts = accounts;
    }

    @Override
    public PaymentPort forAccount(PaymentAccountId accountId) {
        String provider = accounts.providerFor(accountId);
        PaymentPort port = providers.get(provider);
        if (port == null) {
            throw new UnsupportedPaymentProvider(provider);
        }
        return port;
    }
}
~~~

Ví dụ này minh họa factory có hợp đồng. Trong ứng dụng thật, map key nên được quản lý tường minh, provider name cần được validate, và việc trả một port có trạng thái/lifecycle phù hợp cần được cân nhắc. Với singleton adapter stateless, registry có thể giữ các bean singleton.

### 8.2. Đừng biến factory thành service locator tổng quát

Factory tốt cung cấp một quyết định cụ thể: chọn PaymentPort cho PaymentAccountId. Service Locator tổng quát cho phép caller yêu cầu bất kỳ bean nào theo type hoặc tên, làm dependency ẩn và mở rộng quyền truy cập container.

Một API kiểu getBean(Class<T>) không nên xuất hiện trong application service.

### 8.3. Khi nào dùng Strategy?

Strategy phù hợp khi nhiều thuật toán hoặc provider cùng thực hiện một hợp đồng và việc lựa chọn là một phần có ý nghĩa của use case. Strategy có thể được Spring tạo thành nhiều bean và một selector chọn implementation theo dữ liệu đầu vào.

Không cần Strategy nếu chỉ có một implementation và không có lý do thay đổi. Tránh tạo abstraction chỉ để bọc một lớp duy nhất mà không tạo ranh giới có ích.

## 9. Bean scope và vòng đời

Spring mặc định tạo bean singleton trong một ApplicationContext. Singleton là một instance được chia sẻ trong context, không phải một instance cho toàn bộ cluster hoặc mọi JVM.

### 9.1. Singleton

Phù hợp với service stateless, adapter và client thread-safe:

~~~java
@Service
public class CheckoutService {
    private final PaymentPort paymentPort;
    // immutable dependencies and stateless behavior
}
~~~

Singleton bean không nên giữ dữ liệu request hoặc trạng thái mutable theo người dùng nếu nhiều request có thể truy cập đồng thời.

### 9.2. Prototype

Prototype tạo instance mới mỗi lần container resolve bean theo cơ chế tương ứng. Nhưng inject prototype trực tiếp vào singleton thường chỉ lấy một instance tại thời điểm tạo singleton. Nếu cần tạo instance mới theo từng thao tác, dùng ObjectProvider, factory hoặc provider abstraction có chủ đích.

### 9.3. Request và session scope

Web application có thể dùng request/session scope cho dữ liệu gắn với vòng đời HTTP request hoặc session. Không đưa request-scoped object vào singleton theo cách khiến nó bị giữ lâu hơn vòng đời. Spring có proxy hoặc provider để giải quyết một số trường hợp, nhưng thiết kế cần cân nhắc tính đồng thời và ranh giới.

### 9.4. Lifecycle callbacks

Spring hỗ trợ các callback như @PostConstruct, @PreDestroy, InitializingBean, DisposableBean hoặc cấu hình destroy method.

Ví dụ:

~~~java
@Bean(destroyMethod = "close")
ProviderClient providerClient(PaymentProperties properties) {
    return new ProviderClient(properties.baseUrl());
}
~~~

Nếu client quản lý connection pool hoặc thread, cần đóng đúng lúc application context dừng. Không để application service tự quản lý lifecycle của SDK client nếu nó chỉ sử dụng PaymentPort.

### 9.5. Tránh mutable singleton

Ví dụ nguy hiểm:

~~~java
@Component
class CurrentTenantContext {
    private String tenantId;

    void setTenant(String tenantId) {
        this.tenantId = tenantId;
    }
}
~~~

Nếu nhiều request đồng thời dùng cùng singleton, tenant của request này có thể ghi đè request khác. Hãy truyền context qua tham số, dùng abstraction context an toàn theo request hoặc cơ chế context propagation phù hợp.

## 10. Tránh Service Locator và ApplicationContext trong nghiệp vụ

Service Locator là một đối tượng mà các thành phần gọi vào để tìm dependency khi cần. Nó che giấu dependency thay vì công khai chúng.

### 10.1. Ví dụ Service Locator

~~~java
@Service
public class CheckoutService {
    private final ApplicationContext context;

    public CheckoutService(ApplicationContext context) {
        this.context = context;
    }

    public void checkout(OrderId orderId) {
        PaymentPort payment = context.getBean(PaymentPort.class);
        // business operation
    }
}
~~~

Chữ ký CheckoutService chỉ thể hiện nó phụ thuộc ApplicationContext. Người đọc không biết nó cần PaymentPort, có thể còn cần nhiều bean khác được tra cứu tùy nhánh chạy.

### 10.2. Constructor injection làm dependency hiển thị

~~~java
@Service
public class CheckoutService {
    private final PaymentPort paymentPort;

    public CheckoutService(PaymentPort paymentPort) {
        this.paymentPort = paymentPort;
    }
}
~~~

Dependency được thể hiện ngay ở constructor. Unit test có thể truyền fake mà không cần khởi động Spring.

### 10.3. Khi nào ApplicationContext được chấp nhận?

Một số infrastructure integration, framework extension, plugin loader hoặc bootstrap code có thể cần tương tác với container. Nếu phải dùng, giữ nó ở rìa và bọc trong abstraction hẹp. Không truyền ApplicationContext vào domain object hoặc application service để chúng tự tìm dependency.

### 10.4. Tránh static access tới bean

Một lớp utility lưu static ApplicationContext rồi cung cấp getBean() vẫn là Service Locator, dù cú pháp ngắn hơn. Nó tạo dependency ẩn, làm test khó cô lập và khiến đối tượng phụ thuộc trạng thái global.

## 11. Cấu hình theo môi trường mà không làm rò rỉ policy

Một ứng dụng có thể chạy local, test, staging và production. Cấu hình hạ tầng có thể khác nhau trong khi hợp đồng nghiệp vụ giữ nguyên.

### 11.1. Tách cấu hình base và profile

~~~yaml
# application.yml
app:
  payment:
    connect-timeout: 500ms
    read-timeout: 2s
~~~

~~~yaml
# application-local.yml
app:
  payment:
    base-url: http://localhost:9090
    merchant-account: local
~~~

~~~yaml
# application-prod.yml
app:
  payment:
    base-url: https://payment.example
    merchant-account: production
~~~

Secret production nên được inject từ secret manager hoặc môi trường bảo mật.

### 11.2. Tránh nhiều profile loại trừ lẫn nhau không rõ ràng

Nếu payment-sandbox và payment-prod cùng được bật, hai bean PaymentPort có thể cùng xuất hiện. Hãy định nghĩa profile mutually exclusive, validate cấu hình, dùng condition với một property rõ, kiểm thử context cho từng profile quan trọng và fail fast nếu không có đúng một implementation.

### 11.3. Đừng đặt business mode chỉ trong profile

Profile là lựa chọn cấu hình lúc khởi động. Nếu một tenant có chính sách thanh toán khác tenant khác, profile không phù hợp vì một process có thể phục vụ nhiều tenant. Hãy biểu diễn policy hoặc account selection qua domain/configuration registry có hợp đồng, và giữ chi tiết provider ở adapter.

## 12. Auto-configuration và ranh giới module

Spring Boot auto-configuration có thể tạo bean dựa trên classpath, properties và điều kiện. Nó giúp tích hợp thư viện thuận tiện nhưng cũng có thể làm composition root khó quan sát nếu không biết bean nào được đăng ký.

### 12.1. Khi nào dùng auto-configuration?

Phù hợp với thư viện tích hợp muốn cung cấp cấu hình mặc định, starter tái sử dụng giữa nhiều ứng dụng, bean chỉ tạo khi có class hoặc property cần thiết và cấu hình có thể được override có chủ đích.

### 12.2. Điều kiện rõ ràng

Các annotation như @ConditionalOnClass, @ConditionalOnMissingBean và @ConditionalOnProperty giúp giới hạn khi nào cấu hình được áp dụng.

Ví dụ:

~~~java
@Configuration(proxyBeanMethods = false)
@ConditionalOnClass(ProviderClient.class)
@ConditionalOnProperty(
    prefix = "app.payment",
    name = "enabled",
    havingValue = "true"
)
class ProviderPaymentAutoConfiguration {

    @Bean
    @ConditionalOnMissingBean(PaymentPort.class)
    PaymentPort paymentPort(ProviderClient client) {
        return new ProviderPaymentAdapter(client);
    }
}
~~~

Đây là ví dụ minh họa. Trong một starter thật, cần xác định rõ package, metadata auto-configuration theo phiên bản Spring Boot và cách người dùng override bean.

### 12.3. Không để auto-configuration thay thế kiến trúc

Auto-configuration có thể tạo bean đúng kỹ thuật nhưng không quyết định được port nào thuộc module nào hoặc policy nào cần được bảo vệ. Ứng dụng vẫn cần composition root và quy tắc ownership.

### 12.4. Module configuration

Một module có thể cung cấp configuration class riêng:

~~~java
@Configuration(proxyBeanMethods = false)
public class PaymentModuleConfiguration {
    // beans owned by payment integration module
}
~~~

Application entry point import module configuration:

~~~java
@SpringBootApplication
@Import({
    PaymentModuleConfiguration.class,
    PersistenceModuleConfiguration.class
})
public class Application {
    public static void main(String[] args) {
        SpringApplication.run(Application.class, args);
    }
}
~~~

Điều này làm composition root thể hiện các module được lắp ráp. Trong dự án dùng component scan, cần kiểm soát base package để tránh quét nhầm adapter hoặc test configuration.

## 13. Kiểm thử composition root và bean configuration

Unit test và Spring context test kiểm tra những khía cạnh khác nhau.

### 13.1. Unit test application service không cần Spring

~~~java
class CheckoutServiceTest {
    @Test
    void authorizesPaymentThroughPort() {
        FakePaymentPort payment = new FakePaymentPort();
        CheckoutService service = new CheckoutService(payment);

        service.checkout(sampleOrder());

        assertThat(payment.authorizedOrders())
            .contains(sampleOrder().id());
    }
}
~~~

Test này chứng minh CheckoutService phụ thuộc PaymentPort và có thể chạy với fake. Nó không kiểm tra Spring đã đăng ký đúng bean.

### 13.2. Context test kiểm tra wiring

~~~java
@SpringBootTest
class PaymentConfigurationTest {
    @Autowired
    ApplicationContext context;

    @Test
    void registersPaymentPort() {
        assertThat(context.getBean(PaymentPort.class))
            .isInstanceOf(ProviderPaymentAdapter.class);
    }
}
~~~

Test nên dùng cấu hình test phù hợp và tránh gọi API thật. Có thể thay ProviderClient bằng fake hoặc test bean.

### 13.3. Test theo profile

~~~java
@SpringBootTest
@ActiveProfiles("payment-sandbox")
class SandboxPaymentConfigurationTest {
    @Autowired
    PaymentPort paymentPort;

    @Test
    void usesSandboxAdapter() {
        assertThat(paymentPort)
            .isInstanceOf(SandboxPaymentAdapter.class);
    }
}
~~~

Thêm test cấu hình production hoặc context runner để phát hiện trường hợp thiếu bean hoặc có nhiều bean cùng type.

### 13.4. Test properties validation

Khởi động context với timeout âm, endpoint thiếu hoặc provider không được hỗ trợ và xác nhận application fail fast. Không đợi đến request đầu tiên mới phát hiện cấu hình sai.

### 13.5. Test architecture

Có thể dùng ArchUnit hoặc công cụ tương đương để kiểm tra domain không import Spring, application không import SDK provider, adapter có thể phụ thuộc application port và domain không phụ thuộc infrastructure.

Ví dụ minh họa với ArchUnit:

~~~java
@AnalyzeClasses(packages = "com.example")
class ArchitectureRulesTest {
    @ArchTest
    static final ArchRule domainMustNotDependOnSpring =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAPackage("org.springframework..");
}
~~~

Quy tắc cụ thể cần khớp package và kiến trúc của dự án.

### 13.6. Test context không thay thế unit test

@SpringBootTest khởi động context đầy đủ có thể chậm và làm test phụ thuộc nhiều cấu hình. Dùng unit test cho logic, context test cho wiring, slice test cho một vùng framework và integration test cho ranh giới bên ngoài.

## 14. Những sai lầm thường gặp

### 14.1. Tạo dependency bên trong service

new ProviderClient() trong application service làm lộ implementation và cấu hình. Hãy tạo client tại composition root rồi inject qua port.

### 14.2. Inject ApplicationContext vào nghiệp vụ

Service tự gọi getBean() che giấu dependency và biến container thành Service Locator. Dùng constructor injection hoặc factory có hợp đồng cụ thể.

### 14.3. Dùng field injection làm dependency khó nhìn

~~~java
@Autowired
private PaymentPort paymentPort;
~~~

Field injection khiến đối tượng có thể tồn tại trước khi field được gán và làm unit test cần reflection hoặc Spring. Ưu tiên constructor injection cho dependency bắt buộc.

### 14.4. Dùng @Primary để che mơ hồ

Nếu nhiều implementation mang ngữ nghĩa khác nhau, chọn mặc định có thể che lỗi thiết kế. Dùng qualifier hoặc resolver có hợp đồng rõ, hoặc tách port.

### 14.5. Cấu hình production âm thầm dùng fake

No-op hoặc sandbox adapter có thể khiến hệ thống báo thành công trong khi không thực hiện tác vụ thật. Production cần cấu hình bắt buộc và fail fast nếu thiếu.

### 14.6. Đưa cấu hình hạ tầng vào domain

Domain không nên nhận URL, API key, SDK client hoặc connection pool. Cấu hình hạ tầng thuộc adapter và composition root.

### 14.7. Singleton giữ state theo request

Bean singleton mutable có thể tạo race condition và rò rỉ dữ liệu giữa request. Dùng immutable dependencies, truyền context qua tham số hoặc scope phù hợp.

### 14.8. Lạm dụng profile

Profile phù hợp cho lựa chọn lúc khởi động, không phù hợp cho quyết định theo từng tenant hoặc từng request. Dùng policy/factory có hợp đồng khi lựa chọn diễn ra lúc chạy.

### 14.9. Cấu hình bean quá phân tán

Đăng ký bean không có quy ước khiến khó biết implementation nào được dùng. Nhóm configuration theo module và kiểm thử context.

### 14.10. Để application service phụ thuộc annotation Spring không cần thiết

Một số ứng dụng chấp nhận @Service trong application layer để component scan. Tuy nhiên, domain model và logic cốt lõi nên tránh phụ thuộc framework nếu không cần. Có thể dùng @Bean để đăng ký lớp thuần Java khi cần giữ module độc lập hơn.

## 15. Quy trình thiết kế composition root

Khi thêm một adapter hoặc thay implementation trong ứng dụng Spring, hãy:

1. **Xác định caller và nhu cầu:** application service cần khả năng nào?
2. **Định nghĩa port:** dùng kiểu và ngữ nghĩa thuộc ứng dụng.
3. **Tạo adapter:** triển khai port và cô lập SDK/giao thức.
4. **Xác định bean ownership:** lớp nào dùng component scan, lớp nào cần @Bean.
5. **Tạo configuration properties:** endpoint, timeout, giới hạn và secret reference.
6. **Validate cấu hình:** fail fast khi thiếu hoặc sai giá trị.
7. **Lắp ráp ở composition root:** tạo client, mapper, adapter và inject port.
8. **Chọn implementation:** profile, condition, qualifier hoặc resolver theo nhu cầu thực.
9. **Xác định lifecycle/scope:** singleton stateless, resource cleanup và context phù hợp.
10. **Kiểm thử:** unit test, context test, profile test, property validation và architecture test.
11. **Quan sát startup:** xác nhận bean được đăng ký đúng và không có dependency mơ hồ.
12. **Review thay đổi:** application/domain không cần biết implementation mới.

## 16. Checklist review

Trước khi chấp nhận cấu hình Spring, hãy hỏi:

- [ ] Composition root có thể hiện rõ nơi chọn implementation?
- [ ] Application service nhận dependency qua constructor?
- [ ] Port thuộc hợp đồng ứng dụng và không dùng kiểu SDK?
- [ ] Adapter là nơi duy nhất biết chi tiết provider?
- [ ] Bean được đăng ký rõ qua component scan hoặc @Bean?
- [ ] Configuration class được nhóm theo trách nhiệm?
- [ ] Properties có kiểu, được validate và không chứa secret thật trong repository?
- [ ] Profiles/conditions chọn đúng một implementation bắt buộc?
- [ ] Nhiều bean cùng type được phân giải bằng qualifier hoặc quy tắc rõ?
- [ ] Runtime selection dùng factory/resolver cụ thể thay vì Service Locator?
- [ ] Bean scope và lifecycle phù hợp với thread safety và tài nguyên?
- [ ] Không có ApplicationContext hoặc static bean lookup trong nghiệp vụ?
- [ ] Có context test cho wiring và architecture test cho hướng phụ thuộc?
- [ ] Production fail fast khi thiếu cấu hình hoặc implementation?

## 17. Ghi nhớ

- Composition root là điểm tập trung lắp ráp implementation cụ thể thành đồ thị dependency của ứng dụng.
- Spring IoC container quản lý bean; application service nên nhận abstraction qua constructor thay vì tự tìm bean.
- @Component phù hợp với lớp ứng dụng được scan; @Bean phù hợp khi cần tạo và cấu hình đối tượng tường minh, đặc biệt là thư viện ngoài.
- Port thuộc hợp đồng ứng dụng; adapter triển khai port và giữ chi tiết SDK/giao thức ở rìa.
- @ConfigurationProperties giúp cấu hình có kiểu và validate; secret cần được quản lý bằng cơ chế bảo mật.
- @Profile, conditions, @Qualifier và @Primary là công cụ chọn bean, cần quy tắc rõ và kiểm thử.
- Factory có hợp đồng cụ thể có thể chọn implementation lúc chạy; ApplicationContext lookup trong nghiệp vụ là Service Locator.
- Bean scope và lifecycle ảnh hưởng đến an toàn đồng thời và quản lý tài nguyên.
- Unit test kiểm tra logic; context test kiểm tra wiring; architecture test bảo vệ hướng phụ thuộc.

Khi composition root giữ việc tạo và lựa chọn implementation ở rìa ứng dụng, các thành phần nghiệp vụ chỉ cần biết hợp đồng cộng tác. Nhóm có thể thay adapter, SDK hoặc cấu hình triển khai mà không đưa quyết định lắp ráp vào từng service.
