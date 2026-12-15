# Vì sao kiểm thử trước có thể dẫn dắt thiết kế và tạo phản hồi sớm

Test-Driven Development (TDD) là cách phát triển phần mềm trong đó mỗi thay đổi bắt đầu bằng một kiểm thử nhỏ mô tả hành vi mong muốn. Ta viết test trước, chạy để xác nhận test thất bại, viết lượng mã vừa đủ để test thành công, rồi cải thiện cấu trúc khi các test vẫn xanh. Chu trình này thường được gọi là **Red–Green–Refactor**.

Kiểm thử trước giúp làm rõ yêu cầu ngay khi bắt đầu một thay đổi. Khi phải viết một ví dụ có đầu vào và kết quả mong đợi, ta cần quyết định thành phần sẽ được gọi như thế nào, trường hợp nào được chấp nhận và lỗi nào phải được báo. Test vì thế vừa kiểm tra hành vi, vừa đưa ra phản hồi về thiết kế của giao diện mà mã khác sẽ sử dụng. Nếu test nhỏ, độc lập và chạy nhanh, lỗi được phát hiện ngay sau thay đổi liên quan, khi nguyên nhân còn dễ nhận ra.

TDD không bảo đảm chương trình không còn lỗi và cũng không tự động tạo ra kiến trúc tốt. Giá trị của nó đến từ vòng phản hồi ngắn, các quyết định hành vi rõ ràng và việc thường xuyên giữ mã ở trạng thái có thể kiểm chứng.

## 1. Kiểm thử trước tạo phản hồi sớm như thế nào?

Một yêu cầu như “đơn hàng đủ điều kiện được miễn phí vận chuyển” còn có nhiều điểm chưa rõ: giá trị tối thiểu là bao nhiêu, đơn hàng đúng bằng ngưỡng được xử lý thế nào, giá trị âm có hợp lệ không? Khi chuyển yêu cầu thành test, những câu hỏi này phải được giải quyết bằng ví dụ cụ thể.

Test cho phản hồi ở nhiều thời điểm:

- **Trước khi viết mã:** test giúp phát hiện yêu cầu mơ hồ, thiếu trường hợp biên hoặc giao diện khó sử dụng.
- **Ngay sau một thay đổi nhỏ:** test chỉ ra hành vi nào chưa đúng mà không cần khởi động toàn bộ ứng dụng hoặc thao tác thủ công qua giao diện.
- **Trong lúc cải thiện cấu trúc:** bộ test xác nhận việc đổi tên, tách hàm hoặc thay cách tổ chức mã không làm thay đổi hành vi đã cam kết.
- **Khi sửa lỗi về sau:** test hồi quy giữ lại ví dụ từng gây lỗi, giúp phát hiện nếu lỗi xuất hiện trở lại.

Phản hồi chỉ thực sự nhanh khi test có thời gian chạy ngắn và kết quả ổn định. Một unit test chạy trong bộ nhớ thường phù hợp để kiểm tra quy tắc nghiệp vụ. Các kiểm thử cần cơ sở dữ liệu, mạng hoặc dịch vụ thật vẫn quan trọng, nhưng nên được tổ chức ở tầng tích hợp phù hợp để không làm chậm mọi vòng Red–Green–Refactor.

## 2. Chu trình Red–Green–Refactor

Red–Green–Refactor là một chu trình ngắn, lặp lại cho từng hành vi nhỏ:

1. **Red — viết test thất bại.** Chọn một hành vi cụ thể, viết test thể hiện kết quả mong đợi và chạy test. Test phải thất bại vì hành vi chưa được cài đặt hoặc kết quả chưa đúng. Một lỗi biên dịch do viết sai tên lớp hay import không phải bằng chứng đủ tốt cho bước Red; hãy sửa lỗi test để có thể quan sát thất bại ở assertion mong đợi.
2. **Green — làm test thành công.** Viết lượng mã sản phẩm ít nhất có thể để đáp ứng test. Tập trung vào hành vi đang được yêu cầu, chưa vội xây dựng các tùy chọn hoặc tầng trừu tượng chưa cần thiết. Chạy lại test liên quan và các test hiện có.
3. **Refactor — cải thiện cấu trúc.** Khi test đang xanh, làm mã dễ đọc và dễ thay đổi hơn: đặt tên rõ, loại bỏ lặp, chia trách nhiệm hợp lý hoặc làm rõ ranh giới phụ thuộc. Không cố ý thêm hành vi mới trong bước này. Chạy lại test để xác nhận hành vi vẫn được giữ nguyên.

```mermaid
flowchart LR
    A[Chọn một hành vi nhỏ] --> B[RED: viết test và xác nhận thất bại]
    B --> C[GREEN: viết mã tối thiểu để test đạt]
    C --> D[REFACTOR: cải thiện cấu trúc]
    D --> E[Chạy lại test liên quan và bộ test]
    E --> A
```

Không nên bỏ qua việc quan sát kết quả ở từng bước. Nếu test mới vừa thêm đã xanh ngay, có thể hành vi đã tồn tại, test chưa thực sự kiểm tra điều cần kiểm tra hoặc test đang dùng dữ liệu không tạo ra khác biệt. Nếu test đỏ vì lỗi không liên quan, cần sửa nguyên nhân đó rồi chạy lại để biết chính xác điều gì đang thất bại.

## 3. Ví dụ TDD với Java và JUnit 5

Giả sử hệ thống cần tính phí vận chuyển theo tổng tiền hàng, với quy tắc:

- Tổng tiền từ 500.000 đồng trở lên được miễn phí vận chuyển.
- Tổng tiền nhỏ hơn ngưỡng phải trả 30.000 đồng.
- Tổng tiền âm là dữ liệu không hợp lệ.

Ta dùng `long` để biểu diễn số đồng nguyên trong ví dụ này, tránh sai số số thực khi tính tiền. Trong dự án thực tế, hãy dùng kiểu dữ liệu và quy tắc làm tròn đã được thống nhất cho nghiệp vụ.

### Bước Red: mô tả hành vi đầu tiên

Bắt đầu bằng một test cho đơn hàng ngay dưới ngưỡng miễn phí:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeeCalculatorTest {

    @Test
    void chargesStandardFeeBelowFreeShippingThreshold() {
        ShippingFeeCalculator calculator = new ShippingFeeCalculator();

        assertEquals(30_000L, calculator.calculate(499_999L));
    }
}
```

Để test có thể biên dịch và chạy, có thể tạo một lớp tối thiểu với kết quả tạm thời:

```java
final class ShippingFeeCalculator {
    long calculate(long subtotal) {
        return 0L;
    }
}
```

Khi chạy test, JUnit báo kết quả thực tế là `0` trong khi kết quả mong đợi là `30_000`. Đây là thất bại có ý nghĩa: test đã gọi được phương thức và assertion chỉ ra hành vi còn thiếu.

### Bước Green: cài đặt hành vi đầu tiên

Thay phần thân tạm thời bằng logic đáp ứng test đầu tiên:

```java
final class ShippingFeeCalculator {
    private static final long FREE_SHIPPING_THRESHOLD = 500_000L;
    private static final long STANDARD_FEE = 30_000L;

    long calculate(long subtotal) {
        return subtotal >= FREE_SHIPPING_THRESHOLD ? 0L : STANDARD_FEE;
    }
}
```

Chạy lại test đầu tiên. Khi assertion thành công, ta có bằng chứng cho hành vi dưới ngưỡng. Chưa cần thêm cấu hình nhiều mức phí, hệ thống khuyến mãi hay một bộ máy chính sách tổng quát nếu yêu cầu hiện tại chưa đòi hỏi.

### Mở rộng test để kiểm tra ranh giới

Tiếp theo, thêm các ví dụ ở hai phía ngưỡng và trường hợp dữ liệu không hợp lệ. JUnit 5 hỗ trợ `@ParameterizedTest` và `@CsvSource` để kiểm tra nhiều bộ dữ liệu với cùng một quy tắc:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ShippingFeeCalculatorTest {
    private final ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    @ParameterizedTest
    @CsvSource({
        "0, 30000",
        "499999, 30000",
        "500000, 0",
        "500001, 0"
    })
    void calculatesFeeAtAndAroundFreeShippingThreshold(
            long subtotal, long expectedFee) {
        assertEquals(expectedFee, calculator.calculate(subtotal));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(
            IllegalArgumentException.class,
            () -> calculator.calculate(-1L)
        );
    }
}
```

Các test mới xác nhận cả giá trị đúng tại ngưỡng lẫn hai phía của ngưỡng. Nếu điều kiện trong mã bị đổi nhầm từ `>=` thành `>`, test tại `500000` sẽ phát hiện sai khác. Test dữ liệu âm xác nhận hợp đồng đầu vào bằng loại ngoại lệ được công bố.

Test dữ liệu âm sẽ thất bại với phiên bản Green đầu tiên vì `-1` vẫn nhận phí tiêu chuẩn. Đây là phản hồi mới dẫn đến thay đổi tiếp theo: kiểm tra đầu vào trước khi tính phí. Sau khi thêm điều kiện này, lớp sản phẩm hoàn chỉnh là:

```java
final class ShippingFeeCalculator {
    private static final long FREE_SHIPPING_THRESHOLD = 500_000L;
    private static final long STANDARD_FEE = 30_000L;

    long calculate(long subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("Subtotal must not be negative");
        }

        return subtotal >= FREE_SHIPPING_THRESHOLD ? 0L : STANDARD_FEE;
    }
}
```

Trong dự án Gradle, cấu hình test cần có JUnit Jupiter và bật nền tảng JUnit 5; ví dụ dưới đây giả định phiên bản thư viện đã được quản lý bằng version catalog hoặc BOM:

```groovy
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter")
}

tasks.test {
    useJUnitPlatform()
}
```

### Bước Refactor: cải thiện mà vẫn giữ hành vi

Sau khi các test đều xanh, có thể giữ ngưỡng và phí tiêu chuẩn dưới dạng hằng số có tên rõ ràng như ví dụ trên. Nếu logic tính phí bắt đầu có nhiều nhánh theo vùng giao hàng, loại khách hàng hoặc khối lượng, test có thể cho thấy phương thức đang gánh quá nhiều trách nhiệm. Khi đó, hãy tách phần chính sách phù hợp hoặc đưa cấu hình vào một thành phần riêng, từng bước và có test xác nhận.

Không phải cứ có thể tạo thêm interface, factory hay strategy là nên tạo. Refactor tốt làm rõ cấu trúc cần thiết cho yêu cầu hiện tại, đồng thời giữ cho test dễ hiểu. Nếu chỉ thay đổi tên biến hoặc tách một biểu thức đơn giản, không cần bổ sung tầng kiến trúc mới.

## 4. Vì sao test trước có thể dẫn dắt thiết kế?

Khi viết test trước, người phát triển đứng ở vị trí của thành phần sử dụng chức năng. Điều này tạo ra một số tác động thiết kế hữu ích:

- **Làm rõ giao diện công khai.** Test phải tạo đối tượng, gọi phương thức và kiểm tra kết quả. Nếu cần quá nhiều bước hoặc phải truy cập trạng thái nội bộ, API có thể đang khó sử dụng.
- **Khuyến khích trách nhiệm rõ ràng.** Một test tập trung vào một hành vi giúp nhận ra lớp hoặc phương thức đang làm quá nhiều việc. Tách trách nhiệm hợp lý thường làm cả mã sản phẩm lẫn test đơn giản hơn.
- **Làm lộ phụ thuộc.** Nếu test phải kết nối mạng, chờ đồng hồ thật hoặc khởi động toàn bộ hệ thống chỉ để kiểm tra một quy tắc, logic nghiệp vụ có thể đang gắn chặt với hạ tầng.
- **Khuyến khích phụ thuộc tường minh.** Truyền repository, cổng thanh toán hoặc đồng hồ qua constructor giúp người đọc thấy một thành phần cần gì và giúp test thay thế phụ thuộc đó bằng bản giả lập.
- **Giữ thiết kế hướng tới hành vi.** Test nên kiểm tra kết quả quan sát được qua giao diện công khai. Khi test phụ thuộc vào trường private, thứ tự gọi hàm nội bộ hoặc cấu trúc lớp cụ thể, một refactor không đổi hành vi cũng có thể làm test hỏng.

Test khó viết có thể là tín hiệu về thiết kế, nhưng không phải lúc nào cũng chứng minh thiết kế sai. Một quy trình nghiệp vụ vốn phức tạp có thể cần nhiều dữ liệu chuẩn bị. Hãy xem xét liệu sự phức tạp đến từ quy tắc nghiệp vụ thật hay từ phụ thuộc ẩn, trạng thái dùng chung và trách nhiệm bị trộn lẫn.

## 5. Xử lý phụ thuộc bằng test double

Một thành phần thường phụ thuộc vào cơ sở dữ liệu, dịch vụ bên ngoài, hệ thống tệp, đồng hồ hoặc bộ sinh số ngẫu nhiên. Gọi các phụ thuộc thật trong mọi unit test khiến test chậm, khó lặp lại và dễ thất bại do môi trường. **Test double** là đối tượng thay thế được dùng trong test để kiểm soát hoặc quan sát một phụ thuộc.

Ví dụ, dịch vụ lập hóa đơn cần tỷ giá. Ta đưa việc lấy tỷ giá qua một interface:

```java
import java.math.BigDecimal;
import java.util.Objects;

interface ExchangeRateProvider {
    BigDecimal vndPerUnit(String currency);
}

final class InvoiceService {
    private final ExchangeRateProvider exchangeRates;

    InvoiceService(ExchangeRateProvider exchangeRates) {
        this.exchangeRates = Objects.requireNonNull(exchangeRates);
    }

    BigDecimal totalInVnd(BigDecimal amount, String currency) {
        return amount.multiply(exchangeRates.vndPerUnit(currency));
    }
}
```

Trong unit test, có thể truyền vào một stub trả về tỷ giá cố định:

```java
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;

import static org.junit.jupiter.api.Assertions.assertEquals;

class InvoiceServiceTest {

    @Test
    void calculatesTotalUsingProvidedExchangeRate() {
        ExchangeRateProvider fixedRate = currency -> {
            assertEquals("USD", currency);
            return new BigDecimal("25.0");
        };
        InvoiceService service = new InvoiceService(fixedRate);

        BigDecimal actual = service.totalInVnd(
            new BigDecimal("10.0"), "USD");

        assertEquals(0, new BigDecimal("250.0").compareTo(actual));
    }
}
```

Test không cần gọi dịch vụ tỷ giá bên ngoài. Nó kiểm soát được dữ liệu trả về, chạy nhanh và có kết quả lặp lại. Ví dụ rút gọn này chỉ minh họa việc thay thế phụ thuộc; hệ thống tiền tệ thực tế còn phải quy định độ chính xác, scale và cách làm tròn.

Các dạng test double thường gặp:

| Dạng | Mục đích | Ví dụ |
|---|---|---|
| Dummy | Cung cấp một giá trị để truyền vào nhưng test không dùng đến nó. | Một đối tượng tham số bắt buộc trong hàm tạo. |
| Stub | Trả về dữ liệu định trước để kiểm tra kết quả của thành phần đang test. | `ExchangeRateProvider` luôn trả về tỷ giá cố định. |
| Fake | Có triển khai đơn giản nhưng hoạt động được trong phạm vi test. | Repository lưu dữ liệu trong một `Map` thay cho cơ sở dữ liệu. |
| Mock | Ghi nhận hoặc xác minh tương tác được kỳ vọng. | Xác nhận cổng thanh toán được gọi với số tiền cần thu. |

Mock hữu ích khi tương tác là một phần của hợp đồng, chẳng hạn phải gửi thông báo sau khi đơn hàng được xác nhận. Không nên mock mọi lớp hoặc xác minh mọi lời gọi nội bộ. Nếu test chỉ quan tâm kết quả nghiệp vụ, một stub hoặc fake thường ít ràng buộc hơn. Dùng mock quá mức khiến test phụ thuộc vào cách cài đặt và làm refactor trở nên khó khăn.

Một số phụ thuộc thường cần được kiểm soát riêng:

- **Thời gian:** truyền `java.time.Clock` vào thành phần cần đọc thời gian; trong test dùng `Clock.fixed(...)` để tạo thời điểm xác định.
- **Dữ liệu lưu trữ:** dùng fake repository trong unit test và kiểm thử adapter với cơ sở dữ liệu thật ở tầng tích hợp.
- **Mạng và dịch vụ bên ngoài:** dùng stub hoặc mock để mô phỏng phản hồi thành công, lỗi và timeout; có kiểm thử tích hợp riêng cho cấu hình kết nối thật.
- **Ngẫu nhiên:** truyền nguồn sinh số hoặc seed có thể kiểm soát để kết quả test lặp lại được.

## 6. Chọn trường hợp biên có chủ đích

Test tốt bao phủ các nhóm đầu vào và ranh giới có ý nghĩa với quy tắc nghiệp vụ. Viết thêm nhiều test giống nhau không nhất thiết làm độ tin cậy tăng lên. Hãy tìm những điểm mà kết quả có thể đổi, dữ liệu có thể không hợp lệ hoặc trạng thái có thể chuyển theo nhiều hướng.

| Nhóm cần xem xét | Câu hỏi | Ví dụ |
|---|---|---|
| Giá trị thông thường | Đường đi phổ biến có hoạt động không? | Đơn hàng có tổng tiền nằm giữa 0 và ngưỡng miễn phí. |
| Ranh giới | Điều kiện đổi kết quả ở đâu? | 499.999, 500.000 và 500.001 đồng. |
| Dữ liệu không hợp lệ | Hệ thống từ chối đầu vào nào và báo lỗi ra sao? | Tổng tiền âm, mã tiền tệ không hỗ trợ. |
| Dữ liệu rỗng hoặc thiếu | Thành phần xử lý thế nào khi không có dữ liệu? | Danh sách mặt hàng rỗng, trường bắt buộc bị thiếu. |
| Trạng thái và thứ tự | Kết quả có phụ thuộc vào thao tác trước đó không? | Gửi cùng một yêu cầu hai lần, hủy đơn đã thanh toán. |
| Lỗi phụ thuộc | Hệ thống phản ứng thế nào khi thành phần bên ngoài lỗi? | Timeout, từ chối thanh toán, lỗi lưu dữ liệu. |

Một cách hữu ích là chia đầu vào thành các lớp tương đương: các giá trị trong cùng một lớp được xử lý theo cùng quy tắc. Sau đó chọn đại diện cho mỗi lớp và kiểm tra sát ranh giới giữa chúng. Với điều kiện “từ 500.000 trở lên”, test đúng tại 500.000 đặc biệt quan trọng vì nó phân biệt `>=` với `>`.

Không cần tạo mọi tổ hợp có thể có. Ưu tiên trường hợp gắn với quy tắc, hậu quả lỗi và lịch sử lỗi của hệ thống. Với phép tính số học, hãy xem xét tràn số, độ chính xác và làm tròn. Với quy trình nhiều bước, hãy xem xét trạng thái không hợp lệ, thao tác lặp và lỗi xảy ra giữa chừng.

## 7. Giữ vòng phản hồi nhanh và đáng tin cậy

TDD chỉ có ích khi nhóm có thể chạy test thường xuyên. Một số thực hành giúp giữ vòng lặp ngắn:

1. Viết test cho một hành vi nhỏ, đặt tên thể hiện điều kiện và kết quả mong đợi.
2. Chuẩn bị dữ liệu ngay trong test hoặc qua hàm tạo dữ liệu dùng chung có mục đích rõ ràng.
3. Tránh gọi mạng thật, dùng `Thread.sleep`, phụ thuộc vào giờ hiện tại hoặc chia sẻ trạng thái giữa các test đơn vị.
4. Chạy test vừa thay đổi trước để nhận phản hồi nhanh, sau đó chạy toàn bộ bộ test phù hợp trước khi hoàn tất thay đổi.
5. Khi test thất bại, đọc assertion và dữ liệu đầu vào trước; xác định đó là lỗi sản phẩm, test hay môi trường rồi mới sửa.
6. Giữ test độc lập để có thể chạy riêng hoặc theo thứ tự bất kỳ mà vẫn cho cùng kết quả.

Tên test nên mô tả hành vi thay vì tên phương thức nội bộ. Cấu trúc **Arrange–Act–Assert** (chuẩn bị, thực hiện, xác nhận) giúp người đọc thấy dữ liệu đầu vào, hành động được kiểm tra và kết quả mong đợi. Mỗi test nên có một mục tiêu chính; nếu test kiểm tra nhiều hành vi không liên quan, khi thất bại sẽ khó xác định phần nào sai.

Unit test không thay thế integration test hoặc end-to-end test. Unit test xác nhận logic nhỏ trong môi trường kiểm soát. Integration test xác nhận các thành phần kết nối đúng với nhau, chẳng hạn repository làm việc với cơ sở dữ liệu. End-to-end test xác nhận một luồng quan trọng từ góc nhìn người dùng. Phân chia đúng tầng giúp có phản hồi nhanh cho logic thường xuyên thay đổi và vẫn kiểm tra được các ranh giới thật của hệ thống.

## 8. Những lỗi thường gặp khi thực hành TDD

- **Chỉ viết test mà không xác nhận bước Red:** test có thể luôn xanh hoặc không thực sự kiểm tra hành vi mong muốn. Hãy chạy test trước khi viết logic và đọc nguyên nhân thất bại.
- **Chấp nhận lỗi biên dịch làm bằng chứng Red:** lỗi cú pháp hoặc thiếu import chưa xác nhận assertion. Đưa mã về trạng thái có thể chạy để quan sát thất bại đúng mục tiêu.
- **Viết quá nhiều mã ở bước Green:** triển khai nhiều tình huống chưa có test khiến phạm vi thay đổi lớn và khó biết phần nào thực sự cần thiết.
- **Refactor khi test còn đỏ:** khi hành vi chưa được xác nhận, thay đổi cấu trúc đồng thời có thể làm nguyên nhân lỗi khó tìm hơn. Hãy đưa test về xanh trước.
- **Kiểm tra chi tiết nội bộ:** test gọi private method hoặc xác minh thứ tự các lời gọi không thuộc hợp đồng sẽ dễ hỏng khi cấu trúc được cải thiện.
- **Dùng mock quá mức:** mock mọi phụ thuộc làm test dài và gắn chặt với cách triển khai. Chỉ mô phỏng ranh giới cần kiểm soát hoặc tương tác cần xác minh.
- **Bỏ qua kiểm thử tích hợp:** unit test với fake không chứng minh cấu hình truy cập cơ sở dữ liệu, mạng hoặc hệ thống thật là chính xác.
- **Để test không ổn định:** phụ thuộc vào thời gian, thứ tự chạy, dữ liệu dùng chung hoặc dịch vụ bên ngoài khiến nhóm ngại chạy test thường xuyên.

## 9. Áp dụng TDD khi sửa lỗi và làm việc với mã cũ

Với một lỗi đã được tái hiện, hãy bắt đầu bằng test hồi quy thể hiện điều kiện gây lỗi và kết quả đúng cần có. Chạy test để xác nhận nó thất bại trên phiên bản hiện tại, sửa mã với thay đổi nhỏ nhất, rồi chạy lại test mới cùng bộ test liên quan. Test hồi quy giữ lại kiến thức về lỗi và ngăn lỗi quay lại trong các thay đổi sau.

Với mã cũ chưa có test, có thể bắt đầu bằng **characterization test**: ghi nhận hành vi hiện tại ở những luồng cần giữ nguyên trước khi refactor. Nếu đã biết một hành vi hiện tại là lỗi, hãy viết test theo kết quả đúng mong muốn và xác nhận test thất bại trước khi sửa; không biến lỗi đã biết thành hợp đồng cần duy trì. Sau khi có vùng mã được bảo vệ, cải thiện từng phần nhỏ thay vì viết lại toàn bộ trong một lần.

TDD phát huy tác dụng khi nhóm chọn đúng hành vi, quan sát đủ ba bước Red–Green–Refactor và giữ test dễ chạy. Việc viết test trước buộc yêu cầu trở nên cụ thể, cho thấy giao diện từ góc nhìn người sử dụng và làm lộ phụ thuộc khó kiểm soát. Khi các test được thiết kế ở đúng tầng, chúng tạo phản hồi sớm để nhóm thay đổi mã an toàn hơn qua nhiều vòng phát triển.
