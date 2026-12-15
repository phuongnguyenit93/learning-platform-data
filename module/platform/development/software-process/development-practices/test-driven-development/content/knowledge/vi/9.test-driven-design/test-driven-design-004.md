# Giảm phụ thuộc và truyền các thành phần cộng tác từ bên ngoài

Trong Test-Driven Development (TDD), một thành phần dễ kiểm thử khi ta có thể điều khiển những điều kiện ảnh hưởng đến hành vi của nó. Nếu một dịch vụ tự tạo kết nối cơ sở dữ liệu, gọi API thật, đọc đồng hồ hệ thống hoặc truy cập singleton toàn cục bên trong phương thức, kiểm thử thường phải dựng nhiều tài nguyên và khó tái hiện kết quả. Ta có thể giảm sự phụ thuộc bằng cách đưa các thành phần cộng tác từ bên ngoài vào qua một ranh giới rõ ràng.

Kỹ thuật này thường được gọi là **Dependency Injection (DI)** — tiêm hoặc truyền phụ thuộc. Thành phần nhận những đối tượng cần dùng thay vì tự tìm hoặc tự tạo chúng. Nhờ đó, mã nghiệp vụ tập trung vào quyết định của nó; ứng dụng ở lớp ngoài chịu trách nhiệm kết nối các triển khai thật; kiểm thử có thể truyền stub, fake hoặc mock phù hợp với tình huống.

Mục tiêu không phải là loại bỏ mọi phụ thuộc hay tạo interface cho mọi lớp. Mục tiêu là làm rõ những cộng tác viên nào ảnh hưởng đến hành vi, đặt ranh giới ở nơi có lý do thay thế hoặc kiểm soát chúng, và giữ cho việc khởi tạo đối tượng dễ hiểu.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Nhận diện phụ thuộc làm một thành phần khó kiểm thử hoặc khó thay đổi.
- Phân biệt phụ thuộc nghiệp vụ, phụ thuộc hạ tầng và dữ liệu đầu vào thông thường.
- Truyền cộng tác viên từ bên ngoài bằng constructor injection.
- Dùng interface hoặc abstraction tại ranh giới phù hợp để tách logic nghiệp vụ khỏi I/O.
- Viết kiểm thử JUnit với fake và stub thay cho dịch vụ bên ngoài.
- Tập trung việc tạo và kết nối triển khai thật tại composition root.
- Tránh các cách tiêm phụ thuộc làm ẩn cấu trúc, tạo abstraction thừa hoặc khiến kiểm thử phụ thuộc vào chi tiết nội bộ.

## 1. Phụ thuộc là gì?

Một thành phần A phụ thuộc vào B khi A cần B để thực hiện công việc. Ví dụ, dịch vụ checkout có thể cần kho đơn hàng để lưu trạng thái, cổng thanh toán để thu tiền và đồng hồ để xác định thời điểm giao dịch. Phụ thuộc có thể là:

- Một đối tượng miền hoặc dịch vụ khác.
- Một repository hoặc data access object truy cập dữ liệu.
- Một client giao tiếp qua HTTP, message broker hoặc hệ thống bên ngoài.
- Một nguồn thời gian, số ngẫu nhiên hoặc hệ thống tệp.
- Một cấu hình hoặc chính sách ảnh hưởng đến quyết định nghiệp vụ.

Không phải mọi tham số đều là phụ thuộc theo nghĩa cần tiêm. `orderId` hoặc `amount` thường là dữ liệu của một lần gọi. `PaymentGateway` là cộng tác viên có vòng đời và hành vi riêng, được dịch vụ sử dụng qua nhiều lần gọi. Phân biệt này giúp constructor không biến thành danh sách mọi giá trị đầu vào có thể có.

### Phụ thuộc trực tiếp và phụ thuộc ẩn

Phụ thuộc trực tiếp được thể hiện qua tham số constructor hoặc tham số phương thức. Người đọc có thể nhìn vào chữ ký lớp để biết lớp cần gì.

Phụ thuộc ẩn được lấy từ bên trong hoặc từ trạng thái toàn cục, chẳng hạn:

- Gọi `new JdbcOrderRepository()` ngay trong dịch vụ nghiệp vụ.
- Gọi `DriverManager.getConnection(...)` trong mỗi thao tác.
- Đọc `Instant.now()` trực tiếp khi quyết định giao dịch có hết hạn không.
- Truy cập `ApplicationContext`, service locator hoặc singleton tĩnh để tìm dịch vụ.
- Đọc biến môi trường hoặc file cấu hình trực tiếp từ nhiều lớp.

Phụ thuộc ẩn khiến thành phần khó hiểu và khó kiểm soát. Một phương thức trông như chỉ cần một đầu vào nhưng thực tế còn cần mạng, cơ sở dữ liệu, cấu hình và thời gian hệ thống. Kiểm thử phải tìm cách thay thế những tài nguyên đó hoặc chấp nhận tác động thật.

## 2. Vì sao giảm phụ thuộc giúp TDD?

TDD cần phản hồi nhanh và lặp lại được. Nếu một test cho quy tắc nghiệp vụ phải khởi động nhiều dịch vụ thật, thời gian chạy tăng và lỗi môi trường có thể che lấp lỗi logic. Nếu mỗi lần chạy lại gửi email hoặc tạo giao dịch thật, test có thể gây tác động không mong muốn.

Truyền cộng tác viên từ bên ngoài mang lại các lợi ích sau:

| Lợi ích | Ý nghĩa trong phát triển và kiểm thử |
|---|---|
| Cô lập hành vi | Test có thể thay cổng thanh toán thật bằng stub hoặc fake |
| Kiểm soát điều kiện | Test quyết định phụ thuộc trả về thành công, từ chối hoặc lỗi |
| Phản hồi nhanh | Test logic không cần khởi động mạng hay cơ sở dữ liệu thật |
| Lặp lại được | Dữ liệu, thời gian và kết quả phụ thuộc có thể cố định |
| Rõ trách nhiệm | Lớp nghiệp vụ điều phối quy tắc; adapter xử lý giao tiếp kỹ thuật |
| Dễ thay thế | Có thể đổi nhà cung cấp hoặc triển khai hạ tầng mà ít tác động đến logic nghiệp vụ |

Việc tiêm phụ thuộc không tự động làm test tốt. Test vẫn cần assertion về hành vi quan sát được, và các triển khai adapter vẫn cần kiểm thử tích hợp với hệ thống thật. DI tạo khả năng kiểm soát; người viết test cần sử dụng khả năng đó đúng mục đích.

## 3. Nhận diện ranh giới cần tách

Không nên bắt đầu bằng việc tạo interface cho mọi lớp. Hãy tìm nơi logic nghiệp vụ chạm đến một yếu tố bên ngoài hoặc một chính sách có thể thay thế.

Ví dụ trong checkout:

| Thành phần | Trách nhiệm | Nên thay thế trong test logic? |
|---|---|---|
| `CheckoutService` | Điều phối quy tắc thanh toán và cập nhật đơn | Là thành phần đang được kiểm thử |
| `PaymentGateway` | Gửi yêu cầu thu tiền và nhận kết quả | Có, vì đây là ranh giới bên ngoài |
| `OrderRepository` | Lưu trạng thái đơn hàng | Có, để kiểm tra logic mà không cần cơ sở dữ liệu |
| `Order` | Biểu diễn trạng thái và dữ liệu đơn hàng | Thường dùng đối tượng thật vì đây là mô hình miền đơn giản |
| `amountInCents` | Số tiền của lần checkout | Không cần tiêm; đây là dữ liệu đầu vào |

Một ranh giới tốt thường có một hợp đồng nhỏ, ổn định và mô tả kết quả mà bên gọi cần. Ví dụ, dịch vụ checkout chỉ cần biết gateway chấp nhận hay từ chối khoản thu; nó không cần biết gateway dùng HTTP, SDK của nhà cung cấp hay giao thức nào.

### Hướng phụ thuộc

Logic nghiệp vụ nên phụ thuộc vào hợp đồng có ý nghĩa đối với nó. Thành phần hạ tầng thực hiện hợp đồng đó. Cách tổ chức này thường được gọi là Dependency Inversion: chi tiết kỹ thuật được tổ chức để phù hợp với chính sách của ứng dụng, thay vì để quy tắc nghiệp vụ phụ thuộc trực tiếp vào thư viện hoặc hệ thống bên ngoài.

```mermaid
flowchart TB
    App[Composition root / cấu hình ứng dụng]
    Service[CheckoutService - logic nghiệp vụ]
    PaymentPort[PaymentGateway - hợp đồng]
    RepoPort[OrderRepository - hợp đồng]
    PaymentAdapter[HttpPaymentGateway - adapter]
    RepoAdapter[JdbcOrderRepository - adapter]
    App --> Service
    App --> PaymentAdapter
    App --> RepoAdapter
    Service --> PaymentPort
    Service --> RepoPort
    PaymentAdapter -. triển khai .-> PaymentPort
    RepoAdapter -. triển khai .-> RepoPort
```

Sơ đồ thể hiện hai việc khác nhau: dịch vụ gọi các hợp đồng mà nó cần; composition root tạo những triển khai cụ thể rồi truyền chúng vào dịch vụ. Các adapter biết chi tiết giao tiếp, còn dịch vụ không cần biết cách tạo kết nối.

## 4. Ví dụ: từ phụ thuộc được tạo bên trong sang constructor injection

Giả sử checkout cần thu tiền và đánh dấu đơn hàng đã thanh toán khi cổng thanh toán chấp nhận.

### Cách viết khó kiểm thử

```java
public class CheckoutService {
    public boolean checkout(String orderId, long amountInCents) {
        PaymentGateway gateway = new HttpPaymentGateway();
        OrderRepository repository = new JdbcOrderRepository();

        PaymentResult result = gateway.charge(orderId, amountInCents);
        if (result == PaymentResult.APPROVED) {
            repository.markPaid(orderId);
            return true;
        }

        return false;
    }
}
```

Lớp này tự tạo hai phụ thuộc cụ thể. Khi test gọi `checkout`, nó có thể mở kết nối mạng và cơ sở dữ liệu thật. Không có cách rõ ràng để cung cấp một kết quả thanh toán giả hoặc kiểm tra việc lưu trạng thái mà không chạm vào hạ tầng.

Vấn đề nằm ở việc dịch vụ vừa thực hiện quy tắc checkout vừa quyết định cách tạo các thành phần kỹ thuật. Hãy chuyển trách nhiệm tạo đối tượng ra bên ngoài.

### Khai báo hợp đồng cho cộng tác viên

```java
public interface PaymentGateway {
    PaymentResult charge(String orderId, long amountInCents);
}

public interface OrderRepository {
    void markPaid(String orderId);
}

public enum PaymentResult {
    APPROVED,
    DECLINED
}
```

Các interface này diễn tả những điều dịch vụ cần biết. Chúng không bộc lộ chi tiết HTTP hoặc SQL. Trong một dự án, các kiểu này có thể được đặt trong package ứng dụng hoặc miền tùy theo kiến trúc.

### Truyền phụ thuộc qua constructor

```java
import java.util.Objects;

public class CheckoutService {
    private final PaymentGateway paymentGateway;
    private final OrderRepository orderRepository;

    public CheckoutService(
            PaymentGateway paymentGateway,
            OrderRepository orderRepository) {
        this.paymentGateway = Objects.requireNonNull(paymentGateway);
        this.orderRepository = Objects.requireNonNull(orderRepository);
    }

    public boolean checkout(String orderId, long amountInCents) {
        if (amountInCents <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }

        PaymentResult result = paymentGateway.charge(orderId, amountInCents);
        if (result != PaymentResult.APPROVED) {
            return false;
        }

        orderRepository.markPaid(orderId);
        return true;
    }
}
```

`CheckoutService` không còn tự tạo adapter. Hai cộng tác viên được cung cấp khi tạo dịch vụ và lưu trong trường `final`, vì chúng là các phụ thuộc bắt buộc trong suốt vòng đời đối tượng. Constructor cũng từ chối giá trị `null` để lỗi cấu hình được phát hiện ngay khi khởi tạo.

Hành vi được kiểm tra ở đây gồm:

- Số tiền không hợp lệ bị từ chối trước khi gọi gateway.
- Khi gateway chấp nhận, dịch vụ đánh dấu đơn đã thanh toán và trả về `true`.
- Khi gateway từ chối, dịch vụ trả về `false` và không đánh dấu đơn đã thanh toán.

Đây là các quy tắc của ví dụ. Một hệ thống thật có thể cần xử lý timeout, trạng thái thanh toán không xác định, idempotency key hoặc lỗi lưu repository sau khi đã thu tiền. Những hành vi đó cần được làm rõ và kiểm thử riêng theo hợp đồng thực tế.

## 5. Viết test với fake và stub

Khi dịch vụ nhận phụ thuộc từ bên ngoài, test có thể tạo các triển khai nhỏ để điều khiển kết quả và ghi nhận tác động.

### Fake gateway và fake repository

```java
import java.util.ArrayList;
import java.util.List;

final class FakePaymentGateway implements PaymentGateway {
    private final PaymentResult nextResult;
    private String chargedOrderId;
    private long chargedAmount;

    FakePaymentGateway(PaymentResult nextResult) {
        this.nextResult = nextResult;
    }

    @Override
    public PaymentResult charge(String orderId, long amountInCents) {
        this.chargedOrderId = orderId;
        this.chargedAmount = amountInCents;
        return nextResult;
    }

    String chargedOrderId() {
        return chargedOrderId;
    }

    long chargedAmount() {
        return chargedAmount;
    }
}

final class FakeOrderRepository implements OrderRepository {
    private final List<String> paidOrderIds = new ArrayList<>();

    @Override
    public void markPaid(String orderId) {
        paidOrderIds.add(orderId);
    }

    List<String> paidOrderIds() {
        return List.copyOf(paidOrderIds);
    }
}
```

Fake gateway hoạt động như một phiên bản đơn giản có thể điều khiển được. Nó trả về kết quả đã cấu hình và ghi lại thông tin khoản thu. Fake repository lưu những đơn đã đánh dấu thanh toán trong bộ nhớ. Vì mỗi test tạo fake mới, dữ liệu của test này không rò sang test khác.

### Kiểm thử thanh toán thành công

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import org.junit.jupiter.api.Test;

class CheckoutServiceTest {
    @Test
    void marksOrderPaidWhenGatewayApprovesCharge() {
        FakePaymentGateway gateway = new FakePaymentGateway(PaymentResult.APPROVED);
        FakeOrderRepository repository = new FakeOrderRepository();
        CheckoutService service = new CheckoutService(gateway, repository);

        boolean completed = service.checkout("ORD-42", 12500);

        assertTrue(completed);
        assertEquals("ORD-42", gateway.chargedOrderId());
        assertEquals(12500, gateway.chargedAmount());
        assertEquals(List.of("ORD-42"), repository.paidOrderIds());
    }
}
```

Test tạo mọi cộng tác viên cần thiết, gọi một hành vi và xác nhận kết quả cùng tác động có ý nghĩa. Việc xác nhận gateway nhận đúng mã đơn và số tiền là phù hợp vì đây là dữ liệu của yêu cầu thu tiền bên ngoài. Việc xác nhận repository ghi nhận đơn đã thanh toán là phù hợp vì đó là kết quả nghiệp vụ cần có.

Các đoạn code được tách theo mục đích học tập; khi đưa vào dự án, đặt các lớp fake trong source set test và import các kiểu tương ứng.

### Kiểm thử khi gateway từ chối

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class CheckoutDeclinedTest {
    @Test
    void leavesOrderUnpaidWhenGatewayDeclinesCharge() {
        FakePaymentGateway gateway = new FakePaymentGateway(PaymentResult.DECLINED);
        FakeOrderRepository repository = new FakeOrderRepository();
        CheckoutService service = new CheckoutService(gateway, repository);

        boolean completed = service.checkout("ORD-43", 12500);

        assertFalse(completed);
        assertTrue(repository.paidOrderIds().isEmpty());
    }
}
```

Test này chứng minh nhánh từ chối không tạo trạng thái đã thanh toán. Nếu muốn tránh lặp setup, có thể gom các test vào cùng một lớp hoặc dùng phương thức trợ giúp tạo dịch vụ. Hãy giữ fixture đơn giản và riêng cho từng test.

### Kiểm thử đầu vào không hợp lệ

```java
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class CheckoutValidationTest {
    @Test
    void rejectsZeroAmountBeforeCallingGateway() {
        FakePaymentGateway gateway = new FakePaymentGateway(PaymentResult.APPROVED);
        FakeOrderRepository repository = new FakeOrderRepository();
        CheckoutService service = new CheckoutService(gateway, repository);

        assertThrows(
                IllegalArgumentException.class,
                () -> service.checkout("ORD-44", 0));

        assertNull(gateway.chargedOrderId());
        assertTrue(repository.paidOrderIds().isEmpty());
    }
}
```

Test này xác nhận lỗi đầu vào xảy ra trước tác động bên ngoài. `assertNull` làm rõ rằng gateway chưa ghi nhận mã đơn nào, nghĩa là lời gọi thanh toán chưa diễn ra. Ví dụ cũng cho thấy fake có thể cung cấp bằng chứng về việc gateway chưa được gọi.

## 6. Các kiểu tiêm phụ thuộc

Có một số cách phổ biến để truyền cộng tác viên. Chọn cách phù hợp với vòng đời và tính bắt buộc của phụ thuộc.

| Kiểu tiêm | Cách hoạt động | Khi phù hợp |
|---|---|---|
| Constructor injection | Truyền phụ thuộc qua constructor | Phụ thuộc bắt buộc, tồn tại trong suốt vòng đời đối tượng |
| Setter injection | Tạo đối tượng trước, sau đó truyền phụ thuộc qua setter | Phụ thuộc tùy chọn hoặc có thể cấu hình lại sau khi tạo |
| Method injection | Truyền phụ thuộc vào từng lần gọi phương thức | Phụ thuộc chỉ cần cho một thao tác cụ thể hoặc thay đổi theo lần gọi |
| Field injection | Framework gán trực tiếp vào trường | Có thể xuất hiện trong một số framework, nhưng làm phụ thuộc khó thấy và khó tạo đối tượng thuần trong test |

### Constructor injection

Đây thường là lựa chọn mặc định cho phụ thuộc bắt buộc:

```java
import java.util.Objects;

public class ReportService {
    private final ReportRepository repository;

    public ReportService(ReportRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }
}
```

Lớp không thể được tạo hợp lệ nếu thiếu repository. Chữ ký constructor thể hiện yêu cầu rõ ràng, trường `final` giúp phụ thuộc không bị thay đổi ngoài ý muốn và test có thể tạo đối tượng trực tiếp.

### Method injection

Nếu một giá trị hoặc collaborator chỉ cần cho một thao tác, truyền nó vào phương thức:

```java
import java.io.OutputStream;

public class InvoiceExporter {
    public void export(Invoice invoice, OutputStream destination) {
        // Ghi invoice vào destination.
    }
}
```

`OutputStream` được truyền vào vì nơi nhận đầu ra có thể khác nhau ở mỗi lần xuất. Không cần giữ nó thành trạng thái của đối tượng nếu nó chỉ phục vụ một lần gọi.

### Setter injection

Setter có thể phù hợp với phụ thuộc tùy chọn, nhưng cần tránh tạo ra đối tượng ở trạng thái chưa sẵn sàng:

```java
import java.util.Objects;

public class NotificationService {
    private AuditLogger auditLogger = AuditLogger.noOp();

    public void setAuditLogger(AuditLogger auditLogger) {
        this.auditLogger = Objects.requireNonNull(auditLogger);
    }
}
```

Trong ví dụ, logger có triển khai mặc định không làm gì nên service có thể hoạt động mà không cần cấu hình thêm. Nếu phụ thuộc thực sự bắt buộc, constructor injection thường an toàn hơn vì đối tượng không thể được sử dụng trước khi có đủ cộng tác viên.

### Field injection và phụ thuộc ẩn

Một số framework hỗ trợ field injection bằng annotation. Cách này có thể ngắn, nhưng phụ thuộc không hiện rõ trong constructor và đối tượng khó được tạo bằng `new` trong test đơn vị. Nếu dự án dùng framework, hãy hiểu vòng đời và cách inject của framework; với logic nghiệp vụ thuần, constructor injection thường giúp cấu trúc dễ đọc và dễ kiểm thử hơn.

## 7. Composition root: nơi kết nối triển khai thật

Khi dịch vụ không tự tạo phụ thuộc, ứng dụng vẫn cần một nơi quyết định dùng triển khai nào. Nơi này thường được gọi là **composition root**: điểm khởi tạo ứng dụng, nơi các đối tượng cụ thể được tạo và kết nối với nhau.

Ví dụ minh họa dưới đây tập trung vào vị trí kết nối đối tượng. Các hàm đọc cấu hình và lớp adapter phụ thuộc vào ứng dụng cụ thể nên được cung cấp trong phần khởi tạo thực tế:

```java
import java.net.http.HttpClient;
import javax.sql.DataSource;

public class Application {
    public static void main(String[] args) {
        HttpClient httpClient = HttpClient.newHttpClient();
        DataSource dataSource = createDataSourceFromConfig();
        PaymentGateway paymentGateway = new HttpPaymentGateway(httpClient, paymentConfig());
        OrderRepository orderRepository = new JdbcOrderRepository(dataSource);

        CheckoutService checkoutService =
                new CheckoutService(paymentGateway, orderRepository);

        // Truyền checkoutService vào controller hoặc bộ xử lý yêu cầu.
    }
}
```

Phần khởi tạo này thuộc lớp ngoài của ứng dụng. Dịch vụ checkout chỉ nhận các hợp đồng mà nó cần. Khi chạy test, composition root của test tạo fake thay vì adapter thật. Khi chạy production, cấu hình ứng dụng tạo adapter phù hợp với môi trường.

Trong ứng dụng dùng Spring hoặc một DI container khác, framework có thể đảm nhiệm composition root thông qua cấu hình bean. DI container tự động hóa việc tạo và kết nối đối tượng; nó không thay đổi nguyên tắc thiết kế: phụ thuộc cần rõ ràng, hợp đồng cần có ý nghĩa và logic nghiệp vụ không nên tìm dịch vụ tùy tiện từ container.

## 8. Phân biệt DI, IoC và Dependency Inversion

Các thuật ngữ này liên quan nhưng không đồng nghĩa:

- **Dependency Injection:** cách cung cấp một phụ thuộc cho đối tượng từ bên ngoài, ví dụ truyền qua constructor.
- **Inversion of Control (IoC):** nguyên tắc chuyển quyền điều phối hoặc tạo đối tượng ra khỏi thành phần đang sử dụng chúng. DI là một cách triển khai IoC.
- **Dependency Inversion Principle (DIP):** nguyên tắc thiết kế trong đó các chính sách cấp cao không phụ thuộc trực tiếp vào chi tiết cấp thấp; cả hai dựa vào abstraction phù hợp.

Một lớp có thể dùng constructor injection với một lớp cụ thể mà không có interface. Khi đó, ta đã truyền phụ thuộc từ bên ngoài, nhưng chưa chắc đã đảo ngược hướng phụ thuộc ở mức kiến trúc. Ngược lại, chỉ tạo interface mà dịch vụ vẫn tự tìm implementation qua service locator thì phụ thuộc vẫn bị ẩn.

## 9. Chọn abstraction vừa đủ

Interface có ích khi nó tạo ra một ranh giới có ý nghĩa: nhà cung cấp có thể thay đổi, tài nguyên cần thay thế trong test, hoặc nhiều triển khai có hợp đồng chung. Interface không có ích khi nó chỉ lặp lại mọi phương thức của một lớp mà không tạo khả năng thay thế hoặc làm rõ trách nhiệm.

### Khi nào nên tạo interface?

- Thành phần giao tiếp với hệ thống ngoài như thanh toán, email, lưu trữ hoặc message broker.
- Có nhiều triển khai hợp lệ, chẳng hạn repository trong bộ nhớ và repository dùng cơ sở dữ liệu.
- Test cần kiểm soát kết quả hoặc lỗi của một collaborator.
- Hợp đồng cần ổn định trong khi chi tiết kỹ thuật có thể đổi.

### Khi nào chưa cần?

- Một lớp miền nhỏ, thuần và dễ tạo trực tiếp.
- Một phương thức tính toán không có I/O hoặc trạng thái ngoài.
- Interface chỉ có một triển khai, không tạo ranh giới có ý nghĩa và không giúp test hoặc thiết kế rõ hơn.
- Abstraction được tạo chỉ vì “mọi class đều phải có interface”.

Đừng chia một lớp thành nhiều interface nhỏ đến mức người đọc phải lần qua nhiều tệp mới hiểu một hành vi. Hãy đặt tên abstraction theo điều bên sử dụng cần, chẳng hạn `PaymentGateway`, thay vì tên kỹ thuật chung như `IService` hoặc `ManagerInterface`.

## 10. Những cách làm khiến phụ thuộc vẫn khó kiểm soát

### Service locator

Service locator là một đối tượng hoặc container mà lớp gọi để tìm phụ thuộc khi cần:

```java
public class CheckoutService {
    public boolean checkout(String orderId, long amountInCents) {
        PaymentGateway gateway = ServiceLocator.get(PaymentGateway.class);
        // ...
        return true;
    }
}
```

Chữ ký lớp không thể hiện nó cần `PaymentGateway`. Test phải cấu hình locator toàn cục hoặc thay trạng thái container. Điều này làm phụ thuộc khó nhìn thấy và dễ tạo tương tác giữa các test. Hãy truyền collaborator qua constructor hoặc phương thức để hợp đồng rõ ràng.

### Singleton toàn cục và static state

Một singleton có thể tiện để truy cập logger hoặc client, nhưng nếu dịch vụ nghiệp vụ đọc trạng thái mutable từ singleton, các test có thể ảnh hưởng lẫn nhau. Ưu tiên truyền collaborator rõ ràng. Những tiện ích thuần, bất biến như hàm chuyển đổi không có trạng thái có thể vẫn là static nếu điều đó làm thiết kế đơn giản.

### Tạo phụ thuộc mới trong mỗi phương thức

Tự gọi `new HttpClient()` hoặc tạo repository trong mỗi lần thao tác làm khó tái sử dụng cấu hình, quản lý vòng đời và thay thế trong test. Tạo các đối tượng có vòng đời dài ở composition root hoặc factory phù hợp, rồi truyền vào thành phần cần dùng.

### Tiêm quá nhiều phụ thuộc

Constructor có quá nhiều collaborator có thể là dấu hiệu lớp đang làm nhiều trách nhiệm. Đừng chỉ chấp nhận một constructor dài bằng cách chuyển mọi thứ sang container. Xem xét tách trách nhiệm theo hành vi, gom nhóm phụ thuộc có ý nghĩa hoặc chuyển một phần quy trình sang dịch vụ phù hợp. Không tách lớp chỉ để giảm số tham số nếu kết quả làm luồng nghiệp vụ khó hiểu hơn.

## 11. Quản lý vòng đời và tính bất biến

Phụ thuộc được tiêm cần có vòng đời phù hợp với đối tượng nhận nó. Ví dụ, một repository có thể được dùng chung nếu nó an toàn với cách truy cập đồng thời và quản lý kết nối đúng; một đối tượng giữ trạng thái theo yêu cầu có thể cần tạo riêng cho từng request.

Một số nguyên tắc thực hành:

- Dùng `final` cho phụ thuộc bắt buộc không cần thay đổi sau khi khởi tạo.
- Không chia sẻ fake hoặc mock có trạng thái giữa nhiều test nếu chúng có thể ảnh hưởng lẫn nhau.
- Để composition root hoặc container quản lý vòng đời tài nguyên như connection pool và client.
- Đóng tài nguyên theo đúng chủ sở hữu; dịch vụ không nên đóng một collaborator dùng chung sau mỗi lời gọi nếu nó không sở hữu vòng đời đó.
- Không giữ dữ liệu của một request trong collaborator singleton dùng chung.
- Làm rõ phụ thuộc tùy chọn bằng giá trị mặc định có ý nghĩa hoặc API cấu hình riêng.

Nếu đối tượng được truyền vào có trạng thái mutable, hãy xác định ai sở hữu trạng thái và ai chịu trách nhiệm đồng bộ. Constructor injection làm phụ thuộc rõ hơn nhưng không tự giải quyết vấn đề thread safety hoặc vòng đời.

## 12. Kiểm thử adapter và hợp đồng bên ngoài

Test dùng fake xác nhận logic của `CheckoutService` với hợp đồng `PaymentGateway`. Nó không chứng minh `HttpPaymentGateway` tạo đúng HTTP request, xử lý timeout đúng hoặc ánh xạ response chính xác. Những điều đó cần kiểm thử adapter riêng.

Một cách phân chia hợp lý:

| Kiểm thử | Thành phần thật | Thành phần thay thế | Điều được xác nhận |
|---|---|---|---|
| Unit test của checkout | `CheckoutService` | `PaymentGateway`, `OrderRepository` | Quy tắc điều phối thanh toán và cập nhật đơn |
| Test adapter thanh toán | `HttpPaymentGateway` | HTTP server giả hoặc stub transport | Đường dẫn, payload, mã phản hồi, lỗi và timeout |
| Test repository tích hợp | `JdbcOrderRepository` và cơ sở dữ liệu thử nghiệm | Không thay repository; có thể dùng database container | SQL, mapping và transaction thực tế |
| Test đầu-cuối | Luồng ứng dụng qua nhiều thành phần | Có thể dùng môi trường staging hoặc sandbox | Các thành phần được cấu hình và kết nối đúng |

Test double cần phản ánh hợp đồng mà test quan tâm. Nếu fake trả về kết quả không thể xuất hiện trong hệ thống thật, test có thể xác nhận một tình huống giả. Hãy giữ các adapter được kiểm tra với giao thức hoặc hệ thống thật ở phạm vi phù hợp.

## 13. Quy trình áp dụng DI trong một vòng TDD

Khi một hành vi khó kiểm thử vì phụ thuộc bên ngoài, có thể thực hiện theo các bước sau:

1. Viết test cho hành vi quan sát được và xác định phụ thuộc nào đang cản trở việc kiểm soát đầu vào hoặc kết quả.
2. Tạo một ranh giới nhỏ diễn tả điều thành phần cần từ phụ thuộc, chẳng hạn `PaymentGateway`.
3. Truyền collaborator qua constructor hoặc phương thức phù hợp.
4. Viết fake hoặc stub trong test để điều khiển kết quả và xác nhận tác động.
5. Cấu hình triển khai thật tại composition root.
6. Chạy unit test để xác nhận logic; chạy test adapter hoặc tích hợp để xác nhận kết nối thật.
7. Refactor tên, trách nhiệm và cấu trúc nếu cần, giữ các kiểm thử liên quan xanh.

Nếu chỉ cần kiểm soát thời gian, có thể tiêm `Clock` thay vì tạo abstraction thời gian riêng:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public class ExpirationService {
    private final Clock clock;

    public ExpirationService(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    public boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}
```

Trong test, truyền `Clock.fixed(...)` để thời điểm không thay đổi giữa các lần chạy. Ví dụ này minh họa rằng thư viện chuẩn đã có abstraction phù hợp; không cần tự tạo interface nếu kiểu có sẵn đáp ứng hợp đồng.

## 14. Các sai lầm thường gặp

- **Tiêm mọi thứ:** tạo interface cho từng lớp dù không có ranh giới hoặc nhu cầu thay thế. Chỉ trừu tượng hóa nơi có lý do rõ.
- **Dùng service locator:** phụ thuộc vẫn bị ẩn sau một container toàn cục. Truyền collaborator trực tiếp.
- **Dùng field injection cho logic thuần:** làm đối tượng khó tạo và phụ thuộc khó nhận biết. Ưu tiên constructor injection cho phụ thuộc bắt buộc.
- **Để lớp nghiệp vụ tự tạo adapter:** logic kiểm thử có thể gọi mạng hoặc cơ sở dữ liệu thật. Đưa việc khởi tạo ra composition root.
- **Mock mọi đối tượng:** test bị gắn với cách triển khai và dễ vỡ khi refactor. Dùng đối tượng thật cho value object và collaborator thuần; dùng fake/stub ở ranh giới cần kiểm soát.
- **Xác nhận quá nhiều lời gọi nội bộ:** test kiểm tra thứ tự gọi helper thay vì kết quả có ý nghĩa. Chỉ xác nhận tương tác thuộc hợp đồng.
- **Bỏ qua kiểm thử tích hợp:** unit test với fake không chứng minh adapter thật hoạt động. Bổ sung test ở ranh giới cần thiết.
- **Không quản lý vòng đời:** chia sẻ collaborator có trạng thái giữa request hoặc test gây lỗi cạnh tranh. Xác định phạm vi và quyền sở hữu tài nguyên.
- **Constructor quá dài:** có thể cho thấy lớp đang có quá nhiều trách nhiệm. Đánh giá lại cấu trúc thay vì chuyển mọi thứ vào container.

## 15. Checklist thiết kế phụ thuộc dễ kiểm thử

Trước khi hoàn tất một thay đổi, hãy kiểm tra:

- [ ] Các cộng tác viên ảnh hưởng đến hành vi được thể hiện rõ trong chữ ký lớp hoặc phương thức.
- [ ] Logic nghiệp vụ không tự tạo hoặc tự tìm dịch vụ hạ tầng bên trong thao tác.
- [ ] Phụ thuộc bắt buộc được truyền qua constructor và được giữ bất biến khi phù hợp.
- [ ] Abstraction được đặt ở ranh giới có ý nghĩa, không tạo interface chỉ theo hình thức.
- [ ] Test có thể truyền fake hoặc stub để điều khiển kết quả bên ngoài.
- [ ] Test xác nhận kết quả và tác động có ý nghĩa theo hợp đồng.
- [ ] Mỗi test tạo collaborator có trạng thái riêng hoặc quản lý trạng thái dùng chung rõ ràng.
- [ ] Composition root chịu trách nhiệm kết nối triển khai thật.
- [ ] Adapter và repository có kiểm thử tích hợp phù hợp.
- [ ] Vòng đời, quyền sở hữu và tính đồng thời của tài nguyên đã được xem xét.
- [ ] Bộ kiểm thử liên quan vẫn xanh sau khi thay đổi cấu trúc.

Giảm phụ thuộc và truyền cộng tác viên từ bên ngoài giúp mã nghiệp vụ dễ hiểu, dễ cô lập và dễ kiểm thử. Khi một thành phần khai báo rõ nó cần gì, test có thể điều khiển những cộng tác viên đó để xác nhận hành vi nhanh và lặp lại được. Kết hợp constructor injection, abstraction vừa đủ và composition root rõ ràng sẽ giúp TDD tạo phản hồi đáng tin cậy mà không làm thiết kế phức tạp hơn mức cần thiết.
