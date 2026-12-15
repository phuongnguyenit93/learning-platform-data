# Chọn ca đầu tiên đủ nhỏ để mở đường cho thiết kế

Trong Test-Driven Development (TDD), sau khi hiểu yêu cầu và liệt kê các hành vi cần kiểm tra, lập trình viên phải chọn một ca để bắt đầu chu trình Red–Green–Refactor. Ca đầu tiên có ảnh hưởng lớn vì nó tạo ví dụ cụ thể đầu tiên cho hợp đồng của hệ thống, gợi ý giao diện công khai và giúp nhóm nhận phản hồi trước khi đầu tư vào thiết kế.

Một ca khởi đầu tốt cần có ý nghĩa với người dùng hoặc nghiệp vụ, nhưng đủ nhỏ để có thể mô tả, thực thi và làm cho thành công trong một vòng ngắn. Mục tiêu là chọn một hành vi có thể quan sát, chuẩn bị được trạng thái ban đầu đơn giản và có kết quả mong đợi rõ ràng. Từ ví dụ nhỏ đó, thiết kế được mở rộng bằng các ca tiếp theo.

## 1. Ca đầu tiên có vai trò gì trong TDD?

Một danh sách kiểm thử (test list) tập hợp các hành vi, quy tắc và tình huống mà nhóm muốn xác minh. Danh sách này có thể được tạo từ yêu cầu, ví dụ nghiệp vụ, trường hợp biên và rủi ro đã nhận diện. Nó giúp nhóm không quên phạm vi cần kiểm tra, nhưng không có nghĩa mọi ca phải được viết ngay từ đầu.

Khi chọn ca đầu tiên, hãy tìm một ví dụ đáp ứng ba mục tiêu:

- **Thể hiện giá trị:** kiểm tra một hành vi thực sự thuộc về yêu cầu, thay vì một chi tiết kỹ thuật không mang ý nghĩa với bên sử dụng.
- **Giữ phạm vi nhỏ:** chỉ cần một trạng thái ban đầu, một hành động chính và một kết quả quan sát được.
- **Mở ra thiết kế hữu ích:** buộc mã sản xuất cung cấp một giao diện công khai hợp lý, từ đó có thể bổ sung các hành vi liên quan.

Ca đầu tiên là điểm bắt đầu để học về thiết kế. Nó không cần chứng minh toàn bộ tính năng, bao phủ mọi trường hợp biên hay quyết định sẵn cấu trúc lớp cuối cùng. Các ca tiếp theo sẽ làm rõ những quy tắc còn lại và giúp thiết kế phát triển theo nhu cầu thực tế.

## 2. Tiêu chí chọn ca đầu tiên

Có thể đánh giá các ứng viên trong test list theo những tiêu chí sau:

| Tiêu chí | Câu hỏi cần đặt ra | Dấu hiệu của một ca phù hợp |
|---|---|---|
| Giá trị nghiệp vụ | Ca này chứng minh hành vi nào mà người dùng hoặc hệ thống cần? | Có kết quả liên quan trực tiếp đến yêu cầu |
| Phạm vi | Có thể mô tả ca bằng một hành động chính không? | Không kéo theo nhiều quy trình độc lập |
| Đầu vào | Có thể chuẩn bị trạng thái ban đầu đơn giản không? | Không cần nhiều tài khoản, dịch vụ hoặc dữ liệu phức tạp |
| Kết quả | Kết quả mong đợi có thể xác định rõ không? | Có giá trị trả về hoặc trạng thái quan sát được |
| Phản hồi | Test có chạy nhanh và ổn định không? | Không phụ thuộc mạng, thời gian thực hoặc môi trường dùng chung |
| Giá trị thiết kế | Test có giúp xác định giao diện công khai cần thiết không? | Buộc mã cung cấp đúng thao tác mà bên gọi cần |

Không nhất thiết mọi tiêu chí đều phải đạt ở mức tuyệt đối. Nếu một yêu cầu quan trọng phụ thuộc vào cơ sở dữ liệu hoặc dịch vụ bên ngoài, có thể dùng fake hoặc stub để giữ ca đầu tiên đơn giản. Khi cần xác minh giao dịch hay tích hợp thật, nhóm sẽ bổ sung ca ở tầng kiểm thử phù hợp.

### Chọn hành vi nhỏ nhất có ý nghĩa

“Nhỏ nhất” không có nghĩa là kiểm tra một getter hoặc một phương thức chỉ trả về hằng số. Ca đầu tiên vẫn cần mô tả một hành vi có ý nghĩa trong miền nghiệp vụ. Ví dụ, kiểm tra tổng tiền của giỏ hàng có đúng với giá của một mặt hàng là nhỏ, nhưng vẫn thể hiện một kết quả mà người dùng quan tâm.

Một ca quá nhỏ có thể chỉ xác minh cấu trúc nội bộ như một biến được khởi tạo hoặc một phương thức riêng tư được gọi. Những kiểm tra đó thường không bảo vệ được hành vi công khai. Hãy ưu tiên câu hỏi “bên gọi nhận được kết quả gì?” thay vì “lớp đang dùng trường nào?”.

### Bắt đầu từ đường đi đơn giản, trừ khi rủi ro yêu cầu khác

Đối với nhiều tính năng, đường đi thành công đơn giản là lựa chọn tốt vì nó giúp thiết lập luồng sử dụng chính. Tuy nhiên, đây không phải quy tắc bắt buộc. Nếu rủi ro lớn nhất nằm ở quyền truy cập, dữ liệu không hợp lệ, tính lặp an toàn hoặc một ranh giới quan trọng, ca đầu tiên có thể là ca từ chối nhỏ nhất đủ để làm rõ hợp đồng đó.

Điều quan trọng là ca được chọn phải trả lời một câu hỏi có giá trị và có thể triển khai trong một vòng TDD ngắn.

## 3. Ví dụ: chọn ca đầu tiên cho tổng tiền giỏ hàng

Giả sử yêu cầu ban đầu là: “Giỏ hàng phải tính được tổng giá của các mặt hàng đã thêm.” Từ yêu cầu này, nhóm có thể tạo một test list ban đầu:

| Mã | Ca kiểm thử | Ý nghĩa |
|---|---|---|
| T1 | Giỏ hàng có một mặt hàng, tổng tiền bằng giá mặt hàng | Xác nhận hành vi cốt lõi |
| T2 | Giỏ hàng có hai mặt hàng, tổng tiền bằng tổng hai giá | Xác nhận phép cộng nhiều mặt hàng |
| T3 | Giỏ hàng rỗng, tổng tiền bằng 0 | Xác định giá trị của trạng thái rỗng |
| T4 | Giá mặt hàng bằng 0 | Làm rõ cách xử lý mặt hàng miễn phí |
| T5 | Giá âm | Làm rõ quy tắc từ chối dữ liệu không hợp lệ |
| T6 | Có giảm giá hoặc thuế | Mở rộng quy tắc tính tiền theo nghiệp vụ |

T1 là ứng viên phù hợp để bắt đầu trong ví dụ này: chỉ có một mặt hàng, không cần dịch vụ bên ngoài và kết quả có thể xác định trực tiếp. Nó tạo ra một hợp đồng công khai tối thiểu: thêm giá của một mặt hàng vào giỏ và đọc tổng tiền.

T3 cũng có thể là ca đầu tiên nếu yêu cầu sản phẩm đặc biệt nhấn mạnh trạng thái giỏ hàng rỗng. Tuy nhiên, nếu chưa có lý do như vậy, T1 thể hiện hành vi cốt lõi rõ hơn và tạo động lực để thiết kế thao tác thêm mặt hàng.

Không chọn T6 làm ca đầu tiên vì giảm giá và thuế kéo theo nhiều quy tắc cần thống nhất như thứ tự áp dụng, ngưỡng, cách làm tròn và loại thuế. Những quy tắc này nên được thêm từng bước sau khi tổng tiền cơ bản đã có hợp đồng rõ ràng.

## 4. Viết ca đầu tiên bằng JUnit

Ví dụ dưới đây sử dụng JUnit Jupiter và BigDecimal để biểu diễn tiền. Với tiền tệ, không nên dùng kiểu double cho phép tính chính xác vì số dấu phẩy động có thể tạo sai số biểu diễn.

Tạo tệp CartTest.java trong thư mục kiểm thử:

~~~java
package com.example;

import org.junit.jupiter.api.Test;

import java.math.BigDecimal;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CartTest {

    @Test
    void totalOfOneItemEqualsItsPrice() {
        // Arrange: chuẩn bị giỏ hàng
        Cart cart = new Cart();
        BigDecimal itemPrice = new BigDecimal("120000");

        // Act: thêm một mặt hàng
        cart.addItemPrice(itemPrice);

        // Assert: kiểm tra tổng tiền
        assertEquals(new BigDecimal("120000"), cart.total());
    }
}
~~~

Test chỉ thể hiện một hành vi: sau khi thêm một mặt hàng có giá 120.000, tổng tiền của giỏ phải là 120.000. Nó không giả định giỏ phải lưu mặt hàng bằng danh sách, bản đồ hay cơ sở dữ liệu. Cách lưu trữ là quyết định triển khai có thể thay đổi sau này.

Trước khi viết mã sản xuất, có thể tạo phần khung để test biên dịch và chạy được:

~~~java
package com.example;

import java.math.BigDecimal;

public final class Cart {

    public void addItemPrice(BigDecimal price) {
        // Chưa cập nhật tổng tiền
    }

    public BigDecimal total() {
        return BigDecimal.ZERO;
    }
}
~~~

Chạy test bằng lệnh wrapper của dự án. JUnit cần phát hiện và thực thi test, sau đó báo thất bại vì tổng tiền thực tế bằng 0 thay vì 120.000. Đây là trạng thái Red có ý nghĩa: test đã chạy được và chỉ ra hành vi còn thiếu. Nếu test không được phát hiện hoặc build thất bại vì thiếu JDK/JUnit, đó là vấn đề cấu hình môi trường cần xử lý trước.

## 5. Viết mã tối thiểu để chuyển sang Green

Bổ sung cách triển khai nhỏ nhất đáp ứng hợp đồng:

~~~java
package com.example;

import java.math.BigDecimal;

public final class Cart {

    private BigDecimal total = BigDecimal.ZERO;

    public void addItemPrice(BigDecimal price) {
        total = total.add(price);
    }

    public BigDecimal total() {
        return total;
    }
}
~~~

Chạy lại test. Khi kết quả bằng 120.000 và test chuyển sang Green, ca đầu tiên đã hoàn thành. Cách triển khai hiện tại chỉ giữ tổng tiền tích lũy. Test không yêu cầu một cấu trúc dữ liệu cụ thể nên nhóm có thể thay đổi cách tổ chức bên trong khi xuất hiện nhu cầu mới.

Đây là điểm quan trọng của TDD: test mô tả hành vi mong đợi, còn mã sản xuất được bổ sung vừa đủ để đáp ứng hành vi đó. Không nên xây sẵn lớp sản phẩm, kho hàng, cơ sở dữ liệu hay hệ thống thanh toán nếu ca hiện tại chưa cần đến chúng.

## 6. Dùng ca tiếp theo để mở rộng thiết kế

Sau khi T1 chuyển sang Green, quay lại test list và chọn hành vi tiếp theo có giá trị. T2 là bước mở rộng tự nhiên vì nó xác nhận tổng tiền cộng dồn nhiều mặt hàng:

~~~java
@Test
void totalOfTwoItemsEqualsSumOfTheirPrices() {
    Cart cart = new Cart();

    cart.addItemPrice(new BigDecimal("120000"));
    cart.addItemPrice(new BigDecimal("80000"));

    assertEquals(new BigDecimal("200000"), cart.total());
}
~~~

Với cách triển khai tích lũy hiện tại, test mới có thể chuyển sang Green mà không cần thêm cấu trúc. Điều này cho thấy thiết kế hiện tại đủ dùng cho hành vi đã biết. Khi có ca mới buộc phải thay đổi thiết kế, hãy để test dẫn dắt thay đổi đó.

Tiếp theo có thể chọn T3 để xác nhận giỏ hàng mới có tổng tiền bằng 0:

~~~java
@Test
void emptyCartHasZeroTotal() {
    Cart cart = new Cart();

    assertEquals(BigDecimal.ZERO, cart.total());
}
~~~

T4 và T5 cần được viết sau khi nhóm thống nhất chính sách giá. Ví dụ, giá bằng 0 có được chấp nhận cho mặt hàng miễn phí không? Giá âm phải bị từ chối bằng ngoại lệ hay trả về lỗi xác thực? Không nên tự đưa ra quy tắc nghiệp vụ khi chưa có yêu cầu. Khi quy tắc được xác nhận, viết test cho kết quả và trạng thái sau thao tác bị từ chối.

Nếu tính năng sau đó cần số lượng, có thể thêm ca “một mặt hàng với số lượng hai thì tổng tiền bằng hai lần đơn giá”. Ca này có thể dẫn tới API nhận cả đơn giá và số lượng, hoặc một đối tượng dòng hàng. Thiết kế chỉ cần mở rộng khi hành vi mới tạo ra nhu cầu đó.

## 7. Thứ tự chọn các ca tiếp theo

Không phải cứ chọn ca đơn giản nhất còn lại là luôn đúng. Hãy cân nhắc giá trị nghiệp vụ, rủi ro và khả năng làm rõ thiết kế. Một cách sắp xếp hữu ích là:

1. **Luồng cốt lõi:** xác nhận hành vi chính với dữ liệu đơn giản.
2. **Trường hợp gần kề:** nhiều phần tử, số lượng khác một, trạng thái rỗng.
3. **Ranh giới:** giá trị bằng, ngay dưới hoặc ngay trên ngưỡng.
4. **Đầu vào không hợp lệ:** dữ liệu thiếu, sai định dạng hoặc vi phạm quy tắc.
5. **Nhánh lỗi và phụ thuộc:** dịch vụ từ chối, timeout, lỗi lưu trữ hoặc xung đột.
6. **Quy tắc mở rộng:** giảm giá, thuế, giới hạn, phân quyền hoặc các trạng thái phức tạp.

Thứ tự này là gợi ý, không phải trình tự cố định. Nếu một rủi ro có thể làm thay đổi cấu trúc cốt lõi hoặc gây hậu quả nghiêm trọng, hãy đưa ca kiểm tra rủi ro đó lên sớm. Chẳng hạn, với thao tác thanh toán, kiểm tra không thu tiền hai lần khi yêu cầu được gửi lại có thể cần ưu tiên trước một số quy tắc hiển thị.

Với phụ thuộc bên ngoài, bắt đầu bằng một test đơn vị sử dụng stub hoặc fake để làm rõ hành vi của lớp nghiệp vụ. Sau đó bổ sung kiểm thử tích hợp để xác nhận cách hệ thống kết nối với phụ thuộc thật. Không nên buộc ca đầu tiên phải khởi động toàn bộ hệ thống nếu mục tiêu là xác định hợp đồng nhỏ của một thành phần.

## 8. Dấu hiệu một ca đầu tiên quá lớn hoặc quá nhỏ

| Dấu hiệu | Vấn đề có thể gặp | Cách điều chỉnh |
|---|---|---|
| Cần đăng nhập, gọi mạng, ghi cơ sở dữ liệu và gửi email trong cùng test | Quá nhiều hành vi và phụ thuộc | Chọn một hành vi nghiệp vụ và thay phụ thuộc bằng fake/stub |
| Test chỉ xác minh getter trả về giá trị mặc định | Chưa thể hiện giá trị nghiệp vụ | Chọn một thao tác công khai tạo ra kết quả có ý nghĩa |
| Expected result còn mơ hồ | Chưa thống nhất quy tắc | Làm rõ ví dụ và điều kiện trước khi viết test |
| Test phụ thuộc vào thứ tự gọi phương thức riêng tư | Bám vào chi tiết triển khai | Kiểm tra kết quả quan sát qua giao diện công khai |
| Test cần nhiều dữ liệu không liên quan | Phạm vi chưa được cô lập | Giữ lại trạng thái tối thiểu cần cho hành vi |
| Test đỏ do môi trường không chạy được | Chưa có phản hồi về hành vi | Sửa cấu hình JDK, JUnit hoặc build tool trước khi đánh giá Red |

Một ca có nhiều assertion vẫn có thể phù hợp nếu chúng cùng xác minh một kết quả nhất quán. Ví dụ, khi thêm một mặt hàng vào giỏ, kiểm tra tổng tiền và số lượng mặt hàng có thể là hai phần của cùng một hợp đồng. Ngược lại, một test chứa nhiều hành động độc lập và nhiều kết quả không liên quan thường nên được tách thành các ca riêng.

## 9. Những sai lầm khi chọn ca đầu tiên

**Chọn test dễ viết nhất nhưng không có giá trị.** Một getter hoặc constructor mặc định có thể rất dễ kiểm tra nhưng không nhất thiết giúp hiểu hành vi chính. Hãy chọn ví dụ nhỏ nhưng đại diện cho nhu cầu thực.

**Bắt đầu bằng toàn bộ luồng người dùng.** Một kịch bản từ đăng nhập đến thanh toán và gửi thông báo có thể cần nhiều hệ thống, khiến phản hồi chậm và khó biết phần nào gây lỗi. Hãy bắt đầu từ một hành vi cốt lõi ở ranh giới thành phần phù hợp.

**Cố gắng dự đoán thiết kế cuối cùng.** Đưa quá nhiều interface, factory, repository hoặc abstraction vào trước khi có test cần đến chúng làm tăng độ phức tạp. Hãy để ca tiếp theo cho thấy thiết kế cần mở rộng ở đâu.

**Chỉ chọn đường đi thành công dù rủi ro nằm ở nhánh lỗi.** Nếu quy tắc quan trọng nhất là không cho phép truy cập trái phép hoặc không thu tiền hai lần, một ca từ chối nhỏ có thể là điểm bắt đầu hợp lý hơn.

**Viết quá nhiều test trước khi quan sát phản hồi.** Test list có thể rộng, nhưng hãy thực hiện từng ca hoặc một nhóm rất nhỏ, chạy test, triển khai tối thiểu rồi refactor trước khi tiếp tục. Điều này giữ vòng phản hồi ngắn và giúp nhận ra khi một giả định thiết kế không còn đúng.

**Đánh đồng Red với mọi lỗi khi chạy test.** Một test đỏ có ý nghĩa khi nó được phát hiện và thất bại vì assertion hoặc hành vi chưa có như dự kiến. Lỗi tải dependency, sai JDK hoặc test không được phát hiện không phải bằng chứng hành vi chưa đúng.

## 10. Checklist chọn ca đầu tiên

Trước khi bắt đầu Red–Green–Refactor, hãy tự kiểm tra:

1. Ca này có mô tả một hành vi thuộc yêu cầu thực tế không?
2. Trạng thái ban đầu và dữ liệu đầu vào có đủ đơn giản không?
3. Hành động chính có thể gọi qua một giao diện công khai rõ ràng không?
4. Kết quả mong đợi có cụ thể và có thể kiểm tra bằng JUnit không?
5. Test có thể chạy nhanh, ổn định và độc lập với môi trường dùng chung không?
6. Ca này có giúp nhóm hiểu thêm về trách nhiệm hoặc API của thành phần không?
7. Nếu đây không phải đường đi thành công, rủi ro nào khiến nó cần được ưu tiên trước?

Nếu câu trả lời cho các câu hỏi này rõ ràng, hãy viết test trước, chạy để quan sát Red, triển khai phần mã tối thiểu để đạt Green rồi refactor. Sau mỗi vòng, xem lại test list và chọn ca kế tiếp dựa trên giá trị, rủi ro và thông tin thiết kế vừa thu được. Cách chọn từng bước như vậy giúp TDD phát triển thiết kế từ những hành vi thực sự cần có, đồng thời giữ phản hồi đủ nhanh để thay đổi mã an toàn.

