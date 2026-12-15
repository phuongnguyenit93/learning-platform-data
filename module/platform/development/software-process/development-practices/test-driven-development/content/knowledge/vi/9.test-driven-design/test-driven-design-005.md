# Tách phần tính toán thuần khỏi thao tác có tác dụng phụ

Trong Test-Driven Development (TDD), việc tách phần tính toán thuần khỏi thao tác có tác dụng phụ giúp test nhanh, ổn định và dễ hiểu. Phần tính toán thuần nhận dữ liệu đầu vào, áp dụng quy tắc rồi trả kết quả mà không đọc hoặc ghi trạng thái bên ngoài. Thao tác có tác dụng phụ là những hành động tương tác với thế giới bên ngoài như truy vấn cơ sở dữ liệu, gọi mạng, ghi tệp, gửi thông báo, đọc đồng hồ hệ thống hoặc tạo số ngẫu nhiên.

Khi hai loại trách nhiệm bị trộn trong cùng một phương thức, một test cho quy tắc nhỏ có thể phải khởi động cơ sở dữ liệu, cấu hình dịch vụ mạng hoặc kiểm soát thời gian. Khi tách chúng, ta có thể kiểm tra logic bằng dữ liệu trực tiếp và dùng test double để kiểm soát các ranh giới bên ngoài. Cấu trúc này thường được gọi là **Functional Core, Imperative Shell**: lõi xử lý quy tắc thuần, lớp vỏ điều phối các tác động phụ.

Mục tiêu không phải loại bỏ mọi tác động phụ khỏi ứng dụng. Phần mềm thực tế cần đọc và ghi dữ liệu, giao tiếp với người dùng và các hệ thống khác. Mục tiêu là gom các tác động đó vào những ranh giới rõ ràng để quy tắc nghiệp vụ có thể được kiểm tra độc lập.

## 1. Phân biệt tính toán thuần và tác dụng phụ

Một hàm thuần có hai đặc điểm chính:

- Với cùng đầu vào, hàm luôn trả cùng kết quả.
- Việc gọi hàm không làm thay đổi trạng thái bên ngoài và không tạo tác động quan sát được bên ngoài giá trị trả về.

Ví dụ, tính tổng tiền từ danh sách dòng hàng là một phép tính thuần nếu dữ liệu đầu vào không bị thay đổi:

```java
import java.math.BigDecimal;
import java.util.List;

record OrderLine(String sku, int quantity, BigDecimal unitPrice) {}

final class OrderPricing {
    BigDecimal subtotal(List<OrderLine> lines) {
        return lines.stream()
            .map(line -> line.unitPrice()
                .multiply(BigDecimal.valueOf(line.quantity())))
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }
}
```

Với cùng một danh sách dòng hàng, `subtotal` trả cùng tổng tiền. Phương thức không truy cập repository, không đọc đồng hồ và không sửa danh sách. Ta có thể gọi nó nhiều lần trong test mà không cần dọn dẹp trạng thái.

Ngược lại, các hành động sau có tác dụng phụ hoặc phụ thuộc vào trạng thái bên ngoài:

| Hành động | Vì sao không thuần? | Cách kiểm soát khi test |
|---|---|---|
| Đọc đơn hàng từ cơ sở dữ liệu | Kết quả phụ thuộc dữ liệu lưu trữ và trạng thái môi trường. | Fake repository hoặc integration test với cơ sở dữ liệu thử nghiệm. |
| Ghi đơn hàng | Thay đổi trạng thái lưu trữ. | Fake để kiểm tra trạng thái hoặc mock nếu cần xác minh tương tác thuộc hợp đồng. |
| Gọi cổng thanh toán | Giao tiếp mạng và có thể tạo giao dịch thật. | Stub/mock cổng thanh toán trong unit test; contract/integration test riêng. |
| Đọc `Instant.now()` | Kết quả thay đổi theo thời điểm chạy. | Truyền thời điểm vào hàm hoặc inject `Clock`. |
| Tạo UUID hoặc số ngẫu nhiên | Kết quả thay đổi giữa các lần gọi. | Tạo ID bên ngoài phần tính toán và truyền vào. |
| Ghi log hoặc gửi email | Tạo đầu ra bên ngoài lời gọi hàm. | Kiểm tra ở ranh giới khi hành động đó thuộc yêu cầu. |

Một phương thức có thể vừa tính toán vừa thực hiện tác động phụ. Điều đó không nhất thiết sai trong mọi trường hợp, nhưng khiến logic khó kiểm tra độc lập hơn. Khi phần tính toán có nhiều quy tắc hoặc cần được tái sử dụng, hãy cân nhắc tách nó ra.

## 2. Mô hình Functional Core, Imperative Shell

Có thể hình dung luồng xử lý thành hai phần:

```mermaid
flowchart LR
    A[Imperative Shell: nhận yêu cầu] --> B[Đọc dữ liệu và thời gian]
    B --> C[Functional Core: tính toán thuần]
    C --> D[Imperative Shell: gọi dịch vụ ngoài]
    D --> E[Lưu kết quả và phát thông báo]
    E --> F[Trả kết quả cho caller]
```

**Functional Core** chứa các quy tắc có thể mô tả bằng đầu vào và đầu ra: tính giá, áp dụng chiết khấu, xác định điều kiện đủ tiêu chuẩn, chuyển trạng thái theo quy tắc hoặc lập kế hoạch phân bổ. Nó không cần biết dữ liệu đến từ PostgreSQL, REST API hay một file.

**Imperative Shell** nhận yêu cầu, lấy dữ liệu, cung cấp thời điểm hoặc ID, gọi lõi thuần, thực hiện các tác động phụ và chuyển kết quả về cho caller. Phần này thường đóng vai trò điều phối use case và có thể được kiểm tra bằng fake, stub hoặc mock ở các ranh giới.

Không nhất thiết phải tạo một module hoặc framework riêng cho mỗi phần. Đôi khi chỉ cần một lớp dịch vụ điều phối và một lớp tính toán thuần. Ranh giới nên phản ánh trách nhiệm thực tế và giúp test dễ hơn.

## 3. Ví dụ: tách tính báo giá khỏi quy trình thanh toán

Giả sử hệ thống cần tạo báo giá cho đơn hàng. Quy tắc hiện tại là:

- Tổng tiền trước giảm giá bằng tổng số lượng nhân đơn giá của từng dòng.
- Nếu tổng tiền đạt 500.000 đồng, khách hàng được giảm 10%.
- Phí vận chuyển là 30.000 đồng nếu chưa đủ ngưỡng miễn phí; từ 500.000 đồng trở lên thì miễn phí.

Đầu tiên, biểu diễn kết quả tính toán bằng một kiểu bất biến:

```java
import java.math.BigDecimal;

record Quote(
    BigDecimal subtotal,
    BigDecimal discount,
    BigDecimal shippingFee,
    BigDecimal total
) {}
```

Phần tính toán thuần nhận danh sách dòng hàng và trả về báo giá:

```java
import java.math.BigDecimal;
import java.util.List;

final class QuoteCalculator {
    private static final BigDecimal DISCOUNT_THRESHOLD =
        new BigDecimal("500000");
    private static final BigDecimal DISCOUNT_RATE =
        new BigDecimal("0.10");
    private static final BigDecimal STANDARD_SHIPPING =
        new BigDecimal("30000");

    Quote calculate(List<OrderLine> lines) {
        BigDecimal subtotal = lines.stream()
            .map(line -> line.unitPrice()
                .multiply(BigDecimal.valueOf(line.quantity())))
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        BigDecimal discount = subtotal.compareTo(DISCOUNT_THRESHOLD) >= 0
            ? subtotal.multiply(DISCOUNT_RATE)
            : BigDecimal.ZERO;

        BigDecimal shippingFee = subtotal.compareTo(DISCOUNT_THRESHOLD) >= 0
            ? BigDecimal.ZERO
            : STANDARD_SHIPPING;

        BigDecimal total = subtotal.subtract(discount).add(shippingFee);

        return new Quote(subtotal, discount, shippingFee, total);
    }
}
```

Ví dụ này dùng `BigDecimal` để biểu diễn tiền và so sánh bằng `compareTo`. Quy tắc làm tròn chưa được đưa vào vì giả định nghiệp vụ hiện tại không yêu cầu làm tròn phần chiết khấu; trong sản phẩm thực tế, cần quy định scale và rounding mode rõ ràng. Việc xác thực số lượng, giá âm hoặc danh sách rỗng cũng cần được xác định trong hợp đồng đầu vào trước khi thêm.

Để tập trung vào quy tắc giá, đoạn mã giả định `lines` không rỗng, số lượng dương và đơn giá không âm; lớp tiếp nhận yêu cầu chịu trách nhiệm xác thực các điều kiện này trước khi gọi calculator. Nếu sản phẩm cho phép giỏ hàng rỗng hoặc có chính sách riêng về phí vận chuyển, hãy mô tả quy tắc đó bằng test trước khi thay đổi phép tính.

Có thể kiểm tra lõi thuần mà không cần mock:

```java
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;

class QuoteCalculatorTest {

    private final QuoteCalculator calculator = new QuoteCalculator();

    @Test
    void calculatesDiscountAndFreeShippingAtThreshold() {
        List<OrderLine> lines = List.of(
            new OrderLine("BOOK", 2, new BigDecimal("250000"))
        );

        Quote quote = calculator.calculate(lines);

        assertEquals(new BigDecimal("500000"), quote.subtotal());
        assertEquals(new BigDecimal("50000.00"), quote.discount());
        assertEquals(BigDecimal.ZERO, quote.shippingFee());
        assertEquals(new BigDecimal("450000.00"), quote.total());
    }

    @Test
    void chargesShippingAndDoesNotDiscountBelowThreshold() {
        List<OrderLine> lines = List.of(
            new OrderLine("BOOK", 1, new BigDecimal("499999"))
        );

        Quote quote = calculator.calculate(lines);

        assertEquals(BigDecimal.ZERO, quote.discount());
        assertEquals(new BigDecimal("30000"), quote.shippingFee());
        assertEquals(new BigDecimal("529999"), quote.total());
    }
}
```

Các test này chạy trực tiếp trên dữ liệu trong bộ nhớ. Chúng không cần cơ sở dữ liệu, cổng thanh toán, đồng hồ hệ thống hoặc mock. Nếu quy tắc thay đổi, test cho thấy rõ giá trị đầu vào và kết quả mong đợi.

## 4. Đưa tác động phụ ra lớp điều phối

Sau khi có `QuoteCalculator`, lớp điều phối có thể lấy giỏ hàng, tính báo giá, thu tiền và lưu đơn hàng:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;

interface CartRepository {
    Cart findById(String cartId);
}

interface PaymentGateway {
    PaymentReceipt charge(String customerId, long amountVnd, String requestKey);
}

interface OrderRepository {
    void save(PersistedOrder order);
}

record Cart(String id, String customerId, java.util.List<OrderLine> lines) {}
record PaymentReceipt(String reference) {}
record PersistedOrder(
    String id,
    String customerId,
    Quote quote,
    String paymentReference,
    Instant createdAt
) {}
record CheckoutResult(String orderId, String paymentReference, Quote quote) {}
```

Lớp điều phối nhận các phụ thuộc qua constructor:

```java
final class CheckoutService {
    private final CartRepository carts;
    private final PaymentGateway payments;
    private final OrderRepository orders;
    private final QuoteCalculator calculator;
    private final Clock clock;

    CheckoutService(
            CartRepository carts,
            PaymentGateway payments,
            OrderRepository orders,
            QuoteCalculator calculator,
            Clock clock) {
        this.carts = carts;
        this.payments = payments;
        this.orders = orders;
        this.calculator = calculator;
        this.clock = clock;
    }

    CheckoutResult checkout(String cartId, String requestKey) {
        Cart cart = carts.findById(cartId);
        Quote quote = calculator.calculate(cart.lines());

        PaymentReceipt payment = payments.charge(
            cart.customerId(),
            quote.total().longValueExact(),
            requestKey
        );

        String orderId = UUID.randomUUID().toString();
        PersistedOrder order = new PersistedOrder(
            orderId,
            cart.customerId(),
            quote,
            payment.reference(),
            Instant.now(clock)
        );
        orders.save(order);

        return new CheckoutResult(orderId, payment.reference(), quote);
    }
}
```

Đoạn mã minh họa cách điều phối, không phải một quy trình thanh toán hoàn chỉnh cho môi trường sản xuất. Ví dụ giả định tổng tiền có thể chuyển chính xác sang số đồng nguyên và bỏ qua các vấn đề như idempotency, transaction phân tán, hoàn tiền khi lưu thất bại, xác thực giỏ hàng và xử lý lỗi. Một hệ thống thật cần quy định rõ những hành vi đó. Điểm chính ở đây là phép tính báo giá không tự truy cập repository, thanh toán, ID generator hoặc đồng hồ.

`Clock` được inject để lớp điều phối có thể tạo thời gian xác định trong test. Việc đọc `Instant.now(clock)` vẫn là một phụ thuộc vào thời gian, nhưng phụ thuộc này được đưa ra biên và có thể điều khiển. ID ngẫu nhiên cũng được tạo ở lớp điều phối; nếu cần test ID chính xác, có thể inject một `OrderIdGenerator` thay vì gọi UUID trực tiếp.

## 5. Kiểm tra lớp điều phối bằng test double

Phần điều phối có tác dụng phụ nên không thể kiểm tra chỉ bằng phép gọi hàm thuần. Ta cần xác nhận nó lấy đúng dữ liệu, gọi các cổng ngoài với thông tin cần thiết và lưu kết quả phù hợp. Fake và stub giúp thực hiện điều đó mà không gọi hệ thống thật.

Ví dụ dưới đây dùng fake repository, stub cổng thanh toán và đồng hồ cố định:

```java
import org.junit.jupiter.api.Test;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.HashMap;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CheckoutServiceTest {

    @Test
    void calculatesChargesAndPersistsOrder() {
        Cart cart = new Cart(
            "cart-17",
            "customer-8",
            java.util.List.of(
                new OrderLine("BOOK", 1, new java.math.BigDecimal("100000"))
            )
        );
        CartRepository cartRepository = id -> cart;
        PaymentGateway paymentGateway = (customerId, amount, key) -> {
            assertEquals("customer-8", customerId);
            assertEquals(130_000L, amount);
            assertEquals("request-42", key);
            return new PaymentReceipt("payment-91");
        };
        Map<String, PersistedOrder> savedOrders = new HashMap<>();
        OrderRepository orderRepository = order -> savedOrders.put(order.id(), order);
        Clock fixedClock = Clock.fixed(
            Instant.parse("2026-01-15T10:00:00Z"),
            ZoneOffset.UTC
        );

        CheckoutService service = new CheckoutService(
            cartRepository,
            paymentGateway,
            orderRepository,
            new QuoteCalculator(),
            fixedClock
        );

        CheckoutResult result = service.checkout("cart-17", "request-42");

        assertEquals("payment-91", result.paymentReference());
        assertEquals(1, savedOrders.size());
        PersistedOrder saved = savedOrders.values().iterator().next();
        assertEquals("customer-8", saved.customerId());
        assertEquals(Instant.parse("2026-01-15T10:00:00Z"), saved.createdAt());
        assertEquals(new java.math.BigDecimal("130000"), saved.quote().total());
    }
}
```

Test này kiểm tra kết quả điều phối và các tương tác quan trọng ở ranh giới. Fake repository cho phép quan sát dữ liệu đã lưu; stub thanh toán xác nhận thông tin được gửi ra; `Clock.fixed` giúp thời gian không thay đổi theo lúc chạy test. Các helper tính tổng, giảm giá và phí vận chuyển vẫn được kiểm tra riêng trong `QuoteCalculatorTest`.

Trong code thực tế, có thể dùng Mockito để xác minh tương tác như `PaymentGateway` được gọi đúng một lần nếu điều đó thuộc hợp đồng. Không cần mock `QuoteCalculator` chỉ vì nó là một phụ thuộc; nếu đây là logic thuần nhỏ và ổn định, dùng đối tượng thật giúp test gần với luồng thực hơn.

## 6. TDD cho phần tính toán thuần

Phần tính toán thuần thường là nơi TDD mang lại phản hồi nhanh nhất. Ta có thể phát triển từng quy tắc bằng dữ liệu trực tiếp:

1. Chọn một quy tắc như tính tổng dòng hàng.
2. Viết test với một hoặc vài dòng hàng và kết quả cụ thể.
3. Chạy test để xác nhận assertion thất bại đúng vì phép tính chưa được cài đặt.
4. Viết hàm thuần tối thiểu để test xanh.
5. Thêm test cho trường hợp biên như số lượng, ngưỡng chiết khấu hoặc danh sách rỗng khi các trường hợp này thuộc hợp đồng.
6. Refactor tên và cấu trúc trong khi test vẫn xanh.

Vì không có I/O, test có thể chạy hàng nghìn lần với nhiều bộ dữ liệu mà không cần môi trường đặc biệt. Có thể dùng parameterized test để kiểm tra một quy tắc trên nhiều đầu vào:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import java.math.BigDecimal;

import static org.junit.jupiter.api.Assertions.assertEquals;

@ParameterizedTest
@CsvSource({
    "100000, 30000",
    "499999, 30000",
    "500000, 0",
    "750000, 0"
})
void appliesShippingRuleAtAndAroundThreshold(
        String subtotalText, String expectedFeeText) {
    BigDecimal subtotal = new BigDecimal(subtotalText);
    BigDecimal expectedFee = new BigDecimal(expectedFeeText);

    BigDecimal actualFee = ShippingRules.shippingFee(subtotal);

    assertEquals(0, expectedFee.compareTo(actualFee));
}
```

Ví dụ này giả định có một hàm thuần `ShippingRules.shippingFee` nhận tổng tiền và trả phí vận chuyển. Test xác nhận các giá trị dưới, tại và trên ngưỡng. Nếu nghiệp vụ thay đổi theo khu vực hoặc loại khách hàng, hãy đưa những dữ liệu đó thành đầu vào tường minh thay vì để hàm đọc cấu hình toàn cục.

## 7. Tách thời gian, số ngẫu nhiên và ID khỏi quy tắc

Thời gian và số ngẫu nhiên thường tạo ra test khó lặp lại nếu được đọc trực tiếp bên trong logic.

Ví dụ, hàm xác định một phiếu giảm giá còn hiệu lực có thể nhận thời điểm hiện tại làm đầu vào:

```java
import java.time.Instant;

record Coupon(Instant startsAt, Instant expiresAt) {}

final class CouponRules {
    boolean isActive(Coupon coupon, Instant now) {
        return !now.isBefore(coupon.startsAt())
            && now.isBefore(coupon.expiresAt());
    }
}
```

Hàm không gọi `Instant.now()`. Quy tắc được xác định bởi `coupon` và `now`, vì vậy test có thể kiểm tra chính xác trước thời điểm bắt đầu, đúng thời điểm bắt đầu, ngay trước khi hết hạn và đúng thời điểm hết hạn. Nếu hợp đồng dùng khoảng thời gian bao gồm cả thời điểm hết hạn, điều kiện cần được thay đổi theo quyết định nghiệp vụ.

```java
import org.junit.jupiter.api.Test;

import java.time.Instant;

import static org.junit.jupiter.api.Assertions.assertFalse;

@Test
void couponIsInactiveAtExpirationInstant() {
    Instant expiresAt = Instant.parse("2026-06-30T23:59:59Z");
    Coupon coupon = new Coupon(
        Instant.parse("2026-06-01T00:00:00Z"),
        expiresAt
    );

    assertFalse(new CouponRules().isActive(coupon, expiresAt));
}
```

Tương tự, hãy tạo UUID, số ngẫu nhiên hoặc mã giao dịch bên ngoài phần tính toán rồi truyền vào khi cần. Nếu một quy tắc thật sự phụ thuộc vào việc sinh ngẫu nhiên, hãy truyền `RandomGenerator` hoặc một nguồn giá trị có thể thay thế để test có kết quả xác định.

## 8. Giữ dữ liệu đầu vào bất biến

Hàm thuần cần tránh sửa dữ liệu đầu vào. Nếu một phương thức thay đổi danh sách hoặc object được truyền vào, kết quả của lần gọi sau có thể phụ thuộc vào lần gọi trước.

Ví dụ không nên dùng:

```java
BigDecimal subtotal(List<OrderLine> lines) {
    lines.sort(Comparator.comparing(OrderLine::sku));
    // Tính tổng sau khi đã sửa danh sách của caller.
    return ...;
}
```

Việc sắp xếp trực tiếp làm thay đổi thứ tự trong danh sách của caller. Nếu thứ tự không cần thiết cho phép tính, hãy duyệt mà không sửa dữ liệu. Nếu cần sắp xếp để tính toán, tạo bản sao hoặc dùng stream có thứ tự phù hợp. Dùng record, collection bất biến hoặc bản sao phòng vệ khi cần bảo đảm dữ liệu không bị thay đổi ngoài ý muốn.

Hãy kiểm tra cả kết quả lẫn việc đầu vào không bị sửa khi bất biến này quan trọng:

```java
List<OrderLine> lines = new ArrayList<>(List.of(lineB, lineA));
List<OrderLine> originalOrder = List.copyOf(lines);

calculator.subtotal(lines);

assertEquals(originalOrder, lines);
```

Không phải mọi hàm đều cần sao chép mọi collection. Hãy chọn mức bất biến phù hợp với hợp đồng và chi phí dữ liệu; điều quan trọng là không tạo tác dụng phụ ẩn khiến caller khó dự đoán.

## 9. Xử lý lỗi ở ranh giới tác dụng phụ

Tách tính toán thuần khỏi I/O giúp lỗi được phân loại rõ hơn:

- Lỗi quy tắc hoặc dữ liệu miền được xác định trong lõi thuần, chẳng hạn số lượng không hợp lệ hoặc không thể áp dụng chiết khấu.
- Lỗi hạ tầng phát sinh ở lớp vỏ, chẳng hạn timeout, mất kết nối, từ chối thanh toán hoặc lỗi ghi dữ liệu.
- Lớp điều phối quyết định cách ánh xạ lỗi hạ tầng thành kết quả mà caller có thể xử lý.

Không nên bắt mọi ngoại lệ trong lớp vỏ rồi trả `null` hoặc một kết quả thành công giả. Cần bảo toàn thông tin đủ để quyết định retry, báo lỗi hoặc thực hiện bù trừ. Ví dụ, nếu thanh toán đã thành công nhưng lưu đơn thất bại, hệ thống phải có chính sách rõ ràng như retry ghi dữ liệu, hoàn tiền hoặc ghi nhận giao dịch cần đối soát.

Một transaction cơ sở dữ liệu có thể bảo vệ nhiều thao tác ghi trong cùng một database. Nó không tự động tạo transaction nguyên tử giữa database và cổng thanh toán bên ngoài. Với nhiều hệ thống, cần thiết kế idempotency, outbox, saga hoặc cơ chế đối soát tùy yêu cầu; không nên giả định rằng gom các lời gọi vào một phương thức sẽ làm chúng nguyên tử.

## 10. Chọn test double theo ranh giới

Sau khi tách phần thuần và tác dụng phụ, test double được dùng ở lớp vỏ thay vì rải khắp logic:

| Test double | Cách dùng ở ranh giới | Ví dụ |
|---|---|---|
| Stub | Cung cấp phản hồi định trước. | Cổng thanh toán trả biên nhận thành công hoặc từ chối. |
| Fake | Mô phỏng trạng thái đơn giản. | Repository trong bộ nhớ lưu các đơn hàng đã tạo. |
| Mock | Xác nhận tương tác thuộc hợp đồng. | Cổng thanh toán chỉ được gọi một lần với đúng số tiền. |
| Dummy | Đáp ứng tham số không liên quan tới test. | Một collaborator bắt buộc nhưng không được sử dụng trong nhánh đang kiểm tra. |

Không mock các phép tính thuần chỉ để xác nhận chúng được gọi. Test trực tiếp lõi thuần sẽ kiểm tra quy tắc thực tế và không phụ thuộc cách điều phối gọi helper. Với lớp vỏ, dùng test double để kiểm tra thứ tự và số lần gọi khi các chi tiết đó ảnh hưởng đến kết quả hoặc tác động bên ngoài.

## 11. Những dấu hiệu phần thuần và tác dụng phụ đang bị trộn

Hãy xem xét tách trách nhiệm khi:

- Một test cho phép tính nhỏ cần khởi động database hoặc gọi HTTP.
- Phương thức nghiệp vụ vừa truy vấn dữ liệu, vừa tính toán nhiều nhánh, vừa gửi thông báo.
- Kết quả test thay đổi theo giờ chạy hoặc trạng thái máy.
- Test phải mock nhiều tầng object chỉ để cung cấp dữ liệu cho một quy tắc.
- Logic nghiệp vụ không thể chạy độc lập vì phụ thuộc trực tiếp vào framework hoặc static service locator.
- Một lỗi tính toán khó tái hiện vì dữ liệu và I/O luôn thay đổi cùng lúc.

Không phải mọi phương thức có I/O đều cần tách ngay. Một adapter mỏng chỉ chuyển tiếp dữ liệu có thể không có logic đủ phức tạp để tách thêm. Ưu tiên tách khi có quy tắc cần kiểm thử độc lập hoặc khi tác động phụ đang làm test khó ổn định.

## 12. Quy trình áp dụng trong vòng Red–Green–Refactor

Khi phát triển một use case có cả tính toán và I/O, có thể làm theo trình tự:

1. **Xác định quy tắc:** viết rõ dữ liệu đầu vào và kết quả mong đợi của phần tính toán.
2. **Viết test cho lõi thuần:** dùng dữ liệu trực tiếp, không khởi tạo hệ thống bên ngoài.
3. **Xác nhận Red:** chạy test và chắc chắn thất bại vì quy tắc chưa được cài đặt.
4. **Cài đặt Green:** viết hàm thuần đơn giản để đáp ứng test.
5. **Bổ sung trường hợp biên:** kiểm tra ngưỡng, dữ liệu rỗng, giá trị không hợp lệ và trạng thái liên quan theo hợp đồng.
6. **Tạo lớp vỏ điều phối:** đưa repository, gateway, clock và ID generator vào qua ranh giới rõ ràng.
7. **Kiểm tra lớp vỏ bằng test double:** xác nhận dữ liệu được lấy, tác động được thực hiện và kết quả được lưu hoặc trả đúng.
8. **Chạy integration test:** xác nhận adapter thật kết nối đúng với database, mạng hoặc message broker.
9. **Refactor:** làm rõ tên, trách nhiệm và ranh giới mà không đổi hành vi đã được test bảo vệ.

```mermaid
flowchart TD
    A[Quy tắc nghiệp vụ] --> B[Test cho tính toán thuần]
    B --> C[Red: xác nhận kết quả sai]
    C --> D[Green: cài đặt hàm thuần]
    D --> E[Test xanh và bổ sung trường hợp biên]
    E --> F[Lớp vỏ điều phối tác dụng phụ]
    F --> G[Test lớp vỏ bằng fake, stub hoặc mock]
    G --> H[Integration test cho adapter thật]
    H --> I[Refactor và chạy lại test]
```

## 13. Checklist khi thiết kế ranh giới

Trước khi hoàn tất một thay đổi, hãy tự hỏi:

- [ ] Quy tắc nghiệp vụ nào có thể nhận đầu vào và trả kết quả mà không cần I/O?
- [ ] Hàm tính toán có cho cùng kết quả với cùng đầu vào không?
- [ ] Hàm có sửa collection hoặc object của caller không?
- [ ] Thời gian, số ngẫu nhiên và ID có được truyền vào hoặc tạo ở lớp vỏ không?
- [ ] Database, mạng và thông báo có nằm ở ranh giới dễ thay thế không?
- [ ] Unit test của lõi có chạy mà không cần khởi động hạ tầng không?
- [ ] Test lớp vỏ có kiểm tra tác động bên ngoài thực sự thuộc hợp đồng không?
- [ ] Các lỗi giữa nhiều hệ thống, retry và transaction có chính sách rõ ràng không?
- [ ] Integration test có xác nhận adapter thật hoạt động đúng không?

Tách tính toán thuần khỏi tác dụng phụ giúp TDD có vòng phản hồi ngắn và đáng tin cậy. Lõi thuần có thể được kiểm tra bằng những ví dụ nhỏ, xác định và tập trung vào quy tắc. Lớp vỏ điều phối chịu trách nhiệm giao tiếp với hệ thống ngoài và được kiểm tra qua các ranh giới có kiểm soát. Khi hai trách nhiệm được phân định rõ, nhóm có thể thay đổi thuật toán hoặc hạ tầng độc lập hơn mà vẫn giữ được hành vi đã cam kết.
