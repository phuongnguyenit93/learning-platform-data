# Luyện TDD theo cặp và luân phiên viết kiểm thử với triển khai

Test-Driven Development (TDD) thường được thực hiện theo vòng lặp ngắn: viết một kiểm thử thất bại, bổ sung lượng mã tối thiểu để kiểm thử thành công, rồi cải thiện cấu trúc khi các kiểm thử vẫn xanh. Khi hai lập trình viên cùng thực hiện vòng lặp này, họ có thể chia sẻ cách hiểu yêu cầu, phát hiện giả định chưa rõ và xem xét thiết kế ngay trong lúc làm việc. **Pair TDD** kết hợp thực hành lập trình theo cặp với Red–Green–Refactor; hai người luân phiên tạo ví dụ kiểm thử và triển khai hành vi.

Trong module **Thực hành Test-Driven Development theo chu trình Red–Green–Refactor**, kỹ năng cộng tác theo cặp giúp nhóm viết kiểm thử có ý nghĩa, nhận phản hồi nhanh và thay đổi mã an toàn. Mục tiêu không phải để một người chỉ đạo người còn lại, mà là cùng chịu trách nhiệm về hành vi, mã nguồn và chất lượng thiết kế. Mỗi người đều cần có cơ hội suy nghĩ, đặt câu hỏi, viết test, triển khai và refactor.

## Pair TDD là gì?

Pair programming là cách hai người cùng làm việc trên một nhiệm vụ và cùng chịu trách nhiệm về kết quả. Một cách tổ chức phổ biến có hai vai trò:

- **Driver:** người trực tiếp thao tác bàn phím, chỉnh sửa mã và chạy lệnh.
- **Navigator:** người theo dõi mục tiêu, suy nghĩ về trường hợp tiếp theo, kiểm tra giả định và hướng dẫn ở mức ý tưởng.

Trong Pair TDD, hai vai trò này phối hợp quanh từng bước Red–Green–Refactor. Có thể phân công một người đề xuất và viết kiểm thử, người kia triển khai mã tối thiểu; sau đó đổi vai để người còn lại viết kiểm thử tiếp theo và người trước triển khai. Driver/Navigator mô tả ai đang thao tác và ai đang quan sát, còn vai trò viết test/triển khai mô tả loại công việc của vòng hiện tại. Hai cách phân chia có thể kết hợp linh hoạt.

Ví dụ, ở vòng đầu, An viết test thể hiện rằng đơn đạt ngưỡng được miễn phí giao hàng; Bình triển khai mã để test xanh. Sang vòng tiếp theo, Bình viết test cho đơn dưới ngưỡng; An triển khai phần xử lý. Khi đến bước refactor, cả hai cùng xem xét cấu trúc và thống nhất thay đổi. Như vậy, cả hai đều tham gia vào việc xác định hành vi và xây dựng giải pháp.

## Vì sao nên luân phiên viết test và triển khai?

Nếu một người luôn viết test còn người kia luôn triển khai, nhóm có thể hình thành hai vùng hiểu biết riêng: người viết test hiểu ví dụ nhưng ít hiểu quyết định trong mã; người triển khai hiểu cấu trúc nhưng ít tham gia xác định hợp đồng. Luân phiên giúp mỗi người nhìn thấy cả hai phía của một yêu cầu.

Lợi ích thường gặp:

- **Làm rõ yêu cầu sớm:** người viết test phải chuyển câu mô tả thành đầu vào và kết quả có thể kiểm tra; người triển khai có thể hỏi lại nếu ví dụ còn mơ hồ.
- **Phản biện giả định:** người triển khai có thể nhận ra test đang kiểm tra chi tiết nội bộ; người viết test có thể chỉ ra trường hợp biên chưa được tính đến.
- **Chia sẻ kiến thức:** cả hai hiểu cách test được tổ chức, cách mã xử lý dữ liệu và lý do thiết kế được chọn.
- **Giảm điểm mù:** người triển khai không tự quyết định toàn bộ hành vi; người viết test không chỉ xác nhận những gì người kia đã cài đặt.
- **Cải thiện khả năng bảo trì:** hai người cùng xem xét tên, ranh giới trách nhiệm, test double và độ rõ ràng của assertion.
- **Tăng khả năng tiếp nối công việc:** khi đổi cặp hoặc thành viên nghỉ, kiến thức về test và implementation đã được chia sẻ rộng hơn.

Pair TDD không bảo đảm tự động rằng mã không có lỗi hoặc năng suất luôn cao hơn làm việc cá nhân. Hiệu quả phụ thuộc vào độ phức tạp của nhiệm vụ, cách luân phiên, mức tập trung và khả năng trao đổi cởi mở. Với nhiệm vụ rất đơn giản hoặc cần điều tra độc lập, làm việc cá nhân rồi review có thể phù hợp hơn.

## Chuẩn bị trước khi bắt đầu

Một phiên pair TDD hiệu quả cần mục tiêu nhỏ và môi trường làm việc sẵn sàng. Trước khi mở editor, hai người nên thống nhất:

1. **Hành vi cần hoàn thành:** chọn một quy tắc hoặc một phần nhỏ của use case, không nhận toàn bộ tính năng lớn vào một vòng.
2. **Ví dụ nghiệp vụ:** xác định dữ liệu đầu vào, kết quả mong đợi và trường hợp biên quan trọng.
3. **Công cụ:** bảo đảm test runner, dependency và lệnh chạy test hoạt động; thống nhất cách chạy một test riêng và toàn bộ suite.
4. **Quy ước:** thống nhất tên test, cấu trúc Arrange–Act–Assert, định dạng mã và cách xử lý khi chưa đồng thuận.
5. **Luân phiên:** quyết định điểm đổi vai, chẳng hạn sau mỗi vòng Red–Green hoặc sau một số phút ngắn.

Nếu yêu cầu chưa rõ, hãy ghi câu hỏi và làm rõ trước khi biến giả định thành hợp đồng. Không dùng Pair TDD để che giấu bất đồng bằng cách để một người tự quyết định. Mục tiêu là hiểu cùng một hành vi trước khi triển khai.

## Quy trình Pair TDD theo Red–Green–Refactor

### 1. Cùng chọn một ví dụ nhỏ

Navigator có thể đề xuất trường hợp tiếp theo, nhưng cả hai cần hiểu vì sao nó quan trọng. Ví dụ với phí giao hàng:

- Đơn từ 500.000 đồng trở lên được miễn phí.
- Đơn dưới 500.000 đồng chịu phí 30.000 đồng.
- Giá trị đơn âm không hợp lệ.

Chọn một trường hợp ở mỗi vòng. Không viết sẵn cả bộ test và implementation cùng lúc vì điều đó làm mất phản hồi từng bước của TDD.

### 2. Viết test trước và quan sát Red

Người phụ trách test tạo một kiểm thử mô tả hành vi, chạy nó và xác nhận test thất bại vì hành vi chưa được triển khai. Người còn lại xem tên test, dữ liệu và assertion để kiểm tra ví dụ có đúng hợp đồng không.

Một test JUnit 5 đầu tiên có thể là:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class ShippingFeeTest {
    @Test
    void waivesFeeWhenSubtotalReachesFreeShippingThreshold() {
        var calculator = new ShippingFeeCalculator();

        int fee = calculator.calculate(500_000);

        assertEquals(0, fee);
    }
}
```

Nếu lớp hoặc phương thức chưa tồn tại, hãy tạo cấu trúc tối thiểu để test biên dịch, rồi chạy test và xác nhận thất bại do hành vi chưa có. Lỗi thiếu dependency JUnit, sai cấu hình build hoặc test không được phát hiện không phải là Red hợp lệ.

Người viết test nên giải thích vì sao chọn đúng ngưỡng 500.000 đồng. Người triển khai có thể hỏi liệu “đạt ngưỡng” có bao gồm giá trị bằng ngưỡng hay không. Câu hỏi đó giúp xác nhận hợp đồng trước khi viết logic.

### 3. Triển khai lượng mã tối thiểu để Green

Người còn lại nhận phần triển khai và chỉ viết mã đủ để test hiện tại thành công:

```java
final class ShippingFeeCalculator {
    int calculate(int subtotal) {
        return subtotal >= 500_000 ? 0 : 30_000;
    }
}
```

Sau khi chạy lại, test phải xanh. Người viết test kiểm tra implementation có đáp ứng đúng ví dụ và có tạo thêm giả định không cần thiết hay không. Không cần xây dựng trước cấu hình phí, chiến lược vùng địa lý hoặc hệ thống khuyến mại khi chưa có yêu cầu dẫn dắt.

### 4. Đổi vai ở vòng tiếp theo

Bây giờ người vừa triển khai sẽ đề xuất và viết test tiếp theo; người vừa viết test trước đó triển khai. Ví dụ, test cho đơn dưới ngưỡng:

```java
@Test
void chargesStandardFeeBelowFreeShippingThreshold() {
    var calculator = new ShippingFeeCalculator();

    int fee = calculator.calculate(499_999);

    assertEquals(30_000, fee);
}
```

Người triển khai có thể nhận thấy mã hiện tại đã đáp ứng test mà không cần sửa. Đây vẫn là một vòng có giá trị: chạy test để xác nhận hành vi và tiếp tục với trường hợp mới. Sau đó, đổi vai lần nữa cho test về dữ liệu không hợp lệ.

### 5. Cùng refactor khi có lý do

Khi các test liên quan đã xanh, hai người cùng xem xét liệu mã có thể rõ hơn không. Có thể đặt ngưỡng thành hằng số có tên, làm rõ cách biểu diễn tiền hoặc tách kiểm tra đầu vào nếu quy tắc phát triển thêm.

```java
final class ShippingFeeCalculator {
    private static final int FREE_SHIPPING_THRESHOLD = 500_000;
    private static final int STANDARD_FEE = 30_000;

    int calculate(int subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("subtotal must not be negative");
        }
        return subtotal >= FREE_SHIPPING_THRESHOLD ? 0 : STANDARD_FEE;
    }
}
```

Nếu thêm kiểm tra số âm, hãy viết test cho hành vi đó trước trong vòng tiếp theo hoặc trước khi thay đổi implementation. Sau refactor, chạy lại toàn bộ test liên quan để xác nhận hành vi không đổi. Nếu thay đổi hành vi là chủ đích, cần test đặc tả riêng và thống nhất yêu cầu.

## Ví dụ một phiên Pair TDD hoàn chỉnh

Giả sử hai người đang triển khai chính sách phí giao hàng. Họ có thể luân phiên như sau:

| Vòng | Người viết test | Người triển khai | Hành vi | Kết quả mong đợi |
| --- | --- | --- | --- | --- |
| 1 | An | Bình | Đơn đúng ngưỡng được miễn phí | `500_000 → 0` |
| 2 | Bình | An | Đơn ngay dưới ngưỡng chịu phí chuẩn | `499_999 → 30_000` |
| 3 | An | Bình | Đơn ngay trên ngưỡng được miễn phí | `500_001 → 0` |
| 4 | Bình | An | Tổng tiền âm bị từ chối | `-1 → IllegalArgumentException` |

Sau mỗi vòng, cả hai cùng đọc test thất bại hoặc test xanh và thảo luận xem nó có diễn đạt đúng chính sách không. Khi hoàn thành bốn trường hợp, họ có thể refactor tên hằng số, cách kiểm tra đầu vào hoặc cách tổ chức lớp. Một người không cần giữ vai trò test hay implementation cố định; điểm quan trọng là mỗi người được thực hành cả hai.

Một bản test suite đầy đủ có thể là:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ShippingFeeCalculatorTest {
    private final ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    @Test
    void waivesFeeAtThreshold() {
        assertEquals(0, calculator.calculate(500_000));
    }

    @Test
    void chargesStandardFeeBelowThreshold() {
        assertEquals(30_000, calculator.calculate(499_999));
    }

    @Test
    void waivesFeeAboveThreshold() {
        assertEquals(0, calculator.calculate(500_001));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> calculator.calculate(-1));
    }
}
```

Đây là kết quả sau khi các vòng TDD hoàn tất, không phải bộ test cần viết một lần trước khi triển khai. Trong phiên làm việc, từng test được thêm riêng, quan sát Red, làm Green rồi refactor khi phù hợp.

## Cách luân phiên vai trò thực tế

Không có một lịch đổi vai phù hợp cho mọi cặp. Có thể chọn một trong các cách sau:

| Cách luân phiên | Cách thực hiện | Điểm mạnh | Lưu ý |
| --- | --- | --- | --- |
| Đổi sau mỗi vòng Red–Green | Một người viết test, người kia triển khai; vòng kế tiếp đổi vai | Cân bằng kỹ năng test và implementation | Cần trao đổi ngắn để người mới nhận vai hiểu ngữ cảnh |
| Đổi sau mỗi test mới | Người viết test kế tiếp không nhất thiết là người vừa triển khai | Tự nhiên với nhiệm vụ có nhiều trường hợp độc lập | Theo dõi để tránh một người vẫn luôn làm một vai |
| Đổi theo thời lượng ngắn | Đặt mốc 5–10 phút rồi đổi driver/navigator và loại công việc | Hữu ích khi hai người chưa quen Pair TDD | Không ngắt giữa một thao tác quan trọng; đổi ở điểm dừng an toàn |
| Ping-pong TDD | Người A viết test thất bại; người B làm test xanh; người B viết test kế tiếp; người A làm xanh | Luân phiên rõ và khuyến khích test nhỏ | Có thể không phù hợp với thay đổi quá lớn hoặc cần khám phá trước |

Ping-pong là một biến thể rất thực hành của Pair TDD. Mỗi người lần lượt đưa ra một ví dụ thất bại và người còn lại triển khai hành vi tối thiểu. Sau vài vòng, cả hai cùng refactor. Cách này làm trách nhiệm luân phiên dễ quan sát và hạn chế việc một người luôn quyết định cả test lẫn mã.

## Giao tiếp trong lúc làm việc

Pair TDD hiệu quả khi hai người nói về hành vi và bằng chứng, không chỉ đọc lệnh cho nhau. Một số câu hỏi hữu ích:

- “Test này đang mô tả quy tắc nào?”
- “Vì sao giá trị này là trường hợp biên?”
- “Nếu implementation luôn trả về 0 thì test có thất bại không?”
- “Có cách triển khai đơn giản hơn để làm test xanh không?”
- “Assertion này kiểm tra hợp đồng hay chi tiết nội bộ?”
- “Ta có cần thêm test trước khi refactor không?”
- “Thay đổi này giữ nguyên hành vi hay chủ đích thay đổi yêu cầu?”

Người đang thao tác nên nói ngắn gọn về ý định khi thay đổi mã. Người quan sát nên nêu rủi ro hoặc trường hợp tiếp theo, nhưng tránh đưa quá nhiều chỉ dẫn vi mô khiến driver không thể suy nghĩ. Nếu bất đồng, hãy quay lại ví dụ, yêu cầu và kết quả test; nếu vẫn chưa thống nhất, ghi nhận câu hỏi và nhờ người có trách nhiệm về nghiệp vụ quyết định.

## Dùng Navigator hiệu quả

Navigator không chỉ ngồi chờ để phát hiện lỗi chính tả. Họ có thể:

- Theo dõi mục tiêu của vòng hiện tại và nhắc cặp đôi không mở rộng phạm vi.
- Nghĩ trước một hoặc hai trường hợp biên có khả năng làm thay đổi nhánh xử lý.
- Kiểm tra tên test, expected value và assertion có diễn đạt đúng hợp đồng không.
- Quan sát độ gắn kết, phụ thuộc và dấu hiệu một lớp đang có quá nhiều trách nhiệm.
- Đề xuất thời điểm refactor khi mã đã có test bảo vệ.
- Ghi lại câu hỏi chưa rõ hoặc quyết định cần xác nhận.
- Theo dõi test suite có còn chạy nhanh và ổn định không.

Navigator nên để driver có không gian tự giải quyết vấn đề. Nếu driver đi vào hướng sai, hãy hỏi về giả định hoặc đưa ra một gợi ý, rồi để họ tự đánh giá. Mục tiêu là cùng suy nghĩ chứ không phải biến navigator thành người điều khiển duy nhất.

## Duy trì chất lượng test trong Pair TDD

Hai người cần cùng chịu trách nhiệm về chất lượng kiểm thử. Trước khi chấp nhận một test, hãy xem xét:

- Tên test có nói rõ hành vi và điều kiện quan trọng không?
- Dữ liệu có đại diện cho quy tắc hoặc giá trị biên không?
- Test có thất bại vì đúng lý do trước khi implementation được thêm không?
- Assertion có phân biệt được kết quả đúng với kết quả sai hợp lý không?
- Test có độc lập với thứ tự chạy, thời gian hệ thống và dịch vụ ngoài không?
- Test có kiểm tra hành vi quan sát được thay vì phương thức private hoặc cấu trúc nội bộ không?
- Nếu dùng fake, stub hoặc mock, test double có đúng mục đích không?

Đừng viết test chỉ để tăng coverage. Một test có thể chạy qua nhiều dòng nhưng không có assertion hữu ích. Người viết test cần giải thích test sẽ phát hiện lỗi nào; người triển khai cần xác nhận implementation không chỉ làm vừa lòng một assertion quá yếu.

## Pair TDD với mã có phụ thuộc

Khi tính năng cần repository, HTTP client, đồng hồ hoặc scheduler, cặp đôi nên nhận diện ranh giới trước khi tạo test double. Đưa phụ thuộc qua constructor hoặc tham số để test có thể thay thế nó.

Ví dụ một service tính giá cần lấy mức giảm từ chính sách:

```java
interface DiscountLookup {
    int percentageFor(String customerId);
}

final class PriceService {
    private final DiscountLookup discounts;

    PriceService(DiscountLookup discounts) {
        this.discounts = discounts;
    }

    int amountDue(String customerId, int subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("subtotal must not be negative");
        }
        int percentage = discounts.percentageFor(customerId);
        return subtotal - (subtotal * percentage / 100);
    }
}
```

Stub có thể cung cấp phần trăm giảm xác định:

```java
final class StubDiscountLookup implements DiscountLookup {
    private final int percentage;

    StubDiscountLookup(int percentage) {
        this.percentage = percentage;
    }

    @Override
    public int percentageFor(String customerId) {
        return percentage;
    }
}
```

Hai người có thể luân phiên viết test cho khách không có giảm giá, khách được giảm 10% và giá trị đầu vào không hợp lệ. Nếu cần xác nhận service gửi đúng mã khách tới cổng, có thể dùng spy hoặc mock, nhưng chỉ khi dữ liệu gửi đi thuộc hợp đồng. Nếu cần kiểm tra truy vấn database hoặc giao tiếp HTTP thật, hãy thêm integration test ở đúng adapter; không cố nhồi mọi kiểm tra vào unit test Pair TDD.

## Pair TDD trực tiếp và từ xa

### Làm việc trực tiếp

Hai người có thể dùng một máy với một bàn phím, hoặc đổi người thao tác theo từng vòng. Cần bảo đảm người không cầm bàn phím vẫn nhìn rõ test output, diff và lệnh đang chạy. Đổi vai thường xuyên giúp cả hai duy trì tập trung và tránh cảm giác một người sở hữu mã còn người kia chỉ quan sát.

### Làm việc từ xa

Pair TDD từ xa cần công cụ chia sẻ màn hình hoặc IDE, âm thanh ổn định và cách đồng bộ trạng thái rõ ràng. Một số thực hành:

- Dùng một phiên làm việc chung hoặc công cụ cộng tác mã có thể nhìn thấy thay đổi theo thời gian thực.
- Nói rõ ai đang điều khiển editor và khi nào sẽ đổi quyền điều khiển.
- Chia sẻ terminal/test output để cả hai cùng quan sát Red, Green và kết quả refactor.
- Giữ nhịp nghỉ ngắn; không yêu cầu một người nhìn màn hình liên tục trong thời gian dài.
- Nếu mạng hoặc công cụ gặp vấn đề, dừng ở một điểm an toàn, ghi lại trạng thái và tiếp tục khi cả hai có thể cùng theo dõi.
- Ghi quyết định quan trọng vào commit message, pull request hoặc tài liệu nhóm để người khác tiếp nối được.

Nếu dùng chat để thảo luận, hãy giữ trao đổi ngắn và gắn với đoạn mã hoặc test cụ thể. Không để một người âm thầm viết phần lớn thay đổi trong một nhánh riêng rồi chỉ gửi cho người kia review; khi đó hoạt động đã chuyển từ pair programming sang làm riêng và review.

## Review và commit sau phiên Pair TDD

Kết thúc một phiên, hai người nên cùng xem diff và xác nhận:

- Test mới phản ánh đúng yêu cầu đã thống nhất.
- Mỗi test quan trọng đã từng được quan sát thất bại vì hành vi cần bổ sung.
- Implementation chỉ thêm logic cần thiết và không mở rộng phạm vi ngoài ý muốn.
- Refactor giữ nguyên hành vi đã được test bảo vệ.
- Không còn test tạm, assertion bỏ quên, log debug hoặc mã không dùng.
- Test suite liên quan chạy thành công và có thể chạy lại trên máy khác/CI.
- Các quyết định hoặc câu hỏi chưa giải quyết được ghi lại để theo dõi.

Commit nên mô tả kết quả hành vi, ví dụ “Áp dụng miễn phí giao hàng từ ngưỡng 500.000 đồng”. Nếu nhóm dùng commit nhỏ theo từng vòng, mỗi commit nên ở trạng thái có thể hiểu và kiểm tra. Không commit trạng thái test đỏ chưa hoàn tất lên nhánh chia sẻ trừ khi quy trình nhóm cho phép rõ ràng.

## Những sai lầm thường gặp khi làm Pair TDD

### Một người luôn viết test, người kia luôn triển khai

Vai trò cố định làm kiến thức bị chia cắt. Hãy đặt điểm đổi vai cụ thể và theo dõi xem cả hai có thực sự viết cả test lẫn implementation hay không.

### Navigator trở thành người chỉ đạo

Nếu navigator đọc từng dòng cần gõ, driver mất cơ hội suy nghĩ. Hãy trao đổi về mục tiêu, giả định và rủi ro; để người đang thao tác tự quyết định cách thể hiện mã.

### Viết test quá lớn

Một test bao phủ nhiều quy tắc làm vòng Red–Green kéo dài và khó biết mã tối thiểu là gì. Chia hành vi thành ví dụ nhỏ, mỗi vòng kiểm tra một thay đổi có ý nghĩa.

### Triển khai trước rồi mới viết test

Nếu người triển khai viết mã trước khi test được chạy đỏ, cặp đôi có thể chỉ tạo test xác nhận implementation hiện tại. Hãy giữ trình tự: test trước, quan sát Red, mã tối thiểu, Green.

### Refactor khi test chưa xanh

Refactor trước khi có đường cơ sở xanh khiến nhóm khó phân biệt lỗi hành vi và lỗi cấu trúc. Làm test xanh trước, sau đó thay đổi cấu trúc từng bước và chạy lại test.

### Tranh luận về phong cách thay vì hành vi

Hai người có thể có sở thích khác nhau về tên biến hoặc cấu trúc. Hãy ưu tiên hợp đồng, tính dễ đọc và quy ước dự án. Nếu lựa chọn không ảnh hưởng hành vi hoặc khả năng bảo trì, tránh kéo dài tranh luận.

### Không cho nhau thời gian suy nghĩ

Trao đổi liên tục hoặc đổi vai quá dày có thể làm mất tập trung. Chọn nhịp phù hợp với nhiệm vụ, cho driver thời gian thử giải pháp và dừng ở điểm chuyển giao tự nhiên.

### Chỉ kiểm tra happy path

Người viết test cần chủ động đề xuất trường hợp biên, lỗi và điều kiện không hợp lệ. Người triển khai cũng nên hỏi liệu một nhánh quan trọng có chưa được kiểm tra hay không.

## Cách xử lý khi hai người không đồng thuận

Không phải bất đồng nào cũng cần giải quyết bằng ý kiến của người nhiều kinh nghiệm hơn. Có thể dùng trình tự sau:

1. Nêu rõ điều hai người đang bất đồng: yêu cầu, expected result, thiết kế hay phong cách.
2. Tìm ví dụ đầu vào cụ thể làm rõ hai cách hiểu.
3. Đối chiếu tài liệu hoặc hỏi người có quyền quyết định nghiệp vụ nếu yêu cầu chưa rõ.
4. Nếu là lựa chọn kỹ thuật, so sánh ảnh hưởng tới tính đơn giản, khả năng kiểm thử và khả năng thay đổi.
5. Ghi lại quyết định khi nó ảnh hưởng đến các phần khác hoặc có thể cần xem lại.

Nếu vẫn chưa thể quyết định, hãy giữ phạm vi nhỏ, tránh xây thêm abstraction dựa trên giả định và xin hỗ trợ từ thành viên phù hợp. Mục tiêu là tiến triển có căn cứ, không phải buộc một người phải nhượng bộ.

## Lộ trình luyện tập theo cặp

| Giai đoạn | Hoạt động | Dấu hiệu đạt |
| --- | --- | --- |
| 1. Làm quen vai trò | Thực hành driver/navigator trên một hàm đơn giản | Hai người biết cách đổi quyền điều khiển và trao đổi mục tiêu |
| 2. Pair ping-pong | Luân phiên người viết test thất bại và người triển khai mã xanh | Cả hai đều thực hiện được cả hai vai trò |
| 3. Trường hợp biên | Thêm ngưỡng, dữ liệu rỗng và đầu vào không hợp lệ | Test thể hiện rõ quy tắc và assertion đủ mạnh |
| 4. Refactor chung | Cùng cải thiện tên, trách nhiệm và cấu trúc sau khi test xanh | Không đổi hành vi ngoài ý muốn; test vẫn xanh |
| 5. Phụ thuộc | Dùng stub/fake cho repository, gateway hoặc clock | Cặp đôi biết chọn test double theo mục tiêu |
| 6. Pair từ xa | Chia sẻ IDE, terminal và đổi quyền điều khiển | Cả hai cùng quan sát được trạng thái và test output |
| 7. Tự đánh giá | Review diff và phản hồi về cách cộng tác | Có điểm cải thiện cụ thể cho phiên tiếp theo |

## Checklist cho một phiên Pair TDD

- Hai người thống nhất một hành vi nhỏ và ví dụ cụ thể trước khi viết mã.
- Test được viết trước implementation và đã quan sát thất bại vì đúng lý do.
- Người viết test và người triển khai luân phiên qua các vòng.
- Driver có không gian suy nghĩ; navigator đặt câu hỏi và theo dõi rủi ro.
- Mỗi vòng chỉ bổ sung lượng mã tối thiểu để làm test xanh.
- Refactor diễn ra sau khi có test xanh và được kiểm tra lại.
- Test có tên rõ, dữ liệu có ý nghĩa và assertion đủ mạnh.
- Phụ thuộc được thay thế có chủ đích; không mock mọi thứ theo thói quen.
- Bất đồng về yêu cầu được làm rõ bằng ví dụ hoặc xác nhận với người phụ trách.
- Cuối phiên, cả hai xem diff, chạy test liên quan và ghi lại quyết định cần thiết.

Pair TDD phát huy giá trị khi hai người cùng sở hữu hành vi và thiết kế, đồng thời luân phiên viết test với triển khai. Vòng Red–Green–Refactor nhỏ tạo nhịp trao đổi dựa trên bằng chứng; việc đổi vai giúp kiến thức không tập trung vào một người. Khi cặp đôi giữ giao tiếp tôn trọng, test mô tả đúng hợp đồng và refactor được bảo vệ bởi bộ kiểm thử, nhóm có thể phát triển phần mềm với phản hồi nhanh và khả năng bảo trì tốt hơn.
