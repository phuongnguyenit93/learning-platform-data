# Tạo tên kiểm thử thể hiện điều kiện và kết quả mong đợi

Trong Test-Driven Development (TDD), một test vừa kiểm tra hành vi vừa ghi lại điều nhóm mong đợi từ phần mềm. Tên test là phần đầu tiên người đọc nhìn thấy khi xem mã nguồn, báo cáo chạy test hoặc thông báo thất bại. Nếu tên chỉ là `test1`, `checkOrder` hay `testCalculate`, người đọc phải mở phần thân test mới biết điều kiện nào đang được kiểm tra và kết quả nào phải xảy ra.

Hãy đặt tên test sao cho người đọc nhận ra **hành vi được kiểm tra, điều kiện kích hoạt và kết quả mong đợi**. Một tên rõ ràng giúp danh sách test trở thành tài liệu sống của yêu cầu, giúp chẩn đoán lỗi nhanh và hỗ trợ chu trình Red–Green–Refactor. Bài học này thuộc mô-đun `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`, trong chương **Bước Đỏ**, nơi người học viết test thất bại trước khi triển khai mã sản phẩm, sau đó dùng JUnit, test double và kiểm thử trường hợp biên để nhận phản hồi nhanh.

## 1. Tên test cần truyền đạt điều gì?

Một tên test tốt thường làm rõ ba thành phần:

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| Hành vi hoặc kết quả | Phần mềm phải làm gì? | `returnsBaseFee` – trả về phí cơ bản |
| Điều kiện hoặc ngữ cảnh | Trong tình huống nào? | `whenWeightIsAtMost1000Grams` – khi khối lượng không quá 1.000 gram |
| Kết quả mong đợi | Trạng thái hoặc kết quả cụ thể là gì? | `doesNotCreateOrder` – không tạo đơn |

Có thể dùng mẫu tên `expectedOutcome_whenCondition` (kết quả mong đợi khi điều kiện xảy ra), hoặc `action_condition_expectedOutcome` nếu dự án cần phân biệt rõ hành động. Không có một mẫu duy nhất phù hợp cho mọi nhóm; điều quan trọng là chọn một quy ước nhất quán và giúp tên đọc tự nhiên.

Ví dụ:

- `returnsBaseFee_whenWeightIsAtMost1000Grams()`
- `addsExpressSurcharge_whenExpressDeliveryIsSelected()`
- `throwsIllegalArgumentException_whenWeightIsZero()`
- `doesNotCreateOrder_whenInventoryIsInsufficient()`
- `marksOrderAsPaid_whenPaymentIsApproved()`
- `keepsOrderPending_whenPaymentIsDeclined()`

Khi đọc các tên này, người phát triển có thể hiểu mục tiêu test mà chưa cần mở thân phương thức. Tên cũng phân biệt được những trường hợp có điều kiện giống nhau nhưng kết quả khác nhau.

## 2. Viết tên từ yêu cầu và tiêu chí chấp nhận

Không nên nghĩ tên test trước rồi tìm một hành vi để khớp với tên. Hãy bắt đầu từ quy tắc đã xác nhận, xác định điều kiện và kết quả, sau đó đặt tên.

Ví dụ, một tiêu chí chấp nhận nêu: “Khi khối lượng vận chuyển không vượt quá 1.000 gram và khách hàng chọn giao thường, hệ thống tính phí cơ bản 20.000 đồng”. Ta có thể tách thành:

- Hành vi: tính và trả về phí cơ bản.
- Điều kiện: khối lượng không vượt quá 1.000 gram, giao thường.
- Kết quả: 20.000 đồng.

Tên phù hợp là `returnsBaseFee_whenWeightIsAtMost1000Grams()`. Nếu muốn nhấn mạnh lựa chọn giao thường, có thể dùng `returnsStandardDeliveryFee_whenWeightIsAtMost1000Grams()`. Giá trị tiền cụ thể thường được đặt trong dữ liệu của test tham số hóa hoặc assertion; không nhất thiết đưa mọi con số vào tên phương thức nếu điều đó làm tên dài và khó bảo trì.

Với một quy tắc từ chối, hãy nêu cả điều kiện vi phạm và kết quả từ chối. Ví dụ, “số lượng phải lớn hơn không” có thể trở thành `throwsIllegalArgumentException_whenQuantityIsZero()` và `throwsIllegalArgumentException_whenQuantityIsNegative()`. Nếu cả hai trường hợp có cùng hợp đồng và chỉ khác dữ liệu, có thể gom chúng vào một test tham số hóa với tên mô tả quy tắc chung.

Khi yêu cầu còn mơ hồ, tên test không nên tự khẳng định một cách hiểu chưa được xác nhận. Hãy làm rõ câu hỏi với người có thẩm quyền trước khi biến giả định thành hành vi được test bảo vệ. Nếu cần lưu một ví dụ đang chờ xác nhận, ghi rõ trạng thái nháp trong công cụ theo dõi thay vì đưa nó vào bộ test chính thức.

## 3. Chọn động từ mô tả kết quả quan sát được

Động từ là phần quan trọng của tên test. Ưu tiên động từ thể hiện điều mà người gọi hoặc hệ thống bên ngoài có thể quan sát:

| Nhóm hành vi | Động từ gợi ý | Ví dụ tên test |
|---|---|---|
| Giá trị trả về | `returns`, `calculates`, `provides` | `returnsZero_whenCartIsEmpty()` |
| Chấp nhận hoặc từ chối | `accepts`, `rejects`, `allows`, `denies` | `rejectsOrder_whenCartIsEmpty()` |
| Trạng thái | `marks`, `keeps`, `transitions`, `updates` | `marksOrderAsPaid_whenPaymentIsApproved()` |
| Ngoại lệ | `throws`, `raises` | `throwsValidationException_whenEmailIsMalformed()` |
| Tương tác ở ranh giới | `sends`, `publishes`, `requests`, `doesNotCall` | `doesNotRequestPayment_whenOrderIsInvalid()` |
| Dữ liệu được lưu | `persists`, `stores`, `removes` | `removesExpiredToken_whenCleanupRuns()` |

Tránh các động từ không nói rõ kết quả như `handles`, `processes`, `works`, `checks` hoặc `tests`. Ví dụ `handlesPaymentFailure()` không cho biết hệ thống giữ đơn ở trạng thái nào, có ghi nhận lỗi hay có gửi yêu cầu hoàn tiền không. Có thể thay bằng `keepsOrderPending_whenPaymentIsDeclined()` nếu đó là quy tắc đã được xác nhận.

Không cần đưa toàn bộ chi tiết triển khai vào tên. `callsRepositorySaveMethod_whenButtonHandlerRuns()` thường mô tả cách mã hiện được viết hơn là hành vi sản phẩm. Nếu điều cần bảo vệ là đơn được lưu thành công, hãy dùng tên như `persistsOrder_whenOrderIsValid()`. Chi tiết tương tác cụ thể chỉ nên xuất hiện khi nó là một phần của hợp đồng ở ranh giới, chẳng hạn yêu cầu thanh toán được gửi đúng một lần.

## 4. Quy ước đặt tên trong JUnit 5

JUnit Jupiter nhận diện test thông qua annotation như `@Test`, `@ParameterizedTest` hoặc các annotation test khác. Vì vậy, tên phương thức không bắt buộc phải bắt đầu bằng từ `test`. Dù vậy, nhóm nên đặt tên có cấu trúc ổn định để báo cáo dễ đọc và tìm kiếm.

### Tên lớp test

Tên lớp thường dựa trên lớp hoặc thành phần được kiểm tra và kết thúc bằng `Test`, ví dụ:

- `ShippingFeeCalculatorTest` kiểm tra `ShippingFeeCalculator`.
- `OrderServiceTest` kiểm tra hành vi của `OrderService`.
- `PasswordPolicyTest` kiểm tra các quy tắc của `PasswordPolicy`.

Với kiểm thử tích hợp, dự án có thể dùng hậu tố `IT` theo quy ước công cụ build, ví dụ `OrderRepositoryIT`. Hãy thống nhất quy tắc tên với cấu hình Maven Surefire/Failsafe hoặc Gradle để test được khám phá đúng.

### Tên phương thức test

Java thường dùng `lowerCamelCase` cho phương thức. Một số nhóm dùng dấu gạch dưới để ngăn cách phần hành vi và điều kiện, ví dụ `returnsBaseFee_whenWeightIsValid()`. Cả hai kiểu đều có thể dùng; không nên trộn nhiều phong cách trong cùng một lớp hoặc dự án nếu không có lý do rõ ràng.

Ví dụ với quy ước đặt điều kiện sau dấu gạch dưới:

```java
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeeCalculatorTest {
    private final ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    @Test
    @DisplayName("Trả về phí cơ bản khi khối lượng không quá 1.000 gram")
    void returnsBaseFee_whenWeightIsAtMost1000Grams() {
        int actualFee = calculator.calculate(1000, false);

        assertEquals(20_000, actualFee);
    }
}
```

Trong ví dụ, tên phương thức thuận tiện cho tìm kiếm trong mã nguồn; `@DisplayName` cung cấp câu mô tả thân thiện trong báo cáo JUnit. Hai tên cần diễn đạt cùng một hành vi. Nếu thay đổi điều kiện hoặc kết quả, hãy cập nhật cả tên phương thức lẫn display name.

### Dùng `@DisplayName` và `@DisplayNameGeneration`

`@DisplayName` cho phép viết tên dễ đọc, có dấu tiếng Việt hoặc ký tự mà tên phương thức Java không thể dùng. Có thể đặt annotation ở lớp hoặc phương thức:

```java
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

@DisplayName("Quy tắc tính phí vận chuyển")
class ShippingFeeCalculatorTest {
    @Test
    @DisplayName("Từ chối khối lượng bằng không")
    void throwsIllegalArgumentException_whenWeightIsZero() {
        // Arrange, Act, Assert
    }
}
```

Nếu nhóm chọn tên phương thức có dấu gạch dưới, `@DisplayNameGeneration(DisplayNameGenerator.ReplaceUnderscores.class)` có thể chuyển dấu gạch dưới thành khoảng trắng khi hiển thị. Ví dụ:

```java
import org.junit.jupiter.api.DisplayNameGeneration;
import org.junit.jupiter.api.DisplayNameGenerator;
import org.junit.jupiter.api.Test;

@DisplayNameGeneration(DisplayNameGenerator.ReplaceUnderscores.class)
class PasswordPolicyTest {
    @Test
    void rejects_password_shorter_than_minimum_length() {
        // Arrange, Act, Assert
    }
}
```

Chỉ cần chọn một cách trình bày phù hợp. Không nên lặp lại một đoạn mô tả quá dài ở cả tên lớp, tên phương thức, `@DisplayName` và comment. Báo cáo cần dễ đọc mà vẫn tránh trùng lặp thông tin.

## 5. Đặt tên cho test tham số hóa

Khi nhiều bộ dữ liệu kiểm tra cùng một quy tắc, `@ParameterizedTest` giúp tránh sao chép phương thức. Tên phương thức nên nói rõ quy tắc chung; thuộc tính `name` của annotation có thể đưa giá trị đầu vào và kết quả mong đợi vào từng dòng báo cáo.

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeeCalculatorTest {
    private final ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    @ParameterizedTest(name = "[{index}] khối lượng={0}g, giao nhanh={1} -> phí={2} đồng")
    @CsvSource({
        "1, false, 20000",
        "1000, false, 20000",
        "1001, false, 35000",
        "5000, false, 35000",
        "5001, false, 50000",
        "1000, true, 35000"
    })
    void calculatesExpectedFee_whenWeightAndDeliveryOptionAreProvided(
            int weightGrams, boolean express, int expectedFee) {
        assertEquals(expectedFee, calculator.calculate(weightGrams, express));
    }
}
```

Tên `calculatesExpectedFee_whenWeightAndDeliveryOptionAreProvided` mô tả quy tắc chung. Tên hiển thị của từng lần chạy cho biết dữ liệu cụ thể, giúp xác định ngay bộ dữ liệu nào thất bại. Các giá trị `expectedFee` phải đến từ yêu cầu hoặc ví dụ nghiệp vụ đã xác nhận, không tính lại bằng chính logic sản phẩm.

Với test ngoại lệ tham số hóa, tên hiển thị có thể cho biết dữ liệu không hợp lệ:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertThrows;

class CartLineTest {
    @ParameterizedTest(name = "[{index}] từ chối số lượng={0}")
    @ValueSource(ints = {0, -1, -5})
    void throwsIllegalArgumentException_whenQuantityIsNotPositive(int quantity) {
        assertThrows(
            IllegalArgumentException.class,
            () -> new CartLine("SKU-001", quantity)
        );
    }
}
```

Không cần tạo một tên phương thức riêng cho từng giá trị khi các giá trị cùng kiểm tra một quy tắc. Nhưng nếu một giá trị biên có hành vi khác, hãy tạo test hoặc nhóm dữ liệu riêng để tên thể hiện đúng khác biệt.

## 6. Tên test cho trường hợp biên và lỗi

Trường hợp biên thường cần tên nói chính xác vị trí so với ngưỡng. Ví dụ, với ngưỡng 1.000 gram:

- `returnsStandardFee_whenWeightIs999Grams()` – ngay dưới ngưỡng.
- `returnsStandardFee_whenWeightIsExactly1000Grams()` – đúng tại ngưỡng.
- `returnsExpressTierFee_whenWeightIs1001Grams()` – ngay trên ngưỡng.

Nếu nhiều giá trị thuộc cùng một quy tắc, có thể dùng test tham số hóa như phần trước. Nếu kết quả thay đổi tại ngưỡng, nên tách nhóm dữ liệu để tên hiển thị không làm người đọc nhầm lẫn.

Với ngoại lệ, hãy nêu loại lỗi hoặc hợp đồng từ chối và điều kiện kích hoạt:

- `throwsIllegalArgumentException_whenWeightIsNegative()`
- `rejectsRegistration_whenEmailAddressIsMalformed()`
- `returnsValidationError_whenRequiredNameIsMissing()`

Tránh tên chung như `throwsException()` hoặc `invalidInputFails()`. Những tên đó không chỉ ra ngoại lệ nào hoặc dữ liệu nào đang được xem là không hợp lệ.

Với lỗi phụ thuộc, nêu phản hồi của phụ thuộc và hành vi mà SUT phải thể hiện:

- `keepsOrderPending_whenPaymentGatewayDeclinesRequest()`
- `retriesPaymentRequest_whenGatewayReturnsTemporaryFailure()` – chỉ dùng nếu chính sách retry đã được xác nhận.
- `doesNotCreateDuplicateOrder_whenSameRequestIsReceivedAgain()` – khi hợp đồng có quy định xử lý yêu cầu lặp.

Tên test không nên biến một giả định kỹ thuật thành quy tắc nghiệp vụ. Ví dụ, đừng đặt `retriesThreeTimes_whenPaymentTimesOut()` nếu số lần retry chưa được xác nhận. Hãy ghi câu hỏi còn mở và làm rõ trước khi đưa số lần cụ thể vào test.

## 7. Dùng Given–When–Then để kiểm tra tên

Given–When–Then là cách diễn đạt điều kiện, hành động và kết quả:

- **Given:** trạng thái ban đầu và dữ liệu.
- **When:** hành động hoặc sự kiện.
- **Then:** kết quả quan sát được.

Tên test có thể rút gọn ba phần này thành một câu ngắn. Ví dụ:

| Given | When | Then | Tên test gợi ý |
|---|---|---|---|
| Giỏ hàng rỗng | Khách hàng gửi yêu cầu đặt hàng | Đơn bị từ chối | `rejectsOrder_whenCartIsEmpty()` |
| Đơn đang chờ thanh toán | Cổng thanh toán xác nhận thành công | Đơn chuyển sang `PAID` | `marksOrderAsPaid_whenPaymentIsApproved()` |
| Số lượng tồn kho nhỏ hơn số lượng yêu cầu | Khách hàng đặt hàng | Yêu cầu bị từ chối | `rejectsOrder_whenInventoryIsInsufficient()` |
| Mật khẩu ngắn hơn giới hạn tối thiểu | Người dùng đăng ký | Trả lỗi xác thực | `returnsValidationError_whenPasswordIsTooShort()` |

Nếu tên test không thể chỉ ra được Given hoặc Then, có thể test chưa có điều kiện hoặc kết quả rõ ràng. Khi đó, xem lại tiêu chí chấp nhận và làm rõ yêu cầu trước khi viết assertion.

## 8. Tên test và cấu trúc Arrange–Act–Assert

Tên test nên khớp với ba phần trong thân test:

1. **Arrange:** chuẩn bị dữ liệu, trạng thái ban đầu và test double cần thiết.
2. **Act:** thực hiện một hành động chính lên SUT.
3. **Assert:** kiểm tra kết quả mong đợi.

Ví dụ:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class OrderServiceTest {
    @Test
    void rejectsOrder_whenInventoryIsInsufficient() {
        // Arrange
        InventoryGateway inventory = sku -> 2;
        OrderService service = new OrderService(inventory);
        Cart cart = cartWithItem("SKU-001", 3);

        // Act
        OrderResult result = service.placeOrder(cart);

        // Assert
        assertTrue(result.isRejected());
        assertEquals("INSUFFICIENT_STOCK", result.errorCode());
    }
}
```

Tên test nêu kết quả từ chối và điều kiện tồn kho không đủ. Phần Arrange tạo stub luôn trả về hai sản phẩm, trong khi giỏ hàng yêu cầu ba. Phần Act gọi hành vi đặt hàng; phần Assert xác nhận kết quả từ chối. Nếu tên nói “không tạo yêu cầu thanh toán” nhưng phần Assert chỉ kiểm tra mã lỗi tồn kho, hãy cân nhắc bổ sung assertion tương ứng hoặc đổi tên để phản ánh chính xác điều test đang bảo vệ.

## 9. Những cách đặt tên làm giảm chất lượng test

| Tên chưa tốt | Vấn đề | Cách viết rõ hơn |
|---|---|---|
| `test1()` | Không có hành vi hoặc điều kiện | `rejectsOrder_whenCartIsEmpty()` |
| `testCalculate()` | Chỉ nêu tên hàm được gọi | `returnsBaseFee_whenWeightIsWithinStandardRange()` |
| `testInvalidInput()` | Không biết dữ liệu nào sai và kết quả gì | `throwsIllegalArgumentException_whenWeightIsNegative()` |
| `worksCorrectly()` | “Đúng” không phải kết quả có thể quan sát | `marksOrderAsPaid_whenPaymentIsApproved()` |
| `testRepositorySaveMethodCalled()` | Gắn với chi tiết triển khai | `persistsOrder_whenOrderIsValid()` |
| `shouldHandlePayment()` | Không nêu trạng thái sau thanh toán | `keepsOrderPending_whenPaymentIsDeclined()` |
| `testBoundary1()` | Không xác định ngưỡng hoặc phía của biên | `appliesHigherFee_whenWeightExceeds5000Grams()` |
| `testOrderWithEmptyCartAndInvalidCouponAndPaymentFailure()` | Gộp nhiều hành vi độc lập | Chia thành test cho giỏ hàng, mã giảm giá và thanh toán |

Một tên quá dài có thể cho thấy test đang gộp nhiều điều kiện hoặc cố kể toàn bộ kịch bản. Hãy giữ phần tên ở mức quy tắc chính; chuyển dữ liệu cụ thể vào tham số và tên hiển thị của từng lần chạy. Nếu vẫn cần một câu dài mới mô tả được test, xem xét chia test theo hành vi.

## 10. Duy trì quy ước tên trong nhóm

Để tên test nhất quán qua nhiều lớp và thành viên, nhóm nên thống nhất một số quy tắc:

- Chọn một mẫu tên, chẳng hạn `expectedOutcome_whenCondition`, và dùng nhất quán.
- Dùng động từ rõ ràng, mô tả kết quả quan sát được.
- Nêu điều kiện quan trọng, đặc biệt với trường hợp biên, trạng thái và lỗi phụ thuộc.
- Dùng tên lớp kết thúc bằng `Test` cho unit test và quy ước riêng như `IT` cho integration test nếu build tool được cấu hình tương ứng.
- Dùng `@DisplayName` khi báo cáo cần câu mô tả dễ đọc, nhất là khi nhóm muốn hiển thị tiếng Việt.
- Với test tham số hóa, đưa giá trị đầu vào và expected vào mẫu tên hiển thị để phân biệt từng lần chạy.
- Cập nhật tên khi hành vi hoặc điều kiện thay đổi; không để tên cũ mô tả một quy tắc đã bị thay thế.
- Không dùng tên test để thay cho tài liệu yêu cầu hoặc quyết định nghiệp vụ. Tên là bản tóm tắt ngắn của hành vi, còn nguồn và chi tiết quyết định cần được lưu ở nơi có thể truy vết.

Khi review code, hãy thử đọc riêng danh sách tên test. Nếu có thể hiểu được các hành vi chính, điều kiện và kết quả được bảo vệ, quy ước tên đang phát huy tác dụng. Nếu nhiều tên phải mở thân test mới hiểu, hãy đề nghị làm rõ tên cùng với việc xem lại ranh giới của test.

## 11. Checklist trước khi hoàn thành bước Red

- [ ] Tên test nêu hành vi hoặc kết quả cần xác nhận.
- [ ] Tên thể hiện điều kiện quan trọng hoặc ngữ cảnh kích hoạt.
- [ ] Tên phản ánh đúng assertion và hành vi thực tế trong thân test.
- [ ] Expected result bắt nguồn từ yêu cầu hoặc quyết định đã xác nhận.
- [ ] Tên không dựa vào chi tiết triển khai có thể thay đổi khi refactor.
- [ ] Trường hợp biên và lỗi nêu rõ ngưỡng, dữ liệu hoặc loại lỗi liên quan.
- [ ] Test tham số hóa có tên chung rõ ràng và tên hiển thị phân biệt từng bộ dữ liệu.
- [ ] Tên lớp và phương thức tuân theo quy ước của dự án và được JUnit/build tool khám phá.
- [ ] Khi test thất bại, báo cáo giúp người đọc hiểu hành vi nào chưa đạt mà không cần đoán.

Tên test rõ ràng làm cho ý định của bước Red dễ hiểu trước khi mã sản phẩm được viết. Khi tên thể hiện điều kiện và kết quả mong đợi, nhóm có thể đọc báo cáo nhanh, nhận ra trường hợp biên đang thất bại và duy trì bộ test như một mô tả có thể chạy được của hành vi phần mềm. Đây là nền tảng để tiếp tục bước Green và Refactor một cách có kiểm soát.
