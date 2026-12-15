# Xử lý trường hợp ca mới chạy thành công ngay từ đầu

Trong chu trình Red–Green–Refactor, bước Red yêu cầu kiểm thử mới thất bại vì hành vi cần xây dựng chưa được đáp ứng. Tuy nhiên, đôi khi lập trình viên viết một ca kiểm thử, chạy lần đầu và thấy kết quả thành công ngay. Trạng thái này thường được gọi là **Green ngay lần đầu**.

Green ngay lần đầu không tự động chứng minh kiểm thử sai. Có thể hành vi đã tồn tại trong mã nguồn, được kế thừa từ thành phần khác hoặc đã được triển khai trước đó. Nhưng cũng có thể kiểm thử không thực sự chạy, assertion chưa kiểm tra điều cần kiểm tra, dữ liệu chuẩn bị sai hoặc build đang chạy nhầm mã. Cần xác định nguyên nhân trước khi quyết định bước tiếp theo.

Mục tiêu của bài này là giúp phân biệt một kiểm thử hợp lệ cho hành vi đã có với một kiểm thử chưa tạo được phản hồi Red có ý nghĩa, sau đó chọn cách tiếp tục TDD mà không làm sai lệch yêu cầu.

## 1. Red có ý nghĩa là gì?

Trong TDD, một ca mới thường đi qua ba trạng thái:

1. **Red:** kiểm thử được phát hiện và thực thi, nhưng thất bại vì mã hiện tại chưa đáp ứng hành vi mong đợi.
2. **Green:** lập trình viên viết phần mã tối thiểu để kiểm thử thành công.
3. **Refactor:** cải thiện cấu trúc mã trong khi giữ các kiểm thử tiếp tục chạy đạt.

Điểm quan trọng là Red phải đến từ **sự khác biệt giữa hành vi hiện tại và hành vi được mô tả trong kiểm thử**. Một lỗi biên dịch do thiếu dependency, một test không được phát hiện hoặc một lệnh build không chạy test không phải là Red có ý nghĩa.

Tương tự, thông báo build thành công chưa đủ chứng minh ca kiểm thử đã chạy. Cần kiểm tra báo cáo cho biết đúng test đã được thực thi, assertion đã được đánh giá và không bị bỏ qua.

Green ngay lần đầu có thể xuất phát từ hai nhóm nguyên nhân:

- **Hành vi đã được đáp ứng:** mã hiện tại đã làm đúng điều kiểm thử mô tả. Đây có thể là tình huống hợp lệ khi làm việc với mã có sẵn.
- **Kiểm thử chưa kiểm tra đúng hành vi:** test không chạy, kiểm tra quá yếu, dùng dữ liệu sai hoặc không đi qua mã sản xuất cần kiểm tra. Khi đó, trạng thái Green chưa đáng tin cậy.

## 2. Kiểm tra trước tiên: test có thực sự được chạy không?

Khi một test mới báo thành công ngay, hãy xác nhận test runner đã phát hiện và thực thi đúng phương thức kiểm thử.

Với JUnit Jupiter, một test thông thường cần có annotation Test và nằm trong source set kiểm thử được build tool quản lý. Ví dụ:

~~~java
package com.example;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountCalculatorTest {

    @Test
    void calculatesDiscountForEligibleOrder() {
        DiscountCalculator calculator = new DiscountCalculator();

        assertEquals(900, calculator.totalAfterDiscount(1000));
    }
}
~~~

Sau khi chạy, báo cáo cần cho thấy lớp và phương thức này đã được thực thi. Ví dụ kết quả tóm tắt của một lần chạy có thể có dạng:

~~~text
Tests run: 1, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
~~~

Các con số phải phản ánh đúng test đang kiểm tra. Nếu kết quả báo không có test nào được chạy, hoặc test nằm trong danh sách skipped, build thành công không có nghĩa là hành vi đã được xác minh.

Một số điểm cần kiểm tra:

- Tệp test nằm trong thư mục kiểm thử, ví dụ src/test/java của Maven.
- Tên lớp và phương thức phù hợp với quy ước phát hiện test của build tool.
- Annotation Test được import từ org.junit.jupiter.api.Test nếu dự án sử dụng JUnit Jupiter.
- Maven Surefire hoặc tác vụ Gradle test được cấu hình để chạy JUnit Platform.
- Không có cấu hình lọc test khiến lớp hoặc phương thức mới bị loại khỏi lần chạy.
- Test không bị đánh dấu Disabled, bị bỏ qua bởi assumption hoặc bị điều kiện môi trường loại khỏi lần chạy.
- Lệnh được chạy đúng module và đúng source set của dự án.

Khi nghi ngờ test discovery, hãy chạy riêng lớp hoặc phương thức kiểm thử bằng wrapper của dự án và đọc báo cáo chi tiết. Với Maven, có thể dùng tùy chọn chọn lớp test của Surefire; với Gradle, có thể dùng bộ lọc test của tác vụ test. Sau đó xác nhận báo cáo nêu đúng tên test vừa thêm.

## 3. Kiểm tra assertion có thực sự chứng minh hành vi không

Một test có thể chạy thành công nhưng assertion không kiểm tra điều cần kiểm tra. Hãy đọc từng assertion và tự hỏi: nếu mã sản xuất làm sai hành vi, assertion này có thất bại không?

Các ví dụ sau thường quá yếu:

~~~java
@Test
void calculatesDiscount() {
    DiscountCalculator calculator = new DiscountCalculator();

    assertNotNull(calculator);
}
~~~

Test này chỉ chứng minh đối tượng được tạo ra. Nó không kiểm tra phép tính giảm giá.

~~~java
@Test
void calculatesDiscount() {
    int expected = 900;

    assertEquals(expected, expected);
}
~~~

Assertion luôn đúng vì cùng một giá trị được dùng ở cả hai phía. Nó không gọi mã sản xuất.

~~~java
@Test
void calculatesDiscount() {
    DiscountCalculator calculator = new DiscountCalculator();

    calculator.totalAfterDiscount(1000);

    assertTrue(true);
}
~~~

Test gọi phương thức nhưng không xác minh kết quả. Mã có thể trả về bất kỳ giá trị nào mà test vẫn thành công.

Một test có giá trị cần gọi hành vi công khai của đối tượng cần kiểm tra, rồi so sánh kết quả thực tế với kết quả mong đợi được xác định độc lập. Ví dụ:

~~~java
@Test
void calculatesDiscountForEligibleOrder() {
    DiscountCalculator calculator = new DiscountCalculator();

    int actual = calculator.totalAfterDiscount(1000);

    assertEquals(900, actual);
}
~~~

Trong ví dụ này, assertion kiểm tra kết quả của lời gọi thực tế. Nếu quy tắc nghiệp vụ là giảm 10% cho đơn hàng đủ điều kiện, kết quả mong đợi 900 cần được xác định từ quy tắc đó, không được tính bằng chính phương thức đang kiểm tra.

Với dữ liệu tiền tệ, nên dùng BigDecimal thay vì double và xác định rõ quy tắc làm tròn. Khi so sánh BigDecimal, lưu ý equals còn xét cả scale; có thể dùng compareTo hoặc assertion phù hợp nếu hợp đồng chỉ quan tâm giá trị số.

## 4. Kiểm tra dữ liệu và nhánh thực thi

Một test có thể dùng đầu vào không đi qua nhánh cần kiểm tra. Ví dụ, yêu cầu là xác minh giảm giá cho đơn hàng đủ điều kiện, nhưng dữ liệu lại thấp hơn ngưỡng. Hoặc test khởi tạo đối tượng với trạng thái mặc định, trong khi hành vi cần kiểm tra phụ thuộc vào trạng thái đã được thiết lập.

Hãy đối chiếu bốn phần:

| Phần cần kiểm tra | Câu hỏi |
|---|---|
| Arrange | Trạng thái ban đầu có đúng điều kiện của ca không? |
| Input | Giá trị đầu vào có đi qua nhánh nghiệp vụ dự kiến không? |
| Act | Test có gọi đúng phương thức hoặc luồng công khai không? |
| Assert | Kết quả mong đợi có khác với kết quả sai có thể xảy ra không? |

Ví dụ, giả sử quy tắc giảm giá áp dụng khi tổng đơn hàng từ 1.000 trở lên:

~~~java
@Test
void appliesDiscountAtEligibilityThreshold() {
    DiscountCalculator calculator = new DiscountCalculator();

    int actual = calculator.totalAfterDiscount(1000);

    assertEquals(900, actual);
}
~~~

Ca này kiểm tra chính xác giá trị tại ngưỡng. Nếu dùng đầu vào 500, test có thể chỉ kiểm tra nhánh không giảm giá và không chứng minh điều kiện ngưỡng được xử lý đúng.

Hãy xem xét thêm giá trị ngay dưới ngưỡng, ngay trên ngưỡng, giá trị rỗng hoặc không hợp lệ nếu hợp đồng có quy định. Một ca Green ngay lần đầu có thể đơn giản là vì dữ liệu không kích hoạt nhánh mà người viết nghĩ rằng nó đang kiểm tra.

## 5. Kiểm tra test double và mock

Khi dùng mock hoặc stub, cần bảo đảm test đang xác minh hành vi của đối tượng cần kiểm tra thay vì xác minh dữ liệu do chính test double cung cấp.

Ví dụ dưới đây không kiểm tra logic của DiscountCalculator nếu calculator thực chất là mock:

~~~java
DiscountCalculator calculator = mock(DiscountCalculator.class);
when(calculator.totalAfterDiscount(1000)).thenReturn(900);

assertEquals(900, calculator.totalAfterDiscount(1000));
~~~

Test chỉ xác nhận mock trả về giá trị đã được cấu hình. Nó không chứng minh cách tính giảm giá của lớp thật.

Nếu mục tiêu là kiểm tra logic của DiscountCalculator, hãy tạo đối tượng thật và chỉ thay thế những phụ thuộc bên ngoài cần cô lập. Mock phù hợp khi kiểm tra tương tác thuộc hợp đồng, chẳng hạn một dịch vụ nghiệp vụ phải gửi yêu cầu đến cổng thanh toán sau khi xác nhận đơn hàng. Stub phù hợp để cung cấp phản hồi cố định từ phụ thuộc; fake phù hợp khi cần một triển khai đơn giản có thể hoạt động trong bộ nhớ.

Khi test dùng dependency injection, hãy kiểm tra đúng implementation được truyền vào. Một cấu hình test có thể vô tình dùng fake đã thực hiện sẵn quy tắc, khiến test xanh mà lớp sản xuất dự định kiểm tra chưa được gọi.

## 6. Kiểm tra mã thực thi và môi trường build

Đôi khi test chạy trên mã khác với mã lập trình viên vừa sửa. Điều này có thể xảy ra khi:

- Chạy nhầm module hoặc project con.
- IDE và wrapper dùng cấu hình build khác nhau.
- Có nhiều lớp cùng tên trong các package hoặc source set khác nhau.
- Build đang dùng artifact cũ hoặc kết quả biên dịch không được cập nhật.
- Test chạy trên profile, biến môi trường hoặc cấu hình khác với dự kiến.

Hãy xác nhận đường dẫn lớp được import, module đang chạy và JDK mà Maven hoặc Gradle sử dụng. Khi cần, chạy lại test mục tiêu bằng wrapper từ đúng thư mục dự án và dùng tác vụ clean test nếu có căn cứ nghi ngờ kết quả build cũ. Không nên lạm dụng clean như một phản xạ thay cho việc kiểm tra báo cáo và cấu hình.

Nếu test phụ thuộc vào ngày giờ, múi giờ, locale, dữ liệu dùng chung hoặc dịch vụ bên ngoài, hãy kiểm tra các yếu tố này có khiến test đi qua nhánh khác nhau giữa các lần chạy hay không. Kiểm thử TDD nên kiểm soát những phụ thuộc không thuộc phạm vi của hành vi đang xác minh.

## 7. Dùng phép thử có chủ đích để xác nhận test nhạy với lỗi

Sau khi kiểm tra cấu trúc và dữ liệu, có thể xác nhận test có khả năng phát hiện sai lệch bằng một phép thử có chủ đích.

Cách đơn giản là tạm thời thay đổi expected value thành một giá trị chắc chắn sai:

~~~java
assertEquals(901, actual);
~~~

Chạy lại test. Nếu test thất bại với chênh lệch giữa expected và actual, assertion đang hoạt động và test được thực thi. Sau khi xác nhận, khôi phục expected value đúng theo yêu cầu.

Cách mạnh hơn là dùng tư duy mutation testing: tạm thời thay đổi một nhánh trong mã sản xuất theo hướng làm sai hành vi, rồi kiểm tra xem test có phát hiện thay đổi đó không. Ví dụ, nếu logic giảm giá bị bỏ qua, test áp dụng giảm giá phải thất bại. Sau phép thử, khôi phục mã sản xuất ngay và xác nhận test lại chạy với implementation đúng.

Không giữ thay đổi sai trong mã nguồn hoặc commit mutation thử nghiệm. Mục đích là kiểm tra sức phát hiện của test, không phải tạo một Red giả để hoàn tất nghi thức. Nếu test vẫn xanh sau một thay đổi đáng lẽ làm sai kết quả, hãy xem lại assertion, dữ liệu, nhánh được gọi và độ bao phủ hành vi.

Các công cụ mutation testing có thể tự động tạo nhiều biến thể sai có kiểm soát và báo mutation nào bị test phát hiện. Đây là cách hữu ích để đánh giá chất lượng bộ test, đặc biệt khi dự án có nhiều quy tắc và nhánh logic.

## 8. Nếu mã hiện tại đã đáp ứng hành vi thì làm gì?

Sau khi xác nhận test được thực thi, assertion đủ mạnh, dữ liệu đúng và mã thực sự được gọi, có thể kết luận hành vi đã tồn tại trong implementation hiện tại. Khi đó Green ngay lần đầu là kết quả hợp lệ.

Tình huống này thường gặp khi:

- Bổ sung test cho mã cũ chưa có kiểm thử.
- Một hành vi được triển khai như hệ quả của tính năng trước đó.
- Lớp cha hoặc thành phần dùng chung đã cung cấp hành vi cần thiết.
- Một thay đổi trước đây đã vô tình hoặc chủ ý đáp ứng yêu cầu mới.
- Test mới mô tả một trường hợp mà implementation hiện tại đã hỗ trợ.

Hãy xử lý theo các bước sau:

1. **Giữ lại test nếu nó mô tả đúng hợp đồng.** Test xanh vẫn có giá trị hồi quy, giúp bảo vệ hành vi đã tồn tại trước những thay đổi sau này.
2. **Ghi nhận rằng hành vi đã có.** Không báo cáo rằng test này đã dẫn dắt implementation theo đúng chu trình Red–Green nếu nó chưa từng tạo ra phản hồi Red.
3. **Đánh giá các ca còn thiếu.** Quay lại test list và chọn hành vi tiếp theo chưa được đáp ứng, hoặc một ranh giới/rủi ro chưa được kiểm tra.
4. **Tiếp tục TDD với ca mới.** Viết test cho hành vi chưa có, xác nhận Red đúng nguyên nhân, rồi triển khai phần mã tối thiểu.
5. **Refactor khi có lý do.** Nếu test mới cho thấy thiết kế hiện tại đã đủ, không cần thay đổi cấu trúc chỉ để tạo cảm giác có hoạt động.

Có thể xem test được thêm vào mã cũ như một **characterization test** khi mục tiêu là ghi lại hành vi đang tồn tại. Nếu hành vi đã đúng theo yêu cầu, test này trở thành lớp bảo vệ cho hợp đồng đó. Nếu hành vi hiện tại không đúng yêu cầu, test cần thể hiện kết quả đúng và thất bại cho đến khi mã được sửa.

## 9. Bảng chẩn đoán và hướng xử lý

| Quan sát | Nguyên nhân có thể | Việc nên làm |
|---|---|---|
| Build thành công nhưng số test chạy bằng 0 | Test không được phát hiện hoặc chạy nhầm module | Kiểm tra source set, tên lớp, annotation và bộ lọc |
| Test được đánh dấu skipped | Disabled, assumption hoặc điều kiện môi trường | Xem lý do bỏ qua và cấu hình điều kiện |
| Assertion luôn đúng | So sánh hai giá trị giống nhau hoặc chỉ kiểm tra hằng số | Viết expected độc lập và xác minh kết quả của đối tượng thật |
| Test gọi phương thức nhưng không kiểm tra kết quả | Thiếu assertion hoặc assertion không liên quan | Xác định hậu điều kiện quan sát được |
| Test dùng mock trả sẵn expected | Đang kiểm tra mock thay vì implementation | Tạo đối tượng thật, chỉ mock phụ thuộc ngoài phạm vi |
| Đầu vào không đi qua nhánh cần kiểm tra | Arrange hoặc dữ liệu sai | Chọn lại trạng thái và giá trị biên phù hợp |
| Test chạy trên mã cũ hoặc module khác | Cấu hình IDE/wrapper hoặc artifact không khớp | Chạy test mục tiêu bằng wrapper đúng project và xác minh module |
| Test đúng, chạy đủ, mã hiện tại đáp ứng yêu cầu | Hành vi đã tồn tại | Giữ test như regression/characterization test và chọn ca còn thiếu |
| Test vẫn xanh khi logic bị làm sai có chủ đích | Test không nhạy với hành vi đó | Sửa assertion, dữ liệu hoặc phạm vi kiểm tra |

## 10. Quy trình xử lý Green ngay lần đầu

Khi gặp tình huống này, thực hiện theo thứ tự:

1. **Đọc báo cáo test:** xác nhận đúng lớp và phương thức đã chạy, không bị skipped.
2. **Đọc lại assertion:** xác định test đang kiểm tra kết quả thực tế nào và expected có độc lập hay không.
3. **Kiểm tra Arrange và Act:** xác nhận trạng thái, đầu vào và lời gọi đi qua nhánh cần kiểm tra.
4. **Kiểm tra test double:** chắc chắn implementation cần kiểm tra được gọi, không phải mock tự trả expected.
5. **Kiểm tra build target:** xác nhận đúng module, JDK, source set và mã nguồn được thực thi.
6. **Thử độ nhạy của test:** dùng expected sai có chủ đích hoặc mutation tạm thời để xác nhận test phát hiện sai lệch.
7. **Đưa ra kết luận:** nếu test có lỗi thì sửa test; nếu hành vi đã có thì giữ test và ghi nhận; nếu hành vi chưa có nhưng test vẫn xanh thì tiếp tục tìm lỗi trong setup, nhánh hoặc môi trường.

Không nên thay đổi expected value chỉ để làm test thất bại, cũng không nên sửa mã sản xuất để tạo ra một lỗi nhân tạo. Red chỉ có giá trị khi phản ánh một yêu cầu chưa được đáp ứng.

## 11. Ví dụ quyết định bước tiếp theo

Giả sử nhóm đang làm tính năng giảm giá 10% cho đơn hàng từ 1.000 trở lên. Lập trình viên viết test kiểm tra đơn hàng 1.000 và thấy kết quả 900 ngay lần đầu.

Sau khi chẩn đoán:

- Test runner xác nhận phương thức đã chạy.
- Test gọi đối tượng DiscountCalculator thật.
- Assertion so sánh kết quả với 900 được xác định từ yêu cầu.
- Đầu vào 1.000 đúng tại ngưỡng.
- Implementation hiện tại đã có logic giảm 10%.
- Khi tạm thay expected thành 901, test thất bại.

Kết luận: test hợp lệ và implementation hiện tại đã đáp ứng hành vi. Giữ test để bảo vệ quy tắc giảm giá tại ngưỡng. Tiếp theo có thể chọn ca kiểm tra đơn hàng 999 để xác nhận không giảm giá dưới ngưỡng, hoặc 1.001 để kiểm tra phía trên ngưỡng. Nếu một trong những ca đó thất bại, đó là điểm bắt đầu Red cho hành vi còn thiếu.

Nếu phép thử expected sai vẫn xanh, chưa thể kết luận implementation đúng. Hãy kiểm tra lại test discovery, assertion, dữ liệu và mã được gọi trước khi tiếp tục.

## 12. Checklist trước khi chấp nhận một ca Green ngay lần đầu

- [ ] Báo cáo xác nhận đúng test đã được thực thi.
- [ ] Test không bị skipped hoặc loại khỏi lần chạy.
- [ ] Assertion kiểm tra kết quả thực tế từ đối tượng cần kiểm tra.
- [ ] Expected value được xác định độc lập với implementation.
- [ ] Arrange tạo đúng trạng thái và dữ liệu cần thiết.
- [ ] Act gọi đúng hành vi công khai.
- [ ] Mock/stub không thay thế nhầm logic đang cần kiểm tra.
- [ ] Build chạy đúng module, source set và JDK.
- [ ] Test thất bại khi expected bị thay bằng giá trị sai có chủ đích.
- [ ] Nếu implementation đã đáp ứng hành vi, test được giữ như kiểm thử hồi quy và test list được cập nhật.

Green ngay lần đầu là tín hiệu để điều tra, không phải lý do để cố tạo lỗi. Khi test thật sự kiểm tra đúng hành vi và mã hiện tại đã đáp ứng, hãy ghi nhận điều đó rồi chọn ca tiếp theo. Khi test chưa đáng tin cậy, sửa nguyên nhân để mỗi lần Red–Green–Refactor đều cung cấp phản hồi đúng và giúp thiết kế tiến lên dựa trên yêu cầu thực tế.

