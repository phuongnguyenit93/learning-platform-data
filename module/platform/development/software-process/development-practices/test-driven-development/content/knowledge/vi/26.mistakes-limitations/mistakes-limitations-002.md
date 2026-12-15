# Bỏ qua xác nhận bước Đỏ và không biết kiểm thử có thể phát hiện lỗi hay không

Trong Test-Driven Development (TDD), viết test trước chỉ có ý nghĩa khi ta xác nhận test thực sự phát hiện hành vi còn thiếu. Nếu viết test rồi chạy thấy xanh ngay, có thể test đang kiểm tra một hành vi đã tồn tại, chưa gọi đúng mã cần kiểm tra, bị bỏ qua hoặc có assertion quá yếu. Nếu test đỏ vì lỗi cấu hình, dữ liệu chuẩn bị hay môi trường, ta cũng chưa có bằng chứng rằng nó đang bảo vệ quy tắc nghiệp vụ.

**Bước Đỏ (Red)** cần tạo ra một thất bại có chủ đích: test được phát hiện và thực thi, đi đến hành vi cần kiểm tra, rồi thất bại vì kết quả hiện tại chưa đáp ứng yêu cầu. Sau khi mã chuyển xanh, cần kiểm tra thêm test có đủ nhạy để phát hiện một lỗi có thể xảy ra hay không. Một test chỉ chạy qua mã không đồng nghĩa test có thể bắt được regression.

Bài học này hướng dẫn cách xác nhận nguyên nhân thất bại trong Red, phân biệt lỗi assertion với lỗi biên dịch và lỗi chuẩn bị, kiểm tra test có thật sự gọi mã sản phẩm, rồi dùng thay đổi có chủ đích (mutation) để đánh giá khả năng phát hiện lỗi. Các ví dụ sử dụng Java và JUnit 5.

## 1. Vì sao không được bỏ qua bước Đỏ?

Chu trình Red–Green–Refactor dựa trên một chuỗi bằng chứng:

1. Test mới mô tả một hành vi cụ thể mà sản phẩm cần có.
2. Test thất bại trước khi triển khai hành vi đó.
3. Mã sản phẩm được bổ sung để làm test thành công.
4. Sau khi refactor, test tiếp tục bảo vệ cùng hành vi.

Nếu bỏ qua việc chạy test trước khi viết mã, ta không biết test có thực sự phát hiện phần thiếu hay không. Test có thể:

- Luôn xanh vì assertion không kiểm tra kết quả quan trọng.
- Không chạy vì cấu hình test discovery sai hoặc bị đánh dấu disabled.
- Chỉ kiểm tra dữ liệu test chuẩn bị, không gọi thành phần sản phẩm.
- Chạy vào nhánh khác với nhánh mà yêu cầu muốn bảo vệ.
- Đỏ do lỗi setup, NullPointerException hoặc thiếu dependency thay vì do hành vi còn thiếu.
- Được viết theo chính kết quả hiện tại của mã, dù kết quả đó trái yêu cầu.

Một test chỉ trở thành bằng chứng hữu ích khi biết rõ nó đã chạy, đã kiểm tra điều gì và thất bại vì lý do nào.

## 2. Thế nào là một kết quả Đỏ có ý nghĩa?

Giả sử yêu cầu nghiệp vụ là: đơn có từ năm sản phẩm trở lên được giảm 5% trên subtotal. Với subtotal 10.000 đồng và năm sản phẩm, kết quả cần giảm là 500 đồng.

Một kết quả Đỏ có ý nghĩa có các dấu hiệu:

- Framework tìm thấy test và xác nhận test đã được thực thi.
- Phần Arrange tạo được dữ liệu hợp lệ.
- Phần Act gọi đúng phương thức hoặc use case cần kiểm tra.
- Assertion so sánh kết quả thực tế với kết quả được xác định từ yêu cầu.
- Thất bại cho thấy actual khác expected ở chính hành vi đó.

Ví dụ thông báo thất bại hữu ích:

~~~text
expected: <500>
 but was: <0>
~~~

Thông báo này cho thấy test đã nhận được kết quả từ phép tính giảm giá, nhưng mã hiện tại trả về 0 thay vì 500.

Các trường hợp sau chưa đủ để kết luận hành vi đã được kiểm tra:

| Kết quả chạy | Ý nghĩa | Việc cần làm |
|---|---|---|
| Assertion thất bại với expected/actual đúng quy tắc | Bằng chứng Red tốt | Có thể triển khai hành vi |
| Test không được tìm thấy | Test chưa chạy | Sửa test discovery hoặc lệnh chạy |
| Test bị skipped/disabled | Không có bằng chứng thực thi | Tìm lý do bị bỏ qua |
| Biên dịch thất bại vì thiếu kiểu hoặc phương thức | API chưa đủ để chạy test | Tạo chữ ký tối thiểu rồi chạy lại nếu phù hợp |
| NullPointerException trong Arrange hoặc setup | Dữ liệu test chưa được chuẩn bị đúng | Sửa setup trước khi đánh giá hành vi |
| Lỗi kết nối hoặc timeout không liên quan | Môi trường hoặc phụ thuộc gây đỏ | Cô lập phụ thuộc hoặc sửa môi trường |
| Test xanh dù hành vi chưa được triển khai | Test không phát hiện phần thiếu | Kiểm tra assertion, đường đi và dữ liệu |

Không phải mọi lỗi biên dịch ở lần đầu đều sai. Khi test tham chiếu đến một API chưa tồn tại, compiler có thể báo thiếu lớp hoặc phương thức. Đó là tín hiệu cho biết mã chưa có cấu trúc tối thiểu để test chạy. Tuy nhiên, lỗi biên dịch không chứng minh assertion sẽ phát hiện hành vi sai. Khi có thể, hãy thêm chữ ký tối thiểu với kết quả tạm thời để test thực thi và thất bại tại assertion mong đợi.

## 3. Viết test từ yêu cầu, không lấy kết quả hiện tại làm expected

Trước khi viết test, hãy chuyển yêu cầu thành một ví dụ cụ thể:

| Đầu vào | Điều kiện | Kết quả mong đợi |
|---|---|---:|
| Subtotal 10.000, 4 sản phẩm | Dưới ngưỡng | 0 đồng |
| Subtotal 10.000, 5 sản phẩm | Đúng ngưỡng | 500 đồng |
| Subtotal 10.000, 6 sản phẩm | Trên ngưỡng | 500 đồng |

Giá trị expected phải xuất phát từ quy tắc đã thống nhất. Không chạy mã hiện tại rồi chép actual vào expected chỉ để test xanh. Làm như vậy sẽ biến hành vi cũ thành tiêu chuẩn, kể cả khi nó đang sai.

Test nên kiểm tra một kết quả có ý nghĩa:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class DiscountPolicyTest {
    @Test
    void appliesFivePercentDiscountAtFiveItems() {
        DiscountPolicy policy = new DiscountPolicy();

        long discount = policy.discountFor(10_000L, 5);

        assertEquals(500L, discount);
    }
}
~~~

Test này có Arrange (tạo policy), Act (gọi discountFor) và Assert (kiểm tra mức giảm). Expected 500 được tính trực tiếp từ yêu cầu: 5% của 10.000.

Không nên viết assertion kiểu:

~~~java
assertEquals(
    subtotal * policy.discountPercentFor(itemCount) / 100,
    policy.discountFor(subtotal, itemCount)
);
~~~

Nếu discountPercentFor và discountFor cùng sử dụng một quy tắc sai, cả hai phía có thể cho kết quả giống nhau và test vẫn xanh. Expected nên độc lập, rõ ràng và đủ đơn giản để kiểm tra bằng tay.

## 4. Đưa test đến một thất bại có thể quan sát

Nếu lớp hoặc phương thức chưa tồn tại, có thể cần tạo cấu trúc tối thiểu để test biên dịch. Chẳng hạn:

~~~java
public final class DiscountPolicy {
    public long discountFor(long subtotalInCents, int itemCount) {
        return 0L;
    }
}
~~~

Đây là một implementation tạm thời có chủ ý. Chạy test ở phần trước sẽ cho:

~~~text
expected: <500>
 but was: <0>
~~~

Lúc này ta đã xác nhận:

1. Test được phát hiện và chạy.
2. Phương thức sản phẩm được gọi.
3. Dữ liệu đã đến phương thức.
4. Assertion kiểm tra kết quả theo yêu cầu.
5. Implementation tạm thời chưa đáp ứng quy tắc nên test đỏ.

Không cần giữ placeholder này lâu hơn mức cần thiết. Sau khi xác nhận Red, chuyển sang Green bằng implementation tối thiểu:

~~~java
public final class DiscountPolicy {
    public long discountFor(long subtotalInCents, int itemCount) {
        if (itemCount < 5) {
            return 0L;
        }
        return subtotalInCents * 5 / 100;
    }
}
~~~

Khi chạy lại, test phải xanh. Nếu test vẫn đỏ, hãy đọc expected, actual và stack trace để xác định lỗi nằm trong điều kiện, phép tính, đơn vị tiền hay dữ liệu.

## 5. Xác nhận test thực sự được chạy

Một test có thể tồn tại trong source nhưng không được thực thi. Trước khi tin vào kết quả Red, kiểm tra:

- Test dùng annotation đúng của framework, chẳng hạn @Test từ JUnit Jupiter.
- Test nằm trong source set được build tool cấu hình.
- Lệnh chạy nhắm đúng module, class hoặc phương thức.
- Test không có @Disabled hoặc điều kiện giả định khiến nó bị bỏ qua.
- Báo cáo test cho thấy test được chạy, không chỉ cho biết build hoàn tất.
- Nếu dùng profile hoặc tag, test thuộc nhóm đang được chạy.

Ví dụ lệnh Maven:

~~~bash
./mvnw -Dtest=DiscountPolicyTest test
~~~

Ví dụ lệnh Gradle:

~~~bash
./gradlew test --tests "*DiscountPolicyTest"
~~~

Chọn lệnh phù hợp với build tool của dự án. Khi chạy trong IDE, kiểm tra đúng cấu hình JUnit 5 và đúng test class.

Nếu build báo BUILD SUCCESSFUL nhưng test count bằng 0, đó không phải bằng chứng test xanh. Hãy kiểm tra test report, số test được tìm thấy và trạng thái skipped.

## 6. Đọc đúng nguyên nhân thất bại

Khi Red xuất hiện, đừng chỉ nhìn màu đỏ. Đọc loại lỗi và vị trí lỗi:

### AssertionFailedError

Đây thường là dấu hiệu test đã chạy đến assertion nhưng expected và actual khác nhau. Hãy xác nhận actual đến từ phương thức đang kiểm tra và expected phản ánh đúng yêu cầu.

### Compilation error

Compiler chưa tạo được test executable. Kiểm tra package, import, tên lớp, chữ ký phương thức và dependency JUnit. Nếu API sản phẩm chưa tồn tại, tạo chữ ký tối thiểu hoặc điều chỉnh thiết kế test trước khi tiếp tục.

### NullPointerException hoặc lỗi setup

Test chưa đến được hành vi cần kiểm tra. Kiểm tra fixture, constructor, dữ liệu và mock/stub. Không sửa production logic để che lỗi chuẩn bị test.

### Timeout hoặc lỗi kết nối

Test có thể phụ thuộc hạ tầng hoặc đồng bộ bất đồng bộ không đúng. Nếu mục tiêu là unit test, thay dịch vụ ngoài bằng fake/stub. Nếu mục tiêu là integration test, kiểm tra môi trường và cách chờ điều kiện hoàn tất.

### Test bị skipped

Tìm annotation @Disabled, assumption không thỏa, tag filter hoặc điều kiện môi trường. Test bị bỏ qua không tạo ra bằng chứng Red hay Green.

Một thực hành hữu ích là ghi lại lý do thất bại bằng một câu: “Test thất bại vì discountFor(10000, 5) trả 0 trong khi hợp đồng yêu cầu 500.” Nếu không thể viết câu này một cách chính xác, có thể test chưa kiểm tra đúng hành vi.

## 7. Kiểm tra test có thể phát hiện lỗi sau khi đã xanh

Một test chuyển từ đỏ sang xanh chứng minh implementation hiện tại đáp ứng ví dụ đã viết. Nó chưa chứng minh test có thể phát hiện những lỗi quan trọng khác.

Sau Green, hãy tự hỏi: **Nếu một người vô tình làm hỏng quy tắc này, test có đỏ không?**

Có thể kiểm tra bằng một thay đổi sai có chủ đích, thường gọi là mutation:

1. Giữ lại implementation xanh.
2. Tạm thời thay đổi một điều kiện hoặc kết quả theo cách tạo ra lỗi hợp lý.
3. Chạy lại test liên quan.
4. Xác nhận test thất bại vì hành vi bị thay đổi.
5. Khôi phục implementation đúng.
6. Chạy lại để xác nhận test xanh.

Ví dụ, implementation đúng dùng itemCount < 5 để trả về 0. Thử tạo mutant đổi điều kiện thành itemCount <= 5:

~~~java
// Mutant có chủ đích: sai ở đúng ngưỡng năm sản phẩm.
if (itemCount <= 5) {
    return 0L;
}
return subtotalInCents * 5 / 100;
~~~

Test với năm sản phẩm phải thất bại: expected 500 nhưng actual 0. Nếu test vẫn xanh, cần kiểm tra xem test có chạy đúng class, có dùng đúng dữ liệu và có assertion kiểm tra kết quả hay không.

Sau khi xác nhận test bắt được mutant, khôi phục điều kiện đúng:

~~~java
if (itemCount < 5) {
    return 0L;
}
return subtotalInCents * 5 / 100;
~~~

Chạy lại test và xác nhận xanh. Thay đổi mutant chỉ dùng trong quá trình kiểm tra có kiểm soát; không để mã sai đó được commit hoặc phát hành.

## 8. Thử các mutant có ý nghĩa với quy tắc

Một mutant nên đại diện cho lỗi mà lập trình viên có thể vô tình tạo ra. Với quy tắc giảm giá, có thể thử:

| Quy tắc đúng | Mutant (lỗi giả lập) | Test cần phát hiện |
|---|---|---|
| Ngưỡng là từ 5 sản phẩm | Đổi >= 5 thành > 5 | Đúng 5 sản phẩm vẫn phải được giảm |
| Mức giảm là 5% | Đổi 5 thành 0 | Mức giảm phải bằng 5% |
| Dùng subtotal làm cơ sở | Tính trên số sản phẩm | Subtotal khác 0 phải cho kết quả đúng |
| Dưới ngưỡng không giảm | Trả 5% cho mọi số lượng | Bốn sản phẩm phải được giảm 0 |
| Kết quả không vượt subtotal | Bỏ giới hạn nếu chính sách yêu cầu giới hạn | Test mức giảm tối đa |

Không cần tạo mutant tùy tiện hoặc sửa mọi dòng mã. Chọn lỗi có liên quan trực tiếp đến yêu cầu và rủi ro của hành vi.

Nếu một mutant không làm test thất bại, có thể:

- Thiếu trường hợp biên.
- Assertion không kiểm tra giá trị quan trọng.
- Test không chạy hoặc gọi nhầm đối tượng.
- Mutant nằm ngoài phạm vi hành vi mà test có trách nhiệm bảo vệ.
- Mutant tương đương về mặt hành vi trong điều kiện hiện tại.

Hãy phân biệt mutant tương đương với mutant bị bỏ sót. Không phải mọi thay đổi văn bản đều tạo ra lỗi quan sát được.

## 9. Mở rộng test để bảo vệ ranh giới

Một test cho đúng ngưỡng có thể phát hiện lỗi >= thành >, nhưng vẫn chưa đủ để bảo vệ toàn bộ quy tắc. Hãy thêm trường hợp ngay dưới và ngay trên ngưỡng:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class DiscountPolicyBoundaryTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @ParameterizedTest
    @CsvSource({
        "4, 0",
        "5, 500",
        "6, 500"
    })
    void appliesDiscountAtAndAboveTheThreshold(
        int itemCount,
        long expectedDiscount
    ) {
        assertEquals(
            expectedDiscount,
            policy.discountFor(10_000L, itemCount)
        );
    }
}
~~~

Bộ test này kiểm tra ba nhóm:

- Ngay dưới ngưỡng: chưa được giảm.
- Tại ngưỡng: bắt đầu được giảm.
- Ngay trên ngưỡng: vẫn được giảm.

Nếu yêu cầu có thêm quy tắc như subtotal bằng 0, số lượng âm, làm tròn hoặc mức giảm tối đa, hãy viết test riêng cho các quy tắc đó. Không gom quá nhiều điều kiện vào một test khiến nguyên nhân thất bại khó xác định.

## 10. Những dấu hiệu của test yếu

### Không có assertion có ý nghĩa

Một phương thức có @Test nhưng không kiểm tra kết quả vẫn có thể được JUnit báo thành công:

~~~java
@Test
void calculatesDiscount() {
    DiscountPolicy policy = new DiscountPolicy();
    policy.discountFor(10_000L, 5);
}
~~~

Test này chỉ chứng minh phương thức không ném lỗi. Nó không chứng minh mức giảm là 500.

### Chỉ kiểm tra đối tượng khác null

Với kiểu đối tượng, assertNotNull có thể xác nhận kết quả được tạo ra nhưng vẫn quá yếu nếu hợp đồng yêu cầu một giá trị cụ thể. Với kiểu long nguyên thủy, assertNotNull không áp dụng; hãy dùng assertion phù hợp với kiểu dữ liệu.

### Kiểm tra dữ liệu fixture thay vì kết quả của hệ thống

Nếu test chỉ assert số lượng đầu vào trước khi gọi phương thức, nó không bảo vệ phép tính giảm giá. Assertion cần liên quan đến kết quả sau Act.

### Dùng mock để tự tạo kết quả mong đợi

Nếu mock đối tượng đang chứa chính quy tắc cần kiểm tra rồi assertion kết quả từ mock, test chỉ xác minh cấu hình test. Hãy giữ implementation của đối tượng đang kiểm tra là thật; thay thế các cộng tác viên ở ranh giới phù hợp.

### Expected được tính bằng cùng logic với production

Nếu test và production cùng gọi một hàm helper để tính expected, lỗi trong helper có thể làm cả hai cùng sai. Dùng giá trị cụ thể hoặc một phép tính độc lập, đơn giản.

### Test chạy nhưng assertion không phân biệt đúng và sai

Ví dụ, kiểm tra một danh sách chỉ có kích thước 1 trong khi yêu cầu còn quy định phần tử cụ thể. Test có thể vẫn xanh khi phần tử sai. Hãy kiểm tra các thuộc tính quan trọng của kết quả.

## 11. Độ bao phủ mã không chứng minh test có thể phát hiện lỗi

Code coverage cho biết test đã đi qua dòng, nhánh hoặc phương thức nào theo công cụ đo. Nó không cho biết assertion có đủ mạnh để phát hiện kết quả sai hay không.

Ví dụ, một test có thể gọi discountFor và đạt 100% line coverage nhưng chỉ kiểm tra rằng phương thức không ném exception. Nếu công thức giảm giá bị đổi từ 5% thành 0%, test vẫn xanh.

Hãy kết hợp nhiều bằng chứng:

| Bằng chứng | Trả lời câu hỏi |
|---|---|
| Test discovery và execution report | Test có thực sự chạy không? |
| Assertion expected/actual | Test có kiểm tra kết quả theo yêu cầu không? |
| Boundary test | Các điểm chuyển giữa các quy tắc có được bảo vệ không? |
| Mutation hoặc thay đổi sai có chủ đích | Test có phát hiện lỗi đại diện không? |
| Coverage | Những phần mã nào đã được thực thi? |

Coverage hữu ích để tìm vùng mã chưa được chạy. Mutation hữu ích để đánh giá test có phát hiện một số thay đổi sai hay không. Không chỉ số nào thay thế được việc đọc yêu cầu và đánh giá assertion.

## 12. Quy trình xác nhận Red và độ nhạy của test

Khi viết test cho một hành vi mới, thực hiện theo thứ tự:

1. Viết một ví dụ từ yêu cầu với đầu vào và expected cụ thể.
2. Tạo test có Arrange–Act–Assert rõ ràng.
3. Chạy đúng test và xác nhận framework đã phát hiện nó.
4. Đọc loại thất bại; bảo đảm test đỏ tại assertion mong đợi, không phải setup hoặc môi trường.
5. Nếu cần, thêm chữ ký sản phẩm tối thiểu để test thực thi được.
6. Triển khai ít nhất để test chuyển xanh.
7. Chạy lại test và các test liên quan.
8. Thử một mutant đại diện cho lỗi có thể xảy ra.
9. Xác nhận test đỏ vì mutant, sau đó khôi phục mã đúng.
10. Chạy lại để xác nhận xanh và giữ test hồi quy.

Không phải mọi test đều cần tự viết nhiều mutant. Tập trung vào quy tắc quan trọng, ranh giới dễ sai và những test mà nhóm chưa tin tưởng. Với dự án có mutation testing tự động, có thể dùng công cụ để tạo và đánh giá mutant trong phạm vi đã chọn.

## 13. Cách xử lý khi test không đỏ như mong đợi

| Tình huống | Kiểm tra trước tiên | Hướng xử lý |
|---|---|---|
| Test xanh ngay khi chưa có implementation | Test có gọi đúng SUT không? Có assertion cụ thể không? | Kiểm tra đường đi và tạo implementation tạm thời sai có kiểm soát |
| Test không được tìm thấy | Package, annotation, source set, filter | Sửa cấu hình chạy test |
| Test đỏ vì NullPointerException | Arrange, fixture, constructor | Làm dữ liệu hợp lệ trước Act |
| Test đỏ vì dependency không sẵn sàng | Ranh giới ngoài, mạng, database | Dùng fake/stub hoặc chuẩn bị môi trường tích hợp |
| Test đỏ vì compilation | API, import, dependency | Tạo chữ ký tối thiểu hoặc sửa cấu hình |
| Test vẫn xanh khi sửa sai công thức | Assertion, expected, test discovery | Bổ sung test phân biệt đúng và sai |
| Test đỏ khi chạy suite nhưng xanh khi chạy riêng | Trạng thái dùng chung, thứ tự | Cô lập fixture và dọn trạng thái |

Nếu chưa biết test đỏ vì lý do gì, đừng tiếp tục viết production code. Trước tiên hãy làm cho test chạy đến đúng assertion và cung cấp một kết quả có thể giải thích.

## 14. Danh sách tự kiểm tra

- [ ] Test được framework phát hiện và thực thi.
- [ ] Test có Arrange, Act và Assert rõ ràng.
- [ ] Expected xuất phát từ yêu cầu đã xác nhận, không sao chép actual hiện tại.
- [ ] Test gọi đúng thành phần sản phẩm cần kiểm tra.
- [ ] Kết quả Đỏ là assertion thất bại vì hành vi còn thiếu.
- [ ] Lỗi compile, setup, timeout hoặc môi trường đã được phân biệt với lỗi nghiệp vụ.
- [ ] Sau Green, test kiểm tra giá trị hoặc trạng thái có ý nghĩa.
- [ ] Có trường hợp biên cho điều kiện quan trọng.
- [ ] Một thay đổi sai đại diện có thể làm test thất bại.
- [ ] Sau khi thử mutant, mã đúng được khôi phục và test chạy xanh.
- [ ] Không dựa riêng vào code coverage để kết luận test đủ mạnh.
- [ ] Báo cáo chạy test cho thấy test không bị skipped hoặc bỏ qua.

Không bỏ qua xác nhận bước Đỏ. Hãy bảo đảm test được chạy và thất bại vì đúng hành vi đang thiếu, rồi kiểm tra sau Green rằng một lỗi đại diện có thể làm test đỏ trở lại. Sự kết hợp giữa expected độc lập, assertion có ý nghĩa, giá trị biên và mutation có chủ đích giúp test trở thành hàng rào bảo vệ thực sự. Nhờ đó, chu trình Red–Green–Refactor dựa trên bằng chứng rõ ràng thay vì chỉ dựa vào màu xanh của build.
