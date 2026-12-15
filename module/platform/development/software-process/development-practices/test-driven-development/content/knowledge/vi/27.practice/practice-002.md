# Phát triển bộ tính giá có điều kiện biên, ưu tiên và quy tắc làm tròn

Trong thực tế, một mức giá thường được tạo từ nhiều quy tắc cùng lúc: ngưỡng áp dụng khuyến mãi, thứ tự ưu tiên giữa các ưu đãi, mức giảm tối đa, thuế và cách làm tròn tiền. Nếu viết tất cả logic trước rồi mới kiểm thử, rất dễ bỏ sót giá trị đúng tại ngưỡng hoặc áp dụng hai ưu đãi không đúng thứ tự. Test-Driven Development (TDD) giúp chia bài toán thành các hành vi nhỏ, xác nhận từng quy tắc bằng test trước khi triển khai.

Bài thực hành này thuộc mô-đun `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`. Mô-đun hướng dẫn thực hành TDD theo chu trình Red–Green–Refactor, dùng JUnit, test double, kiểm thử trường hợp biên và xử lý phụ thuộc để tạo phản hồi nhanh, thay đổi mã an toàn. Trong chương **Thực hành**, ta xây dựng một bộ tính giá đơn hàng bằng Java và JUnit 5, lần lượt kiểm tra ngưỡng khuyến mãi, ưu tiên coupon, giới hạn giảm giá và quy tắc làm tròn.

## 1. Mục tiêu thực hành

Sau bài này, người học có thể:

- Chuyển yêu cầu tính giá thành các quy tắc có điều kiện và expected result rõ ràng.
- Viết test cho giá trị ngay dưới, đúng tại và ngay trên ngưỡng.
- Mô tả thứ tự ưu tiên giữa coupon và ưu đãi thành viên, đồng thời ngăn cộng dồn ngoài quy định.
- Kiểm tra mức giảm tối đa và cách làm tròn bằng số học thập phân chính xác.
- Dùng `@ParameterizedTest` để kiểm tra nhiều bộ dữ liệu cùng một quy tắc.
- Thực hiện Red–Green–Refactor theo từng thay đổi nhỏ và giữ bộ test hồi quy.

## 2. Đề bài và hợp đồng tính giá

Ta xây dựng `PriceCalculator` để tính giá cuối cùng cho một đơn hàng. Đầu vào gồm tổng tiền hàng bằng đồng Việt Nam, trạng thái thành viên và trạng thái coupon đã hợp lệ hay chưa. Để tập trung vào TDD, việc xác thực coupon với nhà cung cấp được xem là đã thực hiện ở một thành phần khác; bộ tính giá chỉ nhận `couponValid` như một dữ kiện.

Quy tắc nghiệp vụ được cố định cho bài thực hành:

1. Tổng tiền hàng phải nằm trong khoảng từ `0` đến `1.000.000.000` VND, bao gồm cả hai đầu mút. Giá trị ngoài khoảng phải ném `IllegalArgumentException`.
2. Nếu coupon hợp lệ và tổng tiền hàng từ `500.000` VND trở lên, áp dụng giảm `12%`, tối đa `80.000` VND.
3. Coupon đủ điều kiện có ưu tiên cao hơn ưu đãi thành viên. Hai ưu đãi không được cộng dồn.
4. Nếu coupon không đủ điều kiện, thành viên được giảm `5%`. Khách không phải thành viên và không có coupon đủ điều kiện không được giảm.
5. Tiền giảm được làm tròn đến đồng nguyên theo `HALF_UP` trước khi áp dụng mức giảm tối đa.
6. Thuế trong bài tập là `8%` trên tổng tiền sau giảm. Tiền thuế được làm tròn đến đồng nguyên theo `HALF_UP`.
7. Tổng phải trả bằng tiền hàng sau giảm cộng tiền thuế.

Phạm vi bài tập không bao gồm phí vận chuyển, nhiều loại thuế, hoàn tiền, coupon nhiều lần hoặc cộng dồn ưu đãi. Nếu các quy tắc đó được thêm vào một sản phẩm thật, chúng cần yêu cầu và test riêng.

| Thành phần | Quy tắc |
|---|---|
| Miền đầu vào | `0 <= subtotalVnd <= 1.000.000.000` |
| Coupon | `couponValid` và subtotal `>= 500.000` |
| Giảm coupon | `12%`, tối đa `80.000` VND |
| Ưu đãi thành viên | `5%` nếu coupon không đủ điều kiện |
| Ưu tiên | Coupon đủ điều kiện thắng ưu đãi thành viên; không cộng dồn |
| Cơ sở tính thuế | Subtotal trừ discount |
| Thuế | `8%`, làm tròn `HALF_UP` đến VND nguyên |
| Kết quả | Subtotal, discount, taxable amount, tax và total |

Ví dụ độc lập từ quy tắc:

| Subtotal | Member | Coupon hợp lệ | Discount | Taxable | Tax | Total |
|---:|:---:|:---:|---:|---:|---:|---:|
| 100.000 | Không | Không | 0 | 100.000 | 8.000 | 108.000 |
| 499.999 | Không | Có | 0 | 499.999 | 40.000 | 539.999 |
| 500.000 | Không | Có | 60.000 | 440.000 | 35.200 | 475.200 |
| 600.000 | Có | Có | 72.000 | 528.000 | 42.240 | 570.240 |
| 600.000 | Có | Không | 30.000 | 570.000 | 45.600 | 615.600 |
| 1.000.000 | Không | Có | 80.000 | 920.000 | 73.600 | 993.600 |

Các expected value trong bảng được tính trực tiếp từ hợp đồng đã nêu. Chúng không được lấy từ `PriceCalculator` khi test chạy.

## 3. Chuẩn bị dự án Java và JUnit 5

Ví dụ dùng Java 17 và Maven. Cấu trúc thư mục:

```text
price-calculator/
├── pom.xml
└── src/
    ├── main/java/com/example/pricing/
    │   ├── PriceCalculator.java
    │   └── PriceBreakdown.java
    └── test/java/com/example/pricing/
        └── PriceCalculatorTest.java
```

Phần cấu hình tối thiểu trong `pom.xml`:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <junit.version>5.10.2</junit.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>${junit.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.11.0</version>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.2.5</version>
        </plugin>
    </plugins>
</build>
```

Các phiên bản trên là ví dụ được ghim để bài thực hành có thể tái lập; dự án hiện có nên dùng dependency management và phiên bản tương thích với cấu hình build của mình. Chạy bộ test bằng `mvn test` từ thư mục gốc dự án.

## 4. Red đầu tiên: giá không có ưu đãi

Bắt đầu bằng trường hợp đơn giản nhất: subtotal `100.000` VND, khách không phải thành viên và không có coupon. Không có discount; thuế là `8.000`; tổng phải trả là `108.000`.

Tạo `PriceCalculatorTest.java`:

```java
package com.example.pricing;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class PriceCalculatorTest {
    private final PriceCalculator calculator = new PriceCalculator();

    @Test
    void calculatesBasePrice_whenNoPromotionApplies() {
        PriceBreakdown result = calculator.calculate(100_000, false, false);

        assertEquals(100_000, result.subtotalVnd());
        assertEquals(0, result.discountVnd());
        assertEquals(100_000, result.taxableVnd());
        assertEquals(8_000, result.taxVnd());
        assertEquals(108_000, result.totalVnd());
    }
}
```

Chạy `mvn test`. Ban đầu test có thể chưa biên dịch vì lớp và record chưa tồn tại. Tạo bộ khung tối thiểu để test biên dịch, rồi cho phương thức trả về kết quả tạm thời sai, chẳng hạn các trường bằng 0. Chạy lại và xác nhận test thất bại ở assertion với expected `108000` và actual khác biệt. Lỗi import, package hoặc cấu hình JUnit không phải tín hiệu Red có ý nghĩa.

## 5. Green: cài đặt đường đi cơ bản

Tạo record kết quả `PriceBreakdown.java`:

```java
package com.example.pricing;

public record PriceBreakdown(
        long subtotalVnd,
        long discountVnd,
        long taxableVnd,
        long taxVnd,
        long totalVnd) {
}
```

Tạo phần triển khai tối thiểu trong `PriceCalculator.java`:

```java
package com.example.pricing;

public final class PriceCalculator {
    public PriceBreakdown calculate(long subtotalVnd, boolean member, boolean couponValid) {
        long taxVnd = Math.round(subtotalVnd * 0.08);
        return new PriceBreakdown(
                subtotalVnd, 0, subtotalVnd, taxVnd, subtotalVnd + taxVnd);
    }
}
```

Chạy lại test. Với dữ liệu đầu tiên, kết quả phải chuyển sang xanh. Đây là một triển khai khởi đầu để minh họa bước Green; ở các bước tiếp theo ta sẽ thay cách tính thuế bằng số học thập phân chính xác và bổ sung từng quy tắc. Không nên xem đoạn mã tạm này là thiết kế cuối cùng.

## 6. Thêm ngưỡng coupon: dưới, đúng tại và trên ngưỡng

Quy tắc coupon chỉ áp dụng khi coupon hợp lệ và subtotal từ `500.000` VND trở lên. Ba giá trị quan trọng quanh ngưỡng là `499.999`, `500.000` và `500.001`. Chúng phân biệt điều kiện `<`, `<=` và `>=`.

Trước tiên, thêm các import sau ở đầu `PriceCalculatorTest.java` nếu chưa có:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;
```

Sau đó thêm phương thức test này bên trong lớp `PriceCalculatorTest`:

```java
@ParameterizedTest(name = "subtotal={0}, discount mong đợi={1}")
@CsvSource({
    "499999, 0",
    "500000, 60000",
    "500001, 60000"
})
void appliesCouponAtMinimumSubtotal(long subtotal, long expectedDiscount) {
    PriceBreakdown result = calculator.calculate(subtotal, false, true);

    assertEquals(expectedDiscount, result.discountVnd());
}
```

Ở lần chạy đầu, test tại ngưỡng và phía trên ngưỡng sẽ thất bại vì logic coupon chưa có. Viết điều kiện tối thiểu:

```java
if (couponValid && subtotalVnd >= 500_000) {
    discountVnd = Math.round(subtotalVnd * 0.12);
}
```

Chạy lại test. Nếu test `500.000` vẫn không đạt, kiểm tra ranh giới có đang dùng `>` thay vì `>=` hay không. Giá trị ngay dưới ngưỡng phải giữ discount bằng 0.

## 7. Thứ tự ưu tiên: coupon thắng ưu đãi thành viên

Yêu cầu quy định hai ưu đãi không cộng dồn. Khi coupon hợp lệ và subtotal đạt ngưỡng, áp dụng coupon 12% trước. Chỉ khi coupon không đủ điều kiện mới xét ưu đãi thành viên 5%.

Thêm test kiểm tra cả hai điều kiện cùng đúng:

```java
@Test
void usesCouponInsteadOfMemberDiscount_whenBothAreEligible() {
    PriceBreakdown result = calculator.calculate(600_000, true, true);

    assertEquals(72_000, result.discountVnd());
    assertEquals(528_000, result.taxableVnd());
}
```

Expected discount là `72.000` (12% của `600.000`), không phải `102.000` (cộng cả 12% và 5%) và cũng không phải `30.000` (chỉ dùng ưu đãi thành viên). Đây là test quan trọng để chứng minh thứ tự ưu tiên và quy tắc không cộng dồn.

Triển khai nhánh ưu tiên:

```java
if (couponValid && subtotalVnd >= 500_000) {
    discountVnd = couponDiscount(subtotalVnd);
} else if (member) {
    discountVnd = memberDiscount(subtotalVnd);
} else {
    discountVnd = 0;
}
```

Dùng `else if` thể hiện rõ chỉ một loại ưu đãi được chọn. Hai câu `if` độc lập có thể vô tình cộng dồn hoặc ghi đè discount, tùy cách viết.

## 8. Khi coupon không đủ điều kiện, thành viên được xét

Coupon có thể không hợp lệ hoặc subtotal thấp hơn ngưỡng. Trong các trường hợp đó, nếu khách là thành viên, ưu đãi thành viên 5% được áp dụng. Thêm phương thức test dưới đây vào `PriceCalculatorTest`; phương thức nhận cả `couponValid` để phân biệt coupon hợp lệ nhưng chưa đạt ngưỡng với coupon không hợp lệ:

```java
@ParameterizedTest
@CsvSource({
    "499999, true, true, 25000",
    "600000, false, false, 0",
    "600000, true, false, 30000"
})
void appliesMemberDiscountOnlyWhenCouponIsNotEligible(
        long subtotal, boolean member, boolean couponValid, long expectedDiscount) {
    PriceBreakdown result = calculator.calculate(subtotal, member, couponValid);

    assertEquals(expectedDiscount, result.discountVnd());
}
```

Dòng dữ liệu đầu xác nhận coupon hợp lệ nhưng chưa đạt ngưỡng nên thành viên được giảm 5%. `499.999 × 5% = 24.999,95`, làm tròn `HALF_UP` thành `25.000`. Dòng thứ hai xác nhận khách không phải thành viên không được giảm khi coupon không hợp lệ. Dòng thứ ba xác nhận thành viên vẫn được giảm 5% khi coupon không hợp lệ.

## 9. Giới hạn giảm coupon

Coupon giảm 12% nhưng không vượt quá `80.000` VND. Với subtotal `1.000.000`, 12% tương đương `120.000`, nên discount phải bị giới hạn ở `80.000`.

```java
@Test
void capsCouponDiscount_whenPercentageExceedsMaximum() {
    PriceBreakdown result = calculator.calculate(1_000_000, false, true);

    assertEquals(80_000, result.discountVnd());
    assertEquals(920_000, result.taxableVnd());
}
```

Triển khai bằng `Math.min` sau khi đã làm tròn phần trăm:

```java
long percentageDiscount = roundVnd(subtotalVnd, COUPON_RATE);
long discountVnd = Math.min(percentageDiscount, MAX_COUPON_DISCOUNT_VND);
```

Thứ tự này có ý nghĩa: tính phần trăm, làm tròn theo quy tắc, sau đó áp dụng mức trần. Với một mức trần là số đồng nguyên, phép so sánh vẫn rõ ràng. Nếu yêu cầu thay đổi cách làm tròn hoặc mức trần tính trước làm tròn, test phải được cập nhật theo quyết định nghiệp vụ mới.

## 10. Làm tròn tiền chính xác với BigDecimal

Không nên dùng `double` để tính tiền vì số thập phân thường không được biểu diễn chính xác ở dạng nhị phân. Ví dụ, `0.1` không có biểu diễn nhị phân hữu hạn. Sai số nhỏ có thể làm kết quả nằm ở hai phía của ranh giới làm tròn.

Trong Java, dùng `BigDecimal` tạo từ chuỗi thập phân hoặc từ số nguyên, sau đó chọn `RoundingMode` rõ ràng. Với quy tắc `HALF_UP`, phần lẻ từ 0,5 đồng trở lên được làm tròn lên một đồng; phần nhỏ hơn 0,5 được làm tròn xuống.

Ví dụ test làm tròn ưu đãi thành viên. Thêm phương thức này vào lớp test hiện có:

```java
@Test
void roundsMemberDiscountHalfUp_whenFractionIsExactlyHalfDong() {
    PriceBreakdown result = calculator.calculate(500_010, true, false);

    // 500010 * 5% = 25000.5, làm tròn HALF_UP thành 25001.
    assertEquals(25_001, result.discountVnd());
}
```

Ví dụ test làm tròn thuế:

```java
@ParameterizedTest
@CsvSource({
    "100006, 8000",
    "100007, 8001"
})
void roundsTaxHalfUp_toWholeVnd(long taxableVnd, long expectedTaxVnd) {
    PriceBreakdown result = calculator.calculate(taxableVnd, false, false);

    assertEquals(expectedTaxVnd, result.taxVnd());
}
```

Với `100.006 × 8% = 8.000,48`, expected là `8.000`; với `100.007 × 8% = 8.000,56`, expected là `8.001`. Các giá trị này phân biệt `HALF_UP` với việc luôn cắt phần thập phân.

Phương thức helper có thể dùng:

```java
private long roundVnd(long amountVnd, BigDecimal rate) {
    return BigDecimal.valueOf(amountVnd)
            .multiply(rate)
            .setScale(0, RoundingMode.HALF_UP)
            .longValueExact();
}
```

`BigDecimal.valueOf(long)` tạo giá trị thập phân chính xác từ số nguyên. Không dùng `new BigDecimal(0.08)` vì nó nhận giá trị double đã có sai số. Hãy tạo tỷ lệ bằng `new BigDecimal("0.08")` hoặc hằng số chuỗi tương tự.

## 11. Kiểm tra miền đầu vào và các giá trị biên

Đầu vào hợp lệ trong khoảng đóng từ 0 đến 1 tỷ VND. Hai đầu mút đều được chấp nhận; số âm và số lớn hơn giới hạn phải bị từ chối.

Nếu chưa có, thêm `import static org.junit.jupiter.api.Assertions.assertThrows;` vào phần import của lớp test.

```java
@ParameterizedTest
@CsvSource({
    "-1",
    "1000000001"
})
void rejectsSubtotalOutsideSupportedRange(long subtotal) {
    assertThrows(IllegalArgumentException.class,
            () -> calculator.calculate(subtotal, false, false));
}

@ParameterizedTest
@CsvSource({
    "0",
    "1000000000"
})
void acceptsSubtotalAtInclusiveRangeBoundaries(long subtotal) {
    PriceBreakdown result = calculator.calculate(subtotal, false, false);

    assertEquals(subtotal, result.subtotalVnd());
}
```

Điều kiện kiểm tra đầu vào:

```java
if (subtotalVnd < 0 || subtotalVnd > MAX_SUBTOTAL_VND) {
    throw new IllegalArgumentException("Subtotal is outside the supported range");
}
```

Không viết `subtotalVnd <= 0` nếu số 0 hợp lệ theo hợp đồng. Không viết `subtotalVnd >= MAX_SUBTOTAL_VND` nếu 1 tỷ vẫn được chấp nhận. Hai test tại đầu mút giúp phát hiện lỗi lệch một đơn vị.

## 12. Hoàn thiện implementation

Sau khi các test dẫn dắt từng quy tắc, implementation có thể được gom lại thành hai file. `PriceCalculator.java`:

```java
package com.example.pricing;

import java.math.BigDecimal;
import java.math.RoundingMode;

public final class PriceCalculator {
    private static final long MIN_COUPON_SUBTOTAL_VND = 500_000L;
    private static final long MAX_SUBTOTAL_VND = 1_000_000_000L;
    private static final long MAX_COUPON_DISCOUNT_VND = 80_000L;

    private static final BigDecimal COUPON_RATE = new BigDecimal("0.12");
    private static final BigDecimal MEMBER_RATE = new BigDecimal("0.05");
    private static final BigDecimal TAX_RATE = new BigDecimal("0.08");

    public PriceBreakdown calculate(long subtotalVnd, boolean member, boolean couponValid) {
        validateSubtotal(subtotalVnd);

        long discountVnd = calculateDiscount(subtotalVnd, member, couponValid);
        long taxableVnd = subtotalVnd - discountVnd;
        long taxVnd = roundVnd(taxableVnd, TAX_RATE);
        long totalVnd = taxableVnd + taxVnd;

        return new PriceBreakdown(
                subtotalVnd, discountVnd, taxableVnd, taxVnd, totalVnd);
    }

    private long calculateDiscount(long subtotalVnd, boolean member, boolean couponValid) {
        if (couponValid && subtotalVnd >= MIN_COUPON_SUBTOTAL_VND) {
            long percentageDiscount = roundVnd(subtotalVnd, COUPON_RATE);
            return Math.min(percentageDiscount, MAX_COUPON_DISCOUNT_VND);
        }

        if (member) {
            return roundVnd(subtotalVnd, MEMBER_RATE);
        }

        return 0L;
    }

    private long roundVnd(long amountVnd, BigDecimal rate) {
        return BigDecimal.valueOf(amountVnd)
                .multiply(rate)
                .setScale(0, RoundingMode.HALF_UP)
                .longValueExact();
    }

    private void validateSubtotal(long subtotalVnd) {
        if (subtotalVnd < 0 || subtotalVnd > MAX_SUBTOTAL_VND) {
            throw new IllegalArgumentException(
                    "Subtotal is outside the supported range");
        }
    }
}
```

`PriceBreakdown.java`:

```java
package com.example.pricing;

public record PriceBreakdown(
        long subtotalVnd,
        long discountVnd,
        long taxableVnd,
        long taxVnd,
        long totalVnd) {
}
```

Implementation trên giữ các quy tắc ở những phương thức nhỏ: xác thực miền đầu vào, chọn ưu đãi theo thứ tự, làm tròn tỷ lệ và tính thuế. Các hằng số được đặt tên để người đọc có thể đối chiếu với hợp đồng. Tổng tối đa trong miền đầu vào vẫn nằm an toàn trong kiểu `long`.

## 13. Bộ test tham số hóa tổng hợp

Sau khi từng test riêng đã dẫn dắt logic, có thể nhóm các ví dụ cùng quy tắc thành `@ParameterizedTest`. Ví dụ kiểm tra toàn bộ discount:

```java
@ParameterizedTest(name = "subtotal={0}, member={1}, coupon={2}, discount={3}")
@CsvSource({
    "100000, false, false, 0",
    "499999, false, true, 0",
    "500000, false, true, 60000",
    "500001, false, true, 60000",
    "499999, true, true, 25000",
    "600000, true, false, 30000",
    "600000, true, true, 72000",
    "1000000, false, true, 80000"
})
void selectsExpectedDiscountByPriorityAndThreshold(
        long subtotal, boolean member, boolean couponValid, long expectedDiscount) {
    PriceBreakdown result = calculator.calculate(subtotal, member, couponValid);

    assertEquals(expectedDiscount, result.discountVnd());
}
```

Giữ test có tên riêng cho những hợp đồng quan trọng như không cộng dồn ưu đãi hoặc làm tròn đúng nửa đồng nếu tên và assertion riêng giúp giải thích tốt hơn. Tham số hóa là cách giảm lặp, không phải lý do để gộp các hành vi khác nhau vào một test khó hiểu.

## 14. Refactor mà không đổi hành vi

Khi toàn bộ test đang xanh, xem lại thiết kế:

- Tên phương thức có diễn đạt rõ việc tính discount, thuế và tổng tiền không?
- Các tỷ lệ và ngưỡng có được đặt thành hằng số có tên không?
- Logic ưu tiên có thể đọc được trực tiếp từ cấu trúc `if / else if` không?
- Các phép tính tiền có dùng `BigDecimal` và rounding mode đã xác định không?
- Test có expected độc lập và chỉ kiểm tra hành vi thuộc hợp đồng không?
- Có thể tách test dữ liệu thành nhóm threshold, priority, rounding và validation không?

Có thể đổi tên `calculate` thành `quote` hoặc tạo một kiểu input rõ nghĩa hơn nếu phù hợp với API dự án. Tuy nhiên, không cần thêm factory, strategy hoặc framework khuyến mãi cho một bài tập chỉ có hai loại ưu đãi. Refactor phải làm mã dễ hiểu hơn trong khi test vẫn xanh; nếu muốn thay đổi quy tắc, hãy viết test mới trước.

## 15. Đọc lỗi test và xử lý sai lệch

| Dấu hiệu thất bại | Nguyên nhân có thể | Cách điều tra |
|---|---|---|
| Coupon không áp dụng tại 500.000 | Dùng `>` thay vì `>=` | Kiểm tra điều kiện ngưỡng và test đúng tại biên |
| Member discount cộng cùng coupon | Dùng hai `if` độc lập | Kiểm tra nhánh ưu tiên và test cả hai điều kiện cùng đúng |
| Discount vượt 80.000 | Thiếu `Math.min` hoặc áp dụng cap sai thời điểm | Kiểm tra test subtotal lớn và phép tính phần trăm |
| 25.000,5 bị làm tròn thành 25.000 | Dùng cắt phần thập phân hoặc rounding mode sai | Dùng `BigDecimal` với `HALF_UP` |
| Thuế 8.000,56 trả 8.000 | Cắt phần lẻ thay vì làm tròn | Kiểm tra test 100.007 VND |
| Tổng tiền sai dù discount đúng | Tính thuế trên subtotal gốc thay vì taxable amount | Assertion riêng cho taxable và tax |
| Giá trị 0 bị từ chối | Dùng điều kiện `<= 0` | Kiểm tra hợp đồng miền đầu vào đóng |
| Giá trị 1 tỷ bị từ chối | Dùng điều kiện `>= MAX` | Kiểm tra đầu mút trên được bao gồm |

Khi test thất bại, không thay expected để khớp actual nếu chưa xác minh lại hợp đồng. Đọc từng thành phần của `PriceBreakdown` giúp tìm lỗi nằm ở discount, taxable amount, tax hay total.

## 16. Bài tập mở rộng

Hoàn thành các yêu cầu sau bằng những vòng Red–Green–Refactor riêng. Trước khi viết mã, hãy ghi expected result từ quy tắc được cung cấp:

1. Thêm một loại coupon mới có tỷ lệ 15% nhưng vẫn dùng cùng mức giảm tối đa. Xác định rõ coupon mới có ưu tiên cao hơn coupon hiện tại hay được chọn theo mã cụ thể.
2. Thêm phí vận chuyển cố định sau giảm giá và trước thuế. Làm rõ phí vận chuyển có chịu thuế không trước khi viết test.
3. Thêm chính sách miễn thuế cho một nhóm đơn hàng. Xác định nhóm nào được miễn và cách thể hiện trong kết quả.
4. Thay các boolean `member` và `couponValid` bằng một input record có tên trường rõ ràng. Giữ nguyên toàn bộ hành vi hiện tại.
5. Thử một test đột biến bằng cách đổi `>=` thành `>` ở ngưỡng coupon. Xác nhận test nào phát hiện thay đổi.

Không thêm các quy tắc trên vào implementation chính cho đến khi có test và expected result tương ứng. Mỗi yêu cầu mới nên có phạm vi và quyết định nghiệp vụ rõ ràng.

## 17. Checklist hoàn thành bài thực hành

- [ ] Đã ghi rõ miền đầu vào và expected result độc lập.
- [ ] Đã kiểm tra giá trị ngay dưới, đúng tại và ngay trên ngưỡng coupon.
- [ ] Đã xác nhận coupon đủ điều kiện ưu tiên hơn member discount.
- [ ] Đã xác nhận hai ưu đãi không cộng dồn.
- [ ] Đã kiểm tra mức giảm tối đa.
- [ ] Đã kiểm tra làm tròn discount và tax theo `HALF_UP`.
- [ ] Đã kiểm tra tax được tính trên số tiền sau giảm.
- [ ] Đã kiểm tra hai đầu mút miền đầu vào và giá trị ngoài miền.
- [ ] Test được tổ chức rõ ràng, độc lập và có thể chạy bằng JUnit 5.
- [ ] Đã refactor sau khi test xanh và chạy lại toàn bộ test.

## 18. Kết luận

Bộ tính giá là ví dụ thực tế cho thấy TDD có thể kiểm soát những quy tắc tưởng như nhỏ nhưng dễ sai ở ranh giới, thứ tự ưu tiên và phép làm tròn. Khi bắt đầu bằng test có expected độc lập, kiểm tra từng điều kiện rồi mới bổ sung implementation, nhóm có thể phát hiện sớm lỗi lệch ngưỡng, cộng dồn ưu đãi hoặc sai số tiền. JUnit 5 giúp diễn đạt các bộ dữ liệu rõ ràng; `BigDecimal` và `RoundingMode` giúp phép tính tiền tuân theo quy tắc đã xác nhận. Lặp lại Red–Green–Refactor cho từng hành vi sẽ tạo ra bộ tính giá dễ hiểu, dễ kiểm chứng và an toàn hơn khi thay đổi.
