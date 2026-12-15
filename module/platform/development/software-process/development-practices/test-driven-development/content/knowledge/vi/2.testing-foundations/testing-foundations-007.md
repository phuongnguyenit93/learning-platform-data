# Một ca kiểm thử phát hiện thay đổi sai như thế nào

Một thay đổi mã có thể làm hỏng hành vi vốn đang hoạt động, dù chương trình vẫn biên dịch và chạy bình thường. Ví dụ, một điều kiện được đổi từ `>=` thành `>` có thể khiến đơn hàng đúng tại ngưỡng miễn phí vận chuyển phải trả phí. Nếu không có kiểm thử bao phủ ngưỡng đó, lỗi có thể đi qua review và chỉ xuất hiện khi người dùng gặp phải.

Một ca kiểm thử (test case) phát hiện thay đổi sai bằng cách mô tả một hành vi có thể quan sát được, chuẩn bị đầu vào xác định, thực thi phần mềm và so sánh kết quả thực tế với kết quả mong đợi. Khi thay đổi làm kết quả lệch khỏi cam kết, assertion thất bại và bộ kiểm thử báo vị trí cần điều tra.

Trong Test-Driven Development (TDD), test được viết trước để mô tả hành vi mong muốn. Chu trình Red–Green–Refactor giúp test trở thành một phần của vòng phản hồi liên tục: test thất bại trước khi có phần cài đặt phù hợp, mã tối thiểu làm test thành công, rồi refactor mà vẫn giữ được các hành vi đã xác minh.

## 1. Một test case phát hiện lỗi bằng cách nào?

Một test case thường có bốn thành phần:

1. **Điều kiện và dữ liệu đầu vào:** trạng thái ban đầu hoặc tham số được chuẩn bị.
2. **Hành động:** lời gọi hàm, thao tác API hoặc hành động người dùng được thực hiện.
3. **Kết quả mong đợi:** hành vi được quy định bởi yêu cầu hoặc quy tắc nghiệp vụ.
4. **Assertion:** phép so sánh kết quả thực tế với kỳ vọng và làm test thất bại khi chúng khác nhau.

Có thể diễn đạt test theo cấu trúc **Arrange–Act–Assert**:

~~~text
Arrange: chuẩn bị dữ liệu và trạng thái ban đầu
   |
   v
Act: thực hiện hành động cần kiểm tra
   |
   v
Assert: so sánh kết quả với hành vi mong đợi
~~~

Ví dụ, một chính sách vận chuyển quy định:

- Đơn có tổng tiền dưới 500.000 đồng phải trả phí vận chuyển 30.000 đồng.
- Đơn có tổng tiền từ 500.000 đồng trở lên được miễn phí vận chuyển.
- Tổng tiền âm là dữ liệu không hợp lệ.

Với yêu cầu này, test cần xác minh cả hai phía của ngưỡng và chính điểm ngưỡng. Nếu chỉ kiểm tra đơn 100.000 đồng, test có thể không phát hiện lỗi ở điều kiện miễn phí vận chuyển.

| Đầu vào | Kết quả mong đợi | Lý do cần kiểm tra |
|---:|---:|---|
| 0 | 30.000 đồng | Giá trị nhỏ nhất hợp lệ |
| 499.999 | 30.000 đồng | Ngay dưới ngưỡng |
| 500.000 | 0 đồng | Đúng tại ngưỡng |
| 500.001 | 0 đồng | Ngay trên ngưỡng |
| -1 | Báo dữ liệu không hợp lệ | Ngoài miền đầu vào |

Các giá trị sát ranh giới thường có khả năng phát hiện lỗi điều kiện cao hơn nhiều giá trị nằm sâu bên trong một khoảng.

## 2. Viết test mô tả hành vi bằng JUnit 5

Giả sử ta cần cài đặt `ShippingFeePolicy`. Bắt đầu bằng test mô tả quy tắc nghiệp vụ, chưa cần biết mã sản xuất sẽ được tổ chức ra sao.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @ParameterizedTest
    @CsvSource({
        "0, 30000",
        "499999, 30000",
        "500000, 0",
        "500001, 0"
    })
    void grantsFreeShippingAtAndAboveThreshold(
        long subtotal,
        long expectedFee
    ) {
        long actualFee = policy.feeFor(subtotal);

        assertEquals(expectedFee, actualFee);
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(
            IllegalArgumentException.class,
            () -> policy.feeFor(-1)
        );
    }
}
~~~

`@ParameterizedTest` chạy cùng một hành vi với nhiều bộ dữ liệu. `@CsvSource` làm rõ mối quan hệ giữa đầu vào và kết quả mong đợi. Nhờ đó, test thể hiện đầy đủ các trường hợp ở dưới, tại và trên ngưỡng mà không phải sao chép nhiều phương thức gần giống nhau.

`assertEquals(expected, actual)` so sánh giá trị mong đợi với giá trị thực tế. `assertThrows` xác minh đầu vào không hợp lệ dẫn đến loại ngoại lệ đã cam kết. Nếu phương thức không ném ngoại lệ hoặc ném loại ngoại lệ khác, test sẽ thất bại.

Ở lần chạy đầu tiên, nếu `ShippingFeePolicy` chưa được tạo, test có thể chưa biên dịch. Đây là tín hiệu ban đầu trong TDD: hành vi đã được mô tả nhưng phần cài đặt chưa đáp ứng. Sau đó, tạo phần mã tối thiểu:

~~~java
public final class ShippingFeePolicy {
    private static final long FREE_SHIPPING_THRESHOLD = 500_000L;
    private static final long STANDARD_FEE = 30_000L;

    public long feeFor(long subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("subtotal must not be negative");
        }

        return subtotal >= FREE_SHIPPING_THRESHOLD
            ? 0L
            : STANDARD_FEE;
    }
}
~~~

Khi chạy test với phần cài đặt này, mọi trường hợp đều đạt kỳ vọng. Đây là trạng thái **Green**. Test đã ghi lại hành vi mà các thay đổi sau phải duy trì.

## 3. Quan sát test bắt được một thay đổi sai

Giả sử một người phát triển muốn chỉnh sửa điều kiện miễn phí vận chuyển. Trong lúc sửa, họ vô tình đổi:

~~~java
return subtotal >= FREE_SHIPPING_THRESHOLD
    ? 0L
    : STANDARD_FEE;
~~~

thành:

~~~java
return subtotal > FREE_SHIPPING_THRESHOLD
    ? 0L
    : STANDARD_FEE;
~~~

Hai biểu thức chỉ khác nhau ở một ký tự, nhưng ý nghĩa nghiệp vụ đã thay đổi. Đơn hàng có tổng tiền đúng 500.000 đồng không còn được miễn phí. Khi chạy lại `ShippingFeePolicyTest`, test với đầu vào `500000` nhận được phí 30.000 đồng trong khi kỳ vọng là 0.

**Test thất bại tại trường hợp biên**

~~~text
Input:    subtotal = 500000
Expected: 0
Actual:   30000

AssertionFailedError:
expected: <0>
 but was: <30000>
~~~

Assertion đã biến khác biệt nghiệp vụ thành phản hồi cụ thể. Người phát triển biết đầu vào nào gây lỗi, kết quả nào được kỳ vọng và kết quả thực tế là gì. Sau khi khôi phục điều kiện `>=`, chạy lại test sẽ xanh.

Quá trình phát hiện có thể tóm tắt như sau:

~~~text
Phiên bản mã đang hoạt động
        |
        v
Chạy bộ test: PASS
        |
        v
Thay đổi điều kiện so sánh
        |
        v
Chạy lại test: FAIL
        |
        v
Đọc assertion và xác định sai lệch
        |
        v
Sửa điều kiện, chạy lại: PASS
~~~

Đây là cách một test hồi quy (regression test) bảo vệ hành vi cũ trước một thay đổi mới. Test không cần biết ai đã sửa mã hoặc sửa ở dòng nào; nó chỉ cần quan sát rằng hợp đồng hành vi vẫn được giữ.

## 4. Test chỉ phát hiện được thay đổi mà nó thực sự kiểm tra

Một test chạy thành công không chứng minh toàn bộ chương trình không có lỗi. Nó chỉ cho biết các điều kiện và hành vi đã được kiểm tra trong lần chạy đó phù hợp với kỳ vọng. Nếu bộ dữ liệu không chứa điểm 500.000, test có thể vẫn xanh dù điều kiện miễn phí vận chuyển đã sai.

Hãy xem hai bộ test:

| Bộ test | Dữ liệu kiểm tra | Có phát hiện lỗi `>=` thành `>` không? |
|---|---|---|
| A | 100.000 và 600.000 | Không; cả hai kết quả vẫn đúng |
| B | 499.999, 500.000 và 500.001 | Có; trường hợp 500.000 thất bại |

Điều này cho thấy test cần được thiết kế theo quy tắc và ranh giới, không chỉ theo một vài ví dụ thuận tiện. Trước khi kết luận test có khả năng bảo vệ hành vi, hãy tự hỏi: **Nếu điều kiện hoặc kết quả bị thay đổi theo cách sai thường gặp, assertion nào sẽ thất bại?**

### Bao phủ dòng lệnh không đồng nghĩa với phát hiện lỗi

Code coverage cho biết những dòng hoặc nhánh nào đã được thực thi trong khi chạy test. Tuy nhiên, một dòng có thể được thực thi mà kết quả của nó không được assertion kiểm tra. Ví dụ, test gọi `feeFor(500000)` nhưng chỉ xác minh phương thức không ném ngoại lệ; nó không xác minh phí phải bằng 0. Dòng điều kiện được chạy, coverage có thể tăng, nhưng lỗi nghiệp vụ vẫn lọt qua.

Vì vậy, cần phân biệt:

- **Coverage:** test đã đi qua những phần mã nào?
- **Assertion:** test đã xác minh những kết quả hoặc hiệu ứng nào?
- **Khả năng phát hiện lỗi:** khi hành vi bị làm sai, test có thất bại đúng lúc không?

Coverage hữu ích để tìm phần mã chưa được kiểm tra, nhưng không thay thế việc thiết kế kỳ vọng đúng và assertion đủ mạnh.

### Mutation testing: thử xem test có bắt được lỗi giả lập không

Mutation testing đánh giá chất lượng test bằng cách tạo ra những thay đổi nhỏ, có chủ đích trong mã, gọi là mutation. Ví dụ, công cụ có thể đổi `>=` thành `>`, đổi `0` thành một giá trị khác hoặc đảo điều kiện. Sau đó, công cụ chạy lại test:

- Nếu test thất bại vì phát hiện mutation, mutation đó được xem là **killed**.
- Nếu test vẫn xanh, mutation còn sống (**survived**); có thể test thiếu dữ liệu, thiếu assertion hoặc mutation không làm thay đổi hành vi có thể quan sát.

Trong hệ sinh thái Java, PIT là một công cụ mutation testing phổ biến. Không cần chạy mutation testing cho mọi thay đổi nhỏ; nó đặc biệt hữu ích khi muốn đánh giá độ nhạy của bộ test đối với logic quan trọng hoặc khi coverage cao nhưng lỗi vẫn thường lọt qua.

Mutation testing cũng có giới hạn. Một số mutation không thể quan sát từ bên ngoài hoặc không làm thay đổi hành vi hợp lệ. Khi mutation sống sót, hãy xem xét nguyên nhân trước khi bổ sung assertion một cách máy móc.

## 5. Test hồi quy cần ổn định và độc lập

Một test chỉ cung cấp phản hồi đáng tin khi kết quả lặp lại được. Nếu cùng một mã và dữ liệu nhưng lúc xanh, lúc đỏ, nhóm phát triển khó biết liệu thay đổi vừa rồi có thực sự gây lỗi hay không.

Các nguyên nhân thường làm test thiếu ổn định:

- Dữ liệu dùng chung giữa nhiều test và bị test khác thay đổi.
- Phụ thuộc vào thứ tự thực thi hoặc trạng thái còn sót từ lần chạy trước.
- Gọi mạng, dịch vụ bên ngoài hoặc đồng hồ thực mà không kiểm soát.
- Dùng `sleep` cố định để chờ một thao tác bất đồng bộ.
- Sinh số ngẫu nhiên hoặc mã định danh nhưng không ghi nhận seed và dữ liệu đầu vào.
- Mock quá nhiều chi tiết nội bộ khiến test hỏng khi cấu trúc mã được refactor.

Để giữ test ổn định:

1. Tạo dữ liệu riêng cho từng test hoặc từng nhóm test có chủ đích.
2. Khởi tạo và dọn trạng thái rõ ràng; không phụ thuộc thứ tự chạy.
3. Với thời gian, mạng hoặc hệ thống bên ngoài, dùng clock có thể thay thế, fake, stub hoặc môi trường kiểm thử được kiểm soát.
4. Với xử lý bất đồng bộ, chờ điều kiện hoàn tất có timeout thay vì chờ một khoảng thời gian cố định.
5. Kiểm tra kết quả có ý nghĩa với người dùng hoặc hợp đồng của thành phần, tránh khẳng định quá nhiều về cấu trúc nội bộ.

Test double có thể giúp kiểm soát phụ thuộc: stub cung cấp phản hồi định trước, fake cung cấp cài đặt đơn giản có thể hoạt động, mock cho phép xác minh tương tác cụ thể. Chỉ xác minh lời gọi khi việc gọi đó là một phần của hành vi cần bảo vệ, chẳng hạn không được gửi yêu cầu thu tiền khi đơn không hợp lệ.

## 6. Đọc kết quả thất bại để tìm đúng nguyên nhân

Khi test thất bại, đừng vội thay đổi assertion cho khớp với kết quả hiện tại. Trước tiên, xác định điều gì đã thay đổi và kỳ vọng nào được dùng làm chuẩn.

| Dấu hiệu | Cách diễn giải | Hướng điều tra |
|---|---|---|
| Test không biên dịch | Có thể thiếu lớp, sai chữ ký, import hoặc dependency | Đọc lỗi compiler và kiểm tra thay đổi API |
| Assertion thất bại | Giá trị thực tế khác kỳ vọng | Xác minh yêu cầu, đầu vào, nhánh xử lý và thay đổi gần đây |
| Ngoại lệ không mong đợi | Mã đi vào nhánh lỗi hoặc phụ thuộc lỗi | Đọc stack trace, trạng thái và dữ liệu test |
| Test thất bại ngẫu nhiên | Có thể có race condition, dữ liệu dùng chung hoặc phụ thuộc môi trường | Chạy lại có kiểm soát, kiểm tra thứ tự, đồng hồ và trạng thái chia sẻ |
| Test cũ thất bại sau khi đổi yêu cầu | Có thể test đang bảo vệ hành vi đã được thay đổi có chủ đích | Xác nhận yêu cầu mới rồi cập nhật test cùng mã trong một thay đổi có review |

Không phải mọi test đỏ đều có nghĩa mã mới sai. Môi trường test có thể không sẵn sàng, fixture có thể sai hoặc yêu cầu đã thay đổi. Tuy nhiên, cũng không nên xóa test hay nới lỏng assertion chỉ để pipeline xanh. Hãy xác định nguồn gốc sai lệch trước khi quyết định sửa mã, dữ liệu test hay kỳ vọng.

Một thông báo assertion tốt giúp rút ngắn thời gian điều tra. Có thể thêm thông điệp giải thích trường hợp đang kiểm tra:

~~~java
assertEquals(
    expectedFee,
    actualFee,
    "Đơn từ 500000 đồng phải được miễn phí vận chuyển"
);
~~~

Tên test cũng nên mô tả điều kiện và kết quả, ví dụ `grantsFreeShippingAtAndAboveThreshold`. Khi có nhiều test trong cùng lớp, tên rõ ràng giúp xác định hành vi bị ảnh hưởng mà không cần đọc toàn bộ phần cài đặt.

## 7. Kết nối test với chu trình Red–Green–Refactor

TDD giúp nhóm phát triển tạo test đúng lúc cần thiết và dùng chúng như hàng rào bảo vệ trong quá trình thay đổi mã.

### Red — mô tả hành vi và quan sát thất bại

Viết test cho một yêu cầu cụ thể trước khi viết phần cài đặt. Chọn dữ liệu đại diện và dữ liệu ở ranh giới. Chạy test để xác nhận rằng hành vi chưa được hỗ trợ hoặc test mới có thể phát hiện vấn đề. Test đỏ phải có nguyên nhân có thể hiểu được, chẳng hạn lớp chưa tồn tại, kết quả sai hoặc thiếu một hành vi.

### Green — viết mã tối thiểu và xác nhận thành công

Viết phần cài đặt đơn giản nhất để đáp ứng test. Chạy lại test mới, sau đó chạy các test liên quan để chắc rằng thay đổi không làm hỏng hành vi đã có. Tránh thêm logic chưa được yêu cầu nếu nó làm tăng độ phức tạp mà chưa có test bảo vệ.

### Refactor — cải thiện thiết kế và giữ test xanh

Khi hành vi đã được xác minh, cải thiện tên, cấu trúc hoặc cách phân chia trách nhiệm. Chạy lại test sau mỗi bước refactor có ý nghĩa. Nếu test thất bại, kiểm tra xem hành vi có vô tình thay đổi hay test đang phụ thuộc vào chi tiết triển khai.

Sau khi hoàn thành một thay đổi, chạy test theo phạm vi tăng dần:

1. Test vừa viết hoặc vừa sửa để nhận phản hồi nhanh.
2. Các test trong cùng thành phần và những test liên quan đến phụ thuộc đã thay đổi.
3. Bộ test tích hợp hoặc hợp đồng có liên quan đến ranh giới bị ảnh hưởng.
4. Bộ test rộng hơn trong pipeline CI, gồm các luồng đầu cuối quan trọng theo chính sách dự án.

Nếu lỗi được phát hiện ở môi trường thật, hãy tái hiện hành vi bằng một test có thể chạy lặp lại. Khi có thể, viết test hồi quy tái hiện lỗi trước khi sửa. Sau khi sửa, giữ test đó trong bộ kiểm thử để thay đổi tương tự không âm thầm làm lỗi quay lại.

## 8. Ví dụ về một thay đổi có test bảo vệ

Giả sử nhóm cần thay đổi ngưỡng miễn phí vận chuyển từ 500.000 lên 600.000 đồng. Đây là thay đổi yêu cầu có chủ đích, nên test cũ cần được cập nhật cùng với test mới.

Trước thay đổi:

~~~java
private static final long FREE_SHIPPING_THRESHOLD = 500_000L;
~~~

Sau thay đổi:

~~~java
private static final long FREE_SHIPPING_THRESHOLD = 600_000L;
~~~

Test cần xác minh các trường hợp mới:

| Đầu vào | Kỳ vọng theo quy tắc mới |
|---:|---:|
| 599.999 | 30.000 đồng |
| 600.000 | 0 đồng |
| 600.001 | 0 đồng |

Nếu chỉ đổi hằng số mà không cập nhật test, test cũ sẽ báo rằng hành vi trước đây không còn đúng. Đây là phản hồi hữu ích: nó yêu cầu người phát triển xác nhận sự khác biệt có phải thay đổi nghiệp vụ được duyệt hay là lỗi ngoài ý muốn.

Khi yêu cầu mới đã được xác nhận, cập nhật kỳ vọng và dữ liệu test để mô tả ngưỡng 600.000. Sau đó chạy lại toàn bộ test liên quan. Những test khác vẫn phải giữ các quy tắc không đổi, chẳng hạn tổng tiền âm phải bị từ chối. Như vậy, test vừa ghi nhận hành vi mới, vừa bảo vệ các hành vi cũ không nằm trong phạm vi thay đổi.

## 9. Thực hành thiết kế một test có khả năng phát hiện thay đổi sai

Khi nhận một yêu cầu, có thể dùng quy trình sau:

1. Viết quy tắc nghiệp vụ bằng ngôn ngữ có thể quan sát, tránh mô tả chi tiết triển khai.
2. Xác định đầu vào hợp lệ, không hợp lệ và các điểm biên.
3. Dự đoán một hoặc hai cách thay đổi sai có thể xảy ra, như đảo dấu so sánh, bỏ kiểm tra null hoặc tính phí hai lần.
4. Viết test cho các trường hợp đó bằng JUnit; dùng parameterized test khi cùng một quy tắc cần nhiều dữ liệu.
5. Đảm bảo assertion kiểm tra kết quả hoặc hiệu ứng có ý nghĩa, không chỉ kiểm tra mã đã chạy qua.
6. Chạy test để quan sát Red, triển khai tối thiểu để đạt Green và refactor khi vẫn giữ test xanh.
7. Chạy lại test liên quan sau thay đổi; dùng mutation testing khi cần đánh giá sâu hơn khả năng phát hiện lỗi.
8. Giữ test hồi quy trong repository và để CI thực thi trên các thay đổi tiếp theo.

### Danh sách tự kiểm tra

- [ ] Test thể hiện một quy tắc hoặc hành vi rõ ràng.
- [ ] Dữ liệu có trường hợp thông thường và các điểm biên quan trọng.
- [ ] Assertion so sánh kết quả mong đợi với kết quả thực tế.
- [ ] Test có thể thất bại khi một thay đổi sai phổ biến được đưa vào.
- [ ] Test chạy độc lập và có kết quả lặp lại được.
- [ ] Thông báo thất bại giúp xác định điều kiện và sai lệch.
- [ ] Test liên quan được chạy lại sau khi sửa hoặc refactor.
- [ ] Lỗi đã từng gặp được tái hiện bằng test hồi quy khi phù hợp.

Một test case có giá trị khi nó biến yêu cầu thành phép kiểm tra có thể lặp lại và tạo phản hồi rõ ràng trước thay đổi sai. Kết hợp test được thiết kế quanh hành vi, dữ liệu biên và assertion đủ mạnh với chu trình Red–Green–Refactor sẽ giúp phát hiện hồi quy sớm, hiểu tác động của thay đổi và giữ mã an toàn hơn khi tiếp tục phát triển.
