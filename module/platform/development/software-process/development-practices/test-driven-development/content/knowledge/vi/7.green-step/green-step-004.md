# Dùng phép đối chiếu nhiều ví dụ (triangulation) để đi đến quy tắc tổng quát

Trong chương **Bước Xanh** của module **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT**, mục tiêu của Green là làm cho kiểm thử mới thành công bằng lượng mã nhỏ nhất có thể. Khi chỉ có một ví dụ, giải pháp đơn giản nhất đôi khi chỉ khớp riêng với dữ liệu đó. Phép đối chiếu nhiều ví dụ (triangulation) bổ sung những trường hợp khác nhau để buộc cách triển khai phản ánh quy tắc chung thay vì ghi nhớ một kết quả cụ thể.

Trong TDD, triangulation là cách phát triển từng bước: bắt đầu từ một ví dụ, thêm một ví dụ có kết quả khác để làm lộ giới hạn của giải pháp hiện tại, rồi tổng quát hóa vừa đủ để đáp ứng cả hai. Tiếp tục thêm các ví dụ ở ranh giới và các nhánh liên quan để kiểm tra xem quy tắc suy ra có đứng vững hay không.

## Vì sao một ví dụ chưa đủ?

Giả sử yêu cầu nghiệp vụ đã xác nhận: đơn hàng có giá trị từ 100.000 đồng trở lên được giảm 10%; đơn hàng thấp hơn ngưỡng không được giảm. Giá trị tiền được biểu diễn bằng số nguyên đồng và ví dụ này chưa xét các quy tắc làm tròn khác.

Ta bắt đầu bằng ví dụ đơn hàng đúng 100.000 đồng:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountCalculatorTest {
    @Test
    void givesTenPercentDiscountAtThreshold() {
        DiscountCalculator calculator = new DiscountCalculator();

        assertEquals(10_000, calculator.discountFor(100_000));
    }
}
~~~

Để kiểm thử biên dịch và chạy được, ta tạo một phần cài đặt ban đầu trả về 10.000:

~~~java
final class DiscountCalculator {
    int discountFor(int subtotal) {
        return 10_000;
    }
}
~~~

Kiểm thử chuyển sang Xanh. Nhưng ví dụ này chưa chứng minh phương thức tính 10% cho mọi đơn hàng đủ điều kiện. Nó chỉ chứng minh rằng với đầu vào 100.000, kết quả là 10.000. Một cách cài đặt cố định như trên vẫn vượt qua kiểm thử.

Đây là giới hạn của việc chỉ dựa vào một ví dụ: nhiều quy tắc khác nhau có thể tạo ra cùng một kết quả cho một đầu vào. Muốn phân biệt chúng, cần thêm dữ liệu có khả năng làm các cách hiểu khác nhau cho kết quả khác nhau.

## Triangulation: thêm ví dụ để loại bỏ cách cài đặt quá cụ thể

### Ví dụ thứ hai: thay đổi đầu vào, thay đổi kết quả

Thêm trường hợp đơn hàng 200.000 đồng. Theo quy tắc 10%, mức giảm phải là 20.000 đồng:

~~~java
@Test
void givesTenPercentDiscountForLargerSubtotal() {
    DiscountCalculator calculator = new DiscountCalculator();

    assertEquals(20_000, calculator.discountFor(200_000));
}
~~~

Cách cài đặt trả về cố định 10.000 sẽ thất bại. Kết quả này cho thấy lời giải trước chỉ khớp ví dụ đầu tiên, chưa phản ánh mối quan hệ giữa giá trị đơn hàng và mức giảm.

Một thay đổi tổng quát hơn là tính một phần mười giá trị đơn hàng:

~~~java
final class DiscountCalculator {
    int discountFor(int subtotal) {
        return subtotal / 10;
    }
}
~~~

Bây giờ cả hai ví dụ đều thành công. Ví dụ thứ hai đã giúp phân biệt một kết quả cố định với quy tắc tính theo tỷ lệ. Đó là ý nghĩa của triangulation: thêm một điểm dữ liệu có chủ đích để kiểm tra và định hình quy tắc.

### Ví dụ thứ ba: kiểm tra phía dưới ngưỡng

Hai ví dụ vừa rồi đều nằm trong vùng được giảm giá. Chúng chưa kiểm tra điều kiện ngưỡng. Thêm trường hợp đơn hàng 99.999 đồng, phải không được giảm:

~~~java
@Test
void givesNoDiscountBelowThreshold() {
    DiscountCalculator calculator = new DiscountCalculator();

    assertEquals(0, calculator.discountFor(99_999));
}
~~~

Cách tính subtotal chia 10 sẽ trả về 9.999, nên kiểm thử thất bại. Ta cần bổ sung điều kiện ngưỡng:

~~~java
final class DiscountCalculator {
    int discountFor(int subtotal) {
        if (subtotal < 100_000) {
            return 0;
        }

        return subtotal / 10;
    }
}
~~~

Ba ví dụ hiện kiểm tra ba khía cạnh khác nhau:

- 100.000 đồng: giá trị đúng tại ngưỡng được giảm.
- 200.000 đồng: mức giảm tăng theo giá trị đơn hàng.
- 99.999 đồng: giá trị ngay dưới ngưỡng không được giảm.

Giải pháp đã chuyển từ một hằng số khớp một ví dụ sang quy tắc có điều kiện và phép tính tổng quát hơn. Đây là mức tổng quát hóa được các ví dụ và yêu cầu hỗ trợ.

## Chọn ví dụ có khả năng phân biệt các giả thuyết

Không phải cứ thêm nhiều dữ liệu là có triangulation hữu ích. Ví dụ mới cần kiểm tra một khía cạnh chưa được xác nhận hoặc phân biệt những cách triển khai có thể có.

Với quy tắc giảm giá, các giả thuyết ban đầu có thể là:

| Giả thuyết về cách tính | 100.000 đồng | 200.000 đồng | 99.999 đồng |
|---|---:|---:|---:|
| Luôn trả về 10.000 | 10.000 | 10.000 | 10.000 |
| Luôn trả về 10% | 10.000 | 20.000 | 9.999 |
| Chỉ giảm từ 100.000, mức giảm 10% | 10.000 | 20.000 | 0 |

Ví dụ đầu tiên chưa phân biệt được cả ba giả thuyết vì chúng cùng trả về 10.000. Ví dụ thứ hai loại bỏ lời giải trả về hằng số. Ví dụ thứ ba kiểm tra ngưỡng và loại bỏ cách tính 10% cho mọi đơn hàng.

Khi chọn ca tiếp theo, hãy hỏi:

- Có cách triển khai đơn giản nhưng sai nào vẫn vượt qua các kiểm thử hiện có không?
- Đầu vào nào làm những cách hiểu khác nhau tạo ra kết quả khác nhau?
- Ranh giới hoặc nhánh nào chưa được kiểm tra?
- Kết quả mong đợi có được xác định từ yêu cầu đã thống nhất không?

Nếu nhiều ví dụ chỉ thay đổi dữ liệu nhưng cùng kiểm tra một nhánh, chúng có thể chưa bổ sung thông tin. Hãy chọn ví dụ làm rõ một điều kiện, mối quan hệ hoặc trường hợp biên còn thiếu.

## Mở rộng bộ ví dụ bằng kiểm thử tham số

Khi quy tắc đã rõ hơn, JUnit 5 cho phép gom các ví dụ cùng kiểm tra một hành vi vào kiểm thử tham số. Cách này giảm mã lặp nhưng vẫn giữ từng bộ dữ liệu và kết quả mong đợi rõ ràng:

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountCalculatorTest {
    private final DiscountCalculator calculator = new DiscountCalculator();

    @ParameterizedTest
    @CsvSource({
        "99999, 0",
        "100000, 10000",
        "150000, 15000",
        "200000, 20000"
    })
    void appliesTenPercentOnlyAtOrAboveThreshold(
        int subtotal,
        int expectedDiscount
    ) {
        assertEquals(expectedDiscount, calculator.discountFor(subtotal));
    }
}
~~~

Các ví dụ trong bảng dữ liệu kiểm tra phía dưới ngưỡng, đúng ngưỡng và nhiều giá trị phía trên ngưỡng. Chúng xác nhận điều kiện và phép tính theo tỷ lệ. Kiểm thử tham số phù hợp khi các ví dụ cùng kiểm tra một quy tắc. Nếu một trường hợp có ý nghĩa riêng hoặc cần chuẩn bị phụ thuộc khác, một phương thức kiểm thử riêng có thể dễ đọc hơn.

Không nên dùng kiểm thử tham số để che giấu các hành vi khác nhau trong một danh sách dài khó hiểu. Mỗi hàng nên có ý nghĩa và kết quả mong đợi có thể giải thích được.

## Green không có nghĩa là viết lời giải tổng quát nhất

Trong TDD, Green yêu cầu mã đủ để đáp ứng các kiểm thử hiện có. Triangulation giúp ta nhận ra khi lời giải quá cụ thể, nhưng không yêu cầu xây dựng một bộ quy tắc phức tạp cho mọi khả năng chưa được yêu cầu.

Với ví dụ giảm giá, không cần tạo một engine chính sách giảm giá, hệ thống cấu hình nhiều loại ưu đãi hay cấu trúc kế thừa chỉ để tính một mức giảm 10%. Hãy triển khai điều kiện và phép tính đang được yêu cầu. Nếu yêu cầu sau này bổ sung mã khuyến mãi, nhóm khách hàng hoặc mức giảm tối đa, hãy thêm ví dụ tương ứng trước khi mở rộng thiết kế.

Có thể dùng nguyên tắc sau:

- Một ví dụ đầu tiên xác định hành vi cụ thể.
- Ví dụ tiếp theo thử thách lời giải hiện tại.
- Ví dụ ở nhánh hoặc biên khác giúp xác định điều kiện cần thiết.
- Mã được tổng quát hóa vừa đủ để đáp ứng những quy tắc đã xác nhận.
- Bộ kiểm thử hiện có được chạy lại sau mỗi thay đổi.

Nếu một ví dụ mới không làm thay đổi mã, điều đó vẫn có ích: nó có thể xác nhận rằng lời giải hiện tại đã xử lý thêm một trường hợp. Không cần thêm độ phức tạp chỉ để mỗi kiểm thử mới buộc phải sửa mã.

## Phân biệt tổng quát hóa với khớp dữ liệu kiểm thử

Một nguy cơ là viết mã chỉ để khớp đúng các giá trị đang có trong test list. Ví dụ, nếu kiểm thử có các đầu vào 100.000 và 200.000, không nên viết:

~~~java
int discountFor(int subtotal) {
    if (subtotal == 100_000) {
        return 10_000;
    }
    if (subtotal == 200_000) {
        return 20_000;
    }
    return 0;
}
~~~

Mã này làm cho các ví dụ đã biết thành công nhưng không diễn tả quy tắc 10% cho mọi đơn hàng đủ điều kiện. Một ví dụ trung gian như 150.000 đồng sẽ phát hiện cách khớp dữ liệu đó. Tuy nhiên, mục tiêu không phải liên tục thêm thật nhiều số ngẫu nhiên; mục tiêu là kiểm tra quy tắc tổng quát được suy ra từ yêu cầu.

Hãy ưu tiên kiểm thử dựa trên điều kiện và quan hệ nghiệp vụ. Khi có thể, kiểm tra cả một ví dụ trung gian, một giá trị tại biên và một giá trị ở ngoài miền hợp lệ. Đối với miền đầu vào lớn, kết hợp phân vùng tương đương, phân tích giá trị biên và kiểm thử thuộc tính để tăng khả năng phát hiện lời giải chỉ khớp một vài ví dụ.

## Xử lý trường hợp biên và dữ liệu không hợp lệ

Triangulation nên được áp dụng cùng với phân tích trường hợp biên. Sau khi xác định quy tắc giảm giá, hãy làm rõ thêm những điểm như:

- Giá trị đúng ngưỡng có được giảm không?
- Giá trị thấp hơn ngưỡng một đơn vị có được giảm không?
- Giá trị bằng 0 có hợp lệ không?
- Giá trị âm bị từ chối bằng ngoại lệ hay kết quả lỗi?
- Nếu mức giảm có phần lẻ, quy tắc làm tròn được xác định thế nào?

Nếu hợp đồng quy định subtotal không được âm, có thể thêm kiểm thử:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void rejectsNegativeSubtotal() {
    DiscountCalculator calculator = new DiscountCalculator();

    assertThrows(
        IllegalArgumentException.class,
        () -> calculator.discountFor(-1)
    );
}
~~~

Sau khi kiểm thử thất bại đúng vì chưa có xác thực đầu vào, bổ sung điều kiện tương ứng:

~~~java
final class DiscountCalculator {
    int discountFor(int subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("subtotal must be non-negative");
        }

        if (subtotal < 100_000) {
            return 0;
        }

        return subtotal / 10;
    }
}
~~~

Kiểm thử mới mở rộng hợp đồng đã xác nhận: giá trị âm bị từ chối. Nếu yêu cầu chưa nói cách xử lý số âm hoặc làm tròn, cần làm rõ trước khi coi một kết quả cụ thể là đúng.

## Dùng test double khi ví dụ phụ thuộc vào hệ thống khác

Một quy tắc nghiệp vụ có thể cần dữ liệu từ dịch vụ khác. Chẳng hạn, mức giảm giá phụ thuộc vào hạng thành viên được lưu trong hệ thống tài khoản. Nếu kiểm thử đơn vị gọi dịch vụ thật, phản hồi có thể chậm và không ổn định.

Có thể tách phụ thuộc qua giao diện và cung cấp stub hoặc fake trong kiểm thử. Ví dụ, một **MemberTierProvider** giả lập trả về hạng thành viên cụ thể giúp kiểm tra phép tính giảm giá trong điều kiện xác định. Khi thêm ví dụ khác, thay đổi hạng thành viên hoặc giá trị đơn hàng để phân biệt các quy tắc.

Test double phải phản ánh hợp đồng mà mã đang dùng. Nếu chỉ tạo một mock để xác minh chi tiết lời gọi nội bộ mà không kiểm tra kết quả nghiệp vụ, kiểm thử có thể dễ vỡ khi cấu trúc được refactor. Hãy kiểm tra kết quả quan sát được và dành kiểm thử tích hợp để xác nhận kết nối với dịch vụ thật.

## Quy trình áp dụng triangulation trong bước Xanh

Khi một kiểm thử mới đã tạo ra trạng thái Red có ý nghĩa, hãy tiến hành:

1. **Xem lại các ví dụ hiện có:** xác định những đầu vào và nhánh đã được kiểm tra.
2. **Tìm lời giải đơn giản nhất:** triển khai lượng mã tối thiểu để ví dụ mới thành công.
3. **Tìm giả thuyết sai còn sống:** nghĩ đến một cách triển khai đơn giản nhưng chưa đúng vẫn vượt qua các kiểm thử hiện tại.
4. **Thêm ví dụ phân biệt:** chọn đầu vào làm cách triển khai sai đó cho kết quả khác với yêu cầu.
5. **Tổng quát hóa vừa đủ:** thay lời giải quá cụ thể bằng quy tắc thể hiện mối quan hệ hoặc điều kiện đã được xác nhận.
6. **Chạy toàn bộ kiểm thử liên quan:** bảo đảm ví dụ mới và các hành vi cũ đều thành công.
7. **Cập nhật test list:** ghi điều đã xác nhận, giả định đã bị bác bỏ và câu hỏi còn mở.

Một kiểm thử mới có thể khiến nhóm nhận ra yêu cầu chưa rõ. Trong trường hợp đó, đừng tự chọn kết quả mong muốn để tiếp tục. Hãy làm rõ hợp đồng, cập nhật ví dụ và chỉ sau đó mới triển khai.

## Những sai lầm thường gặp

- **Chỉ viết mã khớp ví dụ đầu tiên:** lời giải có thể là hằng số hoặc nhánh đặc biệt cho một đầu vào.
- **Thêm nhiều ví dụ giống nhau:** số lượng test tăng nhưng không loại bỏ thêm giả thuyết sai nào.
- **Tổng quát hóa quá sớm:** tạo abstraction hoặc cấu hình cho những quy tắc chưa được yêu cầu.
- **Khớp từng giá trị kiểm thử:** mã xử lý danh sách ví dụ thay vì biểu diễn quy tắc nghiệp vụ.
- **Bỏ qua biên:** các ví dụ đều ở giữa miền hợp lệ nên điều kiện ngưỡng sai vẫn không bị phát hiện.
- **Thay đổi assertion để giữ màu xanh:** kết quả mong đợi phải dựa trên yêu cầu đã thống nhất.
- **Không chạy lại các kiểm thử cũ:** lời giải mới có thể làm hỏng hành vi đã xác nhận trước đó.

## Danh sách rà soát sau khi tổng quát hóa

Trước khi kết thúc bước Green, hãy xác nhận:

- Có nhiều ví dụ khác nhau cùng hỗ trợ quy tắc được triển khai.
- Ví dụ mới thực sự phân biệt được lời giải hiện tại với ít nhất một giả thuyết sai có thể xảy ra.
- Mã thể hiện quy tắc nghiệp vụ, không chỉ khớp các giá trị trong test list.
- Điều kiện biên và đầu vào không hợp lệ đã được xem xét theo hợp đồng.
- Không thêm abstraction hoặc khả năng chưa cần thiết.
- Kiểm thử mới và các kiểm thử liên quan đều chạy thành công.
- Có thể giải thích vì sao quy tắc tổng quát hiện tại được các ví dụ và yêu cầu hỗ trợ.

Triangulation giúp bước Xanh tiến từ một lời giải vừa đủ cho một ví dụ đến một quy tắc có thể giải thích và kiểm chứng bằng nhiều ví dụ. Hãy chọn dữ liệu có chủ đích, dùng kết quả để loại bỏ giả định sai, tổng quát hóa ở mức cần thiết và giữ toàn bộ kiểm thử xanh. Sau đó, bước Refactor có thể cải thiện cấu trúc trên nền hành vi đã được xác nhận.
