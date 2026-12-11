# Tiêm phụ thuộc bằng constructor trong mã Java thuần

Dependency Injection (DI) không đòi hỏi Spring, Guice hay một container. Trong Java thuần, một đối tượng có thể nhận các dependency cần thiết ngay qua constructor. Thành phần sử dụng dependency không tự tìm hoặc tự tạo implementation; nơi khởi tạo ứng dụng chịu trách nhiệm tạo object graph và truyền đúng đối tượng vào.

Constructor injection phù hợp với dependency bắt buộc trong suốt vòng đời của một đối tượng. Nó làm rõ hợp đồng khởi tạo, giúp đối tượng không tồn tại ở trạng thái thiếu dependency và cho phép kiểm thử bằng fake hoặc stub. Khi kết hợp với interface có ý nghĩa nghiệp vụ và Dependency Inversion, cách làm này giúp chính sách cấp cao tránh phụ thuộc trực tiếp vào database, SDK hoặc framework.

Bài học tập trung vào cách thực hiện DI qua constructor bằng ngôn ngữ và thư viện chuẩn của Java, cách lắp ráp ứng dụng thủ công, cách kiểm thử độc lập và những lỗi thường gặp. Đây là nền tảng để hiểu container DI trong Spring: container tự động hóa việc tạo và kết nối đối tượng, còn nguyên tắc thiết kế vẫn giống nhau.

## 1. DI là kỹ thuật thiết kế, không phải tính năng riêng của framework

Một class cần collaborator để hoàn thành trách nhiệm. Ví dụ, `PlaceOrderService` cần lưu đơn hàng và yêu cầu thanh toán. Có hai cách tổ chức khác nhau.

### 1.1. Tự tạo dependency bên trong service

```java
final class PlaceOrderService {
    private final JdbcOrderRepository orders =
        new JdbcOrderRepository();
    private final AcmePaymentClient payments =
        new AcmePaymentClient();

    OrderResult place(PlaceOrderCommand command) {
        // Kiểm tra đơn, gọi thanh toán và lưu kết quả...
        return OrderResult.accepted(command.orderId());
    }
}
```

Service tự chọn cách lưu trữ và nhà cung cấp thanh toán. Nó phụ thuộc trực tiếp vào hai lớp cụ thể, đồng thời nắm cả trách nhiệm khởi tạo và cấu hình hạ tầng. Khi đổi database hoặc payment provider, service có thể phải sửa. Khi unit test, cũng khó thay hai dependency bằng đối tượng giả.

### 1.2. Nhận dependency từ constructor

```java
final class PlaceOrderService {
    private final OrderRepository orders;
    private final PaymentGateway payments;

    PlaceOrderService(
        OrderRepository orders,
        PaymentGateway payments
    ) {
        this.orders = orders;
        this.payments = payments;
    }
}
```

Lớp không tạo dependency. Caller cung cấp chúng khi tạo `PlaceOrderService`. Nếu các tham số là abstraction phù hợp, service không cần biết implementation cụ thể đang dùng.

**Dependency Injection** trả lời câu hỏi: dependency được cung cấp cho đối tượng như thế nào? **Dependency Inversion** trả lời câu hỏi: module cấp cao và cấp thấp nên phụ thuộc vào abstraction nào? Truyền một `JdbcOrderRepository` qua constructor vẫn là DI, nhưng service vẫn phụ thuộc vào lớp cụ thể. Hai ý tưởng thường được kết hợp, nhưng không đồng nghĩa.

## 2. Xác định dependency qua hợp đồng nghiệp vụ

Trước khi viết constructor, hãy xác định service thực sự cần làm gì. `PlaceOrderService` cần lưu đơn hàng và thu tiền; nó không cần biết JDBC, HTTP, JSON hay SDK của nhà cung cấp.

```java
public interface OrderRepository {
    void save(Order order);
}

public interface PaymentGateway {
    PaymentResult charge(PaymentRequest request);
}
```

Các interface nên thể hiện nhu cầu của consumer. `OrderRepository` mô tả thao tác lưu đơn; `PaymentGateway` mô tả yêu cầu thanh toán và kết quả có ý nghĩa với nghiệp vụ. Chúng không nên để lộ `Connection`, `ResultSet`, request/response riêng của vendor hoặc exception của SDK.

Một số kiểu dữ liệu đơn giản cho ví dụ:

```java
public record PlaceOrderCommand(
    String orderId,
    String sku,
    int quantity,
    long totalInVnd
) {}

public record PaymentRequest(String orderId, long amountInVnd) {}

public record PaymentResult(boolean approved, String reference) {}

public record Order(
    String id,
    String sku,
    int quantity,
    String paymentReference
) {}

public record OrderResult(String orderId, String status) {
    public static OrderResult accepted(String id) {
        return new OrderResult(id, "ACCEPTED");
    }

    public static OrderResult rejected(String id) {
        return new OrderResult(id, "PAYMENT_REJECTED");
    }
}
```

`record` có từ Java 16. Nếu dự án dùng Java cũ hơn, có thể thay bằng class bất biến với constructor, field `private final` và accessor tương ứng.

## 3. Viết service với constructor injection

Service giữ dependency trong các field `private final`. Constructor xác nhận các dependency bắt buộc và khởi tạo đối tượng ở trạng thái hợp lệ.

```java
import java.util.Objects;

public final class PlaceOrderService {
    private final OrderRepository orders;
    private final PaymentGateway payments;

    public PlaceOrderService(
        OrderRepository orders,
        PaymentGateway payments
    ) {
        this.orders = Objects.requireNonNull(orders, "orders");
        this.payments = Objects.requireNonNull(payments, "payments");
    }

    public OrderResult place(PlaceOrderCommand command) {
        Objects.requireNonNull(command, "command");
        if (command.quantity() <= 0 || command.totalInVnd() <= 0) {
            throw new IllegalArgumentException("Thông tin đơn hàng không hợp lệ");
        }

        PaymentResult payment = payments.charge(
            new PaymentRequest(command.orderId(), command.totalInVnd())
        );

        if (!payment.approved()) {
            return OrderResult.rejected(command.orderId());
        }

        Order order = new Order(
            command.orderId(),
            command.sku(),
            command.quantity(),
            payment.reference()
        );
        orders.save(order);
        return OrderResult.accepted(command.orderId());
    }
}
```

Trong ví dụ:

- `OrderRepository` và `PaymentGateway` là dependency bắt buộc, vì use case không thể hoàn thành nếu thiếu chúng.
- `Objects.requireNonNull` làm lỗi cấu hình xuất hiện ngay lúc tạo service thay vì lỗi `NullPointerException` khó hiểu ở một thời điểm sử dụng sau đó.
- `private final` ngăn code bên ngoài thay collaborator sau khi constructor hoàn tất.
- Service chỉ biết hợp đồng; implementation được lựa chọn ở nơi khác.

Ví dụ tập trung vào cách inject dependency. Một hệ thống thực tế cần quyết định rõ thứ tự thanh toán/lưu đơn, xử lý trường hợp thanh toán thành công nhưng lưu đơn thất bại, idempotency và transaction hoặc quy trình bù trừ phù hợp.

## 4. Lắp ráp ứng dụng thủ công bằng composition root

Khi không dùng container DI, một điểm khởi tạo ở rìa ứng dụng tạo implementation và nối chúng lại. Điểm này thường được gọi là **composition root**. Nó có thể là `main`, một application bootstrap class hoặc một factory cấp cao.

```java
import java.net.http.HttpClient;
import javax.sql.DataSource;

public final class Application {
    public static void main(String[] args) {
        DataSource dataSource = createDataSource();
        HttpClient httpClient = HttpClient.newHttpClient();

        OrderRepository orders = new JdbcOrderRepository(dataSource);
        PaymentGateway payments = new AcmePaymentAdapter(httpClient);

        PlaceOrderService placeOrder =
            new PlaceOrderService(orders, payments);

        OrderController controller = new OrderController(placeOrder);
        controller.start();
    }

    private static DataSource createDataSource() {
        // Đọc cấu hình và tạo DataSource cho môi trường hiện tại.
        throw new UnsupportedOperationException("Ví dụ cấu hình");
    }
}
```

`JdbcOrderRepository`, `AcmePaymentAdapter`, `OrderController` và phần cấu hình là các lớp minh họa cho vị trí lắp ráp; chi tiết triển khai phụ thuộc thư viện và môi trường của ứng dụng. Điểm quan trọng là chỉ composition root cần biết các lớp cụ thể để tạo object graph.

```mermaid
flowchart TD
    A[Application / Composition Root] -->|tạo và inject| S[PlaceOrderService]
    A --> R[JdbcOrderRepository]
    A --> P[AcmePaymentAdapter]
    S -->|OrderRepository| R
    S -->|PaymentGateway| P
```

Sơ đồ thể hiện hai góc nhìn: composition root tạo các implementation và truyền chúng vào service; service gọi qua interface mà nó cần. Ở runtime, lời gọi đi từ service đến adapter. Về cấu trúc mã nguồn, policy phụ thuộc vào abstraction, còn adapter triển khai abstraction đó.

### 4.1. Không rải `new` implementation khắp ứng dụng

Tạo object là thao tác bình thường. Không cần loại bỏ mọi từ khóa `new`. Điều cần giới hạn là nơi quyết định implementation của một dependency có khả năng thay đổi.

Các đối tượng giá trị nội bộ như `PaymentRequest`, `Order` hoặc `Money` có thể được tạo trực tiếp trong nghiệp vụ. Các adapter hạ tầng như JDBC repository hoặc payment client nên được tạo ở composition root/factory và truyền vào consumer.

### 4.2. Không biến composition root thành service locator

Composition root có trách nhiệm lắp ráp object graph, không nên được truyền vào mọi service để service tự gọi `get(PaymentGateway.class)` khi cần. Cách đó che giấu dependency và khiến cấu trúc phụ thuộc chỉ xuất hiện lúc runtime. Hãy truyền đúng dependency qua constructor.

## 5. Kiểm thử độc lập bằng fake implementation

Vì service phụ thuộc vào interface, test có thể cung cấp một implementation nhỏ trong bộ nhớ. Không cần khởi tạo Spring, database hoặc kết nối mạng để kiểm tra chính sách nghiệp vụ.

```java
import java.util.ArrayList;
import java.util.List;

final class InMemoryOrderRepository implements OrderRepository {
    private final List<Order> saved = new ArrayList<>();

    @Override
    public void save(Order order) {
        saved.add(order);
    }

    List<Order> savedOrders() {
        return List.copyOf(saved);
    }
}

final class FakePaymentGateway implements PaymentGateway {
    private final boolean approved;
    private PaymentRequest lastRequest;

    FakePaymentGateway(boolean approved) {
        this.approved = approved;
    }

    @Override
    public PaymentResult charge(PaymentRequest request) {
        lastRequest = request;
        return new PaymentResult(approved, "test-payment-001");
    }

    PaymentRequest lastRequest() {
        return lastRequest;
    }
}
```

Một kiểm thử Java thuần có thể khởi tạo graph cho test và xác minh kết quả bằng assertion đơn giản:

```java
public final class PlaceOrderServiceTest {
    public static void main(String[] args) {
        InMemoryOrderRepository repository = new InMemoryOrderRepository();
        FakePaymentGateway gateway = new FakePaymentGateway(true);
        PlaceOrderService service =
            new PlaceOrderService(repository, gateway);

        PlaceOrderCommand command = new PlaceOrderCommand(
            "order-100", "SKU-01", 2, 150_000
        );

        OrderResult result = service.place(command);

        if (!"ACCEPTED".equals(result.status())) {
            throw new AssertionError("Đơn hàng phải được chấp nhận");
        }
        if (repository.savedOrders().size() != 1) {
            throw new AssertionError("Đơn hàng phải được lưu đúng một lần");
        }
        if (!"order-100".equals(gateway.lastRequest().orderId())) {
            throw new AssertionError("Payment request không đúng order ID");
        }
    }
}
```

Đây là ví dụ chạy độc lập, không phụ thuộc JUnit. Với dự án thực tế, có thể dùng JUnit hoặc thư viện mock để tổ chức test, nhưng DI không yêu cầu những thư viện đó.

### 5.1. Kiểm tra nhánh thất bại

Tạo `FakePaymentGateway(false)` và xác minh service trả `PAYMENT_REJECTED`, repository không lưu đơn. Test này kiểm tra chính sách khi thanh toán bị từ chối mà không cần gọi sandbox của nhà cung cấp.

### 5.2. Fake, stub và mock

- **Stub:** trả về kết quả được cấu hình trước để kiểm tra một nhánh xử lý.
- **Fake:** implementation đơn giản nhưng có hành vi hoạt động, ví dụ repository lưu trong danh sách.
- **Mock:** ghi nhận lời gọi và cho phép xác minh tương tác mong đợi.

Chọn loại test double theo điều cần kiểm tra. Không nên xác minh quá nhiều chi tiết thứ tự gọi nội bộ nếu hợp đồng nghiệp vụ không cam kết thứ tự đó.

## 6. Constructor injection bảo vệ trạng thái khởi tạo

Một đối tượng có thể gặp vấn đề nếu được tạo trước rồi mới cấu hình dependency bằng setter:

```java
final class ReportService {
    private ReportRepository repository;

    void setRepository(ReportRepository repository) {
        this.repository = repository;
    }

    Report load(String id) {
        return repository.find(id); // Có thể null nếu quên gọi setter.
    }
}
```

Giữa thời điểm constructor mặc định kết thúc và setter được gọi, `ReportService` tồn tại nhưng chưa sẵn sàng. Nếu đối tượng được chia sẻ hoặc một đường khởi tạo quên gọi setter, lỗi chỉ xuất hiện lúc chạy.

Constructor injection đưa dependency bắt buộc vào ngay lúc tạo:

```java
final class ReportService {
    private final ReportRepository repository;

    ReportService(ReportRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    Report load(String id) {
        return repository.find(id);
    }
}
```

Sau khi constructor trả về, đối tượng đã có repository. Điều này giúp invariant khởi tạo đơn giản hơn và cho phép dùng `final`.

## 7. Chọn dependency nào nên đưa vào constructor?

Constructor nên nhận những collaborator mà đối tượng cần trong suốt vòng đời của nó. Không nên đưa mọi dữ liệu đầu vào của từng thao tác vào constructor.

| Loại dữ liệu | Cách cung cấp phù hợp | Ví dụ |
|---|---|---|
| Dependency bắt buộc, dùng lâu dài | Constructor injection | Repository, gateway, policy |
| Dữ liệu thay đổi theo lần gọi | Tham số phương thức | `PlaceOrderCommand`, `RequestContext` |
| Cấu hình cố định của đối tượng | Constructor hoặc object cấu hình bất biến | Retry policy, endpoint, locale mặc định |
| Dependency thật sự tùy chọn | Có thể dùng setter/factory hoặc implementation no-op | Telemetry tùy chọn nếu nghiệp vụ cho phép |
| Tài nguyên có vòng đời ngắn | Factory/provider hoặc tham số theo thao tác | Transaction, file handle, request-scoped object |

Nếu constructor có quá nhiều tham số, đó có thể là dấu hiệu lớp có nhiều trách nhiệm hoặc nhiều dependency không cùng một mối quan tâm. Hãy xem lại cohesion và ranh giới trước khi gom tất cả vào một `ServiceDependencies` tổng quát.

## 8. Vòng đời đối tượng trong Java thuần

Khi không có DI container, vòng đời do code khởi tạo và sở hữu object graph quyết định. Cần biết đối tượng được tạo bao nhiêu lần, ai giữ tham chiếu và khi nào tài nguyên phải được giải phóng.

- **Application-scoped:** tạo một lần khi ứng dụng khởi động, ví dụ service stateless hoặc client thread-safe.
- **Request-scoped:** tạo cho mỗi request hoặc tác vụ; không lưu dữ liệu request trong singleton mutable.
- **Transient:** tạo mới khi cần, chẳng hạn một builder hoặc object xử lý ngắn hạn.
- **Resource-owning:** đối tượng sở hữu file, connection hoặc executor cần có phương thức `close()` và được quản lý bởi owner có vòng đời rõ.

Java không tự động gọi `close()` cho object chỉ vì nó không còn được tham chiếu. Nếu object graph giữ tài nguyên ngoài heap, composition root hoặc một lifecycle owner phải đóng chúng khi ứng dụng dừng.

Không tiêm một object ngắn hạn vào một singleton rồi giữ nó lâu hơn vòng đời hợp lệ. Với dependency theo request, có thể tạo service theo request, dùng factory/provider hoặc truyền context và collaborator ở cấp phương thức tùy nhu cầu.

## 9. Xử lý dependency tùy chọn

Constructor injection nên là lựa chọn mặc định cho dependency bắt buộc. Với dependency tùy chọn, cần mô tả hành vi khi không có nó.

Ví dụ, nếu audit chỉ là telemetry bổ sung và use case vẫn đúng khi không ghi audit, có thể cung cấp một implementation no-op:

```java
interface AuditSink {
    void record(String action, String subjectId);
}

final class NoOpAuditSink implements AuditSink {
    @Override
    public void record(String action, String subjectId) {
        // Cố ý không ghi nhận.
    }
}
```

Composition root luôn truyền một `AuditSink`, có thể là implementation thật hoặc no-op. Service không phải kiểm tra null ở mọi lần sử dụng. Tuy nhiên, nếu audit là yêu cầu tuân thủ bắt buộc, không được âm thầm dùng no-op; khi đó phải yêu cầu implementation thật và thất bại sớm nếu cấu hình thiếu.

## 10. Tránh vòng phụ thuộc giữa constructor

Giả sử `OrderService` cần `CustomerService`, còn `CustomerService` lại cần `OrderService`. Khi cả hai chỉ có constructor nhận đối tượng kia, không thể tạo object graph theo cách trực tiếp:

```text
OrderService cần CustomerService
CustomerService cần OrderService
```

Đây thường là dấu hiệu trách nhiệm hoặc hợp đồng chưa được tách đúng. Không nên chuyển một dependency sang setter chỉ để vượt qua lỗi khởi tạo. Hãy xem xét:

1. Tách quy tắc chung thành một domain service hoặc policy có trách nhiệm độc lập.
2. Để một application service thứ ba điều phối hai năng lực nếu có use case thực sự cần cả hai.
3. Dùng event khi một bên chỉ cần thông báo điều đã xảy ra thay vì gọi ngược trực tiếp.
4. Thu hẹp interface để mỗi bên chỉ phụ thuộc vào hành vi cần thiết.

Constructor injection giúp vòng phụ thuộc lộ ra ngay khi thiết kế object graph, nhờ đó vấn đề kiến trúc dễ được phát hiện hơn.

## 11. Cấu trúc package và hướng phụ thuộc

Một cách tổ chức thường gặp là đặt port gần module nghiệp vụ sử dụng nó, còn adapter ở package hạ tầng:

```text
com.example.orders
  PlaceOrderService.java
  OrderRepository.java       // port
  PaymentGateway.java        // port
  Order.java

com.example.infrastructure.persistence
  JdbcOrderRepository.java   // implements OrderRepository

com.example.infrastructure.payment
  AcmePaymentAdapter.java    // implements PaymentGateway

com.example.bootstrap
  Application.java           // composition root
```

Tên package chỉ là ví dụ. Điều quan trọng là module nghiệp vụ định nghĩa hợp đồng theo nhu cầu của nó; module hạ tầng triển khai hợp đồng đó. Tránh để port nghiệp vụ import kiểu của JDBC hoặc SDK thanh toán, vì như vậy abstraction lại phụ thuộc vào chi tiết.

## 12. Constructor injection có cần interface cho mọi dependency không?

Không. DI và interface là hai quyết định khác nhau. Có thể inject một class cụ thể nếu class đó ổn định, có hành vi rõ ràng và không làm consumer phụ thuộc vào chi tiết dễ thay đổi. Interface có ích khi nó tạo ranh giới có ý nghĩa, cho phép thay implementation hoặc giúp kiểm thử một dependency có tác động bên ngoài.

Không nên tạo interface một-một cho mọi class chỉ để tăng số lượng abstraction. Hãy ưu tiên interface tại ranh giới có khả năng thay đổi độc lập: database, dịch vụ bên ngoài, clock, file system, message publisher hoặc policy có nhiều biến thể.

Nếu class cụ thể là một value object hoặc helper thuần, constructor injection trực tiếp có thể đủ. Mục tiêu là làm rõ dependency và giảm liên kết gây tác động dây chuyền, không phải loại bỏ mọi quan hệ giữa các class.

## 13. Những lỗi thường gặp khi dùng DI thuần

| Lỗi | Hệ quả | Hướng xử lý |
|---|---|---|
| Service tự `new` adapter hạ tầng | Consumer gắn với implementation cụ thể | Tạo implementation ở composition root và inject |
| Inject class cụ thể dù đã có nhiều implementation | Khó thay công nghệ hoặc test độc lập | Định nghĩa port theo nhu cầu consumer |
| Không kiểm tra null dependency bắt buộc | Lỗi xuất hiện muộn khi gọi phương thức | Dùng `Objects.requireNonNull` trong constructor |
| Dùng setter cho dependency cốt lõi | Đối tượng có trạng thái khởi tạo chưa hoàn chỉnh | Dùng constructor và field `final` |
| Truyền container vào service | Dependency bị ẩn sau service locator | Truyền trực tiếp collaborator cần thiết |
| Constructor quá dài | Lớp có thể có nhiều trách nhiệm | Tách use case hoặc xem lại cohesion |
| Tạo interface cho mọi class | Tăng indirection không có lợi ích | Chỉ tạo abstraction tại ranh giới có ý nghĩa |
| Không quản lý vòng đời resource | Connection/file/client có thể bị giữ hoặc đóng sai lúc | Xác định owner và lifecycle cleanup |
| Vòng phụ thuộc constructor | Không thể lắp ráp object graph rõ ràng | Tách trách nhiệm hoặc thay đổi hợp đồng |

## 14. Quy trình áp dụng constructor injection trong một dự án

1. **Xác định trách nhiệm của class.** Viết rõ use case hoặc vai trò mà class đảm nhận.
2. **Liệt kê collaborator bắt buộc.** Chỉ đưa dependency mà mọi hoạt động chính của đối tượng cần.
3. **Chọn hợp đồng phù hợp.** Dùng interface theo nhu cầu nghiệp vụ khi cần cô lập implementation.
4. **Viết constructor rõ ràng.** Nhận dependency qua tham số, kiểm tra null và gán vào field `private final`.
5. **Giữ việc tạo implementation ở rìa.** Dùng `main`, factory hoặc bootstrap class làm composition root.
6. **Tạo object graph cho production.** Lắp adapter, repository, gateway và service theo môi trường.
7. **Tạo object graph riêng cho test.** Truyền fake/stub để kiểm tra chính sách mà không cần hạ tầng thật.
8. **Kiểm tra vòng đời.** Xác định ai đóng tài nguyên và dependency có scope phù hợp với consumer không.
9. **Rà soát chiều phụ thuộc.** Đảm bảo module nghiệp vụ không import kiểu triển khai chỉ vì cần tạo đối tượng.

## 15. Checklist tự đánh giá

- Dependency bắt buộc có được truyền qua constructor không?
- Constructor có kiểm tra null và tạo đối tượng ở trạng thái hợp lệ không?
- Field dependency có thể là `private final` không?
- Service có tự tạo adapter, repository hoặc client hạ tầng không?
- Interface có diễn đạt đúng nhu cầu của consumer và tránh kiểu vendor/ORM không?
- Composition root có tập trung việc lựa chọn và lắp ráp implementation không?
- Unit test có thể truyền fake mà không khởi động database hoặc mạng không?
- Dữ liệu theo từng request có được truyền qua tham số thay vì giữ trong singleton không?
- Vòng đời dependency và tài nguyên có owner rõ ràng không?
- Có vòng phụ thuộc hoặc constructor quá lớn cần xem lại trách nhiệm không?

## Kết luận

Trong Java thuần, constructor injection chỉ cần constructor, interface hoặc class phù hợp và một nơi khởi tạo object graph. Dependency bắt buộc được cung cấp ngay khi tạo đối tượng, lưu trong field `private final` và kiểm tra sớm. Composition root tạo implementation cụ thể rồi truyền chúng qua hợp đồng mà service cần. Nhờ đó, logic nghiệp vụ không phải tự khởi tạo hạ tầng, có thể được kiểm thử bằng fake và ít bị ảnh hưởng khi implementation thay đổi. DI container của Spring có thể tự động hóa quá trình lắp ráp này, nhưng hiểu và làm chủ cách lắp ráp thủ công giúp thiết kế dependency rõ ràng ngay cả khi không dùng framework.
