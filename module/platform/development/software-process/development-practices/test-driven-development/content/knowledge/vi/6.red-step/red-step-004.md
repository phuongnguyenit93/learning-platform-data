# Phân biệt lỗi biên dịch có chủ đích với thất bại kiểm tra hành vi

Trong chương **Bước Đỏ** của module **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT**, Red là phản hồi cho biết ví dụ kiểm thử mới chưa được đáp ứng. Tuy nhiên, không phải mọi dấu hiệu màu đỏ trong IDE hay mọi lệnh build có mã thoát khác 0 đều chứng minh hành vi nghiệp vụ đang sai. Cần phân biệt lỗi biên dịch, thất bại assertion, lỗi thực thi kiểm thử và lỗi môi trường để biết bước tiếp theo trong Test-Driven Development (TDD).

Một kiểm thử chỉ có thể xác nhận hành vi khi nó biên dịch, được bộ chạy phát hiện, thực sự thực thi và đi đến điểm kiểm tra kết quả. Lỗi biên dịch có thể là tín hiệu ban đầu có chủ đích khi ta vừa mô tả một API chưa tồn tại. Nhưng lúc đó chưa có assertion nào được chạy. Muốn kiểm tra hành vi, hãy đưa mã về trạng thái biên dịch được rồi chạy kiểm thử để quan sát kết quả thực tế.

## Một lần chạy kiểm thử đi qua những bước nào?

Với JUnit 5 trong một dự án Java, bộ công cụ thường thực hiện theo chuỗi sau:

1. Biên dịch mã sản phẩm.
2. Biên dịch mã kiểm thử và liên kết các dependency cần thiết.
3. Phát hiện các lớp và phương thức kiểm thử.
4. Khởi tạo fixture hoặc đối tượng cần thiết, rồi thực thi phương thức có annotation kiểm thử.
5. Đánh giá assertion và ghi nhận kết quả.
6. Thu dọn tài nguyên và tạo báo cáo.

Nếu quá trình dừng ở bước biên dịch, kiểm thử chưa được thực thi. Nếu lớp kiểm thử không được phát hiện, không có assertion nào chạy. Chỉ khi phương thức kiểm thử đã thực thi đến phần xác nhận kết quả, ta mới có bằng chứng trực tiếp rằng hành vi mong đợi chưa được đáp ứng.

Vì vậy, hãy đọc chi tiết đầu ra thay vì chỉ nhìn biểu tượng đỏ hoặc dòng tổng kết như “BUILD FAILED”. Cùng một lệnh có thể thất bại do lỗi cú pháp, lỗi assertion, ngoại lệ không mong đợi hoặc không khởi tạo được môi trường.

## Lỗi biên dịch có chủ đích trong bước Đỏ

Khi viết kiểm thử trước, đôi khi ta mô tả một phương thức hoặc lớp sản phẩm chưa tồn tại. Ví dụ, kiểm thử gọi **DiscountCalculator.discountFor(...)** trước khi lớp **DiscountCalculator** được tạo. Trình biên dịch báo không tìm thấy lớp hoặc phương thức.

Đây có thể là lỗi biên dịch có chủ đích: kiểm thử đã phác thảo API mà ta muốn sử dụng. Nó giúp làm rõ tên phương thức, tham số và kiểu kết quả. Tuy nhiên, lỗi này chỉ xác nhận mã hiện chưa có cấu trúc cần thiết để biên dịch. Nó chưa kiểm tra quy tắc giảm giá.

Có hai bước cần phân biệt:

- **Phản hồi về hình dạng API:** mã kiểm thử không biên dịch vì kiểu hoặc phương thức dự kiến chưa tồn tại. Đây có thể là tín hiệu đầu tiên trong một cách tiếp cận TDD.
- **Phản hồi về hành vi:** mã kiểm thử đã biên dịch và được thực thi, nhưng kết quả thực tế không khớp với kết quả mong đợi. Đây mới là thất bại assertion thể hiện hành vi chưa được đáp ứng.

Sau khi thấy lỗi thiếu lớp hoặc phương thức, hãy tạo phần khai báo tối thiểu để dự án biên dịch. Không cần triển khai quy tắc nghiệp vụ ngay. Mục tiêu là chuyển từ lỗi cấu trúc sang một kiểm thử chạy được, để assertion có thể chỉ ra hành vi cần bổ sung.

Lỗi biên dịch không phải lúc nào cũng có chủ đích. Nếu nó xuất phát từ lỗi gõ tên trong chính lớp kiểm thử, thiếu import, sai kiểu dữ liệu, sai cú pháp, thiếu dependency JUnit hoặc cấu hình JDK, đó là lỗi cần sửa trước khi tiếp tục. Không nên xem chúng là bằng chứng rằng kiểm thử đã phát hiện một hành vi nghiệp vụ chưa đúng.

## Thất bại assertion: kiểm thử đã chạy và hành vi chưa đúng

Thất bại assertion (assertion failure) xảy ra khi kiểm thử đã thực thi đến câu lệnh xác nhận nhưng kết quả không đúng như mong đợi. Ví dụ, yêu cầu quy định đơn hàng từ 100.000 đồng được giảm 10%. Với đơn hàng 100.000 đồng, mức giảm phải là 10.000 đồng.

Viết kiểm thử JUnit 5 trước:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountCalculatorTest {
    @Test
    void appliesTenPercentDiscountAtThreshold() {
        DiscountCalculator calculator = new DiscountCalculator();

        assertEquals(10_000, calculator.discountFor(100_000));
    }
}
~~~

Ở lần đầu, lớp hoặc phương thức có thể chưa tồn tại nên dự án chưa biên dịch. Sau khi xác định đây là API đang được thiết kế, tạo phần khai báo tối thiểu:

~~~java
final class DiscountCalculator {
    int discountFor(int subtotal) {
        return 0;
    }
}
~~~

Chạy lại kiểm thử. Lúc này mã biên dịch và JUnit có thể thực thi phương thức. Kiểm thử thất bại vì kết quả thực tế là 0 trong khi kết quả mong đợi là 10.000. Đây là trạng thái Đỏ có ý nghĩa về hành vi: ta đã chứng minh ví dụ cụ thể chưa được đáp ứng.

Tiếp theo, viết lượng mã nhỏ nhất để làm kiểm thử xanh:

~~~java
final class DiscountCalculator {
    int discountFor(int subtotal) {
        return subtotal >= 100_000 ? subtotal / 10 : 0;
    }
}
~~~

Chạy lại kiểm thử. Nếu assertion thành công, ví dụ tại ngưỡng đã chuyển sang Xanh. Sau đó, tiếp tục bổ sung các ca khác như đơn hàng dưới ngưỡng, đơn hàng lớn hơn ngưỡng và dữ liệu không hợp lệ theo hợp đồng. Không nên suy ra rằng một ca xanh đã xác nhận mọi trường hợp của quy tắc giảm giá.

Một thông báo assertion thường hiển thị giá trị mong đợi và giá trị thực tế. Hãy dùng hai giá trị đó để xác định sự khác biệt. Nếu mong đợi là 10.000 và thực tế là 0, có thể điều kiện ngưỡng hoặc phép tính chưa được triển khai. Nếu hai giá trị khác nhau do đơn vị tiền hoặc quy tắc làm tròn chưa rõ, cần xem lại yêu cầu trước khi sửa mã.

## Phân biệt assertion failure với lỗi thực thi kiểm thử

Một kiểm thử có thể được phát hiện và bắt đầu chạy nhưng kết thúc bằng ngoại lệ không mong đợi trước khi assertion được đánh giá. Bộ chạy thường báo trạng thái lỗi (error) thay vì thất bại assertion.

Ví dụ, nếu phương thức sản phẩm ném NullPointerException do truy cập một đối tượng chưa được khởi tạo, kiểm thử đã thực thi nhưng không đi đến kết quả xác nhận. Ngoại lệ đó có thể là lỗi trong mã sản phẩm, trong phần chuẩn bị dữ liệu hoặc trong test double.

Một số trường hợp thường gặp:

| Kết quả | Điều đã xảy ra | Cách xử lý |
|---|---|---|
| Compilation error | Mã sản phẩm hoặc mã kiểm thử không biên dịch | Đọc lỗi đầu tiên, sửa cú pháp, kiểu, import hoặc dependency |
| Class/method not found | Kiểm thử gọi API chưa được khai báo hoặc sai tên | Xác nhận API dự kiến; tạo khai báo tối thiểu hoặc sửa tên gọi |
| Assertion failed | Kiểm thử đã chạy đến assertion nhưng kết quả khác mong đợi | So sánh expected/actual và đối chiếu quy tắc nghiệp vụ |
| Unexpected exception | Kiểm thử bắt đầu chạy nhưng dừng do ngoại lệ | Xác định ngoại lệ phát sinh ở setup, mã sản phẩm hay test double |
| No tests found | Bộ chạy không phát hiện ca kiểm thử | Kiểm tra annotation, tên lớp, cấu hình test engine và bộ lọc |
| Environment/setup failure | Không khởi tạo được môi trường hoặc phụ thuộc cần thiết | Sửa cấu hình, tài nguyên hoặc dịch vụ kiểm thử rồi chạy lại |

Không nên sửa assertion để che một ngoại lệ không mong đợi. Trước hết xác định ngoại lệ là một phần của hợp đồng hay là lỗi ngoài dự kiến. Nếu yêu cầu nói đầu vào sai phải ném IllegalArgumentException, hãy viết kiểm thử xác nhận đúng ngoại lệ bằng **assertThrows**. Nếu NullPointerException xuất hiện khi xử lý một đầu vào hợp lệ, đó có thể là lỗi sản phẩm cần sửa.

## Cách đọc kết quả trong IDE và dòng lệnh

Trong IDE, mở kết quả của lần chạy và xác định kiểm thử đã dừng ở đâu. Nếu IDE hiển thị lỗi biên dịch, mở thông báo đầu tiên trong phần Build. Nếu JUnit hiển thị một phương thức thất bại, chọn phương thức đó để xem expected, actual và stack trace. Khi cần, đặt breakpoint ở phần chuẩn bị, lời gọi phương thức sản phẩm và assertion để xem dữ liệu thực tế.

Với Gradle, có thể chạy một lớp kiểm thử cụ thể:

~~~bash
./gradlew test --tests "com.example.DiscountCalculatorTest"
~~~

Với Maven:

~~~bash
mvn -Dtest=DiscountCalculatorTest test
~~~

Tên package và lớp trong ví dụ cần được thay bằng tên thực tế của dự án. Gradle và Maven có thể trả mã thoát khác 0 cho cả lỗi biên dịch lẫn thất bại kiểm thử. Mã thoát chỉ cho biết tác vụ không hoàn tất thành công; log và báo cáo mới cho biết nguyên nhân.

Khi xem log, hãy tìm lỗi đầu tiên có ý nghĩa. Những lỗi xuất hiện sau đó có thể chỉ là hệ quả của lỗi ban đầu. Ví dụ, nếu một lớp sản phẩm không biên dịch, các thông báo tiếp theo về việc không tải được lớp kiểm thử có thể là hậu quả, không phải vấn đề độc lập.

## Quy trình xử lý Red có thể lặp lại

Khi một kiểm thử mới cho kết quả đỏ, hãy đi theo trình tự sau:

1. **Xác nhận lệnh đã chạy đúng:** kiểm tra đúng module, lớp kiểm thử và phương thức cần chạy.
2. **Kiểm tra biên dịch:** nếu lỗi vì API mới chưa tồn tại, xác nhận đó là phần thiết kế đang được phác thảo. Nếu lỗi nằm ở test, import hoặc cấu hình, sửa lỗi đó trước.
3. **Tạo phần khai báo tối thiểu:** khi cần, thêm lớp và chữ ký phương thức đủ để mã biên dịch, chưa triển khai quy tắc nghiệp vụ.
4. **Chạy lại kiểm thử:** bảo đảm bộ chạy phát hiện và thực thi đúng phương thức.
5. **Đọc nguyên nhân thất bại:** xác định assertion mismatch, ngoại lệ không mong đợi hay lỗi chuẩn bị môi trường.
6. **Xác nhận Red có ý nghĩa:** kiểm thử thất bại vì hành vi cụ thể chưa được đáp ứng, không phải do một lỗi không liên quan.
7. **Tiến tới Green:** viết mã tối thiểu đáp ứng ví dụ và chạy lại cả kiểm thử mới lẫn các kiểm thử liên quan.

Nếu kiểm thử thất bại vì thiếu dependency hoặc môi trường không có dịch vụ cần thiết, hãy sửa cấu hình hoặc thay phụ thuộc bằng test double phù hợp trong kiểm thử đơn vị. Không nên tiếp tục triển khai dựa trên một lần chạy chưa thực sự xác nhận hành vi.

## Ví dụ về các trạng thái trong cùng một vòng TDD

Với yêu cầu giảm 10% cho đơn hàng từ 100.000 đồng:

| Lần chạy | Tình trạng mã | Kết quả | Ý nghĩa |
|---|---|---|---|
| 1 | Chưa có lớp DiscountCalculator | Lỗi biên dịch: không tìm thấy lớp | API chưa được khai báo; chưa có kiểm thử hành vi |
| 2 | Có lớp và phương thức, luôn trả về 0 | Assertion thất bại: mong đợi 10.000, thực tế 0 | Kiểm thử đã chạy và hành vi chưa đúng |
| 3 | Phương thức tính giảm giá theo ngưỡng | Assertion thành công | Ví dụ tại ngưỡng đã đạt |
| 4 | Refactor tên hằng số hoặc cấu trúc điều kiện | Bộ kiểm thử vẫn thành công | Hành vi đã xác nhận được giữ nguyên |

Bảng này cho thấy trạng thái Đỏ có thể xuất hiện ở nhiều tầng. Lỗi biên dịch ở lần đầu có thể giúp phác thảo API, nhưng không thay thế thất bại assertion. Chỉ sau khi kiểm thử chạy được, nhóm mới có bằng chứng về hành vi cần thay đổi.

## Những nhầm lẫn cần tránh

- **Xem mọi lỗi build là Red hợp lệ:** build có thể dừng vì lỗi cú pháp, dependency hoặc môi trường.
- **Cho rằng lỗi biên dịch đã kiểm tra nghiệp vụ:** khi không có phương thức kiểm thử nào chạy, chưa có hành vi nào được xác nhận.
- **Bỏ qua lỗi biên dịch vì nghĩ đó là chủ đích:** lỗi trong chính test hoặc cấu hình cần được sửa để có thể chạy assertion.
- **Sửa mã quá nhiều trước khi có assertion failure:** khi mã được viết trước khi kiểm thử chạy, nhóm mất cơ hội nhận phản hồi cụ thể.
- **Sửa expected để khớp kết quả hiện tại:** chỉ thay đổi kết quả mong đợi khi yêu cầu nghiệp vụ đã được xác nhận lại.
- **Nhầm ngoại lệ bất kỳ với hành vi từ chối hợp lệ:** kiểm thử phải xác nhận đúng loại lỗi và đúng điều kiện gây lỗi.

Một vòng Red tốt phải có nguyên nhân rõ ràng. Khi nhìn vào kết quả, người phát triển có thể giải thích kiểm thử nào đã chạy, nó đang kiểm tra quy tắc nào và vì sao kết quả hiện tại chưa đạt.

## Danh sách rà soát trước khi chuyển sang Green

- Kiểm thử mới đã được bộ chạy phát hiện.
- Nếu có lỗi biên dịch, đã xác định đó là API chưa khai báo hay lỗi trong test/cấu hình.
- Mã kiểm thử đã biên dịch thành công trước khi đánh giá hành vi.
- Kiểm thử đã thực thi đến assertion hoặc xác nhận ngoại lệ theo hợp đồng.
- Thất bại có nguyên nhân liên quan trực tiếp đến hành vi cần bổ sung.
- Giá trị mong đợi bắt nguồn từ yêu cầu, không phải phỏng đoán để làm test xanh.
- Các lỗi môi trường và phụ thuộc đã được phân biệt với lỗi sản phẩm.

Trong TDD, mục tiêu của bước Đỏ là tạo ra bằng chứng cụ thể về một hành vi chưa được đáp ứng. Lỗi biên dịch có chủ đích có thể giúp định hình API ở đầu vòng lặp, nhưng cần tiếp tục cho đến khi kiểm thử biên dịch và chạy được. Khi assertion thất bại đúng như dự đoán, ta có một điểm xuất phát đáng tin cậy để viết mã tối thiểu ở bước Xanh.
