# Vì sao độ bao phủ cao chưa chứng minh assertion đủ mạnh

Độ bao phủ kiểm thử (test coverage) cho biết phần mã nào đã được thực thi khi chạy một bộ kiểm thử. Đây là tín hiệu hữu ích để tìm vùng mã chưa có test, nhưng không cho biết kiểm thử có xác nhận đúng kết quả hay phát hiện được lỗi hay không. Một test có thể chạy qua mọi dòng lệnh của phương thức rồi vẫn xanh khi kết quả nghiệp vụ sai, bởi vì nó không có assertion hoặc assertion quá yếu.

Trong **Thực hành Test-Driven Development theo chu trình Red–Green–Refactor**, kiểm thử phải mô tả hành vi bằng ví dụ thất bại trước khi triển khai, làm mã tối thiểu để test xanh và bảo vệ hành vi khi refactor. Vì vậy, đánh giá chất lượng bộ test cần xem cả độ bao phủ lẫn sức mạnh của assertion. Bài viết này giải thích các giới hạn của coverage, cách nhận diện test yếu, cách dùng mutation testing và cách cải thiện test suite bằng JUnit.

## Coverage đo điều gì?

Coverage là phép đo mức độ mã được thực thi trong một lần chạy kiểm thử. Tùy công cụ và cấu hình, báo cáo có thể gồm nhiều loại:

| Chỉ số | Ý nghĩa | Điều không thể kết luận chỉ từ chỉ số đó |
| --- | --- | --- |
| Line coverage | Tỷ lệ dòng lệnh được thực thi ít nhất một lần | Dòng đó đã được kiểm tra kết quả đúng hay chưa |
| Statement coverage | Tỷ lệ câu lệnh được thực thi | Mọi kết quả hoặc nhánh quyết định đều đã được xác nhận |
| Branch coverage | Tỷ lệ nhánh quyết định được đi qua, thường gồm cả true và false | Điều kiện phức hợp đã được kiểm tra đầy đủ theo từng thành phần |
| Method coverage | Tỷ lệ phương thức được gọi | Phương thức đã được kiểm tra với dữ liệu đủ đa dạng |
| Condition coverage | Mức độ các điều kiện con nhận cả true và false | Mọi tổ hợp điều kiện hoặc mọi đường đi đều đã được kiểm tra |

Ví dụ, một test gọi `calculateDiscount()` sẽ làm các dòng trong phương thức được thực thi. Nếu test chỉ xác nhận kết quả khác `null`, coverage có thể tăng đáng kể dù mức kiểm tra thực tế rất thấp.

Coverage trả lời câu hỏi **“mã nào đã chạy?”**. Assertion trả lời câu hỏi **“test đã chứng minh điều gì?”**. Hai câu hỏi có liên quan nhưng không thay thế cho nhau.

## Ví dụ: coverage cao nhưng test vẫn yếu

Giả sử ứng dụng áp dụng giảm giá 10% cho thành viên khi tổng đơn hàng đạt ít nhất 500.000 đồng:

```java
final class DiscountCalculator {
    int discountFor(int subtotal, boolean member) {
        if (member && subtotal >= 500_000) {
            return subtotal / 10;
        }
        return 0;
    }
}
```

Một test yếu có thể gọi phương thức nhưng không kiểm tra kết quả:

```java
import org.junit.jupiter.api.Test;

class DiscountCalculatorWeakTest {
    @Test
    void calculatesDiscount() {
        var calculator = new DiscountCalculator();

        calculator.discountFor(600_000, true);
    }
}
```

Test này có thể làm cả hai nhánh của `if` được thực thi nếu thêm một lời gọi cho khách không phải thành viên. Báo cáo line/branch coverage khi đó có thể rất cao, nhưng nếu implementation trả về `0` cho mọi trường hợp, test vẫn xanh. Không có assertion nào kiểm tra chính sách giảm giá.

Ngay cả khi có assertion, kiểm tra quá lỏng cũng không bảo vệ được hành vi:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;
import org.junit.jupiter.api.Test;

class DiscountCalculatorWeakAssertionTest {
    @Test
    void memberReceivesDiscountAtThreshold() {
        var calculator = new DiscountCalculator();

        int discount = calculator.discountFor(500_000, true);

        assertTrue(discount >= 0);
    }
}
```

Nếu phương thức luôn trả `0`, assertion `discount >= 0` vẫn đúng. Test không thể phân biệt kết quả đúng là `50_000` với kết quả sai là `0`.

## Assertion mạnh cần xác nhận đúng hợp đồng

Assertion mạnh xác nhận một kết quả cụ thể hoặc một thuộc tính có ý nghĩa của hành vi. Nó phải thất bại khi implementation vi phạm yêu cầu cần bảo vệ.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class DiscountCalculatorTest {
    private final DiscountCalculator calculator = new DiscountCalculator();

    @Test
    void appliesTenPercentDiscountToEligibleMember() {
        int discount = calculator.discountFor(500_000, true);

        assertEquals(50_000, discount);
    }

    @Test
    void givesNoDiscountToNonMember() {
        int discount = calculator.discountFor(500_000, false);

        assertEquals(0, discount);
    }

    @Test
    void givesNoDiscountBelowThreshold() {
        int discount = calculator.discountFor(499_999, true);

        assertEquals(0, discount);
    }
}
```

Ba test này không chỉ gọi các nhánh mà còn xác nhận kết quả của từng quy tắc. Nếu thay toán tử `>=` thành `>`, test ở đúng ngưỡng sẽ thất bại. Nếu bỏ điều kiện thành viên, test cho khách không phải thành viên sẽ thất bại. Nếu phương thức luôn trả `0`, test cho thành viên đủ điều kiện sẽ thất bại.

Một assertion tốt không nhất thiết phải so sánh một con số cố định. Có thể kiểm tra trạng thái sau hành động, ngoại lệ đúng loại, dữ liệu được lưu, hoặc một bất biến quan trọng. Điều cần thiết là assertion phải gắn với hợp đồng và đủ phân biệt hành vi đúng với những hành vi sai có khả năng xảy ra.

## Những kiểu assertion yếu thường gặp

### Chỉ kiểm tra khác null

```java
assertNotNull(result);
```

Kiểm tra khác `null` có ích khi hợp đồng chỉ yêu cầu một kết quả tồn tại. Nhưng nếu kết quả có nhiều trường quan trọng, assertion này không chứng minh các trường đó đúng. Hãy kiểm tra giá trị hoặc trạng thái cần thiết:

```java
assertNotNull(result);
assertEquals("ORD-42", result.orderId());
assertEquals(50_000, result.discount());
assertEquals(450_000, result.amountDue());
```

### Chỉ kiểm tra boolean quá rộng

```java
assertTrue(total >= 0);
```

Điều kiện này có thể bỏ qua sai lệch lớn. Nếu biết tổng phải bằng một giá trị cụ thể, hãy xác nhận trực tiếp. Nếu miền đầu vào rộng, có thể kiểm tra một thuộc tính toán học thực sự cần bảo vệ, chẳng hạn tổng không nhỏ hơn từng thành phần khi mọi thành phần không âm.

### Kiểm tra ngoại lệ nhưng không xác nhận nguyên nhân

```java
assertThrows(RuntimeException.class, () -> service.submit(command));
```

`RuntimeException` quá rộng; nhiều lỗi không liên quan có thể làm test xanh. Nếu hợp đồng quy định lỗi đầu vào, hãy kiểm tra đúng loại ngoại lệ hoặc mã lỗi:

```java
var error = assertThrows(IllegalArgumentException.class,
        () -> service.submit(command));
assertEquals("amount must be positive", error.getMessage());
```

Chỉ kiểm tra thông báo khi câu chữ đó là một phần hợp đồng ổn định. Với API, mã lỗi có cấu trúc thường bền vững hơn thông điệp hiển thị.

### Assertion không liên quan tới tên test

Nếu tên test là `rejectsExpiredToken()` nhưng assertion chỉ kiểm tra đối tượng không null, test không chứng minh token bị từ chối. Tên, dữ liệu, hành động và assertion phải cùng mô tả một hành vi.

### Assertion chỉ xác nhận lời gọi nội bộ

Xác minh một private helper được gọi hoặc một collaborator nội bộ được gọi đúng số lần có thể khóa test vào cách triển khai. Chỉ kiểm tra tương tác khi nó là một phần hợp đồng ở ranh giới, ví dụ yêu cầu thanh toán được gửi đúng số tiền hoặc email được gửi sau khi đơn được lưu.

## Coverage không cho biết dữ liệu đã đủ đa dạng

Một nhánh có thể được thực thi bằng một giá trị duy nhất nhưng vẫn có lỗi ở biên. Ví dụ, điều kiện `subtotal >= 500_000` có thể được đi qua với `600_000`, nhưng lỗi dùng nhầm `>` chỉ lộ ra ở đúng `500_000`.

Khi đánh giá test suite, cần xem dữ liệu đại diện cho các lớp tương đương và giá trị biên:

- Giá trị ngay dưới ngưỡng.
- Giá trị đúng bằng ngưỡng.
- Giá trị ngay trên ngưỡng.
- Giá trị nhỏ nhất/lớn nhất hợp lệ.
- Giá trị rỗng, thiếu hoặc null nếu hợp đồng cho phép xuất hiện.
- Dữ liệu sai định dạng hoặc ngoài miền.
- Tổ hợp điều kiện có thể làm thay đổi quyết định.

Ví dụ với chính sách chiết khấu, coverage branch có thể đạt đủ chỉ bằng hai test: một test thành viên đủ điều kiện và một test không đủ điều kiện. Nhưng hai test đó có thể chưa phân biệt trường hợp không phải thành viên với trường hợp thành viên nhưng dưới ngưỡng. Khi hai điều kiện có ý nghĩa nghiệp vụ độc lập, hãy viết test riêng để chứng minh từng điều kiện.

## Đọc báo cáo coverage đúng cách

Không nên xem một tỷ lệ tổng thể như 90% là bằng chứng rằng 90% hành vi đã được xác minh. Hãy đọc báo cáo theo vùng mã và rủi ro:

1. Tìm các lớp hoặc package có coverage thấp và đánh giá mức độ quan trọng của chúng.
2. Xem những dòng/nhánh chưa chạy có nằm trong logic nghiệp vụ, xử lý lỗi hoặc ranh giới bảo mật không.
3. Mở test đang tạo coverage cho các dòng quan trọng để kiểm tra assertion.
4. Kiểm tra dữ liệu test có bao phủ các ngưỡng và nhánh quyết định không.
5. Xem các phương thức có nhiều nhánh nhưng chỉ được kiểm tra bằng một assertion tổng quát.
6. Kết hợp coverage với review test và mutation testing thay vì tối ưu một con số duy nhất.

Coverage thấp có thể chỉ ra vùng chưa được kiểm tra, nhưng coverage cao không chứng minh test mạnh. Cũng cần cẩn trọng với mã sinh tự động, getter/setter đơn giản, mã cấu hình hoặc mã không thuộc phạm vi test: chúng có thể làm tỷ lệ tổng thể thay đổi mà không phản ánh rủi ro hành vi.

## Mutation testing: kiểm tra xem test có phát hiện thay đổi sai không

Mutation testing đánh giá sức mạnh của test bằng cách tạo các thay đổi nhỏ có chủ đích trong mã sản phẩm, gọi là **mutant**, rồi chạy lại test suite. Nếu test thất bại, mutant bị “giết” (killed). Nếu tất cả test vẫn xanh, mutant còn sống (survived), cho thấy test có thể chưa phát hiện được thay đổi đó hoặc mutant không làm thay đổi hành vi được kiểm tra.

Các mutation operator thường gặp:

- Đổi `>` thành `>=` hoặc ngược lại.
- Đổi `==` thành `!=`.
- Thay `&&` bằng `||`.
- Thay một giá trị trả về bằng `0`, `null`, `true` hoặc `false`.
- Xóa một lời gọi phương thức hoặc một câu lệnh.
- Thay phép cộng bằng phép trừ hoặc thay một toán hạng.

Với ví dụ chiết khấu, mutant đổi `subtotal >= 500_000` thành `subtotal > 500_000` chỉ bị phát hiện nếu có test ở đúng ngưỡng. Mutant bỏ điều kiện `member` chỉ bị phát hiện nếu test cho khách không phải thành viên tại hoặc trên ngưỡng.

### Ví dụ kiểm tra một mutant bằng suy luận

| Thay đổi sai | Test cần có để phát hiện |
| --- | --- |
| Luôn trả `0` | Test thành viên đủ điều kiện và mong đợi mức giảm cụ thể |
| Bỏ điều kiện thành viên | Test khách không phải thành viên tại ngưỡng |
| Đổi `>=` thành `>` | Test tại đúng ngưỡng |
| Đổi `subtotal / 10` thành `subtotal / 100` | Test xác nhận số tiền giảm chính xác |
| Trả giảm giá cho mọi đơn | Test đơn dưới ngưỡng |

Mutation testing hữu ích vì nó hỏi liệu test có phát hiện một số lỗi cụ thể hay không. Tuy nhiên, mutation score không phải xác suất phần mềm không có lỗi. Mutant có thể tương đương (equivalent mutant), không thể kích hoạt, hoặc không đại diện cho loại lỗi quan trọng của hệ thống.

## Dùng PIT với dự án Java

PIT (PITest) là công cụ mutation testing phổ biến cho Java. Nó tạo mutant trên bytecode và chạy test để xác định mutant nào bị giết hoặc còn sống. Có thể cấu hình PIT qua plugin Maven hoặc Gradle; phiên bản plugin và cấu hình cần tương thích với Java, JUnit và build tool của dự án.

Ví dụ cấu hình Gradle minh họa:

```groovy
plugins {
    id "info.solidsoft.pitest" version "<pitest-gradle-plugin-version>"
}

pitest {
    targetClasses = ["com.example.order.*"]
    targetTests = ["com.example.order.*Test"]
    threads = 4
    outputFormats = ["HTML", "XML"]
}
```

Thay placeholder bằng phiên bản plugin phù hợp với dự án và kiểm tra cấu hình JUnit 5 plugin tương ứng nếu cần. Giới hạn `targetClasses` vào một package quan trọng giúp bắt đầu nhanh hơn so với chạy mutation trên toàn bộ hệ thống.

Sau khi chạy PIT, xem các mutant còn sống và kiểm tra từng trường hợp:

- Test có thiếu assertion không?
- Dữ liệu có chưa chạm tới nhánh hoặc giá trị biên không?
- Mutant có tương đương về mặt hành vi trong miền đầu vào hợp lệ không?
- Test có thất bại nhưng vì lý do không liên quan đến mutant không?
- Mã có thể đơn giản hóa để loại bỏ điều kiện hoặc nhánh không cần thiết không?

Không nên thêm assertion chỉ để giết mutant nếu assertion đó kiểm tra chi tiết nội bộ không thuộc hợp đồng. Trước tiên xác định mutant có thể tạo lỗi quan sát được hay không và test nên bảo vệ hành vi nào.

## Mutation score và cách diễn giải

Mutation score thường được tính dựa trên số mutant bị giết so với số mutant có thể đánh giá, tùy cách công cụ xử lý mutant tương đương hoặc lỗi chạy. Công thức và mẫu số có thể khác giữa công cụ, vì vậy hãy đọc định nghĩa trong báo cáo thay vì tự so sánh số liệu giữa các cấu hình khác nhau.

Một mutation score thấp trong một package nghiệp vụ quan trọng là tín hiệu cần xem xét. Một score cao vẫn không chứng minh bộ test đầy đủ: mutation operator chỉ mô phỏng một tập thay đổi hữu hạn, không đại diện cho mọi lỗi logic, lỗi tích hợp, bảo mật hoặc yêu cầu chưa được hiểu.

Nên dùng mutation score để tìm điểm yếu cụ thể và theo dõi xu hướng trên cùng phạm vi/cấu hình. Không đặt một ngưỡng duy nhất làm mục tiêu cho toàn bộ dự án nếu các package có rủi ro và đặc điểm khác nhau.

## Kết hợp coverage, assertion và mutation testing

Ba góc nhìn bổ sung cho nhau:

| Góc nhìn | Câu hỏi | Cách dùng |
| --- | --- | --- |
| Coverage | Mã nào đã được thực thi? | Tìm vùng chưa có test hoặc nhánh chưa chạy |
| Assertion review | Test đang xác nhận điều gì? | Kiểm tra expected/actual, trạng thái và hợp đồng được bảo vệ |
| Mutation testing | Test có phát hiện một số thay đổi sai không? | Tìm assertion yếu hoặc dữ liệu thiếu qua mutant còn sống |

Ví dụ, coverage chỉ ra nhánh tính giảm giá đã chạy. Review assertion phát hiện test chỉ kiểm tra `discount >= 0`. Mutation testing tạo mutant trả về `0` và cho thấy test vẫn xanh. Khi đó, nhóm có bằng chứng cụ thể rằng cần kiểm tra mức giảm giá mong đợi.

Không phải dự án nào cũng cần chạy mutation testing trên mỗi commit. Có thể bắt đầu bằng các package có logic nghiệp vụ quan trọng, chạy theo lịch hoặc trong pipeline riêng. Coverage và unit test vẫn nên cung cấp phản hồi thường xuyên; mutation testing bổ sung một lớp đánh giá sâu hơn.

## Đánh giá chất lượng assertion theo hành vi

Khi review một test, hãy hỏi:

- Nếu implementation luôn trả một giá trị mặc định, test có thất bại không?
- Nếu toán tử ở ngưỡng bị đổi, test có phát hiện không?
- Nếu một điều kiện nghiệp vụ bị bỏ, test có thất bại không?
- Nếu kết quả sai nhưng vẫn khác null hoặc vẫn dương, assertion có phát hiện không?
- Test có xác nhận trạng thái sau hành động hoặc dữ liệu được lưu khi đó là hợp đồng không?
- Assertion có kiểm tra đúng loại lỗi hoặc mã lỗi quan trọng không?
- Tên test, dữ liệu và assertion có cùng mô tả một hành vi không?
- Test có thể chạy xanh vì không có assertion, vì assertion không được thực thi hoặc vì test không chạm đúng nhánh không?

Một test tốt thường có cấu trúc Arrange–Act–Assert rõ ràng. Chuẩn bị dữ liệu có ý nghĩa, gọi một hành động chính và xác nhận kết quả quan sát được. Có thể có nhiều assertion nếu chúng cùng bảo vệ một hành vi, nhưng tránh gom nhiều kịch bản độc lập vào một test khó chẩn đoán.

## TDD giúp tránh test chỉ để tăng coverage

Trong TDD, test được viết trước khi mã sản phẩm được triển khai. Điều này giúp tránh thói quen viết test sau chỉ để thực thi các dòng hiện có. Một vòng làm việc có chất lượng:

1. **Red:** viết test mô tả một hành vi hoặc trường hợp biên chưa được đáp ứng; chạy và xác nhận thất bại vì đúng lý do.
2. **Green:** viết mã tối thiểu để assertion cụ thể thành công.
3. **Refactor:** cải thiện cấu trúc trong khi giữ test xanh.
4. **Đánh giá test:** cân nhắc liệu một thay đổi sai hợp lý có làm test thất bại không; dùng mutation testing khi phù hợp.

Nếu test chỉ được thêm sau khi implementation hoàn tất để tăng coverage, người viết có thể vô tình kiểm tra lại chính hành vi đang có mà không xác nhận yêu cầu. Viết test trước buộc nhóm nêu rõ expected result trước khi biết mã sẽ được cài đặt thế nào.

## Những sai lầm khi chạy theo tỷ lệ coverage

### Đặt mục tiêu coverage cao bằng mọi giá

Một ngưỡng coverage chung có thể khuyến khích viết test cho getter/setter hoặc nhánh ít rủi ro trong khi logic quan trọng vẫn có assertion yếu. Dùng coverage như chỉ báo và đánh giá theo rủi ro của từng vùng mã.

### Viết test chỉ để thực thi dòng lệnh

Test gọi phương thức nhưng không có assertion có thể làm báo cáo đẹp hơn mà không bảo vệ hành vi. Khi review, hãy xác định test sẽ thất bại trước thay đổi sai nào.

### Dùng assertion quá rộng

`assertNotNull`, `assertTrue(result >= 0)` hoặc `assertThrows(RuntimeException.class, ...)` có thể hợp lệ trong một số hợp đồng, nhưng thường chưa đủ nếu yêu cầu cụ thể hơn. Kiểm tra giá trị, trạng thái hoặc loại lỗi có ý nghĩa.

### Chạy mutation testing mà không xem mutant

Một con số mutation score không giải thích test suite thiếu gì. Hãy đọc mutant còn sống và quyết định liệu cần thêm test, cải thiện assertion hay loại bỏ mutant tương đương.

### Giết mutant bằng kiểm tra chi tiết nội bộ

Mock mọi lời gọi hoặc kiểm tra thứ tự private method có thể giết mutant nhưng làm test dễ vỡ. Ưu tiên kiểm tra hành vi bên ngoài và hợp đồng ở ranh giới.

### Bỏ qua test chập chờn

Flaky test có thể làm pipeline mất độ tin cậy. Test không xác định không cung cấp bằng chứng mạnh dù coverage cao. Kiểm soát thời gian, dữ liệu, trạng thái dùng chung và phụ thuộc bên ngoài.

## Quy trình đánh giá test suite

Có thể dùng trình tự sau trong review định kỳ:

1. **Xác định vùng rủi ro:** chọn logic nghiệp vụ, xử lý tiền, phân quyền, trạng thái hoặc adapter quan trọng.
2. **Đọc coverage theo package/lớp:** tìm dòng và nhánh chưa được thực thi.
3. **Đọc test tạo coverage:** xem dữ liệu, tên test và assertion có kiểm tra hợp đồng không.
4. **Thử thay đổi sai hợp lý:** suy nghĩ về các lỗi như đảo toán tử, bỏ điều kiện, trả giá trị mặc định hoặc bỏ cập nhật trạng thái.
5. **Chạy mutation testing có mục tiêu:** xem mutant còn sống trong vùng quan trọng.
6. **Cải thiện test:** bổ sung dữ liệu biên hoặc assertion cụ thể, không thêm test chỉ để tăng số lượng.
7. **Chạy lại suite và xem tính ổn định:** xác nhận test độc lập, có thể lặp lại và chạy được trong CI.

## Lộ trình thực hành

| Giai đoạn | Bài tập | Dấu hiệu đạt |
| --- | --- | --- |
| 1. Đọc coverage | Tạo báo cáo line và branch coverage cho một lớp nghiệp vụ | Giải thích được dòng/nhánh đã chạy và phần chưa chạy |
| 2. Nhận diện assertion yếu | Review test chỉ kiểm tra null, boolean chung hoặc không có assertion | Nêu được một thay đổi sai mà test hiện tại vẫn cho qua |
| 3. Cải thiện test | Viết test với expected value, trạng thái và dữ liệu biên cụ thể | Test thất bại khi hành vi sai theo hợp đồng |
| 4. Thử mutation | Chạy PIT trên một package nhỏ | Đọc được mutant killed/survived và nguyên nhân |
| 5. Xử lý mutant còn sống | Bổ sung test hoặc xác định mutant tương đương | Có lý do rõ cho mỗi thay đổi test hoặc quyết định loại trừ |
| 6. Đánh giá định kỳ | Kết hợp coverage, review assertion và mutation testing | Báo cáo phản ánh rủi ro và chất lượng hành vi, không chỉ một tỷ lệ |

## Checklist review chất lượng test suite

- Coverage được dùng để tìm vùng chưa được thực thi, không được coi là bằng chứng duy nhất về chất lượng.
- Các test quan trọng có assertion cụ thể gắn với hợp đồng nghiệp vụ.
- Test phân biệt được kết quả đúng với các kết quả sai hợp lý.
- Các ngưỡng và điều kiện độc lập có dữ liệu đại diện phù hợp.
- Ngoại lệ được kiểm tra đúng loại hoặc mã lỗi khi hợp đồng yêu cầu.
- Assertion không khóa test vào chi tiết nội bộ không cần thiết.
- Mutation testing được dùng có mục tiêu và mutant còn sống được xem xét.
- Mutant tương đương được phân biệt với lỗ hổng thật trong test.
- Test suite chạy ổn định, độc lập và có thể tái tạo lỗi.
- TDD được dùng để xác định expected behavior trước khi triển khai.

Độ bao phủ cao cho biết bộ test đã đi qua nhiều phần mã, nhưng chỉ assertion có ý nghĩa mới xác nhận hành vi. Khi kết hợp báo cáo coverage với review assertion và mutation testing, nhóm có thể phát hiện test chỉ chạy mà không kiểm tra, bổ sung dữ liệu biên và bảo vệ các quy tắc quan trọng. Đó là cách đánh giá test suite phù hợp với mục tiêu của Red–Green–Refactor: phản hồi nhanh và bằng chứng đáng tin cậy khi phần mềm thay đổi.
