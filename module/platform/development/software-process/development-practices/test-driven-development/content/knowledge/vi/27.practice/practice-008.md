# Dùng thuộc tính và đột biến để tìm khoảng trống của bộ kiểm thử

Một bộ kiểm thử có thể xanh nhưng vẫn bỏ sót lỗi quan trọng. Test có thể chỉ kiểm tra vài ví dụ quen thuộc, không bao phủ giá trị biên, hoặc assertion quá yếu nên một thay đổi sai trong mã vẫn không làm test thất bại. Hai kỹ thuật giúp đánh giá sâu hơn khả năng phát hiện lỗi của bộ test là **kiểm thử dựa trên thuộc tính (property-based testing)** và **kiểm thử đột biến (mutation testing)**.

Property-based testing kiểm tra các quy tắc tổng quát trên nhiều đầu vào được sinh tự động. Thay vì chỉ nói “với đầu vào 10, kết quả là 20”, ta mô tả một thuộc tính như “sắp xếp danh sách hai lần cho kết quả giống sắp xếp một lần” hoặc “chuẩn hóa một giá trị đã chuẩn hóa không làm thay đổi nó”. Khi một đầu vào làm thuộc tính sai, framework thường cố thu nhỏ đầu vào đó thành ví dụ phản chứng dễ hiểu.

Mutation testing đánh giá liệu test có phát hiện được những thay đổi sai có chủ đích trong mã hay không. Công cụ tạo các biến thể nhỏ của implementation, chẳng hạn đổi điều kiện biên, thay phép cộng bằng phép trừ hoặc bỏ một nhánh xử lý. Nếu test vẫn xanh với một biến thể sai, có thể bộ test đang thiếu assertion hoặc thiếu trường hợp đầu vào để phân biệt hành vi đúng và sai.

Hai kỹ thuật bổ sung cho TDD. Property-based testing giúp mở rộng không gian đầu vào và diễn đạt invariant; mutation testing kiểm tra sức phân biệt của các assertion. Chúng không thay thế ví dụ cụ thể, test tích hợp hay việc hiểu yêu cầu nghiệp vụ. Mục tiêu là tìm ra nơi bộ test chưa đủ nhạy để phát hiện sai lệch có ý nghĩa.

## 1. Nhận diện khoảng trống trong bộ kiểm thử

Một test suite có thể có nhiều test và coverage cao nhưng vẫn không phát hiện được lỗi. Một số nguyên nhân thường gặp:

- Test chỉ dùng dữ liệu thông thường, không kiểm tra giá trị biên.
- Test gọi phương thức nhưng không xác nhận kết quả có ý nghĩa.
- Assertion chỉ kiểm tra đối tượng khác null hoặc danh sách không rỗng.
- Test kiểm tra chi tiết triển khai thay vì hành vi quan sát được.
- Các nhánh điều kiện ít gặp không có dữ liệu kích hoạt.
- Test double luôn trả về kết quả thuận lợi, khiến đường lỗi không được kiểm tra.
- Một test chỉ kiểm tra một ví dụ trong khi quy tắc đúng với cả một miền đầu vào.
- Test bị phụ thuộc vào fixture hoặc dữ liệu khiến lỗi bị che khuất.

Ví dụ, một chính sách giảm giá áp dụng 10% khi tổng tiền đạt từ 500.000 đồng. Nếu test chỉ kiểm tra tổng tiền 1.000.000 đồng, implementation có thể dùng nhầm điều kiện lớn hơn thay vì lớn hơn hoặc bằng mà test vẫn xanh. Khoảng trống nằm ở giá trị đúng ngưỡng.

Có hai câu hỏi hữu ích khi xem xét suite:

1. **Có đủ đầu vào đại diện để khám phá hành vi không?** Đây là nơi property-based testing và generator có thể giúp.
2. **Nếu implementation bị thay đổi sai một chút, test có thất bại không?** Đây là nơi mutation testing cung cấp bằng chứng.

## 2. Property-based testing là gì?

Property-based testing mô tả một quy tắc phải đúng với nhiều đầu vào trong một miền xác định. Framework sinh dữ liệu theo generator, gọi test nhiều lần và kiểm tra thuộc tính sau mỗi lần.

Ví dụ, với một hàm sắp xếp danh sách, các thuộc tính có thể là:

- Kết quả có thứ tự không giảm.
- Kết quả chứa đúng các phần tử ban đầu.
- Sắp xếp một danh sách đã sắp xếp không làm thay đổi nó.
- Sắp xếp hai lần cho kết quả giống sắp xếp một lần.

Với bộ chuyển đổi dữ liệu, một thuộc tính có thể là giải mã dữ liệu vừa mã hóa sẽ khôi phục lại giá trị ban đầu. Với nghiệp vụ tiền tệ, thuộc tính có thể là số tiền giảm không âm và không vượt quá tổng tiền.

Điểm khác biệt với test ví dụ là ta mô tả điều phải đúng thay vì liệt kê mọi kết quả cụ thể. Các ví dụ cụ thể vẫn quan trọng để diễn đạt những trường hợp nghiệp vụ có tên, đặc biệt là biên và lỗi. Property-based testing mở rộng khả năng khám phá đầu vào ngoài những ví dụ đã nghĩ ra.

## 3. Thuộc tính tốt cần có đặc điểm gì?

Một thuộc tính hữu ích cần rõ ràng, có thể kiểm tra và bắt nguồn từ hợp đồng hoặc invariant của miền.

Các dạng thuộc tính phổ biến:

| Dạng thuộc tính | Câu hỏi | Ví dụ |
|---|---|---|
| Bất biến (invariant) | Điều gì luôn phải đúng? | Số dư không âm nếu nghiệp vụ cấm số dư âm. |
| Bảo toàn (preservation) | Điều gì phải được giữ nguyên? | Sắp xếp không làm mất hoặc nhân đôi phần tử. |
| Round-trip | Mã hóa rồi giải mã có khôi phục dữ liệu không? | decode(encode(value)) bằng value. |
| Idempotence | Lặp thao tác có làm thay đổi thêm không? | normalize(normalize(x)) bằng normalize(x). |
| Đơn điệu (monotonicity) | Đầu vào tăng thì kết quả có tuân theo chiều đã định không? | Tổng phí không giảm khi số lượng tăng, trong miền áp dụng. |
| Quan hệ giữa các phép toán | Hai cách tính tương đương có cho cùng kết quả không? | Tổng theo từng nhóm bằng tổng toàn bộ dữ liệu. |
| Ràng buộc miền | Kết quả có nằm trong giới hạn hợp lệ không? | Phần giảm giá nằm từ 0 đến tổng tiền. |

Không phải thuộc tính nào cũng đúng cho mọi miền. Ví dụ, tổng phí có thể không đơn điệu nếu có ngưỡng miễn phí vận chuyển hoặc chiết khấu theo số lượng. Trước khi viết test, cần xác định miền đầu vào và các điều kiện ngoại lệ.

Tránh viết thuộc tính quá hiển nhiên như “kết quả là một số nguyên” nếu điều đó không giúp phát hiện lỗi thực tế. Một thuộc tính tốt phân biệt implementation đúng với những cách triển khai sai có khả năng xảy ra.

## 4. Chọn miền đầu vào và xây generator

Generator quyết định framework sẽ thử những loại dữ liệu nào. Nếu generator chỉ tạo số dương nhỏ, nó có thể bỏ sót số âm, số lớn, rỗng, null hoặc giá trị ngay sát giới hạn.

Một generator có chất lượng nên:

- Phản ánh miền dữ liệu hợp lệ theo hợp đồng.
- Tập trung vào giá trị biên và các nhóm đầu vào có rủi ro.
- Bao gồm dữ liệu thông thường để kiểm tra hành vi phổ biến.
- Sinh cả cấu trúc phức tạp như danh sách rỗng, một phần tử, phần tử trùng và dữ liệu dài.
- Tránh tạo quá nhiều dữ liệu không hợp lệ nếu test chỉ đang kiểm tra quy tắc hợp lệ.
- Ghi nhận seed hoặc dữ liệu phản chứng để có thể tái hiện lỗi.
- Thu nhỏ đầu vào thất bại thành ví dụ đơn giản hơn nếu framework hỗ trợ shrinking.

Không nên dùng một generator duy nhất cho mọi thuộc tính. Thuộc tính về dữ liệu hợp lệ cần generator hợp lệ; thuộc tính về validation cần generator tạo dữ liệu sai có chủ đích. Nếu dùng filter để loại bỏ phần lớn dữ liệu sinh ra, test có thể chậm và phân phối đầu vào trở nên lệch. Tốt hơn là tạo generator có cấu trúc rõ ngay từ đầu.

## 5. Dùng jqwik với JUnit 5

Trong hệ sinh thái Java, jqwik là một framework property-based testing tích hợp với JUnit Platform. Test được viết bằng các annotation như Property, ForAll và Provide. Generator có thể dùng các annotation ràng buộc hoặc trả về Arbitrary.

Ví dụ, kiểm tra rằng phép đảo danh sách hai lần trả lại danh sách ban đầu:

~~~java
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ListPropertiesTest {

    @Property
    void reversingTwiceReturnsOriginal(@ForAll List<Integer> values) {
        List<Integer> reversed = new ArrayList<>(values);
        Collections.reverse(reversed);

        Collections.reverse(reversed);

        assertEquals(values, reversed);
    }
}
~~~

Framework sẽ sinh nhiều danh sách khác nhau, gồm cả danh sách rỗng, danh sách có một phần tử và danh sách có phần tử lặp tùy generator mặc định. Khi có lỗi, jqwik cố gắng thu nhỏ dữ liệu để đưa ra một phản chứng đơn giản.

Ví dụ này phù hợp vì đảo danh sách là phép biến đổi có thể kiểm tra bằng một quan hệ tổng quát. Nếu implementation vô tình bỏ phần tử hoặc thay đổi thứ tự sai, thuộc tính có thể phát hiện lỗi với nhiều đầu vào.

## 6. Viết property test cho quy tắc nghiệp vụ

Giả sử chính sách giảm giá dùng số nguyên cent để tránh sai số số thực. Tổng tiền từ 500.000 cent trở lên được giảm 10%, làm tròn xuống theo đơn vị cent. Hàm minh họa:

~~~java
final class DiscountPolicy {

    static int discountCents(int subtotalCents) {
        if (subtotalCents < 500_000) {
            return 0;
        }
        return subtotalCents / 10;
    }
}
~~~

Ta có thể kiểm tra một số thuộc tính độc lập:

- Với tổng tiền không âm, số tiền giảm không âm.
- Số tiền giảm không vượt tổng tiền.
- Dưới ngưỡng, không có giảm giá.
- Tại và trên ngưỡng, mức giảm bằng 10% theo quy tắc làm tròn đã định.

Với jqwik:

~~~java
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.constraints.IntRange;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class DiscountPolicyPropertiesTest {

    @Property
    void discountIsNeverNegative(
            @ForAll @IntRange(min = 0, max = 2_000_000) int subtotal) {
        int discount = DiscountPolicy.discountCents(subtotal);

        assertTrue(discount >= 0);
    }

    @Property
    void discountNeverExceedsSubtotal(
            @ForAll @IntRange(min = 0, max = 2_000_000) int subtotal) {
        int discount = DiscountPolicy.discountCents(subtotal);

        assertTrue(discount <= subtotal);
    }

    @Property
    void noDiscountBelowThreshold(
            @ForAll @IntRange(min = 0, max = 499_999) int subtotal) {
        assertEquals(0, DiscountPolicy.discountCents(subtotal));
    }

    @Property
    void appliesTenPercentAtOrAboveThreshold(
            @ForAll @IntRange(min = 500_000, max = 2_000_000) int subtotal) {
        assertEquals(subtotal / 10, DiscountPolicy.discountCents(subtotal));
    }
}
~~~

Các thuộc tính này kiểm tra nhiều giá trị trong miền đã chọn. Test cụ thể vẫn nên xác nhận chính sách tại đúng ngưỡng 500.000 cent và ngay dưới ngưỡng. Property test không thay thế các ví dụ có tên; nó bổ sung độ rộng cho miền đầu vào.

Khi viết property, hãy tính expected từ đặc tả hoặc một mô hình tham chiếu độc lập. Nếu dùng lại chính logic implementation để tạo expected, test có thể lặp lại cùng một lỗi và không phát hiện được sai lệch.

## 7. Kiểm tra các quan hệ thay vì chỉ kiểm tra giá trị riêng lẻ

Một số quy tắc dễ diễn đạt bằng quan hệ giữa nhiều lần gọi hàm. Ví dụ:

- Chuẩn hóa hai lần tương đương chuẩn hóa một lần.
- Thêm một phần tử rồi xóa đúng phần tử đó khôi phục danh sách ban đầu.
- Mã hóa rồi giải mã khôi phục dữ liệu.
- Phân trang và ghép các trang theo đúng thứ tự tạo lại tập kết quả.
- Tính tổng toàn bộ bằng tổng các nhóm rời nhau.
- Áp dụng cùng một phép chuyển đổi lên dữ liệu giống nhau cho kết quả giống nhau nếu hàm được định nghĩa thuần.

Ví dụ round-trip cho một codec:

~~~java
@Property
void decodingEncodedValueRestoresOriginal(
        @ForAll String original) {
    byte[] encoded = codec.encode(original);

    String decoded = codec.decode(encoded);

    assertEquals(original, decoded);
}
~~~

Property này hữu ích nếu codec được yêu cầu hỗ trợ toàn bộ chuỗi Unicode hợp lệ. Nếu codec chỉ hỗ trợ một tập ký tự, generator phải phản ánh đúng giới hạn đó. Nếu không, test sẽ thất bại với dữ liệu ngoài hợp đồng và tạo ra tín hiệu sai.

## 8. Shrinking giúp tìm phản chứng nhỏ

Khi một property thất bại với dữ liệu lớn, framework có thể thử giảm độ phức tạp của đầu vào để tìm trường hợp nhỏ nhất vẫn làm thuộc tính sai. Quá trình này gọi là shrinking.

Ví dụ một lỗi chỉ xảy ra với danh sách có phần tử âm và phần tử trùng. Generator ban đầu có thể tạo danh sách 40 phần tử. Sau shrinking, phản chứng có thể chỉ còn:

~~~text
[-1, -1]
~~~

Một phản chứng nhỏ giúp lập trình viên hiểu điều kiện gây lỗi, viết test ví dụ rõ ràng và sửa implementation dễ hơn.

Shrinking không phải lúc nào cũng tìm được phản chứng tối thiểu tuyệt đối. Kết quả phụ thuộc cấu trúc generator và chiến lược shrinking của framework. Nếu generator tự tạo dữ liệu phức tạp hoặc lọc quá nhiều, shrinking có thể khó đưa dữ liệu về dạng đơn giản. Vì vậy, nên thiết kế generator có cấu trúc và giới hạn rõ ràng.

Khi property thất bại, lưu lại seed, đầu vào phản chứng và phiên bản code liên quan. Sau khi sửa, cân nhắc thêm một test ví dụ có tên cho phản chứng đó nếu nó đại diện một trường hợp nghiệp vụ quan trọng.

## 9. Kiểm soát tính xác định và khả năng tái hiện

Property-based testing thường dùng dữ liệu sinh ngẫu nhiên hoặc chiến lược duyệt nhiều giá trị. Điều này không có nghĩa test được phép khó tái hiện.

Khi một property thất bại:

- Lưu seed và thông tin phản chứng mà framework cung cấp.
- Chạy lại với cùng seed để xác nhận lỗi.
- Kiểm tra test không phụ thuộc mạng, đồng hồ thật hoặc dữ liệu dùng chung.
- Nếu test dùng random generator riêng, inject seed hoặc nguồn random có thể kiểm soát.
- Không thay đổi generator sau khi ghi nhận phản chứng mà quên cập nhật cách tái hiện.
- Giữ fixture nhỏ và độc lập để lỗi không phụ thuộc thứ tự test.

Một property test nên có cùng kết quả với cùng implementation, dữ liệu và seed. Nếu kết quả thay đổi vì API ngoài hoặc trạng thái toàn cục, cần cô lập phụ thuộc đó hoặc chuyển phần kiểm tra sang tầng integration có môi trường được kiểm soát.

## 10. Mutation testing là gì?

Mutation testing đánh giá khả năng test phát hiện những thay đổi sai trong implementation. Công cụ mutation tạo các phiên bản biến đổi của mã nguồn, gọi là mutant, rồi chạy test để xem test có thất bại hay không.

Một số phép đột biến thường gặp:

- Đổi toán tử so sánh, ví dụ nhỏ hơn thành nhỏ hơn hoặc bằng.
- Đổi phép cộng thành phép trừ hoặc phép nhân.
- Thay true thành false.
- Bỏ một lời gọi phương thức.
- Thay giá trị trả về bằng giá trị mặc định.
- Xóa một nhánh điều kiện hoặc thay đổi điều kiện.
- Đổi giá trị hằng số.
- Thay điều kiện kiểm tra null hoặc rỗng.

Mutant là một thay đổi giả định để thử sức mạnh của test, không phải một lỗi thực tế được khẳng định tồn tại trong sản phẩm. Nếu test vẫn xanh với mutant, ta có bằng chứng rằng bộ test chưa phân biệt được implementation gốc với biến thể đó.

## 11. Các kết quả thường gặp khi chạy mutation testing

Một công cụ mutation có thể phân loại kết quả như sau:

| Kết quả | Ý nghĩa | Cách xem xét |
|---|---|---|
| Killed | Có test thất bại khi mutant được chạy. | Test đã phát hiện biến thể sai đó. |
| Survived | Test vẫn xanh với mutant. | Xem có thiếu assertion hoặc thiếu dữ liệu kích hoạt không. |
| No coverage | Không test nào thực thi đoạn mã bị đột biến. | Bổ sung test đi qua hành vi liên quan nếu hành vi đó cần được bảo vệ. |
| Timed out | Mutant làm test vượt thời gian giới hạn. | Kiểm tra khả năng vòng lặp hoặc hành vi chậm có bị phát hiện đúng không. |
| Run error | Không thể đánh giá mutant do lỗi chạy hoặc cấu hình. | Điều tra môi trường, build hoặc tương thích công cụ. |
| Equivalent mutant | Thay đổi mã không làm thay đổi hành vi quan sát được trong miền liên quan. | Không cố viết test để phân biệt hai implementation tương đương. |

Tên trạng thái và cách tổng hợp có thể khác giữa công cụ. Hãy đọc báo cáo chi tiết thay vì chỉ nhìn một con số tổng.

## 12. Ví dụ mutant cho chính sách giảm giá

Với implementation:

~~~java
if (subtotalCents < 500_000) {
    return 0;
}
return subtotalCents / 10;
~~~

Một công cụ có thể tạo các mutant như:

| Implementation gốc | Mutant minh họa | Trường hợp test cần có |
|---|---|---|
| nhỏ hơn 500.000 | nhỏ hơn hoặc bằng 500.000 | Tổng tiền đúng bằng ngưỡng. |
| chia cho 10 | chia cho 100 | Tổng tiền trên ngưỡng có expected chính xác. |
| Trả 0 dưới ngưỡng | Trả một phần mười dưới ngưỡng | Tổng tiền thấp hơn ngưỡng. |
| Ngưỡng 500.000 | Ngưỡng 50.000 | Một giá trị nằm giữa hai ngưỡng. |
| Trả kết quả tính toán | Trả 0 | Một test xác nhận mức giảm tại ngưỡng hoặc trên ngưỡng. |

Test chỉ kiểm tra một đầu vào rất lớn có thể không phát hiện mutant đổi điều kiện ở đúng ngưỡng. Một test tại biên có sức phân biệt cao hơn vì nó nhắm vào nơi hai điều kiện cho kết quả khác nhau.

Property test cho miền dưới ngưỡng và miền từ ngưỡng trở lên cũng có thể giết các mutant tương ứng. Tuy nhiên, không nên suy luận rằng có property test là mọi mutant đều bị phát hiện; cần đọc kết quả mutation report để tìm khoảng trống thực tế.

## 13. Dùng PIT để chạy mutation testing cho Java

PIT là một công cụ mutation testing phổ biến cho Java. Nó tích hợp với build tool và JUnit, tạo mutant, xác định test có thể thực thi mã liên quan rồi chạy các test phù hợp.

Với Gradle, dự án cần cấu hình plugin PIT và các tùy chọn phù hợp. Khi đã cấu hình, lệnh thường dùng là:

~~~bash
./gradlew pitest
~~~

Với Maven, khi đã khai báo PIT Maven plugin:

~~~bash
mvn org.pitest:pitest-maven:mutationCoverage
~~~

Tên task và cấu hình phụ thuộc phiên bản plugin và build của dự án. Báo cáo HTML thường được tạo trong thư mục báo cáo PIT của module. Hãy xem đường dẫn do build output cung cấp thay vì giả định mọi dự án có cấu trúc giống nhau.

PIT có thể chạy chậm hơn unit test thông thường vì phải chuẩn bị nhiều mutant và chạy test nhiều lần. Nên bắt đầu với một package hoặc lớp có logic quan trọng, sau đó mở rộng phạm vi khi pipeline và thời gian chạy đã được hiểu.

## 14. Đọc mutation score đúng cách

Mutation score thường được hiểu là tỷ lệ mutant bị giết trong số các mutant có thể đánh giá, nhưng mẫu số và cách xử lý trạng thái đặc biệt phụ thuộc công cụ. Một cách diễn giải phổ biến là:

~~~text
Mutation score = Killed / (Killed + Survived) * 100%
~~~

Không nên tự tính điểm bằng cách gộp mọi trạng thái nếu công cụ đã định nghĩa cách tính riêng. No coverage, timeout, run error và mutant tương đương có thể được báo cáo riêng hoặc xử lý khác nhau.

Mutation score không phải phần trăm mã đúng và cũng không phải xác suất hệ thống không có lỗi. Nó cho biết test suite đã phát hiện bao nhiêu biến thể trong tập mutant mà công cụ tạo ra. Một score cao không chứng minh yêu cầu đã được hiểu đúng, và score thấp không tự động nói rằng sản phẩm có nhiều bug.

Không nên đặt một ngưỡng chung cho mọi dự án. Hãy xem xu hướng của cùng một module, các mutant sống sót ở logic quan trọng và chi phí để bổ sung test có giá trị. Mục tiêu là cải thiện khả năng phát hiện lỗi có ý nghĩa, không tối đa hóa một con số bằng mọi giá.

## 15. Điều tra mutant sống sót

Khi một mutant sống sót, hãy hỏi:

1. Test nào có thể thực thi đoạn mã bị thay đổi?
2. Đầu vào hiện tại có đi qua nhánh bị đột biến không?
3. Kết quả của mutant có khác implementation gốc ở đầu ra quan sát được không?
4. Test có assertion đủ mạnh để phân biệt hai kết quả không?
5. Mutant có tương đương về hành vi trong miền đầu vào hợp lệ không?
6. Có cần thêm test ví dụ, property hoặc integration test không?

Ví dụ mutant đổi điều kiện nhỏ hơn thành nhỏ hơn hoặc bằng sống sót. Điều đó gợi ý test chưa dùng giá trị đúng ngưỡng hoặc không kiểm tra kết quả tại ngưỡng. Bổ sung test đúng biên có thể giải quyết khoảng trống.

Nếu mutant sống sót vì test không đi qua đoạn code, cần đánh giá đoạn code đó có thuộc hành vi cần bảo vệ không. Không phải mọi dòng mã đều cần test độc lập, nhưng logic quan trọng không nên nằm ngoài phạm vi kiểm tra.

## 16. Phân biệt mutant tương đương với khoảng trống kiểm thử thực sự

Không phải mutant sống sót nào cũng chỉ ra một test bị thiếu. Một số biến thể không làm thay đổi hành vi quan sát được trong miền đầu vào hợp lệ. Đây là mutant tương đương.

Ví dụ, nếu hợp đồng đảm bảo đầu vào luôn không âm, đổi một biểu thức xử lý số âm không thể được gọi qua API công khai có thể không tạo khác biệt trong miền hợp lệ. Nếu không có đầu vào hợp lệ nào phân biệt mutant với implementation gốc, thêm test chỉ để giết mutant sẽ làm suite bảo vệ một chi tiết không thuộc hợp đồng.

Cách đánh giá:

- Xác định miền đầu vào hợp lệ theo yêu cầu.
- Xác định đầu ra và tác dụng phụ có thể quan sát.
- Tìm đầu vào hợp lệ có thể làm hai phiên bản khác nhau.
- Nếu có, bổ sung test nhắm vào khác biệt đó.
- Nếu không, ghi nhận mutant tương đương theo quy trình công cụ/dự án.
- Không thay đổi yêu cầu hoặc tạo dữ liệu ngoài hợp đồng chỉ để tăng mutation score.

Việc xác định tương đương đôi khi khó và có thể cần review thủ công. Đừng vội đánh dấu một mutant là tương đương chỉ vì chưa tìm được test. Trước hết phải hiểu phép đột biến và miền hành vi liên quan.

## 17. Kết hợp property-based testing và mutation testing

Hai kỹ thuật trả lời hai câu hỏi khác nhau:

| Kỹ thuật | Câu hỏi chính | Bằng chứng tạo ra |
|---|---|---|
| Property-based testing | Quy tắc có đúng trên nhiều đầu vào trong miền đã chọn không? | Các lần chạy property và phản chứng khi thất bại. |
| Mutation testing | Test có phát hiện những thay đổi sai cụ thể trong implementation không? | Danh sách mutant bị giết, sống sót hoặc không đánh giá được. |
| Example-based testing | Các tình huống nghiệp vụ quan trọng có đúng như yêu cầu không? | Assertion có tên và expected rõ ràng. |
| Coverage | Test có thực thi các phần mã nào? | Báo cáo dòng/nhánh được thực thi. |

Một property có thể chạy hàng trăm đầu vào nhưng vẫn yếu nếu nó chỉ kiểm tra kết quả khác null. Mutation testing có thể cho thấy một mutant đổi kết quả vẫn sống sót. Ngược lại, mutation testing có thể tạo một tập mutant nhỏ mà không khám phá được nhiều dữ liệu đầu vào; property testing có thể tìm ra phản chứng ngoài các trường hợp đã nghĩ tới.

Kết hợp chúng theo cách sau:

1. Dùng example test diễn đạt các trường hợp nghiệp vụ quan trọng.
2. Dùng property test mô tả invariant trên miền đầu vào.
3. Chạy unit suite để xác nhận baseline xanh.
4. Chạy mutation testing để tìm các thay đổi sai vẫn lọt qua.
5. Phân tích mutant sống sót và bổ sung test có giá trị.
6. Chạy lại cả test suite và mutation report để xác nhận cải thiện.

## 18. TDD với thuộc tính và đột biến

Property-based testing có thể tham gia ngay trong vòng TDD. Thay vì chỉ viết một ví dụ, developer có thể mô tả thuộc tính cần đúng cho cả miền dữ liệu. Test phải thất bại vì implementation chưa đáp ứng quy tắc; sau đó triển khai tối thiểu và refactor.

Mutation testing thường được dùng sau khi một nhóm test đã xanh để đánh giá độ nhạy của chúng. Khi mutant sống sót, đó là tín hiệu để quay lại viết thêm test hoặc cải thiện assertion. TDD và mutation analysis tạo thành vòng học lặp:

1. Xác định hành vi và miền đầu vào.
2. Viết example test hoặc property test.
3. Chạy Red và xác nhận nguyên nhân.
4. Viết mã tối thiểu để đạt Green.
5. Refactor và giữ test xanh.
6. Chạy mutation testing trên phạm vi phù hợp.
7. Đọc mutant sống sót và quyết định có khoảng trống thực sự không.
8. Thêm test có ý nghĩa rồi lặp lại.

Không cần chạy PIT sau từng dòng mã. Chạy unit/property test thường xuyên trong vòng phát triển; chạy mutation analysis ở thời điểm phù hợp như trước merge, theo lịch hoặc trên module có rủi ro cao.

## 19. Chọn chiến lược generator cho dữ liệu phức tạp

Với đối tượng miền có nhiều trường, generator cần tạo được cả dữ liệu hợp lệ và các biến thể biên. Ví dụ một giao dịch có số tiền, tiền tệ, trạng thái và thời điểm:

- Số tiền bằng 0, nhỏ nhất hợp lệ, lớn nhất và giá trị ở giữa.
- Currency code hợp lệ và không hợp lệ.
- Trạng thái chuyển tiếp được và không được.
- Timestamp trước/sau mốc thời gian quan trọng.
- Tổ hợp trường tương thích và tổ hợp vi phạm invariant.

Không nên sinh mọi tổ hợp một cách vô hạn. Hãy xác định ràng buộc miền và dùng generator có cấu trúc để tạo dữ liệu có ý nghĩa. Ví dụ, nếu trạng thái REFUNDED yêu cầu giao dịch đã CAPTURED, generator hợp lệ phải tạo lịch sử trạng thái theo quy tắc đó.

Có thể tách hai nhóm:

- Generator hợp lệ để kiểm tra invariant và hành vi bình thường.
- Generator không hợp lệ để kiểm tra validation, lỗi và từ chối dữ liệu.

Nếu generator không hợp lệ tạo ra dữ liệu sai theo nhiều cách cùng lúc, test có thể chỉ phát hiện lỗi đầu tiên và không cho biết quy tắc nào bị vi phạm. Với validation, nên tạo dữ liệu sai có mục tiêu để assertion xác nhận mã lỗi hoặc thông báo tương ứng.

## 20. Giới hạn số lần thử và chi phí chạy

Property test có thể sinh nhiều đầu vào; mutation testing có thể chạy test nhiều lần cho từng mutant. Cả hai cần được cân đối với thời gian phản hồi.

Một chiến lược hợp lý:

- Property test nhanh với số lần thử vừa đủ trong vòng phát triển.
- Tập dữ liệu rộng hơn trên CI khi PR hoặc theo lịch.
- Mutation testing giới hạn package hoặc module trong giai đoạn đầu.
- Mở rộng mutation scope cho logic tài chính, phân quyền, validation hoặc thuật toán có rủi ro cao.
- Tách các test phụ thuộc service thật khỏi property unit test.
- Theo dõi thời gian chạy và chỉ tăng số lần thử khi có lý do.

Không giảm số lần thử đến mức property gần như chỉ chạy vài ví dụ, cũng không tăng vô hạn khiến developer ngừng chạy test. Hãy đo thời gian và độ hữu ích của phản hồi.

## 21. Những lỗi thường gặp khi dùng property-based testing

- **Thuộc tính quá yếu:** kiểm tra null hoặc kiểu dữ liệu mà không bảo vệ quy tắc nghiệp vụ.
- **Generator không đại diện:** chỉ tạo số nhỏ hoặc dữ liệu đơn giản.
- **Filter quá nhiều:** framework phải loại bỏ nhiều dữ liệu và test trở nên chậm.
- **Không định nghĩa miền hợp lệ:** property thất bại với dữ liệu ngoài hợp đồng.
- **Expected dùng lại implementation:** test lặp lại cùng logic sai.
- **Không lưu seed:** lỗi khó tái hiện sau khi CI thất bại.
- **Bỏ qua shrinking:** phản chứng lớn làm việc điều tra khó hơn.
- **Chỉ có property, thiếu ví dụ nghiệp vụ:** người đọc không thấy rõ trường hợp quan trọng.
- **Dùng dữ liệu ngẫu nhiên không kiểm soát cho phụ thuộc ngoài:** test chập chờn và khó tái hiện.

## 22. Những lỗi thường gặp khi dùng mutation testing

- **Chạy mutation khi unit suite chưa xanh:** kết quả bị nhiễu bởi lỗi nền.
- **Chỉ nhìn mutation score:** bỏ qua mutant sống sót và lý do cụ thể.
- **Cố giết mọi mutant:** viết test cho biến thể tương đương hoặc chi tiết không thuộc hợp đồng.
- **Bổ sung assertion không có ý nghĩa:** test chỉ để giết mutant mà không kiểm tra hành vi người dùng cần.
- **Chạy toàn bộ dự án quá sớm:** thời gian mutation quá lớn và khó áp dụng thường xuyên.
- **Không phân biệt no coverage và survived:** hai trạng thái cần cách điều tra khác nhau.
- **Bỏ qua timeout và run error:** báo cáo chưa đủ để kết luận về test strength.
- **Đặt ngưỡng điểm chung cho mọi module:** khuyến khích tối ưu số liệu thay vì giảm rủi ro.
- **Không lưu báo cáo:** nhóm không thể theo dõi khoảng trống đã được xử lý.

## 23. Quy trình thực hành tìm khoảng trống kiểm thử

Một quy trình có thể áp dụng cho module đang được refactor:

1. **Xác định hợp đồng:** ghi rõ đầu vào hợp lệ, đầu ra, lỗi và invariant.
2. **Kiểm tra suite hiện tại:** chạy unit test và lưu baseline.
3. **Chọn quy tắc có rủi ro:** ưu tiên logic điều kiện, tính toán, chuyển trạng thái và validation.
4. **Bổ sung example test:** diễn đạt trường hợp thường gặp và giá trị biên.
5. **Bổ sung property test:** tạo generator theo miền và kiểm tra invariant/quan hệ.
6. **Chạy property:** lưu seed và thu nhỏ phản chứng khi thất bại.
7. **Sửa implementation theo TDD:** Red, Green rồi Refactor.
8. **Chạy mutation testing:** tạo mutant trên phạm vi đã chọn.
9. **Phân loại mutant:** killed, survived, no coverage, timeout, run error hoặc tương đương.
10. **Điều tra mutant sống sót:** tìm test có thể phân biệt hành vi đúng và sai.
11. **Bổ sung test có giá trị:** không viết test chỉ để nâng điểm.
12. **Chạy lại suite:** xác nhận tất cả test ổn định và mutation report cải thiện ở những rủi ro đã chọn.

~~~mermaid
flowchart TD
    A[Định nghĩa hợp đồng và invariant] --> B[Example tests]
    B --> C[Property tests và generator]
    C --> D[Chạy test: RED]
    D --> E[Triển khai tối thiểu: GREEN]
    E --> F[Refactor]
    F --> G[Chạy unit và property suite]
    G --> H[Mutation testing]
    H --> I{Mutant sống sót?}
    I -->|Không| J[Review phạm vi và kết quả]
    I -->|Có| K[Phân tích khác biệt hành vi]
    K --> L{Khoảng trống thực sự?}
    L -->|Có| M[Bổ sung test có ý nghĩa]
    L -->|Không| N[Ghi nhận mutant tương đương]
    M --> G
    N --> J
    J --> O[CI và theo dõi]
~~~

## 24. Đưa các kỹ thuật vào CI một cách thực tế

Không nhất thiết chạy mutation testing toàn bộ dự án trên mọi commit. Có thể tổ chức:

| Sự kiện | Kiểm tra đề xuất | Mục đích |
|---|---|---|
| Trong lúc lập trình | Unit test và property test của module | Phản hồi nhanh và khám phá đầu vào. |
| Trước commit | Nhóm test liên quan, property test nhanh | Giữ vòng TDD ngắn. |
| Pull request | Unit suite, property test quan trọng và mutation scope chọn lọc | Kiểm tra độ nhạy của test với logic vừa đổi. |
| Theo lịch | Mutation testing rộng hơn, báo cáo coverage và xu hướng | Tìm khoảng trống ngoài phạm vi PR. |
| Trước phát hành | Bộ test theo rủi ro và mutation analysis của logic trọng yếu | Tăng bằng chứng cho các quy tắc quan trọng. |

Nếu mutation job quá lâu, hãy tách package hoặc module, dùng incremental analysis nếu công cụ hỗ trợ và lưu artifact báo cáo. Không để một pipeline nặng làm developer bỏ qua toàn bộ kiểm tra. Đồng thời, đừng bỏ mutation testing mãi mãi chỉ vì nó tốn thời gian; có thể bắt đầu với logic rủi ro cao và mở rộng dần.

## 25. Checklist review property-based và mutation testing

**Property-based testing**

- [ ] Thuộc tính xuất phát từ yêu cầu hoặc invariant có ý nghĩa không?
- [ ] Miền đầu vào hợp lệ và không hợp lệ được xác định rõ không?
- [ ] Generator bao gồm giá trị biên, cấu trúc rỗng và dữ liệu phức tạp phù hợp không?
- [ ] Có tránh filter quá rộng hoặc phân phối đầu vào lệch không?
- [ ] Expected được tính độc lập với implementation không?
- [ ] Seed và phản chứng có thể tái hiện không?
- [ ] Shrinking tạo đầu vào dễ hiểu khi property thất bại không?
- [ ] Các ví dụ nghiệp vụ quan trọng vẫn có test riêng không?

**Mutation testing**

- [ ] Unit suite xanh trước khi chạy mutation không?
- [ ] Mutation scope tập trung vào logic có rủi ro không?
- [ ] Báo cáo phân biệt killed, survived, no coverage và trạng thái lỗi không?
- [ ] Mutant sống sót đã được phân tích theo miền đầu vào và hành vi quan sát không?
- [ ] Mutant tương đương có bằng chứng và ghi nhận rõ không?
- [ ] Test mới bảo vệ hành vi, không chỉ tăng mutation score không?
- [ ] Thời gian chạy và artifact báo cáo có phù hợp CI không?

**Tích hợp với TDD**

- [ ] Test mô tả hành vi trước khi sửa implementation không?
- [ ] Red thất bại đúng lý do và Green chỉ triển khai đủ dùng không?
- [ ] Refactor giữ nguyên hành vi được bảo vệ bởi test không?
- [ ] Property phản ánh invariant và example test phản ánh tình huống nghiệp vụ không?
- [ ] Mutation report được dùng để tìm khoảng trống thật thay vì làm mục tiêu điểm số không?

Dùng thuộc tính và đột biến giúp nhìn bộ kiểm thử từ hai hướng: property-based testing mở rộng các đầu vào được kiểm tra, còn mutation testing thử xem assertion có phát hiện được thay đổi sai hay không. Khi kết hợp với test ví dụ và vòng Red–Green–Refactor, nhóm có thể tìm ra các giá trị biên bị bỏ sót, thuộc tính quá yếu và nhánh chưa được bảo vệ. Hãy tập trung vào phản chứng và mutant có ý nghĩa với hợp đồng sản phẩm; một bộ test tốt cần phát hiện lỗi quan trọng và giúp người phát triển hiểu hành vi, chứ không chỉ đạt một con số coverage hay mutation score.
