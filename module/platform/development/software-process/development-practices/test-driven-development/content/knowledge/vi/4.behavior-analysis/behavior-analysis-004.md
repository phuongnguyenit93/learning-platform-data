# Phân loại trường hợp bình thường, trường hợp biên và đầu vào không hợp lệ

Trong chương **Phân tích hành vi** của module **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT**, việc chọn dữ liệu kiểm thử bắt đầu từ cách hệ thống được kỳ vọng phản hồi với từng loại đầu vào. Khi thực hành Test-Driven Development (TDD), phân loại trường hợp bình thường, trường hợp biên và đầu vào không hợp lệ giúp biến yêu cầu thành các ví dụ rõ ràng để viết test trước khi triển khai mã.

Ba nhóm này giúp người phát triển nhìn thấy những vùng hành vi khác nhau. Trường hợp bình thường xác nhận luồng phổ biến, trường hợp biên kiểm tra các điểm chuyển tiếp của quy tắc, còn đầu vào không hợp lệ xác nhận hệ thống từ chối dữ liệu nằm ngoài hợp đồng. Một trường hợp biên có thể hợp lệ hoặc không hợp lệ tùy vị trí của nó so với giới hạn được quy định.

## Hiểu ba nhóm trường hợp kiểm thử

### Trường hợp bình thường

Trường hợp bình thường (normal case) sử dụng dữ liệu hợp lệ, đại diện cho cách tính năng thường được sử dụng. Mục tiêu là xác nhận luồng chính hoạt động đúng trong điều kiện thông thường.

Ví dụ, một chức năng đặt chỗ cho phép đặt từ 1 đến 10 chỗ trong một yêu cầu. Số lượng 4 là một trường hợp bình thường: nó nằm bên trong khoảng cho phép, không nằm sát giới hạn và thể hiện một yêu cầu thường gặp.

Một trường hợp bình thường nên có:

- Dữ liệu đầu vào hợp lệ và dễ hiểu.
- Kết quả mong đợi được xác định từ quy tắc nghiệp vụ.
- Một hành động hoặc kết quả quan sát được, chẳng hạn tạo đặt chỗ thành công hoặc trả về tổng tiền chính xác.

Không nên chỉ kiểm tra một luồng bình thường rồi kết luận chức năng đã được kiểm tra đầy đủ. Luồng chính có thể đúng trong khi điều kiện giới hạn hoặc dữ liệu bất thường vẫn gây lỗi.

### Trường hợp biên

Trường hợp biên (edge case) tập trung vào những điểm gần giới hạn, điểm chuyển tiếp hoặc điều kiện đặc biệt trong miền dữ liệu. Lỗi thường xuất hiện ở đây vì phép so sánh sai, xử lý giá trị rỗng, tràn số hoặc giả định không đúng về giới hạn.

Với quy tắc đặt từ 1 đến 10 chỗ, hai giá trị 1 và 10 là biên hợp lệ. Các giá trị ngay bên ngoài là 0 và 11 giúp xác nhận giới hạn được áp dụng chính xác. Cần kiểm tra cả hai phía của ranh giới vì điều kiện nhỏ hơn, nhỏ hơn hoặc bằng, lớn hơn và lớn hơn hoặc bằng có thể tạo ra hành vi khác nhau.

Trường hợp biên không đồng nghĩa với dữ liệu sai. Giá trị nhỏ nhất và lớn nhất vẫn hợp lệ nếu quy tắc quy định giới hạn bao gồm hai đầu mút. Ngược lại, giá trị nằm ngay ngoài khoảng hợp lệ là đầu vào không hợp lệ, đồng thời cũng là trường hợp sát biên đáng kiểm tra.

### Đầu vào không hợp lệ

Đầu vào không hợp lệ (invalid input) vi phạm hợp đồng hoặc điều kiện dữ liệu mà hệ thống yêu cầu. Tùy thiết kế, hệ thống có thể từ chối bằng ngoại lệ, trả về lỗi xác thực hoặc cung cấp một kết quả lỗi có cấu trúc.

Trong ví dụ đặt chỗ, các đầu vào không hợp lệ gồm:

- Số lượng bằng 0 hoặc số âm.
- Số lượng lớn hơn 10.
- Giá trị không được cung cấp, chẳng hạn null.
- Nếu giao diện nhận dữ liệu dạng chuỗi, giá trị rỗng hoặc chuỗi không thể chuyển thành số.

Cần xác định rõ phản hồi mong đợi cho từng loại lỗi. Ví dụ, nếu hợp đồng yêu cầu ném IllegalArgumentException khi số lượng không hợp lệ, kiểm thử nên xác nhận đúng loại ngoại lệ. Nếu hợp đồng yêu cầu trả về lỗi xác thực, kiểm thử nên kiểm tra mã lỗi hoặc nội dung kết quả theo hợp đồng đó.

Một đầu vào không hợp lệ không nhất thiết là dữ liệu người dùng cố tình nhập sai. Nó cũng có thể xuất hiện do lỗi tích hợp, dữ liệu cũ, yêu cầu thiếu trường hoặc một thành phần gọi API không tuân thủ hợp đồng.

## Phân vùng tương đương để chọn dữ liệu

Phân vùng tương đương (equivalence partitioning) chia miền đầu vào thành các nhóm mà các giá trị trong cùng nhóm được kỳ vọng có hành vi tương tự. Thay vì thử mọi giá trị, ta chọn một hoặc một vài đại diện từ mỗi nhóm có ý nghĩa.

Với quy tắc số chỗ đặt trước từ 1 đến 10, có thể lập các phân vùng sau:

| Phân vùng | Ví dụ dữ liệu | Phân loại | Kết quả mong đợi |
|---|---:|---|---|
| Số lượng hợp lệ ở giữa khoảng | 4 | Bình thường | Chấp nhận |
| Số lượng tại giới hạn dưới | 1 | Biên hợp lệ | Chấp nhận |
| Số lượng tại giới hạn trên | 10 | Biên hợp lệ | Chấp nhận |
| Nhỏ hơn giới hạn dưới | 0, -2 | Biên không hợp lệ / không hợp lệ | Từ chối |
| Lớn hơn giới hạn trên | 11, 20 | Biên không hợp lệ / không hợp lệ | Từ chối |
| Không có giá trị | null | Không hợp lệ | Từ chối |

Bảng này không có nghĩa mọi giá trị trong một phân vùng luôn tương đương trong mọi hoàn cảnh. Nếu có quy tắc khác tác động đến kết quả, cần tách thêm phân vùng. Chẳng hạn, số lượng hợp lệ có thể được xử lý khác nhau tùy loại vé hoặc trạng thái tài khoản. Khi đó, dữ liệu cần phản ánh cả điều kiện bổ sung.

Phân vùng tương đương giúp giảm số lượng trường hợp phải chạy nhưng vẫn bao phủ các hành vi khác nhau. Nó cũng làm rõ những giả định cần xác nhận với người viết yêu cầu: khoảng cho phép có bao gồm hai đầu mút không, giá trị rỗng được xử lý thế nào, và lỗi được biểu diễn ra sao?

## Phân tích giá trị biên

Phân tích giá trị biên (boundary value analysis) tập trung vào các giá trị ngay tại hoặc gần điểm mà hành vi thay đổi. Với một khoảng số nguyên từ 1 đến 10, bộ dữ liệu thường dùng là:

- 0: ngay dưới giới hạn thấp nhất.
- 1: giới hạn thấp nhất.
- 2: ngay trên giới hạn thấp nhất.
- 9: ngay dưới giới hạn cao nhất.
- 10: giới hạn cao nhất.
- 11: ngay trên giới hạn cao nhất.

Các giá trị này giúp phát hiện lỗi lệch một đơn vị (off-by-one), chẳng hạn dùng điều kiện lớn hơn thay vì lớn hơn hoặc bằng. Nếu dữ liệu là số thực, ngày tháng, thời gian hoặc chuỗi có độ dài giới hạn, cần chọn giá trị phù hợp với kiểu dữ liệu và độ chính xác của quy tắc.

Một số điểm cần hỏi khi đọc yêu cầu:

- Giới hạn có bao gồm giá trị đầu mút hay không?
- Hệ thống xử lý giá trị rỗng, thiếu hoặc mặc định thế nào?
- Có đơn vị đo hoặc độ chính xác nào cần xét không?
- Giá trị vượt giới hạn bị từ chối, làm tròn hay giới hạn về mức tối đa?
- Có quy tắc khác làm thay đổi kết quả tại đúng điểm biên không?

Không nên tự suy đoán cách xử lý nếu yêu cầu chưa nêu. Hãy ghi câu hỏi vào danh sách cần làm rõ, vì mỗi cách hiểu có thể dẫn đến một hợp đồng khác nhau và một bộ kiểm thử khác nhau.

## Áp dụng vào TDD với JUnit 5

Giả sử yêu cầu nghiệp vụ là: một yêu cầu đặt chỗ phải có số lượng từ 1 đến 10, bao gồm cả hai giới hạn. Đầu vào null hoặc nằm ngoài khoảng phải bị từ chối bằng IllegalArgumentException. Hàm xác thực trả lại số lượng khi hợp lệ.

Trước tiên, lập danh sách kiểm thử:

| Hành vi | Dữ liệu | Kết quả mong đợi |
|---|---:|---|
| Chấp nhận số lượng bình thường | 4 | Trả về 4 |
| Chấp nhận biên dưới | 1 | Trả về 1 |
| Chấp nhận biên trên | 10 | Trả về 10 |
| Từ chối dưới biên | 0 | Ném IllegalArgumentException |
| Từ chối trên biên | 11 | Ném IllegalArgumentException |
| Từ chối số âm | -1 | Ném IllegalArgumentException |
| Từ chối giá trị thiếu | null | Ném IllegalArgumentException |

### Viết kiểm thử trước

Dùng JUnit 5 để mô tả các hành vi:

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class SeatReservationValidatorTest {
    private final SeatReservationValidator validator =
        new SeatReservationValidator();

    @Test
    void acceptsTypicalQuantity() {
        assertEquals(4, validator.validateSeats(4));
    }

    @ParameterizedTest
    @ValueSource(ints = {1, 10})
    void acceptsBothInclusiveBoundaries(int seats) {
        assertEquals(seats, validator.validateSeats(seats));
    }

    @ParameterizedTest
    @ValueSource(ints = {0, 11, -1, 20})
    void rejectsQuantitiesOutsideAllowedRange(int seats) {
        assertThrows(
            IllegalArgumentException.class,
            () -> validator.validateSeats(seats)
        );
    }

    @Test
    void rejectsMissingQuantity() {
        assertThrows(
            IllegalArgumentException.class,
            () -> validator.validateSeats(null)
        );
    }
}
~~~

Ở bước Red, chạy kiểm thử và xác nhận chúng thất bại vì phương thức chưa được triển khai hoặc hành vi chưa đúng. Nếu kiểm thử không biên dịch hay không được bộ chạy phát hiện, đó là lỗi thiết lập cần sửa trước; chưa thể xem là bằng chứng cho hành vi mong đợi.

### Viết mã đủ để đạt Green

Một cách triển khai đơn giản đáp ứng hợp đồng đã mô tả:

~~~java
final class SeatReservationValidator {
    int validateSeats(Integer seats) {
        if (seats == null) {
            throw new IllegalArgumentException("seat quantity is required");
        }

        if (seats < 1 || seats > 10) {
            throw new IllegalArgumentException(
                "seat quantity must be between 1 and 10"
            );
        }

        return seats;
    }
}
~~~

Chạy lại các kiểm thử. Trường hợp bình thường, hai giới hạn hợp lệ và các đầu vào không hợp lệ đều phải có kết quả như mong đợi. Sau khi đạt Green, có thể tái cấu trúc tên biến, thông báo lỗi hoặc tách hằng số nếu điều đó làm mã rõ ràng hơn. Chạy lại bộ kiểm thử sau mỗi thay đổi cấu trúc để xác nhận hành vi không đổi.

Ví dụ này thể hiện một điểm quan trọng: chọn dữ liệu kiểm thử theo phân vùng và biên giúp ta kiểm tra được cả điều kiện chấp nhận lẫn điều kiện từ chối. Nếu chỉ thử số lượng 4, một cài đặt sai như chấp nhận mọi số dương vẫn có thể vượt qua kiểm thử.

## Kiểm tra nhiều điều kiện cùng lúc

Trong hệ thống thực tế, một hành vi có thể phụ thuộc vào nhiều đầu vào. Chẳng hạn, số chỗ đặt, loại vé và trạng thái tài khoản cùng ảnh hưởng đến khả năng đặt chỗ. Khi đó, cần xác định từng điều kiện và kết hợp những giá trị có thể làm thay đổi kết quả.

Bảng quyết định (decision table) hữu ích khi nhiều điều kiện tương tác. Ví dụ, một chức năng chỉ cho phép đặt chỗ khi số lượng hợp lệ và tài khoản đang hoạt động:

| Số lượng hợp lệ | Tài khoản hoạt động | Kết quả |
|---|---|---|
| Có | Có | Cho phép đặt |
| Có | Không | Từ chối |
| Không | Có | Từ chối |
| Không | Không | Từ chối |

Bảng giúp tránh bỏ sót tổ hợp quan trọng và làm rõ thứ tự hoặc mức ưu tiên của quy tắc. Nếu có quá nhiều điều kiện, có thể chọn các tổ hợp đại diện hoặc dùng kỹ thuật pairwise để giảm số trường hợp, nhưng phải bảo đảm vẫn kiểm tra các tổ hợp có rủi ro cao theo yêu cầu nghiệp vụ.

Không nên nhân tất cả giá trị của mọi đầu vào thành một bộ dữ liệu khổng lồ. Trước hết, xác định điều kiện nào độc lập, điều kiện nào ảnh hưởng lẫn nhau, rồi chọn tổ hợp có thể phân biệt hành vi đúng và sai.

## Những lỗi thường gặp khi phân loại dữ liệu

- **Chỉ kiểm thử dữ liệu bình thường:** luồng phổ biến thành công nhưng lỗi có thể nằm ở giới hạn hoặc dữ liệu rỗng.
- **Nhầm biên hợp lệ với dữ liệu sai:** nếu giới hạn bao gồm hai đầu mút, giá trị đúng tại giới hạn phải được chấp nhận.
- **Chỉ thử một phía của ranh giới:** kiểm tra giới hạn dưới mà quên giới hạn trên có thể bỏ sót điều kiện sai.
- **Dùng quá nhiều giá trị tương tự:** nhiều ví dụ trong cùng một phân vùng không bổ sung nhiều thông tin nếu chúng có cùng hành vi và không có lý do rủi ro cụ thể.
- **Không định nghĩa phản hồi cho đầu vào sai:** kiểm thử không rõ cần ngoại lệ, lỗi xác thực hay giá trị trả về nào.
- **Kiểm tra chi tiết triển khai thay vì hành vi:** kiểm thử nên xác nhận hợp đồng quan sát được để vẫn hữu ích khi cấu trúc mã thay đổi.

Khi một kiểm thử thất bại, hãy xác định dữ liệu thuộc phân vùng nào và điều kiện biên nào đang được kiểm tra. Đối chiếu kết quả thực tế với yêu cầu trước khi sửa assertion. Nếu yêu cầu còn mơ hồ, cần làm rõ quy tắc thay vì điều chỉnh kiểm thử để phù hợp với hành vi hiện tại.

## Danh sách rà soát trước khi hoàn tất

Trước khi xem một hành vi đã được kiểm tra, hãy rà soát:

- Đã có ít nhất một trường hợp bình thường đại diện cho luồng chính.
- Đã xác định các giới hạn và kiểm tra cả hai đầu mút khi có khoảng giá trị.
- Đã kiểm tra các giá trị ngay bên ngoài giới hạn.
- Đã xem xét null, thiếu dữ liệu, định dạng sai hoặc trạng thái không hợp lệ nếu kiểu đầu vào cho phép.
- Đã xác định phản hồi cụ thể cho từng loại đầu vào không hợp lệ.
- Đã kiểm tra tổ hợp điều kiện khi nhiều đầu vào tương tác.
- Các kiểm thử có tên mô tả hành vi, độc lập và có thể chạy lặp lại.
- Bộ kiểm thử đã chạy thành công sau khi triển khai và sau khi tái cấu trúc.

Phân loại trường hợp bình thường, trường hợp biên và đầu vào không hợp lệ giúp xây dựng danh sách kiểm thử có chủ đích. Khi kết hợp phân vùng tương đương với phân tích giá trị biên, người phát triển có thể chọn ít ví dụ hơn nhưng vẫn kiểm tra được các điểm dễ phát sinh lỗi. Trong TDD, mỗi ví dụ trở thành một bước Red–Green–Refactor nhỏ, giúp yêu cầu rõ ràng hơn và giữ hành vi của hệ thống ổn định khi mã tiếp tục thay đổi.
