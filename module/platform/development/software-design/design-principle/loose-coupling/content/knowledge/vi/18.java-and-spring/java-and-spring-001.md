# Biểu diễn hợp đồng bằng interface hoặc kiểu cụ thể có phạm vi phù hợp

Trong Java, một thành phần có thể cộng tác với thành phần khác thông qua interface hoặc thông qua một kiểu lớp cụ thể. Interface mô tả các thao tác mà bên sử dụng được phép dựa vào; lớp cụ thể cung cấp cách thực hiện. Cả hai đều có thể tạo thành hợp đồng, miễn là phạm vi sử dụng, trách nhiệm và hành vi được xác định rõ.

Một quan niệm thường gặp là mọi lớp dịch vụ đều phải có một interface riêng. Nếu có `OrderService` thì phải tạo `OrderServiceImpl`; nếu có một repository thì phải tạo interface dù chỉ có một implementation và không có ranh giới thay thế thực sự. Cách làm này có thể tạo thêm nhiều kiểu, file và tầng chuyển tiếp mà không giảm phụ thuộc đáng kể.

Ở chiều ngược lại, dùng kiểu cụ thể ở mọi nơi có thể khiến module nghiệp vụ phụ thuộc trực tiếp vào framework, SDK hoặc implementation có khả năng thay đổi. Khi cần thay nhà cung cấp, cô lập kiểm thử hoặc công bố một API cho module khác, phụ thuộc đó có thể lan rộng.

Thiết kế liên kết lỏng cần lựa chọn kiểu theo **hợp đồng và phạm vi thay đổi**: dùng interface khi cần một ranh giới hành vi ổn định hoặc nhiều implementation có thể thay thế; dùng kiểu cụ thể khi đó là một thành phần ổn định, thuộc cùng phạm vi sở hữu và không có nhu cầu thay thế độc lập. Trong Spring, dependency injection giúp cung cấp implementation phù hợp, nhưng không tự quyết định abstraction nào là hợp lý.

## 1. Interface và kiểu cụ thể biểu diễn hai loại thông tin khác nhau

Interface mô tả một khả năng mà bên sử dụng cần. Nó trả lời câu hỏi: "Thành phần này có thể làm gì và caller được dựa vào cam kết nào?"

~~~java
public interface PaymentPort {
    PaymentResult charge(ChargeRequest request);
}
~~~

Một lớp cụ thể triển khai khả năng đó:

~~~java
final class AcmePaymentAdapter implements PaymentPort {
    private final AcmeClient client;

    AcmePaymentAdapter(AcmeClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult charge(ChargeRequest request) {
        // Chuyển request nội bộ sang định dạng của Acme.
        // Gọi API bên ngoài và ánh xạ response về PaymentResult.
        return client.charge(toAcmeRequest(request))
                .toPaymentResult();
    }
}
~~~

Bên sử dụng chỉ cần biết `PaymentPort`:

~~~java
final class PlaceOrderService {
    private final PaymentPort payments;

    PlaceOrderService(PaymentPort payments) {
        this.payments = payments;
    }

    PlaceOrderResult place(PlaceOrderCommand command) {
        PaymentResult payment = payments.charge(
                new ChargeRequest(
                        command.orderId(),
                        command.total(),
                        command.idempotencyKey()));

        return PlaceOrderResult.from(payment);
    }
}
~~~

`PlaceOrderService` không cần biết nhà cung cấp thanh toán, SDK, endpoint hay cách xác thực. Implementation có thể đổi nếu vẫn đáp ứng hợp đồng `PaymentPort`.

Một kiểu cụ thể có thể phù hợp khi nó là một thành phần ổn định trong cùng module:

~~~java
final class OrderNumberFormatter {
    String format(OrderId id) {
        return "ORD-" + id.value();
    }
}
~~~

Nếu định dạng này là quy tắc nội bộ, chỉ có một cách thực hiện và không cần thay đổi độc lập, việc tạo `OrderNumberFormatter` là đủ. Không nhất thiết phải tạo thêm `OrderNumberFormatterPort` chỉ để truyền một dependency đơn giản.

## 2. Hợp đồng là hành vi, không chỉ là danh sách phương thức

Một interface có phương thức `charge()` chưa mô tả đầy đủ hợp đồng. Caller còn cần biết:

- Đầu vào nào hợp lệ và được hiểu theo đơn vị gì?
- Kết quả thành công, từ chối và chưa xác định được phân biệt ra sao?
- Lỗi nào được trả về, lỗi nào được ném ra?
- Thao tác có thể được gọi lại an toàn không?
- Có giới hạn thời gian hoặc cam kết nhất quán nào không?
- Implementation có được phép thay đổi trạng thái hoặc phát sinh side effect nào?

Ví dụ, hợp đồng thanh toán có thể định nghĩa kết quả rõ ràng:

~~~java
public sealed interface PaymentResult {
    record Approved(PaymentReference reference)
            implements PaymentResult {}

    record Declined(DeclineReason reason)
            implements PaymentResult {}

    record OutcomeUnknown()
            implements PaymentResult {}
}
~~~

Và request thể hiện rõ đơn vị, định danh và khóa chống lặp:

~~~java
public record ChargeRequest(
        OrderId orderId,
        Money amount,
        String idempotencyKey) {
}
~~~

Hợp đồng có thể quy định rằng cùng một idempotency key và cùng nội dung yêu cầu không được tạo thêm khoản thu. Timeout không được mặc định là từ chối vì nhà cung cấp có thể đã xử lý giao dịch nhưng response bị mất. Những cam kết này quan trọng hơn việc chỉ có một interface.

Một interface nhỏ nhưng mơ hồ vẫn có thể tạo liên kết chặt. Ngược lại, một kiểu cụ thể có API ổn định, rõ và được đóng gói tốt vẫn có thể là hợp đồng phù hợp trong phạm vi nội bộ.

## 3. Khi nào nên tạo interface?

Interface thường có giá trị khi một hoặc nhiều điều kiện sau xuất hiện.

### Có nhiều implementation hợp lệ

Ví dụ, ứng dụng có thể lưu tệp qua hệ thống cục bộ trong môi trường phát triển và object storage trong production:

~~~java
public interface DocumentStorage {
    void save(DocumentId id, byte[] content);
    Optional<byte[]> load(DocumentId id);
}
~~~

Các implementation có thể là:

- `LocalDocumentStorage` cho phát triển cục bộ.
- `S3DocumentStorage` cho môi trường vận hành.
- `InMemoryDocumentStorage` cho test.

Bên sử dụng phụ thuộc vào `DocumentStorage` và không phải thay đổi khi lựa chọn implementation đổi.

### Có ranh giới giữa module hoặc hệ thống

Một module nghiệp vụ cần lưu đơn hàng nhưng không nên biết chi tiết database. Interface `OrderRepository` có thể là hợp đồng do module sở hữu; adapter SQL triển khai nó ở tầng hạ tầng.

### Cần cô lập phụ thuộc bên ngoài

SDK, API đối tác, message broker, filesystem và clock hệ thống là những chi tiết có thể thay đổi hoặc cần mô phỏng trong test. Port giúp giữ các chi tiết đó ở biên.

### Có nhiều caller nhưng cần một hợp đồng nhỏ ổn định

Một interface có thể bảo vệ các consumer khỏi việc implementation bổ sung hoặc thay đổi phương thức nội bộ. Consumer chỉ nhìn thấy những thao tác được công bố.

### Cần kiểm thử độc lập tại ranh giới

Nếu một use case cần fake một dịch vụ bên ngoài để kiểm tra quy tắc nghiệp vụ, interface hẹp giúp cung cấp fake mà không khởi động hạ tầng thật.

Tuy nhiên, "có thể mock" không phải lý do duy nhất để tạo interface. Nếu một lớp cụ thể ổn định, rẻ và dễ tạo trong test, có thể kiểm thử trực tiếp thay vì tạo abstraction chỉ để thay nó bằng mock.

## 4. Khi nào kiểu cụ thể là lựa chọn phù hợp?

Dùng kiểu cụ thể khi thành phần và cách sử dụng của nó thuộc cùng phạm vi sở hữu, hành vi ổn định và không cần nhiều implementation độc lập.

Các trường hợp thường gặp:

- Value object như `Money`, `OrderId` hoặc `EmailAddress`.
- DTO hoặc command bất biến như `CreateOrderCommand`.
- Hàm chuyển đổi nội bộ có một cách thực hiện rõ.
- Domain policy nhỏ, ổn định và không đại diện cho một cổng tích hợp.
- Thành phần tiện ích không chứa tài nguyên hoặc side effect bên ngoài.
- Một lớp package-private được dùng bên trong một module và không phải API mở rộng.

Ví dụ:

~~~java
public record Money(
        long minorUnits,
        Currency currency) {

    public Money {
        Objects.requireNonNull(currency);

        if (minorUnits < 0) {
            throw new IllegalArgumentException(
                    "Amount cannot be negative");
        }
    }

    public Money add(Money other) {
        if (!currency.equals(other.currency())) {
            throw new IllegalArgumentException(
                    "Currency mismatch");
        }

        return new Money(
                minorUnits + other.minorUnits(),
                currency);
    }
}
~~~

`Money` biểu diễn giá trị và quy tắc của miền. Một interface `Money` không tạo thêm lợi ích rõ ràng vì caller cần giá trị và semantics cụ thể của tiền.

Một ví dụ khác là policy nội bộ:

~~~java
final class OrderExpiryPolicy {
    private final Duration maximumAge;

    OrderExpiryPolicy(Duration maximumAge) {
        this.maximumAge = maximumAge;
    }

    boolean isExpired(Instant createdAt, Instant now) {
        return !createdAt.plus(maximumAge).isAfter(now);
    }
}
~~~

Nếu ứng dụng không có các biến thể policy cần thay độc lập, lớp cụ thể này có thể được tiêm qua constructor. Nếu sau này có nhiều chính sách hết hạn khác nhau theo loại đơn hàng hoặc tenant, lúc đó mới cân nhắc một interface hoặc registry theo nhu cầu thực tế.

## 5. Đặt interface ở phía sở hữu nhu cầu

Khi một use case cần khả năng từ hạ tầng, hợp đồng nên phản ánh nhu cầu của use case thay vì sao chép API của implementation.

Ví dụ, module đơn hàng cần lưu và đọc đơn hàng:

~~~java
public interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(OrderId id);
}
~~~

Adapter SQL triển khai hợp đồng:

~~~java
@Repository
final class SqlOrderRepository implements OrderRepository {
    private final JdbcTemplate jdbc;

    SqlOrderRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public void save(Order order) {
        // Chuyển Order thành câu lệnh SQL.
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        // Đọc dữ liệu SQL và dựng lại Order.
        return Optional.empty();
    }
}
~~~

Phần lõi sở hữu `OrderRepository` vì nó định nghĩa dữ liệu và thao tác cần cho nghiệp vụ. Adapter phụ thuộc vào hợp đồng này và biết cách thực hiện bằng JDBC.

Nếu interface được đặt trong module hạ tầng rồi domain phải import ngược vào hạ tầng để sử dụng, hướng phụ thuộc đã bị đảo ngược. Vị trí của interface cũng là một quyết định kiến trúc: hãy đặt nó ở phía cần sự ổn định và có quyền định nghĩa hợp đồng.

Không phải mọi interface đều phải đặt trong domain. Một hợp đồng tích hợp công khai có thể thuộc application layer hoặc module API. Điều quan trọng là không để abstraction bị chi phối bởi chi tiết của adapter.

## 6. Tránh tạo interface cho mọi lớp một cách máy móc

Mẫu sau thường được tạo tự động:

~~~java
public interface CustomerService {
    Customer findById(CustomerId id);
}

public class CustomerServiceImpl implements CustomerService {
    // Một implementation duy nhất.
}
~~~

Nếu interface không tạo ra ranh giới module, khả năng thay thế, hợp đồng công khai hoặc nhu cầu kiểm thử có ý nghĩa, nó có thể chỉ thêm một tầng chuyển tiếp.

Những dấu hiệu abstraction không đem lại giá trị:

- Interface và implementation có cùng tên, cùng phương thức và cùng phạm vi.
- Không có khả năng thay thế hợp lý hoặc không có lý do để thay.
- Interface chỉ được tạo vì quy ước "mỗi service phải có interface".
- Mọi consumer vẫn phải biết implementation cụ thể để sử dụng.
- Interface phơi bày quá nhiều phương thức nội bộ.
- Thay đổi implementation luôn kéo theo thay đổi interface mà không có consumer độc lập.

Không cần cấm interface một implementation. Nhiều port chỉ có một adapter ở hiện tại nhưng vẫn đáng có vì nó bảo vệ một ranh giới quan trọng. Câu hỏi cần đặt ra là: abstraction này bảo vệ ai khỏi quyết định thay đổi nào?

## 7. Interface nhỏ theo nhu cầu của consumer

Một interface lớn có thể làm các consumer phụ thuộc vào nhiều phương thức mà họ không sử dụng. Đây là dấu hiệu cần xem xét Interface Segregation Principle.

Ví dụ, một interface quá rộng:

~~~java
public interface CustomerPlatform {
    Customer find(CustomerId id);
    void save(Customer customer);
    void sendMarketingEmail(CustomerId id);
    void exportAllCustomers(ExportFormat format);
    void deletePermanently(CustomerId id);
}
~~~

Use case chỉ cần đọc hồ sơ khách hàng không cần phụ thuộc vào khả năng gửi email hoặc xóa dữ liệu. Có thể tách hợp đồng theo nhu cầu:

~~~java
public interface CustomerReader {
    Optional<CustomerProfile> findProfile(CustomerId id);
}

public interface CustomerWriter {
    void save(Customer customer);
}
~~~

Các consumer chỉ nhận khả năng cần thiết:

~~~java
final class CustomerProfileQuery {
    private final CustomerReader customers;

    CustomerProfileQuery(CustomerReader customers) {
        this.customers = customers;
    }
}
~~~

Không nên chia interface đến mức mỗi phương thức có một interface riêng nếu không có ranh giới trách nhiệm hoặc consumer thực sự khác nhau. Mục tiêu là hợp đồng vừa đủ, dễ hiểu và ổn định.

## 8. Phạm vi kiểu trong Java: public, package-private và module

Ngoài việc chọn interface hay class, cần quyết định kiểu được công khai tới đâu.

### Package-private

Nếu một lớp chỉ phục vụ nội bộ package, có thể bỏ modifier `public`:

~~~java
interface TaxCalculator {
    TaxAmount calculate(TaxableAmount amount);
}

final class DefaultTaxCalculator implements TaxCalculator {
    // Implementation nội bộ.
}
~~~

Các lớp trong package có thể cộng tác, còn package khác không thể phụ thuộc trực tiếp vào kiểu này. Đây là cách giới hạn bề mặt API và giảm số consumer bị ảnh hưởng khi refactor.

### Public API

Chỉ công khai kiểu khi module khác thực sự cần sử dụng và nhóm phát triển chấp nhận duy trì hợp đồng đó. Public API nên dùng kiểu dữ liệu có ý nghĩa, tránh phơi bày lớp implementation, entity ORM hoặc annotation của framework khi không cần thiết.

### Java module

Với Java Platform Module System, `exports` trong `module-info.java` xác định package nào được module khác truy cập. Không cần export mọi package chỉ vì lớp bên trong có modifier `public`.

~~~java
module com.example.orders {
    exports com.example.orders.api;
}
~~~

Các package implementation có thể được giữ nội bộ. Điều này tạo ranh giới ở mức module bên cạnh ranh giới class/package.

Phạm vi nhỏ hơn giúp thay đổi nội bộ dễ hơn vì ít consumer có quyền phụ thuộc vào chi tiết đó. Hãy thiết kế bề mặt API có chủ đích thay vì công khai mọi kiểu theo mặc định.

## 9. Dùng kiểu cụ thể cho value object, DTO và kết quả

Không phải mọi dữ liệu trao đổi đều cần interface. Các kiểu dữ liệu bất biến thường nên là concrete type vì caller cần một cấu trúc và semantics cụ thể.

Ví dụ:

~~~java
public record CreateOrderCommand(
        CustomerId customerId,
        List<OrderLine> lines,
        String requestId) {
}

public record OrderSummary(
        OrderId id,
        OrderStatus status,
        Money total) {
}
~~~

Command và query result là những hợp đồng dữ liệu. Chúng có thể là record, class bất biến hoặc sealed hierarchy tùy cấu trúc cần biểu diễn.

Nếu cần nhiều dạng kết quả có ý nghĩa khác nhau, sealed interface có thể phù hợp:

~~~java
public sealed interface ReservationResult {
    record Reserved(ReservationId id)
            implements ReservationResult {}

    record InsufficientStock(ProductId productId)
            implements ReservationResult {}

    record TemporarilyUnavailable()
            implements ReservationResult {}
}
~~~

Caller có thể xử lý rõ từng trường hợp. Đây là một interface có tập kiểu con được kiểm soát, không phải một abstraction mở cho mọi implementation.

Không nên dùng interface cho DTO chỉ vì muốn có thể thay lớp dữ liệu. Nếu nhiều implementation dữ liệu thực sự cần cùng một hành vi, hãy xác định hợp đồng đó. Nếu dữ liệu chỉ là một thông điệp hoặc giá trị, kiểu cụ thể thường rõ ràng hơn.

## 10. Constructor injection trong Spring

Spring có thể tiêm dependency theo kiểu khai báo trong constructor. Nếu use case phụ thuộc vào port, constructor thể hiện hợp đồng cần thiết:

~~~java
@Service
public class PlaceOrderService {
    private final OrderRepository orders;
    private final PaymentPort payments;

    public PlaceOrderService(
            OrderRepository orders,
            PaymentPort payments) {
        this.orders = orders;
        this.payments = payments;
    }
}
~~~

Một cấu hình có thể cung cấp implementation:

~~~java
@Configuration
class PaymentConfiguration {
    @Bean
    PaymentPort paymentPort(AcmeClient client) {
        return new AcmePaymentAdapter(client);
    }
}
~~~

Spring tạo bean và truyền bean triển khai `PaymentPort` vào constructor. Use case không cần import `ApplicationContext`, không tự gọi `getBean()` và không biết SDK của nhà cung cấp.

Constructor injection giúp:

- Làm rõ dependency bắt buộc.
- Cho phép trường dependency là `final`.
- Tạo đối tượng trực tiếp trong unit test mà không cần Spring.
- Phát hiện vòng phụ thuộc khi khởi tạo.
- Tách quyết định chọn implementation khỏi logic nghiệp vụ.

Nếu dependency thực sự tùy chọn hoặc chỉ cần ở một thời điểm đặc biệt, hãy thiết kế vòng đời và factory phù hợp. Đừng chuyển tất cả dependency sang setter injection chỉ để tránh constructor dài.

## 11. Spring xử lý nhiều implementation như thế nào?

Khi có một bean duy nhất triển khai interface, Spring thường có thể tiêm bean đó theo kiểu interface:

~~~java
@Component("sandboxPayment")
final class SandboxPaymentAdapter implements PaymentPort {
    // ...
}
~~~

Nếu đồng thời có nhiều bean triển khai `PaymentPort`, Spring cần biết chọn bean nào.

Có thể dùng `@Qualifier` để chỉ định rõ:

~~~java
@Component("livePayment")
final class LivePaymentAdapter implements PaymentPort {
    // ...
}

@Component("sandboxPayment")
final class SandboxPaymentAdapter implements PaymentPort {
    // ...
}

@Service
final class PlaceOrderService {
    private final PaymentPort payments;

    PlaceOrderService(
            @Qualifier("livePayment") PaymentPort payments) {
        this.payments = payments;
    }
}
~~~

Hoặc dùng `@Primary` khi có một implementation mặc định thực sự phù hợp cho phần lớn consumer:

~~~java
@Primary
@Component
final class DefaultPaymentAdapter implements PaymentPort {
    // ...
}
~~~

Không nên dùng `@Primary` chỉ để che giấu việc ứng dụng có nhiều lựa chọn cần được cấu hình rõ. Nếu implementation phụ thuộc môi trường hoặc tenant, quyết định đó nên nằm trong cấu hình hoặc một factory/policy có hợp đồng rõ ràng.

Với nhiều implementation, hãy cân nhắc liệu consumer có thật sự cần biết các biến thể không. Nếu chỉ Composition Root cần chọn implementation, giữ lựa chọn ở đó. Nếu nghiệp vụ cần chọn theo từng request, cung cấp một abstraction hẹp như `PaymentProviderSelector` thay vì tiêm toàn bộ `ApplicationContext`.

## 12. Khi nào nên inject kiểu cụ thể trong Spring?

Spring không yêu cầu mọi dependency phải là interface. Tiêm một lớp cụ thể là hợp lý khi lớp đó là collaborator ổn định và không cần thay thế độc lập:

~~~java
@Service
final class OrderNumberGenerator {
    String next() {
        // Tạo số đơn theo quy tắc nội bộ.
        return "ORD-" + UUID.randomUUID();
    }
}

@Service
final class CreateOrderService {
    private final OrderNumberGenerator numbers;

    CreateOrderService(OrderNumberGenerator numbers) {
        this.numbers = numbers;
    }
}
~~~

Nếu `OrderNumberGenerator` là một dịch vụ nội bộ có một cách thực hiện ổn định, interface riêng có thể không cần thiết.

Các trường hợp nên cân nhắc kiểu cụ thể:

- Thành phần thuộc cùng module và không phải cổng tích hợp.
- Hành vi ổn định, không có biến thể triển khai hợp lý.
- API của lớp nhỏ, rõ và được kiểm soát bằng phạm vi package/module.
- Test có thể dùng lớp thật mà không cần phụ thuộc hạ tầng.
- Không có yêu cầu plugin hoặc thay thế implementation.

Cũng cần chú ý rằng Spring AOP có thể dùng proxy để áp dụng transaction, security hoặc các interceptor khác. Cách tạo proxy và kiểu được tiêm phụ thuộc cấu hình proxy. Với class-based proxy, một số giới hạn của lớp `final` hoặc phương thức `final` có thể ảnh hưởng khả năng proxy; với interface-based proxy, consumer thường làm việc qua interface. Hãy chọn kiểu và cấu hình phù hợp với cơ chế AOP thực sự được sử dụng trong ứng dụng.

Không nên tạo interface chỉ để né một giới hạn proxy mà chưa hiểu cấu hình. Hãy xác định ranh giới nghiệp vụ trước, sau đó chọn proxy mechanism và kiểu dependency phù hợp.

## 13. Interface và test: fake khi cần, không mock mọi thứ

Interface giúp thay thế collaborator ở ranh giới. Ví dụ, use case cần kiểm tra hành vi khi thanh toán được chấp thuận:

~~~java
final class FakePaymentPort implements PaymentPort {
    private PaymentResult nextResult;

    void returnNext(PaymentResult result) {
        this.nextResult = result;
    }

    @Override
    public PaymentResult charge(ChargeRequest request) {
        return nextResult;
    }
}
~~~

Test có thể tạo use case trực tiếp:

~~~java
@Test
void approvedPaymentCompletesOrder() {
    FakePaymentPort payments = new FakePaymentPort();
    payments.returnNext(
            new PaymentResult.Approved(
                    new PaymentReference("PAY-100")));

    InMemoryOrderRepository orders =
            new InMemoryOrderRepository();

    PlaceOrderService service =
            new PlaceOrderService(orders, payments);

    PlaceOrderResult result = service.place(sampleCommand());

    assertTrue(result.accepted());
}
~~~

Test này xác minh quy tắc của use case mà không gọi nhà cung cấp thật hoặc khởi động Spring context.

Tuy nhiên, không cần mock mọi collaborator. Một value object, formatter thuần hoặc policy đơn giản có thể được dùng thật trong test. Dùng fake hoặc mock khi cần cô lập ranh giới có side effect, thời gian, mạng, lưu trữ hoặc hành vi khó tái tạo.

Nếu một lớp cụ thể rất khó kiểm thử vì nó tự tạo HTTP client, đọc static global hoặc mở database bên trong, vấn đề nằm ở phụ thuộc bị ẩn. Hãy đưa phụ thuộc bên ngoài qua constructor và tạo port ở ranh giới phù hợp thay vì tạo interface cho mọi lớp trong hệ thống.

## 14. Tránh làm lộ framework và implementation qua hợp đồng

Một interface có thể vô tình gắn caller với framework nếu nó trả về kiểu của framework:

~~~java
public interface CustomerLookup {
    ResponseEntity<CustomerEntity> find(String id);
}
~~~

Hợp đồng này làm lộ HTTP response và entity lưu trữ. Use case hoặc module khác phải biết cách xử lý chi tiết web và persistence.

Một hợp đồng nội bộ rõ hơn:

~~~java
public interface CustomerReader {
    Optional<CustomerProfile> findProfile(CustomerId id);
}
~~~

Controller chuyển kết quả sang HTTP response; adapter persistence chuyển record database sang `CustomerProfile`. Domain/application không cần biết `ResponseEntity`, JPA entity hoặc tên bảng.

Tương tự, tránh khai báo interface có phương thức nhận `HttpServletRequest`, `JdbcTemplate` hoặc DTO SDK nếu consumer nội bộ không cần các kiểu đó. Các kiểu framework nên nằm tại adapter hoặc cấu hình tích hợp.

## 15. Thay đổi hợp đồng mà không phá consumer

Một interface được dùng bởi nhiều module là một hợp đồng công khai. Thêm, đổi hoặc xóa phương thức có thể ảnh hưởng consumer.

Các nguyên tắc hữu ích:

- Giữ hợp đồng nhỏ, chỉ công khai thao tác cần thiết.
- Ưu tiên thêm khả năng theo hướng tương thích nếu semantics cho phép.
- Không thêm default method chỉ để né việc đánh giá hành vi của implementation cũ.
- Khi thay đổi không tương thích, tạo phiên bản hoặc lộ trình chuyển đổi có kiểm soát.
- Không thay đổi ý nghĩa của tham số hoặc kết quả mà không cập nhật hợp đồng và test.
- Kiểm thử các implementation quan trọng bằng contract test dùng chung.

Ví dụ, nếu `PaymentPort` đổi kết quả từ boolean sang `PaymentResult`, thay đổi này giúp phân biệt từ chối và kết quả chưa xác định nhưng cần cập nhật tất cả implementation và consumer. Có thể cung cấp adapter chuyển tiếp trong một giai đoạn nếu API đã được nhiều module sử dụng.

Đừng giữ một interface quá rộng chỉ để tránh sửa consumer. Một hợp đồng cũ có thể cần được thu hẹp hoặc thay thế nếu nó đang ràng buộc các module vào những thao tác không còn phù hợp.

## 16. Những sai lầm thường gặp

- **Tạo interface cho mọi class:** tăng số lượng kiểu mà không tạo ranh giới có ý nghĩa.
- **Dùng class cụ thể cho mọi dependency:** phần lõi có thể phụ thuộc vào SDK, database hoặc implementation thay đổi thường xuyên.
- **Đặt interface cạnh adapter chỉ vì tiện:** hướng phụ thuộc có thể khiến phần lõi phải import tầng hạ tầng.
- **Interface sao chép toàn bộ SDK:** abstraction bị chi phối bởi API của nhà cung cấp.
- **Một interface quá rộng:** consumer phụ thuộc vào phương thức không sử dụng.
- **Dùng interface chỉ để mock:** test có thể trở nên mong manh và không kiểm tra hành vi thật.
- **Public mọi kiểu:** phạm vi API rộng khiến thay đổi nội bộ khó hơn.
- **Để DTO hoặc entity framework đi qua ranh giới:** caller phụ thuộc vào schema và công nghệ lưu trữ.
- **Dùng `@Primary` để che mơ hồ:** lựa chọn implementation không còn được thể hiện rõ.
- **Inject `ApplicationContext` để tự tìm bean:** dependency bị ẩn và logic gắn với Spring.
- **Giả định interface bảo đảm thay thế được:** hai implementation vẫn có thể khác semantics, lỗi hoặc cam kết nhất quán.
- **Bỏ qua proxy của Spring:** kiểu `final`, scope hoặc cơ chế AOP có thể không tương thích với cách proxy được cấu hình.

## 17. Quy trình chọn và thiết kế kiểu hợp đồng

Khi thiết kế một dependency mới hoặc refactor một module, hãy thực hiện:

1. **Xác định consumer:** thành phần nào cần khả năng này và trong phạm vi nào?
2. **Xác định quyết định có thể thay đổi:** implementation có thể đổi theo nhà cung cấp, môi trường, test hoặc module không?
3. **Mô tả hành vi cần thiết:** xác định đầu vào, kết quả, lỗi, side effect, idempotency và semantics.
4. **Chọn abstraction:** dùng interface cho ranh giới thay thế hoặc hợp đồng công khai; dùng kiểu cụ thể cho collaborator ổn định và nội bộ.
5. **Đặt kiểu đúng phạm vi:** package-private cho nội bộ package; public/export chỉ khi consumer bên ngoài cần.
6. **Thiết kế interface nhỏ:** chỉ gồm các thao tác consumer cần, không sao chép API implementation.
7. **Giữ kiểu dữ liệu rõ:** dùng record/value object cho dữ liệu; sealed interface khi có tập kết quả hữu hạn.
8. **Tiêm dependency qua constructor:** để Composition Root hoặc Spring chọn implementation.
9. **Kiểm thử theo ranh giới:** dùng fake cho port bên ngoài, dùng lớp thật cho logic ổn định và contract test cho nhiều implementation.
10. **Rà soát khả năng thay thế:** xác minh implementation tuân thủ cùng semantics, lỗi và cam kết quan sát được.

## 18. Checklist

- [ ] Có lý do rõ ràng cho mỗi interface: ranh giới, biến thể, thay thế hoặc hợp đồng giữa module.
- [ ] Kiểu cụ thể được dùng khi thành phần ổn định và thuộc phạm vi sở hữu phù hợp.
- [ ] Interface mô tả nhu cầu của consumer thay vì sao chép API của implementation.
- [ ] Hợp đồng định nghĩa hành vi, kết quả, lỗi và side effect cần thiết.
- [ ] Các interface không quá rộng và không buộc consumer phụ thuộc phương thức không dùng.
- [ ] Kiểu dữ liệu công khai không làm lộ entity, SDK hoặc framework không cần thiết.
- [ ] Phạm vi `public`, package-private và module export được chọn có chủ đích.
- [ ] Spring tiêm dependency qua constructor và lựa chọn bean rõ khi có nhiều implementation.
- [ ] Logic nghiệp vụ không tự truy cập container hoặc service locator.
- [ ] Test dùng fake tại ranh giới và dùng implementation thật cho collaborator ổn định.
- [ ] Các implementation có contract test khi cần bảo đảm khả năng thay thế.
- [ ] Thay đổi hợp đồng có lộ trình tương thích và kiểm thử consumer phù hợp.

Biểu diễn hợp đồng bằng interface hoặc kiểu cụ thể có phạm vi phù hợp giúp kiểm soát nơi các thành phần được phép phụ thuộc vào nhau. Interface hữu ích ở ranh giới có biến thể, tích hợp hoặc consumer độc lập; kiểu cụ thể phù hợp với giá trị và collaborator ổn định trong phạm vi sở hữu. Khi hợp đồng thể hiện đúng nhu cầu, được đặt đúng module và được tiêm tại Composition Root, Java và Spring có thể hỗ trợ thay implementation mà không biến toàn bộ codebase thành một mạng lưới interface không cần thiết.

