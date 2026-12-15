# Dùng Cho trước–Khi–Thì để diễn đạt tình huống khi phù hợp

Cho trước–Khi–Thì (Given–When–Then, viết tắt GWT) là cách diễn đạt một tình huống kiểm thử theo ba phần: bối cảnh ban đầu, hành động xảy ra và kết quả có thể quan sát. Cấu trúc này giúp người làm sản phẩm, lập trình viên và người kiểm thử cùng đọc một ví dụ theo ngôn ngữ nghiệp vụ. Nó đặc biệt hữu ích khi mô tả luồng người dùng, quy tắc nghiệp vụ hoặc tiêu chí chấp nhận.

Trong Test-Driven Development (TDD), GWT có thể giúp làm rõ ví dụ trước khi chuyển nó thành kiểm thử tự động. Một tình huống đã rõ có thể được triển khai bằng JUnit, bằng Gherkin và Cucumber, hoặc bằng một công cụ kiểm thử khác. Không phải kiểm thử nào cũng cần viết theo GWT: với kiểm thử đơn vị nhỏ, cấu trúc Arrange–Act–Assert (Chuẩn bị–Thực hiện–Xác nhận) thường ngắn gọn hơn. Hãy chọn cách diễn đạt phù hợp với người đọc và mục tiêu kiểm thử.

Bài học thuộc phần **Cấu trúc kiểm thử** của mô-đun `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`. Trọng tâm là dùng GWT để diễn đạt hành vi rõ ràng, giữ mỗi tình huống tập trung và nối ví dụ nghiệp vụ với vòng lặp Red–Green–Refactor.

## Ba phần Cho trước–Khi–Thì

Một tình huống GWT có ba thành phần chính:

- **Cho trước (Given):** thiết lập bối cảnh, dữ liệu hoặc trạng thái ban đầu cần có để tình huống xảy ra. Phần này trả lời câu hỏi “điều kiện nào đang đúng trước hành động?”.
- **Khi (When):** mô tả hành động hoặc sự kiện được kiểm tra. Phần này trả lời “người dùng hoặc hệ thống làm gì?”.
- **Thì (Then):** mô tả kết quả quan sát được sau hành động. Phần này trả lời “điều gì phải xảy ra?”.

Ví dụ, giả sử quy tắc nghiệp vụ đã được xác nhận rằng đơn hàng có tổng tiền hàng đủ điều kiện từ 500.000 đồng trở lên được miễn phí vận chuyển:

```gherkin
Feature: Tính phí vận chuyển

  Scenario: Miễn phí vận chuyển khi đơn hàng đạt ngưỡng
    Given tổng tiền hàng đủ điều kiện là 500000 đồng
    When hệ thống tính phí vận chuyển
    Then phí vận chuyển là 0 đồng
```

Đọc tình huống theo ba câu hỏi: đơn hàng đang ở trạng thái nào, hành động nào được thực hiện và kết quả nào được kỳ vọng. Ví dụ này có thể được hiểu bởi người phụ trách nghiệp vụ mà không cần biết hệ thống dùng lớp Java, cơ sở dữ liệu hay dịch vụ nào bên trong.

Trong Gherkin, các từ khóa cú pháp thường được viết bằng tiếng Anh (`Given`, `When`, `Then`, `And`, `But`), dù nội dung bước có thể viết bằng tiếng Việt. Gherkin cũng hỗ trợ nhiều ngôn ngữ từ khóa qua cấu hình ngôn ngữ; hãy dùng một quy ước nhất quán trong dự án. Bài học dùng từ Cho trước–Khi–Thì để giải thích ý nghĩa, còn ví dụ mã dùng từ khóa Gherkin phổ biến.

## Viết phần Cho trước rõ ràng

Phần Given mô tả những điều kiện phải tồn tại trước khi hành động được thực hiện. Nó có thể bao gồm dữ liệu đầu vào, trạng thái của một đối tượng, quyền của người dùng hoặc kết quả đã được thiết lập từ một bước trước.

Ví dụ:

```gherkin
Given khách hàng đã đăng nhập
And giỏ hàng có tổng tiền hàng đủ điều kiện là 500000 đồng
And địa chỉ giao hàng thuộc khu vực được hỗ trợ
```

Các điều kiện này cung cấp bối cảnh cho hành động tính phí. Hãy chỉ đưa vào Given những dữ kiện có liên quan đến kết quả của tình huống. Nếu thêm quá nhiều chi tiết như tên bảng dữ liệu, câu lệnh SQL hoặc cách khởi tạo đối tượng nội bộ, người đọc nghiệp vụ sẽ khó hiểu và tình huống trở nên phụ thuộc triển khai.

Given nên thiết lập trạng thái ban đầu, không thực hiện hành động chính đang cần kiểm tra. Chẳng hạn, “Given hệ thống đã gửi thanh toán” có thể không phù hợp nếu hành vi đang kiểm tra chính là gửi thanh toán. Hãy đặt việc gửi thanh toán ở When và mô tả điều kiện trước đó trong Given.

Nếu nhiều tình huống trong cùng một Feature có chung bối cảnh, Gherkin cung cấp `Background` để tránh lặp lại các bước Given giống nhau. Chỉ dùng Background cho những điều kiện thực sự chung và cần thiết để hiểu các tình huống bên dưới. Background quá dài làm mỗi Scenario khó tự đọc và có thể che giấu dữ kiện quan trọng.

## Giữ phần Khi tập trung vào hành động

Phần When mô tả sự kiện hoặc hành động chính kích hoạt quy tắc. Thông thường, một Scenario nên có một hành động trọng tâm. Nếu một tình huống có nhiều hành động độc lập, hãy cân nhắc tách thành nhiều Scenario hoặc mô tả một luồng nghiệp vụ thật sự gồm nhiều bước có liên hệ.

Ví dụ:

```gherkin
When khách hàng yêu cầu tính phí vận chuyển
```

Hành động này thể hiện điều người dùng hoặc hệ thống thực hiện. Câu “When hàm `calculateFee()` gọi repository rồi chạy vòng lặp qua danh sách sản phẩm” mô tả chi tiết triển khai. Cách viết đó làm Scenario dễ hỏng khi mã được refactor dù hành vi bên ngoài không đổi.

Một When rõ ràng thường có động từ và đối tượng cụ thể: gửi yêu cầu đặt hàng, xác nhận thanh toán, hủy đơn hàng hoặc tính phí vận chuyển. Tránh những cụm từ chung chung như “When hệ thống xử lý” nếu không nói được hành động nào đang được kiểm tra.

## Diễn đạt kết quả ở phần Thì

Then mô tả kết quả quan sát được sau hành động. Kết quả có thể là thông tin hiển thị cho người dùng, trạng thái được cập nhật, một giá trị trả về hoặc một tương tác bắt buộc với hệ thống bên ngoài.

Ví dụ:

```gherkin
Then phí vận chuyển hiển thị là 0 đồng
And tổng tiền cần thanh toán không bao gồm phí vận chuyển
```

Kết quả nên được diễn đạt ở mức hợp đồng của tính năng. Nếu chỉ kiểm tra tên phương thức riêng, biến nội bộ hoặc số lần gọi một hàm không có ý nghĩa nghiệp vụ, Scenario sẽ phụ thuộc cấu trúc mã. Với hành vi có tác dụng phụ, có thể xác nhận kết quả như đơn hàng được lưu, thông báo được gửi hoặc một yêu cầu thanh toán được tạo — miễn là đó là phần hợp đồng cần bảo vệ.

Then nên tập trung vào xác minh, không tạo thêm hành động làm thay đổi hệ thống. Nếu cần thực hiện một hành động tiếp theo, hãy xem xét liệu nó có thuộc When hoặc nên là một Scenario khác.

## Dùng And và But để nối các bước cùng loại

Gherkin cung cấp `And` và `But` để nối các bước có cùng vai trò với từ khóa trước đó. Chúng giúp tránh lặp lại Given, When hoặc Then khi có nhiều điều kiện hay kết quả liên quan.

```gherkin
Scenario: Từ chối đặt hàng khi địa chỉ không được hỗ trợ
  Given khách hàng đã đăng nhập
  And giỏ hàng có ít nhất một sản phẩm
  And địa chỉ giao hàng nằm ngoài khu vực phục vụ
  When khách hàng gửi yêu cầu đặt hàng
  Then hệ thống từ chối tạo đơn hàng
  And hiển thị thông báo khu vực chưa được hỗ trợ
  But không trừ tiền của khách hàng
```

Không nên lạm dụng And để gom nhiều điều kiện không liên quan vào một Scenario. Nếu có nhiều kết quả độc lập hoặc nhiều nhánh hành vi, hãy chia thành các tình huống nhỏ để tên Scenario và nguyên nhân thất bại dễ hiểu.

## Đặt tên Scenario theo kết quả nghiệp vụ

Tên Scenario nên giúp người đọc biết tình huống đang kiểm tra trước khi đọc các bước. Ưu tiên mô tả điều kiện và kết quả, tránh tên chung như “Kiểm tra phí”, “Trường hợp 1” hoặc “Test thành công”.

| Tên chưa rõ | Tên rõ hơn |
|---|---|
| Tính phí vận chuyển | Miễn phí vận chuyển khi đơn hàng đạt ngưỡng |
| Kiểm tra đăng nhập | Từ chối truy cập khi thông tin đăng nhập không hợp lệ |
| Hủy đơn | Hoàn lại trạng thái tồn kho khi hủy đơn chưa giao |
| Thanh toán | Không tạo giao dịch mới khi yêu cầu thanh toán được gửi lại với cùng mã định danh |

Tên tốt nêu được điều kiện đặc biệt hoặc kết quả cần xác minh. Khi Scenario thất bại trong báo cáo tự động, tên đó giúp nhóm tìm nhanh quy tắc liên quan.

## Dùng Scenario Outline cho nhiều ví dụ cùng quy tắc

Khi nhiều bộ dữ liệu cùng kiểm tra một hành vi và cùng cấu trúc Given–When–Then, có thể dùng `Scenario Outline` kết hợp `Examples`. Mỗi dòng trong bảng Examples tạo một lần chạy với các giá trị tương ứng.

Ví dụ, chính sách miễn phí vận chuyển áp dụng từ 500.000 đồng trở lên:

```gherkin
Feature: Tính phí vận chuyển

  Scenario Outline: Áp dụng phí theo ngưỡng miễn phí
    Given tổng tiền hàng đủ điều kiện là <subtotal> đồng
    When hệ thống tính phí vận chuyển
    Then phí vận chuyển là <fee> đồng

    Examples:
      | subtotal | fee   |
      | 499999   | 30000 |
      | 500000   | 0     |
      | 500001   | 0     |
```

Các ví dụ này thể hiện giá trị ngay dưới, đúng tại và ngay trên ngưỡng. Chúng giúp phát hiện lỗi điều kiện `>` và `>=`. Bảng chỉ nên chứa những ví dụ đã có kết quả mong đợi được thống nhất; không điền kết quả dựa trên giả định chưa được xác nhận.

Scenario Outline hữu ích khi các dòng dữ liệu thật sự là ví dụ của cùng một quy tắc. Nếu mỗi dòng dẫn đến hành vi khác nhau hoặc cần bối cảnh và kết quả hoàn toàn khác, hãy viết Scenario riêng để giữ ý nghĩa rõ ràng.

## Từ GWT đến kiểm thử tự động

GWT là cấu trúc diễn đạt tình huống. Nó không bắt buộc dự án phải sử dụng Cucumber. Có thể chuyển cùng một ý tưởng sang kiểm thử JUnit bằng cấu trúc Arrange–Act–Assert:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeePolicyTest {
    @Test
    void waivesFeeAtMinimumEligibleSubtotal() {
        // Given: đơn hàng đạt đúng ngưỡng miễn phí.
        ShippingFeePolicy policy = new ShippingFeePolicy();
        long subtotal = 500_000L;

        // When: hệ thống tính phí vận chuyển.
        long fee = policy.feeFor(subtotal);

        // Then: phí vận chuyển bằng 0.
        assertEquals(0L, fee);
    }
}
```

Ở đây, Given tương ứng với phần chuẩn bị (Arrange), When tương ứng với hành động (Act), và Then tương ứng với xác nhận (Assert). Cấu trúc này rất phù hợp cho kiểm thử đơn vị vì ngắn, gần với mã và không cần thêm framework BDD.

Nếu dự án dùng Cucumber, mỗi bước Gherkin có thể được nối với một step definition. Ví dụ minh họa:

```java
import io.cucumber.java.en.Given;
import io.cucumber.java.en.When;
import io.cucumber.java.en.Then;
import static org.junit.jupiter.api.Assertions.assertEquals;

public class ShippingFeeSteps {
    private ShippingFeePolicy policy;
    private long subtotal;
    private long fee;

    @Given("tổng tiền hàng đủ điều kiện là {long} đồng")
    public void eligibleSubtotalIs(long amount) {
        policy = new ShippingFeePolicy();
        subtotal = amount;
    }

    @When("hệ thống tính phí vận chuyển")
    public void systemCalculatesShippingFee() {
        fee = policy.feeFor(subtotal);
    }

    @Then("phí vận chuyển là {long} đồng")
    public void shippingFeeIs(long expectedFee) {
        assertEquals(expectedFee, fee);
    }
}
```

Step definition kết nối câu chữ trong Feature với mã thực thi. Dự án cần cấu hình dependency và runner Cucumber tương thích với phiên bản JUnit đang sử dụng. Giữ step definition ngắn và tái sử dụng theo ngôn ngữ nghiệp vụ; tránh biến chúng thành lớp chứa toàn bộ logic sản phẩm.

## GWT trong chu trình Red–Green–Refactor

GWT có thể hỗ trợ TDD theo trình tự sau:

1. **Làm rõ hành vi:** viết một Scenario ngắn với Given, When và Then. Trao đổi để thống nhất kết quả mong đợi.
2. **Red:** chuyển tình huống thành một kiểm thử tự động và chạy nó. Xác nhận kiểm thử thất bại vì hành vi chưa được triển khai.
3. **Green:** viết mã tối thiểu để kiểm thử đạt. Giữ phần triển khai tập trung vào hành vi đã chọn.
4. **Refactor:** cải thiện cấu trúc mã khi kiểm thử xanh và chạy lại bộ kiểm thử liên quan.
5. **Lặp lại:** chọn tình huống kế tiếp, bổ sung ví dụ hoặc làm rõ quy tắc mới khi cần.

Ví dụ, sau khi kiểm thử đúng ngưỡng đã xanh, nhóm có thể thêm Scenario cho đơn hàng ngay dưới ngưỡng. Nếu xuất hiện câu hỏi về mã giảm giá, hãy làm rõ quy tắc trước khi tạo Scenario mới. GWT giúp trao đổi về hành vi, còn bộ kiểm thử tự động cung cấp phản hồi kỹ thuật trong từng vòng TDD.

## Khi nào GWT phù hợp và khi nào không?

GWT đặc biệt hữu ích khi:

- Cần trao đổi tiêu chí chấp nhận giữa người làm nghiệp vụ và nhóm kỹ thuật.
- Tính năng có luồng người dùng hoặc quy tắc nghiệp vụ dễ diễn đạt bằng tình huống.
- Cần ghi lại các ví dụ rõ ràng để thống nhất cách hệ thống phản hồi.
- Scenario sẽ được dùng trong kiểm thử chấp nhận hoặc tự động hóa với Cucumber.
- Người đọc cần hiểu hành vi mà không cần xem chi tiết triển khai.

GWT có thể không cần thiết khi:

- Kiểm thử đơn vị chỉ xác minh một phép tính nhỏ hoặc một điều kiện đơn giản.
- Cấu trúc Given–When–Then khiến kiểm thử dài hơn mà không làm rõ thêm ý nghĩa.
- Kiểm thử tập trung vào thuộc tính kỹ thuật nội bộ không có cách diễn đạt nghiệp vụ tự nhiên.
- Nhóm chưa có nhu cầu duy trì Feature và step definition, trong khi JUnit thông thường đã đủ rõ.

Ví dụ, kiểm tra hàm cộng hai số nguyên có thể chỉ cần một kiểm thử JUnit ngắn. Viết Gherkin cho từng phép cộng nhỏ sẽ tạo thêm lớp trừu tượng và bước bảo trì mà không đem lại lợi ích tương xứng. Ngược lại, một quy trình đặt hàng gồm điều kiện đăng nhập, kiểm tra tồn kho, thanh toán và xác nhận đơn thường có lợi khi được mô tả thành các Scenario GWT.

## Những lỗi thường gặp khi viết GWT

- **Given chứa hành động đang kiểm tra:** phần bối cảnh đã thực hiện chính hành vi của When, khiến Scenario không thể hiện được điều gì kích hoạt kết quả. Chuyển hành động vào When.
- **Có nhiều When không liên quan:** Scenario trở thành một kịch bản dài với nhiều mục tiêu. Tách thành các Scenario độc lập hoặc chỉ giữ chuỗi hành động thuộc cùng một luồng.
- **Then mô tả chi tiết triển khai:** kiểm tra tên phương thức riêng hoặc câu lệnh SQL khiến Scenario dễ hỏng khi refactor. Mô tả kết quả quan sát được.
- **Then không có kết quả cụ thể:** câu “Then hệ thống xử lý thành công” không cho biết điều gì phải đúng. Nêu trạng thái, giá trị hoặc phản hồi cụ thể.
- **Scenario quá dài:** nhiều bước Given và Then làm người đọc khó nhận ra quy tắc chính. Chia nhỏ và chỉ giữ dữ kiện cần thiết.
- **Lặp lại Background không cần thiết:** Background dài che giấu bối cảnh riêng của từng Scenario. Chỉ đưa vào điều kiện chung thực sự cần thiết.
- **Dùng Scenario Outline cho các hành vi khác nhau:** bảng Examples chứa nhiều loại tình huống không cùng quy tắc. Tách chúng thành các Scenario có tên riêng.
- **Viết Gherkin rồi bỏ quên tính thực thi:** Feature không được nối với step definition hoặc không được chạy trong pipeline. Nếu xem Gherkin là kiểm thử tự động, cần tích hợp nó vào quy trình chạy kiểm thử.
- **Dùng GWT cho mọi kiểm thử:** các kiểm thử đơn vị đơn giản trở nên dài dòng. Chọn cấu trúc theo mục tiêu và người đọc.

## Checklist rà soát một Scenario

Trước khi đưa Scenario vào bộ kiểm thử hoặc tài liệu tiêu chí chấp nhận, hãy xem lại:

- [ ] Tên Scenario mô tả được tình huống hoặc kết quả nghiệp vụ.
- [ ] Given chỉ thiết lập bối cảnh và dữ liệu cần thiết.
- [ ] When nêu rõ hành động hoặc sự kiện đang được kiểm tra.
- [ ] Then mô tả kết quả quan sát được và có thể xác minh.
- [ ] Scenario tập trung vào một mục tiêu hành vi.
- [ ] Các bước không phụ thuộc chi tiết triển khai nội bộ.
- [ ] Kết quả mong đợi đã được xác nhận, không dựa trên giả định.
- [ ] Nếu dùng Scenario Outline, các dòng Examples cùng kiểm tra một quy tắc.
- [ ] Nếu Gherkin được dùng như kiểm thử tự động, các bước đã được nối và chạy trong pipeline.

## Kết luận

Cho trước–Khi–Thì giúp diễn đạt một tình huống bằng bối cảnh, hành động và kết quả quan sát được. Cấu trúc này có giá trị khi nhóm cần trao đổi quy tắc nghiệp vụ và tiêu chí chấp nhận; nó có thể được chuyển thành kiểm thử JUnit theo Arrange–Act–Assert hoặc được tự động hóa bằng Gherkin và Cucumber. Hãy dùng GWT khi nó làm hành vi dễ hiểu hơn, giữ Scenario ngắn và tập trung, rồi đưa từng ví dụ đã thống nhất vào chu trình Red–Green–Refactor để tạo phản hồi nhanh và bảo vệ hành vi của phần mềm.
