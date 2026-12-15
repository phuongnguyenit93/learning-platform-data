# Tạm dùng giá trị cụ thể khi phù hợp với bước tiến hiện tại

Trong Test-Driven Development (TDD), bước Xanh (Green) yêu cầu viết phần mã đơn giản nhất để làm cho test đang thất bại chuyển sang thành công. Ở giai đoạn đầu, đôi khi một giá trị cụ thể được trả về trực tiếp là cách ngắn nhất để đáp ứng ví dụ đầu tiên. Khi có thêm test mô tả những trường hợp khác, phần mã sẽ được điều chỉnh để thể hiện quy tắc chung mà các test cùng xác nhận.

Đây là một kỹ thuật phát triển từng bước. Giá trị cụ thể có thể giúp nhóm tiến lên khi yêu cầu mới chỉ được mô tả qua một hành vi hẹp. Nó không phải giấy phép để làm test xanh bằng cách bỏ qua đầu vào, giả lập kết quả hoặc giữ một cách cài đặt sai khi đã có bằng chứng mới.

Bài học này giải thích khi nào có thể tạm dùng giá trị cụ thể trong Green, cách để các test tiếp theo dẫn dắt việc khái quát hóa, và cách nhận biết thời điểm cần chuyển từ một kết quả cố định sang quy tắc thực sự.

## 1. Mục tiêu của bước Xanh

Chu trình Red–Green–Refactor có ba bước:

1. **Red:** viết một test mô tả hành vi mong muốn và quan sát test thất bại.
2. **Green:** viết lượng mã tối thiểu để test đó thành công.
3. **Refactor:** cải thiện cấu trúc và tên gọi trong khi giữ toàn bộ test liên quan ở trạng thái thành công.

Green tập trung vào việc đáp ứng bằng chứng hiện có. Khi mới có một test, ta chưa nhất thiết biết cấu trúc tổng quát tốt nhất. Viết một thuật toán tổng quát trước khi có ví dụ đủ rõ có thể khiến mã phức tạp hơn yêu cầu và làm chậm phản hồi.

Ví dụ, test đầu tiên chỉ yêu cầu chính sách vận chuyển trả về 30.000 đồng cho một đơn hàng nhỏ. Nếu chưa có quy tắc nào khác được nêu, cách triển khai ngắn nhất có thể là trả về 30.000 đồng. Test tiếp theo có thể yêu cầu miễn phí vận chuyển tại một ngưỡng; lúc đó phần cài đặt cố định không còn đáp ứng được và cần thay đổi.

Điều quan trọng là **mỗi test mới phải có quyền làm lộ ra giới hạn của phần mã hiện tại**. Người phát triển dùng bằng chứng đó để thêm hành vi, thay vì đoán trước mọi trường hợp có thể xảy ra.

## 2. Ví dụ: bắt đầu bằng một giá trị cụ thể

Giả sử yêu cầu ban đầu của cửa hàng là: một đơn hàng nhỏ phải chịu phí vận chuyển 30.000 đồng. Ta chưa có thông tin về miễn phí vận chuyển, các mức phí khác hoặc trường hợp dữ liệu âm.

Viết test đầu tiên bằng JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Test
    void returnsStandardFeeForSmallOrder() {
        assertEquals(30_000L, policy.feeFor(100_000L));
    }
}
~~~

Test chưa biên dịch hoặc thất bại vì lớp và phương thức chưa tồn tại. Đây là Red. Để làm test thành công, có thể viết phần cài đặt rất nhỏ:

~~~java
public final class ShippingFeePolicy {
    public long feeFor(long subtotal) {
        return 30_000L;
    }
}
~~~

Với duy nhất hành vi đã được yêu cầu và kiểm tra, giá trị 30.000 đồng đáp ứng test. Đây là Green. Ta chưa cần thêm cấu hình, interface, bảng giá hay một hệ thống quy tắc chưa có yêu cầu hỗ trợ.

Tuy nhiên, phần cài đặt này chỉ đáp ứng bằng chứng hiện tại. Nó không chứng minh rằng mọi đơn hàng đều phải trả 30.000 đồng. Khi test tiếp theo mô tả hành vi khác, mã phải được điều chỉnh.

## 3. Để test tiếp theo dẫn dắt việc khái quát hóa

Giả sử nghiệp vụ được làm rõ: đơn từ 500.000 đồng trở lên được miễn phí vận chuyển. Viết test cho đúng điểm ngưỡng:

~~~java
@Test
void grantsFreeShippingAtThreshold() {
    assertEquals(0L, policy.feeFor(500_000L));
}
~~~

Test mới thất bại với phần cài đặt trả về 30.000 đồng cho mọi đầu vào. Lúc này, một kết quả cố định không còn đủ. Ta cần biểu diễn sự khác nhau giữa hai miền đầu vào:

~~~java
public final class ShippingFeePolicy {
    private static final long FREE_SHIPPING_THRESHOLD = 500_000L;
    private static final long STANDARD_FEE = 30_000L;

    public long feeFor(long subtotal) {
        if (subtotal >= FREE_SHIPPING_THRESHOLD) {
            return 0L;
        }
        return STANDARD_FEE;
    }
}
~~~

Phần mã mới làm cả hai test thành công. Ta đã đi từ một kết quả cố định đến một điều kiện nghiệp vụ vì test mới buộc phải làm như vậy.

Tiếp theo, bổ sung test cho trường hợp ngay dưới ngưỡng:

~~~java
@Test
void chargesStandardFeeBelowThreshold() {
    assertEquals(30_000L, policy.feeFor(499_999L));
}
~~~

Và trường hợp ngay trên ngưỡng:

~~~java
@Test
void grantsFreeShippingAboveThreshold() {
    assertEquals(0L, policy.feeFor(500_001L));
}
~~~

Hai test này giúp xác nhận ranh giới của điều kiện. Nếu vô tình đổi toán tử **>=** thành **>**, test tại đúng 500.000 đồng sẽ thất bại. Nếu đổi thành **<=**, test phía trên ngưỡng sẽ phát hiện sai lệch.

Cuối cùng, quy tắc dữ liệu đầu vào được bổ sung: tổng tiền âm không hợp lệ.

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void rejectsNegativeSubtotal() {
    assertThrows(
        IllegalArgumentException.class,
        () -> policy.feeFor(-1L)
    );
}
~~~

Phần cài đặt được mở rộng để đáp ứng yêu cầu mới:

~~~java
public final class ShippingFeePolicy {
    private static final long FREE_SHIPPING_THRESHOLD = 500_000L;
    private static final long STANDARD_FEE = 30_000L;

    public long feeFor(long subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("subtotal must not be negative");
        }
        if (subtotal >= FREE_SHIPPING_THRESHOLD) {
            return 0L;
        }
        return STANDARD_FEE;
    }
}
~~~

Mỗi bước bổ sung một hành vi có thể quan sát và khiến phần mã phát triển theo nhu cầu thật. Ta không cần viết trước một bộ quy tắc phức tạp khi chưa có test hoặc yêu cầu chứng minh nó cần thiết.

## 4. Giá trị cụ thể có thể là gì?

Trong bước Green, “giá trị cụ thể” có thể là một số, một chuỗi, một đối tượng kết quả đơn giản hoặc một phản hồi được định trước. Ví dụ:

| Hành vi đang được kiểm tra | Cách triển khai tối thiểu có thể phù hợp |
|---|---|
| Một lời gọi trả về thông báo mặc định đã quy định | Trả về chuỗi thông báo đó |
| Một phép tính đầu tiên có một bộ đầu vào duy nhất | Trả về kết quả đã được test xác nhận, rồi bổ sung test cho đầu vào khác |
| Một chính sách hiện mới có một mức phí | Trả về mức phí cụ thể đó |
| Một adapter đang được kiểm tra với một phản hồi giả định | Dùng stub trả về phản hồi đã định trước trong test |

Không phải mọi giá trị cụ thể đều là mã tạm. Một hằng số như **STANDARD_FEE** có thể là quy tắc nghiệp vụ ổn định và nên được đặt tên để tránh số ma thuật. Một stub trong test cũng có thể trả về giá trị cố định vì mục đích của test là kiểm tra thành phần gọi stub. Cần phân biệt những trường hợp đó với việc viết cứng kết quả trong mã sản xuất chỉ để qua một test.

### Giá trị cố định trong mã sản xuất và test double

Test double là đối tượng thay thế phụ thuộc trong môi trường kiểm thử. Stub trả về dữ liệu được định trước để kiểm soát tình huống test. Ví dụ, khi kiểm tra dịch vụ đặt hàng, stub cổng thanh toán có thể luôn trả về kết quả “đã chấp thuận”. Giá trị cố định ở đây nằm trong test double, giúp test tập trung vào cách dịch vụ đặt hàng xử lý phản hồi.

~~~java
PaymentGateway gateway = request ->
    new PaymentResult("payment-1", PaymentStatus.APPROVED);
~~~

Giá trị cố định trong test double là chủ ý của kịch bản kiểm thử. Nó không khẳng định mọi giao dịch thật đều được chấp thuận. Ngược lại, nếu mã sản xuất luôn trả về **APPROVED** bất kể yêu cầu, đó là hành vi sai và có thể gây hậu quả nghiêm trọng.

## 5. Khi nào nên tạm dùng giá trị cụ thể?

Có thể cân nhắc cách làm này khi tất cả điều kiện sau phù hợp:

- Test hiện tại mô tả một hành vi hẹp, rõ ràng và chỉ có một kết quả cần đáp ứng.
- Chưa có test hoặc yêu cầu nào buộc phần cài đặt phải phân biệt nhiều đầu vào.
- Giá trị trả về trực tiếp là cách đơn giản nhất để xác nhận vòng Red–Green đang hoạt động.
- Có thể bổ sung test tiếp theo để kiểm tra giới hạn của cách triển khai hiện tại.
- Giá trị đó không bỏ qua kiểm tra an toàn, quyền truy cập, xác thực hoặc quy tắc dữ liệu đã được biết.

Ví dụ, trong bài tập TDD nhỏ về một hàm định dạng thông báo, test đầu tiên chỉ xác minh thông báo mặc định. Trả về đúng chuỗi đã yêu cầu có thể là một bước Green hợp lý. Khi test mới yêu cầu chèn tên người dùng hoặc xử lý ngôn ngữ khác, mã phải được tổng quát hóa theo hành vi mới.

### Khi nào cần tổng quát hóa ngay?

Nếu yêu cầu đã nêu quy tắc cho nhiều đầu vào, hoặc các test hiện có đã bao phủ nhiều trường hợp khác nhau, hãy viết logic thể hiện quy tắc đó. Không nên cố giữ một kết quả cố định khi bằng chứng đã cho thấy nó sai.

| Tình huống | Quyết định phù hợp |
|---|---|
| Chỉ có một ví dụ cụ thể và chưa có quy tắc tổng quát | Có thể bắt đầu bằng kết quả cụ thể |
| Có hai ví dụ cho kết quả khác nhau theo điều kiện | Viết điều kiện phân nhánh |
| Có nhiều test chứng minh một công thức hoặc thuật toán | Cài đặt quy tắc chung mà test xác nhận |
| Yêu cầu đã xác định miền hợp lệ và trường hợp biên | Xử lý các miền và biên đó ngay trong phạm vi yêu cầu |
| Hành vi liên quan đến bảo mật, phân quyền hoặc tiền giao dịch | Không dùng kết quả cố định để bỏ qua quy tắc đã biết |

Một nguyên tắc hữu ích là không tạo ra tính tổng quát chưa được yêu cầu, nhưng cũng không phớt lờ tính tổng quát đã được yêu cầu.

## 6. Phân biệt Green tối thiểu với “làm cho test xanh bằng mọi giá”

Green không có nghĩa là bất kỳ cách nào khiến assertion hiện tại thành công đều được chấp nhận. Phần cài đặt phải đáp ứng ý nghĩa của yêu cầu và phải có khả năng tiến hóa khi có test mới.

Những cách làm dưới đây không phải là Green đúng nghĩa:

- Sửa expected value trong test chỉ để khớp với kết quả sai của mã.
- Xóa assertion hoặc bỏ test đang thất bại mà không xác minh yêu cầu thay đổi.
- Bỏ qua tham số đầu vào khi test đã chứng minh tham số đó ảnh hưởng đến kết quả.
- Trả về kết quả thành công cố định cho mọi giao dịch, kể cả khi test hoặc yêu cầu đòi hỏi xử lý lỗi.
- Dùng mock để thay thế chính logic đang cần được kiểm tra.
- Thêm nhánh đặc biệt chỉ nhận diện dữ liệu của test, thay vì thực hiện quy tắc nghiệp vụ.

Ví dụ, nếu test yêu cầu **feeFor(100_000)** trả về 30.000 và **feeFor(500_000)** trả về 0, triển khai chỉ trả về 30.000 không còn là Green sau khi test thứ hai xuất hiện. Tương tự, viết **if (subtotal == 100_000) return 30_000; if (subtotal == 500_000) return 0;** có thể làm hai ví dụ cụ thể qua test nhưng không thể hiện quy tắc miễn phí từ ngưỡng trở lên. Test cho 600.000 hoặc 500.001 sẽ bộc lộ vấn đề.

Hãy hướng tới hành vi nghiệp vụ có thể giải thích, thay vì mã được thiết kế để nhận diện riêng các đầu vào trong bộ test.

## 7. Từ giá trị cụ thể đến mã dễ bảo trì

Khi test đã buộc phải khái quát hóa, hãy cải thiện cấu trúc ở bước Refactor. Với ví dụ phí vận chuyển, có thể:

- Đặt ngưỡng và phí tiêu chuẩn thành hằng số có tên.
- Dùng kiểu dữ liệu phù hợp với miền tiền tệ; tránh số thực dấu phẩy động cho phép tính tiền.
- Tách việc xác thực đầu vào nếu quy tắc kiểm tra được dùng ở nhiều nơi.
- Giữ phương thức ngắn và để tên thể hiện ý nghĩa nghiệp vụ.
- Không thêm interface, factory hoặc cấu hình chỉ vì có thể sẽ cần trong tương lai.

Ví dụ sau vẫn giữ nguyên hành vi đã được test xác nhận, đồng thời đặt tên cho các giá trị nghiệp vụ:

~~~java
public final class ShippingFeePolicy {
    private static final long FREE_SHIPPING_THRESHOLD = 500_000L;
    private static final long STANDARD_SHIPPING_FEE = 30_000L;

    public long feeFor(long subtotal) {
        validateSubtotal(subtotal);
        return qualifiesForFreeShipping(subtotal)
            ? 0L
            : STANDARD_SHIPPING_FEE;
    }

    private void validateSubtotal(long subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("subtotal must not be negative");
        }
    }

    private boolean qualifiesForFreeShipping(long subtotal) {
        return subtotal >= FREE_SHIPPING_THRESHOLD;
    }
}
~~~

Việc tách phương thức chỉ hữu ích nếu làm rõ ý nghĩa hoặc giảm sự lặp lại trong ngữ cảnh thực tế. Với một lớp rất nhỏ, phiên bản đơn giản hơn có thể dễ đọc hơn. Refactor là cải thiện thiết kế dựa trên nhu cầu hiện tại, không phải thêm cấu trúc theo khuôn mẫu.

## 8. Một vòng làm việc cụ thể trong JUnit

Khi thực hành TDD cho một hành vi mới, có thể làm theo trình tự:

1. Viết một test nhỏ mô tả kết quả mong muốn bằng tên rõ ràng.
2. Chạy test và xác nhận thất bại vì lý do phù hợp.
3. Viết phần cài đặt nhỏ nhất đáp ứng test. Nếu chỉ có một hành vi cụ thể, một giá trị cố định có thể đủ.
4. Chạy lại test và xác nhận Green.
5. Thêm test cho đầu vào hoặc kết quả khác để kiểm tra giả định của phần mã hiện tại.
6. Khi test mới làm lộ ra quy tắc tổng quát, cập nhật mã để đáp ứng toàn bộ test.
7. Chạy lại các test liên quan, sau đó refactor mà không đổi hành vi.

Ví dụ phí vận chuyển có thể phát triển theo bảng:

| Lượt | Test mới | Phản hồi của mã | Hướng thay đổi |
|---|---|---|---|
| 1 | Đơn nhỏ trả phí 30.000 | Giá trị cố định đủ đáp ứng | Trả về 30.000 |
| 2 | Đơn đúng ngưỡng được miễn phí | Test thất bại | Thêm điều kiện theo ngưỡng |
| 3 | Đơn dưới và trên ngưỡng | Xác nhận ranh giới | Giữ toán tử và hằng số chính xác |
| 4 | Tổng tiền âm bị từ chối | Test thất bại nếu chưa xác thực | Thêm kiểm tra đầu vào |
| 5 | Refactor tên và tách quy tắc | Test phải tiếp tục xanh | Cải thiện cấu trúc, không đổi hành vi |

Với mỗi lượt, chỉ thêm đủ mã để đáp ứng hành vi đã mô tả. Nếu một test mới thất bại, đọc đầu vào, expected, actual và stack trace để xác định phần nào cần thay đổi. Không sửa test chỉ để che đi một sai lệch chưa được giải thích.

## 9. Các câu hỏi tự kiểm tra

- Tôi đang đáp ứng hành vi nào được mô tả trong test hiện tại?
- Giá trị cụ thể có thực sự là cách đơn giản nhất để đáp ứng hành vi đó không?
- Đã có test hoặc yêu cầu nào chứng minh rằng kết quả phải khác theo đầu vào chưa?
- Tôi có đang bỏ qua một quy tắc nghiệp vụ hoặc trường hợp biên đã biết không?
- Test tiếp theo nào có thể kiểm tra giả định mà phần mã hiện tại đang dựa vào?
- Khi cần khái quát hóa, phần mã có thể diễn đạt quy tắc rõ ràng và dễ đọc không?
- Sau refactor, toàn bộ test liên quan có tiếp tục thành công không?

Trong bước Xanh, tạm dùng một giá trị cụ thể có thể là lựa chọn hợp lý khi nó đáp ứng đúng hành vi nhỏ đang được kiểm tra. Khi test mới cung cấp bằng chứng rằng hành vi phụ thuộc vào điều kiện hoặc nhiều đầu vào, hãy mở rộng phần cài đặt theo quy tắc đó. Cách làm này giữ vòng phản hồi TDD ngắn, tránh xây dựng quá sớm và giúp thiết kế phát triển dựa trên yêu cầu thực tế.
