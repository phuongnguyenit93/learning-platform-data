# Dùng TDD để phát triển phép tính và quy tắc giá theo từng ví dụ

Phép tính giá thường bắt đầu bằng một công thức đơn giản, nhưng nhanh chóng có thêm quy tắc nghiệp vụ: chiết khấu theo số lượng, thuế tính trên giá sau giảm, làm tròn theo đơn vị tiền tệ, giới hạn đầu vào và các trường hợp biên. Nếu viết toàn bộ công thức một lần rồi mới kiểm thử, rất khó biết sai lệch đến từ quy tắc nào.

Test-Driven Development (TDD) giúp phát triển logic giá theo từng ví dụ nhỏ. Mỗi vòng Red–Green–Refactor bổ sung một quy tắc có thể quan sát: viết test thể hiện kết quả mong đợi, chạy để thấy test thất bại, viết lượng mã tối thiểu để test xanh, rồi cải thiện cấu trúc khi cần. Bộ kiểm thử tích lũy dần thành đặc tả thực thi cho cách tính giá.

Bài này dùng một ví dụ xuyên suốt: tính giá đơn hàng từ đơn giá, số lượng và thuế suất. Để minh họa rõ phép làm tròn, ví dụ giả định đơn vị tiền tệ có hai chữ số thập phân. Với VND hoặc loại tiền có quy tắc precision khác, cần thay đổi số chữ số và quy tắc làm tròn theo chính sách tiền tệ của hệ thống.

## 1. Làm rõ quy tắc trước khi viết test

Trước khi bắt đầu, hãy chuyển yêu cầu thành các quy tắc cụ thể. Ví dụ, nhóm nghiệp vụ thống nhất:

1. Đơn giá không được âm và số lượng phải là số nguyên dương.
2. Tạm tính bằng đơn giá nhân số lượng.
3. Chiết khấu theo số lượng: dưới 5 sản phẩm không giảm; từ 5 đến 9 sản phẩm giảm 5%; từ 10 sản phẩm trở lên giảm 10%.
4. Thuế được tính trên số tiền sau chiết khấu.
5. Đơn giá đầu vào được chuẩn hóa đến hai chữ số thập phân trước khi nhân; các khoản tiền phát sinh được làm tròn đến hai chữ số thập phân bằng `HALF_UP` ở bước tính chiết khấu, thuế và tổng.
6. Thuế suất nằm trong khoảng từ 0% đến 100% trong phạm vi ví dụ.

Đây là quy tắc giả định để học cách áp dụng TDD. Hệ thống thực tế phải xác nhận với nghiệp vụ thứ tự áp dụng khuyến mãi, cách cộng thuế, ngưỡng chiết khấu, đơn vị tiền và quy tắc làm tròn. Không nên tự suy diễn những điều này từ tên trường hoặc từ cách triển khai hiện tại.

### Test list ban đầu

| ID | Ví dụ | Kết quả cần xác nhận | Ưu tiên |
|---|---|---|---|
| P01 | Đơn giá 10.00, số lượng 1 | Tạm tính 10.00, không chiết khấu | P0 |
| P02 | Số lượng 4 | Chưa đạt ngưỡng, chiết khấu 0% | P0 |
| P03 | Số lượng 5 | Đạt ngưỡng đầu, chiết khấu 5% | P0 |
| P04 | Số lượng 9 | Vẫn thuộc bậc chiết khấu 5% | P1 |
| P05 | Số lượng 10 | Đạt ngưỡng tiếp theo, chiết khấu 10% | P0 |
| P06 | Thuế suất 10% | Thuế tính trên giá sau chiết khấu | P0 |
| P07 | Số tiền có phần lẻ khi tính tỷ lệ | Làm tròn theo `HALF_UP` | P1 |
| P08 | Đơn giá âm hoặc số lượng bằng 0 | Từ chối dữ liệu không hợp lệ | P0 |
| P09 | Thuế suất âm hoặc lớn hơn 100% | Từ chối dữ liệu không hợp lệ | P1 |

Danh sách giúp thấy các ranh giới quan trọng trước khi triển khai. Không nhất thiết phải viết tất cả test cùng lúc; hãy chọn trường hợp nhỏ tiếp theo có giá trị nhất rồi lặp TDD.

## 2. Bắt đầu bằng phép tính tạm tính

Chọn ví dụ đơn giản nhất: một sản phẩm có đơn giá 10.00 và số lượng 1 thì tạm tính là 10.00. Test đầu tiên nên mô tả đúng cách client sử dụng bộ tính giá và kết quả mong đợi.

```java
import java.math.BigDecimal;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class PricingCalculatorTest {
    private final PricingCalculator calculator = new PricingCalculator();

    @Test
    void calculatesSubtotalForOneItem() {
        // Arrange
        var request = new PriceRequest(
            new BigDecimal("10.00"), 1, new BigDecimal("10"));

        // Act
        PriceBreakdown result = calculator.calculate(request);

        // Assert
        assertEquals(new BigDecimal("10.00"), result.subtotal());
    }
}
```

### Red

Nếu `PricingCalculator` hoặc `PriceRequest` chưa tồn tại, tạo chữ ký tối thiểu để test biên dịch được. Test cần thất bại ở assertion vì kết quả chưa đúng; lỗi biên dịch do thiếu lớp hoặc sai import chưa phải phản hồi Red hữu ích về hành vi.

### Green

Viết lượng mã tối thiểu để trả về tạm tính. Chưa cần xây dựng hệ thống khuyến mãi, thuế hay cấu hình phức tạp khi test hiện tại chỉ yêu cầu phép nhân đơn giá với số lượng.

### Refactor

Đặt tên rõ cho `PriceRequest`, `PriceBreakdown` và `subtotal`. Nếu cách tính hiện tại dễ đọc và chưa có sự lặp lại gây khó bảo trì, có thể dừng refactor và chuyển sang ví dụ kế tiếp.

## 3. Thêm quy tắc chiết khấu theo số lượng

Sau khi tạm tính hoạt động, thêm một ví dụ ở ngưỡng 5 sản phẩm. Với đơn giá 10.00 và số lượng 5, tạm tính là 50.00; chiết khấu 5% là 2.50.

```java
@Test
void appliesFivePercentDiscountFromFiveItems() {
    var request = new PriceRequest(
        new BigDecimal("10.00"), 5, new BigDecimal("0"));

    PriceBreakdown result = calculator.calculate(request);

    assertEquals(new BigDecimal("50.00"), result.subtotal());
    assertEquals(new BigDecimal("2.50"), result.discount());
}
```

Test này có thể thất bại vì hệ thống chưa áp dụng chiết khấu. Triển khai quy tắc tối thiểu để đạt kết quả, sau đó bổ sung ví dụ cho số lượng 4 và 10 để xác nhận cả hai phía của ngưỡng.

| Số lượng | Tạm tính với đơn giá 10.00 | Tỷ lệ chiết khấu | Tiền giảm |
|---:|---:|---:|---:|
| 4 | 40.00 | 0% | 0.00 |
| 5 | 50.00 | 5% | 2.50 |
| 9 | 90.00 | 5% | 4.50 |
| 10 | 100.00 | 10% | 10.00 |

Các trường hợp 4/5 và 9/10 quan trọng vì chúng kiểm tra ranh giới phân bậc. Chỉ kiểm tra số lượng 5 và 10 có thể bỏ sót lỗi dùng nhầm toán tử `>` thay cho `>=` hoặc đặt sai điều kiện của bậc giảm giá.

Một cách biểu diễn quy tắc sau khi có các test tương ứng:

```java
private BigDecimal discountPercentFor(int quantity) {
    if (quantity >= 10) {
        return new BigDecimal("10");
    }
    if (quantity >= 5) {
        return new BigDecimal("5");
    }
    return BigDecimal.ZERO;
}
```

Không cần viết abstraction như `DiscountRuleEngine` ngay khi chỉ có hai ngưỡng. Khi có thêm quy tắc, test mới sẽ cho thấy việc tách policy hoặc cấu hình bảng giá có đem lại lợi ích thực tế hay không.

## 4. Thêm thuế và xác nhận thứ tự áp dụng

Thuế là một ví dụ điển hình cho việc cần diễn đạt rõ thứ tự tính. Theo quy tắc giả định ở bài này, thuế tính trên số tiền sau chiết khấu.

Với đơn giá 10.00, số lượng 5 và thuế suất 10%:

1. Tạm tính: 10.00 × 5 = 50.00.
2. Chiết khấu: 50.00 × 5% = 2.50.
3. Giá tính thuế: 50.00 − 2.50 = 47.50.
4. Thuế: 47.50 × 10% = 4.75.
5. Tổng: 47.50 + 4.75 = 52.25.

Test mô tả kết quả cuối cùng và các thành phần quan trọng:

```java
@Test
void calculatesTaxAfterApplyingQuantityDiscount() {
    var request = new PriceRequest(
        new BigDecimal("10.00"), 5, new BigDecimal("10"));

    PriceBreakdown result = calculator.calculate(request);

    assertEquals(new BigDecimal("50.00"), result.subtotal());
    assertEquals(new BigDecimal("2.50"), result.discount());
    assertEquals(new BigDecimal("47.50"), result.taxableAmount());
    assertEquals(new BigDecimal("4.75"), result.tax());
    assertEquals(new BigDecimal("52.25"), result.total());
}
```

Nếu mã tính thuế trước chiết khấu, test sẽ phát hiện kết quả sai. Assertion cho từng thành phần giúp người đọc xác định sai lệch nằm ở tạm tính, chiết khấu, giá tính thuế hay thuế.

Thứ tự áp dụng trong hệ thống thật có thể khác, ví dụ thuế tính theo từng dòng hàng, có nhiều loại thuế hoặc khuyến mãi không được giảm phần thuế. Hãy viết test theo quy tắc đã được nghiệp vụ xác nhận.

## 5. Kiểm soát độ chính xác và làm tròn tiền

Không dùng `double` hoặc `float` cho phép tính tiền cần độ chính xác thập phân. Các kiểu dấu phẩy động nhị phân không biểu diễn chính xác nhiều phân số thập phân; sai số có thể tích lũy khi nhân, chia hoặc cộng nhiều dòng hàng.

Trong Java, dùng `BigDecimal` và tạo giá trị từ chuỗi:

```java
BigDecimal price = new BigDecimal("19.99");
```

Tránh:

```java
BigDecimal price = new BigDecimal(19.99);
```

Cách thứ hai đưa sai số nhị phân của `double` vào `BigDecimal` ngay từ đầu.

### Chọn quy tắc làm tròn bằng test

Giả sử số lượng 10, đơn giá 0.05 và tỷ lệ chiết khấu 10%:

- Tạm tính: 0.50.
- Chiết khấu chính xác: 0.05.
- Giá tính thuế: 0.45.
- Thuế 10%: 0.045, làm tròn `HALF_UP` thành 0.05.
- Tổng: 0.50.

Test làm rõ chính sách làm tròn:

```java
@Test
void roundsTaxToTwoDecimalPlacesUsingHalfUp() {
    var request = new PriceRequest(
        new BigDecimal("0.05"), 10, new BigDecimal("10"));

    PriceBreakdown result = calculator.calculate(request);

    assertEquals(new BigDecimal("0.05"), result.tax());
    assertEquals(new BigDecimal("0.50"), result.total());
}
```

`BigDecimal.equals` xét cả giá trị lẫn scale. Vì vậy, nếu kết quả là `0.5` nhưng expected là `0.50`, `assertEquals` sẽ thất bại. Có thể chuẩn hóa tất cả giá trị tiền về cùng scale trước khi trả về, hoặc dùng `compareTo` trong assertion nếu scale không phải điều đang kiểm tra. Trong ví dụ này, scale 2 là một phần của hợp đồng.

### Đơn vị tiền tệ quyết định scale

Không phải mọi loại tiền đều có hai chữ số thập phân. Với VND, hệ thống thường biểu diễn số tiền theo đơn vị đồng nguyên; một số tiền tệ khác có hai hoặc ba chữ số thập phân. Hãy lấy currency scale từ chính sách tiền tệ hoặc cấu hình rõ ràng, không mặc định 2 cho mọi đồng tiền. Cũng cần thống nhất làm tròn ở cấp dòng hàng hay cấp tổng đơn hàng.

## 6. Từ test đơn lẻ đến bộ test theo quy tắc

Sau các vòng lặp, có thể tổ chức test theo từng nhóm hành vi. JUnit 5 hỗ trợ `@ParameterizedTest` cho các trường hợp cùng cấu trúc:

```java
import java.math.BigDecimal;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class QuantityDiscountTest {
    private final PricingCalculator calculator = new PricingCalculator();

    @ParameterizedTest
    @CsvSource({
        "4, 0.00",
        "5, 2.50",
        "9, 4.50",
        "10, 10.00"
    })
    void appliesTheCorrectDiscountForEachQuantity(int quantity, String expectedDiscount) {
        var request = new PriceRequest(
            new BigDecimal("10.00"), quantity, new BigDecimal("0"));

        PriceBreakdown result = calculator.calculate(request);

        assertEquals(new BigDecimal(expectedDiscount), result.discount());
    }
}
```

Các ví dụ đều kiểm tra cùng quy tắc chiết khấu theo số lượng nên có thể dùng chung một test tham số. Trường hợp kiểm tra ngoại lệ hoặc thứ tự tính thuế có mục đích khác, nên giữ thành test riêng để báo cáo thất bại dễ hiểu.

## 7. Một triển khai tham chiếu sau khi các test đã dẫn đường

Sau khi các ví dụ đã được thêm từng bước và chuyển sang xanh, một triển khai nhỏ có thể như sau. Trong thực hành TDD, không cần viết toàn bộ mã này trước test đầu tiên; nó là kết quả tích lũy sau các vòng lặp.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

record PriceRequest(
    BigDecimal unitPrice,
    int quantity,
    BigDecimal taxRatePercent
) {}

record PriceBreakdown(
    BigDecimal subtotal,
    BigDecimal discount,
    BigDecimal taxableAmount,
    BigDecimal tax,
    BigDecimal total
) {}

final class PricingCalculator {
    private static final int MONEY_SCALE = 2;
    private static final BigDecimal HUNDRED = new BigDecimal("100");
    private static final BigDecimal FIVE_PERCENT = new BigDecimal("5");
    private static final BigDecimal TEN_PERCENT = new BigDecimal("10");

    PriceBreakdown calculate(PriceRequest request) {
        validate(request);

        BigDecimal unitPrice = money(request.unitPrice());
        BigDecimal subtotal = money(
            unitPrice.multiply(BigDecimal.valueOf(request.quantity())));

        BigDecimal discount = percentage(
            subtotal, discountPercentFor(request.quantity()));
        BigDecimal taxableAmount = money(subtotal.subtract(discount));
        BigDecimal tax = percentage(taxableAmount, request.taxRatePercent());
        BigDecimal total = money(taxableAmount.add(tax));

        return new PriceBreakdown(subtotal, discount, taxableAmount, tax, total);
    }

    private void validate(PriceRequest request) {
        if (request == null
                || request.unitPrice() == null
                || request.taxRatePercent() == null) {
            throw new IllegalArgumentException("Pricing input is required");
        }
        if (request.unitPrice().signum() < 0) {
            throw new IllegalArgumentException("Unit price must not be negative");
        }
        if (request.quantity() <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        if (request.taxRatePercent().signum() < 0
                || request.taxRatePercent().compareTo(HUNDRED) > 0) {
            throw new IllegalArgumentException("Tax rate must be between 0 and 100");
        }
    }

    private BigDecimal discountPercentFor(int quantity) {
        if (quantity >= 10) {
            return TEN_PERCENT;
        }
        if (quantity >= 5) {
            return FIVE_PERCENT;
        }
        return BigDecimal.ZERO;
    }

    private BigDecimal percentage(BigDecimal amount, BigDecimal percent) {
        return amount.multiply(percent)
            .divide(HUNDRED, MONEY_SCALE, RoundingMode.HALF_UP);
    }

    private BigDecimal money(BigDecimal amount) {
        return amount.setScale(MONEY_SCALE, RoundingMode.HALF_UP);
    }
}
```

Đoạn mã giả định mọi kết quả tiền được chuẩn hóa về hai chữ số thập phân. Nếu ứng dụng hỗ trợ nhiều loại tiền, `MONEY_SCALE` và chính sách làm tròn cần được cung cấp theo currency thay vì dùng hằng số toàn cục.

## 8. Kiểm tra dữ liệu không hợp lệ và trường hợp biên

Sau khi luồng chính hoạt động, thêm test cho đầu vào không hợp lệ. Các kiểm thử này giúp quy tắc giá thất bại sớm và rõ ràng thay vì tạo ra tổng tiền sai.

```java
import java.math.BigDecimal;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;

class PricingValidationTest {
    private final PricingCalculator calculator = new PricingCalculator();

    @Test
    void rejectsNegativeUnitPrice() {
        var request = new PriceRequest(
            new BigDecimal("-0.01"), 1, new BigDecimal("10"));

        assertThrows(IllegalArgumentException.class,
            () -> calculator.calculate(request));
    }

    @Test
    void rejectsZeroQuantity() {
        var request = new PriceRequest(
            new BigDecimal("10.00"), 0, new BigDecimal("10"));

        assertThrows(IllegalArgumentException.class,
            () -> calculator.calculate(request));
    }

    @Test
    void rejectsTaxRateAboveOneHundredPercent() {
        var request = new PriceRequest(
            new BigDecimal("10.00"), 1, new BigDecimal("100.01"));

        assertThrows(IllegalArgumentException.class,
            () -> calculator.calculate(request));
    }

    @Test
    void rejectsNegativeTaxRate() {
        var request = new PriceRequest(
            new BigDecimal("10.00"), 1, new BigDecimal("-0.01"));

        assertThrows(IllegalArgumentException.class,
            () -> calculator.calculate(request));
    }
}
```

Các trường hợp biên quan trọng khác cần cân nhắc theo hợp đồng:

- Số lượng ngay dưới, đúng tại và ngay trên ngưỡng chiết khấu.
- Thuế suất 0% và 100%.
- Đơn giá bằng 0.
- Tổng đơn hàng lớn gần giới hạn lưu trữ hoặc giới hạn nghiệp vụ.
- Chiết khấu bằng đúng giá trị tạm tính.
- Nhiều dòng hàng có cách làm tròn khác nhau nếu hệ thống tính theo dòng.
- Giá trị `null` hoặc currency không khớp nếu mô hình cho phép nhiều tiền tệ.

Không nên tạo test cho mọi tổ hợp tùy tiện. Chọn các trường hợp đại diện cho quy tắc khác nhau, ranh giới và rủi ro có ý nghĩa.

## 9. Refactor sau khi có bằng chứng từ test

Khi các test đều xanh, xem lại cấu trúc mà không thay đổi hành vi:

- Tách `discountPercentFor` nếu điều kiện ngưỡng làm phương thức tính tổng khó đọc.
- Đặt tên rõ cho `subtotal`, `discount`, `taxableAmount` và `tax` để thể hiện thứ tự nghiệp vụ.
- Đưa scale và rounding mode vào một đối tượng chính sách tiền tệ nếu hệ thống hỗ trợ nhiều currency.
- Tránh tạo abstraction chung cho một công thức đơn giản nếu chưa có nhu cầu thứ hai.
- Giữ test kiểm tra kết quả nghiệp vụ, không gắn với phương thức private hoặc cách lưu biến nội bộ.

Sau mỗi thay đổi cấu trúc, chạy lại test của bộ tính giá và các test liên quan. Nếu test thất bại, xác định liệu refactor đã vô tình đổi hành vi hay assertion đang phụ thuộc vào chi tiết triển khai. Refactor nên giữ nguyên kết quả đã xác nhận.

## 10. Tổ chức test theo thành phần và phạm vi

Khi quy tắc giá phát triển, có thể tách test theo khái niệm nghiệp vụ:

```text
src/test/java/com/example/pricing/
  PricingCalculatorTest.java
  QuantityDiscountTest.java
  TaxCalculationTest.java
  PricingValidationTest.java
```

Không cần tách file quá sớm khi chỉ có vài test. Chia lớp khi nhóm hành vi đã đủ lớn để có tên và mục đích riêng. Nếu test cần database để xác nhận bảng giá được tải đúng, đó là một integration test riêng cho repository hoặc adapter; không cần dùng database để kiểm tra công thức chiết khấu thuần.

## 11. Các lỗi thường gặp khi áp dụng TDD cho logic giá

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Viết toàn bộ công thức trước rồi mới kiểm thử | Khó xác định quy tắc nào gây sai lệch | Thêm từng ví dụ theo Red–Green–Refactor |
| Dùng `double` cho tiền | Sai số thập phân có thể tích lũy | Dùng `BigDecimal` và chính sách scale rõ ràng |
| Không xác định thứ tự giảm giá và thuế | Các thành phần tính giá có thể hiểu khác nhau | Ghi thứ tự trong yêu cầu và test |
| Chỉ kiểm tra giá trị thông thường | Bỏ sót lỗi tại ngưỡng | Test ngay dưới, đúng tại và ngay trên ngưỡng |
| Dùng `>` thay cho `>=` hoặc ngược lại | Sai bậc chiết khấu ở ranh giới | Có test cho cả hai phía của từng ngưỡng |
| Làm tròn ở nhiều nơi không nhất quán | Tổng dòng và tổng đơn hàng lệch nhau | Xác định điểm làm tròn và áp dụng nhất quán |
| Dùng expected được tính bằng cùng logic sản phẩm | Test có thể lặp lại cùng lỗi | Viết kết quả mong đợi độc lập từ ví dụ nghiệp vụ |
| Trộn tính giá với truy cập database | Test chậm và khó cô lập | Tách policy thuần khỏi adapter và repository |
| Thay đổi yêu cầu nhưng giữ test cũ | Bộ test khẳng định quy tắc lỗi thời | Cập nhật test theo quyết định nghiệp vụ được xác nhận |

## 12. Checklist cho mỗi vòng TDD về phép tính giá

| Bước | Câu hỏi kiểm tra |
|---|---|
| Làm rõ ví dụ | Đầu vào, quy tắc áp dụng và kết quả mong đợi đã cụ thể chưa? |
| Red | Test đã biên dịch và thất bại vì hành vi chưa được đáp ứng chưa? |
| Green | Mã mới có phải lượng mã tối thiểu để test xanh không? |
| Rounding | Scale, currency và rounding mode có được quy định không? |
| Boundary | Các ngưỡng chiết khấu, thuế và giới hạn đầu vào đã được kiểm tra chưa? |
| Regression | Test cũ vẫn xanh sau khi thêm quy tắc mới không? |
| Refactor | Cấu trúc có rõ hơn mà kết quả vẫn giữ nguyên không? |
| Next example | Ví dụ tiếp theo có bổ sung một quy tắc hoặc rủi ro thực sự khác không? |

Phát triển logic giá bằng TDD giúp mỗi quy tắc được thêm vào có ví dụ cụ thể và kết quả có thể kiểm chứng. Bắt đầu từ phép tính tạm tính, bổ sung từng bậc chiết khấu, thứ tự tính thuế, làm tròn và xác thực đầu vào. Khi các test được giữ lại và chạy sau mỗi thay đổi, chúng trở thành lưới bảo vệ để nhóm mở rộng bảng giá và chính sách khuyến mãi mà vẫn kiểm soát được hành vi đã thống nhất.
