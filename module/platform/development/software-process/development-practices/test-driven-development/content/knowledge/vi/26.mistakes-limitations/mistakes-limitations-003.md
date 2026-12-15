# Sao chép thuật toán triển khai vào phần tính kết quả mong đợi

Một kiểm thử chỉ có giá trị khi nó có thể phát hiện chương trình tạo ra kết quả sai. Nếu phần tính kết quả mong đợi (expected) sao chép chính thuật toán đang được kiểm tra, cả hai có thể mắc cùng một lỗi và kiểm thử vẫn xanh. Đây là một dạng **common-mode error**: phần triển khai và phần kiểm chứng cùng dựa trên một giả định hoặc một cách tính sai.

Trong Test-Driven Development (TDD), expected cần xuất phát từ hợp đồng, quy tắc nghiệp vụ, ví dụ đã được xác nhận hoặc một nguồn tham chiếu độc lập. Với ví dụ nhỏ, hãy tính kết quả cụ thể bằng tay và ghi thành hằng số dễ đọc. Với thuật toán phức tạp, hãy dùng bộ dữ liệu chuẩn, mô hình tham chiếu độc lập hoặc các thuộc tính/metamorphic relations có căn cứ. Không gọi lại phương thức đang kiểm thử để tạo expected và không chép nguyên vòng lặp, điều kiện hay công thức của production code vào test helper.

## 1. Vì sao expected phải độc lập?

Một test thường có ba phần:

1. **Arrange:** Chuẩn bị đầu vào và trạng thái ban đầu.
2. **Act:** Gọi hành vi cần kiểm tra.
3. **Assert:** So sánh kết quả thực tế (actual) với expected hoặc kiểm tra một thuộc tính của kết quả.

Expected là oracle của kiểm thử: nó thể hiện kết quả nào được xem là đúng. Nếu oracle được tạo bằng cùng thuật toán với production code, test không còn một nguồn đánh giá độc lập.

Ví dụ, yêu cầu quy định tổng tiền của giỏ hàng là tổng `đơn giá × số lượng` của từng dòng. Nếu test tính expected bằng một vòng lặp sao chép từ `CartTotalCalculator`, một lỗi như bỏ qua dòng cuối hoặc dùng sai trường số lượng có thể xuất hiện ở cả hai nơi. Test khi đó xác nhận hai đoạn mã giống nhau chứ không xác nhận hợp đồng nghiệp vụ.

Một expected độc lập nên trả lời câu hỏi: **Theo yêu cầu đã xác nhận, với dữ liệu cụ thể này, kết quả phải là gì?** Nó không nên trả lời: “Đoạn mã hiện tại sẽ tính ra gì nếu tôi chạy lại cùng cách tính?”.

## 2. Những cách tạo expected dễ mắc lỗi

### 2.1. Gọi chính phương thức đang kiểm thử

Đây là trường hợp rõ ràng nhất:

```java
long expected = calculator.subtotal(lines);
long actual = calculator.subtotal(lines);

assertEquals(expected, actual);
```

Hai giá trị đến từ cùng một lời gọi và cùng thuật toán. Assertion gần như luôn đạt, kể cả khi `subtotal` trả về kết quả sai.

### 2.2. Chép lại thuật toán vào test helper

Giả sử production code tính tổng bằng cách duyệt từng dòng:

```java
long subtotal(List<CartLine> lines) {
    long total = 0L;
    for (CartLine line : lines) {
        total += line.unitPriceCents() * line.quantity();
    }
    return total;
}
```

Một helper trong test lặp lại cùng vòng lặp không tạo ra oracle độc lập:

```java
private long expectedSubtotal(List<CartLine> lines) {
    long total = 0L;
    for (CartLine line : lines) {
        total += line.unitPriceCents() * line.quantity();
    }
    return total;
}
```

Nếu cả hai cùng quên xử lý overflow, cùng bỏ qua một loại dòng hoặc cùng hiểu sai đơn vị tiền, test vẫn có thể đạt. Việc đổi tên biến hoặc chuyển công thức sang một helper khác không làm cho thuật toán trở nên độc lập.

### 2.3. Dùng một triển khai khác nhưng cùng giả định sai

Không phải cứ viết hai đoạn code khác cú pháp là đã có hai oracle độc lập. Ví dụ, production dùng `stream().mapToLong(...).sum()` còn test dùng vòng `for` nhưng cả hai đều giả định số lượng luôn dương và không kiểm tra giới hạn số học. Hai cách viết có thể cùng bỏ sót một yêu cầu.

Hãy độc lập ở mức **nguồn kỳ vọng và giả định**, không chỉ ở hình thức code. Expected cần được suy ra từ yêu cầu hoặc dữ liệu chuẩn đã được xác nhận.

### 2.4. Tạo snapshot từ actual rồi chấp nhận ngay

Golden master hoặc snapshot test có thể ghi lại đầu ra hiện tại để phát hiện thay đổi về sau. Nhưng nếu snapshot được tạo tự động từ một triển khai đang có lỗi rồi được chấp nhận mà không review, test sẽ đóng băng cả lỗi đó. Snapshot chỉ là oracle đáng tin cậy khi baseline được kiểm tra và xác nhận với hợp đồng.

## 3. Ví dụ: kiểm tra tổng tiền giỏ hàng

Giả sử hợp đồng đơn giản quy định:

- Tổng tiền bằng tổng của `đơn giá tính bằng cent × số lượng` cho mọi dòng.
- Đầu vào của ví dụ chỉ dùng đơn giá và số lượng không âm, không gây tràn `long`.
- Giỏ hàng rỗng có tổng bằng 0.

Mô hình dòng hàng:

```java
public record CartLine(long unitPriceCents, int quantity) {}
```

Triển khai cần kiểm tra:

```java
import java.util.List;

public final class CartTotalCalculator {
    public long subtotal(List<CartLine> lines) {
        long total = 0L;
        for (CartLine line : lines) {
            total += line.unitPriceCents() * line.quantity();
        }
        return total;
    }
}
```

Test không nên viết một helper lặp lại vòng lặp trên. Với fixture nhỏ, có thể tính expected trực tiếp từ từng dòng:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class CartTotalCalculatorTest {
    private final CartTotalCalculator calculator = new CartTotalCalculator();

    @Test
    void sumsThePriceOfEachLine() {
        var lines = List.of(
            new CartLine(1_250L, 2),
            new CartLine(3_000L, 1)
        );

        long actual = calculator.subtotal(lines);

        // 1.250 × 2 + 3.000 × 1 = 5.500 cent.
        assertEquals(5_500L, actual);
    }

    @Test
    void returnsZeroForAnEmptyCart() {
        assertEquals(0L, calculator.subtotal(List.of()));
    }
}
```

Expected `5_500` được tính từ fixture và quy tắc đã nêu: `1_250 × 2 = 2_500`, cộng `3_000 × 1` bằng `5_500`. Đây là một oracle nhỏ, minh bạch và không phụ thuộc vào cách production duyệt danh sách.

Nếu production vô tình chỉ cộng `unitPriceCents()` mà quên nhân `quantity()`, test sẽ thất bại. Nếu production bỏ qua một dòng, expected vẫn giữ nguyên vì nó được ghi độc lập.

Các ví dụ này giả định miền đầu vào đã xác định. Nếu số lượng âm, đơn giá âm hoặc overflow có ý nghĩa trong hệ thống, cần bổ sung yêu cầu và test riêng; không nên ngầm coi các giả định trong ví dụ minh họa là hợp đồng chung cho mọi ứng dụng.

## 4. Ví dụ: kiểm thử ngưỡng giảm giá bằng expected tường minh

Giả sử quy tắc đã được xác nhận:

- Tổng tiền từ 10.000 cent trở lên được giảm 10%.
- Dưới ngưỡng không giảm.
- Kết quả giảm giá được làm tròn xuống theo đơn vị cent bằng phép chia nguyên.
- Tổng tiền âm không hợp lệ.

Một cách kiểm thử tốt là dùng các ví dụ độc lập ở hai phía và đúng tại ngưỡng:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class DiscountPolicyTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Test
    void givesNoDiscountBelowThreshold() {
        assertEquals(0L, policy.discountFor(9_999L));
    }

    @Test
    void appliesTenPercentAtThreshold() {
        assertEquals(1_000L, policy.discountFor(10_000L));
    }

    @Test
    void roundsDownToWholeCentAboveThreshold() {
        assertEquals(1_000L, policy.discountFor(10_009L));
    }

    @Test
    void rejectsNegativeTotal() {
        assertThrows(
            IllegalArgumentException.class,
            () -> policy.discountFor(-1L)
        );
    }
}
```

Các expected được suy ra trực tiếp từ quy tắc: 9.999 dưới ngưỡng nên giảm 0; 10.000 × 10% bằng 1.000; 10.009 × 10% bằng 1.000,9 cent và làm tròn xuống còn 1.000 cent. Nếu chính sách làm tròn thực tế là half-up hoặc half-even, expected và ví dụ phải đổi theo đặc tả đó.

Không viết `assertEquals(policy.discountFor(total), policy.discountFor(total))` hoặc gọi một helper dùng cùng công thức để tính expected. Các test cần có khả năng phát hiện việc thay `>=` thành `>`, bỏ quy tắc ngưỡng hoặc đổi cách làm tròn.

## 5. Expected nên đến từ đâu?

Nguồn expected phù hợp tùy loại hành vi:

| Nguồn | Cách dùng | Điều cần kiểm soát |
|---|---|---|
| Quy tắc nghiệp vụ đã xác nhận | Tính kết quả cho fixture nhỏ bằng tay | Viết rõ đơn vị, ngưỡng, làm tròn và trường hợp biên. |
| Ví dụ chuẩn do chuyên gia nghiệp vụ cung cấp | Dùng input/output đã được duyệt | Ghi nguồn, phiên bản và ngữ cảnh của ví dụ. |
| Tiêu chuẩn hoặc đặc tả giao thức | Dùng test vector được công bố | Đảm bảo đúng phiên bản tiêu chuẩn và profile được áp dụng. |
| Bộ dữ liệu vàng (golden data) | So sánh đầu ra với fixture được review | Không tự động chấp nhận snapshot chưa xác minh. |
| Mô hình tham chiếu độc lập | Đối chiếu thuật toán chính với implementation khác | Mô hình tham chiếu phải độc lập về logic và giả định. |
| Quan hệ/metamorphic property | Kiểm tra quan hệ giữa nhiều đầu vào/đầu ra | Cần có ít nhất một số ví dụ tuyệt đối để neo kết quả. |
| Invariant của miền | Kiểm tra điều luôn phải đúng | Invariant không thay thế việc xác nhận kết quả cụ thể. |

Với ví dụ nhỏ, expected literal thường tốt nhất vì dễ đọc và review. Với thuật toán lớn, có thể cần bộ vector chuẩn, dữ liệu tham chiếu hoặc nhiều phương pháp kiểm chứng bổ sung.

## 6. Khi nào dùng bảng dữ liệu và parameterized tests?

Một bảng ví dụ có thể làm rõ các trường hợp biên mà không cần chép thuật toán. JUnit Jupiter hỗ trợ `@ParameterizedTest` và `@CsvSource`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class DiscountBoundaryTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @ParameterizedTest
    @CsvSource({
        "0, 0",
        "9999, 0",
        "10000, 1000",
        "10009, 1000",
        "20000, 2000"
    })
    void calculatesDiscountFromSpecifiedExamples(long total, long expected) {
        assertEquals(expected, policy.discountFor(total));
    }
}
```

Các cặp input/expected được ghi rõ theo yêu cầu. Đây là bảng dữ liệu kiểm thử, không phải một thuật toán thứ hai. Khi thêm một hàng, hãy giải thích được vì sao expected đúng.

Parameterized test đặc biệt hữu ích cho:

- Giá trị ngay dưới, đúng tại và ngay trên ngưỡng.
- Giá trị rỗng, nhỏ nhất, lớn nhất và trường hợp không hợp lệ.
- Nhiều định dạng được hỗ trợ theo cùng một quy tắc.
- Một tập test vector chuẩn của giao thức hoặc thuật toán.

Không nên thêm hàng dữ liệu chỉ để tăng số lượng test. Mỗi hàng nên đại diện cho một điều kiện hoặc một rủi ro cụ thể.

## 7. Thuật toán phức tạp cần oracle độc lập như thế nào?

Với thuật toán đơn giản, tính expected bằng tay là phù hợp. Với thuật toán phức tạp như tính thuế theo nhiều bậc, phân bổ tiền, tối ưu lịch, mã hóa, nén hoặc xử lý hình học, việc tính từng kết quả bằng tay có thể tốn công và dễ sai. Có thể dùng một hoặc nhiều cách sau.

### 7.1. Dùng test vector đã được xác nhận

Một test vector gồm đầu vào và kết quả chuẩn đã được xác nhận từ tiêu chuẩn, tài liệu chính thức, chuyên gia hoặc một hệ thống tham chiếu đáng tin cậy.

Ví dụ, nếu triển khai parser theo một tiêu chuẩn, hãy lấy vector hợp lệ và không hợp lệ từ bộ test của tiêu chuẩn đúng phiên bản. Không tự tạo expected bằng cách chạy parser đang phát triển rồi lưu đầu ra đó làm chuẩn.

### 7.2. Dùng mô hình tham chiếu khác biệt thực sự

Trong một số trường hợp có thể so sánh implementation chính với một mô hình tham chiếu độc lập:

- Production dùng thuật toán tối ưu; reference dùng cách đơn giản hơn nhưng dễ kiểm tra.
- Production dùng thư viện hoặc database; reference dùng một mô hình toán học đã được xác nhận.
- Hai implementation được xây dựng độc lập từ cùng đặc tả, sau đó đối chiếu trên dữ liệu rộng.

Hai implementation phải độc lập ở cách biểu diễn và xử lý các trường hợp quan trọng. Nếu cả hai cùng được viết từ một đoạn code mẫu có lỗi hoặc cùng hiểu sai đặc tả, việc chúng cho cùng kết quả không chứng minh kết quả đúng.

### 7.3. Dùng golden master có review

Golden master lưu kết quả chuẩn của một tập đầu vào đại diện. Khi đầu ra thay đổi, test hiển thị khác biệt để người review quyết định thay đổi có đúng hay không.

Quy trình phù hợp:

1. Chọn đầu vào đại diện và xác định nguồn đáng tin cậy của expected.
2. Tạo baseline và review nội dung trước khi chấp nhận.
3. Lưu fixture ở định dạng dễ đọc hoặc dễ so sánh.
4. Khi output thay đổi, review diff và đối chiếu yêu cầu.
5. Chỉ cập nhật golden master khi thay đổi đã được xác nhận là có chủ đích.

Không nên có nút hoặc quy trình tự động “accept all snapshots” mà không xem xét khác biệt. Snapshot lớn cũng cần được chia nhỏ hoặc chuẩn hóa các trường không ổn định như timestamp, ID sinh ngẫu nhiên và thứ tự không được quy định.

### 7.4. Dùng metamorphic testing

Metamorphic testing kiểm tra quan hệ giữa kết quả của nhiều đầu vào khi không dễ biết expected tuyệt đối cho từng đầu vào. Ví dụ, nếu thứ tự dòng hàng không có ý nghĩa, hoán vị danh sách không được làm thay đổi tổng tiền:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class CartTotalMetamorphicTest {
    @Test
    void subtotalDoesNotDependOnLineOrder() {
        var firstOrder = List.of(
            new CartLine(1_250L, 2),
            new CartLine(3_000L, 1)
        );
        var reordered = List.of(
            new CartLine(3_000L, 1),
            new CartLine(1_250L, 2)
        );

        var calculator = new CartTotalCalculator();

        assertEquals(
            calculator.subtotal(firstOrder),
            calculator.subtotal(reordered)
        );
    }
}
```

Test này xác nhận tính bất biến theo thứ tự, không xác nhận tổng tuyệt đối đúng. Nếu calculator bỏ qua dòng cuối ở cả hai lần gọi, hai kết quả vẫn có thể bằng nhau. Vì vậy, hãy kết hợp metamorphic test với test vector độc lập như expected `5_500L` ở phần trước.

Một số quan hệ khác có thể hữu ích nếu được yêu cầu nghiệp vụ xác nhận:

- Thêm một dòng có giá trị 0 không làm thay đổi tổng.
- Tách một dòng có số lượng `n` thành hai dòng cùng đơn giá với tổng số lượng vẫn là `n` không làm đổi tổng.
- Tăng số lượng của một dòng có đơn giá dương không làm giảm tổng.
- Mã hóa rồi giải mã một giá trị hợp lệ phải khôi phục dữ liệu ban đầu, nếu giao thức quy định tính chất round-trip đó.

Không áp dụng một quan hệ chỉ vì nó có vẻ hợp lý. Ví dụ, việc tách dòng có thể làm thay đổi chiết khấu theo từng dòng; thứ tự có thể quan trọng với danh sách ưu tiên. Mỗi quan hệ cần dựa trên hợp đồng thực tế.

### 7.5. Dùng property-based testing

Property-based testing sinh nhiều đầu vào và kiểm tra các thuộc tính tổng quát. Nó có thể tìm trường hợp mà ví dụ thủ công chưa bao phủ. Tuy nhiên, property phải độc lập với cách triển khai.

Ví dụ thuộc tính “tổng tiền không âm khi mọi đơn giá và số lượng đều không âm” chỉ hữu ích nếu miền đầu vào đã xác định và không có overflow. Một property yếu như “kết quả bằng chính kết quả gọi lần nữa” hầu như không phát hiện lỗi thuật toán.

Khi một đầu vào ngẫu nhiên làm test thất bại, hãy lưu seed và dữ liệu cụ thể để tái hiện; sau đó thêm một test hồi quy tường minh cho trường hợp lỗi. Property-based testing bổ sung cho ví dụ chuẩn, không thay thế expected độc lập.

## 8. Phân biệt expected độc lập với việc lặp lại quy tắc

Một số test cần diễn đạt cùng quy tắc mà production thực hiện. Điều đó không sai. Vấn đề nằm ở cách tính expected.

Ví dụ, nếu hợp đồng nói “giảm 10% khi tổng tiền đạt ngưỡng”, test cần kiểm tra quy tắc 10%. Nhưng thay vì viết một hàm expected dùng cùng điều kiện và phép chia, hãy chọn các giá trị đại diện và ghi kết quả đã tính độc lập.

| Mục đích | Cách làm phù hợp | Cách làm dễ mắc lỗi |
|---|---|---|
| Kiểm tra tổng tiền | Fixture nhỏ và expected literal đã tính từ từng dòng | Helper test lặp vòng lặp production. |
| Kiểm tra ngưỡng | Bảng input/expected tại hai phía và đúng ngưỡng | Gọi lại policy để tính expected. |
| Kiểm tra sắp xếp | Danh sách expected tường minh cho tập dữ liệu nhỏ | Gọi cùng comparator/logic sort để tạo expected. |
| Kiểm tra serialization | JSON/bytes chuẩn được review hoặc assertion cấu trúc độc lập | Serialize actual lần nữa bằng cùng mapper để tạo expected. |
| Kiểm tra thuật toán phức tạp | Test vector chuẩn, reference độc lập và properties | Sao chép nguyên thuật toán sang test helper. |
| Kiểm tra snapshot | Golden master đã được xác minh và review diff | Tự động cập nhật snapshot sau mỗi lần test đỏ. |

## 9. Các rủi ro đặc biệt khi dùng test helper

Helper giúp giảm lặp, nhưng không nên che giấu nguồn expected.

- Helper tạo fixture có thể dùng chung dữ liệu tĩnh, khiến test phụ thuộc thứ tự chạy.
- Builder có thể áp dụng default value không đúng với tình huống đang kiểm tra.
- Hàm chuẩn hóa expected có thể dùng cùng code production hoặc cùng cấu hình sai.
- Factory có thể vô tình gọi service thật hoặc sinh timestamp/ID ngẫu nhiên.
- Một expected được tính từ dữ liệu actual đã bị biến đổi có thể che giấu lỗi chuyển đổi.

Hãy đặt tên helper thể hiện nguồn dữ liệu và quy tắc, ví dụ `anOrderWithTwoKnownLines()` hoặc `expectedTotalFromApprovedExample()`. Với các expected quan trọng, giữ phép tính hoặc literal ngay gần assertion để người review dễ xác minh.

Không cần tránh mọi helper. Helper tạo dữ liệu chuẩn hoặc dựng object thường rất hữu ích. Chỉ cần đảm bảo helper không lặp lại chính thuật toán cần kiểm tra và không làm mờ expected.

## 10. Làm sao biết test đủ nhạy để phát hiện lỗi?

Một test xanh không tự chứng minh rằng nó có thể phát hiện mọi lỗi liên quan. Hãy xem test có thất bại nếu triển khai bị thay đổi sai hay không.

Một số biến đổi có chủ đích để đánh giá độ nhạy:

- Bỏ qua dòng hàng đầu tiên hoặc cuối cùng.
- Dùng đơn giá thay vì `đơn giá × số lượng`.
- Đổi điều kiện `>=` thành `>` tại ngưỡng.
- Làm tròn lên thay vì làm tròn xuống.
- Dùng sai đơn vị như đồng thay vì cent.
- Đổi thứ tự ưu tiên khi hợp đồng yêu cầu thứ tự cụ thể.
- Bỏ qua trường bắt buộc khi serialize.

Nếu test vẫn xanh sau một biến đổi rõ ràng làm sai hợp đồng, bộ test có thể thiếu một ví dụ hoặc expected chưa đủ độc lập. Mutation testing tools có thể tự động tạo một số biến thể mã để đánh giá khả năng phát hiện của test suite. Mutation score là tín hiệu hữu ích, nhưng không phải bằng chứng đầy đủ về tính đúng: mutation có thể không tương đương với lỗi thực tế, và test vẫn có thể bỏ sót yêu cầu chưa được mô tả.

## 11. Quy trình xây dựng expected đáng tin cậy trong TDD

1. **Đọc hợp đồng:** Xác định quy tắc, đơn vị, giới hạn, cách làm tròn và điều kiện lỗi.
2. **Chọn ví dụ nhỏ:** Dùng dữ liệu mà người review có thể tự tính hoặc kiểm tra từ nguồn chuẩn.
3. **Ghi expected trước khi chạy implementation:** Không lấy actual làm expected.
4. **Viết test Red:** Chạy và xác nhận thất bại vì hành vi chưa được đáp ứng.
5. **Triển khai Green:** Viết mã vừa đủ và chạy lại test.
6. **Thêm ví dụ biên:** Chọn giá trị dưới, tại, trên ngưỡng và trường hợp không hợp lệ.
7. **Refactor:** Giữ expected độc lập; không di chuyển thuật toán production sang test helper.
8. **Bổ sung kiểm chứng khác:** Dùng test vector, reference model, metamorphic/property-based tests hoặc mutation testing khi phù hợp.
9. **Review thay đổi expected:** Mỗi lần cập nhật golden data hoặc expected cần có lý do nghiệp vụ và diff có thể kiểm tra.

## 12. Những cách làm nên tránh

| Cách làm | Vì sao nguy hiểm | Cách thay thế |
|---|---|---|
| Gọi phương thức đang test để tính expected | Actual và expected luôn dùng cùng logic | Dùng giá trị chuẩn độc lập. |
| Sao chép nguyên thuật toán vào helper | Hai bản sao có thể cùng lỗi | Dùng ví dụ tính tay hoặc reference khác biệt thực sự. |
| Lấy actual làm snapshot rồi chấp nhận ngay | Có thể đóng băng bug | Review baseline với yêu cầu trước khi chấp nhận. |
| Chỉ kiểm tra quan hệ giữa hai lần gọi | Cùng một lỗi có thể xuất hiện ở cả hai kết quả | Kết hợp với test vector có expected tuyệt đối. |
| Dùng property quá yếu | Test chạy nhiều dữ liệu nhưng ít phát hiện lỗi | Xây dựng property từ invariant đã xác nhận. |
| Tạo expected bằng cùng serializer/parser | Lỗi mapping có thể tự xác nhận | Dùng vector chuẩn hoặc parser/format độc lập. |
| Sửa expected để test xanh mà không kiểm tra yêu cầu | Test trở thành bản ghi của bug | Xác nhận thay đổi hợp đồng trước khi cập nhật expected. |

## 13. Checklist review expected

- [ ] Expected được suy ra từ yêu cầu hoặc nguồn chuẩn có thể xác định.
- [ ] Expected không gọi lại phương thức đang kiểm thử.
- [ ] Test helper không sao chép cùng vòng lặp, điều kiện hoặc công thức production.
- [ ] Đơn vị, độ chính xác và quy tắc làm tròn được ghi rõ.
- [ ] Có ví dụ ở các giá trị biên quan trọng.
- [ ] Dữ liệu chuẩn không được tự động chấp nhận từ actual chưa review.
- [ ] Metamorphic/property-based tests kiểm tra quan hệ có căn cứ và có test vector neo kết quả.
- [ ] Test có thể thất bại khi một biến thể sai của thuật toán được đưa vào.
- [ ] Expected thay đổi được review và có lý do nghiệp vụ.
- [ ] Helper tạo fixture không đưa vào trạng thái dùng chung hoặc randomness không kiểm soát.

## 14. Bài tập thực hành

Một `ShippingFeeCalculator` tính phí giao hàng theo hợp đồng:

- Đơn hàng dưới 500.000 đồng chịu phí 30.000 đồng.
- Đơn hàng từ 500.000 đồng trở lên được miễn phí.
- Tổng tiền âm không hợp lệ.

Hãy thực hiện:

1. Viết một test cho đơn hàng 499.999 đồng và ghi expected là 30.000 đồng từ yêu cầu.
2. Viết test cho đúng 500.000 đồng và ghi expected là 0 đồng.
3. Viết test cho 500.001 đồng và xác nhận expected vẫn là 0 đồng.
4. Tạo một helper expected cố ý sao chép điều kiện production, sau đó giải thích vì sao helper đó không tăng tính độc lập của oracle.
5. Thử thay đổi production từ `>= 500_000` thành `> 500_000`; xác nhận test tại ngưỡng phát hiện lỗi.
6. Viết một metamorphic test nếu có quan hệ hợp lệ, chẳng hạn thay đổi thứ tự các dòng hàng không làm thay đổi tổng tiền đơn hàng trước khi áp dụng phí.
7. Đề xuất một nguồn test vector độc lập hoặc cách review golden master nếu công thức phí có nhiều bậc và nhiều ngoại lệ.

Kết quả cần giải thích được mỗi expected đến từ đâu, giả định nào đang được kiểm tra và test nào có thể phát hiện lỗi nếu thuật toán bị thay đổi sai.

## Kết luận

Expected không nên là bản sao của cách production tính kết quả. Nếu cả hai dùng cùng thuật toán hoặc cùng giả định sai, kiểm thử có thể xanh dù hành vi sai. Hãy lấy expected từ hợp đồng đã xác nhận, ví dụ nhỏ có thể tính độc lập, test vector chuẩn hoặc mô hình tham chiếu thực sự độc lập. Với thuật toán phức tạp, kết hợp golden master đã review, metamorphic/property-based tests và mutation testing; đồng thời giữ một số expected tuyệt đối để neo kết quả. Trong TDD, oracle độc lập giúp Red có ý nghĩa, Green phản ánh đúng yêu cầu và Refactor vẫn được bảo vệ bởi kiểm thử có khả năng phát hiện lỗi.
