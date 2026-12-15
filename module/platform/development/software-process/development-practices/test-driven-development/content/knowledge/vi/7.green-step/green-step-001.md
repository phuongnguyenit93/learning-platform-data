# Viết phần triển khai nhỏ nhất đủ đáp ứng ca mới và các ca trước

Trong Test-Driven Development (TDD), bước Green bắt đầu sau khi một kiểm thử mới đã chạy đỏ vì hành vi cần thiết chưa được đáp ứng. Mục tiêu của bước này là viết phần mã sản phẩm nhỏ nhất nhưng đúng về mặt hành vi để kiểm thử mới chuyển xanh, đồng thời tất cả kiểm thử đã có tiếp tục xanh. Sau đó, bước Refactor mới tập trung cải thiện cấu trúc trong khi giữ nguyên kết quả đã được xác nhận.

“Nhỏ nhất” ở đây nói đến phạm vi giải pháp cần thiết cho hợp đồng hiện tại. Nó không có nghĩa là viết mã tùy tiện, hardcode dữ liệu của một test hoặc bỏ qua các trường hợp mà yêu cầu đã nêu. Một triển khai Green tốt giải quyết quy tắc chung được thể hiện qua các ví dụ, không chỉ làm cho một đầu vào duy nhất trả về đúng kết quả. Bộ kiểm thử mới và cũ cùng nhau tạo ranh giới cho phần triển khai.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích mục tiêu của bước Green trong chu trình Red–Green–Refactor.
- Phân biệt triển khai tối thiểu với cách viết mã chỉ để chiều theo một test.
- Mở rộng mã từng bước khi thêm ca kiểm thử mà vẫn giữ các ca trước đạt.
- Dùng JUnit để xác nhận cả kiểm thử mới lẫn kiểm thử hồi quy.
- Nhận biết khi nào cần thay đổi mã, khi nào hành vi đã được hỗ trợ và khi nào cần xem lại chính kiểm thử.
- Tránh đưa vào bước Green những abstraction hoặc tính năng chưa được yêu cầu.

## 1. Mục tiêu của bước Green

Một vòng TDD thường có ba phần:

1. **Red:** viết một ví dụ mô tả hành vi cần có và chạy nó để xác nhận kiểm thử thất bại vì hành vi chưa được triển khai.
2. **Green:** viết phần triển khai tối thiểu để kiểm thử mới đạt, đồng thời giữ các kiểm thử trước đó đạt.
3. **Refactor:** cải thiện cấu trúc, tên gọi và cách tổ chức mã mà không thay đổi hành vi đã được kiểm chứng.

Ở bước Green, câu hỏi chính là: “Cần thay đổi ít nhất những gì trong mã sản phẩm để tất cả ví dụ hiện tại đúng?”. Phạm vi gồm cả ca mới và các ca trước, vì một thay đổi làm test mới xanh nhưng phá một quy tắc đã có thì chưa hoàn thành Green.

Ví dụ, nếu hệ thống tính phí giao hàng, test mới có thể yêu cầu miễn phí tại ngưỡng 500.000 đồng. Một điều kiện mới có thể làm test đó đạt, nhưng nếu các đơn dưới ngưỡng trước đây cũng bị miễn phí thì triển khai đã làm hỏng hành vi cũ. Vì vậy, Green luôn là trạng thái của tập kiểm thử liên quan, không chỉ của test vừa viết.

## 2. “Tối thiểu” có nghĩa là gì?

Một triển khai tối thiểu cần đáp ứng đồng thời các yêu cầu sau:

- **Đúng hợp đồng:** kết quả phù hợp với yêu cầu và ví dụ kiểm thử đã thống nhất.
- **Đủ tổng quát:** xử lý quy tắc được mô tả, không chỉ một giá trị cụ thể trong test.
- **Không phá hành vi cũ:** tất cả ca kiểm thử trước đó tiếp tục đạt.
- **Không mở rộng tùy tiện:** chưa thêm cấu hình, abstraction, tối ưu hóa hoặc tính năng chưa cần thiết.
- **Có thể đọc và sửa tiếp:** mã đủ rõ để phát triển ở vòng tiếp theo.

Hãy phân biệt ba cách làm:

| Cách làm | Đặc điểm | Đánh giá |
|---|---|---|
| Triển khai tối thiểu | Thêm đúng quy tắc cần thiết, xử lý được các ví dụ đã xác nhận | Phù hợp với Green |
| Hardcode theo test | So sánh đầu vào với đúng giá trị của một test rồi trả về kết quả đã biết | Chỉ làm test hiện tại xanh, không thực hiện quy tắc chung |
| Thiết kế quá sớm | Tạo framework, nhiều tầng abstraction hoặc tùy chọn chưa có yêu cầu | Làm tăng phạm vi và chi phí mà chưa có bằng chứng cần thiết |

Ví dụ, nếu yêu cầu nói “đơn dưới ngưỡng chịu phí tiêu chuẩn, đơn từ ngưỡng trở lên được miễn phí”, mã kiểm tra một ngưỡng là cần thiết. Viết riêng nhánh cho `500000` rồi xử lý các số khác tùy tiện là hardcode. Ngược lại, tạo hệ thống chính sách phí đa vùng, plugin và bộ cấu hình động khi mới có một quy tắc cố định là thiết kế quá sớm.

## 3. Quy trình thực hiện Green

Khi một test vừa chạy đỏ, thực hiện lần lượt:

### Bước 1: Xác nhận nguyên nhân Red

Đọc thông báo thất bại và xác nhận test đã được biên dịch, discovery và thực thi. Với lỗi assertion, kiểm tra giá trị thực tế và kỳ vọng. Với ngoại lệ, xác định ngoại lệ có phải kết quả đang mong đợi hay do fixture hoặc môi trường.

Một lỗi biên dịch, thiếu dependency, sai cấu hình JUnit hoặc dịch vụ kiểm thử chưa khởi động không chứng minh hành vi nghiệp vụ đang thiếu. Hãy khắc phục điều kiện chạy hoặc lỗi trong test trước khi dùng kết quả đó để dẫn dắt triển khai.

### Bước 2: Xác định quy tắc cần thêm

Viết lại bằng một câu: với đầu vào và điều kiện nào, hệ thống cần trả về kết quả gì? Đối chiếu với các ca đã có để biết quy tắc mới bổ sung nhánh, mở rộng miền dữ liệu hay thay đổi một hợp đồng cũ.

Nếu test mới mâu thuẫn với test cũ, dừng lại để xác minh yêu cầu. Có thể quy tắc đã thay đổi, hoặc một trong hai test mô tả sai hợp đồng. Không tự ý xóa test cũ chỉ để giảm số lỗi.

### Bước 3: Chọn thay đổi nhỏ nhất trong mã sản phẩm

Tìm nơi chịu trách nhiệm cho hành vi và thay đổi tại ranh giới phù hợp. Ưu tiên tận dụng cấu trúc hiện có. Chỉ thêm một lớp, phương thức hoặc phụ thuộc mới khi nó giúp thực hiện quy tắc cần thiết hoặc làm cho hành vi có thể kiểm tra được.

### Bước 4: Chạy test mới và toàn bộ test liên quan

Chạy test mới để nhận phản hồi nhanh, sau đó chạy lớp test hoặc nhóm test có liên quan. Khi phạm vi thay đổi đủ lớn, chạy bộ kiểm thử rộng hơn theo quy trình dự án. Kiểm tra rằng không có test cũ nào bị hỏng.

### Bước 5: Dừng khi tập kiểm thử liên quan xanh

Khi test mới và các test trước đều đạt, bước Green đã hoàn thành. Ghi nhận trạng thái này rồi chuyển sang Refactor nếu cần. Không tiếp tục thêm tính năng khác vào cùng bước chỉ vì đang mở file đó.

## 4. Ví dụ từng bước với JUnit 5

Xét quy tắc tính phí giao hàng:

- Tổng tiền hàng dưới 500.000 đồng: phí giao hàng là 30.000 đồng.
- Tổng tiền hàng từ 500.000 đồng trở lên: phí giao hàng bằng 0 đồng.
- Tổng tiền hàng âm: đầu vào bị từ chối bằng `IllegalArgumentException`.

Các ví dụ dùng `BigDecimal` để biểu diễn tiền và JUnit 5 để kiểm thử.

### Ca đầu tiên: phí tiêu chuẩn dưới ngưỡng

Kiểm thử:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class ShippingFeeCalculatorTest {
    @Test
    void chargesStandardFeeBelowThreshold() {
        ShippingFeeCalculator calculator = new ShippingFeeCalculator();

        BigDecimal fee = calculator.calculate(new BigDecimal("100000"));

        assertEquals(0, fee.compareTo(new BigDecimal("30000")));
    }
}
```

Khi chưa có triển khai, test này có thể đỏ vì lớp hoặc phương thức chưa tồn tại. Sau khi tạo khung cần thiết, chạy lại và xác nhận test thất bại vì kết quả chưa đúng.

Phần Green nhỏ nhất cho ca hiện tại có thể là:

```java
import java.math.BigDecimal;

public class ShippingFeeCalculator {
    public BigDecimal calculate(BigDecimal subtotal) {
        return new BigDecimal("30000");
    }
}
```

Đây là bước đầu để đáp ứng ví dụ phí tiêu chuẩn. Khi chỉ có một ca, chưa có bằng chứng nào yêu cầu nhánh miễn phí. Tiếp theo, ta thêm ví dụ mới để làm rõ quy tắc tại ngưỡng.

### Ca mới: miễn phí tại đúng ngưỡng

Thêm test:

```java
@Test
void waivesFeeAtThreshold() {
    ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    BigDecimal fee = calculator.calculate(new BigDecimal("500000"));

    assertEquals(0, fee.compareTo(BigDecimal.ZERO));
}
```

Test mới sẽ đỏ với triển khai hiện tại vì phương thức luôn trả về 30.000 đồng. Quy tắc cần thêm là: nếu tổng tiền đạt hoặc vượt ngưỡng, trả về 0 đồng. Phần triển khai cập nhật:

```java
import java.math.BigDecimal;

public class ShippingFeeCalculator {
    private static final BigDecimal FREE_SHIPPING_THRESHOLD =
            new BigDecimal("500000");
    private static final BigDecimal STANDARD_FEE =
            new BigDecimal("30000");

    public BigDecimal calculate(BigDecimal subtotal) {
        if (subtotal.compareTo(FREE_SHIPPING_THRESHOLD) >= 0) {
            return BigDecimal.ZERO;
        }

        return STANDARD_FEE;
    }
}
```

Sau thay đổi, chạy cả `chargesStandardFeeBelowThreshold` và `waivesFeeAtThreshold`. Ca đầu phải tiếp tục xanh; ca mới cũng phải xanh. Nếu chỉ chạy test mới, ta có thể bỏ sót việc điều kiện miễn phí áp dụng nhầm cho mọi đơn.

### Ca mới: miễn phí trên ngưỡng

Thêm ví dụ với tổng tiền 500.001 đồng:

```java
@Test
void waivesFeeAboveThreshold() {
    ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    BigDecimal fee = calculator.calculate(new BigDecimal("500001"));

    assertEquals(0, fee.compareTo(BigDecimal.ZERO));
}
```

Với triển khai hiện tại, test này đã đạt mà không cần sửa mã. Điều đó hoàn toàn hợp lệ: Green không yêu cầu phải thay đổi mã cho mọi test mới. Một kiểm thử mới có thể xác nhận rằng quy tắc đã triển khai vốn hỗ trợ thêm trường hợp đó. Hãy chắc chắn test thật sự được thực thi và assertion kiểm tra đúng kết quả.

### Ca mới: từ chối tổng tiền âm

Thêm test:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void rejectsNegativeSubtotal() {
    ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    assertThrows(
            IllegalArgumentException.class,
            () -> calculator.calculate(new BigDecimal("-1")));
}
```

Test này đỏ vì triển khai hiện tại xem số âm như một tổng tiền dưới ngưỡng và trả về phí tiêu chuẩn. Thêm xác thực đầu vào trước khi áp dụng quy tắc ngưỡng:

```java
import java.math.BigDecimal;

public class ShippingFeeCalculator {
    private static final BigDecimal FREE_SHIPPING_THRESHOLD =
            new BigDecimal("500000");
    private static final BigDecimal STANDARD_FEE =
            new BigDecimal("30000");

    public BigDecimal calculate(BigDecimal subtotal) {
        if (subtotal.signum() < 0) {
            throw new IllegalArgumentException("Subtotal must not be negative");
        }

        if (subtotal.compareTo(FREE_SHIPPING_THRESHOLD) >= 0) {
            return BigDecimal.ZERO;
        }

        return STANDARD_FEE;
    }
}
```

Chạy lại toàn bộ bốn test: dưới ngưỡng, tại ngưỡng, trên ngưỡng và đầu vào âm. Tập kiểm thử phải xanh trước khi chuyển sang Refactor. Việc kiểm tra `signum()` và `compareTo()` phù hợp với `BigDecimal`; không dùng `equals()` để so sánh tiền khi scale có thể khác nhau.

## 5. Dùng các ca trước làm hàng rào hồi quy

Mỗi test đã xanh là một ví dụ về hành vi cần giữ. Khi thêm nhánh mới, các ca trước đóng vai trò hàng rào hồi quy. Hãy chạy chúng sau mỗi thay đổi có thể ảnh hưởng đến kết quả.

Ví dụ, nếu đổi điều kiện `>=` thành `>`, ca tại đúng 500.000 đồng sẽ thất bại. Nếu xóa kiểm tra số âm, ca đầu vào âm sẽ thất bại. Nếu đổi phí tiêu chuẩn thành 0, ca dưới ngưỡng sẽ thất bại. Các test khác nhau giúp phát hiện những cách triển khai sai khác nhau.

### Chọn thứ tự chạy phù hợp

Trong lúc phát triển, có thể chạy test vừa thêm trước để nhận phản hồi nhanh, sau đó chạy cả lớp test liên quan. Ví dụ với Gradle và JUnit Platform:

```bash
./gradlew test --tests '*ShippingFeeCalculatorTest'
```

Lệnh chỉ là ví dụ; dùng tên task và cách chọn test phù hợp với dự án. Khi thay đổi chạm nhiều thành phần, cần chạy phạm vi kiểm thử rộng hơn. Báo cáo phải nói rõ đã chạy test đơn lẻ, lớp test hay toàn bộ suite.

### Khi test cũ thất bại

Đừng lập tức sửa hoặc xóa test cũ. Hãy xác định:

1. Thay đổi mới có vô tình làm sai quy tắc trước không?
2. Test cũ có còn phản ánh yêu cầu hiện tại không?
3. Test có phụ thuộc vào fixture, dữ liệu hoặc môi trường thay đổi không?
4. Có một quy tắc chung cần được triển khai ở vị trí khác không?

Nếu yêu cầu đã thay đổi, cập nhật test theo quyết định nghiệp vụ được xác nhận. Nếu mã mới làm hỏng hành vi cũ, sửa mã. Nếu test sai, sửa test với lý do rõ ràng và giữ lại bằng chứng về hợp đồng thực tế.

## 6. Tránh triển khai chỉ để chiều theo một test

Một test riêng lẻ thường chỉ quan sát một vài điểm trong không gian đầu vào. Nếu viết mã chỉ để khớp đúng điểm đó, triển khai có thể không đáp ứng quy tắc tổng quát. Đây là lý do TDD bổ sung ví dụ dần dần và yêu cầu giữ tất cả ví dụ trước đó xanh.

Những dấu hiệu của triển khai quá khớp với test:

- So sánh đầu vào với đúng hằng số xuất hiện trong test rồi trả về kết quả cố định.
- Thêm nhánh riêng cho từng tên test hoặc từng dữ liệu mẫu.
- Trả về giá trị mong đợi mà không dựa trên quy tắc nghiệp vụ.
- Dùng mock hoặc stub để làm test xanh dù hành vi của thành phần đang kiểm tra chưa đúng.
- Bỏ qua các đầu vào khác đã nằm trong hợp đồng.

Ví dụ không tốt:

```java
public BigDecimal calculate(BigDecimal subtotal) {
    if (subtotal.compareTo(new BigDecimal("500000")) == 0) {
        return BigDecimal.ZERO;
    }

    if (subtotal.compareTo(new BigDecimal("100000")) == 0) {
        return new BigDecimal("30000");
    }

    return BigDecimal.ZERO;
}
```

Mã này khớp hai đầu vào mẫu nhưng không diễn tả quy tắc “dưới ngưỡng chịu phí tiêu chuẩn”. Tổng tiền 200.000 đồng lại được miễn phí sai. Triển khai đúng cần thể hiện quan hệ giữa đầu vào và ngưỡng, như điều kiện `subtotal.compareTo(FREE_SHIPPING_THRESHOLD) >= 0` trong ví dụ trước.

### Dùng thêm ví dụ để kiểm tra khái quát hóa

Khi một test có thể được làm xanh bằng nhiều cách, hãy thêm ví dụ phân biệt những cách triển khai đó. Với phí giao hàng, ba điểm dưới, tại và trên ngưỡng giúp phân biệt `>`, `>=` và một nhánh hardcode. Với dữ liệu danh sách, thêm một phần tử thứ hai có thể phát hiện mã chỉ xử lý phần tử đầu tiên.

Không cần thêm hàng trăm test ngẫu nhiên. Chọn ví dụ có khả năng phát hiện một cách triển khai sai cụ thể, ưu tiên các ranh giới và quy tắc có rủi ro cao.

## 7. Không mở rộng quá mức trong bước Green

Green tập trung làm cho tập kiểm thử hiện tại đạt. Tránh đưa vào những thay đổi không cần thiết cho hành vi vừa chọn:

- Tạo abstraction tổng quát khi chỉ có một trường hợp sử dụng và chưa có yêu cầu biến thiên.
- Thêm cấu hình cho ngưỡng hoặc phí nếu chính sách hiện tại cố định và chưa cần cấu hình.
- Tối ưu hiệu năng khi chưa có vấn đề đo được.
- Tái cấu trúc nhiều lớp cùng lúc trước khi có trạng thái xanh ổn định.
- Thêm xử lý ngoại lệ hoặc validation chưa có trong hợp đồng.

Tuy vậy, không nên dùng “tối thiểu” làm lý do bỏ qua yêu cầu đã biết. Nếu yêu cầu quy định đầu vào âm phải bị từ chối, kiểm tra đó thuộc phạm vi Green ngay khi có test cho hành vi ấy. Nếu hệ thống cần xử lý `null`, hãy làm rõ hợp đồng và viết test trước khi thêm cách xử lý.

Một quy tắc hữu ích là: chỉ thêm phần mã cần để thực hiện hành vi đã mô tả và giữ các hành vi cũ; để các cải tiến cấu trúc rộng hơn cho Refactor sau khi có trạng thái xanh.

## 8. Khi nào Green hoàn tất?

Green hoàn tất khi tất cả điều kiện sau được đáp ứng:

- Test mới đã được thực thi và đạt.
- Các test trước đó trong phạm vi liên quan tiếp tục đạt.
- Không còn lỗi biên dịch, discovery hoặc setup bị nhầm với kết quả test.
- Mã thể hiện quy tắc cần thiết thay vì hardcode theo dữ liệu mẫu.
- Không có thay đổi ngoài phạm vi cần thiết cho hành vi hiện tại.
- Kết quả chạy có thể tái hiện trong môi trường kiểm thử của dự án.

Khi test mới đã xanh ngay sau khi viết mà không cần thay đổi mã, hãy xác nhận đó là hành vi vốn đã được hỗ trợ và test có thực sự kiểm tra điều mong muốn. Khi mọi điều kiện đều đúng, không cần tạo một thay đổi giả tạo chỉ để có vẻ như đã làm việc trong bước Green.

Nếu test mới và test cũ không thể cùng xanh, có thể yêu cầu chưa nhất quán. Hãy tạm dừng để xác minh quy tắc trước khi tiếp tục. Đừng sửa test cũ theo suy đoán hoặc thêm điều kiện đặc biệt vào mã để che mâu thuẫn.

## 9. Chuyển từ Green sang Refactor

Sau khi tất cả test liên quan xanh, hãy xem lại mã để tìm cơ hội cải thiện:

- Tên hằng số, phương thức và biến có diễn tả đúng ý nghĩa nghiệp vụ không?
- Có logic trùng lặp cần gom lại không?
- Một phương thức có đang đảm nhiệm nhiều trách nhiệm không?
- Quy tắc có nằm ở nơi phù hợp với trách nhiệm của thành phần không?
- Có thể làm cho phụ thuộc dễ kiểm soát và kiểm thử hơn không?

Refactor nên được thực hiện theo bước nhỏ. Sau mỗi thay đổi, chạy lại test để xác nhận hành vi không đổi. Nếu test thất bại, điều tra xem cấu trúc mới có làm đổi hành vi hay test đang phụ thuộc vào chi tiết cài đặt. Khi cần thêm một hành vi mới, quay lại Red với một ví dụ mới thay vì lén đưa tính năng đó vào Refactor.

## 10. Các sai lầm thường gặp ở bước Green

- **Chỉ chạy test mới:** bỏ sót hồi quy ở các ca trước. Chạy test mới và toàn bộ test liên quan.
- **Viết mã hardcode:** khớp đúng dữ liệu của test nhưng không thực hiện quy tắc tổng quát. Dùng ví dụ phân biệt và triển khai theo quan hệ nghiệp vụ.
- **Thêm quá nhiều tính năng:** làm phạm vi thay đổi lớn và khó biết phần nào tạo ra lỗi. Giới hạn mã vào hành vi hiện tại.
- **Refactor quá sớm:** thay đổi cấu trúc rộng khi chưa có trạng thái xanh ổn định. Hoàn tất Green trước rồi cải thiện thiết kế.
- **Sửa test để khớp mã:** làm mất giá trị đặc tả của test. Chỉ sửa test khi yêu cầu hoặc chính ví dụ đã được xác nhận là sai.
- **Bỏ qua lỗi môi trường:** nhầm lỗi setup hoặc discovery thành Red. Xác nhận test thực sự chạy trước khi triển khai.
- **Cố tạo thay đổi dù test đã đạt:** một test mới có thể xác nhận hành vi vốn đã được hỗ trợ. Không cần thay đổi mã nếu không có quy tắc nào còn thiếu.
- **Không kiểm tra trường hợp biên đã biết:** nếu hợp đồng đã quy định ranh giới, hãy thêm test tương ứng trước khi đánh dấu hành vi hoàn thành.

## 11. Checklist thực hành Green

Trước khi chuyển sang Refactor, hãy kiểm tra:

- [ ] Test đỏ trước đó thất bại vì hành vi chưa được đáp ứng.
- [ ] Quy tắc mà test mới yêu cầu đã được hiểu rõ.
- [ ] Phần triển khai chỉ bổ sung logic cần thiết cho quy tắc đó.
- [ ] Mã xử lý quan hệ và điều kiện chung, không hardcode dữ liệu của test.
- [ ] Test mới đã chuyển sang xanh.
- [ ] Tất cả test trước đó trong phạm vi liên quan vẫn xanh.
- [ ] Không có lỗi setup, discovery hoặc môi trường chưa được giải quyết.
- [ ] Những trường hợp biên đã được quy định được đưa vào danh sách kiểm thử.
- [ ] Không có tính năng hoặc abstraction ngoài phạm vi được thêm vào.
- [ ] Kết quả chạy được ghi nhận rõ để có thể tiếp tục Refactor.

Trong bước Green, hãy để các ví dụ kiểm thử định hình phạm vi triển khai: thêm đúng quy tắc còn thiếu, giữ nguyên những hành vi đã được xác nhận và dừng khi tập kiểm thử liên quan xanh. Cách làm này giúp mỗi thay đổi nhỏ có bằng chứng rõ ràng, tạo nền tảng an toàn cho bước Refactor và cho những vòng TDD tiếp theo.
