# Đặc điểm của kiểm thử nhanh, độc lập, lặp lại được và tự xác định kết quả

Trong Test-Driven Development (TDD), kiểm thử là nguồn phản hồi chính trong từng vòng Red–Green–Refactor. Để phản hồi đó hữu ích, bộ kiểm thử cần chạy đủ nhanh để lập trình viên muốn chạy thường xuyên, hoạt động độc lập để một kiểm thử không làm sai kết quả của kiểm thử khác, cho cùng kết quả khi được chạy lại trong cùng điều kiện và tự xác định rõ đạt hay thất bại.

Bốn đặc điểm này hỗ trợ lẫn nhau. Kiểm thử chậm làm gián đoạn nhịp phát triển; kiểm thử phụ thuộc thứ tự khiến kết quả khó tin cậy; kiểm thử không lặp lại được tạo ra lỗi chập chờn; kiểm thử không tự xác định kết quả buộc người đọc phải xem log hoặc kiểm tra thủ công. Khi những vấn đề đó tích tụ, nhóm sẽ ít chạy test hơn và mất đi lợi ích phản hồi nhanh mà TDD cần.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao kiểm thử trong TDD cần nhanh, độc lập, lặp lại được và tự xác định kết quả.
- Nhận diện các nguồn gây chậm, phụ thuộc chéo, tính không xác định và kết quả kiểm thử mơ hồ.
- Dùng JUnit 5, fixture riêng và test double để tạo kiểm thử ổn định.
- Kiểm soát thời gian, dữ liệu, mạng và tài nguyên bên ngoài trong kiểm thử.
- Thiết kế assertion có ý nghĩa và tổ chức kiểm thử theo chi phí chạy phù hợp.
- Điều tra kiểm thử chập chờn mà không che giấu nguyên nhân gốc.

## 1. Bốn đặc điểm và vai trò trong TDD

| Đặc điểm | Ý nghĩa | Câu hỏi tự kiểm tra |
|---|---|---|
| Nhanh (Fast) | Cho kết quả trong thời gian ngắn để duy trì vòng phản hồi | Tôi có thể chạy test này thường xuyên mà không phải chờ lâu không? |
| Độc lập (Independent) | Có thể chạy riêng, chạy cùng suite hoặc đổi thứ tự mà kết quả không đổi | Test này có dựa vào dữ liệu hay trạng thái do test khác tạo ra không? |
| Lặp lại được (Repeatable) | Cùng mã, đầu vào và điều kiện kiểm soát sẽ cho cùng kết quả | Chạy lại test có thể tạo kết quả khác chỉ vì thời gian, mạng hoặc môi trường không? |
| Tự xác định kết quả (Self-validating) | Test tự đưa ra kết luận đạt hoặc thất bại bằng assertion rõ ràng | Công cụ có thể báo pass/fail mà không cần người đọc log để quyết định không? |

Các đặc điểm này thường được nhắc cùng nhau trong nguyên tắc FIRST. Một số cách trình bày FIRST còn có chữ T là Timely, nhấn mạnh việc viết kiểm thử đúng lúc, trước hoặc cùng lúc với mã sản phẩm. Bài này tập trung vào bốn đặc điểm trong tiêu đề; tính đúng lúc được liên hệ với quy trình TDD ở phần cuối.

## 2. Kiểm thử nhanh

Kiểm thử nhanh trả kết quả đủ sớm để lập trình viên có thể chạy nó sau một thay đổi nhỏ. Trong TDD, ta có thể chạy cùng một test nhiều lần: lần đầu để xác nhận Red, sau khi triển khai để xác nhận Green và sau mỗi bước Refactor để phát hiện hồi quy. Nếu mỗi lần chạy mất nhiều phút, nhịp làm việc bị ngắt quãng và người viết có xu hướng trì hoãn việc chạy test.

### Những nguyên nhân làm kiểm thử chậm

- Khởi tạo ứng dụng hoặc toàn bộ hệ thống khi chỉ cần kiểm tra một quy tắc nhỏ.
- Gọi API thật, truy cập mạng hoặc chờ dịch vụ bên ngoài.
- Kết nối cơ sở dữ liệu thật và tạo nhiều dữ liệu hơn mức cần thiết.
- Dùng `Thread.sleep` để chờ một khoảng thời gian cố định.
- Tạo fixture lớn, đọc nhiều file hoặc khởi động container cho mọi test.
- Chạy lặp lại các bước thiết lập chung mà có thể được chuẩn bị gọn hơn.

Không phải lúc nào việc dùng cơ sở dữ liệu hoặc dịch vụ thật cũng sai. Kiểm thử tích hợp cần xác nhận hợp đồng giữa các thành phần thực. Tuy nhiên, nếu mục tiêu là kiểm tra phép tính hoặc một quy tắc miền, gọi mạng và khởi động hạ tầng thường làm tăng thời gian mà không tăng bằng chứng cần thiết.

### Giữ test ở phạm vi nhỏ phù hợp

Để kiểm tra một phép tính thuần, hãy truyền đầu vào trực tiếp và xác nhận kết quả. Với dịch vụ cần một kho dữ liệu, có thể dùng fake chạy trong bộ nhớ. Với một API bên ngoài, stub có thể trả về phản hồi đã định trước để test tập trung vào cách dịch vụ xử lý kết quả đó.

Ví dụ, khi kiểm tra quy tắc phí giao hàng, ta không cần gọi cổng thanh toán hoặc cơ sở dữ liệu:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class ShippingFeeCalculatorTest {
    @Test
    void waivesFeeWhenSubtotalReachesThreshold() {
        ShippingFeeCalculator calculator = new ShippingFeeCalculator();

        BigDecimal fee = calculator.calculate(new BigDecimal("500000"));

        assertEquals(0, fee.compareTo(BigDecimal.ZERO));
    }
}
```

Test này tạo đối tượng nhỏ, gọi một phương thức và kiểm tra kết quả. Nó có thể chạy nhanh vì không cần tài nguyên bên ngoài. Nếu cần kiểm tra truy vấn cơ sở dữ liệu hoặc cấu hình HTTP, hãy có kiểm thử tích hợp ở phạm vi phù hợp để xác nhận những hợp đồng đó.

### Không đánh đổi bằng chứng để lấy tốc độ

Một test nhanh nhưng bỏ qua kết quả quan trọng không phải là test tốt. Không nên xóa assertion, bỏ trường hợp lỗi hoặc thay phụ thuộc bằng một stub luôn trả về thành công chỉ để rút ngắn thời gian. Hãy giữ mục tiêu kiểm tra, rồi giảm chi phí không cần thiết trong setup và phạm vi chạy.

Khi suite lớn, có thể tổ chức thành các nhóm theo chi phí:

| Nhóm | Phạm vi thường gặp | Cách sử dụng |
|---|---|---|
| Test đơn vị | Hàm, đối tượng miền hoặc dịch vụ với phụ thuộc giả | Chạy liên tục khi phát triển và trong mỗi vòng TDD |
| Test tích hợp | Cơ sở dữ liệu, message broker, file hoặc API thật trong môi trường kiểm soát | Chạy sau thay đổi liên quan và trong pipeline phù hợp |
| Test đầu-cuối | Luồng người dùng qua nhiều thành phần | Chạy ít hơn vì thiết lập và thực thi thường tốn kém |

Đây là cách tổ chức theo chi phí và mục tiêu, không phải quy tắc cứng về số lượng. Hãy ưu tiên nhiều test nhanh cho quy tắc nhỏ và đủ test tích hợp/đầu-cuối để bảo vệ các ranh giới quan trọng.

## 3. Kiểm thử độc lập

Một kiểm thử độc lập có thể chạy một mình hoặc trong bất kỳ thứ tự nào mà vẫn cho kết quả đúng. Nó tự chuẩn bị dữ liệu cần thiết, quản lý tài nguyên của mình và không dựa vào tác động chưa được khai báo từ test khác.

### Dấu hiệu của sự phụ thuộc giữa các test

- Test B chỉ đạt nếu test A chạy trước vì A tạo dữ liệu dùng chung.
- Một test thay đổi biến `static` hoặc singleton khiến test sau nhận trạng thái khác.
- Nhiều test ghi vào cùng một bản ghi, file hoặc cổng mạng.
- Test phụ thuộc vào thứ tự phần tử khi dữ liệu thực tế không đảm bảo thứ tự.
- Test dùng chung một đối tượng mutable được khai báo ở `@BeforeAll`.
- Một test không dọn dữ liệu hoặc tài nguyên sau khi chạy.

Khi test phụ thuộc nhau, chạy riêng có thể đạt nhưng chạy cả suite lại thất bại. Chạy song song còn có thể làm lỗi xuất hiện thường xuyên hơn vì các test tranh chấp tài nguyên.

### Tạo fixture riêng cho mỗi test

Fixture là dữ liệu và đối tượng chuẩn bị để thực hiện kiểm thử. Với các đối tượng có trạng thái, nên tạo instance mới cho từng test, thường thông qua `@BeforeEach` hoặc trực tiếp trong phương thức test. Ví dụ:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class CartTest {
    private Cart cart;

    @BeforeEach
    void setUp() {
        cart = new Cart();
    }

    @Test
    void startsEmpty() {
        assertEquals(0, cart.itemCount());
    }

    @Test
    void addingItemChangesItemCount() {
        cart.add(new Item("BOOK-1"));

        assertEquals(1, cart.itemCount());
    }
}
```

Mỗi test nhận một `Cart` mới. Test `addingItemChangesItemCount` không cần chạy sau `startsEmpty`, và kết quả của test này không làm thay đổi dữ liệu của test kia.

Không nên đặt trạng thái có thể thay đổi vào `@BeforeAll` chỉ để tránh tạo lại fixture. `@BeforeAll` phù hợp với tài nguyên thực sự dùng chung và không bị test làm thay đổi, chẳng hạn khởi tạo một cấu hình bất biến. Nếu tài nguyên dùng chung có trạng thái, cần có cơ chế cô lập hoặc khôi phục rõ ràng.

### Cô lập dữ liệu và tài nguyên

Nếu test dùng cơ sở dữ liệu, hãy tạo dữ liệu riêng cho từng test hoặc dùng transaction được rollback sau test. Nếu test ghi file, hãy dùng thư mục tạm riêng. JUnit 5 cung cấp `@TempDir` để cấp thư mục tạm cho test:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ReportWriterTest {
    @TempDir
    Path tempDirectory;

    @Test
    void createsReportFile() throws Exception {
        Path report = tempDirectory.resolve("report.txt");

        new ReportWriter().write(report, "Monthly summary");

        assertTrue(Files.exists(report));
    }
}
```

JUnit quản lý vòng đời thư mục tạm cho test. Mỗi test có vùng làm việc riêng, tránh va chạm với file do test khác tạo. Trong một test thực tế, có thể xác nhận thêm nội dung file nếu nội dung là một phần của hợp đồng.

Với test double, tạo stub hoặc fake riêng cho từng test để mỗi test điều khiển được phản hồi và trạng thái của phụ thuộc. Tránh dùng một mock toàn cục mà các test cùng thay đổi cấu hình.

### Không dựa vào thứ tự chạy

JUnit không đảm bảo thứ tự test theo thứ tự khai báo trong mọi cấu hình. Đừng dùng thứ tự để truyền trạng thái từ test này sang test khác. Nếu cần kiểm tra một chuỗi hành động, hãy đặt toàn bộ chuỗi trong cùng một test có mục đích rõ ràng hoặc tạo một test tích hợp mô tả quy trình đó.

Một cách kiểm tra hữu ích là chạy test riêng, chạy cả lớp, đổi thứ tự hoặc bật thực thi song song khi dự án hỗ trợ. Nếu kết quả thay đổi, hãy tìm trạng thái dùng chung hoặc tài nguyên chưa được cô lập.

## 4. Kiểm thử lặp lại được

Kiểm thử lặp lại được cho cùng kết quả khi mã, đầu vào và các điều kiện được kiểm soát không thay đổi. Một test không nên phụ thuộc ngẫu nhiên vào thời điểm chạy, dữ liệu trực tuyến, múi giờ máy hoặc thứ tự ngẫu nhiên không được cố định.

Tính lặp lại không có nghĩa là mọi test phải giả lập toàn bộ môi trường. Kiểm thử tích hợp vẫn có thể dùng cơ sở dữ liệu hoặc dịch vụ thật, nhưng cần tạo môi trường và dữ liệu có thể tái tạo, kiểm soát phiên bản và quản lý trạng thái. Mục tiêu là hiểu điều kiện nào ảnh hưởng kết quả và giữ chúng ổn định đủ để chẩn đoán.

### Kiểm soát thời gian

Một lỗi thường gặp là gọi trực tiếp `Instant.now()` hoặc `LocalDate.now()` trong logic đang kiểm thử. Kết quả có thể đổi theo thời điểm chạy, đặc biệt ở ranh giới hết hạn. Hãy đưa nguồn thời gian qua `Clock` để test có thể dùng đồng hồ cố định.

Mã sản phẩm:

```java
import java.time.Clock;
import java.time.Instant;

public final class ExpirationPolicy {
    private final Clock clock;

    public ExpirationPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}
```

Kiểm thử:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class ExpirationPolicyTest {
    private static final Instant NOW = Instant.parse("2026-06-01T10:00:00Z");

    @Test
    void isNotExpiredBeforeDeadline() {
        Clock clock = Clock.fixed(NOW, ZoneOffset.UTC);
        ExpirationPolicy policy = new ExpirationPolicy(clock);

        assertFalse(policy.isExpired(NOW.plusSeconds(1)));
    }

    @Test
    void isExpiredAtDeadline() {
        Clock clock = Clock.fixed(NOW, ZoneOffset.UTC);
        ExpirationPolicy policy = new ExpirationPolicy(clock);

        assertTrue(policy.isExpired(NOW));
    }
}
```

Đồng hồ cố định khiến hai test không thay đổi theo thời gian thực. Ví dụ cũng làm rõ quy tắc tại đúng hạn: vì `isExpired` trả về true khi thời điểm hiện tại bằng `expiresAt`. Nếu nghiệp vụ quy định chỉ hết hạn sau thời điểm đó, cần đổi toán tử và ví dụ kiểm thử tương ứng.

### Kiểm soát số ngẫu nhiên

Nếu mã sử dụng số ngẫu nhiên, hãy tiêm nguồn sinh số hoặc truyền seed cố định trong test. Khi đó, test có thể tái tạo cùng chuỗi giá trị. Không nên kiểm tra một kết quả cụ thể từ bộ sinh ngẫu nhiên thật mà không kiểm soát seed.

Với thuật toán có tính ngẫu nhiên, có thể cần hai loại kiểm thử: kiểm thử đơn vị xác nhận cách xử lý khi nguồn ngẫu nhiên trả về một chuỗi giá trị đã biết; kiểm thử thống kê riêng để đánh giá phân phối hoặc tính chất xác suất. Kiểm thử thống kê không nên được dùng làm bằng chứng duy nhất cho một quy tắc xác định.

### Kiểm soát mạng và dịch vụ bên ngoài

API thật có thể chậm, gián đoạn, giới hạn tốc độ hoặc trả dữ liệu thay đổi. Nếu mục tiêu là kiểm tra cách dịch vụ xử lý phản hồi, hãy dùng stub với các kết quả được định trước:

```java
interface PaymentGateway {
    PaymentResult charge(String orderId, long amountInCents);
}

final class StubPaymentGateway implements PaymentGateway {
    private final PaymentResult result;

    StubPaymentGateway(PaymentResult result) {
        this.result = result;
    }

    @Override
    public PaymentResult charge(String orderId, long amountInCents) {
        return result;
    }
}
```

Test có thể cung cấp một kết quả `APPROVED` hoặc `DECLINED` để kiểm tra từng nhánh. Các kiểm thử tích hợp riêng sẽ xác nhận adapter giao tiếp với cổng thanh toán thật trong môi trường thử nghiệm được kiểm soát. Đừng dùng stub để kết luận rằng kết nối thật đang hoạt động; mỗi loại test chứng minh một hợp đồng khác nhau.

### Kiểm soát locale, múi giờ và dữ liệu

Định dạng ngày, số thập phân và chữ có thể khác theo locale. Nếu quy tắc phụ thuộc một locale cụ thể, truyền locale đó rõ ràng. Nếu logic xử lý thời điểm, ưu tiên `Instant` hoặc timezone đã chỉ định thay cho timezone mặc định của máy. Dữ liệu test nên được khai báo trong test hoặc fixture có phiên bản, tránh phụ thuộc một bản ghi có thể bị người khác chỉnh sửa.

## 5. Kiểm thử tự xác định kết quả

Kiểm thử tự xác định kết quả (self-validating) tự đưa ra kết luận đạt hoặc thất bại bằng các xác nhận có thể thực thi. Người chạy không cần đọc log, nhìn giao diện hoặc so sánh thủ công để biết kết quả đúng hay sai.

Một test tự xác định cần có:

- Hành động hoặc thao tác cần kiểm tra.
- Một hoặc nhiều kết quả mong đợi được diễn đạt bằng assertion.
- Phạm vi xác nhận đủ để phân biệt hành vi đúng và sai.
- Thông báo thất bại hữu ích để người đọc biết điều kiện nào không đạt.

Ví dụ, test sau đây không tự xác định hành vi vì nó chỉ gọi phương thức:

```java
@Test
void calculatesShippingFee() {
    calculator.calculate(new BigDecimal("100000"));
}
```

Nếu phương thức trả về sai giá trị nhưng không ném ngoại lệ, test vẫn đạt. Hãy xác nhận kết quả:

```java
@Test
void chargesStandardFeeBelowThreshold() {
    BigDecimal fee = calculator.calculate(new BigDecimal("100000"));

    assertEquals(0, fee.compareTo(new BigDecimal("30000")),
            "Orders below the threshold should pay the standard fee");
}
```

Assertion kiểm tra đúng hành vi và thông báo giải thích quy tắc. Nếu test thất bại, JUnit hiển thị giá trị thực tế và vị trí xác nhận.

### Chọn assertion theo hợp đồng

| Kết quả cần xác nhận | Assertion JUnit thường dùng |
|---|---|
| Giá trị bằng kỳ vọng | `assertEquals(expected, actual)` |
| Điều kiện đúng/sai | `assertTrue(condition)`, `assertFalse(condition)` |
| Giá trị null hoặc không null | `assertNull(value)`, `assertNotNull(value)` |
| Ngoại lệ được quy định | `assertThrows(ExpectedException.class, action)` |
| Nhiều điều kiện liên quan cần báo cùng lượt | `assertAll(...)` |
| Nội dung hoặc phần tử có trong collection | `assertTrue`, `assertIterableEquals` hoặc assertion phù hợp với kiểu dữ liệu |

Đừng dùng `assertNotNull` như bằng chứng đầy đủ khi hợp đồng quy định một giá trị cụ thể. Đừng bắt bất kỳ ngoại lệ nào chỉ để test đạt nếu yêu cầu quy định một loại lỗi cụ thể. Assertion phải phản ánh điều mà bên sử dụng được quyền kỳ vọng.

### Xác nhận tác động có ý nghĩa

Một số hành vi không thể xác nhận chỉ bằng giá trị trả về. Ví dụ, khi dịch vụ gửi yêu cầu hoàn tiền, ta có thể dùng mock để xác nhận yêu cầu được gửi với mã giao dịch và số tiền đúng. Nếu kết quả cần kiểm tra là trạng thái đơn hàng, hãy đọc trạng thái qua giao diện công khai hoặc repository fake. Tránh xác nhận các lời gọi nội bộ không có ý nghĩa đối với hợp đồng.

### Tránh kiểm tra thủ công và assertion yếu

Những cách làm sau làm giảm tính tự xác định:

- Chạy chương trình rồi yêu cầu người kiểm thử nhìn màn hình để quyết định có đúng không.
- Chỉ in giá trị ra console mà không có assertion.
- Chỉ xác nhận test không ném ngoại lệ dù kết quả có thể sai.
- Dùng assertion quá rộng, chẳng hạn chỉ kiểm tra danh sách không rỗng trong khi yêu cầu một phần tử cụ thể.
- Bỏ qua lỗi bằng cách bắt ngoại lệ tổng quát và không xác nhận nội dung.

Với giao diện, ảnh chụp có thể là một bằng chứng bổ sung, nhưng vẫn nên có assertion tự động cho trạng thái, nội dung hoặc thuộc tính quan trọng. Nếu việc đánh giá hình ảnh cần con người, hãy xác định rõ phần đó là đánh giá thủ công và không coi nó là một test tự xác định hoàn toàn.

## 6. Kết hợp bốn đặc điểm trong một kiểm thử

Bốn đặc điểm không phải bốn bước riêng biệt. Một test được thiết kế tốt có thể đáp ứng chúng cùng lúc. Ví dụ kiểm tra chính sách hết hạn ở trên:

- **Nhanh:** tạo `Clock.fixed` và đối tượng trong bộ nhớ, không gọi dịch vụ thật.
- **Độc lập:** mỗi test tự tạo đồng hồ và đối tượng policy riêng.
- **Lặp lại được:** thời điểm được cố định, không phụ thuộc thời gian chạy thực tế.
- **Tự xác định:** `assertTrue` hoặc `assertFalse` kiểm tra trực tiếp kết quả.

Khi một test không đạt một đặc điểm, hãy xác định chi phí và rủi ro thực tế. Một kiểm thử tích hợp chậm có thể cần thiết để xác nhận giao dịch cơ sở dữ liệu. Một test kiểm tra nhiều thành phần có thể dùng tài nguyên dùng chung được quản lý. Điều quan trọng là giới hạn phạm vi phụ thuộc, làm cho điều kiện chạy rõ ràng và giữ kết quả có thể diễn giải.

## 7. Điều tra kiểm thử chập chờn

Kiểm thử chập chờn (flaky test) là test có cùng mã nhưng kết quả thay đổi giữa các lần chạy trong điều kiện tưởng như giống nhau. Nó thường vi phạm một hoặc nhiều đặc điểm: phụ thuộc thời gian khiến kết quả không lặp lại, chia sẻ dữ liệu làm mất tính độc lập, hoặc chờ dịch vụ khiến test chậm và không ổn định.

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Chỉ thất bại khi chạy cả suite | Dữ liệu hoặc trạng thái dùng chung | Chạy riêng từng test, kiểm tra fixture và cleanup |
| Lúc đạt lúc thất bại quanh thời điểm hết hạn | Dùng đồng hồ thật | Tiêm `Clock` và cố định thời điểm trong test |
| Thỉnh thoảng timeout | Mạng, tải máy, đồng bộ hoặc chờ cố định | Thay phụ thuộc mạng bằng stub ở test đơn vị; chờ theo điều kiện có timeout ở test bất đồng bộ |
| Khác kết quả theo thứ tự chạy | Test dựa vào tác động của test trước | Tạo dữ liệu riêng và không truyền trạng thái giữa các test |
| Khác kết quả trên máy khác | Locale, timezone, phiên bản runtime hoặc dữ liệu môi trường | Khai báo rõ cấu hình và cố định điều kiện liên quan |
| Test song song ghi đè file hoặc bản ghi | Tài nguyên dùng chung không được cô lập | Dùng tên hoặc thư mục riêng, transaction và cleanup |

Đừng chữa flaky test bằng cách chạy lại cho đến khi xanh, tăng timeout vô hạn hoặc bỏ test khỏi suite mà không điều tra. Retry có thể hữu ích trong một số kiểm thử phân tán để đo khả năng phục hồi, nhưng không thay thế việc tìm nguyên nhân khi một test xác nhận hành vi xác định.

Một quy trình điều tra ngắn:

1. Ghi lại test, lệnh chạy, môi trường và log đầy đủ.
2. Chạy test riêng nhiều lần để xác định nó có tự thất bại hay chỉ thất bại trong suite.
3. Chạy cả lớp hoặc suite với thứ tự khác nếu công cụ hỗ trợ.
4. Kiểm tra thời gian, ngẫu nhiên, mạng, dữ liệu dùng chung và tài nguyên không được dọn dẹp.
5. Cô lập nguồn không xác định bằng fixture mới, test double hoặc cấu hình rõ ràng.
6. Chạy lại test đơn lẻ và suite liên quan để xác nhận bản sửa.

Nếu lỗi chỉ xảy ra trong hệ thống phân tán thật, cần giữ một số kiểm thử tích hợp để quan sát hành vi đó. Hãy ghi nhận điều kiện và giới hạn của test thay vì giả vờ rằng một stub có thể chứng minh mọi thứ về môi trường thật.

## 8. Viết test đúng lúc và duy trì phản hồi trong TDD

Một số tài liệu dùng chữ T trong FIRST để chỉ Timely: viết test đúng lúc, thường là trước khi triển khai hành vi theo TDD. Việc viết test sớm buộc nhóm làm rõ kỳ vọng trước khi bị ảnh hưởng bởi cách cài đặt hiện tại. Sau khi test đạt, mỗi lần Refactor đều có thể chạy lại để kiểm tra rằng hợp đồng vẫn được giữ.

Một vòng làm việc phù hợp:

1. Chọn một hành vi nhỏ và viết test tự xác định kết quả.
2. Chạy test để xác nhận nó đỏ vì hành vi chưa được triển khai.
3. Viết mã tối thiểu để test xanh.
4. Chạy test liên quan và suite nhanh.
5. Refactor từng bước nhỏ, chạy lại test sau thay đổi.
6. Chạy kiểm thử tích hợp phù hợp khi thay đổi chạm đến ranh giới dữ liệu, mạng hoặc hệ thống bên ngoài.

Nếu test đỏ vì thiếu cấu hình hoặc dịch vụ chưa sẵn sàng, đó chưa phải tín hiệu Red của hành vi. Nếu test xanh chỉ vì không có assertion, nó chưa bảo vệ được hợp đồng. Chất lượng của phản hồi quan trọng hơn màu xanh hoặc đỏ hiển thị trên công cụ.

## 9. Checklist đánh giá một kiểm thử

Trước khi thêm test vào suite, hãy kiểm tra:

- [ ] Test chỉ thiết lập những phụ thuộc cần thiết cho hành vi đang kiểm tra.
- [ ] Test hoàn thành đủ nhanh để được chạy thường xuyên ở phạm vi phù hợp.
- [ ] Test tự tạo dữ liệu và trạng thái cần thiết.
- [ ] Test có thể chạy riêng và không dựa vào thứ tự test khác.
- [ ] Tài nguyên như file, kết nối và dữ liệu được cô lập hoặc dọn dẹp.
- [ ] Thời gian, ngẫu nhiên, locale và timezone được kiểm soát khi ảnh hưởng kết quả.
- [ ] Phụ thuộc bên ngoài được thay thế bằng test double khi mục tiêu là logic nội bộ.
- [ ] Test có assertion cụ thể cho kết quả hoặc tác động theo hợp đồng.
- [ ] Thông báo thất bại giúp xác định hành vi nào không đạt.
- [ ] Test không cần người đọc log hoặc nhìn giao diện để quyết định pass/fail.
- [ ] Test đã được chạy lại sau thay đổi và cho kết quả ổn định.

Kiểm thử nhanh, độc lập, lặp lại được và tự xác định kết quả tạo nên nền tảng đáng tin cậy cho TDD. Khi bộ kiểm thử có những đặc điểm này, lập trình viên có thể nhận phản hồi sớm, sửa lỗi đúng nơi và tái cấu trúc với sự tự tin rằng các hành vi đã xác nhận vẫn được bảo vệ.
