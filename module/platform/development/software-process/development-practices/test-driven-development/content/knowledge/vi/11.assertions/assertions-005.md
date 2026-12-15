# So sánh số thực, tiền tệ và quy tắc làm tròn theo miền bài toán

Trong Test-Driven Development (TDD), assertion phải phản ánh cách miền bài toán định nghĩa một giá trị là đúng. Với số đo hoặc kết quả tính toán dấu phẩy động, hai giá trị có thể khác nhau một lượng rất nhỏ do cách máy tính biểu diễn số. Với tiền tệ, sai khác nhỏ đó có thể làm thay đổi số tiền phải thu, thuế, chiết khấu hoặc số dư. Vì vậy, không nên dùng cùng một cách so sánh cho mọi loại số.

Hãy phân biệt hai nhóm:

- **Số gần đúng:** kết quả khoa học, đo lường, tọa độ hoặc phép tính dùng `float`/`double` thường cần so sánh trong một sai số cho phép.
- **Giá trị tiền tệ:** cần quy tắc thập phân, đơn vị tiền, độ chính xác và thời điểm làm tròn được xác định rõ. Trong Java, `BigDecimal` hoặc số nguyên biểu diễn đơn vị nhỏ nhất thường phù hợp hơn `float` và `double`.

Một test đáng tin cậy phải làm rõ miền đang kiểm tra, đơn vị, độ chính xác được chấp nhận và chính sách làm tròn. Nếu các quy tắc này chưa được xác định, cần làm rõ yêu cầu trước khi chọn assertion.

## 1. Vì sao so sánh số thực cần sai số cho phép?

Các kiểu `float` và `double` thường dùng biểu diễn dấu phẩy động nhị phân theo chuẩn IEEE 754. Nhiều phân số thập phân hữu hạn như `0.1` không có biểu diễn nhị phân hữu hạn, vì vậy máy tính lưu giá trị gần nhất có thể biểu diễn.

Ví dụ:

```java
double total = 0.1 + 0.2;
System.out.println(total); // thường hiển thị 0.30000000000000004
```

Về mặt nghiệp vụ hoặc toán học, kết quả mong đợi có thể là `0.3`. Nhưng so sánh bằng tuyệt đối giữa hai giá trị `double` có thể thất bại do sai số biểu diễn và tích lũy trong phép tính.

Với JUnit 5, dùng overload có `delta` để quy định sai số tuyệt đối tối đa:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MeasurementTest {

    @Test
    void addsDecimalMeasurementsWithinTolerance() {
        double total = 0.1 + 0.2;

        assertEquals(0.3, total, 1e-12);
    }
}
```

Assertion thành công khi độ chênh giữa giá trị thực tế và mong đợi không vượt quá `1e-12`. Delta phải xuất phát từ độ chính xác mà miền bài toán chấp nhận, không chọn một con số tùy ý chỉ để test xanh.

### Chọn delta theo đơn vị và quy mô

Delta là sai số tuyệt đối, vì vậy cùng một delta có thể phù hợp với phép đo nhỏ nhưng quá chặt hoặc quá lỏng với một đại lượng lớn. Ví dụ, sai số `0.001` mét tương đương một milimét; nó có ý nghĩa khác với sai số `0.001` độ hoặc `0.001` giây.

Khi chọn delta, hãy xác định:

- Đơn vị của giá trị: mét, giây, độ, tỷ lệ hay đơn vị khác.
- Độ chính xác của nguồn dữ liệu và thiết bị đo.
- Sai số tối đa mà quyết định nghiệp vụ có thể chấp nhận.
- Sai số có tích lũy qua nhiều phép tính hay không.
- Giá trị gần 0 có cần xử lý đặc biệt không.

Không nên đặt delta lớn đến mức che giấu lỗi thật. Nếu kết quả sai lệch đủ để làm thay đổi quyết định, ví dụ một vị trí nằm ngoài vùng cho phép hoặc một phép tính vượt ngưỡng, test cần phát hiện sai lệch đó.

### Sai số tuyệt đối và sai số tương đối

Sai số tuyệt đối phù hợp khi dung sai được xác định theo một đơn vị cố định. Với đại lượng có quy mô thay đổi lớn, có thể cần sai số tương đối: tỷ lệ sai khác so với độ lớn của giá trị.

Một cách kiểm tra kết hợp là:

\[
|actual - expected| \leq \max(absTolerance, relTolerance \times |expected|)
\]

Ví dụ helper cho test:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

static void assertClose(
        double expected,
        double actual,
        double absoluteTolerance,
        double relativeTolerance) {
    double difference = Math.abs(actual - expected);
    double allowed = Math.max(
        absoluteTolerance,
        relativeTolerance * Math.abs(expected)
    );

    assertTrue(
        Double.isFinite(actual) && difference <= allowed,
        () -> "expected " + expected + " but was " + actual
            + "; allowed difference: " + allowed
    );
}
```

Sai số tuyệt đối trong công thức giúp xử lý trường hợp giá trị mong đợi bằng hoặc gần 0. Nếu phép tính có thể trả về `NaN` hoặc vô cực, test nên xác định rõ những giá trị đó hợp lệ hay không; ví dụ helper trên chủ động từ chối kết quả không hữu hạn.

Không tự tạo helper dung sai cho mọi test. Chỉ dùng sai số tương đối khi đặc tính miền yêu cầu; với một đại lượng có giới hạn tuyệt đối rõ ràng, delta đơn giản của JUnit thường dễ đọc hơn.

## 2. Dùng AssertJ cho số dấu phẩy động

AssertJ cung cấp API fluent để diễn đạt giá trị gần với một số mong đợi trong một khoảng sai số:

```java
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.within;

class DistanceCalculatorTest {

    @Test
    void calculatesDistanceWithinMeasurementTolerance() {
        double actual = 0.1 + 0.2;

        assertThat(actual).isCloseTo(0.3, within(1e-12));
    }
}
```

`within(...)` tạo một độ lệch tuyệt đối. Assertion đọc gần với ý định: giá trị thực tế phải gần `0.3` trong dung sai đã chọn. Nếu dự án đang dùng JUnit thuần, overload `assertEquals(expected, actual, delta)` đã đủ cho hầu hết trường hợp.

Đừng dùng `isEqualTo` hoặc `assertEquals` không có delta cho kết quả `double` tính toán nếu miền không yêu cầu hai bit biểu diễn phải giống hệt. Ngược lại, nếu đang kiểm tra một giá trị `double` được sao chép nguyên trạng hoặc một quy tắc đặc biệt yêu cầu chính xác biểu diễn, hãy nêu rõ lý do dùng so sánh chính xác.

## 3. Không dùng số dấu phẩy động nhị phân để lưu tiền

Tiền tệ là giá trị thập phân có quy tắc nghiệp vụ. Dùng `double` có thể tạo sai số ngay từ phép cộng cơ bản:

```java
double price = 0.1;
double quantity = 3;
double total = price * quantity;
```

Kết quả có thể gần `0.3`, nhưng khi nhiều dòng hàng, thuế, chiết khấu và chuyển đổi tiền được tính liên tiếp, sai số có thể tích lũy. Không nên giải quyết bằng cách tăng delta cho test tiền tệ; điều đó che giấu vấn đề mô hình dữ liệu.

Trong Java, `BigDecimal` biểu diễn số thập phân với độ chính xác tùy ý và phù hợp với nhiều phép tính tiền:

```java
import java.math.BigDecimal;

BigDecimal unitPrice = new BigDecimal("0.10");
BigDecimal quantity = new BigDecimal("3");
BigDecimal total = unitPrice.multiply(quantity);

// total có giá trị thập phân 0.30
```

Tạo `BigDecimal` từ chuỗi thập phân giúp giữ đúng giá trị được viết. Cũng có thể dùng `BigDecimal.valueOf(0.1)` khi giá trị đầu vào đã là một `double` và cần chuyển đổi theo biểu diễn thập phân chuẩn của nó. Tránh `new BigDecimal(0.1)`, vì constructor này chuyển chính xác giá trị nhị phân gần đúng đang nằm trong `double`, tạo ra nhiều chữ số không mong muốn.

```java
new BigDecimal("0.1");       // giá trị thập phân 0.1
BigDecimal.valueOf(0.1);     // biểu diễn thập phân hợp lý của double
new BigDecimal(0.1);         // mang theo sai số nhị phân của double
```

Nếu hệ thống chỉ cần số tiền nguyên theo đơn vị nhỏ nhất của một loại tiền, có thể dùng kiểu số nguyên như `long` để lưu cent hoặc đơn vị tương ứng. Cách này đơn giản và chính xác cho cộng trừ, nhưng cần biết số chữ số thập phân của tiền tệ và kiểm soát tràn số. Với phép tính tỷ lệ hoặc cần giữ phần lẻ trước khi làm tròn, `BigDecimal` thường thuận tiện hơn.

## 4. Hiểu sự khác nhau giữa `BigDecimal.equals` và `compareTo`

`BigDecimal` lưu cả giá trị và scale (số chữ số sau dấu thập phân). Vì vậy:

```java
new BigDecimal("10.0").equals(new BigDecimal("10.00")); // false
new BigDecimal("10.0").compareTo(new BigDecimal("10.00")); // 0
```

Hai giá trị có cùng giá trị số học nhưng khác scale. `equals` xét cả giá trị và scale; `compareTo` xét thứ tự số học.

Trong JUnit, nếu hợp đồng chỉ quan tâm giá trị tiền mà không yêu cầu scale cụ thể, có thể viết:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

assertEquals(
    0,
    new BigDecimal("10.00").compareTo(actualAmount)
);
```

Với AssertJ, có thể dùng:

```java
import static org.assertj.core.api.Assertions.assertThat;

assertThat(actualAmount).isEqualByComparingTo("10.00");
```

Nếu scale là một phần của hợp đồng, chẳng hạn API phải trả đúng hai chữ số thập phân để định dạng hoặc xuất dữ liệu, hãy kiểm tra scale và giá trị theo đúng yêu cầu. Khi đó, so sánh bằng `equals` hoặc kiểm tra `scale()` là có chủ đích.

Không nên tự động chuẩn hóa mọi `BigDecimal` về hai chữ số. Một số phép tính nội bộ cần giữ thêm độ chính xác cho đến thời điểm làm tròn được quy định.

## 5. Làm rõ đơn vị và số chữ số của tiền tệ

Không phải mọi loại tiền đều dùng hai chữ số sau dấu thập phân. Có tiền tệ thường được biểu diễn với 0, 2 hoặc 3 chữ số thập phân. Vì vậy, không nên giả định mọi số tiền đều có scale bằng 2.

Java cung cấp `java.util.Currency` để tra mã tiền tệ ISO và số chữ số mặc định của đơn vị nhỏ nhất:

```java
import java.util.Currency;

int digits = Currency.getInstance("JPY").getDefaultFractionDigits();
// thường là 0

int usdDigits = Currency.getInstance("USD").getDefaultFractionDigits();
// thường là 2
```

Thông tin này hữu ích cho hiển thị hoặc quy tắc mặc định, nhưng không tự quyết định mọi chính sách làm tròn của doanh nghiệp. Hệ thống có thể cần độ chính xác nội bộ cao hơn, quy tắc riêng cho thuế hoặc chính sách làm tròn tiền mặt. Hãy tách:

- **Độ chính xác nội bộ:** số chữ số được giữ trong các phép tính trung gian.
- **Đơn vị hạch toán:** độ chính xác mà sổ cái hoặc hệ thống kế toán lưu.
- **Định dạng hiển thị:** số chữ số người dùng nhìn thấy.
- **Quy tắc thanh toán:** số tiền cuối cùng được gửi tới cổng thanh toán hoặc thu bằng tiền mặt.

Các giá trị này có thể giống nhau trong một hệ thống đơn giản, nhưng không nên mặc định chúng luôn giống nhau.

Một mô hình tiền tệ an toàn cần giữ cả số tiền và mã tiền tệ:

```java
import java.math.BigDecimal;
import java.util.Currency;

record Money(BigDecimal amount, Currency currency) {
    Money {
        if (amount == null || currency == null) {
            throw new IllegalArgumentException("amount and currency are required");
        }
    }
}
```

Khi cộng hoặc so sánh hai giá trị `Money`, phải bảo đảm cùng loại tiền. Không cộng trực tiếp 100 USD với 100 EUR chỉ vì cả hai đều có scale 2. Chuyển đổi tiền tệ là một hành động riêng, cần tỷ giá, thời điểm áp dụng, nguồn tỷ giá và chính sách làm tròn được xác định.

## 6. Chọn `RoundingMode` theo quy tắc nghiệp vụ

Khi cần giảm số chữ số thập phân, `BigDecimal.setScale(scale, roundingMode)` cho phép chọn cách làm tròn tường minh. Java có các chế độ sau:

| Chế độ | Ý nghĩa | Ví dụ làm tròn `2.5` về số nguyên |
|---|---|---:|
| `UP` | Làm tròn ra xa 0 nếu phải bỏ chữ số khác 0. | 3 |
| `DOWN` | Bỏ phần dư, tiến về 0. | 2 |
| `CEILING` | Làm tròn về phía dương vô cùng. | 3 |
| `FLOOR` | Làm tròn về phía âm vô cùng. | 2 |
| `HALF_UP` | Gần nhất; điểm giữa làm tròn ra xa 0. | 3 |
| `HALF_DOWN` | Gần nhất; điểm giữa làm tròn về 0. | 2 |
| `HALF_EVEN` | Gần nhất; điểm giữa chọn chữ số cuối chẵn. | 2 |
| `UNNECESSARY` | Không cho phép làm tròn; nếu phải bỏ phần khác 0 thì ném lỗi. | `ArithmeticException` |

Với số âm, `UP`, `DOWN`, `CEILING` và `FLOOR` có ý nghĩa khác nhau. Ví dụ, làm tròn `-2.1` về số nguyên: `UP` thành `-3` (ra xa 0), `DOWN` thành `-2` (về 0), `CEILING` thành `-2` (về phía dương), `FLOOR` thành `-3` (về phía âm). Đừng suy luận các chế độ này chỉ từ ví dụ số dương.

Ví dụ làm tròn tiền đến hai chữ số:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal amount = new BigDecimal("10.005");

BigDecimal halfUp = amount.setScale(2, RoundingMode.HALF_UP);
// 10.01

BigDecimal halfEven = amount.setScale(2, RoundingMode.HALF_EVEN);
// 10.00
```

Ở `HALF_EVEN`, chữ số giữ lại cuối cùng trong `10.00` là 0 (chẵn), nên điểm giữa được làm tròn về phía đó. `HALF_EVEN` thường được gọi là banker’s rounding, nhưng không phải mặc định đúng cho mọi lĩnh vực. Thuế, bán lẻ, kế toán và hợp đồng có thể yêu cầu chế độ khác nhau.

Không chọn `HALF_UP` chỉ vì nó quen thuộc. Hãy dựa vào quy định pháp lý, hợp đồng, chuẩn kế toán hoặc quyết định nghiệp vụ của hệ thống. Ghi rõ chế độ trong mã thay vì phụ thuộc một overload không thể hiện chính sách.

## 7. Xác định thời điểm làm tròn

Chế độ làm tròn chưa đủ để xác định kết quả. Cần biết **làm tròn ở đâu** trong chuỗi tính toán. Làm tròn từng dòng rồi cộng có thể cho kết quả khác với cộng chính xác trước rồi làm tròn tổng.

Ví dụ, ba dòng hàng mỗi dòng có số tiền chịu thuế là `0.05`, thuế suất là 10%, và chính sách yêu cầu làm tròn từng dòng đến hai chữ số bằng `HALF_UP`:

```java
BigDecimal rate = new BigDecimal("0.10");
BigDecimal lineAmount = new BigDecimal("0.05");

BigDecimal taxPerLine = lineAmount.multiply(rate)
    .setScale(2, RoundingMode.HALF_UP); // 0.01

BigDecimal lineRoundedTotal = taxPerLine
    .multiply(new BigDecimal("3"));    // 0.03

BigDecimal invoiceRoundedTotal = lineAmount
    .multiply(new BigDecimal("3"))
    .multiply(rate)
    .setScale(2, RoundingMode.HALF_UP); // 0.02
```

Hai cách cho kết quả khác nhau: `0.03` khi làm tròn từng dòng và `0.02` khi làm tròn tổng hóa đơn. Không có đáp án chung cho mọi hệ thống. Quy định có thể yêu cầu làm tròn từng dòng thuế, theo nhóm thuế suất hoặc trên tổng hóa đơn.

Hãy xác định rõ các bước:

1. Tính số tiền gốc ở độ chính xác nào?
2. Tính phần trăm, thuế hoặc chiết khấu trên từng dòng hay trên tổng?
3. Có làm tròn từng dòng hay giữ độ chính xác nội bộ đến cuối?
4. Tổng các dòng đã làm tròn hay làm tròn tổng chính xác?
5. Có cần phân bổ phần chênh lệch làm tròn vào một dòng cụ thể không?

Đối với hóa đơn, thuế và thanh toán, chính sách này cần được xác nhận bởi nghiệp vụ. Test nên mô tả rõ ví dụ mà thứ tự làm tròn tạo ra khác biệt để ngăn thay đổi vô tình.

## 8. Phân biệt làm tròn tính toán và làm tròn hiển thị

Một ứng dụng có thể giữ giá trị nội bộ `12.34567` nhưng hiển thị `12.35`. Việc định dạng để trình bày không nhất thiết có nghĩa giá trị gốc đã được làm tròn và lưu lại.

Ví dụ định dạng:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal internalAmount = new BigDecimal("12.34567");
BigDecimal displayAmount = internalAmount.setScale(2, RoundingMode.HALF_UP);
```

Nếu chỉ cần hiển thị, có thể dùng `NumberFormat` hoặc `DecimalFormat` với locale và currency phù hợp. Không nên thay đổi số tiền lưu trữ chỉ để đáp ứng định dạng giao diện. Ngược lại, khi chuẩn bị số tiền gửi cổng thanh toán, cần áp dụng chính sách thanh toán đã công bố, không chỉ định dạng chuỗi cho đẹp.

Test nên phân biệt hai hợp đồng: giá trị được lưu hoặc tính toán và chuỗi hiển thị. Nếu chỉ kiểm tra chuỗi định dạng, có thể bỏ sót sai số trong giá trị thực; nếu chỉ kiểm tra giá trị, có thể bỏ sót lỗi locale hoặc dấu phân cách hiển thị.

## 9. Viết test cho quy tắc làm tròn

Các test làm tròn cần tập trung vào điểm giữa, giá trị ngay dưới và trên điểm giữa, số âm nếu có thể xuất hiện, và trường hợp không cần làm tròn.

Ví dụ với chính sách `HALF_UP` đến hai chữ số:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import java.math.BigDecimal;
import java.math.RoundingMode;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MoneyRoundingTest {

    @ParameterizedTest
    @CsvSource({
        "10.004, 10.00",
        "10.005, 10.01",
        "10.006, 10.01",
        "-10.005, -10.01",
        "12.34, 12.34"
    })
    void roundsAmountUsingHalfUp(String input, String expected) {
        BigDecimal actual = new BigDecimal(input)
            .setScale(2, RoundingMode.HALF_UP);

        assertEquals(new BigDecimal(expected), actual);
    }
}
```

Trong ví dụ này, scale cũng là một phần của kỳ vọng: kết quả phải có đúng hai chữ số thập phân. Vì vậy, `assertEquals(BigDecimal, BigDecimal)` phù hợp. Nếu hợp đồng chỉ quan tâm giá trị số học, hãy dùng `compareTo` hoặc AssertJ `isEqualByComparingTo`.

Kiểm tra `HALF_EVEN` riêng để thể hiện hành vi tại điểm giữa:

```java
@Test
void roundsMidpointToEvenDigit() {
    BigDecimal actual = new BigDecimal("10.005")
        .setScale(2, RoundingMode.HALF_EVEN);

    assertEquals(new BigDecimal("10.00"), actual);
}
```

Không chỉ test một giá trị thông thường như `10.123`. Lỗi chính sách thường xuất hiện ở điểm giữa hoặc khi số âm được xử lý khác mong đợi.

## 10. Kiểm tra phép chia và độ chính xác trung gian

Phép chia `BigDecimal` có thể tạo ra số thập phân vô hạn tuần hoàn. Ví dụ `1 / 3` không có biểu diễn thập phân hữu hạn. Gọi `divide` mà không chỉ định scale hoặc `MathContext` trong trường hợp này sẽ ném `ArithmeticException`.

```java
BigDecimal one = BigDecimal.ONE;
BigDecimal three = new BigDecimal("3");

BigDecimal ratio = one.divide(three, 8, RoundingMode.HALF_UP);
```

Ở đây, kết quả được giữ tám chữ số thập phân với chế độ làm tròn đã chọn. Nếu phép chia là bước trung gian trong một chuỗi tính tiền, không nên tự động làm tròn xuống hai chữ số ở bước đầu tiên nếu chính sách chỉ yêu cầu làm tròn khi tạo số tiền cuối cùng.

Có thể dùng `MathContext` để giới hạn số chữ số có nghĩa thay vì số chữ số sau dấu thập phân. Hai khái niệm này khác nhau:

- `scale` xác định số chữ số ở bên phải dấu thập phân.
- `precision` trong `MathContext` xác định tổng số chữ số có nghĩa.

Chọn cách kiểm soát dựa trên phép tính và hợp đồng. Với số tiền cần scale cố định, `setScale` thường rõ ràng. Với tỷ lệ hoặc phép tính khoa học cần số chữ số có nghĩa, `MathContext` có thể phù hợp hơn.

## 11. Cẩn thận với tỷ lệ phần trăm và phân bổ

Tỷ lệ phần trăm nên được biểu diễn rõ ràng. Có thể dùng `BigDecimal("0.075")` cho 7,5%, thay vì dùng số thực nhị phân hoặc một số nguyên không rõ đơn vị. Tên biến nên nói rõ giá trị là tỷ lệ hay phần trăm:

```java
BigDecimal taxRate = new BigDecimal("0.075"); // 7.5%
BigDecimal tax = taxableAmount.multiply(taxRate);
```

Không dùng `7.5` ở một nơi và `0.075` ở nơi khác mà không có quy ước. Một kiểu `Percentage` hoặc hàm tạo có tên có thể hữu ích nếu hệ thống thường xuyên truyền nhầm giữa 7.5 và 0.075.

Khi phân bổ một khoản giảm giá hoặc phí chung cho nhiều dòng, tổng các phần sau làm tròn có thể lệch một đơn vị nhỏ so với tổng ban đầu. Hệ thống cần quy tắc phân bổ phần dư, ví dụ phân bổ vào dòng cuối hoặc theo tỷ trọng lớn nhất. Không nên để sai khác này biến mất ngẫu nhiên do thứ tự collection.

Test nên xác nhận cả hai bất biến:

- Tổng các phần đã phân bổ bằng chính xác tổng cần phân bổ.
- Mỗi phần tuân theo quy tắc làm tròn và không tạo giá trị âm hoặc vượt giới hạn nếu hợp đồng cấm.

## 12. Kiểm tra tiền tệ bằng AssertJ

AssertJ hỗ trợ so sánh `BigDecimal` theo giá trị số học:

```java
import java.math.BigDecimal;

import static org.assertj.core.api.Assertions.assertThat;

BigDecimal actual = new BigDecimal("125.0");

assertThat(actual).isEqualByComparingTo("125.00");
```

Nếu cần kiểm tra scale, hãy kiểm tra rõ ràng:

```java
assertThat(actual.scale()).isEqualTo(1);
```

Đối với tiền tệ, không dùng `isCloseTo` với offset như một cách thay thế chính sách làm tròn. Sai số cho phép phù hợp với đại lượng gần đúng; số tiền phải theo đơn vị và quy tắc làm tròn đã thống nhất. Ví dụ, chênh lệch một cent có thể là sai lệch nghiệp vụ dù rất nhỏ về mặt số học.

## 13. Tách chính sách làm tròn thành một quy tắc miền

Nếu nhiều chức năng dùng cùng chính sách, hãy đặt nó ở một vị trí có tên và test riêng thay vì rải các lời gọi `setScale` với tham số khác nhau.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

final class InvoiceRoundingPolicy {
    private static final int MONEY_SCALE = 2;
    private static final RoundingMode MODE = RoundingMode.HALF_UP;

    BigDecimal roundLineTax(BigDecimal tax) {
        return tax.setScale(MONEY_SCALE, MODE);
    }
}
```

Tên `roundLineTax` thể hiện đây là quy tắc cho thuế từng dòng. Nếu thuế tổng hóa đơn có chính sách khác, hãy biểu diễn riêng hoặc truyền một chính sách rõ ràng. Tránh một hàm chung tên `round(value)` không cho người đọc biết scale, chế độ và thời điểm áp dụng.

Không cần tạo một framework rounding tổng quát nếu ứng dụng chỉ có một chính sách đơn giản. Một lớp nhỏ có tên theo nghiệp vụ hoặc một phương thức miền rõ ràng thường là đủ.

## 14. Những lỗi thường gặp trong assertion số học

- **So sánh `double` bằng tuyệt đối:** test có thể thất bại do sai số biểu diễn nhị phân. Dùng delta hoặc dung sai phù hợp với miền.
- **Dùng delta lớn để che lỗi tiền tệ:** chênh lệch nhỏ vẫn có thể là sai số tài chính. Chuyển sang `BigDecimal` hoặc đơn vị tiền nguyên.
- **Tạo `BigDecimal` từ `double` bằng constructor:** mang theo sai số nhị phân. Dùng chuỗi hoặc `BigDecimal.valueOf` khi phù hợp.
- **Nhầm `equals` với `compareTo`:** hai số cùng giá trị nhưng khác scale có thể không bằng nhau theo `equals`.
- **Giả định mọi tiền tệ có hai chữ số:** số chữ số phụ thuộc loại tiền và quy tắc hệ thống.
- **Dùng chế độ làm tròn mặc định không rõ ràng:** quy định `RoundingMode` tường minh.
- **Làm tròn quá sớm:** kết quả từng dòng và tổng hóa đơn có thể khác nhau.
- **Chỉ test số dương:** hoàn tiền và điều chỉnh âm có thể có hành vi làm tròn khác.
- **Trộn giá trị nội bộ với chuỗi hiển thị:** định dạng không nên vô tình thay đổi số tiền lưu trữ.
- **Bỏ qua đơn vị tiền:** không cộng hoặc so sánh các giá trị thuộc hai loại tiền khác nhau.

## 15. Quy trình thiết kế test cho số thực và tiền tệ

Khi viết test cho một phép tính số, hãy làm rõ theo trình tự:

1. **Xác định loại đại lượng:** số đo gần đúng, tỷ lệ, số đếm hay tiền tệ.
2. **Xác định đơn vị:** mét, giây, phần trăm, đồng, cent hoặc mã tiền tệ cụ thể.
3. **Chọn kiểu dữ liệu:** `double` cho nhiều phép tính gần đúng; `BigDecimal` hoặc số nguyên đơn vị nhỏ nhất cho tiền.
4. **Xác định độ chính xác:** delta tuyệt đối/tương đối, scale, precision và đơn vị nhỏ nhất.
5. **Chốt chính sách làm tròn:** chế độ, số chữ số và thời điểm làm tròn.
6. **Viết test tại ranh giới:** giá trị ngay dưới, đúng tại và ngay trên điểm giữa hoặc ngưỡng.
7. **Kiểm tra số âm và trường hợp đặc biệt:** hoàn tiền, số 0, giá trị rất lớn, `NaN` hoặc vô cực nếu kiểu dữ liệu cho phép.
8. **Chạy test và đọc kết quả:** đảm bảo assertion kiểm tra đúng hợp đồng chứ không chỉ làm test xanh.

```mermaid
flowchart TD
    A[Chọn đại lượng cần kiểm tra] --> B{Miền gần đúng hay tiền tệ?}
    B -->|Gần đúng| C[Xác định đơn vị và dung sai]
    C --> D[JUnit delta hoặc AssertJ offset]
    B -->|Tiền tệ| E[Chọn BigDecimal hoặc đơn vị nhỏ nhất]
    E --> F[Xác định scale, RoundingMode và điểm làm tròn]
    F --> G[Test điểm giữa, biên, số âm và tổng]
    D --> H[Chạy test và kiểm tra hợp đồng]
    G --> H
```

## 16. Checklist trước khi hoàn tất assertion

- [ ] Đã xác định đại lượng là gần đúng hay tiền tệ chưa?
- [ ] Đơn vị đo hoặc mã tiền tệ có rõ ràng không?
- [ ] Với `double`, delta có dựa trên dung sai thực tế của miền không?
- [ ] Với tiền, có tránh phép tính tiền bằng `float`/`double` không?
- [ ] `BigDecimal` được tạo từ chuỗi hoặc nguồn thập phân phù hợp không?
- [ ] Đã xác định `equals` hay so sánh số học bằng `compareTo` là điều hợp đồng cần chưa?
- [ ] Scale và số chữ số của tiền tệ có dựa trên chính sách phù hợp không?
- [ ] `RoundingMode` được chọn tường minh và có test tại điểm giữa không?
- [ ] Đã xác định làm tròn từng dòng hay trên tổng chưa?
- [ ] Test bao phủ số âm, số 0 và trường hợp biên có ý nghĩa chưa?
- [ ] Giá trị nội bộ, giá trị hạch toán và định dạng hiển thị có được phân biệt chưa?

Assertion số học tốt phản ánh đúng bản chất của đại lượng. Số đo gần đúng cần dung sai có cơ sở; tiền tệ cần biểu diễn thập phân hoặc đơn vị nguyên cùng chính sách làm tròn rõ ràng. Khi test bao phủ scale, điểm giữa, giá trị âm và thời điểm làm tròn, bộ kiểm thử sẽ bảo vệ được quy tắc miền và giúp thay đổi mã an toàn hơn qua các vòng Red–Green–Refactor.
