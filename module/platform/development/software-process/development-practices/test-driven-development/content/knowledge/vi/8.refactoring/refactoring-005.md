# Tái cấu trúc cả mã sản phẩm lẫn mã kiểm thử

Trong Test-Driven Development (TDD), test bảo vệ hành vi trong khi mã được cải thiện qua chu trình Red–Green–Refactor. Ở bước Refactor, mục tiêu là làm cho thiết kế dễ hiểu và dễ thay đổi hơn mà vẫn giữ nguyên hành vi đã được xác minh. Việc này áp dụng cho cả mã sản phẩm (production code) và mã kiểm thử (test code).

Mã sản phẩm khó đọc khiến việc thêm quy tắc mới dễ tạo lỗi. Test khó đọc, trùng lặp hoặc phụ thuộc quá nhiều vào chi tiết nội bộ cũng khiến thay đổi trở nên rủi ro: test có thể thất bại chỉ vì cách cài đặt được tổ chức lại, hoặc người phát triển không nhận ra test đang bảo vệ hành vi nào.

Vì vậy, tái cấu trúc cần chăm sóc cả hai phía. Mã sản phẩm nên diễn đạt rõ quy tắc và trách nhiệm. Mã kiểm thử nên thể hiện rõ điều kiện, hành động và kết quả mong đợi, đồng thời tạo phản hồi ổn định khi hành vi thực sự thay đổi.

## 1. Tái cấu trúc là gì và điều gì phải được giữ nguyên?

Tái cấu trúc (refactoring) là thay đổi cấu trúc bên trong của phần mềm mà không làm thay đổi hành vi quan sát được của nó. Người dùng, hệ thống gọi API và các thành phần phụ thuộc vẫn nhận được kết quả theo cùng một hợp đồng.

Ví dụ, có thể đổi tên biến, trích xuất một phương thức, gom các hằng số, tạo một đối tượng giá trị hoặc tách fixture dùng chung trong test. Những thay đổi này có thể làm mã rõ ràng hơn mà không đổi quy tắc nghiệp vụ.

Phân biệt ba loại công việc:

| Công việc | Mục đích | Ví dụ |
|---|---|---|
| Refactor | Cải thiện cấu trúc, giữ nguyên hành vi | Trích xuất phương thức tính giảm giá |
| Thay đổi chức năng | Thêm hoặc sửa hành vi được yêu cầu | Thay ngưỡng giảm giá từ 5 sản phẩm thành 4 |
| Sửa lỗi | Khôi phục hành vi đúng theo yêu cầu hiện có | Sửa toán tử khiến đơn đúng ngưỡng bị tính sai |

Một thay đổi có thể cần cả refactor và chức năng mới, nhưng nên tách chúng thành các bước nhỏ. Trước tiên tạo một trạng thái có thể kiểm chứng; sau đó refactor và xác nhận test vẫn xanh; cuối cùng mới thêm hành vi mới bằng test mới. Cách chia này giúp biết test thất bại do cấu trúc thay đổi hay do quy tắc mới.

## 2. Vì sao phải tái cấu trúc cả mã sản phẩm lẫn test?

Mã sản phẩm và test có quan hệ hỗ trợ lẫn nhau:

- Mã sản phẩm diễn đạt quy tắc nghiệp vụ và cách hệ thống thực hiện quy tắc đó.
- Test ghi lại những hành vi mà hệ thống phải tiếp tục cung cấp.
- Khi mã sản phẩm được refactor, test cho biết hành vi có bị thay đổi ngoài ý muốn không.
- Khi test được refactor, người đọc dễ hiểu yêu cầu hơn và có thể phát hiện lỗ hổng trong cách xác minh.

Nếu chỉ chăm sóc mã sản phẩm, bộ test có thể dần trở thành một mạng lưới mong manh. Một thay đổi tên phương thức hoặc cách tạo đối tượng có thể làm hàng loạt test thất bại dù người dùng không nhận thấy khác biệt. Nếu chỉ chăm sóc test, phần mã sản phẩm vẫn có thể chứa phương thức quá dài, điều kiện lồng nhau và trách nhiệm chồng chéo.

Hãy xem các dấu hiệu sau:

| Khu vực | Dấu hiệu cần xem xét | Hướng cải thiện |
|---|---|---|
| Mã sản phẩm | Phương thức dài, nhiều cấp điều kiện | Trích xuất phương thức có tên theo ý nghĩa nghiệp vụ |
| Mã sản phẩm | Số hoặc chuỗi cố định xuất hiện ở nhiều nơi | Đặt tên hằng số hoặc tạo kiểu dữ liệu phù hợp |
| Mã sản phẩm | Một lớp vừa tính toán, lưu dữ liệu và gửi thông báo | Phân chia trách nhiệm theo lý do thay đổi |
| Test | Nhiều test lặp lại cùng một đoạn chuẩn bị | Tạo fixture hoặc hàm trợ giúp nhỏ |
| Test | Tên test chung chung, khó hiểu khi thất bại | Đặt tên theo điều kiện và kết quả |
| Test | Mock nhiều lời gọi nội bộ | Kiểm tra kết quả hoặc tương tác có ý nghĩa bên ngoài |
| Test | Một test xác minh quá nhiều hành vi không liên quan | Chia test theo từng quy tắc hoặc kịch bản |

Không phải mọi đoạn mã lặp lại đều cần trừu tượng hóa. Chỉ refactor khi cách tổ chức mới giúp người đọc hiểu nhanh hơn, giảm sự phụ thuộc hoặc làm thay đổi tiếp theo an toàn hơn.

## 3. Bắt đầu bằng test bảo vệ hành vi

Trước khi thay đổi cấu trúc, cần biết hành vi nào đang được bảo vệ. Hãy chạy các test hiện có và xác định những trường hợp quan trọng. Nếu chưa có test, hãy bổ sung test mô tả hành vi quan sát được trước khi refactor.

Ví dụ, cửa hàng áp dụng chính sách giảm giá theo số lượng:

- Từ 0 đến 4 sản phẩm: không giảm theo số lượng.
- Từ 5 đến 9 sản phẩm: giảm 5%.
- Từ 10 sản phẩm trở lên: giảm 10%.
- Thành viên được giảm thêm 2%.
- Tổng giảm giá không vượt quá giá trị đơn hàng.

Test có thể ghi lại các trường hợp biên bằng JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class DiscountCalculatorTest {
    private final DiscountCalculator calculator = new DiscountCalculator();

    @ParameterizedTest
    @CsvSource({
        "0, 0",
        "4, 0",
        "5, 5000",
        "9, 5000",
        "10, 10000"
    })
    void appliesVolumeDiscountByItemCount(int itemCount, long expectedDiscount) {
        assertEquals(
            expectedDiscount,
            calculator.discountFor(100_000L, itemCount, false)
        );
    }
}
~~~

Test gọi API công khai của bộ tính giảm giá và xác minh số tiền thực tế. Nếu dự án hiện chỉ cung cấp một API nghiệp vụ khác, hãy kiểm tra qua API đó thay vì tạo test cho một phương thức riêng tư chỉ để thuận tiện.

Với TDD, trước khi refactor cần có bộ test xanh trên phiên bản hiện tại. Nếu test đỏ, xác định nguyên nhân trước: có thể mã đã lỗi, môi trường không sẵn sàng hoặc kỳ vọng test không còn khớp yêu cầu. Không bắt đầu refactor khi chưa hiểu trạng thái ban đầu.

## 4. Tái cấu trúc mã sản phẩm

Mã sản phẩm nên làm rõ quy tắc nghiệp vụ, giới hạn trách nhiệm và quản lý phụ thuộc sao cho dễ kiểm tra. Những kỹ thuật thường dùng gồm:

- Đặt tên biến, phương thức và hằng số theo ý nghĩa.
- Trích xuất phương thức cho một bước tính toán hoặc quyết định có tên rõ.
- Thay biểu thức phức tạp bằng biến trung gian có tên.
- Gom dữ liệu liên quan thành kiểu dữ liệu hoặc đối tượng giá trị khi điều đó làm rõ khái niệm nghiệp vụ.
- Chuyển việc tạo phụ thuộc ra khỏi logic nghiệp vụ để có thể kiểm soát khi kiểm thử.
- Loại bỏ mã chết, nhánh trùng lặp và tham số không còn cần thiết.

### Trước refactor: quy tắc bị trộn trong một phương thức

Đoạn mã minh họa dưới đây tính giảm giá theo số lượng, cộng ưu đãi thành viên và giới hạn tổng giảm giá. Các con số và nhánh xử lý nằm chung trong một phương thức:

~~~java
public final class DiscountCalculator {
    public long discountFor(long subtotal, int itemCount, boolean member) {
        if (subtotal < 0 || itemCount < 0) {
            throw new IllegalArgumentException();
        }

        long discount = 0;
        if (itemCount >= 10) {
            discount = subtotal * 10 / 100;
        } else if (itemCount >= 5) {
            discount = subtotal * 5 / 100;
        }

        if (member) {
            discount += subtotal * 2 / 100;
        }

        if (discount > subtotal) {
            discount = subtotal;
        }
        return discount;
    }
}
~~~

Phương thức chưa quá dài, nhưng nó đang đảm nhiệm nhiều quyết định: xác thực dữ liệu, chọn mức giảm theo số lượng, áp dụng ưu đãi thành viên và giới hạn kết quả. Các con số 10, 5 và 2 cũng chưa giải thích ý nghĩa.

### Sau refactor: đặt tên cho từng quy tắc

Có thể trích xuất các phần tính toán mà vẫn giữ nguyên thứ tự phép tính và cách làm tròn:

~~~java
public final class DiscountCalculator {
    private static final int BULK_DISCOUNT_THRESHOLD = 10;
    private static final int STANDARD_DISCOUNT_THRESHOLD = 5;
    private static final int BULK_DISCOUNT_PERCENT = 10;
    private static final int STANDARD_DISCOUNT_PERCENT = 5;
    private static final int MEMBER_DISCOUNT_PERCENT = 2;

    public long discountFor(long subtotal, int itemCount, boolean member) {
        validateInput(subtotal, itemCount);

        long volumeDiscount = volumeDiscountFor(subtotal, itemCount);
        long memberDiscount = member ? percentOf(subtotal, MEMBER_DISCOUNT_PERCENT) : 0;
        return capAtSubtotal(volumeDiscount + memberDiscount, subtotal);
    }

    private void validateInput(long subtotal, int itemCount) {
        if (subtotal < 0 || itemCount < 0) {
            throw new IllegalArgumentException("subtotal and itemCount must be non-negative");
        }
    }

    private long volumeDiscountFor(long subtotal, int itemCount) {
        if (itemCount >= BULK_DISCOUNT_THRESHOLD) {
            return percentOf(subtotal, BULK_DISCOUNT_PERCENT);
        }
        if (itemCount >= STANDARD_DISCOUNT_THRESHOLD) {
            return percentOf(subtotal, STANDARD_DISCOUNT_PERCENT);
        }
        return 0L;
    }

    private long percentOf(long amount, int percent) {
        return amount * percent / 100;
    }

    private long capAtSubtotal(long discount, long subtotal) {
        return Math.min(discount, subtotal);
    }
}
~~~

Các phương thức được trích xuất có tên theo quy tắc mà chúng thực hiện. Khi đọc phương thức công khai, người phát triển có thể hiểu trình tự: xác thực, tính giảm giá theo số lượng, tính ưu đãi thành viên rồi giới hạn kết quả.

Đây là ví dụ minh họa về refactor giữ hành vi. Khi áp dụng vào dự án thật, hãy xác nhận kiểu dữ liệu, cách làm tròn, khả năng tràn số và thứ tự áp dụng ưu đãi bằng test. Chẳng hạn, thay đổi thứ tự phép tính hoặc chuyển sang kiểu số khác có thể làm thay đổi kết quả dù cấu trúc trông đơn giản hơn.

### Không thay đổi ngữ nghĩa khi trích xuất

Một refactor an toàn phải giữ lại các chi tiết có ảnh hưởng đến hành vi:

- Điều kiện dùng dấu lớn hơn hay lớn hơn hoặc bằng.
- Thứ tự xác thực và tính toán.
- Cách làm tròn và kiểu dữ liệu.
- Thời điểm phát sinh ngoại lệ.
- Thứ tự hoặc số lần thực hiện tác động phụ có ý nghĩa.
- Cách xử lý giá trị rỗng, danh sách rỗng và giá trị biên.

Nếu một thay đổi làm khác kết quả, đó là thay đổi hành vi hoặc sửa lỗi, không còn là refactor thuần túy. Hãy ghi nhận nó bằng test và review như một thay đổi chức năng riêng.

## 5. Tái cấu trúc mã kiểm thử

Test cũng là mã cần được đọc, hiểu và bảo trì. Một test tốt giúp người đọc trả lời nhanh ba câu hỏi: điều kiện nào đang được kiểm tra, hành động nào được thực hiện và kết quả nào phải xảy ra.

### Cải thiện tên test

Tên như test1, testDiscount hoặc works không giải thích được hành vi. Hãy đặt tên theo điều kiện và kết quả:

~~~java
@Test
void appliesBulkDiscountWhenOrderHasAtLeastTenItems() {
    // Arrange, Act, Assert
}
~~~

Tên này giúp thông báo thất bại có ý nghĩa ngay cả khi người đọc chưa mở nội dung test.

### Giảm lặp lại bằng hàm trợ giúp nhỏ

Nếu nhiều test lặp lại cùng một cách tạo đối tượng, có thể trích xuất fixture:

~~~java
private Order anOrderWithItems(int itemCount) {
    return OrderTestData.anOrder()
        .withItemCount(itemCount)
        .withSubtotal(100_000L)
        .build();
}
~~~

Hàm trợ giúp nên làm rõ dữ liệu mặc định và cho phép test thay đổi đúng phần liên quan. Tránh tạo một bộ dựng dữ liệu (test data builder) quá phức tạp với hàng chục tùy chọn mà người đọc phải học trước khi hiểu test.

### Dùng parameterized test cho cùng một quy tắc

Khi nhiều trường hợp chỉ khác dữ liệu đầu vào và kết quả mong đợi, JUnit 5 hỗ trợ gom chúng trong một test:

~~~java
@ParameterizedTest
@CsvSource({
    "0, 0",
    "4, 0",
    "5, 5000",
    "9, 5000",
    "10, 10000"
})
void appliesVolumeDiscountByItemCount(int itemCount, long expectedDiscount) {
    assertEquals(
        expectedDiscount,
        calculator.discountFor(100_000L, itemCount, false)
    );
}
~~~

Cách này giảm lặp lại mà vẫn giữ được bảng ví dụ dễ đọc. Tuy nhiên, không nên gom những trường hợp có ý nghĩa khác nhau vào một test chỉ để giảm số phương thức. Một test riêng cho đầu vào không hợp lệ hoặc một tương tác đặc biệt thường giải thích hành vi rõ hơn.

### Chọn assertion có ý nghĩa

Ưu tiên xác minh kết quả mà người gọi quan sát được:

~~~java
assertEquals(15_000L, calculator.discountFor(100_000L, 5, true));
~~~

Trong ví dụ này, kỳ vọng 15.000 đồng thể hiện giảm 5% theo số lượng cộng thêm 2% thành viên trên tổng 100.000 đồng. Nếu test chỉ xác minh một phương thức riêng tư như volumeDiscountFor được gọi, nó có thể bị hỏng khi trích xuất hoặc đổi tên phương thức dù kết quả công khai không đổi.

Có thể kiểm tra tương tác khi tương tác đó là một phần của hợp đồng. Ví dụ, hệ thống phải gửi đúng một yêu cầu thu tiền sau khi đơn hợp lệ. Không nên kiểm tra mọi lời gọi getter, thứ tự gọi nội bộ hoặc chi tiết triển khai không ảnh hưởng đến người gọi.

## 6. Trước và sau khi refactor test

Một test có thể trở nên khó bảo trì nếu nó lặp lại nhiều dữ liệu, dùng tên chung chung và xác minh chi tiết nội bộ:

~~~java
@Test
void testDiscount1() {
    DiscountCalculator calculator = new DiscountCalculator();
    assertEquals(5_000L, calculator.discountFor(100_000L, 5, false));
}

@Test
void testDiscount2() {
    DiscountCalculator calculator = new DiscountCalculator();
    assertEquals(10_000L, calculator.discountFor(100_000L, 10, false));
}

@Test
void testDiscount3() {
    DiscountCalculator calculator = new DiscountCalculator();
    assertEquals(7_000L, calculator.discountFor(100_000L, 5, true));
}
~~~

Có thể tái cấu trúc các trường hợp cùng quy tắc thành parameterized test và giữ một test riêng cho ưu đãi thành viên:

~~~java
class DiscountCalculatorTest {
    private final DiscountCalculator calculator = new DiscountCalculator();

    @ParameterizedTest
    @CsvSource({
        "0, 0",
        "4, 0",
        "5, 5000",
        "9, 5000",
        "10, 10000"
    })
    void appliesVolumeDiscountByItemCount(int itemCount, long expectedDiscount) {
        assertEquals(
            expectedDiscount,
            calculator.discountFor(100_000L, itemCount, false)
        );
    }

    @Test
    void addsMemberDiscountToVolumeDiscount() {
        assertEquals(
            7_000L,
            calculator.discountFor(100_000L, 5, true)
        );
    }
}
~~~

Test mới thể hiện rõ các trường hợp của cùng một quy tắc, đồng thời giữ riêng kịch bản thành viên vì nó kiểm tra một hành vi bổ sung. Kết quả mong đợi được tính từ phần trăm trong bảng dữ liệu; nếu cách tính expected lặp lại chính logic sản phẩm, hãy dùng các giá trị kỳ vọng cụ thể để tránh hai phía cùng mắc một lỗi.

## 7. Quản lý phụ thuộc và test double khi refactor

Một test có thể trở nên mong manh khi mock quá nhiều phụ thuộc hoặc kiểm tra quá sâu cách lớp đang hoạt động. Khi refactor, hãy xem xét mỗi test cần phụ thuộc thật nào và có thể thay thế phụ thuộc nào.

| Test double | Vai trò | Dùng khi |
|---|---|---|
| Dummy | Đối tượng được truyền vào nhưng không được sử dụng | Chỉ cần đáp ứng chữ ký phương thức |
| Stub | Trả dữ liệu đã định trước | Cần kiểm soát phản hồi của phụ thuộc |
| Fake | Cài đặt đơn giản có thể hoạt động | Cần lưu và truy vấn dữ liệu trong phạm vi test |
| Mock | Ghi nhận và xác minh tương tác | Việc gọi hoặc không gọi một cổng là hành vi quan trọng |
| Spy | Bao một đối tượng và ghi nhận tương tác | Cần quan sát một phần hành vi của đối tượng thật |

Không cần mock mọi lớp. Nếu đang kiểm tra quy tắc giảm giá, có thể tạo trực tiếp DiscountCalculator vì đây là logic thuần. Nếu đang kiểm tra dịch vụ thanh toán, có thể dùng fake repository và stub cổng thanh toán. Chỉ mock khi tương tác là một phần của hợp đồng cần bảo vệ.

Một dấu hiệu cần xem lại là test thất bại sau khi đổi tên phương thức riêng tư, chuyển một đoạn code sang lớp khác hoặc thay cách lưu trữ nội bộ, dù kết quả công khai vẫn giống nhau. Khi đó, test có thể đang gắn với cấu trúc thay vì hành vi.

Ngược lại, không phải mọi tương tác đều nên bỏ. Ví dụ, việc không gọi cổng thanh toán khi giỏ hàng không hợp lệ có ý nghĩa nghiệp vụ và có thể cần được xác minh. Hãy đặt assertion vào ranh giới có ý nghĩa với hệ thống bên ngoài.

## 8. Trình tự refactor an toàn theo TDD

Một trình tự thực hành có thể áp dụng cho cả mã sản phẩm và mã kiểm thử:

1. **Xác định hành vi cần giữ:** đọc yêu cầu, tên test và kết quả mong đợi. Bổ sung test cho trường hợp biên còn thiếu nếu cần.
2. **Chạy test nền:** xác nhận bộ test liên quan xanh trước khi thay đổi. Ghi nhận các test đang thất bại và hiểu nguyên nhân.
3. **Chọn một thay đổi cấu trúc nhỏ:** ví dụ đổi tên, trích xuất phương thức hoặc gom fixture.
4. **Thực hiện một bước:** không kết hợp nhiều thay đổi không liên quan trong cùng một lần refactor.
5. **Chạy lại test liên quan:** khi test xanh, tiếp tục bước kế tiếp. Nếu đỏ, đọc assertion và stack trace để xác định hành vi nào đã đổi.
6. **Refactor test khi cần:** làm rõ tên, dữ liệu, fixture và assertion. Xác minh rằng test vẫn bảo vệ cùng hành vi.
7. **Chạy bộ test rộng hơn:** sau các thay đổi nhỏ, chạy test đơn vị, tích hợp và hợp đồng liên quan theo phạm vi của dự án.
8. **Review sự khác biệt:** xác nhận diff chỉ thể hiện thay đổi cấu trúc nếu mục tiêu là refactor thuần túy.

Sơ đồ vòng lặp:

~~~text
Test mô tả hành vi: PASS
          |
          v
Chọn một thay đổi cấu trúc nhỏ
          |
          v
Refactor production code hoặc test code
          |
          v
Chạy lại test liên quan
      /       \
   PASS       FAIL
    |           |
    v           v
Tiếp tục     Điều tra sai lệch,
hoặc dừng     khôi phục hành vi
    |           |
    +-----------+
~~~

Nếu test thất bại do môi trường hoặc dữ liệu test, sửa nguyên nhân đó trước khi đánh giá mã. Nếu hành vi thực sự thay đổi, hãy tách thay đổi chức năng ra khỏi refactor để reviewer có thể đánh giá rõ.

## 9. Khi làm việc với mã cũ chưa có test

Không phải hệ thống nào cũng có bộ test đủ tốt để bắt đầu refactor. Với mã cũ (legacy code), hãy tạo test đặc tả hành vi hiện tại (characterization test) trước khi thay đổi cấu trúc.

Một cách làm:

1. Chọn một luồng nghiệp vụ có giá trị và có thể quan sát từ bên ngoài.
2. Chuẩn bị dữ liệu đầu vào đại diện, gồm trường hợp biên và lỗi thường gặp.
3. Chạy mã hiện tại và ghi lại kết quả thực tế.
4. Xác nhận kết quả đó có phù hợp với yêu cầu hay chỉ là hành vi cũ cần sửa.
5. Viết test để bảo vệ hành vi đúng hoặc hành vi tương thích cần giữ.
6. Refactor từng phần nhỏ và chạy lại test sau mỗi bước.

Không nên biến mọi hành vi hiện tại thành kỳ vọng bất biến. Mã cũ có thể chứa lỗi đã tồn tại lâu. Nếu test đặc tả một hành vi sai, cần quyết định rõ đây là lỗi sẽ sửa hay là hành vi tương thích phải duy trì. Khi sửa lỗi, hãy ghi nhận test mới thể hiện kết quả đúng.

Nếu một phụ thuộc bên ngoài khó khởi chạy, hãy tạo điểm thay thế ở ranh giới phù hợp, chẳng hạn adapter hoặc interface nhỏ. Tránh tạo nhiều lớp trừu tượng chỉ để phục vụ test; mục tiêu là làm rõ ranh giới và giúp kiểm soát phụ thuộc.

## 10. Những sai lầm thường gặp

**Refactor và đổi hành vi cùng lúc.** Khi vừa đổi cấu trúc vừa thay quy tắc, test đỏ khó chỉ ra nguyên nhân. Hãy tách thành các bước có thể review.

**Tạo quá nhiều lớp hoặc interface.** Không phải mỗi phương thức đều cần một lớp riêng. Chỉ tách khi có trách nhiệm, ranh giới hoặc khả năng thay đổi độc lập rõ ràng.

**Biến fixture thành một ngôn ngữ riêng.** Builder quá nhiều tùy chọn, hàm trợ giúp lồng nhau hoặc dữ liệu mặc định ẩn có thể làm test khó đọc hơn. Giữ fixture gần với dữ liệu nghiệp vụ và dễ ghi đè.

**Gom tất cả test vào một phương thức tham số hóa.** Chỉ gom các trường hợp kiểm tra cùng một quy tắc. Các hành vi khác nhau nên có tên test riêng.

**Xác minh chi tiết nội bộ.** Mock mọi lời gọi khiến test hỏng khi refactor. Ưu tiên kết quả quan sát được và chỉ xác minh tương tác có ý nghĩa.

**Bỏ qua test vì “chỉ đổi tên”.** Đổi tên, di chuyển phương thức hoặc thay đổi phụ thuộc vẫn có thể làm hỏng tham chiếu, cấu hình hoặc hành vi. Chạy test phù hợp sau thay đổi.

**Coi coverage cao là bằng chứng đủ tốt.** Coverage cho biết mã đã được thực thi, không đảm bảo assertion kiểm tra đúng hành vi. Hãy xem xét chất lượng dữ liệu và kỳ vọng.

## 11. Danh sách tự kiểm tra

- [ ] Tôi đã xác định hành vi nào phải được giữ nguyên trước khi refactor.
- [ ] Các test liên quan xanh trước khi bắt đầu thay đổi cấu trúc.
- [ ] Mã sản phẩm có tên rõ ràng và trách nhiệm dễ nhận biết.
- [ ] Test có tên mô tả điều kiện và kết quả mong đợi.
- [ ] Fixture giảm lặp lại nhưng không che giấu dữ liệu quan trọng.
- [ ] Assertion kiểm tra hành vi công khai hoặc tương tác có ý nghĩa.
- [ ] Test double được dùng đúng mục đích và không thay thế logic đang cần kiểm tra.
- [ ] Tôi đã giữ nguyên điều kiện biên, thứ tự tác động phụ và cách xử lý lỗi.
- [ ] Test liên quan được chạy lại sau mỗi thay đổi có ý nghĩa.
- [ ] Diff không trộn refactor thuần túy với thay đổi chức năng chưa được mô tả.

Tái cấu trúc cả mã sản phẩm lẫn mã kiểm thử giúp hai phía cùng dễ hiểu và dễ thay đổi. Test rõ ràng bảo vệ hành vi, còn mã sản phẩm có cấu trúc tốt diễn đạt quy tắc mà không tạo thêm độ phức tạp không cần thiết. Khi refactor theo từng bước nhỏ và chạy lại test liên tục, nhóm có thể cải thiện thiết kế mà vẫn giữ được sự tin cậy của hệ thống.
