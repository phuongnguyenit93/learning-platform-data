# Đặt việc ghép nối đối tượng tại composition root

Dependency Injection (DI) giúp một thành phần nhận những đối tượng mà nó cần từ bên ngoài. Tuy nhiên, để DI tạo ra ranh giới rõ ràng, hệ thống cũng cần một nơi chịu trách nhiệm chọn implementation, tạo đối tượng và nối chúng thành một đồ thị cộng tác hoàn chỉnh. Nơi đó được gọi là **composition root**.

Composition root là điểm khởi tạo ứng dụng hoặc một phạm vi chạy, nơi các implementation cụ thể được kết nối với các hợp đồng mà phần nghiệp vụ sử dụng. Nó biết cả abstraction lẫn chi tiết triển khai, vì vậy có thể quyết định dùng repository nào, adapter nào, cấu hình nào và vòng đời đối tượng ra sao. Các lớp nghiệp vụ chỉ khai báo nhu cầu qua constructor hoặc tham số; chúng không tự tìm implementation và không tự lắp ghép toàn bộ đồ thị phụ thuộc.

Đặt việc ghép nối tại composition root giúp tập trung quyết định triển khai, làm rõ vòng đời đối tượng, thay implementation dễ hơn và giữ phần nghiệp vụ độc lập với framework hoặc môi trường chạy.

## 1. Vì sao cần một nơi ghép nối tập trung?

Một ứng dụng có thể gồm các thành phần như:

- CheckoutService điều phối nghiệp vụ thanh toán.
- OrderRepository đọc và lưu đơn hàng.
- PaymentPort đại diện khả năng yêu cầu thanh toán.
- ProviderPaymentAdapter gọi API của nhà cung cấp.
- Clock cung cấp thời gian hiện tại.
- NotificationSender gửi thông báo.

Các thành phần này tạo thành một đồ thị phụ thuộc. Nếu mỗi lớp tự tạo các dependency của nó bằng new, cấu hình hoặc tra cứu toàn cục, quyết định khởi tạo sẽ bị phân tán:

~~~java
public final class CheckoutService {
    private final OrderRepository orders =
            new JpaOrderRepository();
    private final PaymentPort payments =
            new ProviderPaymentAdapter(
                    new ProviderClient("https://payments.example")
            );

    public Receipt checkout(OrderId orderId) {
        // ...
    }
}
~~~

Đoạn mã trên làm CheckoutService biết implementation cụ thể, cách tạo client và endpoint. Muốn dùng repository giả trong test hoặc đổi nhà cung cấp, phải sửa lớp nghiệp vụ. Nếu nhiều lớp tự tạo dependency theo cách tương tự, cấu hình bị lặp và các phiên bản implementation có thể không đồng nhất.

Với constructor injection, lớp chỉ nêu những gì nó cần:

~~~java
public final class CheckoutService {
    private final OrderRepository orders;
    private final PaymentPort payments;

    public CheckoutService(
            OrderRepository orders,
            PaymentPort payments
    ) {
        this.orders = Objects.requireNonNull(orders);
        this.payments = Objects.requireNonNull(payments);
    }
}
~~~

Composition root quyết định truyền implementation nào vào:

~~~java
OrderRepository orders = new JpaOrderRepository(dataSource);
PaymentPort payments = new ProviderPaymentAdapter(providerClient);
CheckoutService checkout = new CheckoutService(orders, payments);
~~~

CheckoutService không còn cần biết repository được lưu bằng JPA hay thanh toán dùng nhà cung cấp nào. Những quyết định đó nằm ở nơi khởi tạo ứng dụng.

## 2. Composition root là gì và nằm ở đâu?

Composition root là điểm gần entry point của ứng dụng nhất có đủ thông tin để lắp ghép các thành phần. Tùy loại ứng dụng, nó có thể là:

- Hàm main hoặc lớp bootstrap của ứng dụng dòng lệnh.
- Cấu hình khởi động của web application.
- Startup module của một worker hoặc consumer.
- Điểm khởi tạo một tiến trình nền.
- Một factory ở ranh giới của plugin hoặc một module có vòng đời độc lập.
- Phần cấu hình DI container được gọi từ entry point.

Một ứng dụng có thể có một composition root chính cho toàn bộ tiến trình, cùng các factory nhỏ để tạo đồ thị phụ thuộc theo từng phạm vi như request, job hoặc phiên làm việc. Điều quan trọng là việc lựa chọn implementation cụ thể vẫn được thực hiện ở ranh giới khởi tạo có chủ sở hữu rõ ràng.

Composition root thường thực hiện bốn việc:

1. Đọc và xác thực cấu hình môi trường.
2. Tạo các dependency gốc như connection pool, HTTP client, logger hoặc clock.
3. Tạo adapter và dịch vụ ứng dụng, nối chúng qua constructor hoặc container.
4. Khởi động server, worker hoặc vòng lặp xử lý.

~~~mermaid
flowchart TB
    E[Application Entry Point] --> C[Composition Root]
    C --> CFG[Validated Configuration]
    C --> INFRA[Infrastructure Adapters]
    C --> APP[Application Services]
    C --> HOST[HTTP Server / Worker Host]
    APP --> PORTS[Ports and Interfaces]
    INFRA -. "implements" .-> PORTS
    HOST --> APP
~~~

Composition root là nơi được phép biết cả abstraction lẫn implementation. Những lớp nghiệp vụ ở bên trong chỉ nên phụ thuộc vào hợp đồng mà chúng cần.

## 3. Xây dựng đồ thị đối tượng từ ngoài vào trong

Khi lắp ghép, hãy bắt đầu từ đối tượng ở tầng ngoài cùng và lần theo constructor để tìm các dependency cần tạo. Ví dụ:

~~~java
public final class CheckoutService {
    private final OrderRepository orders;
    private final PaymentPort payments;
    private final Clock clock;

    public CheckoutService(
            OrderRepository orders,
            PaymentPort payments,
            Clock clock
    ) {
        this.orders = orders;
        this.payments = payments;
        this.clock = clock;
    }
}

public final class ProviderPaymentAdapter implements PaymentPort {
    private final ProviderClient client;

    public ProviderPaymentAdapter(ProviderClient client) {
        this.client = client;
    }
}
~~~

Đồ thị cần tạo có thể được biểu diễn:

~~~text
CheckoutService
  ├── OrderRepository
  │     └── DataSource
  ├── PaymentPort
  │     └── ProviderPaymentAdapter
  │            └── ProviderClient
  └── Clock
~~~

Composition root tạo các nút từ dependency thấp nhất lên các service cấp cao:

~~~java
public final class Application {
    public static void main(String[] args) {
        AppConfig config = AppConfig.loadAndValidate();

        DataSource dataSource = createDataSource(config.database());
        ProviderClient providerClient =
                new ProviderClient(config.payment().endpoint(),
                                   config.payment().apiKey());

        OrderRepository orders =
                new JpaOrderRepository(dataSource);
        PaymentPort payments =
                new ProviderPaymentAdapter(providerClient);

        CheckoutService checkout =
                new CheckoutService(orders, payments, Clock.systemUTC());

        HttpServer server = createHttpServer(checkout, config.http());
        server.start();
    }
}
~~~

Đây là ví dụ cấu trúc; các hàm tạo server và DataSource được lược giản. Trong ứng dụng thực tế, cần quản lý việc đóng server, connection pool và client khi tiến trình dừng. Composition root hoặc application host là nơi phù hợp để sở hữu vòng đời của các tài nguyên cấp tiến trình.

## 4. Chỉ để implementation cụ thể xuất hiện tại ranh giới ghép nối

Một quy tắc hữu ích là: lớp nghiệp vụ khai báo hợp đồng nó cần; composition root chọn lớp thực hiện hợp đồng đó.

Ví dụ, CheckoutService cần khả năng thanh toán:

~~~java
public interface PaymentPort {
    PaymentOutcome collect(
            OrderId orderId,
            Money amount,
            PaymentRequestId requestId
    );
}
~~~

Các implementation có thể khác nhau:

~~~java
public final class ProviderAPaymentAdapter implements PaymentPort {
    // Tích hợp nhà cung cấp A
}

public final class ProviderBPaymentAdapter implements PaymentPort {
    // Tích hợp nhà cung cấp B
}

public final class FakePaymentAdapter implements PaymentPort {
    // Dùng trong kiểm thử
}
~~~

Composition root có thể chọn adapter theo cấu hình:

~~~java
PaymentPort paymentPort = switch (config.payment().provider()) {
    case "provider-a" -> new ProviderAPaymentAdapter(providerAClient);
    case "provider-b" -> new ProviderBPaymentAdapter(providerBClient);
    default -> throw new IllegalStateException(
            "Unsupported payment provider"
    );
};
~~~

Lớp nghiệp vụ không cần có if/else để lựa chọn nhà cung cấp. Quyết định đó thuộc về cấu hình triển khai. Nếu cần thêm nhà cung cấp, nhóm thêm adapter và cập nhật composition root; hợp đồng và logic sử dụng có thể giữ nguyên nếu ngữ nghĩa thanh toán tương thích.

Không nên để service tự kiểm tra biến môi trường rồi tự khởi tạo adapter. Điều đó biến service thành cả nơi thực hiện nghiệp vụ lẫn nơi quyết định cấu hình hạ tầng.

## 5. Composition root và Dependency Inversion

Dependency Inversion Principle (DIP) yêu cầu chính sách cấp cao không phụ thuộc trực tiếp vào chi tiết cấp thấp; cả hai nên phụ thuộc vào abstraction phù hợp. Composition root là nơi nối các phía đó lại.

~~~mermaid
flowchart TB
    subgraph CORE["Chính sách cấp cao"]
        S[CheckoutService]
        P[PaymentPort]
        S --> P
    end
    subgraph DETAIL["Chi tiết hạ tầng"]
        A[ProviderPaymentAdapter]
        SDK[Provider SDK]
        A --> SDK
        A -. "implements" .-> P
    end
    ROOT[Composition Root] --> S
    ROOT --> A
~~~

Hướng phụ thuộc mã nguồn đi từ adapter đến hợp đồng mà nó thực hiện; service cấp cao cũng tham chiếu hợp đồng đó. Composition root biết cả hai phía để tạo object graph. Vì vậy, DIP không có nghĩa là ứng dụng không được tạo đối tượng cụ thể; nó có nghĩa là việc tạo và lựa chọn chi tiết được đặt ở ranh giới thích hợp.

Một dấu hiệu tốt là có thể thay ProviderPaymentAdapter bằng FakePaymentAdapter trong test hoặc bằng adapter khác trong môi trường triển khai mà không sửa CheckoutService.

## 6. Ghép nối thủ công và sử dụng DI container

Có hai cách phổ biến để triển khai composition root.

### Ghép nối thủ công

Với ứng dụng nhỏ hoặc đồ thị phụ thuộc vừa phải, có thể tạo đối tượng trực tiếp trong hàm khởi động:

~~~java
DataSource dataSource = createDataSource(config);
OrderRepository repository = new JpaOrderRepository(dataSource);
PaymentPort payment = new ProviderPaymentAdapter(providerClient);
CheckoutService checkout =
        new CheckoutService(repository, payment, clock);
~~~

Ưu điểm:

- Luồng tạo đối tượng hiển thị rõ ràng.
- Không cần thêm framework.
- Dễ tìm nơi chọn implementation và cấu hình.
- Phù hợp khi số lượng module và vòng đời đối tượng còn đơn giản.

Khi đồ thị lớn, ghép nối thủ công có thể dài và lặp. Khi đó, DI container giúp quản lý việc tạo, chia sẻ và giải phóng đối tượng.

### Dùng DI container

Container đọc cấu hình đăng ký hoặc annotation để tạo dependency graph và cung cấp đối tượng cho consumer. Ví dụ Spring:

~~~java
@Configuration
public class PaymentConfiguration {
    @Bean
    PaymentPort paymentPort(
            ProviderClient client,
            AppConfig config
    ) {
        return switch (config.payment().provider()) {
            case "provider-a" -> new ProviderAPaymentAdapter(client);
            case "provider-b" -> new ProviderBPaymentAdapter(client);
            default -> throw new IllegalStateException(
                    "Unsupported payment provider"
            );
        };
    }
}
~~~

Và service nhận dependency qua constructor:

~~~java
@Service
public class CheckoutService {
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

Trong Spring, cấu hình @Configuration và bean registration là một phần của composition root do framework quản lý. Constructor vẫn thể hiện dependency của service. Việc dùng container không làm mất yêu cầu thiết kế hợp đồng rõ ràng.

Container nên được xem là công cụ thực hiện composition, không phải nơi mọi lớp có thể truy vấn tùy ý. Nếu service nhận ApplicationContext hoặc BeanFactory rồi tự tìm bean theo tên, nó đang sử dụng Service Locator và che giấu dependency thực sự.

## 7. Tránh Service Locator và khởi tạo phân tán

Service Locator cung cấp một registry toàn cục hoặc container để đối tượng tự tìm dependency khi cần:

~~~java
public final class CheckoutService {
    public Receipt checkout(OrderId id) {
        PaymentPort payment =
                ServiceRegistry.resolve(PaymentPort.class);
        // ...
    }
}
~~~

Constructor không thể hiện PaymentPort là dependency. Khi đọc chữ ký của lớp, người review không biết nó cần gì; test cũng phải cấu hình registry toàn cục. Dependency có thể xuất hiện ở bất kỳ nhánh thực thi nào.

Constructor injection làm dependency hiển thị:

~~~java
public final class CheckoutService {
    private final PaymentPort payment;

    public CheckoutService(PaymentPort payment) {
        this.payment = payment;
    }
}
~~~

Tương tự, tránh tạo dependency hạ tầng bên trong nhiều service:

~~~java
// Không nên: mỗi service tự tạo HTTP client và cấu hình riêng
ProviderClient client = new ProviderClient(readApiKeyFromEnvironment());
~~~

Tạo client ở composition root, xác thực cấu hình một lần và truyền client cho adapter. Như vậy, timeout, connection pool, authentication và chính sách retry có thể được quản lý nhất quán.

Không phải mọi lời gọi new đều sai. Một đối tượng giá trị nhỏ, bất biến và thuộc trách nhiệm của lớp có thể được tạo trực tiếp. Điều cần tập trung ở composition root là các dependency có vòng đời, cấu hình, khả năng thay thế hoặc kết nối với hạ tầng.

## 8. Quản lý vòng đời đối tượng

Ghép nối đúng implementation vẫn chưa đủ; composition root cần xác định mỗi đối tượng sống trong bao lâu. Những vòng đời thường gặp:

| Vòng đời | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Singleton / application | Một instance trong phạm vi tiến trình hoặc container | Cấu hình bất biến, connection pool, adapter stateless |
| Scoped / request | Một instance trong phạm vi request hoặc transaction | Request context, unit of work |
| Transient | Tạo instance mới mỗi lần được yêu cầu | Builder hoặc đối tượng ngắn hạn, nhẹ |
| Job / message scope | Một instance cho một tác vụ hoặc thông điệp | Context xử lý message, transaction của job |

Không nên chọn vòng đời chỉ vì framework cung cấp sẵn. Hãy xem xét trạng thái mutable, thread safety, tài nguyên và chi phí tạo đối tượng.

Ví dụ:

- DataSource hoặc HTTP connection pool thường được chia sẻ ở phạm vi ứng dụng vì bản thân nó quản lý pool kết nối.
- EntityManager hoặc unit of work thường gắn với transaction hoặc request tùy framework; không nên chia sẻ một instance mutable giữa các request đồng thời.
- CheckoutService có thể singleton nếu stateless và mọi dependency của nó an toàn khi dùng đồng thời.
- RequestContext cần được tạo theo request để không rò dữ liệu người dùng giữa các request.

### Tránh captive dependency

Captive dependency xảy ra khi một đối tượng sống lâu giữ tham chiếu đến một dependency có vòng đời ngắn hơn. Ví dụ, singleton service giữ một request-scoped context trong field; request sau có thể dùng nhầm context cũ hoặc đối tượng đã hết vòng đời.

Khi một singleton cần thao tác theo request, hãy truyền request context qua tham số phương thức, dùng factory/provider có chủ đích hoặc để container quản lý scope đúng cách. Không lưu dữ liệu request vào field của singleton.

## 9. Đọc và xác thực cấu hình tại composition root

Composition root là nơi phù hợp để chuyển cấu hình thô từ môi trường thành object cấu hình đã xác thực. Ví dụ, endpoint thanh toán, timeout, tên provider và thông tin xác thực có thể được đọc từ environment hoặc secret store ở bước khởi động.

~~~java
public record PaymentConfig(
        String provider,
        URI endpoint,
        Duration timeout,
        Secret apiKey
) {
    public PaymentConfig {
        Objects.requireNonNull(provider);
        Objects.requireNonNull(endpoint);
        Objects.requireNonNull(timeout);
        Objects.requireNonNull(apiKey);

        if (timeout.isZero() || timeout.isNegative()) {
            throw new IllegalArgumentException(
                    "Payment timeout must be positive"
            );
        }
    }
}
~~~

Khi cấu hình thiếu hoặc không hợp lệ, ứng dụng nên thất bại sớm với thông báo vận hành rõ ràng. Không để mỗi service tự đọc biến môi trường và phát hiện lỗi vào thời điểm xử lý request.

Composition root cũng cần tránh ghi secret vào log hoặc hiển thị trong exception. Nó có thể tạo client đã cấu hình và chỉ truyền client đó cho adapter cần sử dụng.

## 10. Composition root trong nhiều ứng dụng và module

Một hệ thống có thể có nhiều entry point: web API, background worker, scheduled job và command-line tool. Mỗi tiến trình có composition root riêng, nhưng có thể tái sử dụng các module cấu hình chung.

~~~mermaid
flowchart TB
    subgraph WEB["Web Process"]
        W[Web Composition Root]
        WS[Checkout Use Case]
        W --> WS
    end
    subgraph WORKER["Worker Process"]
        R[Worker Composition Root]
        RS[Payment Reconciliation Job]
        R --> RS
    end
    subgraph SHARED["Shared Contracts"]
        P[PaymentPort]
        O[OrderRepository]
    end
    WS --> P
    WS --> O
    RS --> P
    RS --> O
~~~

Web process có thể tạo HTTP server và request-scoped dependencies; worker có thể tạo message consumer và job scope. Cả hai dùng hợp đồng chung nhưng không nhất thiết dùng cùng object instance vì chúng chạy trong các tiến trình khác nhau.

Trong ứng dụng modular monolith, composition root có thể gọi factory của từng module để lấy application service hoặc module API. Factory của module có thể tự ghép các chi tiết nội bộ, miễn implementation không bị phơi ra ngoài và điểm ghép nối cấp ứng dụng vẫn rõ.

Với plugin hoặc module có vòng đời độc lập, một composition root cục bộ có thể được đặt tại điểm nạp plugin. Tránh để các module tự tìm lẫn nhau qua registry toàn cục không có hợp đồng.

## 11. Kiểm thử composition root và đồ thị phụ thuộc

Composition root chứa quyết định lắp ghép, vì vậy nên có kiểm tra xác nhận ứng dụng có thể khởi tạo với cấu hình hợp lệ và đúng implementation. Không cần kiểm thử từng câu lệnh new; hãy kiểm tra những rủi ro có ý nghĩa:

- Cấu hình hợp lệ tạo đúng adapter.
- Cấu hình provider không được hỗ trợ làm ứng dụng thất bại sớm.
- Các dependency bắt buộc được đăng ký và không bị thiếu.
- Đồ thị không có vòng phụ thuộc không mong muốn.
- Vòng đời của các dependency tương thích.
- Một smoke test có thể khởi tạo application context hoặc host.

Ví dụ test chọn implementation:

~~~java
@Test
void selectsProviderBAdapterWhenConfigured() {
    AppConfig config = configWithProvider("provider-b");
    PaymentPort payment = PaymentFactory.create(config.payment(), clients);

    assertInstanceOf(ProviderBPaymentAdapter.class, payment);
}
~~~

Đây là test cho quyết định cấu hình ở factory/composition boundary. Test nghiệp vụ của CheckoutService vẫn nên truyền fake PaymentPort trực tiếp, không cần khởi tạo container hoặc kết nối provider thật.

Khi dùng DI container, có thể viết context-load test hoặc test cấu hình bean để phát hiện dependency chưa được đăng ký. Đừng biến mọi unit test thành test container: việc khởi động framework thường chậm hơn và làm test phụ thuộc nhiều chi tiết cấu hình.

## 12. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Mỗi service tự tạo repository hoặc client | Implementation và cấu hình bị phân tán | Ghép dependency tại composition root |
| Service tự tra cứu bean từ container | Dependency bị ẩn, khó test | Dùng constructor injection |
| Đưa toàn bộ logic nghiệp vụ vào configuration class | Quy tắc miền phụ thuộc framework | Giữ composition chỉ làm nhiệm vụ tạo và nối đối tượng |
| Một singleton giữ dependency theo request | Rò trạng thái hoặc lỗi đồng thời | Chọn scope đúng hoặc truyền context qua tham số |
| Dùng một implementation giả trong production do cấu hình mặc định | Hành vi sai nhưng có thể khó nhận ra | Xác thực provider và thất bại sớm khi cấu hình thiếu |
| Tạo abstraction cho mọi object nhỏ | Composition graph phức tạp không cần thiết | Trừu tượng hóa nơi có ranh giới thay đổi thực |
| Chỉ kiểm thử container, không kiểm thử nghiệp vụ riêng | Test chậm và khó xác định lỗi | Test policy/use case độc lập, thêm smoke test cho wiring |
| Tạo nhiều composition root chồng chéo trong cùng phạm vi | Khó biết nơi sở hữu cấu hình và vòng đời | Xác định entry point và factory module rõ ràng |

Composition root không phải một god object chứa nghiệp vụ. Nó chỉ nên biết cách tạo và kết nối đối tượng. Nếu các quyết định nghiệp vụ như duyệt đơn, tính phí hoặc xác thực quyền nằm trong đó, trách nhiệm đã bị đặt sai chỗ.

## 13. Quy trình thiết lập composition root

Khi khởi tạo một ứng dụng hoặc tái cấu trúc DI, có thể làm theo trình tự:

1. **Xác định entry point và phạm vi tiến trình.** Web server, worker, job hay command-line tool?
2. **Liệt kê các application service cần khởi tạo.** Bắt đầu từ các use case mà host sẽ gọi.
3. **Đọc constructor để lập đồ thị phụ thuộc.** Xác định port, adapter, repository, client, clock và cấu hình cần thiết.
4. **Chọn implementation tại ranh giới.** Dựa trên môi trường hoặc cấu hình đã xác thực.
5. **Tạo dependency theo thứ tự.** Tạo tài nguyên gốc, adapter rồi application service và host.
6. **Xác định vòng đời.** Singleton, request scope, job scope hoặc transient; xem xét thread safety và cleanup.
7. **Đăng ký và khởi động host.** Chỉ đưa application service hoặc module API cần thiết ra bên ngoài.
8. **Kiểm tra wiring.** Chạy smoke test, context-load test hoặc test factory quan trọng.
9. **Quản lý shutdown.** Dừng nhận công việc, hoàn tất hoặc hủy tác vụ theo chính sách, rồi đóng connection pool và client.

Trước khi hoàn tất, hãy tự hỏi:

- Có thể tìm thấy một nơi rõ ràng để biết implementation nào được chọn không?
- Service có khai báo dependency qua constructor thay vì tự tìm không?
- API công khai có tránh lộ kiểu của adapter hoặc SDK không?
- Cấu hình có được xác thực trước khi nhận request không?
- Vòng đời các dependency có tương thích và an toàn khi chạy đồng thời không?
- Các tài nguyên có được đóng khi ứng dụng dừng không?
- Test nghiệp vụ có thể thay implementation bằng fake mà không khởi động toàn bộ container không?

## 14. Kết luận

Composition root là nơi tập trung việc tạo và ghép nối các đối tượng của ứng dụng. Nó chọn implementation, đọc cấu hình, xác định vòng đời và nối adapter với các hợp đồng mà application service cần. Các thành phần nghiệp vụ chỉ khai báo dependency qua constructor hoặc tham số, nhờ đó không phải biết cách tìm hay tạo chi tiết hạ tầng.

Đặt việc ghép nối ở ranh giới khởi tạo giúp áp dụng Dependency Injection và Dependency Inversion nhất quán, làm rõ đồ thị phụ thuộc và đơn giản hóa kiểm thử. Hãy giữ composition root tập trung vào wiring, quản lý scope có chủ đích và để logic nghiệp vụ ở đúng thành phần sở hữu nó.
