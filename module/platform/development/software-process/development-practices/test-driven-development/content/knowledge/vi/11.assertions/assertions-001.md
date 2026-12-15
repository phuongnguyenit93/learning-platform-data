# Chọn kết quả quan sát được phù hợp với mục đích kiểm thử

Một kiểm thử có giá trị khi nó phát hiện được hành vi sai mà người dùng hoặc thành phần gọi có thể nhận thấy. Vì vậy, khi viết assertion (câu lệnh xác nhận), hãy bắt đầu bằng câu hỏi: **kiểm thử này cần chứng minh điều gì?** Sau đó chọn kết quả quan sát được phù hợp, chẳng hạn giá trị trả về, trạng thái được lưu, ngoại lệ được ném hoặc một tương tác bắt buộc với hệ thống khác.

Trong Test-Driven Development (TDD), assertion là phần thể hiện rõ nhất kết quả mong đợi của ví dụ. Một kiểm thử có thể chạy và chuyển xanh nhưng vẫn yếu nếu nó chỉ xác nhận một chi tiết nội bộ, kiểm tra một điều hiển nhiên hoặc không phân biệt được hành vi đúng với hành vi sai. Chọn đúng kết quả quan sát giúp vòng Red–Green–Refactor dẫn dắt thiết kế theo hợp đồng của thành phần và bảo vệ những hành vi thực sự quan trọng.

Bài học thuộc phần **Assertion** của mô-đun `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`. Nội dung tập trung vào cách xác định mục đích kiểm thử, chọn dữ liệu cần xác nhận, dùng assertion của JUnit 5 và tránh những kiểm thử xanh giả tạo hoặc quá phụ thuộc vào chi tiết triển khai.

## Bắt đầu từ mục đích kiểm thử

Trước khi chọn assertion, hãy viết ngắn gọn hành vi mà kiểm thử cần bảo vệ. Ví dụ:

> Khi tổng tiền hàng đủ điều kiện đạt 500.000 đồng, chính sách trả về mức giảm giá 5%.

Mục đích ở đây là xác nhận kết quả tính toán của chính sách. Kết quả quan sát phù hợp là giá trị phần trăm được trả về. Không cần xác minh phương thức riêng nào đã được gọi hoặc biến nội bộ có giá trị gì.

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountPolicyTest {
    @Test
    void appliesFivePercentAtMinimumEligibleSubtotal() {
        DiscountPolicy policy = new DiscountPolicy();

        int rate = policy.rateFor(500_000L);

        assertEquals(5, rate);
    }
}
```

Hãy xác định ba yếu tố:

1. **Hành vi cần xác minh:** quy tắc hoặc trách nhiệm nào đang được kiểm tra?
2. **Kết quả bên ngoài có ý nghĩa:** bên gọi có thể quan sát giá trị, trạng thái, lỗi hoặc tác dụng phụ nào?
3. **Điều kiện phân biệt đúng và sai:** nếu triển khai bị lỗi theo cách thường gặp, assertion này có thất bại không?

Nếu không trả lời được câu hỏi thứ hai, có thể hành vi chưa được mô tả đủ rõ. Nếu assertion vẫn xanh khi kết quả nghiệp vụ sai, cần chọn một quan sát khác có khả năng phát hiện lỗi.

## Các loại kết quả có thể quan sát

Tùy mục đích kiểm thử, kết quả cần xác nhận có thể thuộc một hoặc nhiều nhóm sau:

| Mục đích | Kết quả có thể quan sát | Ví dụ assertion |
|---|---|---|
| Xác minh phép tính hoặc truy vấn | Giá trị trả về | `assertEquals(expected, actual)` |
| Xác minh thay đổi trạng thái | Trạng thái sau hành động | Kiểm tra đơn hàng chuyển sang `CONFIRMED` |
| Xác minh dữ liệu được lưu | Nội dung có thể truy vấn lại qua repository | So sánh đơn hàng đã lưu với dữ liệu mong đợi |
| Xác minh dữ liệu không hợp lệ | Loại ngoại lệ hoặc phản hồi lỗi | `assertThrows(...)` |
| Xác minh danh sách hoặc tập hợp | Phần tử và thứ tự nếu thứ tự thuộc hợp đồng | `assertIterableEquals(...)` |
| Xác minh tác dụng phụ bắt buộc | Sự kiện hoặc lời gọi ở ranh giới hệ thống | Xác minh thông báo được gửi đúng một lần khi đó là yêu cầu |
| Xác minh nhiều thuộc tính của cùng kết quả | Các thuộc tính độc lập nhưng cùng thuộc một hành vi | `assertAll(...)` |

Không phải mọi kiểm thử đều cần xác nhận tất cả các nhóm. Hãy chọn quan sát trực tiếp nhất cho mục tiêu đang kiểm tra và chỉ thêm xác nhận khác khi chúng bảo vệ một phần quan trọng của cùng hành vi.

## Xác nhận giá trị trả về

Với hàm thuần hoặc thành phần có kết quả trả về rõ ràng, hãy xác nhận giá trị đó. Ví dụ, chính sách phí vận chuyển trả về `0` khi đơn hàng đạt ngưỡng và `30_000` khi chưa đạt:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Test
    void waivesShippingAtTheThreshold() {
        long fee = policy.feeFor(500_000L);

        assertEquals(0L, fee);
    }

    @Test
    void chargesStandardFeeBelowTheThreshold() {
        long fee = policy.feeFor(499_999L);

        assertEquals(30_000L, fee);
    }
}
```

Giá trị mong đợi nên được ghi độc lập với mã đang kiểm tra. Tránh viết `assertEquals(policy.expectedFeeFor(input), policy.feeFor(input))` nếu cả hai phương thức dùng cùng quy tắc có thể sai giống nhau. Khi kỳ vọng được tính bằng chính logic đang kiểm tra, lỗi có thể bị che giấu.

Với kết quả số thực, hãy xác định độ chính xác phù hợp với yêu cầu. JUnit cho phép truyền sai số chấp nhận được (delta) khi so sánh `double` hoặc `float`:

```java
assertEquals(0.3, calculator.sum(0.1, 0.2), 0.000001);
```

Với tiền tệ, thường nên dùng kiểu số nguyên theo đơn vị nhỏ nhất hoặc `BigDecimal` theo quy ước của miền nghiệp vụ. `BigDecimal.equals` xét cả giá trị và scale, vì vậy `10.0` và `10.00` không bằng nhau theo `equals`. Nếu chính sách chỉ quan tâm giá trị số, có thể dùng `compareTo`:

```java
import java.math.BigDecimal;
import static org.junit.jupiter.api.Assertions.assertEquals;

BigDecimal actual = new BigDecimal("10.00");
BigDecimal expected = new BigDecimal("10.0");

assertEquals(0, actual.compareTo(expected));
```

Hãy chọn cách so sánh phản ánh đúng hợp đồng: nếu scale là một phần định dạng hoặc quy tắc tiền tệ thì kiểm tra nó; nếu chỉ cần so sánh giá trị, dùng phép so sánh số phù hợp.

## Xác nhận trạng thái sau hành động

Một số hành vi không trả về kết quả có ý nghĩa nhưng làm thay đổi trạng thái của một đối tượng hoặc hệ thống. Khi đó, hãy quan sát trạng thái sau hành động qua giao diện công khai.

Ví dụ, khi xác nhận đơn hàng, trạng thái của đơn phải chuyển từ `PENDING` sang `CONFIRMED`:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderTest {
    @Test
    void confirmationChangesOrderStatus() {
        Order order = new Order("order-42", OrderStatus.PENDING);

        order.confirm();

        assertEquals(OrderStatus.CONFIRMED, order.status());
    }
}
```

Assertion kiểm tra trạng thái công khai mà bên sử dụng quan tâm. Nó không cần biết `confirm()` cập nhật trường nào, dùng setter hay gọi một hàm trợ giúp. Nếu sau này cấu trúc nội bộ thay đổi nhưng trạng thái quan sát vẫn đúng, kiểm thử tiếp tục có giá trị.

Khi kiểm thử một dịch vụ có lưu dữ liệu, có thể truy vấn lại qua repository sau hành động. Ví dụ, sau khi tạo đơn, xác nhận rằng đơn có thể được tìm thấy với mã và trạng thái mong đợi. Nếu dùng repository fake trong kiểm thử đơn vị, kết quả chỉ chứng minh dịch vụ tương tác đúng với hợp đồng của repository fake; kiểm thử tích hợp vẫn cần xác nhận việc lưu vào cơ sở dữ liệu thật.

## Xác nhận ngoại lệ và phản hồi lỗi

Nếu hợp đồng yêu cầu từ chối dữ liệu không hợp lệ, hãy xác nhận đúng loại ngoại lệ hoặc phản hồi lỗi. Chỉ kiểm tra rằng “có lỗi xảy ra” thường chưa đủ, vì một lỗi không liên quan cũng có thể làm kiểm thử xanh.

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountPolicyValidationTest {
    @Test
    void rejectsNegativeSubtotal() {
        DiscountPolicy policy = new DiscountPolicy();

        IllegalArgumentException error = assertThrows(
            IllegalArgumentException.class,
            () -> policy.rateFor(-1L)
        );

        assertEquals("subtotal must be non-negative", error.getMessage());
    }
}
```

`assertThrows` trả về ngoại lệ đã được ném, vì vậy có thể kiểm tra thêm thông tin nếu thông điệp là một phần của hợp đồng. Không nên xác nhận toàn bộ nội dung thông điệp nếu thông điệp chỉ phục vụ ghi log hoặc có thể thay đổi mà không ảnh hưởng hành vi. Khi chỉ cần loại lỗi, assertion về kiểu ngoại lệ là đủ.

Với API hoặc dịch vụ trả về mã lỗi, hãy xác nhận mã và dữ liệu phản hồi có ý nghĩa. Ví dụ, yêu cầu không hợp lệ có thể phải trả về HTTP 400 cùng mã lỗi `INVALID_ADDRESS`. Chỉ kiểm tra mã trạng thái có thể bỏ sót việc hệ thống trả sai loại lỗi; kiểm tra mọi trường kỹ thuật trong payload lại có thể làm kiểm thử mong manh. Chọn các trường thuộc hợp đồng công khai.

## Xác nhận tập hợp và dữ liệu có cấu trúc

Khi kết quả là danh sách, tập hợp hoặc đối tượng có nhiều thuộc tính, hãy quyết định rõ thứ tự, số lượng và nội dung nào thuộc hợp đồng.

```java
import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertIterableEquals;

class EligibleProductsTest {
    @Test
    void returnsEligibleProductsInDisplayOrder() {
        List<String> products = List.of("book", "pen", "bag");
        List<String> result = new ProductFilter().eligibleProducts(products);

        assertIterableEquals(List.of("book", "bag"), result);
    }
}
```

`assertIterableEquals` phù hợp khi thứ tự phần tử có ý nghĩa. Nếu hợp đồng chỉ yêu cầu tập phần tử mà không quy định thứ tự, hãy so sánh tập hợp hoặc kiểm tra thành viên theo cách không phụ thuộc thứ tự. Không áp đặt thứ tự trong kiểm thử nếu sản phẩm không cam kết điều đó.

Với đối tượng có nhiều thuộc tính quan trọng, JUnit 5 cung cấp `assertAll` để thực hiện một nhóm xác nhận và báo cáo tất cả lỗi trong nhóm:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderSummaryTest {
    @Test
    void calculatesSummaryForConfirmedOrder() {
        OrderSummary summary = OrderSummary.forConfirmedOrder(
            2, 100_000L, 30_000L
        );

        assertAll("order summary",
            () -> assertEquals(2, summary.itemCount()),
            () -> assertEquals(200_000L, summary.subtotal()),
            () -> assertEquals(30_000L, summary.shippingFee()),
            () -> assertEquals(230_000L, summary.total())
        );
    }
}
```

Chỉ nhóm các assertion khi chúng cùng mô tả một kết quả hoặc một hợp đồng. Nếu các assertion kiểm tra hành vi độc lập, hãy tách thành các phương thức kiểm thử riêng để mỗi tên kiểm thử nói rõ mục tiêu và mỗi vòng TDD tập trung hơn.

## Xác nhận tương tác khi tương tác là hợp đồng

Một số hành vi có ý nghĩa nằm ở tác dụng phụ hoặc tương tác với hệ thống khác: gửi thông báo, phát sự kiện, gọi cổng thanh toán hoặc ghi dữ liệu. Trong trường hợp đó, có thể cần xác nhận rằng tương tác bắt buộc đã xảy ra với tham số phù hợp.

Ví dụ, nếu hợp đồng quy định khi đơn hàng được xác nhận thì một sự kiện xác nhận phải được phát ra, kiểm thử có thể dùng spy hoặc mock ở ranh giới sự kiện để xác minh sự kiện được gửi đúng một lần với mã đơn hàng tương ứng.

Tuy nhiên, không nên xác minh mọi lời gọi phương thức nội bộ. Việc một lớp gọi `calculateSubtotal()` trước `calculateTax()` có thể chỉ là chi tiết triển khai. Nếu kết quả cuối cùng đúng, thứ tự nội bộ đó không nhất thiết cần được bảo vệ. Kiểm tra tương tác khi nó có ý nghĩa độc lập đối với bên ngoài, ví dụ không được gửi thanh toán hai lần hoặc phải phát sự kiện khi đơn hàng được xác nhận.

Khi có thể, hãy xác minh kết quả trạng thái hoặc sự kiện qua giao diện công khai. Mock hữu ích ở ranh giới mà tác dụng phụ khó quan sát trực tiếp; fake hoặc stub có thể phù hợp hơn khi cần cung cấp dữ liệu phụ thuộc ổn định. Chọn test double theo mục tiêu kiểm thử, tránh biến kiểm thử thành bản sao của cách triển khai.

## Chọn mức độ xác nhận phù hợp

Assertion quá ít có thể bỏ sót lỗi; assertion quá nhiều hoặc quá chi tiết làm kiểm thử khó bảo trì. Hãy chọn mức độ xác nhận theo hợp đồng:

| Cách xác nhận | Khi phù hợp | Rủi ro nếu dùng sai |
|---|---|---|
| Một giá trị trả về | Một phép tính hoặc quyết định rõ ràng | Có thể bỏ sót tác dụng phụ quan trọng nếu hành vi có nhiều kết quả |
| Trạng thái công khai | Hành động làm thay đổi trạng thái miền nghiệp vụ | Có thể kiểm tra quá nhiều thuộc tính không liên quan |
| Ngoại lệ cụ thể | Hợp đồng quy định từ chối đầu vào | Kiểm tra thông điệp nội bộ dễ gây mong manh |
| Nhiều assertion liên quan | Một kết quả có nhiều thuộc tính cùng ý nghĩa | Gom nhiều hành vi độc lập làm khó chẩn đoán |
| Tương tác ở ranh giới | Tác dụng phụ là một phần hợp đồng | Xác minh chi tiết gọi nội bộ khiến kiểm thử khó refactor |
| Đối chiếu tập hợp | Nội dung hoặc thứ tự tập hợp là hành vi cần bảo vệ | Áp đặt thứ tự khi hợp đồng không quy định |

Một nguyên tắc hữu ích là: **hãy xác nhận điều bên sử dụng cần biết, ở mức ổn định nhất có thể**. Không nên xác nhận mọi giá trị có thể đọc được chỉ vì công cụ kiểm thử cho phép làm vậy.

## Nhận biết assertion yếu hoặc sai mục đích

Một kiểm thử có thể xanh mà không chứng minh được hành vi cần thiết. Các dấu hiệu thường gặp:

- **Chỉ xác nhận khác null:** `assertNotNull(result)` không chứng minh kết quả có đúng nội dung hoặc trạng thái hay không. Hãy kiểm tra giá trị có ý nghĩa nếu đó là mục đích.
- **Assertion luôn đúng:** `assertTrue(true)` hoặc so sánh hai hằng số giống nhau không kiểm tra mã sản phẩm.
- **Không xác nhận kết quả:** gọi phương thức rồi không kiểm tra giá trị trả về, trạng thái hoặc tác dụng phụ.
- **Kỳ vọng được tính bằng cùng logic:** kết quả mong đợi và thực tế có thể cùng sai. Hãy xác định kỳ vọng độc lập.
- **Kiểm tra chi tiết nội bộ:** kiểm thử thất bại khi refactor dù hành vi công khai không đổi.
- **Chỉ kiểm tra một phần không đủ:** xác nhận mã HTTP 200 nhưng không kiểm tra dữ liệu quan trọng mà API phải trả về.
- **Xác nhận quá nhiều chi tiết:** kiểm tra timestamp chính xác đến mili giây, thứ tự không được cam kết hoặc toàn bộ thông điệp kỹ thuật làm kiểm thử không ổn định.
- **Tên kiểm thử không khớp assertion:** tên nói “từ chối đơn âm” nhưng assertion chỉ kiểm tra đối tượng được tạo thành công.

Khi phát hiện assertion yếu, hãy viết lại mục đích kiểm thử thành một câu, xác định kết quả quan sát được và chọn assertion có thể thất bại nếu hành vi đó bị phá vỡ.

## Assertion trong chu trình Red–Green–Refactor

Assertion nên được thiết kế ngay khi viết kiểm thử ở bước Red:

1. **Red:** chọn một hành vi và kết quả mong đợi. Viết assertion để phân biệt hành vi đúng với trạng thái hiện tại chưa hỗ trợ, rồi chạy để xác nhận thất bại đúng nguyên nhân.
2. **Green:** viết mã tối thiểu để kết quả quan sát chuyển sang giá trị mong đợi. Chạy lại kiểm thử và xác nhận nó đạt.
3. **Refactor:** cải thiện cấu trúc mà không đổi kết quả quan sát. Chạy lại kiểm thử để xác nhận hợp đồng vẫn được giữ.
4. **Mở rộng:** thêm ví dụ mới cho ranh giới, lỗi hoặc quy tắc tiếp theo; chọn assertion tương ứng với mục tiêu mới.

Ví dụ với chính sách phí vận chuyển, vòng đầu có thể xác nhận phí bằng 0 tại ngưỡng. Vòng kế tiếp xác nhận phí tiêu chuẩn ngay dưới ngưỡng. Khi bổ sung trường hợp đơn hàng âm, assertion phù hợp chuyển từ so sánh giá trị trả về sang xác nhận ngoại lệ. Mỗi loại kết quả phản ánh một mục tiêu khác nhau.

## Checklist chọn assertion

Trước khi hoàn tất một kiểm thử, hãy tự hỏi:

- [ ] Tên kiểm thử nói rõ hành vi cần bảo vệ.
- [ ] Kết quả được xác nhận là điều bên sử dụng có thể quan sát hoặc là một phần của hợp đồng.
- [ ] Assertion sẽ thất bại nếu hành vi quan trọng bị triển khai sai.
- [ ] Giá trị mong đợi được xác định độc lập với logic đang kiểm tra.
- [ ] Độ chính xác số, thứ tự tập hợp và nội dung lỗi phản ánh đúng yêu cầu.
- [ ] Tương tác chỉ được xác minh khi bản thân tương tác là một phần hợp đồng.
- [ ] Các assertion cùng nhóm kiểm tra một hành vi; hành vi độc lập được tách riêng.
- [ ] Kiểm thử không phụ thuộc chi tiết nội bộ không cần thiết.
- [ ] Kiểm thử có kết quả ổn định và có thể chạy lặp lại.

## Kết luận

Hãy chọn assertion dựa trên mục đích kiểm thử và kết quả mà bên sử dụng có thể quan sát: giá trị trả về, trạng thái, dữ liệu được lưu, ngoại lệ, tập hợp hoặc tương tác có ý nghĩa. JUnit 5 cung cấp các assertion phù hợp cho từng loại kết quả, nhưng công cụ không thay thế việc xác định hợp đồng. Một assertion tốt phải phát hiện được hành vi sai, dùng kỳ vọng độc lập và tránh ràng buộc vào chi tiết triển khai. Khi lựa chọn đúng kết quả quan sát ngay từ bước Red, nhóm có phản hồi đáng tin cậy để viết mã ở Green và refactor an toàn.
