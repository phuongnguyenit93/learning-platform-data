# Thay triển khai qua composition tại điểm khởi tạo

Dependency Inversion giúp phần nghiệp vụ phụ thuộc vào các hợp đồng ổn định do ứng dụng định nghĩa. Nhưng khi chạy thật, ứng dụng vẫn cần những đối tượng cụ thể để thực hiện công việc: repository kết nối cơ sở dữ liệu nào, cổng thanh toán dùng nhà cung cấp nào, bộ gửi thông báo dùng email hay một dịch vụ khác.

**Composition** là quá trình tạo các đối tượng và kết nối chúng thành một đồ thị phụ thuộc có thể hoạt động. **Composition Root** là điểm tập trung việc lắp ghép đó, thường nằm tại điểm khởi động ứng dụng. Tại đây, cấu hình môi trường quyết định implementation nào được cung cấp cho từng abstraction.

Nhờ đặt quyết định chọn implementation tại điểm khởi tạo, phần lõi chỉ cần biết hợp đồng mà nó sử dụng. Có thể thay adapter cơ sở dữ liệu, cổng thanh toán hoặc bộ gửi thông báo bằng implementation khác mà không sửa quy tắc nghiệp vụ. Đây là bước hoàn thiện quan trọng của Dependency Inversion và Dependency Injection.

## 1. Vì sao cần một điểm lắp ghép tập trung?

Giả sử use case đặt hàng cần lưu đơn hàng và thu tiền. Hợp đồng của ứng dụng có thể là:

```java
interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(OrderId id);
}

interface PaymentPort {
    ChargeResult charge(ChargeRequest request);
}
```

Use case nhận các hợp đồng này qua constructor:

```java
class PlaceOrderService {
    private final OrderRepository orders;
    private final PaymentPort payments;

    PlaceOrderService(
            OrderRepository orders,
            PaymentPort payments) {
        this.orders = orders;
        this.payments = payments;
    }

    PlaceOrderResult place(PlaceOrderCommand command) {
        Order order = Order.create(command);
        orders.save(order);

        ChargeResult result = payments.charge(
                new ChargeRequest(
                        order.id(),
                        order.total(),
                        command.idempotencyKey()));

        return order.applyPaymentResult(result);
    }
}
```

Lớp `PlaceOrderService` không tự tạo `PostgresOrderRepository` hoặc `AcmePaymentAdapter`. Nó cũng không đọc biến môi trường để chọn nhà cung cấp. Các phụ thuộc được cung cấp từ bên ngoài.

Ứng dụng vẫn cần tạo các đối tượng cụ thể. Nếu từng use case tự chọn implementation hoặc tự khởi tạo SDK, quyết định cấu hình sẽ rải rác khắp hệ thống. Khi thay nhà cung cấp, nhóm phát triển phải tìm và sửa nhiều vị trí.

Composition Root giải quyết việc này bằng cách tập trung các quyết định khởi tạo tại một nơi:

```mermaid
flowchart TD
    START[Application entry point] --> ROOT[Composition Root]
    ROOT --> CFG[Load and validate configuration]
    ROOT --> REPO[Create OrderRepository implementation]
    ROOT --> PAY[Choose PaymentPort implementation]
    REPO --> USECASE[PlaceOrderService]
    PAY --> USECASE
    USECASE --> HTTP[HTTP Controller / Server]
```

Đồ thị cho thấy các implementation cụ thể được tạo và đưa vào use case tại điểm lắp ghép. Khi use case chạy, nó chỉ gọi các abstraction đã nhận.

## 2. Phân biệt Dependency Inversion, Dependency Injection và Composition

Ba khái niệm liên quan nhưng có vai trò khác nhau:

| Khái niệm | Trả lời câu hỏi | Vai trò |
|---|---|---|
| Dependency Inversion Principle (DIP) | Mã nguồn nên phụ thuộc theo hướng nào? | Chính sách nghiệp vụ phụ thuộc abstraction; chi tiết triển khai đáp ứng abstraction đó |
| Dependency Injection (DI) | Phụ thuộc được cung cấp cho một thành phần bằng cách nào? | Truyền implementation từ bên ngoài, thường qua constructor |
| Composition / Composition Root | Đối tượng nào được tạo và kết nối ở đâu? | Lắp ghép đồ thị đối tượng và chọn implementation cụ thể |

Ví dụ, `PlaceOrderService` nhận `PaymentPort` qua constructor là Dependency Injection. Việc định nghĩa `PaymentPort` để use case không phụ thuộc SDK là áp dụng DIP. Đoạn mã khởi động tạo `AcmePaymentAdapter` rồi truyền vào `PlaceOrderService` là composition tại Composition Root.

Có thể dùng DI mà không tổ chức tốt Composition Root, chẳng hạn gọi service locator ở nhiều nơi hoặc tự khởi tạo dependency trong từng module. Ngược lại, một ứng dụng nhỏ có thể lắp ghép thủ công mà không cần framework DI. Điều quan trọng là quyết định tạo đối tượng cụ thể được giữ tại ranh giới khởi động và không chảy ngược vào phần lõi.

## 3. Chọn implementation tại điểm khởi tạo

Giả sử ứng dụng có hai triển khai của `PaymentPort`:

- `AcmePaymentAdapter`: gọi nhà cung cấp thanh toán thật.
- `SandboxPaymentAdapter`: kết nối môi trường sandbox phục vụ kiểm thử tích hợp.

Cấu hình có thể mô tả lựa chọn:

```java
enum PaymentProvider {
    ACME,
    SANDBOX
}

record ApplicationConfig(
        PaymentProvider paymentProvider,
        String paymentEndpoint,
        String paymentApiKey,
        String databaseUrl) {
}
```

Composition Root đọc cấu hình, kiểm tra tính hợp lệ rồi tạo implementation phù hợp:

```java
class ApplicationBootstrap {
    static Application start(ApplicationConfig config) {
        validate(config);

        OrderRepository orders =
                new PostgresOrderRepository(config.databaseUrl());

        PaymentPort payments = switch (config.paymentProvider()) {
            case ACME -> new AcmePaymentAdapter(
                    new AcmePaymentClient(
                            config.paymentEndpoint(),
                            config.paymentApiKey()));

            case SANDBOX -> new SandboxPaymentAdapter(
                    config.paymentEndpoint());
        };

        PlaceOrderService placeOrder =
                new PlaceOrderService(orders, payments);

        OrderController controller =
                new OrderController(placeOrder);

        return new Application(controller);
    }

    private static void validate(ApplicationConfig config) {
        if (config.paymentProvider() == null) {
            throw new IllegalStateException(
                    "Payment provider must be configured");
        }

        if (config.databaseUrl() == null
                || config.databaseUrl().isBlank()) {
            throw new IllegalStateException(
                    "Database URL is required");
        }
    }
}
```

Ví dụ dùng Java để minh họa. Các lớp adapter và client là implementation cụ thể của ứng dụng. Giá trị bí mật như API key nên được lấy từ secret manager hoặc cơ chế cấu hình an toàn của môi trường; không ghi chúng vào mã nguồn hoặc log.

Điểm đáng chú ý là nhánh `switch` nằm trong Composition Root. `PlaceOrderService` không cần biết có bao nhiêu nhà cung cấp hoặc cách lựa chọn chúng. Khi thêm một adapter mới, thay đổi chính thường nằm ở cấu hình và nơi lắp ghép.

Nếu cấu hình thiếu hoặc không hợp lệ, ứng dụng nên báo lỗi khi khởi động thay vì âm thầm chọn một implementation không mong muốn. Một cấu hình mặc định chỉ nên được dùng khi nó đã được định nghĩa rõ và an toàn cho môi trường tương ứng.

## 4. Đồ thị phụ thuộc được tạo từ dưới lên

Khi lắp ghép thủ công, nên tạo các đối tượng ở tầng thấp trước, sau đó truyền chúng vào các đối tượng phụ thuộc vào chúng:

1. Tạo cấu hình và tài nguyên hạ tầng.
2. Tạo adapter cụ thể như repository, payment gateway hoặc message publisher.
3. Tạo use case bằng cách tiêm các port tương ứng.
4. Tạo adapter đầu vào như controller hoặc message consumer.
5. Khởi động server, scheduler hoặc consumer.

Ví dụ:

```java
DataSource dataSource = createDataSource(config);
OrderRepository orders = new PostgresOrderRepository(dataSource);

PaymentClient paymentClient = createPaymentClient(config);
PaymentPort payments = new AcmePaymentAdapter(paymentClient);

PlaceOrderService placeOrder =
        new PlaceOrderService(orders, payments);

OrderController controller =
        new OrderController(placeOrder);

HttpServer server = new HttpServer(controller);
server.start();
```

Cách viết này làm rõ ai tạo từng đối tượng và phụ thuộc nào được truyền vào đâu. Nó cũng giúp phát hiện phụ thuộc vòng: nếu hai thành phần cần khởi tạo lẫn nhau, có thể ranh giới trách nhiệm hoặc hợp đồng đang chưa hợp lý.

Với ứng dụng lớn, Composition Root có thể gọi các hàm lắp ghép con theo module, chẳng hạn `configurePersistence()`, `configurePayments()` và `configureWeb()`. Các hàm con có thể đóng gói chi tiết khởi tạo, trong khi điểm khởi động chính vẫn kiểm soát cách các module được kết nối với nhau.

## 5. Thay implementation theo môi trường

Một ứng dụng thường chạy trong nhiều môi trường với nhu cầu khác nhau:

| Môi trường | Repository | Payment adapter | Mục đích |
|---|---|---|---|
| Unit test | In-memory fake | Fake payment | Kiểm tra quy tắc nghiệp vụ |
| Local development | Local database | Sandbox hoặc fake | Phát triển và gỡ lỗi |
| Integration test | Database kiểm thử | Sandbox | Kiểm tra giao tiếp giữa các thành phần |
| Production | Database vận hành | Nhà cung cấp thật | Xử lý giao dịch thực |

Cùng một use case có thể được sử dụng trong tất cả môi trường. Điểm khác biệt là Composition Root tạo và tiêm implementation phù hợp.

Không nên dùng một cờ môi trường rải trong logic nghiệp vụ như:

```java
if (environment.isProduction()) {
    payment = new AcmePaymentAdapter(...);
} else {
    payment = new FakePaymentAdapter();
}
```

nếu đoạn lựa chọn này xuất hiện ở nhiều use case hoặc nhiều tầng. Việc chọn implementation nên được tập trung tại cấu hình khởi động. Phần nghiệp vụ không nên có nhánh dựa trên môi trường triển khai.

Đối với test, có thể tạo một hàm lắp ghép riêng:

```java
static TestApplication createTestApplication() {
    InMemoryOrderRepository orders =
            new InMemoryOrderRepository();

    FakePaymentPort payments = new FakePaymentPort();

    PlaceOrderService placeOrder =
            new PlaceOrderService(orders, payments);

    return new TestApplication(placeOrder, orders, payments);
}
```

Hàm này tạo một đồ thị phụ thuộc dành riêng cho test. Nó không cần thay đổi code nghiệp vụ để chuyển sang fake.

## 6. Composition Root và DI container

Framework DI như Spring, Guice hoặc các container tương tự có thể tự tạo và kết nối đồ thị đối tượng dựa trên cấu hình. Khi đó, Composition Root thường được thể hiện qua các module cấu hình, provider hoặc bootstrap của framework.

Ví dụ khái quát với cấu hình kiểu Spring:

```java
@Configuration
class PaymentConfiguration {
    @Bean
    PaymentPort paymentPort(
            ApplicationConfig config,
            AcmePaymentClient client) {

        return switch (config.paymentProvider()) {
            case ACME -> new AcmePaymentAdapter(client);
            case SANDBOX -> new SandboxPaymentAdapter(
                    config.paymentEndpoint());
        };
    }
}
```

Use case tiếp tục nhận port qua constructor:

```java
@Service
class PlaceOrderService {
    private final PaymentPort payments;

    PlaceOrderService(PaymentPort payments) {
        this.payments = payments;
    }
}
```

Framework đảm nhiệm việc tạo bean và quản lý vòng đời. Nhưng framework không tự quyết định abstraction nào có ý nghĩa hoặc implementation nào phù hợp với nghiệp vụ. Nhà phát triển vẫn phải thiết kế port, cấu hình lựa chọn và xác định scope của từng dependency.

Tránh để nhiều module tự tìm bean bằng service locator khi cần dùng. Cách đó làm phụ thuộc bị ẩn khỏi constructor và khiến đồ thị khó hiểu. Constructor injection thường làm các yêu cầu cộng tác hiển thị rõ hơn.

## 7. Quản lý vòng đời và tài nguyên tại điểm khởi tạo

Composition Root không chỉ chọn lớp triển khai. Nó còn là nơi phù hợp để xác định vòng đời của các đối tượng và tài nguyên.

Ví dụ:

- Connection pool thường sống cùng ứng dụng.
- HTTP client có thể được dùng lại giữa nhiều request nếu thư viện hỗ trợ an toàn.
- Một use case thường là đối tượng không giữ trạng thái theo request.
- Transaction hoặc request context chỉ tồn tại trong phạm vi thao tác.
- Message consumer và scheduler cần được khởi động, dừng theo vòng đời ứng dụng.

Nếu một đối tượng giữ tài nguyên như socket, thread hoặc connection, cần quy định rõ ai tạo, ai đóng và khi nào đóng. Khi ứng dụng dừng, Composition Root hoặc runtime quản lý cần đóng tài nguyên theo thứ tự phù hợp.

Không nên tạo một client mạng mới cho mỗi lần gọi nếu thư viện yêu cầu tái sử dụng connection pool. Cũng không nên chia sẻ một đối tượng mutable giữa các request nếu nó không an toàn với truy cập đồng thời. Vòng đời và thread safety là một phần của quyết định composition.

## 8. Tránh đưa quyết định triển khai vào phần nghiệp vụ

Composition Root nên làm nhiệm vụ lắp ghép, không trở thành nơi chứa quy tắc nghiệp vụ. Ví dụ, nó có thể chọn `AcmePaymentAdapter` theo cấu hình, nhưng không nên quyết định khách hàng nào được giảm giá hoặc đơn hàng nào được phép giao.

Ngược lại, phần lõi không nên tự quyết định implementation kỹ thuật:

- Không tự tạo kết nối cơ sở dữ liệu.
- Không tự đọc API key hoặc endpoint.
- Không chọn SDK theo tên môi trường.
- Không tự khởi tạo adapter cụ thể.
- Không gọi service locator toàn cục để lấy dependency.

Một số lựa chọn là quy tắc nghiệp vụ và thuộc phần lõi; một số lựa chọn là cấu hình triển khai và thuộc composition. Cần phân biệt chúng. Ví dụ, chọn phương thức vận chuyển theo địa chỉ và trọng lượng đơn hàng là nghiệp vụ; chọn adapter nào thực hiện yêu cầu vận chuyển là quyết định lắp ghép.

Nếu ứng dụng thực sự cần chọn một chiến lược theo dữ liệu của từng request, có thể định nghĩa một abstraction hoặc registry có hợp đồng rõ. Việc đó khác với chọn implementation theo môi trường và không nên được giải quyết bằng cách để use case tự khởi tạo adapter.

## 9. Kiểm thử việc lắp ghép

Phần lớn quy tắc nghiệp vụ nên được kiểm thử trực tiếp qua use case với fake dependency. Composition Root cần kiểm tra ở phạm vi vừa đủ để bảo đảm cấu hình tạo ra đồ thị đối tượng hợp lệ.

Một số kiểm tra hữu ích:

- Cấu hình production chọn đúng adapter production.
- Cấu hình sandbox chọn adapter sandbox.
- Thiếu cấu hình bắt buộc khiến ứng dụng báo lỗi rõ ràng.
- Các phụ thuộc được tạo và tiêm đầy đủ.
- Tài nguyên được đóng khi ứng dụng dừng.
- Một smoke test khởi động ứng dụng trong môi trường kiểm thử để phát hiện lỗi wiring.

Ví dụ kiểm thử lựa chọn adapter có thể xác minh kiểu hoặc hành vi của port được cấu hình:

```java
@Test
void sandboxConfigurationUsesSandboxPaymentAdapter() {
    ApplicationConfig config = testConfig(
            PaymentProvider.SANDBOX);

    Application application =
            ApplicationBootstrap.start(config);

    assertInstanceOf(
            SandboxPaymentAdapter.class,
            application.paymentPort());
}
```

Trong thực tế, không nhất thiết phải expose adapter cụ thể từ đối tượng Application chỉ để test. Có thể kiểm tra hành vi qua một fake client, cấu hình bean hoặc một smoke test. Tránh viết quá nhiều test cho chi tiết wiring đơn giản mà không bảo vệ rủi ro thực tế.

## 10. Khi nào cần thay implementation?

Thay implementation qua Composition Root hữu ích trong các tình huống:

- Chuyển từ cơ sở dữ liệu này sang cơ sở dữ liệu khác.
- Thay nhà cung cấp thanh toán hoặc email.
- Chạy adapter sandbox trong môi trường thử nghiệm.
- Dùng in-memory repository trong unit test.
- Chuyển từ ghi log cục bộ sang nền tảng quan sát tập trung.
- Thay message broker hoặc cách lưu trữ file.
- Bổ sung một implementation dự phòng có cùng hợp đồng.

Việc thay thế chỉ an toàn khi implementation mới đáp ứng cùng hợp đồng. Nếu adapter mới có semantics khác, chẳng hạn xử lý lỗi, tính lặp an toàn hoặc độ nhất quán khác, cần đánh giá và cập nhật hợp đồng cùng các consumer liên quan.

Không nên giả định rằng hai lớp cùng implements một interface thì có thể thay thế hoàn toàn cho nhau. Hợp đồng bao gồm cả hành vi, lỗi, hiệu năng có ý nghĩa, thứ tự và các cam kết quan sát được.

## 11. Những sai lầm thường gặp

- **Khởi tạo adapter trong use case:** phần lõi bị gắn với lớp cụ thể và khó thay thế.
- **Chọn implementation ở nhiều nơi:** cấu hình phân tán tạo ra hành vi không nhất quán giữa các luồng.
- **Dùng service locator toàn cục:** phụ thuộc bị ẩn và khó biết constructor cần gì.
- **Để Composition Root chứa nghiệp vụ:** nơi lắp ghép trở nên khó hiểu và khó kiểm thử.
- **Tạo quá nhiều interface không có nhu cầu thay thế:** đồ thị phụ thuộc phức tạp mà không mang lại ranh giới hữu ích.
- **Dùng mặc định không an toàn:** ứng dụng có thể vô tình kết nối sandbox hoặc provider sai trong production.
- **Không kiểm tra cấu hình lúc khởi động:** lỗi chỉ xuất hiện khi request đầu tiên cần dependency.
- **Bỏ qua vòng đời tài nguyên:** connection, thread hoặc client không được đóng đúng cách.
- **Giả định mọi implementation có hành vi giống nhau:** khác biệt về lỗi, transaction hoặc consistency có thể phá vỡ hợp đồng.
- **Tạo dependency mutable dùng chung không an toàn:** nhiều request có thể làm thay đổi trạng thái của nhau.

## 12. Quy trình thiết kế Composition Root

Khi xây dựng hoặc refactor điểm khởi tạo ứng dụng, hãy thực hiện:

1. **Liệt kê các port mà phần lõi cần:** repository, gateway, publisher, clock hoặc các dịch vụ khác.
2. **Xác định implementation khả dụng:** production, sandbox, fake hoặc adapter thay thế.
3. **Xác định cấu hình chọn implementation:** dùng cấu hình có kiểu rõ ràng, kiểm tra giá trị bắt buộc và không để bí mật trong mã nguồn.
4. **Tạo adapter và tài nguyên:** khởi tạo client, pool, repository và các thành phần hạ tầng.
5. **Lắp ghép use case:** tiêm port qua constructor hoặc container DI.
6. **Lắp ghép adapter đầu vào:** controller, consumer, scheduler hoặc CLI nhận use case đã cấu hình.
7. **Quản lý vòng đời:** xác định scope, thứ tự khởi động và đóng tài nguyên.
8. **Kiểm thử wiring:** xác minh lựa chọn implementation và smoke test khởi động trong môi trường phù hợp.
9. **Theo dõi sau triển khai:** ghi nhận cấu hình không nhạy cảm, trạng thái khởi tạo và lỗi kết nối để dễ chẩn đoán.

## 13. Checklist

- [ ] Phần lõi phụ thuộc vào abstraction do ứng dụng sở hữu.
- [ ] Các implementation cụ thể được tạo tại điểm khởi tạo hoặc module cấu hình.
- [ ] Composition Root là nơi tập trung chọn implementation theo môi trường.
- [ ] Use case nhận dependency qua constructor hoặc cơ chế DI rõ ràng.
- [ ] Logic nghiệp vụ không tự tạo SDK, repository hoặc adapter.
- [ ] Service locator không che giấu các dependency quan trọng.
- [ ] Cấu hình bắt buộc được kiểm tra trước khi nhận request.
- [ ] Giá trị mặc định không thể vô tình chọn nhầm implementation trong production.
- [ ] Vòng đời và việc đóng tài nguyên được xác định.
- [ ] Các implementation thay thế đáp ứng cùng hợp đồng hành vi.
- [ ] Unit test dùng fake; smoke test kiểm tra wiring ở phạm vi cần thiết.

Thay triển khai qua composition tại điểm khởi tạo giúp quyết định kỹ thuật được tập trung và phần lõi giữ được tính độc lập. Composition Root tạo các adapter cụ thể, tiêm chúng vào use case qua hợp đồng ổn định và quản lý vòng đời của đồ thị đối tượng. Khi kết hợp cách lắp ghép này với Dependency Inversion và Dependency Injection, ứng dụng có thể thay đổi hạ tầng hoặc môi trường triển khai mà không buộc logic nghiệp vụ thay đổi theo.

