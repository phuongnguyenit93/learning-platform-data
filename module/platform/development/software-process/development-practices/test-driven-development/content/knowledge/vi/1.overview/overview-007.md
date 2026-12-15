# TDD trong phát triển linh hoạt và thiết kế tiến hóa

Test-Driven Development (TDD) là cách phát triển phần mềm trong đó lập trình viên viết một kiểm thử tự động mô tả hành vi mong muốn trước khi viết phần mã triển khai hành vi đó. Sau mỗi thay đổi nhỏ, kiểm thử cung cấp phản hồi để xác nhận phần mềm đang tiến gần yêu cầu và những hành vi đã có vẫn hoạt động.

Trong mô-đun `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`, bài học này đặt TDD vào bối cảnh phát triển linh hoạt (Agile) và thiết kế tiến hóa. Trọng tâm của thực hành là chu trình Red–Green–Refactor, sử dụng JUnit để kiểm thử, dùng test double để kiểm soát phụ thuộc, và kiểm tra các trường hợp biên. Mục tiêu là tạo vòng phản hồi nhanh để nhóm có thể thay đổi phần mềm thường xuyên mà vẫn giữ được độ tin cậy.

## TDD hỗ trợ phát triển linh hoạt như thế nào?

Agile chia công việc thành những phần nhỏ có thể hoàn thành và nhận phản hồi thường xuyên. Mỗi phần thường bắt đầu từ một nhu cầu của người dùng, được làm rõ bằng tiêu chí chấp nhận, rồi được triển khai, kiểm thử và tích hợp. TDD bổ sung một vòng phản hồi kỹ thuật ở ngay bên trong quá trình đó: thay vì đợi đến cuối tính năng mới kiểm tra, nhóm xác minh từng hành vi nhỏ ngay khi phát triển.

Ví dụ, một câu chuyện người dùng có thể yêu cầu hệ thống áp dụng mức giảm giá theo giá trị đơn hàng. Nhóm có thể chuyển yêu cầu thành các quy tắc có thể kiểm chứng:

- Đơn hàng dưới 500.000 đồng được giảm 0%.
- Đơn hàng từ 500.000 đến 2.000.000 đồng được giảm 5%.
- Đơn hàng trên 2.000.000 đồng được giảm 10%.
- Giá trị đơn hàng âm là dữ liệu không hợp lệ.

Các quy tắc này tạo thành ví dụ cụ thể để trao đổi với chủ sản phẩm và cũng là cơ sở để viết kiểm thử. Nếu một tiêu chí còn mơ hồ, chẳng hạn mức giảm tại đúng ngưỡng 2.000.000 đồng, nhóm cần làm rõ trước khi biến nó thành hành vi của hệ thống.

TDD đóng góp cho Agile theo một số cách:

1. **Phản hồi sớm:** lỗi thường được phát hiện gần thời điểm tạo ra nó, khi phạm vi thay đổi còn nhỏ và nguyên nhân dễ xác định.
2. **Tiến triển theo lát cắt nhỏ:** nhóm có thể hoàn thành một hành vi có giá trị, kiểm chứng nó, rồi tiếp tục mở rộng.
3. **Thỏa thuận rõ về hành vi:** các kiểm thử có tên dễ hiểu ghi lại cách hệ thống cần phản hồi trước những tình huống quan trọng.
4. **Tích hợp thường xuyên an toàn hơn:** bộ kiểm thử tự động giúp phát hiện hồi quy khi nhiều thay đổi được đưa vào cùng nhánh mã.
5. **Hỗ trợ cải tiến liên tục:** khi yêu cầu thay đổi, nhóm có thể sửa hoặc bổ sung kiểm thử trước, sau đó điều chỉnh mã và kiểm tra lại.

TDD không thay thế trao đổi với người dùng, kiểm thử chấp nhận, kiểm thử tích hợp hay kiểm thử khám phá. Nó giúp xác minh các hành vi ở mức mã nguồn một cách nhanh và lặp lại được. Nhóm vẫn cần chọn đúng loại kiểm thử cho từng rủi ro.

## Chu trình Red–Green–Refactor

TDD thường được thực hiện qua ba bước ngắn. Một vòng nên tập trung vào một quy tắc hoặc một thay đổi nhỏ để kết quả dễ đọc và dễ xử lý.

### Red — viết kiểm thử thất bại

Trước tiên, viết một kiểm thử mô tả hành vi chưa được hỗ trợ. Chạy kiểm thử và xác nhận nó thất bại vì lý do mong đợi. Ban đầu, kiểm thử có thể chưa biên dịch vì API chưa tồn tại; sau khi tạo khung tối thiểu để biên dịch, trạng thái đỏ nên thể hiện rằng kết quả thực tế chưa đáp ứng kỳ vọng.

Ví dụ với JUnit 5, kiểm thử đầu tiên cho quy tắc mức giảm tối thiểu có thể là:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountPolicyTest {
    @Test
    void appliesFivePercentAtMinimumThreshold() {
        DiscountPolicy policy = new DiscountPolicy();

        assertEquals(5, policy.rateFor(500_000L));
    }
}
```

Nếu lớp chưa có, tạo một khung nhỏ để kiểm thử biên dịch được:

```java
class DiscountPolicy {
    int rateFor(long subtotal) {
        return 0;
    }
}
```

Khi chạy, kiểm thử thất bại vì kết quả là `0` thay vì `5`. Đây là trạng thái đỏ có ý nghĩa: kiểm thử đã chạy và chỉ ra hành vi còn thiếu. Một kiểm thử thất bại do cấu hình sai, thiếu thư viện hoặc lỗi môi trường không phải phản hồi đỏ hữu ích về yêu cầu.

### Green — viết mã tối thiểu để kiểm thử đạt

Tiếp theo, thay đổi mã ít nhất có thể để kiểm thử vừa viết chuyển sang đạt. Ở vòng đầu, cách triển khai đơn giản có thể chỉ xử lý ngưỡng 500.000 đồng:

```java
class DiscountPolicy {
    int rateFor(long subtotal) {
        return subtotal >= 500_000L ? 5 : 0;
    }
}
```

Chạy lại kiểm thử và xác nhận nó chuyển sang xanh. Sau đó, thêm một kiểm thử cho quy tắc kế tiếp, chẳng hạn mức giảm 10% khi đơn hàng vượt 2.000.000 đồng. Mỗi kiểm thử mới có thể làm lộ ra một phần hành vi còn thiếu; hãy sửa mã theo từng bước nhỏ.

“Mã tối thiểu” không có nghĩa là viết mã cẩu thả. Mã cần rõ ràng, tuân thủ quy ước dự án và xử lý đúng hợp đồng đã xác định. Ý nghĩa của bước này là tránh xây dựng trước những khả năng chưa có yêu cầu hoặc chưa có kiểm thử chứng minh cần thiết.

### Refactor — cải thiện cấu trúc khi kiểm thử đang xanh

Khi các kiểm thử liên quan đều đạt, cải thiện cấu trúc mã mà không đổi hành vi quan sát được. Có thể đổi tên biến, tách một biểu thức phức tạp thành hàm có tên rõ nghĩa, loại bỏ lặp mã hoặc gom logic cùng trách nhiệm vào một nơi.

Sau mỗi thay đổi cấu trúc, chạy lại bộ kiểm thử. Nếu kiểm thử chuyển đỏ, hãy xác định thay đổi nào đã làm sai hành vi và sửa ngay. Không nên bắt đầu refactor lớn khi bộ kiểm thử đang đỏ vì khi đó khó phân biệt lỗi đã tồn tại với lỗi mới phát sinh.

Chu trình tiếp tục theo thứ tự: thêm một ví dụ hành vi, xác nhận nó thất bại, triển khai vừa đủ, rồi cải thiện thiết kế. Nhóm nên chạy kiểm thử liên quan sau mỗi vòng và chạy toàn bộ bộ kiểm thử phù hợp trước khi tích hợp thay đổi.

## Ví dụ hoàn chỉnh với JUnit 5

Sau khi bổ sung các quy tắc và trường hợp biên, lớp chính sách giảm giá có thể được triển khai như sau:

```java
public final class DiscountPolicy {
    public int rateFor(long subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("subtotal must be non-negative");
        }

        if (subtotal > 2_000_000L) {
            return 10;
        }

        if (subtotal >= 500_000L) {
            return 5;
        }

        return 0;
    }
}
```

Bộ kiểm thử tương ứng:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class DiscountPolicyTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Test
    void returnsZeroBelowMinimumThreshold() {
        assertEquals(0, policy.rateFor(499_999L));
    }

    @Test
    void returnsFivePercentAtMinimumThreshold() {
        assertEquals(5, policy.rateFor(500_000L));
    }

    @Test
    void returnsFivePercentAtUpperThreshold() {
        assertEquals(5, policy.rateFor(2_000_000L));
    }

    @Test
    void returnsTenPercentAboveUpperThreshold() {
        assertEquals(10, policy.rateFor(2_000_001L));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(
            IllegalArgumentException.class,
            () -> policy.rateFor(-1L)
        );
    }
}
```

Các kiểm thử này bao phủ hai phía của ngưỡng, đúng tại ngưỡng và dữ liệu không hợp lệ. Khi thêm một mức giảm mới, hãy viết kiểm thử cho các giá trị ngay dưới, đúng tại và ngay trên ngưỡng mới. Cách kiểm tra này giúp phát hiện lỗi điều kiện `>` và `>=` vốn dễ bị bỏ sót.

Trong dự án thực tế, đặt lớp kiểm thử ở source set kiểm thử do công cụ xây dựng cấu hình, thêm JUnit Jupiter vào dependency kiểm thử, rồi chạy tác vụ kiểm thử của dự án, ví dụ `./gradlew test` với Gradle hoặc `mvn test` với Maven. Tên tác vụ và cấu hình cụ thể phụ thuộc dự án; điều quan trọng là kiểm thử phải được chạy tự động trong quy trình tích hợp liên tục.

## TDD và thiết kế tiến hóa

Thiết kế tiến hóa là quá trình điều chỉnh cấu trúc phần mềm qua nhiều thay đổi nhỏ khi nhóm hiểu thêm về yêu cầu và cách hệ thống được sử dụng. TDD hỗ trợ quá trình này bằng cách tạo một bộ kiểm thử có thể chạy lại sau mỗi lần thay đổi. Bộ kiểm thử đóng vai trò lưới an toàn cho hành vi đã được xác nhận.

TDD cũng ảnh hưởng đến cách thiết kế API. Khi viết kiểm thử trước, người viết phải hình dung một thành phần sẽ được gọi như thế nào và kết quả nào cần quan sát. Nếu việc sử dụng thành phần khó kiểm thử, đó có thể là tín hiệu rằng trách nhiệm đang bị trộn lẫn hoặc phụ thuộc đang bị che giấu. Ví dụ, một lớp vừa tính hạn thanh toán vừa tự đọc đồng hồ hệ thống sẽ khó kiểm thử chính xác tại một thời điểm cố định. Tách nguồn thời gian thành một phụ thuộc có thể truyền vào giúp hành vi rõ ràng hơn.

Tuy vậy, TDD không tự động tạo ra kiến trúc tốt. Một bộ kiểm thử có thể đạt đầy đủ nhưng mã vẫn khó mở rộng nếu thiết kế có liên kết chặt, trách nhiệm không rõ hoặc kiểm thử phụ thuộc vào chi tiết nội bộ. Nhóm cần chủ động refactor, giữ ranh giới thành phần hợp lý và xem xét thiết kế trong code review. TDD cung cấp phản hồi để thay đổi thiết kế an toàn hơn; quyết định thiết kế vẫn cần hiểu biết kỹ thuật và bối cảnh sản phẩm.

Một số dấu hiệu thiết kế đang được cải thiện qua TDD:

- API công khai nhỏ và diễn đạt được ý định của bên sử dụng.
- Mỗi lớp có trách nhiệm đủ rõ để có thể kiểm thử hành vi mà không khởi động toàn bộ ứng dụng.
- Các phụ thuộc bên ngoài được thể hiện qua giao diện hoặc điểm tích hợp rõ ràng.
- Logic nghiệp vụ có thể kiểm thử bằng dữ liệu đầu vào và đầu ra xác định.
- Việc thay đổi cấu trúc bên trong không buộc phải viết lại nhiều kiểm thử không liên quan.

## Quản lý phụ thuộc bằng test double

Một thành phần thường phụ thuộc vào cơ sở dữ liệu, dịch vụ HTTP, cổng thanh toán, hệ thống tệp, đồng hồ hoặc bộ sinh số ngẫu nhiên. Nếu kiểm thử đơn vị gọi trực tiếp các phụ thuộc này, kết quả có thể chậm, không ổn định hoặc phụ thuộc vào môi trường. Test double là đối tượng thay thế được dùng trong kiểm thử để kiểm soát hoặc quan sát tương tác với một phụ thuộc.

Các dạng thường gặp gồm:

| Dạng | Mục đích | Ví dụ sử dụng |
|---|---|---|
| Dummy | Được truyền vào để đáp ứng chữ ký hàm nhưng không được dùng | Đối tượng giữ chỗ cho tham số bắt buộc |
| Stub | Trả về câu trả lời đã định trước | Dịch vụ tra cứu trả về một khách hàng cố định |
| Fake | Có triển khai đơn giản nhưng hoạt động được | Kho dữ liệu lưu trong bộ nhớ thay cho cơ sở dữ liệu thật |
| Spy | Ghi nhận cách đối tượng được gọi | Bộ ghi nhận số lần gửi thông báo |
| Mock | Thiết lập và xác minh tương tác mong đợi | Xác minh cổng thanh toán được gọi với đúng số tiền |

Ví dụ, thay vì để logic hết hạn tự gọi đồng hồ hệ thống, ta đưa nguồn thời gian vào qua một giao diện nhỏ:

```java
import java.time.Instant;

interface TimeSource {
    Instant now();
}

final class ExpirationService {
    private final TimeSource timeSource;

    ExpirationService(TimeSource timeSource) {
        this.timeSource = timeSource;
    }

    boolean isExpired(Instant deadline) {
        return !timeSource.now().isBefore(deadline);
    }
}
```

Trong kiểm thử, dùng một nguồn thời gian cố định:

```java
import java.time.Instant;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ExpirationServiceTest {
    @Test
    void reportsExpiredAtTheDeadline() {
        TimeSource fixedTime =
            () -> Instant.parse("2026-01-01T00:00:00Z");
        ExpirationService service = new ExpirationService(fixedTime);

        boolean expired = service.isExpired(
            Instant.parse("2026-01-01T00:00:00Z")
        );

        assertTrue(expired);
    }
}
```

Vì thời gian được cố định, kiểm thử có kết quả lặp lại được và có thể kiểm tra chính xác hành vi tại thời điểm bằng hạn. Trong ứng dụng thật, `TimeSource` có thể được triển khai bằng `Instant.now()` hoặc một bộ chuyển đổi phù hợp với thư viện thời gian của dự án.

Dependency injection — truyền phụ thuộc từ bên ngoài vào đối tượng, thường qua constructor — giúp thay thế phụ thuộc thật bằng test double. Cách này hữu ích với những thứ khó kiểm soát như mạng, thời gian và lưu trữ. Với một số dự án, Mockito có thể hỗ trợ tạo mock và stub; JUnit đảm nhiệm việc tổ chức và chạy kiểm thử. Dù dùng thư viện nào, hãy giữ kiểm thử tập trung vào hành vi có ý nghĩa.

Không nên mock mọi đối tượng. Các giá trị và lớp đơn giản trong miền nghiệp vụ thường có thể dùng trực tiếp. Mock quá nhiều chi tiết nội bộ khiến kiểm thử dễ hỏng khi refactor dù hành vi bên ngoài không đổi. Ưu tiên kiểm tra kết quả và trạng thái có ý nghĩa; chỉ xác minh tương tác khi bản thân tương tác đó là một phần của hợp đồng, chẳng hạn không được gửi thanh toán hai lần.

## Kiểm thử trường hợp biên và phụ thuộc

Kiểm thử một giá trị thông thường thường chưa đủ để xác nhận quy tắc. Với mỗi hành vi, hãy xác định các nhóm đầu vào và điểm ranh giới có thể làm thay đổi kết quả.

| Nhóm cần xem xét | Câu hỏi gợi ý | Ví dụ |
|---|---|---|
| Ngưỡng | Điều gì xảy ra ngay dưới, đúng tại và ngay trên ngưỡng? | 499.999, 500.000 và 500.001 đồng |
| Giá trị rỗng | Hệ thống xử lý danh sách hoặc nội dung rỗng ra sao? | Giỏ hàng không có sản phẩm |
| Dữ liệu không hợp lệ | Giá trị âm, sai định dạng hoặc thiếu trường được xử lý thế nào? | Số lượng sản phẩm bằng -1 |
| Giới hạn | Điều gì xảy ra tại giá trị nhỏ nhất hoặc lớn nhất được hỗ trợ? | Số trang bằng 0 hoặc vượt tổng số trang |
| Thời gian | Hành vi tại thời điểm chuyển ngày, hết hạn hoặc đổi múi giờ ra sao? | Thời điểm đúng bằng hạn thanh toán |
| Lỗi phụ thuộc | Hệ thống phản ứng thế nào khi dịch vụ ngoài lỗi hoặc hết thời gian chờ? | Cổng thanh toán không phản hồi |
| Lặp và cạnh tranh | Gửi lại yêu cầu có gây tác dụng phụ trùng lặp không? | Một yêu cầu thanh toán được gửi hai lần |

Với mỗi phụ thuộc, hãy xác định điều gì cần kiểm soát trong kiểm thử:

1. **Dữ liệu trả về:** dùng stub hoặc fake để cung cấp phản hồi xác định.
2. **Thời gian và tính ngẫu nhiên:** truyền nguồn thời gian hoặc bộ sinh giá trị có thể thay thế.
3. **Tác dụng phụ:** dùng spy hoặc mock khi cần xác minh một tương tác bắt buộc.
4. **Tích hợp thật:** dành kiểm thử tích hợp cho việc xác nhận mã ứng dụng giao tiếp đúng với cơ sở dữ liệu, dịch vụ hoặc hệ thống tệp thật trong môi trường kiểm thử.

Kiểm thử đơn vị nên nhanh và độc lập để có thể chạy thường xuyên. Kiểm thử tích hợp thường chậm hơn nhưng cần thiết để phát hiện lỗi cấu hình, truy vấn, giao thức hoặc khác biệt giữa test double và hệ thống thật. Hai loại kiểm thử bổ sung cho nhau.

## Đưa TDD vào quy trình làm việc của nhóm

Một nhóm có thể áp dụng TDD theo quy trình ngắn sau:

1. Làm rõ câu chuyện người dùng và tiêu chí chấp nhận; thống nhất các quy tắc còn mơ hồ.
2. Chọn một hành vi nhỏ có thể kiểm chứng độc lập.
3. Viết kiểm thử JUnit mô tả hành vi và chạy để xác nhận trạng thái đỏ đúng nguyên nhân.
4. Viết mã tối thiểu để đạt kiểm thử, sau đó chạy lại kiểm thử liên quan.
5. Refactor khi kiểm thử xanh; giữ tên và cấu trúc kiểm thử diễn đạt hành vi.
6. Chạy toàn bộ bộ kiểm thử phù hợp, xem kết quả tích hợp liên tục và xử lý lỗi trước khi hoàn tất thay đổi.
7. Cập nhật kiểm thử khi tiêu chí chấp nhận hoặc quy tắc nghiệp vụ thay đổi.

Trong code review, người xem có thể kiểm tra liệu kiểm thử có thất bại nếu hành vi bị phá vỡ, tên kiểm thử có diễn đạt được quy tắc, các trường hợp biên quan trọng đã được xét và test double có thay thế đúng phụ thuộc cần kiểm soát hay không. Một kiểm thử tốt thường có cấu trúc Arrange–Act–Assert: chuẩn bị dữ liệu, thực hiện hành động, rồi xác nhận kết quả. Mỗi kiểm thử nên có mục tiêu rõ ràng và không phụ thuộc thứ tự chạy.

TDD cũng nên được phản ánh trong Definition of Done của nhóm: hành vi mới có kiểm thử tự động phù hợp, các kiểm thử liên quan đều đạt, thay đổi đã được refactor ở mức cần thiết và pipeline tích hợp liên tục không có lỗi. Không nên dùng tỷ lệ coverage 100% làm mục tiêu thay thế cho chất lượng kiểm thử. Coverage cho biết mã nào đã được thực thi, nhưng không chứng minh rằng các kết quả quan trọng đã được xác nhận.

## Những sai lầm thường gặp

- **Viết kiểm thử sau khi đã hoàn thành mã:** nhóm mất lợi ích của việc dùng kiểm thử để định hình API và suy nghĩ về hành vi trước khi triển khai.
- **Viết kiểm thử quá lớn:** một kiểm thử bao phủ nhiều quy tắc khiến nguyên nhân thất bại khó xác định. Hãy chia thành các ví dụ nhỏ có tên cụ thể.
- **Kiểm tra chi tiết triển khai:** kiểm thử gọi trực tiếp phương thức riêng hoặc phụ thuộc cấu trúc nội bộ sẽ cản trở refactor. Nên kiểm tra hành vi qua giao diện công khai.
- **Mock quá mức:** kiểm thử xác minh mọi lời gọi nội bộ có thể trở nên mong manh. Chỉ mô phỏng ranh giới cần kiểm soát và tương tác có ý nghĩa.
- **Bỏ qua bước refactor:** mã vẫn chạy nhưng sự lặp lại và độ phức tạp tăng dần, làm các vòng thay đổi sau chậm hơn.
- **Chỉ chạy kiểm thử trên máy cá nhân:** cấu hình hoặc môi trường tích hợp có thể khác. Cần chạy kiểm thử trong pipeline chung.
- **Đồng nhất TDD với kiểm thử toàn diện:** TDD không tự phát hiện mọi lỗi về bảo mật, hiệu năng, khả năng sử dụng hay tích hợp. Cần kế hoạch kiểm thử phù hợp với rủi ro của sản phẩm.

Với hệ thống cũ chưa có kiểm thử, nhóm có thể bắt đầu bằng kiểm thử đặc tả hành vi hiện tại (characterization test) quanh phần mã sắp thay đổi. Sau khi có một mức bảo vệ cơ bản, tiếp tục thêm kiểm thử cho yêu cầu mới và refactor từng bước. Không cần chuyển đổi toàn bộ hệ thống sang TDD trong một lần.

## Kết luận

TDD đưa việc xác minh hành vi vào từng bước phát triển: viết kiểm thử thất bại, triển khai vừa đủ để kiểm thử đạt, rồi refactor khi bộ kiểm thử đang xanh. Trong quy trình Agile, vòng lặp này tạo phản hồi kỹ thuật thường xuyên và giúp nhóm tích hợp các lát cắt chức năng nhỏ. Trong thiết kế tiến hóa, bộ kiểm thử hỗ trợ thay đổi cấu trúc với rủi ro thấp hơn, còn JUnit, test double, dependency injection và kiểm thử trường hợp biên giúp kiểm soát chất lượng của từng thành phần. Hiệu quả của TDD đến từ những vòng lặp nhỏ, kiểm thử diễn đạt đúng hành vi và việc duy trì refactor liên tục.
