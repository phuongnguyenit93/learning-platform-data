# Làm rõ tiền điều kiện, hành động và hậu điều kiện

Trong Test-Driven Development (TDD), một kiểm thử tốt bắt đầu từ mô tả rõ hành vi cần có. Trước khi viết assertion, lập trình viên cần hiểu trạng thái ban đầu nào được phép, thao tác nào sẽ diễn ra và điều gì phải đúng sau thao tác. Ba thành phần đó lần lượt là **tiền điều kiện (precondition)**, **hành động (action)** và **hậu điều kiện (postcondition)**.

Phân tích ba thành phần này giúp chuyển yêu cầu nghiệp vụ thành hợp đồng có thể kiểm tra. Nó cũng làm rõ trường hợp thành công, trường hợp bị từ chối, các tác động phụ và những bất biến phải luôn được giữ. Đây là nền tảng để viết test JUnit có ý nghĩa, kiểm tra trường hợp biên và thay đổi thiết kế an toàn theo chu trình Red–Green–Refactor.

## 1. Ba thành phần của một hành vi

### Tiền điều kiện (Precondition)

Tiền điều kiện mô tả những điều phải đúng **trước khi hành động bắt đầu** để hành động được thực hiện theo hợp đồng đã định nghĩa. Tiền điều kiện có thể liên quan đến đầu vào, trạng thái hiện tại, quyền truy cập hoặc sự tồn tại của tài nguyên.

Ví dụ:

- Giỏ hàng phải thuộc về người dùng đang đăng nhập.
- Số lượng yêu cầu phải là số nguyên dương.
- Kho hàng phải đang ở trạng thái cho phép nhận yêu cầu giữ chỗ.
- Tài khoản phải được xác thực trước khi thực hiện thao tác cần quyền sở hữu.

Tiền điều kiện thường thể hiện trách nhiệm của bên gọi. Nếu hợp đồng yêu cầu một điều kiện nhưng bên gọi không đáp ứng, hệ thống cần có cách xử lý đã được quy định, chẳng hạn từ chối yêu cầu hoặc phát sinh lỗi đầu vào.

Cần phân biệt tiền điều kiện của một thao tác với quy tắc nghiệp vụ mà hệ thống phải tự kiểm tra. Ví dụ, “số lượng phải lớn hơn 0” có thể là điều kiện đầu vào hợp lệ. Nhưng “kho phải còn đủ hàng” thường là một kết quả nghiệp vụ cần được xác định khi thao tác chạy: nếu thiếu hàng, hệ thống phải từ chối một cách an toàn. Không nên coi “luôn có đủ hàng” là tiền điều kiện rồi bỏ qua việc kiểm tra trường hợp hết hàng nếu đó là tình huống có thể xảy ra trong sử dụng bình thường.

### Hành động (Action)

Hành động là thao tác hoặc sự kiện làm thay đổi trạng thái hay tạo ra kết quả cần quan sát. Hành động nên được mô tả ở mức nghiệp vụ hoặc hợp đồng công khai, thay vì liệt kê từng bước triển khai nội bộ.

Ví dụ:

- Người dùng gửi yêu cầu giữ một số lượng sản phẩm.
- Dịch vụ xác nhận một khoản thanh toán.
- Hệ thống chuyển đơn hàng từ trạng thái PENDING sang CONFIRMED.
- Bộ lập lịch ghi nhận một công việc mới.

Một hành động thường có đầu vào và một kết quả. Kết quả có thể là thành công, bị từ chối theo quy tắc nghiệp vụ hoặc lỗi kỹ thuật. Phân biệt các kết quả này giúp kiểm thử mô tả đúng phản hồi mà bên gọi được phép dựa vào.

### Hậu điều kiện (Postcondition)

Hậu điều kiện mô tả những điều phải đúng **sau khi hành động kết thúc**. Hậu điều kiện có thể nói về:

- Giá trị trả về hoặc trạng thái thành công/thất bại.
- Trạng thái mới của đối tượng hoặc dữ liệu.
- Bản ghi được tạo, cập nhật hoặc xóa.
- Sự kiện được phát ra hoặc thông báo được ghi nhận.
- Những điều phải giữ nguyên khi hành động bị từ chối.

Ví dụ, nếu yêu cầu giữ hàng thành công, số lượng hàng khả dụng giảm đúng bằng số lượng đã giữ và một lượt giữ hàng được ghi nhận. Nếu yêu cầu bị từ chối vì không đủ hàng, số lượng khả dụng phải giữ nguyên và không được tạo lượt giữ hàng một phần.

Hậu điều kiện cần mô tả được bằng kết quả quan sát. Một câu như “hệ thống xử lý đúng” không đủ cụ thể để viết kiểm thử. Hãy chỉ ra giá trị nào thay đổi, giá trị nào giữ nguyên và kết quả nào được trả về.

## 2. Hợp đồng hành vi và bất biến

Có thể biểu diễn hợp đồng của một thao tác bằng ký hiệu:

\[
\{P\}\ A\ \{Q\}
\]

Trong đó:

- \(P\) là tiền điều kiện.
- \(A\) là hành động.
- \(Q\) là hậu điều kiện.

Cách biểu diễn này thường được gọi là bộ ba Hoare. Nó giúp đặt câu hỏi có hệ thống: nếu trạng thái ban đầu thỏa \(P\), sau khi thực hiện \(A\), hệ thống bảo đảm \(Q\) hay không?

Ví dụ, với thao tác giữ hàng:

\[
\{\text{available} \geq q \land q > 0\}
\ \text{reserve}(q)\
\{\text{available}' = \text{available} - q\}
\]

Dấu phẩy trên biến available biểu thị giá trị sau hành động. Công thức này chỉ mô tả nhánh thành công; nhánh bị từ chối cần có hợp đồng riêng để quy định kết quả và trạng thái được giữ nguyên.

Bên cạnh tiền điều kiện và hậu điều kiện, cần nhận diện **bất biến (invariant)**. Bất biến là điều phải đúng trước và sau mỗi thao tác hợp lệ, hoặc trong mọi trạng thái được hệ thống chấp nhận. Ví dụ:

- Số lượng hàng khả dụng không bao giờ âm.
- Số lượng trong một lượt giữ hàng luôn lớn hơn 0.
- Mỗi mã đơn hàng chỉ thuộc về một đơn hàng.
- Tổng tiền của các dòng hàng bằng tổng tiền được tính theo quy tắc đã thống nhất.

Bất biến giúp phát hiện lỗi không chỉ trong một kết quả riêng lẻ mà còn trong trạng thái tổng thể của hệ thống. Một thao tác có thể trả về kết quả đúng nhưng vẫn làm hỏng bất biến ở nơi khác; vì vậy, kiểm thử nên xác minh những bất biến quan trọng có thể quan sát.

## 3. Phân tích ví dụ: giữ hàng trong kho

Giả sử hệ thống có một mặt hàng với 8 đơn vị khả dụng. Người dùng yêu cầu giữ một số lượng sản phẩm để tạo đơn hàng.

Ta định nghĩa hành vi công khai của thao tác reserve(quantity) như sau:

- Số lượng yêu cầu phải là số nguyên dương.
- Nếu kho còn đủ số lượng, thao tác thành công, giảm lượng hàng khả dụng và ghi nhận lượt giữ hàng.
- Nếu kho không còn đủ hàng, thao tác bị từ chối, lượng hàng khả dụng không đổi và không ghi nhận lượt giữ hàng.
- Nếu số lượng bằng đúng lượng hàng khả dụng, thao tác vẫn thành công và lượng hàng còn lại bằng 0.

Trong ví dụ đơn giản này, đối tượng Stock lưu số lượng khả dụng và danh sách các lượt giữ hàng. Đây là mô hình trong bộ nhớ để minh họa hợp đồng; một hệ thống thực tế có thể lưu dữ liệu qua repository và cơ sở dữ liệu.

### Xác định tiền điều kiện, hành động và hậu điều kiện

| Thành phần | Mô tả trong ví dụ |
|---|---|
| Trạng thái ban đầu | Có 8 đơn vị hàng khả dụng; số lượng không âm |
| Điều kiện đầu vào | Số lượng yêu cầu lớn hơn 0 |
| Hành động | Gọi reserve(quantity) |
| Hậu điều kiện khi thành công | Trả về thành công; hàng khả dụng giảm đúng số lượng yêu cầu; lượt giữ hàng được ghi nhận |
| Hậu điều kiện khi thiếu hàng | Trả về bị từ chối; hàng khả dụng giữ nguyên; không có lượt giữ hàng mới |
| Bất biến | Hàng khả dụng không âm; số lượng của mỗi lượt giữ hàng là số dương |

Trong thiết kế này, “kho còn đủ hàng” là điều kiện để nhánh thành công xảy ra, nhưng không phải giả định mà bên gọi được phép áp đặt lên mọi lần gọi. Thiếu hàng là tình huống nghiệp vụ cần được xử lý và kiểm thử. Ngược lại, số lượng bằng 0 hoặc âm là đầu vào không hợp lệ; ví dụ này quy định thao tác phát sinh IllegalArgumentException và không thay đổi trạng thái.

### Lập bảng tình huống trước khi viết test

| Trạng thái ban đầu | Đầu vào | Kết quả mong đợi | Trạng thái sau hành động |
|---|---:|---|---|
| Còn 8 đơn vị | 3 | Thành công | Còn 5; ghi nhận lượt giữ 3 |
| Còn 8 đơn vị | 8 | Thành công | Còn 0; ghi nhận lượt giữ 8 |
| Còn 8 đơn vị | 9 | Bị từ chối | Vẫn còn 8; không ghi nhận lượt giữ |
| Còn 8 đơn vị | 0 | Đầu vào không hợp lệ | Vẫn còn 8; không ghi nhận lượt giữ |
| Còn 8 đơn vị | -2 | Đầu vào không hợp lệ | Vẫn còn 8; không ghi nhận lượt giữ |

Bảng tình huống làm rõ các điểm dễ bị bỏ sót: giá trị đúng bằng lượng hàng còn lại có hợp lệ không, trường hợp thiếu hàng có gây thay đổi một phần không, và đầu vào không hợp lệ có làm phát sinh tác động phụ hay không.

## 4. Chuyển hợp đồng thành kiểm thử JUnit

Một cách tổ chức kiểm thử phổ biến là **Arrange–Act–Assert**:

1. **Arrange:** chuẩn bị trạng thái ban đầu và phụ thuộc.
2. **Act:** thực hiện hành động cần kiểm tra.
3. **Assert:** xác minh kết quả và trạng thái sau hành động.

Cách tổ chức này tương ứng tự nhiên với phân tích hành vi: Arrange xác lập tiền điều kiện, Act thực hiện hành động, Assert kiểm tra hậu điều kiện và bất biến.

Ví dụ, tạo tệp StockTest.java trong thư mục kiểm thử. Các test dưới đây có thể được viết trước phần triển khai của lớp Stock:

~~~java
package com.example;

import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class StockTest {

    @Test
    void reserveReducesAvailableAndRecordsReservation() {
        // Arrange: tiền điều kiện
        Stock stock = new Stock(8);

        // Act: hành động
        boolean accepted = stock.reserve(3);

        // Assert: hậu điều kiện
        assertAll(
            () -> assertTrue(accepted),
            () -> assertEquals(5, stock.available()),
            () -> assertEquals(List.of(3), stock.reservations())
        );
    }

    @Test
    void rejectsWhenQuantityExceedsAvailableWithoutChangingState() {
        Stock stock = new Stock(8);

        boolean accepted = stock.reserve(9);

        assertAll(
            () -> assertFalse(accepted),
            () -> assertEquals(8, stock.available()),
            () -> assertTrue(stock.reservations().isEmpty())
        );
    }

    @Test
    void allowsReservingAllRemainingUnits() {
        Stock stock = new Stock(8);

        boolean accepted = stock.reserve(8);

        assertAll(
            () -> assertTrue(accepted),
            () -> assertEquals(0, stock.available()),
            () -> assertEquals(List.of(8), stock.reservations())
        );
    }

    @Test
    void rejectsNonPositiveQuantityWithoutChangingState() {
        Stock stock = new Stock(8);

        assertThrows(
            IllegalArgumentException.class,
            () -> stock.reserve(0)
        );

        assertAll(
            () -> assertEquals(8, stock.available()),
            () -> assertTrue(stock.reservations().isEmpty())
        );
    }
}
~~~

Test đầu tiên kiểm tra cả kết quả trả về và hai hậu điều kiện về trạng thái. Test thứ hai xác minh hành động bị từ chối không làm giảm số lượng và không tạo bản ghi. Test thứ ba kiểm tra ranh giới khi yêu cầu bằng đúng lượng hàng khả dụng. Test cuối cùng xác minh đầu vào không hợp lệ bị từ chối trước khi có tác động phụ.

Có thể bổ sung một test riêng cho số lượng âm. Nếu hai trường hợp 0 và số âm cùng tuân theo một quy tắc, JUnit có thể dùng parameterized test để chạy cùng hợp đồng với nhiều dữ liệu đầu vào. Khi mới học, viết riêng hai test cũng giúp người đọc thấy rõ từng trường hợp.

## 5. Triển khai tối thiểu theo Red–Green–Refactor

Sau khi viết test, chạy chúng để quan sát trạng thái Red. Nếu lớp Stock chưa tồn tại, test có thể chưa biên dịch. Khi đã có phần khung để test biên dịch, assertion cần thất bại vì hành vi chưa được triển khai đúng. Phân biệt lỗi biên dịch do thiếu lớp với lỗi assertion do hành vi sai sẽ giúp tránh nhầm lỗi môi trường thành bằng chứng Red.

Một triển khai đơn giản đủ đáp ứng hợp đồng trong ví dụ:

~~~java
package com.example;

import java.util.ArrayList;
import java.util.List;

public final class Stock {

    private int available;
    private final List<Integer> reservations = new ArrayList<>();

    public Stock(int initialAvailable) {
        if (initialAvailable < 0) {
            throw new IllegalArgumentException(
                "Initial available quantity cannot be negative"
            );
        }
        this.available = initialAvailable;
    }

    public boolean reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Reservation quantity must be positive"
            );
        }

        if (quantity > available) {
            return false;
        }

        available -= quantity;
        reservations.add(quantity);
        return true;
    }

    public int available() {
        return available;
    }

    public List<Integer> reservations() {
        return List.copyOf(reservations);
    }
}
~~~

Chạy lại test. Khi toàn bộ test chuyển sang Green, có thể refactor mà vẫn giữ hợp đồng. Ví dụ, có thể tách đối tượng Reservation, đổi kiểu trả về từ boolean sang một kết quả có mã lý do rõ ràng, hoặc đưa thao tác lưu trữ vào repository. Sau mỗi thay đổi, chạy lại test để xác nhận kết quả công khai vẫn đúng.

Không nên để test phụ thuộc vào cấu trúc danh sách nội bộ hoặc thứ tự gọi các phương thức riêng tư. Hãy kiểm tra trạng thái mà bên gọi có quyền quan sát, chẳng hạn số lượng khả dụng và danh sách lượt giữ hàng qua giao diện công khai. Điều đó giúp thay đổi cách triển khai mà không phải viết lại test chỉ vì cấu trúc nội bộ thay đổi.

## 6. Làm rõ hậu điều kiện cho các nhánh lỗi

Một thao tác thường có nhiều kết quả. Chỉ mô tả hậu điều kiện cho nhánh thành công sẽ để lại khoảng trống trong hợp đồng. Với mỗi nhánh lỗi hoặc từ chối, hãy xác định:

- Kết quả trả về hoặc loại lỗi được phát ra.
- Dữ liệu nào được phép thay đổi.
- Dữ liệu nào bắt buộc giữ nguyên.
- Có sự kiện, thông báo hoặc tác động phụ nào được phép xảy ra không.
- Bên gọi cần làm gì tiếp theo.

Ví dụ, khi không đủ hàng, hệ thống có thể trả về một kết quả INSUFFICIENT_STOCK. Hậu điều kiện cần nói rõ số lượng khả dụng không đổi và không tạo lượt giữ hàng. Khi dữ liệu đầu vào không hợp lệ, hệ thống có thể trả về lỗi xác thực hoặc ném ngoại lệ theo hợp đồng API. Hai trường hợp này khác nhau về ý nghĩa nên cần được mô tả và kiểm thử riêng.

Đối với thao tác có nhiều bước ghi dữ liệu, hậu điều kiện còn cần quy định tính nguyên tử. Ví dụ, nếu hệ thống giảm số lượng trong kho nhưng không tạo được bản ghi giữ hàng, trạng thái không được để lại nửa chừng. Cần dùng giao dịch hoặc cơ chế nhất quán phù hợp để bảo đảm tất cả thay đổi cùng thành công hoặc cùng được hoàn tác.

Với thao tác có thể được gửi lại do timeout hoặc retry, hãy xác định thêm tính lặp an toàn (idempotency). Một yêu cầu được gửi hai lần có tạo hai lượt giữ hàng hay chỉ một? Nếu nghiệp vụ yêu cầu chỉ xử lý một lần, khóa idempotency phải xuất hiện trong hợp đồng và được kiểm thử.

## 7. Xử lý phụ thuộc và kiểm thử bất biến

Trong ứng dụng thực tế, thao tác giữ hàng có thể phụ thuộc vào repository, dịch vụ định danh, đồng hồ hoặc hệ thống đặt hàng. TDD nên giữ các kiểm thử logic nghiệp vụ nhanh và có kết quả lặp lại.

- Dùng **fake repository** lưu dữ liệu trong bộ nhớ để kiểm tra các hậu điều kiện của dịch vụ mà không cần cơ sở dữ liệu thật.
- Dùng **stub** để cung cấp phản hồi cố định từ dịch vụ bên ngoài khi kiểm tra nhánh thành công hoặc thất bại.
- Dùng **mock** khi cần xác minh một tương tác là một phần của hợp đồng, chẳng hạn yêu cầu phát sự kiện sau khi giữ hàng thành công.
- Dùng kiểm thử tích hợp để xác minh giao dịch, ràng buộc dữ liệu và hành vi thực tế của repository.

Ví dụ, một fake repository có thể giúp kiểm tra rằng số lượng đã cập nhật và bản ghi giữ hàng cùng tồn tại sau khi thao tác thành công. Khi thao tác thất bại vì thiếu hàng, fake repository phải cho thấy trạng thái ban đầu được giữ nguyên. Nếu chỉ kiểm tra giá trị trả về false, test có thể bỏ sót lỗi cập nhật dữ liệu một phần.

Một bất biến như “số lượng khả dụng không âm” có thể được kiểm tra qua nhiều tình huống. Ngoài từng test cụ thể, hãy tạo các chuỗi thao tác như giữ 3 đơn vị, tiếp tục giữ 5 đơn vị, rồi thử giữ thêm 1 đơn vị. Sau mỗi thao tác, kiểm tra số lượng không âm và tổng lượng đã giữ không vượt quá lượng ban đầu. Các test dựa trên chuỗi thao tác hoặc dữ liệu sinh tự động có thể hữu ích khi quy tắc có nhiều trạng thái.

Với hệ thống nhiều người dùng giữ hàng đồng thời, kiểm thử đơn vị tuần tự chưa đủ chứng minh không thể giữ vượt tồn kho. Cần kiểm thử tích hợp hoặc kiểm thử đồng thời với cơ chế khóa, cập nhật có điều kiện hay giao dịch thực tế. Hợp đồng phải đúng cả khi các yêu cầu tranh chấp cùng một lượng hàng.

## 8. Những sai lầm thường gặp khi xác định điều kiện

**Coi mọi quy tắc là tiền điều kiện.** Nếu “còn đủ hàng” bị đưa vào tiền điều kiện của thao tác, nhóm có thể bỏ qua tình huống thiếu hàng dù đây là tình huống nghiệp vụ bình thường. Hãy phân biệt điều kiện bên gọi phải bảo đảm với điều kiện mà hệ thống phải kiểm tra và xử lý.

**Chỉ kiểm tra giá trị trả về.** Kết quả false không chứng minh trạng thái được giữ nguyên. Hãy xác minh các hậu điều kiện liên quan đến dữ liệu và tác động phụ.

**Chỉ mô tả nhánh thành công.** Một hợp đồng hoàn chỉnh cần quy định các kết quả bị từ chối và lỗi có thể dự đoán. Hãy kiểm tra cả dữ liệu giữ nguyên khi thao tác không thành công.

**Bỏ qua trường hợp biên.** Các giá trị bằng ngưỡng, ngay dưới ngưỡng, ngay trên ngưỡng, rỗng, 0 và số âm thường làm lộ lỗi trong điều kiện so sánh hoặc xác thực.

**Đưa chi tiết triển khai vào hậu điều kiện.** Hợp đồng nên nói về kết quả quan sát được. Không nên yêu cầu một phương thức riêng tư phải được gọi đúng số lần nếu đó không phải cam kết công khai của hệ thống.

**Thiết lập trạng thái ban đầu không hợp lệ.** Nếu một test tạo kho có số lượng âm nhưng không có chủ đích kiểm tra constructor, test đó đã vi phạm điều kiện đầu vào của đối tượng. Hãy chuẩn bị dữ liệu hợp lệ và chỉ tạo trạng thái sai khi kiểm tra chính quy tắc từ chối trạng thái đó.

## 9. Checklist phân tích trước khi viết test

Trước khi triển khai một hành vi bằng TDD, hãy trả lời các câu hỏi sau:

1. Trạng thái ban đầu nào cần có để thực hiện hành động?
2. Điều kiện nào là trách nhiệm của bên gọi, điều kiện nào là quy tắc hệ thống phải kiểm tra?
3. Hành động công khai nào sẽ được thực hiện, với đầu vào nào?
4. Kết quả thành công phải trả về điều gì và thay đổi trạng thái nào?
5. Khi bị từ chối hoặc phát sinh lỗi, trạng thái nào phải giữ nguyên?
6. Bất biến nào phải đúng trước và sau hành động?
7. Các giá trị biên và dữ liệu không hợp lệ nào cần được kiểm tra?
8. Có phụ thuộc bên ngoài, giao dịch hoặc yêu cầu xử lý đồng thời nào ảnh hưởng đến hợp đồng không?

Khi các câu trả lời cụ thể, nhóm có thể chuyển chúng thành bảng tình huống và kiểm thử JUnit. Mỗi test nên thể hiện một hành vi có ý nghĩa, chuẩn bị đúng tiền điều kiện, thực hiện một hành động rõ ràng và xác minh đầy đủ hậu điều kiện. Cách làm này tạo phản hồi nhanh trong Red–Green–Refactor, đồng thời giữ cho kiểm thử bám sát hợp đồng mà người sử dụng và các thành phần khác của hệ thống thực sự dựa vào.

