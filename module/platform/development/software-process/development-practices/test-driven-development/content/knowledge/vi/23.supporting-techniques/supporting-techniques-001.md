# Kết hợp kiểm thử theo ví dụ với kiểm thử dựa trên thuộc tính

Trong Test-Driven Development (TDD), kiểm thử theo ví dụ (*example-based testing*) giúp diễn đạt một tình huống cụ thể bằng đầu vào và kết quả mong đợi. Kiểm thử dựa trên thuộc tính (*property-based testing*) bổ sung một cách nhìn rộng hơn: thay vì chỉ chọn vài đầu vào, ta mô tả những quy luật phải đúng với cả một miền dữ liệu rồi để công cụ sinh nhiều trường hợp nhằm tìm phản ví dụ.

Hai cách kiểm thử này bổ trợ cho nhau. Ví dụ cụ thể làm rõ yêu cầu nghiệp vụ, giúp người đọc hiểu ngay hành vi và tạo regression test dễ duy trì. Thuộc tính tổng quát giúp khám phá những đầu vào mà người viết test có thể chưa nghĩ tới, nhất là giá trị biên, tổ hợp dữ liệu và trường hợp bất thường. Kết hợp cả hai giúp bộ kiểm thử vừa có các mốc hành vi dễ hiểu, vừa khảo sát được một miền đầu vào rộng hơn.

## Kiểm thử theo ví dụ và kiểm thử theo thuộc tính khác nhau thế nào?

**Kiểm thử theo ví dụ** chọn một số đầu vào đại diện và nêu kết quả mong đợi cho từng đầu vào. Ví dụ: subtotal 200.000 đồng được giảm 20.000 đồng. Người viết quyết định chính xác những trường hợp cần kiểm tra và ghi expected độc lập với mã sản phẩm.

**Kiểm thử dựa trên thuộc tính** mô tả một quy luật tổng quát phải đúng với mọi đầu vào hợp lệ trong miền đã xác định. Công cụ sinh nhiều giá trị, chạy thuộc tính với từng giá trị và thường thu nhỏ (*shrink*) trường hợp thất bại thành một phản ví dụ nhỏ hơn, dễ đọc hơn.

| Khía cạnh | Kiểm thử theo ví dụ | Kiểm thử dựa trên thuộc tính |
|---|---|---|
| Câu hỏi | Với đầu vào cụ thể này, kết quả phải là gì? | Quy luật nào phải đúng với mọi đầu vào hợp lệ? |
| Dữ liệu | Do người viết chọn. | Do generator tạo theo miền và ràng buộc. |
| Expected | Thường là giá trị cụ thể đã xác định. | Là một thuộc tính, quan hệ hoặc bất biến cần đúng. |
| Phạm vi | Một số tình huống được chọn có chủ đích. | Nhiều giá trị và tổ hợp trong miền được sinh. |
| Điểm mạnh | Dễ hiểu, dễ truy vết yêu cầu, phù hợp ví dụ nghiệp vụ. | Khám phá trường hợp chưa nghĩ tới, kiểm tra quy luật rộng và ranh giới. |
| Hạn chế | Có thể bỏ sót đầu vào hoặc tổ hợp chưa được chọn. | Cần xác định thuộc tính và generator đúng; lỗi có thể khó hiểu nếu dữ liệu sinh quá phức tạp. |
| Khi thất bại | Thường thấy ngay đầu vào đã viết trong test. | Công cụ báo seed/đầu vào và có thể shrink về phản ví dụ nhỏ. |

Property-based testing không chỉ là tạo số ngẫu nhiên rồi kiểm tra chương trình không ném lỗi. Một kiểm thử theo thuộc tính cần có ba thành phần: **miền dữ liệu hợp lệ**, **generator** tạo dữ liệu trong miền đó và **thuộc tính** xác định điều gì phải luôn đúng. Nếu thiếu thuộc tính rõ ràng, chạy hàng nghìn đầu vào vẫn có thể không kiểm tra được hành vi có ý nghĩa.

## Bắt đầu từ hợp đồng và ví dụ nghiệp vụ

Trước khi viết property test, hãy hiểu hợp đồng. Một quy tắc nghiệp vụ thường có những ví dụ rõ ràng ở các điểm quan trọng:

- Trường hợp thông thường.
- Ngay dưới, đúng tại và ngay trên ngưỡng.
- Giá trị nhỏ nhất hoặc lớn nhất được hỗ trợ.
- Đầu vào không hợp lệ.
- Trạng thái hoặc tổ hợp điều kiện đặc biệt.

Các ví dụ này giúp xác nhận cách hiểu của nhóm và tạo những mốc dễ đọc. Sau đó hãy hỏi: “Ngoài các ví dụ này, có quy luật nào phải đúng với mọi giá trị trong miền không?” Câu trả lời có thể trở thành thuộc tính.

Ví dụ, chính sách giảm giá quy định:

- Subtotal âm là đầu vào không hợp lệ.
- Subtotal dưới 200.000 đồng không được giảm.
- Subtotal từ 200.000 đồng trở lên được giảm 10%.
- Mức giảm không thể âm và không thể lớn hơn subtotal.

Ví dụ cụ thể giúp xác nhận ngưỡng và phép tính. Thuộc tính tổng quát có thể xác nhận rằng với mọi subtotal không âm, mức giảm luôn nằm trong khoảng từ `0` đến subtotal; hoặc mức giảm không giảm khi subtotal tăng. Hai cách kiểm thử nhìn cùng một chức năng nhưng kiểm tra các khía cạnh khác nhau.

## Ví dụ kiểm thử theo ví dụ với JUnit 5

Giả sử chính sách được triển khai như sau:

```java
final class DiscountPolicy {
    static final int MINIMUM_SUBTOTAL = 200_000;

    int discountFor(int subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("Subtotal must not be negative");
        }
        if (subtotal < MINIMUM_SUBTOTAL) {
            return 0;
        }
        return subtotal / 10;
    }
}
```

Các test theo ví dụ nêu rõ expected ở những điểm có ý nghĩa:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class DiscountPolicyExampleTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Test
    void doesNotDiscountBelowMinimumSubtotal() {
        assertEquals(0, policy.discountFor(199_999));
    }

    @Test
    void appliesTenPercentAtMinimumSubtotal() {
        assertEquals(20_000, policy.discountFor(200_000));
    }

    @Test
    void appliesTenPercentAboveMinimumSubtotal() {
        assertEquals(20_001, policy.discountFor(200_010));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(
                IllegalArgumentException.class,
                () -> policy.discountFor(-1)
        );
    }
}
```

Các test này dễ liên kết với quy tắc và dễ hiểu khi thất bại. Chúng cũng là những ví dụ hồi quy hữu ích: nếu ai đó đổi điều kiện `subtotal < MINIMUM_SUBTOTAL` thành `subtotal <= MINIMUM_SUBTOTAL`, test tại đúng ngưỡng sẽ phát hiện lỗi.

Không nên cố thay thế các ví dụ quan trọng bằng property test. Một phản ví dụ được sinh có thể phát hiện lỗi ở ngưỡng, nhưng test cụ thể mang tên `appliesTenPercentAtMinimumSubtotal` cho người đọc biết ngay vì sao giá trị 200.000 quan trọng.

## Xác định thuộc tính có giá trị

Một thuộc tính tốt mô tả quy luật độc lập với chi tiết triển khai. Có thể tìm thuộc tính từ các câu hỏi sau:

**Giới hạn:** Kết quả có luôn nằm trong một miền hợp lệ không? Ví dụ mức giảm không âm và không vượt subtotal.

**Bất biến:** Có điều gì phải giữ nguyên qua thao tác không? Ví dụ chuẩn hóa hai lần cho kết quả như chuẩn hóa một lần; mã hóa rồi giải mã khôi phục dữ liệu gốc trong miền được hỗ trợ.

**Thứ tự:** Kết quả có phải không phụ thuộc thứ tự đầu vào không? Ví dụ tổng các dòng hàng không đổi khi hoán vị danh sách.

**Tính đơn điệu:** Khi đầu vào tăng, một kết quả có phải không giảm hoặc không tăng theo quy tắc không? Ví dụ mức giảm của chính sách trên không giảm khi subtotal tăng.

**Quan hệ giữa hai thao tác:** Hai cách thực hiện tương đương có tạo cùng kết quả không? Ví dụ cộng một danh sách một lần so với chia danh sách thành hai phần rồi cộng các tổng.

**Tính lặp an toàn:** Gọi một thao tác nhiều lần có làm thay đổi kết quả không? Ví dụ chuẩn hóa dữ liệu đã chuẩn hóa không làm thay đổi dữ liệu lần nữa.

**Quan hệ đầu vào/đầu ra:** Thay đổi một phần đầu vào có tạo tác động được quy định lên đầu ra không? Ví dụ thêm một dòng hàng có số lượng dương không thể làm tổng trước giảm giá nhỏ đi.

Không phải mọi hàm đều cần property test. Nếu chỉ có một vài đầu vào hợp lệ hoặc thuộc tính khó diễn đạt mà không lặp lại implementation, một bộ ví dụ được chọn tốt có thể phù hợp hơn. Chỉ thêm property khi quy luật có ý nghĩa và có thể kiểm tra độc lập.

## Viết property test với jqwik

jqwik là thư viện property-based testing tích hợp với JUnit Platform. Nó cung cấp annotation như `@Property`, `@ForAll`, `@Provide` và các generator (`Arbitrary`) để tạo dữ liệu. Một phương thức `@Property` được chạy với nhiều bộ dữ liệu do jqwik sinh; khi phát hiện thất bại, framework có thể thu nhỏ dữ liệu và báo seed để tái hiện.

Trong dự án Java dùng JUnit 5, thêm jqwik vào cấu hình test theo phiên bản mà dự án quản lý. Ví dụ Gradle có thể khai báo dependency `net.jqwik:jqwik` trong `testImplementation`; dùng version catalog hoặc cơ chế quản lý dependency hiện có của repository để giữ phiên bản nhất quán. jqwik chạy trên JUnit Platform, vì vậy cần bảo đảm test task dùng platform tương ứng.

### Generator cho miền dữ liệu hợp lệ

Với chính sách giảm giá, miền hợp lệ là các subtotal từ `0` đến giới hạn kiểm thử đã chọn. Ta có thể tạo generator:

```java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.Provide;

class DiscountPolicyProperties {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Provide
    Arbitrary<Integer> validSubtotals() {
        return Arbitraries.integers().between(0, 1_000_000);
    }
}
```

Giới hạn trên là quyết định của test, không phải tuyên bố rằng mọi hệ thống chỉ hỗ trợ đến một triệu đồng. Hãy chọn miền đủ rộng để kiểm tra hành vi nhưng tránh sinh những giá trị ngoài hợp đồng. Nếu sản phẩm hỗ trợ toàn bộ miền `int` không âm, có thể mở rộng generator; nếu dùng `long` hoặc `BigDecimal`, hãy điều chỉnh kiểu và giới hạn tương ứng.

### Thuộc tính mức giảm luôn nằm trong giới hạn

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import net.jqwik.api.ForAll;
import net.jqwik.api.Property;

class DiscountPolicyProperties {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Property
    void discountIsNeverNegativeOrGreaterThanSubtotal(
            @ForAll("validSubtotals") int subtotal
    ) {
        int discount = policy.discountFor(subtotal);

        assertTrue(discount >= 0);
        assertTrue(discount <= subtotal);
    }

    @Provide
    Arbitrary<Integer> validSubtotals() {
        return Arbitraries.integers().between(0, 1_000_000);
    }
}
```

Thuộc tính này không cần biết mức giảm cụ thể của từng đầu vào. Nó xác nhận một bất biến phải luôn đúng với mọi subtotal hợp lệ được sinh. Nếu implementation vô tình trả về mức giảm âm hoặc lớn hơn subtotal, một trường hợp sinh ra sẽ làm test thất bại.

Trong một file Java thực tế, các import và phương thức provider được đặt chung trong cùng lớp như ví dụ. Có thể chia property test thành lớp riêng để tách rõ các ví dụ cụ thể và các quy luật tổng quát.

### Thuộc tính mức giảm không giảm khi subtotal tăng

Với chính sách này, subtotal cao hơn không thể dẫn đến mức giảm thấp hơn. Ta kiểm tra quan hệ giữa hai đầu vào được sinh:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.constraints.IntRange;

class DiscountPolicyMonotonicityTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Property
    void discountDoesNotDecreaseWhenSubtotalIncreases(
            @ForAll @IntRange(min = 0, max = 1_000_000) int first,
            @ForAll @IntRange(min = 0, max = 1_000_000) int second
    ) {
        int lower = Math.min(first, second);
        int higher = Math.max(first, second);

        assertTrue(
                policy.discountFor(lower) <= policy.discountFor(higher)
        );
    }
}
```

Property này khảo sát nhiều cặp subtotal, bao gồm cặp nằm hai phía ngưỡng. Nó có thể phát hiện một nhánh điều kiện hoặc phép tính làm mức giảm giảm bất thường khi subtotal tăng. Thuộc tính chỉ đúng vì chính sách đã quy định tỷ lệ và ngưỡng như trên; với chính sách có trần giảm, giới hạn theo hạng khách hàng hoặc các bậc ưu đãi không đơn điệu, cần xem xét lại property trước khi áp dụng.

### Thuộc tính không giảm dưới ngưỡng

Có thể mô tả một miền đầu vào mà kết quả phải bằng `0`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.constraints.IntRange;

class DiscountPolicyBelowThresholdTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Property
    void givesNoDiscountBelowMinimum(
            @ForAll @IntRange(min = 0, max = 199_999) int subtotal
    ) {
        assertEquals(0, policy.discountFor(subtotal));
    }
}
```

Property này kiểm tra một miền rộng dưới ngưỡng. Nó bổ sung cho ví dụ ngay dưới ngưỡng, nhưng không thay thế test cụ thể tại `199_999`, `200_000` và `200_001` vì các ví dụ đó dễ đọc và thể hiện rõ ranh giới.

## Kết hợp hai cách trong chu trình Red–Green–Refactor

Một cách làm hiệu quả là bắt đầu từ ví dụ cụ thể để xác định yêu cầu, rồi khái quát thành thuộc tính:

1. **Chọn hành vi nghiệp vụ.** Ví dụ chính sách giảm giá 10% từ một ngưỡng.
2. **Viết ví dụ cụ thể.** Kiểm tra ngay dưới ngưỡng, đúng ngưỡng, trên ngưỡng và đầu vào không hợp lệ.
3. **Chạy Red.** Xác nhận test thất bại vì hành vi chưa được triển khai hoặc đang sai.
4. **Triển khai tối thiểu.** Viết mã đủ để các ví dụ đạt.
5. **Tìm quy luật tổng quát.** Mức giảm luôn không âm, không vượt subtotal và không giảm khi subtotal tăng.
6. **Viết property test.** Tạo generator cho miền hợp lệ và xác nhận các quy luật.
7. **Chạy cả hai nhóm test.** Ví dụ xác nhận các mốc nghiệp vụ; property test khảo sát nhiều đầu vào.
8. **Phân tích phản ví dụ.** Nếu property thất bại, đọc seed và dữ liệu đã shrink, xác định lỗi hoặc xem lại tính đúng đắn của property.
9. **Tạo regression example.** Khi đã tìm được trường hợp cụ thể gây lỗi, thêm nó vào bộ ví dụ nếu nó đại diện cho một lỗi hoặc ranh giới đáng bảo vệ.
10. **Refactor.** Cải thiện cấu trúc mà không thay expected hay ý nghĩa thuộc tính.

```mermaid
flowchart TD
    A[Đọc yêu cầu và xác định oracle] --> B[Viết ví dụ cụ thể]
    B --> C[Red rồi Green]
    C --> D[Xác định quy luật tổng quát]
    D --> E[Thiết kế miền dữ liệu và generator]
    E --> F[Viết property test]
    F --> G{Có phản ví dụ?}
    G -->|Có| H[Đọc seed và shrink]
    H --> I[Xác định lỗi hoặc sửa property]
    I --> J[Thêm ví dụ hồi quy nếu cần]
    J --> F
    G -->|Không| K[Chạy cả example và property tests]
    K --> L[Refactor và chạy lại]
```

Không nhất thiết mọi property test phải được viết sau khi toàn bộ implementation đã hoàn tất. Có thể dùng property test ngay trong quá trình phát triển khi quy luật đã rõ. Điều quan trọng là mỗi lần thay đổi vẫn có tín hiệu Red–Green có ý nghĩa và expected không được suy ra từ chính logic đang kiểm thử.

## Thiết kế generator tốt

Generator quyết định miền đầu vào mà property test khảo sát. Generator không tốt có thể tạo quá nhiều dữ liệu vô nghĩa hoặc bỏ qua các vùng quan trọng.

### Tạo dữ liệu hợp lệ theo miền

Với một đối tượng nghiệp vụ có nhiều trường, không nên sinh từng trường độc lập rồi để phần lớn dữ liệu vi phạm bất biến. Ví dụ, một dòng hàng có đơn giá không âm và số lượng dương:

```java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.Combinators;
import net.jqwik.api.Provide;

record OrderLine(int unitPrice, int quantity) {
    int lineTotal() {
        return unitPrice * quantity;
    }
}

class OrderLineProperties {
    @Provide
    Arbitrary<OrderLine> validOrderLines() {
        Arbitrary<Integer> prices = Arbitraries.integers().between(0, 500_000);
        Arbitrary<Integer> quantities = Arbitraries.integers().between(1, 20);

        return Combinators.combine(prices, quantities)
                .as(OrderLine::new);
    }
}
```

Generator kết hợp hai miền đã xác định để chỉ tạo dòng hàng hợp lệ. Nếu phép nhân có thể tràn kiểu `int`, hãy giới hạn miền phù hợp hoặc chuyển mô hình sang `long`; generator phải phản ánh cả giới hạn số học của kiểu dữ liệu.

### Bao gồm giá trị biên có chủ đích

Random generator có thể ít khi chọn đúng một giá trị rất quan trọng như `200_000`. Với property-based testing, hãy cấu hình generator để thường xuyên bao gồm các giá trị biên hoặc viết example test riêng cho chúng. Một generator có thể kết hợp:

- Các giá trị nhỏ và lớn trong miền.
- Giá trị ngay dưới, đúng tại và ngay trên ngưỡng.
- Giá trị bằng `0` hoặc giá trị tối đa hợp lệ.
- Dữ liệu rỗng, một phần tử và nhiều phần tử nếu hợp đồng cho phép.
- Các tổ hợp trạng thái hiếm nhưng có rủi ro cao.

Không dựa vào xác suất ngẫu nhiên để bảo đảm một ranh giới quan trọng sẽ được chọn. Ví dụ test tường minh là cách chắc chắn và dễ hiểu để bảo vệ mốc đó.

### Tránh generator tạo dữ liệu không liên quan

Nếu test chỉ chấp nhận số lượng dương, đừng để phần lớn lượt sinh tạo số âm rồi dùng assumption để bỏ qua. Hãy sinh trực tiếp trong miền hợp lệ bằng `between(1, max)`. Assumption phù hợp khi điều kiện hợp lệ phụ thuộc vào nhiều trường và khó biểu diễn trực tiếp, nhưng nếu quá nhiều mẫu bị loại, test có thể chạy ít trường hợp hữu ích hơn dự kiến.

### Sinh cả dữ liệu không hợp lệ khi cần kiểm tra validation

Không phải property test nào cũng chỉ sinh dữ liệu hợp lệ. Có thể tạo generator cho đầu vào sai để xác nhận hệ thống luôn từ chối đúng cách. Hãy tách miền hợp lệ và miền không hợp lệ thành property riêng để thuộc tính không bị mơ hồ.

Ví dụ, với số lượng dòng hàng:

- Property hợp lệ: mọi quantity từ `1` trở lên được tính tổng theo hợp đồng.
- Property không hợp lệ: mọi quantity bằng `0` hoặc âm bị từ chối.

Khi generator cố ý sinh đầu vào không hợp lệ, expected là hành vi từ chối, không phải một kết quả tính toán tùy ý.

## Shrinking và xử lý phản ví dụ

Khi một property thất bại, công cụ thường cố thu nhỏ dữ liệu để tìm một trường hợp đơn giản hơn nhưng vẫn làm thuộc tính thất bại. Quá trình đó gọi là *shrinking*.

Ví dụ, một test xử lý danh sách 40 dòng hàng thất bại. Shrinking có thể giảm danh sách xuống còn hai dòng, rồi giảm đơn giá và số lượng đến giá trị nhỏ nhất vẫn tái hiện lỗi. Phản ví dụ nhỏ giúp nhìn ra lỗi như:

- Tràn số khi nhân đơn giá với số lượng.
- Xử lý sai danh sách rỗng.
- Không xử lý phần tử trùng.
- Lỗi tại ngưỡng hoặc khi số lượng bằng `1`.
- Một điều kiện chỉ sai với giá trị âm hoặc cực lớn.

Khi property thất bại, không nên lập tức sửa implementation. Trước tiên:

1. Lưu seed, phiên bản thư viện và đầu vào đã shrink.
2. Kiểm tra phản ví dụ có nằm trong miền hợp lệ hay không.
3. Đối chiếu thuộc tính với hợp đồng và ví dụ nghiệp vụ.
4. Xác định lỗi nằm ở sản phẩm, generator hay chính property.
5. Tái hiện trường hợp nhỏ bằng một test cụ thể.
6. Sửa implementation hoặc property theo quyết định đã xác nhận.

Một phản ví dụ nằm ngoài miền hợp lệ có thể cho thấy generator chưa được giới hạn đúng. Một phản ví dụ hợp lệ nhưng khiến property thất bại có thể là lỗi sản phẩm hoặc bằng chứng rằng thuộc tính đã giả định quá mạnh. Cả hai đều cần được phân tích, không được bỏ qua chỉ để làm test xanh.

## Ví dụ thuộc tính cho các loại hành vi khác

### Sắp xếp: thứ tự và bảo toàn phần tử

Với hàm sắp xếp danh sách số nguyên, có thể kiểm tra hai thuộc tính:

- Kết quả đã sắp xếp theo thứ tự không giảm.
- Kết quả chứa đúng các phần tử đầu vào, kể cả số lần xuất hiện của phần tử trùng.

Ví dụ theo ví dụ có thể kiểm tra `sort([3, 1, 2]) = [1, 2, 3]`. Property test có thể sinh danh sách nhiều kích thước, bao gồm phần tử trùng, số âm và danh sách rỗng để xác nhận hai thuộc tính tổng quát. Cần dùng phép kiểm tra độc lập để xác nhận thứ tự và tần suất phần tử; không gọi lại chính hàm sắp xếp để tạo expected.

### Chuẩn hóa: tính idempotent

Nếu hàm chuẩn hóa chuỗi được định nghĩa sao cho đầu ra đã ở dạng chuẩn, gọi lại lần nữa không được thay đổi kết quả:

```java
@Property
void normalizationIsIdempotent(@ForAll("inputStrings") String input) {
    String once = normalizer.normalize(input);
    String twice = normalizer.normalize(once);

    assertEquals(once, twice);
}
```

Property này phù hợp khi hợp đồng thực sự yêu cầu tính idempotent. Nó không thay thế ví dụ cho ký tự Unicode, khoảng trắng, chữ hoa/thường hoặc ký tự không được hỗ trợ. Generator cần tạo chuỗi theo miền đầu vào mà normalizer cam kết xử lý.

### Mã hóa và giải mã: round trip

Nếu một encoder và decoder được thiết kế thành cặp nghịch đảo trong miền dữ liệu hợp lệ, có thể kiểm tra:

```java
@Property
void decodingEncodedValueReturnsOriginal(@ForAll("validValues") String value) {
    assertEquals(value, decoder.decode(encoder.encode(value)));
}
```

Đây là quan hệ round-trip. Tuy nhiên, với phép mã hóa có chuẩn hóa hoặc mất thông tin theo thiết kế, property cần phản ánh đúng dạng chuẩn thay vì yêu cầu khôi phục nguyên văn. Cũng cần có test ví dụ cho byte đặc biệt, Unicode, chuỗi rỗng và ký tự dành riêng.

### Tổng đơn hàng: không phụ thuộc thứ tự dòng

Nếu tổng đơn hàng chỉ là tổng các dòng và không có quy tắc phụ thuộc vị trí, hoán vị danh sách dòng không được làm thay đổi tổng. Có thể sinh danh sách rồi kiểm tra tổng trước và sau khi hoán vị. Property này phát hiện lỗi khi implementation vô tình bỏ phần tử, phụ thuộc chỉ số hoặc dừng sớm.

## Kết hợp kiểm thử theo ví dụ, property và kiểm thử dựa trên mô hình

Ba cách tiếp cận có thể bổ sung cho nhau:

| Cách tiếp cận | Mô tả | Khi hữu ích |
|---|---|---|
| Example-based | Chọn đầu vào và expected cụ thể. | Quy tắc nghiệp vụ, trường hợp biên, regression test. |
| Property-based | Sinh nhiều đầu vào và kiểm tra quy luật tổng quát. | Miền dữ liệu lớn, bất biến, quan hệ giữa các thao tác. |
| Model-based | So sánh hệ thống với một mô hình hoặc máy trạng thái độc lập. | Quy trình nhiều trạng thái, chuyển trạng thái phức tạp, giao dịch. |

Ví dụ, với vòng đời đơn hàng, test theo ví dụ có thể kiểm tra `PENDING -> CONFIRMED` khi thanh toán thành công. Property test có thể xác nhận mọi chuyển trạng thái đều giữ các bất biến như đơn đã hủy không thể được xác nhận lại. Model-based testing có thể sinh chuỗi thao tác và so sánh trạng thái hệ thống với một mô hình đơn giản độc lập.

Không cần áp dụng cả ba cho mọi module. Chọn cách phù hợp với bản chất của hành vi và chi phí duy trì.

## Property test không thay thế kiểm thử ví dụ và kiểm thử tích hợp

Property test chạy nhiều đầu vào nhưng không tự chứng minh rằng oracle đúng. Nếu thuộc tính được viết sai, test có thể xanh cho hàng nghìn trường hợp mà vẫn xác nhận một quy tắc không đúng nghiệp vụ. Nếu generator bỏ sót miền rủi ro, số lần chạy lớn cũng không giúp.

Property test ở cấp unit thường dùng dữ liệu trong bộ nhớ và không kiểm tra trực tiếp:

- Cấu hình HTTP client hoặc serialization với đối tác thật.
- Transaction, isolation level hoặc locking của database.
- Tương thích schema giữa consumer và provider.
- Quyền, cấu hình và tài nguyên trong môi trường production-like.
- Các tác dụng phụ ngoài hệ thống.

Vì vậy, hãy giữ các integration test và contract test cần thiết. Property test có thể được dùng ở cấp tích hợp nếu có generator an toàn và môi trường được cô lập, nhưng không nên tạo tải ngẫu nhiên lên dịch vụ production.

## Tích hợp vào CI và kiểm soát thời gian chạy

Property test có thể sinh nhiều trường hợp hơn một unit test thông thường. Cần cân bằng số lần thử với tốc độ phản hồi:

- Dùng số lượt vừa phải trong vòng phát triển nhanh để nhận phản hồi sớm.
- Tăng số lượt hoặc miền dữ liệu trong CI theo rủi ro và thời gian cho phép.
- Cố định hoặc lưu seed khi cần tái hiện một lần chạy.
- Khi thất bại, lưu báo cáo, seed và dữ liệu đã shrink.
- Tách property test nặng hoặc kiểm thử stress khỏi nhóm unit test nhanh nếu cần.
- Không dựa vào việc chạy nhiều lần để bù cho generator yếu hoặc thuộc tính không rõ.

Trong jqwik, cấu hình số lần thử có thể được đặt ở annotation hoặc cấu hình framework theo phiên bản đang dùng. Nên dùng cấu hình chung của dự án để tránh mỗi test tự chọn một mức tùy tiện. Các test có chi phí khác nhau có thể được phân nhóm theo tag hoặc task riêng.

Một lần chạy property test thất bại phải có đủ thông tin để tái hiện. Giữ seed, tên property, dữ liệu phản ví dụ và phiên bản dependency trong artifact CI. Khi đã sửa lỗi, thêm regression example nếu trường hợp đó có ý nghĩa riêng, rồi tiếp tục giữ property tổng quát để kiểm tra các đầu vào khác.

## Những sai lầm thường gặp

- **Dùng random mà không có property:** sinh hàng nghìn đầu vào nhưng chỉ kiểm tra không ném lỗi. Xác định quy luật có ý nghĩa trước khi sinh dữ liệu.
- **Property lặp lại implementation:** expected được tính bằng cùng thuật toán với mã sản phẩm. Dùng bất biến hoặc quan hệ độc lập.
- **Chỉ dùng property, bỏ ví dụ nghiệp vụ:** người đọc khó hiểu các ngưỡng và quyết định quan trọng. Giữ ví dụ cụ thể cho hành vi cốt lõi.
- **Generator sinh quá nhiều dữ liệu không hợp lệ:** test tốn lượt chạy vào các trường hợp bị loại. Tạo generator theo miền hợp lệ hoặc tách property cho validation.
- **Dùng assumption quá nhiều:** phần lớn mẫu bị bỏ qua và số trường hợp hữu ích thấp. Mô hình hóa miền ngay trong generator.
- **Không đưa giá trị biên vào generator hoặc example:** random có thể không chọn đúng ngưỡng. Viết test tường minh tại biên.
- **Bỏ qua phản ví dụ đã shrink:** lỗi có thể quay lại hoặc khó điều tra. Lưu seed và chuyển trường hợp quan trọng thành regression test.
- **Cho rằng mọi property đều đúng:** thuộc tính có thể giả định sai hoặc không phù hợp với chính sách. Đối chiếu với oracle và chủ sở hữu nghiệp vụ.
- **Dùng miền quá rộng gây tràn số ngoài phạm vi:** generator tạo giá trị mà kiểu dữ liệu hoặc hợp đồng không hỗ trợ. Chọn miền và kiểu số phù hợp.
- **Chỉ tăng số lượt chạy:** nhiều lượt không sửa được generator nghèo hoặc thuộc tính yếu. Cải thiện chất lượng dữ liệu và quy luật.
- **Dùng property test thay integration test:** không kiểm tra được giao thức, transaction hoặc cấu hình thật. Bổ sung kiểm thử tại ranh giới cần thiết.

## Checklist thiết kế bộ kiểm thử kết hợp

- [ ] Yêu cầu và oracle đã được làm rõ trước khi viết test.
- [ ] Có ví dụ cụ thể cho luồng chính, trường hợp biên và đầu vào không hợp lệ.
- [ ] Mỗi property diễn đạt một quy luật tổng quát có ý nghĩa độc lập với implementation.
- [ ] Miền đầu vào được xác định rõ, bao gồm giới hạn kiểu dữ liệu và bất biến của đối tượng.
- [ ] Generator tạo dữ liệu phù hợp; không dựa vào assumption để loại phần lớn mẫu.
- [ ] Giá trị biên quan trọng được kiểm tra bằng ví dụ hoặc được generator ưu tiên có chủ đích.
- [ ] Property có thể phát hiện kết quả sai, không chỉ xác nhận hàm không ném lỗi.
- [ ] Seed và phản ví dụ được lưu để tái lập khi thất bại.
- [ ] Trường hợp thất bại quan trọng được chuyển thành regression example.
- [ ] Property test và example test chạy cùng nhau trong pipeline phù hợp.
- [ ] Integration/contract test vẫn bảo vệ các ranh giới mà unit property test không bao phủ.
- [ ] Số lượt thử và thời gian chạy phù hợp với vòng phản hồi TDD và CI.

Kết hợp kiểm thử theo ví dụ với kiểm thử dựa trên thuộc tính giúp bộ kiểm thử vừa thể hiện rõ các quyết định nghiệp vụ, vừa khảo sát rộng những quy luật phải luôn đúng. Ví dụ cụ thể tạo mốc dễ hiểu và bảo vệ ranh giới; property test tìm thêm phản ví dụ trong miền dữ liệu; shrinking giúp thu nhỏ lỗi thành trường hợp có thể điều tra. Khi oracle và generator được thiết kế cẩn thận, hai cách tiếp cận hỗ trợ chu trình Red–Green–Refactor với phản hồi sâu hơn và độ tin cậy cao hơn.
