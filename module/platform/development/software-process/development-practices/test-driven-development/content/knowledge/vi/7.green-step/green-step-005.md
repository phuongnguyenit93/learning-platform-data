# Chọn triển khai trực tiếp khi lời giải đã rõ

Trong bước Green của Test-Driven Development (TDD), mục tiêu là làm cho kiểm thử đang thất bại chuyển sang thành công bằng phần mã đơn giản nhất đáp ứng hành vi đã mô tả. Khi quy tắc nghiệp vụ và cách tính đã rõ, lập trình viên có thể triển khai trực tiếp bằng một biểu thức, điều kiện hoặc vòng lặp ngắn. Không cần tạo thêm lớp, interface hay cơ chế mở rộng khi ca hiện tại chưa đòi hỏi.

Triển khai trực tiếp không có nghĩa là bỏ qua bước Red hoặc viết toàn bộ tính năng theo suy đoán. Trước tiên, test phải mô tả hành vi và thất bại vì đúng lý do. Sau đó, mã được bổ sung vừa đủ để đáp ứng test. Khi ca tiếp theo cho thấy nhu cầu mới, thiết kế được mở rộng hoặc tái cấu trúc dựa trên bằng chứng cụ thể.

## 1. Khi nào lời giải đã đủ rõ để triển khai trực tiếp?

Có thể chọn cách triển khai trực tiếp khi nhóm đã hiểu đầu vào, quy tắc xử lý và kết quả mong đợi, đồng thời cách giải hiện tại không cần đến một cấu trúc phức tạp.

Các dấu hiệu thường gặp:

- Quy tắc có thể diễn đạt bằng một phép tính hoặc một số điều kiện rõ ràng.
- Dữ liệu cần thiết đã có sẵn trong đối tượng hoặc được truyền qua tham số.
- Hành vi không phụ thuộc vào dịch vụ bên ngoài, trạng thái phân tán hay quy trình nhiều bước.
- Ca kiểm thử có expected result cụ thể và có thể xác định độc lập với mã sản xuất.
- Có thể viết phần mã đủ dùng trong một thay đổi nhỏ, dễ đọc và dễ kiểm tra.

Ví dụ, chính sách giao hàng quy định đơn hàng có tổng tiền từ 500.000 đồng trở lên được miễn phí vận chuyển; các đơn hàng thấp hơn ngưỡng phải trả 30.000 đồng. Nếu đây là toàn bộ quy tắc đã được xác nhận, một câu lệnh if hoặc toán tử điều kiện là đủ để triển khai.

Ngược lại, nếu chính sách còn phụ thuộc khu vực, trọng lượng, nhà vận chuyển, khuyến mãi, thời điểm hoặc trạng thái khách hàng, lời giải chưa đủ rõ để gói trong một biểu thức. Nhóm cần làm rõ quy tắc hoặc chọn một lát cắt nhỏ hơn trước khi triển khai.

## 2. Nguyên tắc của bước Green

Một implementation Green tốt cần đáp ứng ba nguyên tắc.

### Chỉ giải quyết hành vi đang được kiểm tra

Hãy đọc test hiện tại và xác định chính xác điều nó yêu cầu. Nếu test chỉ kiểm tra phí vận chuyển cho một đơn hàng dưới ngưỡng, mã cần tính đúng trường hợp đó. Không cần tự thêm cấu hình nhiều mức phí, hệ thống phân vùng hay bộ máy chính sách tổng quát nếu chưa có ca nào yêu cầu.

Điều này không khuyến khích viết mã cẩu thả. Phần mã vẫn cần đúng, dễ hiểu và tuân theo quy ước của dự án. Ý chính là tránh triển khai những khả năng chưa có bằng chứng từ yêu cầu hoặc kiểm thử.

### Ưu tiên cách diễn đạt rõ ràng

Mã ngắn không phải lúc nào cũng là mã đơn giản. Một biểu thức lồng nhiều toán tử có thể khó đọc hơn một câu lệnh if. Hãy chọn cách mà người khác có thể hiểu quy tắc mà không phải giải mã.

Ví dụ, hai cách sau có cùng ý nghĩa:

~~~java
return subtotal >= 500_000 ? 0 : 30_000;
~~~

~~~java
if (subtotal >= 500_000) {
    return 0;
}
return 30_000;
~~~

Với một điều kiện đơn giản, cả hai đều phù hợp. Nếu có nhiều nhánh hoặc điều kiện cần giải thích, câu lệnh if thường dễ mở rộng và gỡ lỗi hơn.

### Không thiết kế trước những biến thể chưa xuất hiện

Một lớp cấu hình, interface chiến lược hoặc factory có thể hữu ích khi thực sự có nhiều chính sách cần thay thế. Nhưng nếu hiện tại chỉ có một quy tắc ổn định, những abstraction đó có thể làm tăng số thành phần phải hiểu và bảo trì.

Hãy giữ thiết kế nhỏ, quan sát các ca tiếp theo rồi trích xuất abstraction khi có nhiều hành vi hoặc trách nhiệm thực sự cần được tách biệt.

## 3. Ví dụ: tính phí vận chuyển theo ngưỡng

Giả sử yêu cầu đã được xác nhận:

- Tổng tiền đơn hàng từ 500.000 đồng trở lên: phí vận chuyển bằng 0.
- Tổng tiền thấp hơn 500.000 đồng: phí vận chuyển là 30.000 đồng.
- Đơn vị tiền được biểu diễn bằng số nguyên đồng Việt Nam.
- Bài toán hiện tại chỉ xét tổng tiền hàng, chưa xét khu vực hoặc trọng lượng.

Danh sách ca kiểm thử ban đầu có thể gồm:

| Mã | Tổng tiền hàng | Phí vận chuyển mong đợi | Mục đích |
|---|---:|---:|---|
| T1 | 300.000 | 30.000 | Xác nhận nhánh dưới ngưỡng |
| T2 | 500.000 | 0 | Xác nhận giá trị đúng tại ngưỡng |
| T3 | 700.000 | 0 | Xác nhận nhánh trên ngưỡng |
| T4 | 499.999 | 30.000 | Kiểm tra giá trị ngay dưới ngưỡng |

T1 là ca đầu tiên phù hợp: chỉ cần một giá trị đầu vào, một lời gọi và một kết quả. Nó buộc hệ thống cung cấp hành vi tính phí cho đơn hàng dưới ngưỡng. Các ca còn lại sẽ xác minh ranh giới và nhánh miễn phí.

## 4. Viết test trước và xác nhận Red

Tạo lớp kiểm thử bằng JUnit Jupiter. Ví dụ dưới đây giả định mã nguồn thuộc package com.example:

~~~java
package com.example;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeeCalculatorTest {

    @Test
    void chargesStandardFeeBelowFreeShippingThreshold() {
        ShippingFeeCalculator calculator = new ShippingFeeCalculator();

        long fee = calculator.calculate(300_000);

        assertEquals(30_000, fee);
    }
}
~~~

Ở bước đầu, lớp ShippingFeeCalculator có thể chưa tồn tại. Hãy tạo phần khung tối thiểu để test biên dịch và được thực thi:

~~~java
package com.example;

public final class ShippingFeeCalculator {

    public long calculate(long subtotal) {
        return 0;
    }
}
~~~

Chạy test bằng wrapper của dự án. JUnit phải phát hiện phương thức kiểm thử và báo thất bại vì phí thực tế là 0 trong khi expected là 30.000. Đây là Red có ý nghĩa: test đã chạy, assertion được đánh giá và hành vi chưa được đáp ứng.

Nếu build báo không tìm thấy test, thiếu JUnit hoặc không biên dịch được vì cấu hình JDK, đó là lỗi môi trường. Hãy sửa cấu hình trước khi coi kết quả là Red.

## 5. Triển khai trực tiếp để đạt Green

Vì quy tắc hiện tại chỉ có một ngưỡng và hai mức phí, cách triển khai trực tiếp là đủ:

~~~java
package com.example;

public final class ShippingFeeCalculator {

    public long calculate(long subtotal) {
        if (subtotal >= 500_000) {
            return 0;
        }

        return 30_000;
    }
}
~~~

Chạy lại test. Khi kết quả là 30.000 và test chuyển sang Green, implementation đã đáp ứng T1.

Hãy chú ý rằng mã chỉ chứa quy tắc cần thiết để xử lý hành vi đã kiểm tra. Chưa cần tạo ShippingPolicy interface, lớp FreeShippingRule hay danh sách cấu hình. Nếu sau này xuất hiện nhiều chính sách, nhóm có thể đánh giá lại cấu trúc bằng các ca mới.

## 6. Thêm ca tiếp theo để xác nhận ranh giới

Sau T1, chọn T2 để xác nhận đơn hàng đúng bằng ngưỡng được miễn phí:

~~~java
@Test
void waivesFeeAtFreeShippingThreshold() {
    ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    long fee = calculator.calculate(500_000);

    assertEquals(0, fee);
}
~~~

Với implementation hiện tại, test này phải chuyển sang Green ngay. Đây là kết quả bình thường: ca mới xác nhận thêm một phần hợp đồng mà câu lệnh điều kiện đã đáp ứng.

Tiếp theo, thêm T4 để xác nhận giá trị ngay dưới ngưỡng:

~~~java
@Test
void chargesStandardFeeOneUnitBelowThreshold() {
    ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    long fee = calculator.calculate(499_999);

    assertEquals(30_000, fee);
}
~~~

Ca T3 kiểm tra phía trên ngưỡng:

~~~java
@Test
void waivesFeeAboveFreeShippingThreshold() {
    ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    long fee = calculator.calculate(700_000);

    assertEquals(0, fee);
}
~~~

Nếu tất cả ca đều chạy đạt, implementation trực tiếp đã đáp ứng các trường hợp đã liệt kê. Không cần tái cấu trúc chỉ để tạo ra một thay đổi. Refactor có ý nghĩa khi có sự trùng lặp, tên chưa rõ, trách nhiệm bị trộn lẫn hoặc ca mới cho thấy cấu trúc hiện tại khó mở rộng.

## 7. Khi nào nên dừng triển khai trực tiếp và xem lại thiết kế?

Một quy tắc đơn giản ban đầu có thể phát triển khi yêu cầu mới xuất hiện. Ví dụ, phí vận chuyển có thể thay đổi theo khu vực hoặc trọng lượng. Khi đó, không nên tiếp tục thêm nhiều toán tử điều kiện vào cùng một phương thức nếu chúng làm luồng xử lý khó hiểu.

Hãy xem lại thiết kế khi có một hoặc nhiều dấu hiệu:

- Nhiều nhánh nghiệp vụ độc lập cần được cấu hình hoặc thay thế.
- Cùng một quy tắc được lặp lại ở nhiều nơi.
- Phương thức bắt đầu nhận nhiều tham số liên quan đến các khái niệm khác nhau.
- Một nhánh cần truy cập dịch vụ hoặc dữ liệu bên ngoài.
- Các thay đổi nhỏ liên tục làm hỏng những nhánh không liên quan.
- Test phải thiết lập quá nhiều trạng thái để kiểm tra một quy tắc đơn lẻ.

Khi đó, tiếp tục TDD bằng một test mô tả quy tắc mới. Test mới sẽ cho thấy abstraction hoặc ranh giới nào thực sự cần thiết. Sau khi test chuyển sang Green, refactor để gom quy tắc liên quan, đặt tên rõ và loại bỏ lặp lại.

### Ví dụ khi chính sách phát triển

Giả sử sản phẩm bổ sung chính sách theo khu vực:

| Khu vực | Dưới ngưỡng | Từ ngưỡng trở lên |
|---|---:|---:|
| Nội thành | 20.000 | 0 |
| Ngoại thành | 35.000 | 0 |

Bây giờ phương thức cần biết khu vực. Có thể bắt đầu bằng một test cho phí ngoại thành dưới ngưỡng, sau đó mới quyết định có cần tách ShippingPolicy hay không. Nếu số lượng khu vực và quy tắc tăng lên, một đối tượng chính sách có thể giúp gom dữ liệu và hành vi. Nếu chỉ có hai trường hợp ổn định, một nhánh rõ ràng vẫn có thể đủ.

Không nên chọn abstraction chỉ vì có thể tưởng tượng thêm nhiều khu vực trong tương lai. Hãy để nhu cầu đã được xác nhận và các test cụ thể dẫn dắt quyết định.

## 8. Phân biệt triển khai trực tiếp với hard-code kết quả

Triển khai trực tiếp không có nghĩa là trả về đúng hằng số của một test cụ thể.

Ví dụ sau làm test T1 xanh nhưng không triển khai quy tắc:

~~~java
public long calculate(long subtotal) {
    return 30_000;
}
~~~

Mã này luôn thu phí 30.000, kể cả đơn hàng đạt ngưỡng. Nó chỉ khớp với dữ liệu của T1, không đáp ứng hợp đồng chung đã nêu.

Một implementation Green đúng cần thể hiện quy tắc được yêu cầu:

~~~java
public long calculate(long subtotal) {
    return subtotal >= 500_000 ? 0 : 30_000;
}
~~~

Đây vẫn là triển khai trực tiếp vì quy tắc có hai nhánh rõ ràng và mã thể hiện trực tiếp điều kiện nghiệp vụ. Nó không phải hard-code kết quả cho riêng một đầu vào.

Khi chỉ có một test, rất dễ viết mã vừa đủ để làm test đó xanh nhưng bỏ qua quy tắc rộng hơn đã được xác nhận. Vì vậy, trước khi triển khai, hãy đọc yêu cầu và test list để hiểu phạm vi của hành vi hiện tại. Mỗi vòng chỉ cần triển khai một lát cắt nhỏ, nhưng lát cắt đó phải đúng với hợp đồng.

## 9. Những sai lầm thường gặp ở bước Green

**Viết abstraction quá sớm.** Tạo interface, factory và hệ thống cấu hình cho một quy tắc đơn giản làm tăng chi phí hiểu mã. Chỉ tách khi có nhiều hành vi hoặc trách nhiệm cần được quản lý độc lập.

**Dùng hằng số để làm xanh một ca duy nhất.** Trả về đúng expected của đầu vào hiện tại không chứng minh quy tắc tổng quát. Hãy triển khai điều kiện đã thống nhất và thêm ca tiếp theo để kiểm tra nhánh còn lại.

**Bỏ qua các giá trị biên.** Một test dưới ngưỡng chưa xác nhận điều kiện bằng ngưỡng. Hãy bổ sung ca tại ngưỡng và ngay dưới hoặc trên ngưỡng khi quy tắc phụ thuộc ranh giới.

**Nhồi nhiều điều kiện vào một biểu thức khó đọc.** Mã ít dòng không nhất thiết dễ hiểu. Dùng if hoặc tách phương thức khi điều kiện có nhiều ý nghĩa nghiệp vụ.

**Thêm xử lý lỗi chưa được quy định.** Không tự đặt quy tắc cho giá trị âm, null hoặc dữ liệu bất thường nếu yêu cầu chưa nói rõ. Hãy làm rõ hợp đồng và viết test trước khi quyết định cách xử lý.

**Tiếp tục mở rộng phương thức sau khi trách nhiệm đã thay đổi.** Khi nhiều chính sách hoặc phụ thuộc xuất hiện, hãy thêm test mới và xem xét tách thiết kế thay vì nối thêm các nhánh không liên quan.

**Refactor khi test chưa xanh.** Trước tiên phải đạt Green cho hành vi hiện tại. Sau đó mới thay đổi cấu trúc và chạy lại toàn bộ test liên quan để bảo đảm hành vi không đổi.

## 10. Checklist quyết định triển khai trực tiếp

Trước khi viết mã Green, hãy tự hỏi:

1. Quy tắc nghiệp vụ của ca hiện tại đã rõ và được xác nhận chưa?
2. Expected result có được xác định độc lập với implementation không?
3. Có thể đáp ứng hành vi bằng một phép tính hoặc một số điều kiện dễ đọc không?
4. Mã trực tiếp có giải quyết quy tắc, thay vì chỉ trả về hằng số cho dữ liệu test không?
5. Có đang thêm abstraction hoặc cấu hình chưa có nhu cầu thực tế không?
6. Test đã chạy Red vì đúng hành vi còn thiếu chưa?
7. Những ca tiếp theo nào cần xác nhận ranh giới và nhánh còn lại?
8. Khi yêu cầu mở rộng, dấu hiệu nào cho thấy cần tách trách nhiệm hoặc refactor?

Nếu quy tắc đã rõ và cách giải đơn giản, hãy triển khai trực tiếp bằng mã dễ đọc để đạt Green. Chạy lại test, sau đó bổ sung từng ca tiếp theo và refactor khi có lý do cụ thể. Cách làm này giữ vòng phản hồi ngắn, tránh thiết kế thừa và giúp cấu trúc phần mềm phát triển theo hành vi thực tế mà TDD đang xác minh.

