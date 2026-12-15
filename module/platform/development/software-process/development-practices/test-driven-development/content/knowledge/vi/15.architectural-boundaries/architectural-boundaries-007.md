# Tránh tạo quá nhiều interface hoặc lớp gián tiếp chỉ vì đang viết kiểm thử

Test-Driven Development (TDD) cần mã dễ kiểm tra, nhưng điều đó không có nghĩa mọi lớp đều phải có interface riêng, mọi lời gọi đều phải đi qua một factory hoặc mọi phụ thuộc đều phải được mock. Nếu thêm abstraction chỉ để test có thể thay một object bằng mock, thiết kế có thể trở nên nhiều tầng, khó lần theo và khó hiểu hơn so với yêu cầu nghiệp vụ.

Một abstraction có giá trị khi nó thể hiện một ranh giới hoặc khái niệm có ý nghĩa: một hệ thống bên ngoài, một khả năng cần nhiều implementation, một chính sách có thể thay đổi độc lập hoặc một hợp đồng mà nhiều caller cùng sử dụng. Nếu một lớp chỉ có một implementation ổn định, không có tác động phụ và dễ khởi tạo, test trực tiếp lớp đó thường đơn giản hơn.

Mục tiêu là thiết kế để hành vi có thể kiểm tra qua giao diện công khai, đồng thời giữ cấu trúc vừa đủ. Testability là một tín hiệu giúp nhận ra ranh giới chưa rõ, không phải lý do tự động tạo interface cho từng class.

## 1. Vì sao không nên tạo interface cho mọi lớp?

Xét một phép tính thuần tính tổng tiền:

```java
final class OrderPricing {
    BigDecimal subtotal(List<OrderLine> lines) {
        return lines.stream()
            .map(line -> line.unitPrice()
                .multiply(BigDecimal.valueOf(line.quantity())))
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }
}
```

`OrderPricing` không truy cập mạng, cơ sở dữ liệu, đồng hồ hay trạng thái toàn cục. Với cùng dữ liệu đầu vào, phương thức trả cùng kết quả. Ta có thể tạo object thật trong unit test và xác nhận kết quả trực tiếp.

Nếu chỉ để mock phép tính này mà tạo thêm:

```java
interface OrderPricingPort {
    BigDecimal subtotal(List<OrderLine> lines);
}

final class DefaultOrderPricing implements OrderPricingPort {
    // Cùng một phép tính, không có implementation thứ hai.
}
```

thì test phải hiểu thêm một interface, một lớp triển khai và cơ chế inject, dù chưa có ranh giới thực sự cần thay thế. Một mock `OrderPricingPort` cũng có thể làm test của caller chỉ xác nhận kết quả do mock dựng sẵn, trong khi quy tắc tính giá thật không được chạy.

Interface không xấu. Vấn đề là abstraction không mang thêm ý nghĩa hoặc khả năng cần thiết. Mỗi tầng gián tiếp đều có chi phí: thêm tên phải học, thêm nơi cần điều hướng khi đọc code, thêm cấu hình và thêm điểm có thể sai khi wiring.

## 2. Kiểm thử trực tiếp lớp cụ thể khi nó đơn giản và ổn định

Với logic thuần hoặc collaborator nhỏ, hãy ưu tiên khởi tạo implementation thật. Ví dụ:

```java
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderPricingTest {

    private final OrderPricing pricing = new OrderPricing();

    @Test
    void calculatesSubtotalFromAllLines() {
        List<OrderLine> lines = List.of(
            new OrderLine("BOOK", 2, new BigDecimal("100.00")),
            new OrderLine("PEN", 3, new BigDecimal("10.00"))
        );

        BigDecimal subtotal = pricing.subtotal(lines);

        assertEquals(0, new BigDecimal("230.00").compareTo(subtotal));
    }
}
```

Test này thực thi phép tính thật và xác nhận kết quả nghiệp vụ. Không cần mock `OrderPricing`, không cần `IOrderPricing`, cũng không cần factory để tạo một implementation duy nhất.

Nếu một lớp cụ thể dễ khởi tạo, không có tác dụng phụ và có hợp đồng rõ, việc dùng nó trực tiếp trong test thường làm test có giá trị hơn. Test chạy qua code thật của collaborator và có thể phát hiện lỗi ở chính collaborator đó.

## 3. Phân biệt phụ thuộc cần thay thế với logic có thể dùng thật

Không phải mọi phụ thuộc đều giống nhau. Hãy xem xét đặc tính của từng cộng tác viên:

| Loại phụ thuộc | Cách kiểm thử thường phù hợp | Có cần interface riêng không? |
|---|---|---|
| Hàm tính toán thuần, ổn định | Dùng implementation thật | Thường không |
| Value object hoặc kiểu dữ liệu | Tạo object thật | Không |
| Helper nhỏ, không I/O | Dùng implementation thật | Thường không |
| Database, file system hoặc dịch vụ mạng | Fake, stub hoặc adapter test | Thường có một ranh giới thay thế có ý nghĩa |
| Đồng hồ hệ thống | Dùng `Clock` có sẵn hoặc truyền thời điểm vào | Không cần tự tạo interface đồng hồ nếu `Clock` đáp ứng đủ |
| Nguồn ID hoặc số ngẫu nhiên | Truyền nguồn có thể điều khiển | Chỉ tạo abstraction riêng nếu hợp đồng của nguồn có ý nghĩa hoặc cần nhiều cách triển khai |
| Chính sách nghiệp vụ có nhiều biến thể thực tế | Dùng interface/strategy hoặc kiểu dữ liệu biểu diễn chính sách | Có thể cần |

Một câu hỏi hữu ích là: “Nếu không có test, abstraction này có còn giúp mô hình hóa ranh giới hoặc thay đổi thực tế không?” Nếu câu trả lời là không, hãy cân nhắc dùng lớp cụ thể trước. Nếu phụ thuộc tương tác với hệ thống ngoài hoặc có nhiều cách triển khai được lựa chọn thực tế, abstraction thường có lý do rõ ràng.

## 4. Khi interface thể hiện một ranh giới thật

Một cổng thanh toán là ví dụ hợp lý cho interface. Use case không nên phụ thuộc vào thư viện HTTP cụ thể hoặc SDK của nhà cung cấp. Nó cần một hợp đồng nghiệp vụ như “thực hiện thanh toán” và nhận kết quả được định nghĩa rõ.

```java
interface PaymentGateway {
    PaymentResult charge(PaymentRequest request);
}

record PaymentRequest(String customerId, long amountVnd, String requestKey) {}

sealed interface PaymentResult {
    record Approved(String transactionId) implements PaymentResult {}
    record Declined(String reasonCode) implements PaymentResult {}
}
```

Ứng dụng có thể có `StripePaymentGateway`, `BankPaymentGateway` hoặc một fake cho test. Các implementation khác nhau vì chúng kết nối tới nhà cung cấp khác nhau, nhưng caller sử dụng cùng hợp đồng. Đây là abstraction có ý nghĩa độc lập với việc test.

Unit test của use case có thể truyền một stub hoặc fake:

```java
final class StubPaymentGateway implements PaymentGateway {
    private final PaymentResult result;

    StubPaymentGateway(PaymentResult result) {
        this.result = result;
    }

    @Override
    public PaymentResult charge(PaymentRequest request) {
        return result;
    }
}
```

Test kiểm tra cách use case xử lý thanh toán được chấp nhận hoặc từ chối. Integration/contract test riêng xác nhận adapter thật gửi request và diễn giải response theo hợp đồng của nhà cung cấp.

Trong trường hợp này, interface giúp cô lập tác động phụ, bảo vệ ranh giới giữa miền nghiệp vụ và hạ tầng, đồng thời cho phép thay thế implementation. Test double chỉ là một trong những lợi ích của thiết kế đó.

## 5. Không nhầm Dependency Inversion với interface cho mọi class

Dependency Inversion Principle khuyến khích các chính sách cấp cao không phụ thuộc trực tiếp vào chi tiết cấp thấp; cả hai nên phụ thuộc vào abstraction phù hợp. Nguyên tắc này không yêu cầu tạo interface cho mọi class hoặc mọi phương thức.

Hãy đặt abstraction tại ranh giới nơi có sự phụ thuộc cần đảo chiều. Ví dụ, use case đặt hàng phụ thuộc vào `OrderRepository` để lưu đơn và `PaymentGateway` để thanh toán. Phép tính `OrderPricing` có thể vẫn là một class cụ thể vì nó là logic miền ổn định và không kéo theo chi tiết hạ tầng.

```java
interface OrderRepository {
    void save(Order order);
}

final class PlaceOrderService {
    private final OrderRepository orders;
    private final PaymentGateway payments;
    private final OrderPricing pricing;

    PlaceOrderService(
            OrderRepository orders,
            PaymentGateway payments,
            OrderPricing pricing) {
        this.orders = orders;
        this.payments = payments;
        this.pricing = pricing;
    }

    // Use case gọi logic giá thật và dùng cổng ngoài qua hợp đồng.
}
```

Việc `PlaceOrderService` nhận `OrderPricing` trực tiếp không làm mất khả năng kiểm thử. Có thể kiểm tra `OrderPricing` bằng unit test riêng và kiểm tra use case bằng fake repository cùng stub payment gateway. Chỉ thêm abstraction quanh pricing nếu xuất hiện biến thể hoặc ranh giới thực sự cần thay thế.

## 6. Nếu cần kiểm soát một hàm nhỏ, cân nhắc truyền hàm thay vì tạo interface lớn

Đôi khi test cần điều khiển một quyết định đơn giản như cách lấy tỷ giá, tạo ID hoặc chọn chính sách. Nếu hợp đồng chỉ là một hàm nhỏ, Java có thể dùng functional interface có sẵn như `Function`, `Supplier`, `Predicate` hoặc `Clock`.

Ví dụ, một use case cần tạo mã tham chiếu:

```java
import java.util.function.Supplier;

final class ReferenceService {
    private final Supplier<String> referenceGenerator;

    ReferenceService(Supplier<String> referenceGenerator) {
        this.referenceGenerator = referenceGenerator;
    }

    String createReference() {
        return referenceGenerator.get();
    }
}
```

Test có thể truyền nguồn xác định:

```java
@Test
void usesGeneratedReference() {
    ReferenceService service = new ReferenceService(() -> "REF-001");

    assertEquals("REF-001", service.createReference());
}
```

Đây là lựa chọn phù hợp nếu chỉ cần một hàm và không có ngữ nghĩa bổ sung. Nếu nguồn ID cần thông tin, cấu hình, nhiều phương thức hoặc có hợp đồng miền riêng, một interface có tên như `OrderIdGenerator` có thể dễ hiểu hơn `Supplier<String>`. Chọn kiểu diễn đạt rõ nhất cho người đọc, không chọn chỉ vì ít dòng code.

## 7. Dùng `Clock` thay vì tự tạo interface thời gian

Java đã có `java.time.Clock`, hỗ trợ inject thời gian và cố định thời điểm trong test. Không cần tạo `TimeProvider`, `SystemTime` và `FakeTimeProvider` chỉ để thay `Instant.now()` nếu `Clock` đã đáp ứng nhu cầu.

```java
import java.time.Clock;
import java.time.Instant;

final class CouponService {
    private final Clock clock;

    CouponService(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(Instant expiresAt) {
        return !Instant.now(clock).isBefore(expiresAt);
    }
}
```

Test:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

@Test
void marksCouponExpiredAtExpirationInstant() {
    Clock clock = Clock.fixed(
        Instant.parse("2026-08-01T00:00:00Z"),
        ZoneOffset.UTC
    );
    CouponService service = new CouponService(clock);

    boolean expired = service.isExpired(
        Instant.parse("2026-08-01T00:00:00Z")
    );

    assertTrue(expired);
}
```

Thời điểm được cố định nên test lặp lại được. Nếu logic chỉ cần so sánh hai `Instant`, cách đơn giản hơn nữa là truyền `now` vào hàm thuần và không cần inject `Clock` vào lớp đó. Hãy chọn ranh giới nhỏ nhất phù hợp.

## 8. Đừng mock value object hoặc dữ liệu đơn giản

Mock phù hợp để thay thế cộng tác viên có hành vi hoặc tương tác cần kiểm soát. Nó thường không phù hợp với value object như `Money`, `Address`, `OrderLine` hoặc `DateRange`.

Thay vì:

```java
Money amount = mock(Money.class);
when(amount.amount()).thenReturn(new BigDecimal("100.00"));
```

hãy tạo giá trị thật:

```java
Money amount = new Money(new BigDecimal("100.00"), Currency.getInstance("USD"));
```

Object thật giữ được quy tắc `equals`, bất biến và cách biểu diễn mà production sử dụng. Mock value object có thể khiến test chấp nhận trạng thái không thể tồn tại trong ứng dụng thật.

Tương tự, không cần interface cho record chỉ để có thể thay thế nó trong test. Nếu cần một giá trị khác, tạo một record khác với dữ liệu tương ứng.

## 9. Nếu việc test đòi hỏi quá nhiều mock, xem lại trách nhiệm của lớp

Một lớp cần tám mock để kiểm tra một phương thức có thể đang điều phối quá nhiều trách nhiệm hoặc phụ thuộc quá sâu vào các thành phần khác. Tạo thêm tám interface không giải quyết nguyên nhân; nó chỉ làm các phụ thuộc dễ thay thế hơn về mặt kỹ thuật.

Hãy tự hỏi:

- Lớp có đang tính toán, truy vấn, lưu trữ, gửi thông báo và quyết định chính sách trong cùng một phương thức không?
- Có thể tách quy tắc thuần ra thành một collaborator nhỏ và dùng thật trong test không?
- Các phụ thuộc có thuộc những ranh giới khác nhau, hay chỉ là helper nội bộ?
- Caller có đang phải biết quá nhiều về thứ tự gọi các thành phần không?
- Có thể kiểm tra kết quả công khai thay vì xác minh mọi lời gọi mock không?
- Có test nào đang kiểm tra cấu trúc triển khai thay vì hành vi không?

Nếu một lớp có nhiều lý do thay đổi, hãy xem xét tách trách nhiệm theo khái niệm nghiệp vụ. Nếu test cần mock sâu nhiều object lồng nhau, có thể API của lớp đang buộc caller biết quá nhiều chi tiết. Tập trung cải thiện mô hình và ranh giới trước khi thêm abstraction.

## 10. Ví dụ: giảm interface không cần thiết trong dịch vụ đặt hàng

Giả sử thiết kế ban đầu có một interface cho mỗi thành phần:

```java
interface OrderPricing { BigDecimal subtotal(List<OrderLine> lines); }
interface OrderValidator { void validate(Order order); }
interface OrderMapper { OrderDto toDto(Order order); }
interface OrderIdFormatter { String format(String rawId); }
interface OrderRepository { void save(Order order); }
interface PaymentGateway { PaymentResult charge(PaymentRequest request); }
```

Các interface không có ý nghĩa ngang nhau. Repository và payment gateway là ranh giới với hạ tầng. Pricing, validator, mapper và formatter có thể chỉ là logic nội bộ với một implementation ổn định.

Một thiết kế gọn hơn có thể là:

```java
final class OrderPricing {
    BigDecimal subtotal(List<OrderLine> lines) {
        // Tính toán thuần.
        return lines.stream()
            .map(line -> line.unitPrice()
                .multiply(BigDecimal.valueOf(line.quantity())))
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }
}

final class OrderValidator {
    void validate(Order order) {
        if (order.lines().isEmpty()) {
            throw new IllegalArgumentException("order must contain lines");
        }
    }
}

interface OrderRepository {
    void save(Order order);
}

interface PaymentGateway {
    PaymentResult charge(PaymentRequest request);
}
```

`OrderPricing` và `OrderValidator` có thể được tạo trực tiếp trong test hoặc inject như class cụ thể nếu cần cấu hình vòng đời. Repository và gateway tiếp tục dùng abstraction vì chúng che giấu chi tiết hạ tầng và có implementation thay thế thực tế.

Không cần giữ đúng số interface trong ví dụ này cho mọi dự án. Nếu mapper được chia sẻ qua nhiều module hoặc có nhiều định dạng đầu ra, abstraction có thể có lý do. Quyết định nên dựa trên vai trò và khả năng thay đổi của thành phần.

## 11. Kiểm tra hành vi qua API công khai thay vì mock private collaborator

Test nên kiểm tra điều caller quan sát được. Nếu một phương thức public dùng ba helper private, không cần tạo interface cho từng helper để test riêng. Hãy viết test qua phương thức public và kiểm tra kết quả, trạng thái hoặc tác động thuộc hợp đồng.

Ví dụ:

```java
@Test
void calculatesTotalAfterDiscount() {
    OrderService service = new OrderService(
        new OrderPricing(),
        new DiscountPolicy()
    );
    Order order = anOrderWithSubtotal("500000");

    BigDecimal total = service.totalAfterDiscount(order);

    assertEquals(0,
        new BigDecimal("450000.00").compareTo(total));
}
```

`OrderPricing` và `DiscountPolicy` là logic thật, có thể được kiểm tra riêng bằng unit test. Test của `OrderService` xác nhận hành vi public kết hợp chúng. Nếu sau này một chính sách có nhiều implementation hoặc cần cấu hình theo tenant, có thể đưa abstraction vào khi có nhu cầu thực tế.

## 12. Khi nào nên thêm abstraction sau này?

Không tạo abstraction sớm chỉ vì một khả năng tương lai có thể xuất hiện. Nhưng cũng không cần né tránh abstraction khi yêu cầu đã cho thấy một ranh giới thực sự.

Các tín hiệu đáng cân nhắc:

- Có từ hai implementation thực tế được lựa chọn theo môi trường hoặc cấu hình.
- Một thành phần phụ thuộc vào SDK hoặc giao thức bên ngoài cần được cô lập.
- Nhiều caller cần cùng một hợp đồng ổn định.
- Một chính sách nghiệp vụ có các biến thể độc lập và cần thay thế.
- Cần ngăn phụ thuộc cấp cao kéo theo chi tiết hạ tầng.
- Việc thay đổi một implementation không nên buộc caller thay đổi.

Khi abstraction được thêm, hãy viết test cho hợp đồng và cho từng implementation quan trọng. Nếu có nhiều implementation cùng tuân thủ một interface, contract test chung có thể giúp phát hiện khác biệt hành vi.

Không cần có hai implementation ngay tại thời điểm tạo abstraction. Một port cho hệ thống ngoài vẫn có thể hợp lý vì nó cô lập ranh giới và cho phép test double. Ngược lại, một interface cho helper nội bộ không tự nhiên trở nên có ích chỉ vì Mockito có thể mock nó.

## 13. Tránh indirection chỉ để điều khiển test

Một số cấu trúc có thể được thêm chỉ để test điều khiển được nội bộ:

- Factory trả về một implementation duy nhất và không có quy tắc tạo object đáng kể.
- Interface có một implementation chỉ để mock một phép tính thuần.
- Wrapper chuyển tiếp một lời gọi mà không thêm chính sách, xác thực hoặc chuyển đổi.
- Service locator để test thay implementation toàn cục.
- Setter chỉ dùng để thay dependency sau khi object đã được tạo.
- Hook hoặc callback nội bộ chỉ tồn tại để test có thể chen vào một bước private.

Những cách này có thể làm vòng đời object và luồng điều khiển khó hiểu hơn. Ưu tiên constructor injection cho phụ thuộc thực sự cần thay thế; dùng object thật cho logic thuần; dùng fixture và test data builder cho dữ liệu; dùng test double tại ranh giới có tác dụng phụ.

Nếu một factory có logic lựa chọn theo cấu hình hoặc bảo đảm invariant khi tạo object, nó có thể là abstraction hữu ích. Nếu chỉ gọi `new DefaultThing()` rồi trả về, hãy cân nhắc liệu factory có thêm giá trị nào ngoài một lớp chuyển tiếp.

## 14. Đừng dùng coverage để biện minh cho interface proliferation

Mục tiêu của test không phải làm mọi class có thể mock hoặc đạt một tỷ lệ coverage bằng mọi giá. Coverage cho biết mã nào đã được thực thi, không cho biết thiết kế có cần interface hay test có kiểm tra đúng hành vi hay không.

Một class cụ thể có thể được test trực tiếp và có coverage tốt. Một interface có thể có nhiều test mock nhưng implementation thật không được chạy. Vì vậy, khi đánh giá chất lượng kiểm thử, hãy xem:

- Test có assertion đủ cụ thể không?
- Test có chạy implementation thật ở nơi cần thiết không?
- Các lỗi quan trọng và giá trị biên có được phát hiện không?
- Test có ổn định và dễ chẩn đoán không?
- Cấu trúc có thể refactor mà không làm nhiều test vô nghĩa bị vỡ không?

Nếu test chỉ cấu hình mock rồi xác nhận mock trả về đúng dữ liệu đã cấu hình, nó có thể tăng coverage của caller mà không xác nhận collaborator thật. Cần đặt test double ở ranh giới phù hợp và kiểm tra implementation riêng.

## 15. Quy trình quyết định có cần interface hay không

Khi một test khó viết vì phụ thuộc, hãy đi theo trình tự:

1. **Xác định hành vi cần kiểm tra:** test đang xác nhận kết quả, trạng thái, lỗi hay một tương tác bên ngoài?
2. **Phân loại phụ thuộc:** logic thuần, value object, helper nội bộ, thời gian, nguồn ngẫu nhiên hay hệ thống ngoài?
3. **Thử dùng implementation thật:** nếu object dễ tạo và không có tác dụng phụ, viết test trực tiếp trước.
4. **Cô lập tác động phụ:** dùng interface hiện có, `Clock`, functional interface, fake hoặc stub phù hợp.
5. **Kiểm tra ranh giới:** abstraction có diễn đạt một hợp đồng mà caller cần hay chỉ giúp mock một phương thức?
6. **Xem lại trách nhiệm:** nếu cần quá nhiều mock, kiểm tra lớp có đang làm quá nhiều việc hoặc phụ thuộc quá sâu không.
7. **Chỉ thêm abstraction khi có lý do:** ghi rõ khả năng thay thế, chính sách hoặc ranh giới mà nó đại diện.
8. **Kiểm tra cả hai phía:** test caller qua hợp đồng và test implementation thật ở tầng phù hợp.

```mermaid
flowchart TD
    A[Test khó vì phụ thuộc] --> B[Phân loại phụ thuộc]
    B --> C{Logic thuần hoặc value object?}
    C -->|Có| D[Dùng implementation thật]
    C -->|Không| E{Tác động phụ hoặc ranh giới ngoài?}
    E -->|Có| F[Dùng port hoặc abstraction có ý nghĩa]
    E -->|Không| G{Chỉ cần điều khiển một hàm nhỏ?}
    G -->|Có| H[Cân nhắc Clock, Function hoặc Supplier]
    G -->|Không| I[Xem lại trách nhiệm và thiết kế]
    D --> J[Viết test qua hợp đồng công khai]
    F --> J
    H --> J
    I --> J
    J --> K[Chạy test và đánh giá khả năng bảo trì]
```

## 16. Những dấu hiệu thiết kế đã có quá nhiều lớp gián tiếp

Hãy xem xét đơn giản hóa khi:

- Một lời gọi nghiệp vụ phải đi qua nhiều interface và lớp chỉ chuyển tiếp.
- Hầu hết interface chỉ có một implementation và không đại diện ranh giới hạ tầng hoặc chính sách.
- Test cần mock một object rồi mock tiếp các object do nó trả về.
- Thay đổi một tên phương thức nội bộ làm vỡ nhiều test dù kết quả không đổi.
- Người mới khó tìm implementation thực tế vì có nhiều factory hoặc provider không cần thiết.
- Cấu hình dependency injection dài hơn logic nghiệp vụ mà nó kết nối.
- Một phép tính đơn giản phải khởi tạo cả một object graph chỉ để test.

Không nên xóa abstraction chỉ dựa vào số lượng implementation. Một interface có một implementation vẫn có thể là port cần thiết cho database hoặc dịch vụ ngoài. Hãy xem ý nghĩa của ranh giới, hướng phụ thuộc và cách thay đổi xảy ra trong thực tế.

## 17. Checklist review ranh giới kiến trúc trong TDD

Trước khi thêm interface hoặc lớp gián tiếp, hãy tự hỏi:

- [ ] Thành phần này đại diện một khái niệm hoặc hợp đồng có ý nghĩa không?
- [ ] Có phụ thuộc hạ tầng, tác dụng phụ hoặc nhiều cách triển khai thực tế cần thay thế không?
- [ ] Tôi có thể dùng implementation thật trong test một cách đơn giản không?
- [ ] Interface mới có giúp đảo chiều phụ thuộc hoặc bảo vệ ranh giới không?
- [ ] Lớp mới có thêm hành vi, chính sách hoặc chuyển đổi, hay chỉ chuyển tiếp lời gọi?
- [ ] Có thể dùng `Clock`, `Function`, `Supplier` hoặc một kiểu có sẵn thay cho abstraction tự tạo không?
- [ ] Nhiều mock có đang chỉ ra rằng lớp đang gánh quá nhiều trách nhiệm không?
- [ ] Test có kiểm tra hành vi công khai thay vì private method hoặc cấu trúc nội bộ không?
- [ ] Implementation thật có test riêng ở tầng phù hợp không?
- [ ] Nếu bỏ abstraction, việc đọc, thay đổi và kiểm thử có đơn giản hơn mà không mất ranh giới cần thiết không?

TDD cần một thiết kế có thể kiểm tra, nhưng không cần một interface cho mỗi class. Dùng object thật cho logic thuần và value object; cô lập hệ thống ngoài tại ranh giới có ý nghĩa; truyền các phụ thuộc đơn giản bằng kiểu có sẵn khi phù hợp; và xem lại trách nhiệm khi một test cần quá nhiều mock. Abstraction nên giúp mô hình hóa cách hệ thống thay đổi và giao tiếp, không chỉ làm cho một test dễ cấu hình hơn. Khi giữ được nguyên tắc đó, code vừa dễ kiểm thử vừa ít tầng gián tiếp, dễ đọc và dễ refactor.
