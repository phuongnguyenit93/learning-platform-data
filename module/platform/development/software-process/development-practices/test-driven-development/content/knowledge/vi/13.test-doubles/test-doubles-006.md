# Chọn đối tượng thật khi việc dùng thật đơn giản và ổn định

Trong chương **Đối tượng thay thế** của module **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT**, test double giúp kiểm soát các phụ thuộc khi kiểm thử. Tuy nhiên, không phải mọi đối tượng cộng tác đều cần được thay bằng mock, stub hoặc fake. Nếu một đối tượng thật đơn giản, chạy nhanh, cho kết quả xác định và không gây tác dụng phụ ngoài ý muốn, dùng chính đối tượng đó thường làm kiểm thử dễ hiểu và đáng tin hơn.

Nguyên tắc này đặc biệt hữu ích trong Test-Driven Development (TDD). Kiểm thử nên tập trung vào hành vi cần xác nhận, giữ các quy tắc nghiệp vụ thật trong đường chạy và chỉ thay thế những phụ thuộc khiến kiểm thử chậm, không ổn định hoặc khó kiểm soát. Dùng quá nhiều test double có thể khiến kiểm thử chỉ xác nhận cách các mock được cấu hình thay vì xác nhận phần mềm thực sự hoạt động.

## Phân biệt đối tượng thật và test double

Đối tượng thật (real object) là triển khai thực tế mà mã sản phẩm sử dụng. Ví dụ: một lớp tính giảm giá, một value object Money, bộ định dạng địa chỉ hoặc bộ xác thực dữ liệu thuần. Các đối tượng này thường không cần truy cập mạng, cơ sở dữ liệu hay tài nguyên dùng chung.

Test double là đối tượng được đưa vào thay thế một phụ thuộc trong kiểm thử. Nó có thể cung cấp dữ liệu định trước, mô phỏng một phần hành vi hoặc ghi nhận tương tác. Một số dạng phổ biến:

- **Stub:** trả về phản hồi đã định trước để kiểm tra hành vi của đối tượng đang xét.
- **Fake:** triển khai đơn giản nhưng hoạt động được, ví dụ kho dữ liệu trong bộ nhớ thay cho cơ sở dữ liệu thật.
- **Mock:** cho phép xác minh một tương tác cụ thể, chẳng hạn cổng thanh toán được gọi với số tiền đúng.
- **Spy:** ghi nhận các lời gọi hoặc đối số để kiểm tra sau khi thực thi; tùy thư viện, spy có thể bọc một đối tượng thật.

Một fake không phải là đối tượng thật của hệ thống sản xuất. Nó là một triển khai thay thế có mục đích kiểm thử. Phân biệt rõ hai loại này giúp mô tả đúng mức độ kiểm chứng mà bộ test cung cấp.

## Khi nào nên dùng đối tượng thật?

Dùng đối tượng thật khi nó có những đặc điểm phù hợp:

| Tiêu chí | Dấu hiệu phù hợp để dùng thật |
|---|---|
| Tốc độ | Khởi tạo và gọi phương thức nhanh, không làm bộ kiểm thử chậm đáng kể |
| Tính xác định | Cùng đầu vào và cấu hình luôn cho cùng kết quả |
| Tác dụng phụ | Không gửi mạng, ghi dữ liệu dùng chung hoặc thay đổi trạng thái toàn cục |
| Cách ly | Có thể tạo instance riêng cho mỗi ca hoặc là đối tượng bất biến |
| Độ phức tạp | Dễ tạo và hiểu, không cần khởi động hạ tầng lớn |
| Tính đại diện | Là chính quy tắc hoặc logic cần được kiểm tra trong bài test |

Các ví dụ thường phù hợp để dùng thật:

- Value object như Money, EmailAddress, DateRange hoặc PositiveQuantity.
- Bộ tính toán thuần như DiscountPolicy, TaxCalculator hoặc ShippingFeeCalculator.
- Bộ chuyển đổi và định dạng dữ liệu không phụ thuộc tài nguyên bên ngoài.
- Quy tắc xác thực và so sánh giá trị.
- Collection hoặc cấu trúc dữ liệu chuẩn của ngôn ngữ.
- Đối tượng cấu hình bất biến.
- Thành phần nghiệp vụ nhỏ có thể khởi tạo trong bộ nhớ và không cần mock để điều khiển.

Nếu chính logic của đối tượng là điều cần kiểm tra, dùng đối tượng thật giúp test bao phủ logic thực tế. Mock chính đối tượng đang cần kiểm chứng sẽ loại bỏ phần hành vi quan trọng khỏi đường chạy.

## Khi nào nên thay thế phụ thuộc?

Nên cân nhắc test double hoặc một cơ chế cô lập khi phụ thuộc:

- Gọi dịch vụ mạng, API của bên thứ ba hoặc hệ thống thanh toán.
- Truy cập cơ sở dữ liệu, hàng đợi hoặc hệ thống tệp dùng chung.
- Phụ thuộc vào thời gian hiện tại, ngẫu nhiên hoặc trạng thái môi trường thay đổi.
- Có chi phí cao để khởi động hoặc thực thi.
- Có tác dụng phụ không phù hợp để lặp lại trong kiểm thử đơn vị.
- Khó tạo tình huống lỗi hoặc phản hồi hiếm gặp một cách ổn định.

Ví dụ, kiểm thử tính phí giao hàng không cần gọi dịch vụ định tuyến thật để lấy khoảng cách. Có thể dùng stub trả về khoảng cách cố định nhằm kiểm tra quy tắc tính phí. Kiểm thử cổng thanh toán không nên thực hiện giao dịch thật; fake hoặc mock có thể mô phỏng chấp thuận, từ chối và timeout.

Việc thay thế phải có mục đích cụ thể. Không nên mock mọi lớp chỉ vì thư viện hỗ trợ mocking. Nếu một đối tượng thật đơn giản và ổn định, dùng nó thường tạo một test ít cấu hình hơn và kiểm tra được nhiều logic thực tế hơn.

## Ví dụ: dùng DiscountPolicy thật trong kiểm thử

Giả sử yêu cầu nghiệp vụ quy định đơn hàng có subtotal từ 100.000 đồng trở lên được giảm 10%; đơn hàng thấp hơn không được giảm. Subtotal âm là dữ liệu không hợp lệ.

Đây là quy tắc thuần: đầu vào là một số tiền, đầu ra là số tiền giảm. Nó không cần mạng, cơ sở dữ liệu hoặc đồng hồ hệ thống. Ta có thể kiểm tra trực tiếp triển khai thật.

~~~java
final class DiscountPolicy {
    long discountFor(long subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException(
                "subtotal must be non-negative"
            );
        }

        if (subtotal < 100_000) {
            return 0;
        }

        return subtotal / 10;
    }
}
~~~

Các kiểm thử JUnit 5:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class DiscountPolicyTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Test
    void givesNoDiscountBelowThreshold() {
        assertEquals(0, policy.discountFor(99_999));
    }

    @Test
    void givesTenPercentAtThreshold() {
        assertEquals(10_000, policy.discountFor(100_000));
    }

    @Test
    void calculatesDiscountForLargerSubtotal() {
        assertEquals(20_000, policy.discountFor(200_000));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(
            IllegalArgumentException.class,
            () -> policy.discountFor(-1)
        );
    }
}
~~~

Mỗi ca gọi DiscountPolicy thật. Không cần tạo mock cho phương thức discountFor vì chính phép tính và điều kiện ngưỡng là hành vi cần xác nhận. Nếu mock lớp này và cấu hình nó trả về 10.000, test chỉ chứng minh mã gọi mock nhận được giá trị đã cấu hình; nó không kiểm tra công thức giảm giá.

Có thể dùng kiểm thử tham số khi nhiều đầu vào cùng xác nhận một quy tắc:

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountPolicyBoundaryTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @ParameterizedTest
    @CsvSource({
        "0, 0",
        "99999, 0",
        "100000, 10000",
        "150000, 15000",
        "200000, 20000"
    })
    void appliesTheDiscountRule(
        long subtotal,
        long expectedDiscount
    ) {
        assertEquals(expectedDiscount, policy.discountFor(subtotal));
    }
}
~~~

Các expected được xác định độc lập từ yêu cầu. Không gọi lại discountFor để tạo expected, vì khi đó cùng một lỗi có thể xuất hiện ở cả hai phía của assertion.

## Kết hợp đối tượng thật với test double ở ranh giới

Một dịch vụ thanh toán có thể dùng DiscountPolicy để tính số tiền phải thu và PaymentGateway để giao tiếp với nhà cung cấp thanh toán. DiscountPolicy đơn giản, xác định nên được dùng thật; PaymentGateway là ranh giới bên ngoài nên cần được thay thế trong kiểm thử đơn vị.

~~~text
CheckoutService
    ├── DiscountPolicy (đối tượng thật)
    └── PaymentGateway (test double)
~~~

Ví dụ giao diện và dịch vụ:

~~~java
interface PaymentGateway {
    PaymentResult charge(long amount);
}

record PaymentResult(boolean approved, String reference) {}

final class CheckoutService {
    private final DiscountPolicy discountPolicy;
    private final PaymentGateway paymentGateway;

    CheckoutService(
        DiscountPolicy discountPolicy,
        PaymentGateway paymentGateway
    ) {
        this.discountPolicy = discountPolicy;
        this.paymentGateway = paymentGateway;
    }

    PaymentResult checkout(long subtotal) {
        long discount = discountPolicy.discountFor(subtotal);
        long amountToCharge = subtotal - discount;

        return paymentGateway.charge(amountToCharge);
    }
}
~~~

Một fake nhỏ có thể ghi lại số tiền đã gửi và trả về kết quả được kiểm soát:

~~~java
final class RecordingPaymentGateway implements PaymentGateway {
    private long chargedAmount;
    private boolean called;

    @Override
    public PaymentResult charge(long amount) {
        called = true;
        chargedAmount = amount;
        return new PaymentResult(true, "PAY-TEST-1");
    }

    long chargedAmount() {
        return chargedAmount;
    }

    boolean wasCalled() {
        return called;
    }
}
~~~

Kiểm thử dùng DiscountPolicy thật và fake cho cổng thanh toán:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class CheckoutServiceTest {
    @Test
    void chargesAmountAfterApplyingRealDiscountPolicy() {
        DiscountPolicy realPolicy = new DiscountPolicy();
        RecordingPaymentGateway paymentGateway =
            new RecordingPaymentGateway();
        CheckoutService service =
            new CheckoutService(realPolicy, paymentGateway);

        PaymentResult result = service.checkout(200_000);

        assertTrue(result.approved());
        assertTrue(paymentGateway.wasCalled());
        assertEquals(180_000, paymentGateway.chargedAmount());
    }
}
~~~

Ca kiểm thử này xác nhận dịch vụ sử dụng đúng quy tắc giảm giá thật và gửi số tiền sau giảm đến cổng thanh toán. Fake ngăn kiểm thử tạo giao dịch thật, đồng thời cung cấp bằng chứng về đối số được gửi đi.

Nếu mục tiêu của một kiểm thử khác là xác nhận DiscountPolicy tính đúng, hãy kiểm thử trực tiếp policy như phần trước. Nếu mục tiêu là xác nhận CheckoutService điều phối đúng giữa policy và cổng thanh toán, giữ policy thật và thay cổng thanh toán. Chọn ranh giới thay thế theo hành vi cần kiểm tra.

## Tránh mock quá mức

Mock quá nhiều đối tượng có thể làm kiểm thử gắn chặt vào cấu trúc nội bộ. Một thay đổi refactor nhỏ như tách phương thức hoặc đổi cách tính trung gian có thể khiến nhiều mock expectation thất bại dù hành vi bên ngoài không đổi.

Một số dấu hiệu mock quá mức:

- Mock value object, collection hoặc lớp tính toán thuần không có lý do.
- Mock một lớp miền nghiệp vụ rồi cấu hình sẵn kết quả mà test cần xác nhận.
- Xác minh mọi lời gọi nội bộ thay vì kiểm tra kết quả hoặc tác dụng phụ có ý nghĩa.
- Cần nhiều dòng when/thenReturn chỉ để khởi tạo một đối tượng đơn giản.
- Một kiểm thử có quá nhiều mock và expectation khiến khó hiểu hành vi chính.
- Thay đổi cấu trúc lớp làm test thất bại dù hợp đồng công khai vẫn giữ nguyên.

Ví dụ không nên mock DiscountPolicy khi mục tiêu là kiểm tra quy tắc giảm giá:

~~~java
// Không kiểm tra công thức thật: kết quả được mock định trước.
when(discountPolicy.discountFor(200_000)).thenReturn(20_000);

assertEquals(20_000, discountPolicy.discountFor(200_000));
~~~

Kiểm thử này chỉ xác nhận cấu hình của mock. Nó không chạy mã DiscountPolicy. Hãy khởi tạo lớp thật và xác nhận kết quả như ví dụ JUnit trước đó.

Tuy nhiên, mock không phải lúc nào cũng sai. Nếu cần kiểm tra rằng CheckoutService gửi đúng một yêu cầu thanh toán với đúng số tiền, mock hoặc fake ở PaymentGateway có thể phù hợp. Điều cần tránh là mock chi tiết không thuộc hợp đồng hoặc thay thế chính logic mà test cần xác nhận.

## Dùng đối tượng thật nhưng vẫn giữ kiểm thử độc lập

Một đối tượng thật chỉ phù hợp khi cách sử dụng nó không tạo phụ thuộc giữa các ca. Đối tượng mutable cần được tạo mới cho từng kiểm thử hoặc reset về trạng thái xác định.

Ví dụ, một lớp ShoppingCart có thể là đối tượng thật trong kiểm thử đơn vị nếu nó chỉ lưu danh sách dòng hàng trong bộ nhớ. Mỗi ca nên tạo giỏ hàng riêng:

~~~java
@Test
void addsProductToCart() {
    ShoppingCart cart = new ShoppingCart();

    cart.add(new Product("P-1", "Notebook", 50_000));

    assertEquals(1, cart.items().size());
}
~~~

Không chia sẻ một ShoppingCart mutable trong trường static giữa nhiều kiểm thử. Nếu ca này thêm sản phẩm, ca khác có thể nhận trạng thái đã bị thay đổi. Dùng đối tượng thật không loại bỏ yêu cầu cô lập dữ liệu.

Cũng cần xem xét các đối tượng chứa tài nguyên. Một lớp có vẻ đơn giản nhưng bên trong mở kết nối, đọc file hoặc dùng trạng thái toàn cục có thể không còn phù hợp để dùng trực tiếp trong kiểm thử đơn vị.

## Một số trường hợp quyết định thường gặp

| Phụ thuộc | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Money hoặc value object bất biến | Dùng thật | Nhẹ, xác định và chính là logic cần kiểm tra |
| DiscountPolicy thuần | Dùng thật | Không có I/O, kết quả phụ thuộc đầu vào |
| Bộ định dạng chuỗi | Dùng thật | Dễ tạo, phản hồi nhanh |
| Collection trong bộ nhớ | Dùng thật | Không cần mô phỏng cấu trúc chuẩn |
| Đồng hồ hệ thống | Tiêm Clock và dùng Clock.fixed trong test | Kết quả thời gian được kiểm soát, không phụ thuộc thời điểm chạy |
| Sinh số ngẫu nhiên | Tiêm nguồn random có seed hoặc stub | Có thể tái hiện dữ liệu |
| Cơ sở dữ liệu production | Dùng test database/container cho integration test hoặc fake phù hợp cho unit test | Tránh tác dụng phụ và trạng thái dùng chung |
| API thanh toán bên ngoài | Fake/mock/stub | Không tạo giao dịch thật và có thể mô phỏng lỗi |
| Dịch vụ gửi email | Fake hoặc mock | Không gửi thư thật trong unit test |
| Hệ thống tệp | Dùng thư mục tạm nếu kiểm tra I/O thật; fake nếu chỉ kiểm tra quy tắc | Cô lập đường dẫn và dữ liệu |
| Hàng đợi message broker | Fake cho unit test; broker thử nghiệm cho integration test | Kiểm soát thông điệp và vòng đời tài nguyên |

Một lựa chọn có thể thay đổi theo cấp độ kiểm thử. Ví dụ, repository thật với cơ sở dữ liệu thử nghiệm có thể phù hợp trong integration test, trong khi fake repository phù hợp để kiểm tra logic dịch vụ trong unit test. Đừng gọi fake là repository thật; hãy mô tả rõ điều gì đã được kiểm chứng.

## Kiểm soát thời gian và cấu hình thay vì mock mọi thứ

Một số phụ thuộc không cần mock nếu thư viện cung cấp triển khai thật có thể cấu hình để kết quả ổn định.

Với thời gian, Java cung cấp Clock. Mã sản phẩm nhận Clock qua constructor:

~~~java
import java.time.Clock;
import java.time.Instant;

final class ExpirationService {
    private final Clock clock;

    ExpirationService(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}
~~~

Trong kiểm thử, dùng Clock.fixed để cung cấp một thời điểm xác định:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;

class ExpirationServiceTest {
    @Test
    void expiresAtCurrentInstantIsExpired() {
        Instant now = Instant.parse("2026-01-15T10:00:00Z");
        Clock fixedClock = Clock.fixed(now, ZoneOffset.UTC);
        ExpirationService service = new ExpirationService(fixedClock);

        assertTrue(service.isExpired(now));
    }
}
~~~

Clock.fixed là triển khai Clock thật của JDK với thời điểm cố định. Nó cho kết quả xác định mà không cần mock mọi lời gọi thời gian. Cách làm tương tự có thể áp dụng với cấu hình, locale hoặc nguồn random có thể truyền vào.

## Đặt test double tại ranh giới phù hợp

Một thiết kế dễ kiểm thử thường phân chia logic miền và các cổng giao tiếp với thế giới bên ngoài. Logic miền nhận dữ liệu và trả kết quả, còn adapter hoặc gateway thực hiện I/O.

~~~text
        Đầu vào
           |
           v
    +----------------+
    | Logic nghiệp vụ|
    +----------------+
       |          |
       v          v
  Policy thật   Gateway interface
                    |
                    v
              Adapter bên ngoài
~~~

Trong unit test, giữ logic nghiệp vụ và policy thật trong đường chạy. Thay gateway bên ngoài bằng fake, stub hoặc mock. Trong integration test, kiểm tra adapter thật với môi trường thử nghiệm được cô lập. Như vậy, mỗi loại test có mục đích rõ ràng.

Không nên thay thế tất cả các lớp ở mọi tầng cùng lúc. Nếu toàn bộ đối tượng đều là mock, kiểm thử có thể chỉ chứng minh rằng các mock đã được gọi theo kịch bản do chính test định nghĩa.

## Quy trình quyết định trong TDD

Khi viết một kiểm thử mới, hãy quyết định cho từng phụ thuộc:

1. **Xác định hành vi cần kiểm tra:** test đang xác nhận quy tắc miền, điều phối hay tích hợp với hệ thống ngoài?
2. **Đánh giá phụ thuộc:** nó có nhanh, xác định, cô lập và không có tác dụng phụ không?
3. **Dùng thật nếu phù hợp:** giữ value object, calculator và logic thuần thật để test chạy qua hành vi thực.
4. **Thay thế tại ranh giới:** dùng stub, fake hoặc mock cho mạng, database, thanh toán, email và các nguồn không ổn định.
5. **Cấu hình thay vì mock khi có thể:** dùng Clock.fixed, cấu hình bất biến hoặc random seed để giữ hành vi xác định.
6. **Chạy kiểm thử và quan sát:** xác nhận test thất bại vì hành vi chưa đúng, sau đó triển khai tối thiểu để đạt Green.
7. **Đánh giá lại sau refactor:** nếu test thất bại chỉ vì thay đổi cấu trúc nội bộ, xem xét liệu mock có đang ràng buộc quá chặt vào implementation không.

Việc chọn đối tượng thật hay test double không phải quyết định một lần cho cả lớp. Mỗi phụ thuộc cần được đánh giá theo hành vi cụ thể mà kiểm thử muốn xác nhận.

## Những lỗi thường gặp

- **Mock mọi dependency theo thói quen:** test mất đi logic thật của các đối tượng đơn giản và trở nên dài dòng.
- **Mock chính lớp đang kiểm tra:** assertion chỉ xác nhận dữ liệu cấu hình thay vì hành vi thực.
- **Dùng đối tượng thật có tác dụng phụ:** kiểm thử có thể gửi email, tạo giao dịch hoặc sửa dữ liệu dùng chung.
- **Dùng fake nhưng nghĩ đã kiểm tra tích hợp thật:** fake không xác nhận cấu hình, giao thức hoặc hành vi của hệ thống production.
- **Chia sẻ đối tượng thật mutable giữa các ca:** trạng thái của một test ảnh hưởng đến test khác.
- **Dùng mock để kiểm tra chi tiết nội bộ:** refactor có thể làm test hỏng dù hợp đồng không đổi.
- **Thay thế quá nhiều tầng:** không còn đường chạy thực tế nào giữa các thành phần cần kiểm tra.
- **Không mô phỏng nhánh lỗi:** chỉ cấu hình thành công khiến timeout, từ chối hoặc lỗi kết nối chưa được kiểm tra.

## Danh sách rà soát trước khi chọn đối tượng thay thế

- Đối tượng thật có chạy nhanh và cho kết quả xác định không?
- Nó có tránh I/O, trạng thái toàn cục và tác dụng phụ không mong muốn không?
- Logic của đối tượng có phải chính là hành vi đang cần kiểm tra không?
- Nếu dùng thật, mỗi ca có instance hoặc dữ liệu riêng không?
- Nếu thay thế, test double có nằm đúng ranh giới phụ thuộc không?
- Fake, stub hoặc mock có mô phỏng đúng hợp đồng cần thiết không?
- Assertion kiểm tra kết quả nghiệp vụ hoặc tương tác có ý nghĩa, không chỉ kiểm tra mock?
- Có cần một integration test riêng để xác nhận adapter hoặc dịch vụ thật không?
- Test có thể chạy riêng, lặp lại và không phụ thuộc thứ tự không?

Khi đối tượng thật đơn giản, nhanh và ổn định, dùng nó thường giúp kiểm thử ngắn gọn và kiểm tra đúng logic sản phẩm. Hãy dành test double cho những phụ thuộc khó kiểm soát như mạng, cơ sở dữ liệu, thời gian thực hoặc dịch vụ bên ngoài. Trong TDD, lựa chọn này giữ phần hành vi cần kiểm chứng ở trong đường chạy, đồng thời tạo ranh giới rõ ràng để kiểm thử nhận phản hồi nhanh và đáng tin cậy.
