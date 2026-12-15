# Kiểm thử quy tắc nghiệp vụ mà không khởi động toàn bộ hệ thống

Trong Test-Driven Development (TDD), kiểm thử cần phản hồi đủ nhanh để lập trình viên có thể lặp lại chu trình Red–Green–Refactor thường xuyên. Nếu một quy tắc nghiệp vụ đơn giản phải khởi động toàn bộ ứng dụng, kết nối cơ sở dữ liệu, message broker và nhiều dịch vụ bên ngoài trước khi chạy được test, phản hồi sẽ chậm và lỗi khó khoanh vùng.

Ranh giới kiến trúc tốt giúp tách quy tắc nghiệp vụ khỏi framework và hạ tầng. Khi logic nghiệp vụ có thể được gọi trực tiếp qua constructor hoặc phương thức công khai, test JUnit có thể tạo đối tượng cần thiết, truyền dữ liệu xác định và kiểm tra kết quả mà không khởi động toàn bộ hệ thống. Các phụ thuộc bên ngoài được biểu diễn qua interface hoặc port; test dùng stub hoặc fake ở ranh giới đó. Kiểm thử tích hợp vẫn cần thiết để xác nhận adapter thật hoạt động đúng, nhưng không phải mọi quy tắc đều cần chạy qua toàn bộ ứng dụng.

## 1. Vì sao không nên khởi động toàn bộ hệ thống cho mọi test?

Một ứng dụng thường gồm nhiều thành phần: mô hình nghiệp vụ, dịch vụ ứng dụng, controller, repository, kết nối dữ liệu, hàng đợi, client HTTP và cấu hình framework. Khi test một quy tắc như “đơn hàng được miễn phí giao hàng từ một mức giá nhất định”, việc khởi động tất cả thành phần đó không làm quy tắc được kiểm tra tốt hơn.

Khởi động toàn bộ hệ thống cho một quy tắc thuần nghiệp vụ thường gây ra các chi phí:

- **Thời gian chạy:** tạo application context, kết nối hạ tầng và khởi tạo bean làm mỗi vòng test lâu hơn.
- **Khó xác định nguyên nhân:** test có thể thất bại vì cấu hình, database hoặc mạng thay vì quy tắc đang kiểm tra.
- **Dữ liệu khó cô lập:** test cần chuẩn bị và dọn dữ liệu bên ngoài, dễ phụ thuộc thứ tự chạy.
- **Phản hồi kém tập trung:** một thay đổi nhỏ có thể yêu cầu chạy nhiều thành phần không liên quan.
- **Khó tái lập:** môi trường cục bộ và CI có thể khác nhau về dịch vụ, quyền truy cập hoặc cấu hình.

Điều đó không có nghĩa là tránh mọi kiểm thử tích hợp. Hãy chọn đúng phạm vi cho câu hỏi cần trả lời: quy tắc nghiệp vụ được kiểm tra trực tiếp; việc lưu dữ liệu, ánh xạ ORM và kết nối dịch vụ được kiểm tra tại ranh giới tương ứng.

## 2. Tách quy tắc nghiệp vụ khỏi framework và hạ tầng

Một kiến trúc dễ kiểm thử thường giữ các quy tắc cốt lõi ở phía trong và đặt chi tiết kỹ thuật ở phía ngoài. Có thể hình dung các lớp như sau:

```text
+------------------------------------------------------+
| Adapter / Hạ tầng                                    |
| HTTP controller, ORM repository, message broker,     |
| client API, framework configuration                  |
+----------------------------+-------------------------+
                             |
                             v
+------------------------------------------------------+
| Application / Use case                               |
| Điều phối luồng: đọc dữ liệu, gọi quy tắc, lưu kết quả|
| Phụ thuộc vào các port/interface                      |
+----------------------------+-------------------------+
                             |
                             v
+------------------------------------------------------+
| Domain / Quy tắc nghiệp vụ                            |
| Entity, value object, policy, invariant               |
| Không cần khởi động framework hoặc kết nối hạ tầng    |
+------------------------------------------------------+
```

Hướng phụ thuộc nên đi về phía các khái niệm ổn định của nghiệp vụ. Domain không cần biết Spring, Hibernate, HTTP hay message broker là gì. Application điều phối use case và gọi các interface cần thiết. Adapter triển khai những interface đó bằng công nghệ cụ thể.

Ví dụ, quy tắc tính phí giao hàng không nên nằm trong controller hoặc một lớp cấu hình framework. Có thể đặt quy tắc trong `ShippingFeePolicy` thuần Java. Controller nhận request và chuyển dữ liệu vào use case; repository hoặc client thật được gắn vào ở composition root khi ứng dụng khởi động.

## 3. Xác định loại quy tắc cần kiểm thử

Trước khi chọn cách chạy test, hãy phân loại hành vi:

| Loại hành vi | Ví dụ | Phạm vi kiểm thử phù hợp |
|---|---|---|
| Quy tắc thuần, xác định từ đầu vào | Tính phí giao hàng, kiểm tra giới hạn, chuyển trạng thái | Unit test trực tiếp domain object hoặc policy |
| Quy tắc có phụ thuộc dữ liệu | Khách hàng có đủ hạn mức hay không | Unit test với repository port được thay bằng fake/stub |
| Điều phối use case | Đọc đơn hàng, tính phí, thu tiền, lưu kết quả | Unit test application service với các port giả |
| Tương tác với hạ tầng | SQL, mapping ORM, transaction, HTTP serialization | Integration test cho adapter hoặc ranh giới |
| Luồng người dùng xuyên hệ thống | Đặt hàng từ HTTP request đến xác nhận | End-to-end test có chọn lọc |

Một quy tắc có thể được kiểm tra ở nhiều mức nếu mỗi mức xác nhận một điều khác nhau. Unit test kiểm tra logic; integration test kiểm tra việc adapter chuyển đổi dữ liệu và gọi hệ thống thật đúng hợp đồng. Không cần lặp lại toàn bộ mọi tổ hợp dữ liệu ở mọi mức.

## 4. Ví dụ: kiểm thử policy tính phí giao hàng trực tiếp

Giả sử quy tắc nghiệp vụ như sau:

- Đơn hàng có giá trị âm là không hợp lệ.
- Thành viên được miễn phí giao hàng.
- Đơn hàng từ 500.000 VND trở lên được miễn phí giao hàng.
- Các đơn hàng còn lại có phí tiêu chuẩn 20.000 VND hoặc phí nhanh 40.000 VND.

Ta có thể biểu diễn đầu vào và policy bằng Java thuần:

```java
enum DeliveryMethod {
    STANDARD,
    EXPRESS
}

record ShippingRequest(
    long subtotal,
    boolean member,
    DeliveryMethod method
) {}

final class ShippingFeePolicy {
    long calculate(ShippingRequest request) {
        if (request == null) {
            throw new IllegalArgumentException("request is required");
        }
        if (request.subtotal() < 0) {
            throw new IllegalArgumentException("subtotal must not be negative");
        }
        if (request.method() == null) {
            throw new IllegalArgumentException("delivery method is required");
        }

        if (request.member() || request.subtotal() >= 500_000) {
            return 0;
        }

        return switch (request.method()) {
            case STANDARD -> 20_000;
            case EXPRESS -> 40_000;
        };
    }
}
```

Policy chỉ nhận dữ liệu và trả về kết quả. Nó không cần repository, database, application context hay client mạng. Vì vậy, test có thể tạo policy trực tiếp:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Test
    void chargesStandardFeeBelowFreeShippingThreshold() {
        var request = new ShippingRequest(200_000, false, DeliveryMethod.STANDARD);

        assertEquals(20_000, policy.calculate(request));
    }

    @Test
    void chargesExpressFeeBelowFreeShippingThreshold() {
        var request = new ShippingRequest(200_000, false, DeliveryMethod.EXPRESS);

        assertEquals(40_000, policy.calculate(request));
    }

    @Test
    void waivesFeeAtTheThreshold() {
        var request = new ShippingRequest(500_000, false, DeliveryMethod.EXPRESS);

        assertEquals(0, policy.calculate(request));
    }

    @Test
    void waivesFeeForMember() {
        var request = new ShippingRequest(100_000, true, DeliveryMethod.STANDARD);

        assertEquals(0, policy.calculate(request));
    }

    @Test
    void rejectsNegativeSubtotal() {
        var request = new ShippingRequest(-1, false, DeliveryMethod.STANDARD);

        assertThrows(IllegalArgumentException.class, () -> policy.calculate(request));
    }
}
```

Các test này chạy trực tiếp trên policy và bao phủ luồng thông thường, hai cách miễn phí và dữ liệu không hợp lệ. Có thể bổ sung test cho giá trị ngay dưới ngưỡng, đúng ngưỡng và ngay trên ngưỡng để xác nhận ranh giới 500.000 VND.

Điểm quan trọng là test không cần tạo controller, khởi động Spring hoặc cấu hình database. Nếu policy thay đổi, JUnit chỉ chạy phần cần thiết và phản hồi nhanh.

## 5. Dùng port để cô lập use case có phụ thuộc

Không phải quy tắc nghiệp vụ nào cũng hoàn toàn thuần. Một use case có thể cần đọc giỏ hàng, gọi cổng thanh toán và lưu đơn hàng. Thay vì để service tự tạo client HTTP hoặc truy cập database trực tiếp, hãy định nghĩa các port mô tả nhu cầu của use case.

Ví dụ các hợp đồng:

```java
import java.util.Optional;

record Cart(
    String id,
    long subtotal,
    boolean member,
    DeliveryMethod deliveryMethod
) {}

record ConfirmedOrder(String cartId, long shippingFee, long total) {}

record CheckoutResult(boolean paid, long total) {}

interface CartRepository {
    Optional<Cart> findById(String cartId);
}

interface PaymentPort {
    boolean charge(String cartId, long amount);
}

interface OrderRepository {
    void save(ConfirmedOrder order);
}
```

Use case điều phối các port và policy:

```java
final class CheckoutService {
    private final CartRepository carts;
    private final ShippingFeePolicy shippingPolicy;
    private final PaymentPort payments;
    private final OrderRepository orders;

    CheckoutService(
            CartRepository carts,
            ShippingFeePolicy shippingPolicy,
            PaymentPort payments,
            OrderRepository orders) {
        this.carts = carts;
        this.shippingPolicy = shippingPolicy;
        this.payments = payments;
        this.orders = orders;
    }

    CheckoutResult checkout(String cartId) {
        Cart cart = carts.findById(cartId)
                .orElseThrow(() -> new IllegalArgumentException("cart not found"));

        long shippingFee = shippingPolicy.calculate(new ShippingRequest(
                cart.subtotal(), cart.member(), cart.deliveryMethod()));
        long total = Math.addExact(cart.subtotal(), shippingFee);

        if (!payments.charge(cart.id(), total)) {
            return new CheckoutResult(false, total);
        }

        orders.save(new ConfirmedOrder(cart.id(), shippingFee, total));
        return new CheckoutResult(true, total);
    }
}
```

Service nhận các phụ thuộc qua constructor. Khi chạy production, composition root sẽ cung cấp repository dùng database và payment adapter gọi nhà cung cấp thật. Trong unit test, có thể truyền lambda hoặc fake nhỏ để kiểm soát kết quả.

## 6. Kiểm thử use case bằng fake và stub, không boot ứng dụng

Các port có thể được thay bằng test double. Với interface nhỏ, lambda thường đủ làm stub; `AtomicReference` hoặc một fake nhỏ có thể ghi nhận tác động để assertion.

```java
import java.util.Optional;
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class CheckoutServiceTest {
    @Test
    void chargesAndSavesOrderWithCalculatedShippingFee() {
        // Arrange
        Cart cart = new Cart("CART-1", 200_000, false, DeliveryMethod.STANDARD);
        AtomicReference<Long> chargedAmount = new AtomicReference<>();
        AtomicReference<ConfirmedOrder> savedOrder = new AtomicReference<>();

        CartRepository carts = id -> Optional.of(cart);
        PaymentPort payments = (id, amount) -> {
            chargedAmount.set(amount);
            return true;
        };
        OrderRepository orders = savedOrder::set;

        var service = new CheckoutService(
                carts, new ShippingFeePolicy(), payments, orders);

        // Act
        CheckoutResult result = service.checkout("CART-1");

        // Assert
        assertTrue(result.paid());
        assertEquals(220_000, result.total());
        assertEquals(220_000L, chargedAmount.get());
        assertEquals(20_000L, savedOrder.get().shippingFee());
    }
}
```

Test trên kiểm tra luồng điều phối của use case bằng các port giả. Không có kết nối database hoặc giao dịch thanh toán thật. `CartRepository` trả về giỏ hàng xác định; `PaymentPort` ghi lại số tiền được yêu cầu và trả về thành công; `OrderRepository` ghi lại đơn hàng được lưu.

Có thể viết thêm test khi thanh toán bị từ chối để xác nhận đơn hàng không được lưu. Test đó giúp bảo vệ hành vi của use case mà không cần mô phỏng toàn bộ ứng dụng.

### Chọn đúng loại test double

- **Stub:** cung cấp phản hồi định trước, ví dụ repository trả về một giỏ hàng hoặc cổng thanh toán trả về từ chối.
- **Fake:** triển khai đơn giản nhưng có thể hoạt động, ví dụ repository trong bộ nhớ để lưu và truy vấn đối tượng.
- **Mock/spy:** ghi nhận hoặc xác minh tương tác qua một port, ví dụ cổng thanh toán được gọi với đúng tổng tiền.

Không nên mock mọi lời gọi nội bộ. Nếu test xác nhận kết quả qua policy hoặc fake repository, điều đó thường ít phụ thuộc vào cách triển khai hơn việc kiểm tra từng phương thức private được gọi.

## 7. Composition root: nơi kết nối các thành phần thật

Ứng dụng vẫn cần khởi tạo và kết nối adapter khi chạy thực tế. Công việc đó thuộc composition root — điểm cấu hình tạo các đối tượng và truyền phụ thuộc cho nhau.

Ví dụ khái niệm:

```java
CartRepository carts = new SqlCartRepository(dataSource);
PaymentPort payments = new HttpPaymentAdapter(httpClient, paymentConfig);
OrderRepository orders = new SqlOrderRepository(dataSource);

CheckoutService checkoutService = new CheckoutService(
        carts,
        new ShippingFeePolicy(),
        payments,
        orders);
```

Đoạn mã này thuộc cấu hình ứng dụng, không phải test đơn vị. Trong Spring, framework có thể đảm nhiệm composition root thông qua bean configuration và dependency injection. Test đơn vị không cần khởi động context chỉ để nhận các dependency; test tạo service bằng constructor và truyền fake trực tiếp.

Việc tách nơi kết nối phụ thuộc giúp domain và application code không phải tự tìm hoặc tự tạo hạ tầng. Đồng thời, nó làm rõ những gì một use case cần để hoạt động.

## 8. Xử lý thời gian, cấu hình và các phụ thuộc khác

Một số quy tắc trông có vẻ thuần nhưng vẫn đọc trạng thái bên ngoài như đồng hồ hệ thống, locale, biến môi trường hoặc số ngẫu nhiên. Nếu không kiểm soát, test có thể không ổn định.

### Thời gian

Thay vì gọi `LocalDate.now()` ở nhiều nơi, truyền `Clock` vào thành phần cần kiểm tra:

```java
import java.time.Clock;
import java.time.LocalDate;

final class TrialPolicy {
    private final Clock clock;

    TrialPolicy(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(LocalDate expiresOn) {
        return LocalDate.now(clock).isAfter(expiresOn);
    }
}
```

Test có thể dùng `Clock.fixed(...)` để kiểm tra đúng ngày trước, ngày hết hạn và ngày sau khi hết hạn. Nhờ đó, kết quả không phụ thuộc ngày thực tế khi CI chạy.

### Cấu hình

Đọc biến môi trường hoặc tệp cấu hình ở lớp ngoài rồi truyền giá trị đã phân tích vào use case. Không để quy tắc nghiệp vụ tự gọi `System.getenv()` hoặc đọc file cấu hình. Test truyền giá trị cụ thể qua constructor.

### Sinh số ngẫu nhiên

Nếu quy tắc cần random, truyền một nguồn sinh số hoặc interface tương ứng để test có thể cung cấp kết quả xác định. Đừng dựa vào việc test tình cờ nhận được một giá trị phù hợp.

## 9. Phân biệt unit test không boot và integration test

Unit test không khởi động toàn bộ hệ thống vẫn cần được bổ sung bằng integration test tại những ranh giới có rủi ro kỹ thuật.

| Câu hỏi cần trả lời | Test nên dùng |
|---|---|
| Quy tắc miễn phí giao hàng ở ngưỡng nào? | Unit test cho `ShippingFeePolicy` |
| Use case có gọi thanh toán đúng số tiền và chỉ lưu khi thành công? | Unit test `CheckoutService` với port giả |
| SQL repository ánh xạ cột và transaction đúng không? | Integration test với database thử nghiệm |
| HTTP adapter chuyển request/response theo hợp đồng nhà cung cấp? | Integration hoặc contract test cho adapter |
| Controller ánh xạ request lỗi thành HTTP status đúng? | Test ở ranh giới web/controller |
| Luồng đặt hàng từ giao diện đến xác nhận có hoạt động? | End-to-end test có chọn lọc |

Không cần thay mọi `@SpringBootTest` bằng unit test. Nếu mục tiêu là xác nhận wiring của Spring, cấu hình transaction hoặc mapping ORM, một test khởi động context có phạm vi rõ ràng là hợp lý. Điều cần tránh là dùng test toàn ứng dụng để xác nhận một phép tính hoặc một quy tắc có thể gọi trực tiếp.

## 10. Những dấu hiệu ranh giới kiến trúc đang cản trở kiểm thử

Nếu một quy tắc nghiệp vụ khó kiểm thử mà không khởi động toàn bộ ứng dụng, hãy tìm nguyên nhân trong thiết kế:

- Domain object kế thừa lớp framework hoặc cần annotation/configuration phức tạp để khởi tạo.
- Quy tắc gọi trực tiếp repository cụ thể, HTTP client hoặc static service locator.
- Constructor tự tạo nhiều phụ thuộc thay vì nhận chúng từ bên ngoài.
- Logic nghiệp vụ nằm trong controller, ORM entity callback hoặc event listener khó gọi độc lập.
- Thời gian, môi trường hoặc random được đọc trực tiếp từ global state.
- Test phải khởi động nhiều dịch vụ chỉ để kiểm tra một điều kiện đơn giản.

Không phải mọi annotation đều khiến domain khó kiểm thử, nhưng nếu việc tạo một đối tượng đòi hỏi framework runtime, đó là dấu hiệu nên xem lại ranh giới. Có thể chuyển quy tắc vào một lớp thuần Java, đưa phụ thuộc qua constructor hoặc tách port khỏi adapter.

## 11. Tránh biến kiến trúc thành lớp trừu tượng không cần thiết

Tách domain và adapter không có nghĩa mỗi lớp phải có interface riêng hoặc mọi hàm đều cần một port. Tạo abstraction khi có ranh giới phụ thuộc thực tế, như database, dịch vụ ngoài, đồng hồ hoặc hệ thống tệp; không tạo chỉ để làm test có vẻ dễ hơn.

Một vài nguyên tắc:

- Giữ policy thuần nếu đầu vào và đầu ra đã đủ để mô tả quy tắc.
- Đặt interface ở nơi use case cần một khả năng, không nhất thiết sao chép toàn bộ API của thư viện hạ tầng.
- Dùng fake đơn giản khi nó thể hiện đúng hợp đồng cần thiết.
- Không viết lại toàn bộ database trong một fake; kiểm tra SQL và transaction bằng integration test.
- Không kiểm tra chi tiết nội bộ qua mock nếu kết quả hoặc trạng thái công khai đã đủ.
- Chỉ tách lớp khi tên và trách nhiệm mới làm rõ mô hình nghiệp vụ hoặc ranh giới kỹ thuật.

Mục tiêu là làm quy tắc dễ kiểm tra, không phải tối đa hóa số lượng interface.

## 12. Áp dụng Red–Green–Refactor cho quy tắc độc lập

Một vòng TDD có thể diễn ra như sau:

1. **Red:** viết test trực tiếp cho policy hoặc domain object. Chọn đầu vào và kết quả mong đợi từ quy tắc nghiệp vụ; chạy test và xác nhận thất bại vì hành vi chưa có.
2. **Green:** triển khai logic tối thiểu trong domain/application code để test thành công. Không khởi động framework nếu quy tắc không cần framework.
3. **Refactor:** cải thiện tên, tách policy hoặc làm rõ port khi cấu trúc đang cản trở thay đổi. Chạy lại test đơn vị liên quan.
4. **Mở rộng ranh giới:** nếu use case gọi phụ thuộc, kiểm tra điều phối bằng fake/stub. Sau đó thêm integration test riêng cho adapter hoặc cấu hình có rủi ro.
5. **Chạy CI:** chạy nhóm unit test nhanh trước, sau đó các integration test và test rộng hơn theo pipeline.

Nếu test mới chỉ chạy được bằng cách khởi động toàn bộ ứng dụng, hãy tự hỏi liệu nó đang kiểm tra logic nghiệp vụ hay wiring/hạ tầng. Nếu đang kiểm tra logic, có thể thiết kế lại ranh giới để gọi trực tiếp. Nếu đang kiểm tra wiring, giữ test ở mức tích hợp nhưng giới hạn số lượng và mục đích.

## 13. Checklist thiết kế để kiểm thử quy tắc mà không boot toàn hệ thống

| Câu hỏi | Dấu hiệu đạt |
|---|---|
| Quy tắc có nằm trong domain/application code phù hợp không? | Không bị trộn vào controller hoặc adapter |
| Có thể tạo đối tượng trực tiếp không? | Constructor không cần framework runtime |
| Phụ thuộc bên ngoài có được biểu diễn qua port không? | Use case nhận interface qua constructor |
| Test có dữ liệu xác định không? | Thời gian, random và cấu hình được kiểm soát |
| Test có thể dùng fake/stub nhỏ không? | Không cần database hoặc dịch vụ thật cho logic đơn vị |
| Assertion kiểm tra hợp đồng không? | Xác nhận kết quả, trạng thái và tác động cần thiết |
| Adapter có test ở đúng ranh giới không? | SQL, HTTP và wiring được kiểm tra bằng integration test phù hợp |
| CI có phân nhóm test hợp lý không? | Unit test nhanh và test tích hợp chạy ở giai đoạn phù hợp |

Khi quy tắc nghiệp vụ được tách khỏi framework và phụ thuộc hạ tầng, lập trình viên có thể kiểm tra chúng bằng những test nhỏ, nhanh và xác định. Các port cho phép kiểm tra điều phối use case với fake hoặc stub; integration test tập trung xác nhận adapter thật. Cách tổ chức này hỗ trợ chu trình Red–Green–Refactor có phản hồi nhanh, đồng thời giữ bằng chứng rằng hệ thống vẫn kết nối đúng với các thành phần bên ngoài.
