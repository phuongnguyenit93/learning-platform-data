# Tạo kết quả mong đợi độc lập với thuật toán đang được kiểm thử

Một assertion chỉ có giá trị khi kết quả mong đợi (expected result) có căn cứ độc lập với kết quả thực tế mà mã sản phẩm tạo ra. Nếu test dùng chính hàm đang kiểm thử để tính expected, hoặc sao chép nguyên thuật toán vào một helper trong test, hai bên có thể mắc cùng một lỗi và test vẫn xanh. Khi đó, test chỉ xác nhận rằng hai lần tính giống nhau, chứ chưa xác nhận phần mềm làm đúng yêu cầu.

Trong Test-Driven Development (TDD), test được viết trước mã sản phẩm và trở thành một ví dụ có thể chạy của hành vi đã xác nhận. Vì vậy, trước khi viết assertion, hãy xác định nguồn nào cho biết kết quả đúng: quy tắc nghiệp vụ, ví dụ đã được duyệt, phép tính độc lập, chuẩn bên ngoài hoặc một thuộc tính có thể kiểm chứng. Sau đó đưa expected vào test theo cách rõ ràng, có thể giải thích và truy vết. Đây là cách để chu trình Red–Green–Refactor tạo phản hồi đáng tin cậy.

Bài học thuộc mô-đun `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`, chương **Assertion**. Mô-đun thực hành TDD, JUnit, test double, kiểm thử trường hợp biên và xử lý phụ thuộc để giúp nhóm thay đổi mã an toàn.

## 1. Assertion cần một nguồn xác định điều gì là đúng

Assertion so sánh một kết quả quan sát được với điều mà test mong đợi. Ví dụ:

```java
assertEquals(100_000, discountPolicy.discountFor(1_000_000));
```

Trong đó:

- `100_000` là expected result.
- `discountPolicy.discountFor(1_000_000)` là actual result được tính khi test chạy.
- `assertEquals` làm test thất bại nếu hai giá trị không bằng nhau.

Điều quan trọng là con số `100_000` phải có căn cứ từ quy tắc được xác nhận hoặc phép tính độc lập. Nếu người viết lấy nó từ chính kết quả hiện tại của `discountPolicy`, assertion có thể vô tình chấp nhận lỗi đang tồn tại.

Trong kiểm thử, cơ chế hoặc tri thức giúp xác định kết quả đúng thường được gọi là **test oracle**. Oracle có thể là ví dụ nghiệp vụ đã duyệt, bảng kết quả tham chiếu, một phép tính độc lập, chuẩn được công nhận hoặc một thuộc tính đúng của hệ thống. Oracle không nhất thiết là một chương trình riêng; đôi khi đó là quy tắc và bộ ví dụ do chuyên gia nghiệp vụ xác nhận.

Một test có thể chạy ổn định, có tên rõ và dùng nhiều assertion nhưng vẫn không đáng tin nếu oracle sai. Do đó, chất lượng của expected result quan trọng ngang với chất lượng của mã test.

## 2. Vì sao không lấy expected từ chính thuật toán đang kiểm thử?

Giả sử hàm `discountFor` có nhiệm vụ tính mức giảm giá. Cách viết sau không kiểm tra được tính đúng đắn:

```java
@Test
void calculatesDiscount() {
    long subtotal = 1_000_000;
    long expected = discountPolicy.discountFor(subtotal);

    assertEquals(expected, discountPolicy.discountFor(subtotal));
}
```

Test gọi cùng một hàm hai lần. Nếu hàm luôn trả về 0 dù quy tắc yêu cầu giảm 100.000 đồng, cả expected và actual đều là 0 và test vẫn đạt.

Một biến thể khác cũng nguy hiểm là sao chép thuật toán sản phẩm vào helper trong test:

```java
// Không nên: helper test lặp lại chính quy tắc cài đặt trong production
private long expectedDiscount(long subtotal) {
    long rawDiscount = subtotal / 10;
    return Math.min(rawDiscount, 100_000);
}
```

Nếu thuật toán sản phẩm và helper cùng bỏ sót một điều kiện, ví dụ không xử lý đơn hàng dưới ngưỡng tối thiểu, test vẫn có thể xanh. Hai đoạn mã độc lập về vị trí file nhưng không độc lập về cách suy ra kết quả.

Các cách làm cần tránh:

- Gọi hàm đang kiểm thử để tạo expected rồi gọi lại hàm đó để lấy actual.
- Dùng một hàm production khác nhưng hàm đó chia sẻ cùng thuật toán hoặc cùng lỗi.
- Sao chép nguyên công thức, nhánh điều kiện và thứ tự xử lý vào helper test.
- Tự động cập nhật expected bằng kết quả mới của chương trình mà không xem xét quy tắc và nguồn dữ liệu.
- Dùng snapshot hiện tại làm chuẩn chỉ vì đó là đầu ra đang có, dù chưa xác minh đầu ra có đúng hay không.

Không phải mọi helper trong test đều sai. Helper tạo fixture, định dạng dữ liệu hoặc thực hiện phép tính tham chiếu thực sự độc lập có thể hữu ích. Điều cần tránh là tạo một bản sao của implementation rồi dùng nó làm oracle.

## 3. Ví dụ: lập expected từ quy tắc giảm giá đã xác nhận

Giả sử chủ sản phẩm đã xác nhận quy tắc sau cho một chương trình khuyến mãi:

- Tổng tiền hàng phải không âm.
- Nếu tổng tiền dưới 500.000 đồng, không được giảm giá.
- Từ 500.000 đồng trở lên, mức giảm bằng 10% tổng tiền hàng.
- Phần lẻ dưới một đồng được làm tròn xuống đến đồng nguyên.
- Mức giảm tối đa là 100.000 đồng.

Ta cần kiểm tra `DiscountPolicy.discountFor(subtotal)`. Trước khi viết test, tính expected trực tiếp từ quy tắc đã duyệt:

| Tổng tiền hàng | Phân tích theo quy tắc | Expected discount |
|---:|---|---:|
| 499.999 | Dưới ngưỡng 500.000 | 0 |
| 500.000 | 10% của 500.000 | 50.000 |
| 999.999 | 10% là 99.999,9; làm tròn xuống | 99.999 |
| 1.000.000 | 10% là 100.000 | 100.000 |
| 1.500.000 | 10% là 150.000; áp dụng mức trần | 100.000 |

Các expected trên được suy ra từ quy tắc nghiệp vụ và phép tính số học đơn giản. Chúng không được tạo bằng cách gọi `discountFor`. Nhờ vậy, nếu implementation quên ngưỡng, làm tròn sai hoặc không áp dụng mức trần, test có thể phát hiện.

Chuyển bảng kết quả thành test tham số hóa JUnit 5:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountPolicyTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @ParameterizedTest(name = "subtotal={0}, expected discount={1}")
    @CsvSource({
        "499999, 0",
        "500000, 50000",
        "999999, 99999",
        "1000000, 100000",
        "1500000, 100000"
    })
    void calculatesDiscountFromApprovedRules(long subtotal, long expectedDiscount) {
        long actualDiscount = policy.discountFor(subtotal);

        assertEquals(expectedDiscount, actualDiscount);
    }
}
```

Các số trong `@CsvSource` là dữ liệu tham chiếu được ghi rõ. Tên test mô tả quy tắc chung; báo cáo JUnit hiển thị từng tổng tiền và expected tương ứng. Nếu một giá trị thất bại, nhóm biết chính xác trường hợp nào cần điều tra.

Với đầu vào âm, quy tắc nói rõ phải từ chối. Ta có thể viết test riêng:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;

class DiscountPolicyValidationTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> policy.discountFor(-1));
    }
}
```

Test xác nhận loại ngoại lệ theo hợp đồng đã chọn. Nếu nghiệp vụ muốn trả về lỗi có cấu trúc thay vì ném ngoại lệ, expected cần phản ánh đúng hợp đồng đó.

## 4. Nguồn độc lập để xác định expected result

Không phải mọi bài toán đều có thể tính expected bằng một phép tính nhẩm. Có nhiều cách xây dựng oracle; hãy chọn cách phù hợp với loại hành vi và độ phức tạp của thuật toán.

### Quy tắc nghiệp vụ và ví dụ được phê duyệt

Với tính phí, thuế, chiết khấu, giới hạn tài khoản hoặc chuyển trạng thái, nguồn tốt thường là đặc tả đã duyệt và ví dụ do chủ sở hữu nghiệp vụ xác nhận. Ghi lại điều kiện, đơn vị, quy tắc làm tròn và trường hợp ngoại lệ. Nếu tài liệu chỉ nói “giảm khoảng 10%” mà chưa nêu ngưỡng hoặc cách làm tròn, chưa đủ căn cứ để tự chọn expected.

Ví dụ được duyệt nên bao gồm trường hợp bình thường, giá trị biên và trường hợp bị từ chối. Khi quy tắc thay đổi, người có thẩm quyền xác nhận bộ ví dụ mới và nhóm cập nhật test có truy vết.

### Tính toán độc lập bằng phương pháp khác

Với thuật toán số học hoặc biến đổi dữ liệu, có thể tính expected bằng một cách đơn giản, rõ ràng và khác với cách production triển khai. Ví dụ, nếu production dùng cấu trúc tối ưu để xử lý một lượng lớn phần tử, test nhỏ có thể dùng một phép tính trực tiếp trên bộ dữ liệu ít phần tử.

Sự độc lập cần nằm ở cách suy luận, không chỉ ở việc viết lại cùng công thức trong một file khác. Hãy xem xét liệu một lỗi về điều kiện, thứ tự xử lý hoặc đơn vị có thể xuất hiện giống nhau ở cả hai cách hay không.

### Bảng dữ liệu tham chiếu đã xác minh

Với định dạng, giao thức, mã vùng hoặc dữ liệu chuyển đổi, có thể dùng bộ ví dụ từ tài liệu chuẩn hoặc nguồn được quản lý. Lưu expected trong fixture hoặc resource test và ghi nguồn, phiên bản, ngày cập nhật khi cần. Không lấy dữ liệu đầu ra chưa xác minh từ hệ thống đang kiểm thử làm chuẩn.

### Implementation tham chiếu độc lập

Với thuật toán phức tạp, có thể dùng một implementation tham chiếu đã được kiểm chứng hoặc một thư viện đáng tin cậy. Implementation tham chiếu cần độc lập về nguồn gốc và cách tiếp cận. Nếu cả hai cùng dùng một thư viện lõi hoặc cùng sao chép một đoạn mã, lỗi chung vẫn có thể xảy ra.

Không nên dùng một phiên bản khác của chính implementation làm oracle nếu phiên bản đó có cùng lỗi hoặc cùng giả định. Khi so sánh hai hệ thống, hãy biết rõ hệ thống nào được xem là chuẩn và bằng chứng nào hỗ trợ lựa chọn đó.

### Thuộc tính và quan hệ phải luôn đúng

Một số thuật toán khó có expected cụ thể cho mọi đầu vào. Khi đó, có thể kiểm tra các thuộc tính được đặc tả bảo đảm, ví dụ:

- Sắp xếp một danh sách không làm thay đổi số lượng phần tử.
- Kết quả sắp xếp phải có thứ tự không giảm.
- Hai phần tử đầu vào giống nhau vẫn phải xuất hiện đủ số lần trong kết quả nếu thuật toán không loại trùng.
- Mã hóa rồi giải mã phải khôi phục dữ liệu ban đầu trong miền đầu vào được hỗ trợ.
- Một thao tác được đặc tả là idempotent phải cho cùng trạng thái sau khi gọi một lần hoặc nhiều lần.

Đây là dạng kiểm thử thuộc tính (property-based testing) hoặc kiểm thử quan hệ (metamorphic testing), tùy cách xây dựng. Các thuộc tính phải đến từ hợp đồng độc lập. Một quan hệ đúng không nhất thiết chứng minh toàn bộ kết quả đúng; ví dụ, hàm sắp xếp luôn trả về danh sách rỗng có thể thỏa mãn thứ tự không giảm nhưng làm mất dữ liệu. Vì vậy, kết hợp thuộc tính với các ví dụ có expected cụ thể.

## 5. Chọn oracle theo loại kết quả

Expected result không chỉ là một con số. Nó có thể là giá trị trả về, ngoại lệ, trạng thái, dữ liệu lưu hoặc tương tác tại ranh giới.

| Loại hành vi | Expected có thể xác định bằng | Cần kiểm tra |
|---|---|---|
| Giá trị số | Quy tắc nghiệp vụ, phép tính độc lập, bảng ví dụ | Giá trị, đơn vị, độ chính xác và quy tắc làm tròn |
| Chuỗi hoặc cấu trúc dữ liệu | Tài liệu định dạng, mẫu được duyệt | Nội dung, thứ tự, encoding và trường bắt buộc |
| Ngoại lệ | Hợp đồng đầu vào và chính sách lỗi | Loại ngoại lệ, mã lỗi hoặc thông tin cần thiết |
| Trạng thái | Bảng chuyển trạng thái hoặc quy tắc nghiệp vụ | Trạng thái trước, hành động và trạng thái sau |
| Tương tác phụ thuộc | Hợp đồng tích hợp | Đối tượng nhận, số lần gọi và dữ liệu gửi đi khi đó là cam kết |
| Thời gian | Đồng hồ được cố định và quy tắc thời hạn | Mốc bắt đầu, múi giờ, ranh giới và độ chính xác |
| Kết quả không xác định thứ tự | Thuộc tính tập hợp hoặc quan hệ | Thành viên, số lượng, tính duy nhất; chỉ kiểm tra thứ tự khi hợp đồng yêu cầu |

Không nên assertion quá nhiều chi tiết không thuộc hợp đồng. Ví dụ, nếu API trả về một tập kết quả không có cam kết thứ tự, test nên so sánh tập hợp hoặc sắp xếp trong test theo tiêu chí đã xác định trước khi so sánh. Việc tự yêu cầu thứ tự có thể làm test thất bại dù hành vi đúng.

## 6. Tránh các bẫy khi xây dựng expected

### Expected được tạo từ actual

Không cập nhật file expected bằng đầu ra hiện tại rồi đánh dấu test đạt mà không xác minh. Nếu dùng snapshot hoặc golden master, cần review thay đổi và đối chiếu với yêu cầu hoặc nguồn chuẩn.

### Sao chép thuật toán vào test helper

Một helper tính expected bằng cùng công thức, nhánh và thứ tự xử lý với production có thể lặp lại lỗi. Nếu cần helper, hãy để nó tạo dữ liệu hoặc sử dụng một phương pháp tham chiếu độc lập, ngắn và có căn cứ.

### Dùng một oracle cho tất cả trường hợp

Expected đúng ở trường hợp bình thường chưa chắc đúng ở giá trị biên, dữ liệu rỗng hoặc trạng thái lỗi. Hãy xác định expected cho từng phân vùng đầu vào và mỗi nhánh nghiệp vụ quan trọng.

### Bỏ qua đơn vị và độ chính xác

Giá trị `100` có thể là đồng, nghìn đồng, gram hoặc phần trăm. Ghi đơn vị trong tên biến, dữ liệu test và mô tả. Với tiền tệ, dùng kiểu số thập phân phù hợp và quy tắc làm tròn đã duyệt; tránh so sánh `double` chính xác tuyệt đối khi phép tính có sai số biểu diễn nhị phân.

### So sánh số thực không có dung sai hợp lý

JUnit cho phép assertion với delta:

```java
assertEquals(0.3, actualRatio, 0.000001);
```

Delta phải phản ánh độ chính xác của yêu cầu, không chọn một con số rộng chỉ để test đạt. Với tiền tệ hoặc giá trị thập phân cần chính xác theo quy tắc nghiệp vụ, cân nhắc `BigDecimal` cùng scale và rounding mode đã xác nhận. Lưu ý `BigDecimal.equals` so sánh cả giá trị lẫn scale, nên `new BigDecimal("1.0")` không bằng `new BigDecimal("1.00")` theo `equals`. Nếu hợp đồng chỉ quan tâm giá trị số, có thể dùng `compareTo`:

```java
assertEquals(0, expectedAmount.compareTo(actualAmount));
```

Nếu scale cũng là một phần của hợp đồng định dạng, hãy kiểm tra scale riêng thay vì bỏ qua khác biệt đó.

### Dùng snapshot mà không quản lý nguồn gốc

Golden master hữu ích với đầu ra lớn hoặc khó mô tả bằng assertion nhỏ, chẳng hạn tài liệu được render hoặc cấu trúc JSON phức tạp. Tuy nhiên, snapshot ban đầu phải được kiểm tra và chấp thuận. Khi snapshot thay đổi, hãy xem diff, giải thích thay đổi và xác minh với yêu cầu. Không tự động chấp nhận mọi snapshot mới.

### Cho rằng mutation testing chứng minh expected đúng

Mutation testing thay đổi nhỏ mã sản phẩm để xem test có phát hiện hay không. Nó giúp đánh giá độ nhạy của test, nhưng không xác nhận oracle đúng. Test có thể phát hiện mutation rất tốt mà vẫn dùng expected sai. Cần kiểm tra cả nguồn expected lẫn khả năng test phát hiện lỗi.

## 7. Kiểm tra tính độc lập của expected trong thực hành TDD

Trước khi hoàn tất test ở bước Red, hãy tự hỏi:

1. Expected đến từ yêu cầu, ví dụ đã duyệt, chuẩn, phép tính hay thuộc tính nào?
2. Nguồn đó có độc lập với implementation đang kiểm thử không?
3. Người khác có thể tính lại hoặc xác minh expected mà không gọi mã sản phẩm không?
4. Các trường hợp biên và nhánh lỗi có expected riêng chưa?
5. Đơn vị, độ chính xác, làm tròn, múi giờ hoặc thứ tự có được xác định chưa?
6. Nếu implementation trả về một kết quả sai nhưng nhất quán, test có thất bại không?

Trong chu trình TDD:

- **Red:** viết test với expected có căn cứ độc lập, chạy để xác nhận test thất bại vì hành vi chưa được triển khai hoặc kết quả chưa đúng.
- **Green:** viết mã tối thiểu để đạt expected. Không thay expected chỉ để làm test xanh khi chưa có quyết định thay đổi quy tắc.
- **Refactor:** cải thiện thiết kế mà không đổi expected hoặc hành vi đã xác nhận. Nếu test cần thay đổi vì hợp đồng thay đổi, ghi rõ nguồn quyết định và cập nhật expected theo nguồn mới.

Khi test đỏ, phân biệt lỗi implementation với lỗi oracle hoặc lỗi chuẩn bị. Nếu expected có vẻ mâu thuẫn với tài liệu, dừng việc tự sửa con số và làm rõ với người có thẩm quyền. Một test xanh dựa trên expected sai vẫn có thể đưa lỗi vào sản phẩm.

## 8. Kết hợp ví dụ cụ thể với kiểm thử thuộc tính

Với một số thuật toán, một bộ ví dụ cố định và một số thuộc tính có thể bổ sung cho nhau. Ví dụ, với chức năng sắp xếp số nguyên:

```java
import java.util.List;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class IntegerSorterTest {
    private final IntegerSorter sorter = new IntegerSorter();

@Test
void sortsKnownValuesInAscendingOrder() {
    List<Integer> input = List.of(4, 1, 3, 1);

    List<Integer> actual = sorter.sort(input);

    assertEquals(List.of(1, 1, 3, 4), actual);
}
}
```

Expected `List.of(1, 1, 3, 4)` là ví dụ được tính độc lập bằng cách sắp xếp thủ công bộ dữ liệu nhỏ. Test này kiểm tra cả thứ tự và việc giữ lại phần tử trùng.

Có thể thêm các thuộc tính tổng quát:

```java
import java.util.List;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class IntegerSorterPropertyTest {
    private final IntegerSorter sorter = new IntegerSorter();

@Test
void preservesElementCount_whenSorting() {
    List<Integer> input = List.of(4, 1, 3, 1);

    List<Integer> actual = sorter.sort(input);

    assertEquals(input.size(), actual.size());
}

@Test
void producesNonDecreasingValues_whenSorting() {
    List<Integer> actual = sorter.sort(List.of(4, 1, 3, 1));

    for (int index = 1; index < actual.size(); index++) {
        assertTrue(actual.get(index - 1) <= actual.get(index));
    }
}
}
```

Hai thuộc tính bổ sung phát hiện một số lỗi như giảm số lượng phần tử hoặc thứ tự không đúng. Nhưng chúng chưa chứng minh danh sách đầu ra có đúng các phần tử đầu vào: một danh sách toàn số 1 có thể không giảm và có cùng số lượng. Test ví dụ cụ thể vẫn cần thiết để xác nhận nội dung kết quả. Với dữ liệu lớn hơn, có thể bổ sung kiểm tra tần suất từng phần tử hoặc so sánh với một implementation tham chiếu độc lập.

Đây là nguyên tắc quan trọng: nhiều assertion độc lập có thể kiểm tra những khía cạnh khác nhau của cùng hợp đồng. Không nên kỳ vọng một thuộc tính đơn lẻ thay thế mọi expected result.

## 9. Quản lý bộ dữ liệu expected khi quy tắc thay đổi

Khi yêu cầu nghiệp vụ hoặc chuẩn bên ngoài thay đổi, expected có thể cần cập nhật. Hãy quản lý thay đổi như một quyết định có thể truy vết:

- Xác định nguồn mới và ngày có hiệu lực.
- Ghi rõ quy tắc hoặc ví dụ nào đã thay đổi.
- Xác định test và dữ liệu tham chiếu bị ảnh hưởng.
- Tính lại expected độc lập theo quy tắc mới.
- Review diff của dữ liệu test như review mã sản phẩm.
- Chạy test liên quan và bộ test hồi quy phù hợp.

Nếu lưu expected trong CSV, JSON hoặc resource test, hãy đặt tên file mô tả nội dung và ghi nguồn dữ liệu trong tài liệu hoặc comment phù hợp. Tránh để một file dữ liệu lớn không có chủ sở hữu hoặc không biết phiên bản đặc tả nào đã tạo ra nó.

Nếu test sử dụng dữ liệu ngẫu nhiên, hãy lưu seed hoặc cách tái tạo trường hợp thất bại. Dữ liệu ngẫu nhiên giúp khám phá nhiều đầu vào nhưng vẫn cần oracle độc lập, chẳng hạn thuộc tính được đặc tả hoặc implementation tham chiếu đáng tin cậy.

## 10. Những lỗi thường gặp khi xác định expected result

| Lỗi | Vì sao nguy hiểm | Cách khắc phục |
|---|---|---|
| Expected lấy từ chính hàm đang kiểm thử | Hai lần gọi cùng trả về một kết quả sai vẫn xanh | Dùng expected từ quy tắc hoặc nguồn độc lập |
| Helper test sao chép implementation | Cùng lỗi logic có thể xuất hiện ở cả hai nơi | Dùng ví dụ đã duyệt hoặc phương pháp tham chiếu khác |
| Tự chấp nhận snapshot mới | Có thể ghi nhận lỗi hiện tại thành chuẩn | Review diff và đối chiếu nguồn yêu cầu |
| Chỉ kiểm tra trường hợp thuận lợi | Lỗi ngưỡng và nhánh từ chối bị bỏ sót | Thêm expected cho biên, dữ liệu sai và trạng thái lỗi |
| Không ghi đơn vị hoặc rounding | Expected có thể đúng số nhưng sai ý nghĩa | Ghi rõ đơn vị, độ chính xác và quy tắc làm tròn |
| Dùng delta quá lớn cho số thực | Test chấp nhận sai số vượt hợp đồng | Chọn tolerance từ yêu cầu đo lường |
| Dùng thuộc tính quá yếu làm oracle duy nhất | Một kết quả sai vẫn có thể thỏa thuộc tính | Kết hợp thuộc tính với ví dụ cụ thể và kiểm tra bảo toàn dữ liệu |
| Coi mutation testing là bằng chứng expected đúng | Mutation chỉ đo khả năng phát hiện một số thay đổi | Xác minh oracle và test sensitivity riêng biệt |
| Sửa expected khi test đỏ mà không kiểm tra đặc tả | Che giấu lỗi production hoặc biến giả định thành quy tắc | Điều tra nguyên nhân và xác nhận nguồn trước khi sửa |

## 11. Checklist trước khi chấp nhận assertion

- [ ] Expected có nguồn rõ ràng: quy tắc, ví dụ được duyệt, chuẩn, phép tính độc lập hoặc thuộc tính hợp lệ.
- [ ] Nguồn expected độc lập với thuật toán đang được kiểm thử.
- [ ] Không gọi SUT hoặc helper dùng chung logic SUT để tạo expected.
- [ ] Người khác có thể giải thích hoặc xác minh expected mà không cần chạy mã sản phẩm.
- [ ] Các trường hợp biên, nhánh lỗi và dữ liệu không hợp lệ có kết quả mong đợi phù hợp.
- [ ] Đơn vị, độ chính xác, làm tròn, múi giờ và thứ tự được xác định khi có liên quan.
- [ ] Dữ liệu tham chiếu hoặc snapshot có nguồn gốc và được review khi thay đổi.
- [ ] Thuộc tính tổng quát được kết hợp với ví dụ cụ thể khi một thuộc tính chưa đủ mạnh.
- [ ] Khi expected thay đổi, có quyết định hoặc nguồn mới để giải thích thay đổi.
- [ ] Test thất bại vì hành vi sai sẽ thực sự phát hiện được sai lệch so với expected.

Expected result độc lập giúp assertion kiểm tra tính đúng đắn thay vì chỉ kiểm tra tính nhất quán của một thuật toán. Khi mỗi kết quả mong đợi có căn cứ rõ ràng, JUnit cung cấp tín hiệu đáng tin hơn, bước Red xác định đúng khoảng cách với yêu cầu, bước Green có mục tiêu cụ thể và bước Refactor có thể thay đổi cấu trúc mà vẫn bảo vệ hành vi đã xác nhận.
