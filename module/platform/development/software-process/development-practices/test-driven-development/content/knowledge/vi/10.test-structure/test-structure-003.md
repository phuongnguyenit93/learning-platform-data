# Giữ một hành vi rõ ràng dù cần nhiều assertion liên quan

Một ca kiểm thử tốt tập trung vào một hành vi có thể quan sát được. Điều đó không có nghĩa là mỗi test chỉ được phép có đúng một assertion. Một hành vi nghiệp vụ có thể tạo ra nhiều kết quả liên quan: một đơn hàng được xác nhận có mã đơn, trạng thái, số lượng sản phẩm, tổng tiền và đơn vị tiền tệ. Kiểm tra các thuộc tính đó cùng nhau có thể giúp test diễn đạt trọn vẹn một hợp đồng duy nhất.

Điều cần giữ rõ là **phạm vi hành vi mà test đang bảo vệ**. Nhiều assertion cùng xác minh một kết quả nghiệp vụ thường tạo thành một test dễ hiểu. Nhiều assertion kiểm tra các kịch bản hoặc quy tắc không liên quan có thể khiến test khó đọc, khó chẩn đoán và dễ hỏng khi thay đổi.

Với JUnit 5, phương thức assertAll cho phép nhóm các assertion liên quan. Khi một assertion thất bại, JUnit vẫn thực hiện các assertion còn lại trong nhóm và báo cáo các lỗi cùng lúc. Bài học này trình bày cách chọn phạm vi test, tổ chức nhiều assertion, và quyết định khi nào nên tách một test thành các test nhỏ hơn.

## 1. Một hành vi không đồng nghĩa với một assertion

Hãy phân biệt hai khái niệm:

- **Hành vi:** điều hệ thống cam kết thực hiện trong một điều kiện cụ thể.
- **Assertion:** một phép kiểm tra dùng để xác minh một phần của cam kết đó.

Ví dụ: “Khi thanh toán thành công, hệ thống trả về xác nhận đơn hàng chính xác.” Đây là một hành vi. Để xác minh xác nhận chính xác, test có thể cần kiểm tra mã đơn, trạng thái, tổng tiền và số lượng mặt hàng. Những assertion này cùng mô tả một kết quả nghiệp vụ.

Ngược lại, “thanh toán thành công” và “thẻ bị từ chối” là hai kịch bản khác nhau. Chúng có điều kiện đầu vào và kết quả mong đợi khác nhau, nên thường nên nằm trong hai test riêng.

| Câu hỏi | Hướng quyết định |
|---|---|
| Các assertion có cùng mô tả một kết quả hoặc hợp đồng không? | Có thể giữ chung trong một test |
| Chúng có dùng cùng điều kiện và một hành động chính không? | Có thể nhóm nếu các kết quả liên quan |
| Một assertion thất bại có làm các assertion còn lại mất ý nghĩa không? | Cân nhắc tách hoặc sắp xếp lại |
| Các assertion thuộc các kịch bản khác nhau không? | Tách thành các test riêng |
| Tên test có thể mô tả rõ tất cả điều được xác minh không? | Nếu không, phạm vi có thể đang quá rộng |

Mục tiêu là một test có thể được giải thích bằng một câu ngắn. Nếu phải dùng nhiều câu không liên quan để giải thích test đang làm gì, hãy xem xét tách test.

## 2. Bắt đầu từ cấu trúc Arrange–Act–Assert

Arrange–Act–Assert (AAA) giúp test có trình tự rõ ràng:

1. **Arrange:** chuẩn bị điều kiện, dữ liệu và các phụ thuộc cần thiết.
2. **Act:** thực hiện một hành động chính mà test muốn kiểm tra.
3. **Assert:** xác minh kết quả quan sát được.

Ví dụ, một khách hàng thanh toán giỏ hàng hợp lệ. Hành vi cần bảo vệ là dịch vụ trả về xác nhận mô tả đúng đơn hàng vừa được chấp nhận:

~~~java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import org.junit.jupiter.api.Test;

class CheckoutServiceTest {
    @Test
    void successfulCheckoutReturnsCompleteConfirmation() {
        // Arrange
        Cart cart = CartTestData.withTwoItemsTotaling(25_000L);
        CheckoutService service = new CheckoutService(
            new ApprovedPaymentGateway(),
            new FixedOrderIdGenerator("order-42")
        );

        // Act
        OrderConfirmation confirmation = service.checkout(cart);

        // Assert
        assertNotNull(confirmation);
        assertAll(
            "confirmation for a successful checkout",
            () -> assertEquals("order-42", confirmation.orderId()),
            () -> assertEquals(OrderStatus.CONFIRMED, confirmation.status()),
            () -> assertEquals(2, confirmation.itemCount()),
            () -> assertEquals(25_000L, confirmation.totalInCents()),
            () -> assertEquals("VND", confirmation.currency())
        );
    }
}
~~~

Các lớp CartTestData, ApprovedPaymentGateway, FixedOrderIdGenerator, CheckoutService và OrderConfirmation đại diện cho thành phần của ứng dụng; tên và constructor cần điều chỉnh theo dự án thực tế. Bộ sinh mã đơn cố định giúp test có kết quả lặp lại. Điểm quan trọng của ví dụ là test chuẩn bị một giỏ hàng, thực hiện một lần thanh toán và kiểm tra nhiều thuộc tính của cùng một xác nhận.

Mã đơn, trạng thái, số lượng, tổng tiền và đơn vị tiền tệ không phải năm hành vi độc lập. Chúng là các thuộc tính cấu thành kết quả của một hành vi: xác nhận đúng cho lần thanh toán thành công. Đặt chúng trong cùng test giúp người đọc thấy đầy đủ hợp đồng của kết quả đó.

assertNotNull được đặt trước assertAll vì các assertion bên trong cần truy cập confirmation. Nếu đối tượng xác nhận là null, test dừng tại lỗi nền tảng đó thay vì tạo thêm nhiều lỗi truy cập thuộc tính không hữu ích.

## 3. Dùng assertAll trong JUnit 5

Thông thường, các assertion được gọi tuần tự sẽ dừng test ngay tại assertion đầu tiên thất bại:

~~~java
assertEquals("order-42", confirmation.orderId());
assertEquals(OrderStatus.CONFIRMED, confirmation.status());
assertEquals(25_000L, confirmation.totalInCents());
~~~

Cách viết này hoàn toàn hợp lệ và phù hợp khi assertion sau phụ thuộc vào kết quả trước hoặc khi muốn dừng ngay ở lỗi đầu tiên. Tuy nhiên, nếu các thuộc tính độc lập và cùng mô tả một kết quả, assertAll giúp thu thập nhiều sai lệch trong một lần chạy:

~~~java
assertAll(
    "order confirmation",
    () -> assertEquals("order-42", confirmation.orderId()),
    () -> assertEquals(OrderStatus.CONFIRMED, confirmation.status()),
    () -> assertEquals(25_000L, confirmation.totalInCents())
);
~~~

Mỗi lambda là một Executable mà JUnit thực thi. Nếu một assertion thất bại, JUnit ghi nhận lỗi đó và tiếp tục với các lambda còn lại. Sau khi chạy hết nhóm, JUnit báo lỗi tổng hợp để người phát triển thấy những thuộc tính nào chưa đúng.

### Nhóm assertion theo phần ý nghĩa

Khi một kết quả có nhiều nhóm thuộc tính, có thể dùng assertAll lồng nhau để báo cáo có cấu trúc:

~~~java
assertAll(
    "order confirmation",
    () -> assertAll(
        "identity and state",
        () -> assertEquals("order-42", confirmation.orderId()),
        () -> assertEquals(OrderStatus.CONFIRMED, confirmation.status())
    ),
    () -> assertAll(
        "order summary",
        () -> assertEquals(2, confirmation.itemCount()),
        () -> assertEquals(25_000L, confirmation.totalInCents()),
        () -> assertEquals("VND", confirmation.currency())
    )
);
~~~

Nhóm lồng nhau giúp thông báo lỗi thể hiện phần nào của xác nhận không đúng. Không cần tạo nhiều cấp nhóm nếu chúng không làm kết quả dễ hiểu hơn.

### Khi nào nên dùng assertAll?

assertAll đặc biệt hữu ích khi:

- Nhiều thuộc tính độc lập của cùng một đối tượng kết quả cần được xác minh.
- Một phản hồi API có nhiều trường cùng thuộc một hợp đồng.
- Một trạng thái nghiệp vụ có một số điều kiện liên quan phải cùng đúng.
- Người phát triển sẽ tiết kiệm thời gian nếu thấy mọi sai lệch trong một lần chạy.

Không cần dùng assertAll cho mọi test. Với một kết quả đơn giản, một assertion rõ ràng thường dễ đọc hơn. Với một chuỗi kiểm tra mà bước sau phụ thuộc vào bước trước, fail-fast có thể phù hợp hơn.

## 4. Giữ các assertion độc lập và có ý nghĩa

Một nhóm assertion hiệu quả nên có những đặc điểm sau:

1. Mỗi assertion kiểm tra một thuộc tính hoặc điều kiện có thể gọi tên.
2. Các assertion cùng thuộc một hành vi hoặc hợp đồng.
3. Một assertion thất bại không làm các assertion khác trở nên vô nghĩa.
4. Các assertion không gây thay đổi trạng thái khi chạy.
5. Kết quả mong đợi đến từ yêu cầu hoặc dữ liệu test rõ ràng.

Ví dụ tốt:

~~~java
assertAll(
    "saved customer profile",
    () -> assertEquals("customer-7", profile.id()),
    () -> assertEquals("An", profile.firstName()),
    () -> assertEquals("Nguyen", profile.lastName()),
    () -> assertEquals("an@example.test", profile.email())
);
~~~

Các assertion cùng xác minh một hồ sơ khách hàng được lưu đúng. Nếu email sai, các thuộc tính định danh khác vẫn có thể được kiểm tra và báo cáo.

Ví dụ cần xem xét lại:

~~~java
assertAll(
    () -> assertEquals("customer-7", profile.id()),
    () -> assertEquals(0, inventory.availableQuantity("item-1")),
    () -> assertEquals("SENT", emailGateway.lastMessageStatus()),
    () -> assertEquals(200, unrelatedHealthEndpoint.statusCode())
);
~~~

Những assertion này thuộc nhiều thành phần và hành vi khác nhau. Một test có thể đang kiểm tra quá nhiều trách nhiệm cùng lúc. Khi nó thất bại, khó biết người đọc nên điều tra việc lưu hồ sơ, cập nhật kho, gửi email hay endpoint sức khỏe. Hãy tách thành test theo từng hợp đồng hoặc từng hành vi, trừ khi mục tiêu rõ ràng là xác minh một luồng đầu cuối bao gồm tất cả các hiệu ứng đó.

## 5. Khi nào nên tách thành nhiều test?

Một test nên được tách khi các phần xác minh có thể thất bại độc lập vì những lý do khác nhau và không cùng mô tả một hành vi.

Ví dụ, một lớp test thanh toán có thể có:

~~~java
@Test
void successfulCheckoutReturnsConfirmedOrder() {
    // Một hành vi: thanh toán được chấp nhận và trả xác nhận đơn.
}

@Test
void declinedPaymentDoesNotConfirmOrder() {
    // Một hành vi khác: thanh toán bị từ chối.
}

@Test
void invalidCartIsRejectedBeforePayment() {
    // Một hành vi khác: giỏ hàng không hợp lệ.
}
~~~

Không nên đưa cả ba kịch bản vào một test chỉ vì chúng đều liên quan đến checkout. Chúng có điều kiện, kết quả và nguyên nhân thất bại riêng. Tách test giúp báo cáo chính xác kịch bản nào đang hỏng.

Một số dấu hiệu cho thấy cần tách:

- Test có nhiều lần Act cho các hành động nghiệp vụ khác nhau.
- Tên test cần chứa nhiều từ “và” để mô tả các kết quả không liên quan.
- Test thất bại thường xuyên ở một phần không liên quan đến phần đang thay đổi.
- Việc chuẩn bị dữ liệu cho các assertion khác nhau đến mức phải tạo nhiều kịch bản riêng.
- Một assertion chỉ có thể chạy sau khi nhánh điều kiện của assertion khác được thực hiện.
- Một test phải xác minh nhiều trạng thái độc lập thuộc nhiều thành phần.

Tuy nhiên, không tách máy móc mỗi assertion thành một test. Nếu năm assertion cùng xác minh năm trường của một phản hồi duy nhất, việc tạo năm test gần giống nhau sẽ lặp lại Arrange và Act, đồng thời làm mất cái nhìn tổng thể về hợp đồng.

## 6. Assertion cho kết quả và tác động phụ

Một hành vi có thể bao gồm kết quả trả về và một tác động phụ có ý nghĩa. Ví dụ, khi đơn hợp lệ được thanh toán, dịch vụ trả về xác nhận và gửi một yêu cầu thu tiền. Nếu việc gửi đúng một yêu cầu là một phần của hợp đồng nghiệp vụ, test có thể kiểm tra cả hai:

~~~java
import java.util.List;

@Test
void successfulCheckoutReturnsConfirmationAndRequestsPaymentOnce() {
    Cart cart = CartTestData.withTwoItemsTotaling(25_000L);
    RecordingPaymentGateway gateway = new RecordingPaymentGateway();
    CheckoutService service = new CheckoutService(gateway);

    OrderConfirmation confirmation = service.checkout(cart);

    List<PaymentRequest> requests = gateway.paymentRequests();
    assertEquals(1, requests.size());
    PaymentRequest paymentRequest = requests.get(0);

    assertAll(
        "successful checkout",
        () -> assertEquals(OrderStatus.CONFIRMED, confirmation.status()),
        () -> assertEquals(25_000L, confirmation.totalInCents()),
        () -> assertEquals(25_000L, paymentRequest.amountInCents())
    );
}
~~~

Ví dụ này dùng một fake hoặc recording test double để lưu yêu cầu đã nhận. Việc xác minh một yêu cầu thanh toán được gửi là có ý nghĩa vì nó thể hiện hệ thống thực hiện tác động bên ngoài cần thiết.

Nếu test phải kiểm tra hàng chục lời gọi nội bộ như getter, setter hoặc thứ tự gọi các phương thức riêng tư, đó có thể là dấu hiệu test đang phụ thuộc vào cách cài đặt. Chỉ xác minh tương tác khi chúng là một phần của hợp đồng cần bảo vệ.

Ngoài ra, không nên dùng assertAll để gom các hành động làm thay đổi hệ thống. Các lambda trong nhóm nên thực hiện assertion trên kết quả đã có. Hãy thực hiện hành động chính một lần ở phần Act rồi kiểm tra trạng thái sau hành động.

## 7. Kiểm tra ngoại lệ bằng nhiều assertion liên quan

Một hành vi lỗi cũng có thể cần nhiều assertion. Chẳng hạn, giả sử ứng dụng định nghĩa InvalidSubtotalException, một lớp con của IllegalArgumentException có phương thức code(). Khi tổng tiền âm được gửi vào chính sách vận chuyển, hệ thống phải từ chối bằng loại ngoại lệ và mã lỗi phù hợp:

~~~java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void negativeSubtotalIsRejectedWithActionableError() {
    InvalidSubtotalException exception = assertThrows(
        InvalidSubtotalException.class,
        () -> policy.feeFor(-1L)
    );

    assertAll(
        "invalid subtotal error",
        () -> assertEquals(
            "subtotal must not be negative",
            exception.getMessage()
        ),
        () -> assertEquals("INVALID_SUBTOTAL", exception.code())
    );
}
~~~

assertThrows đã xác minh loại ngoại lệ và trả lại đối tượng ngoại lệ để kiểm tra thêm. Các assertion tiếp theo cùng mô tả hợp đồng lỗi: thông điệp và mã lỗi giúp người gọi hiểu nguyên nhân. Nếu hệ thống không quy định mã lỗi, chỉ kiểm tra thông điệp khi đó là một phần ổn định của hợp đồng.

Không nên kiểm tra toàn bộ stack trace hoặc câu chữ nội bộ dễ thay đổi nếu người gọi không dựa vào chúng. Kiểm tra mã lỗi ổn định hoặc loại ngoại lệ thường bền vững hơn.

## 8. Đặt tên test và assertion để người khác dễ đọc

Tên test nên mô tả điều kiện và hành vi chính, còn tên nhóm assertAll có thể mô tả phần kết quả đang được kiểm tra:

~~~java
@Test
void successfulCheckoutReturnsCompleteConfirmation() {
    // Arrange
    // Act

    assertAll(
        "confirmation for a successful checkout",
        // assertions
    );
}
~~~

Một số quy tắc hữu ích:

- Dùng tên test như successfulCheckoutReturnsCompleteConfirmation.
- Đặt tên nhóm theo đối tượng hoặc kết quả, ví dụ order identity, payment summary.
- Dùng giá trị expected rõ ràng; tránh tính expected bằng chính công thức của mã sản phẩm.
- Giữ dữ liệu đầu vào quan trọng ngay trong test hoặc fixture có tên dễ hiểu.
- Không đưa chi tiết triển khai vào tên test nếu chúng không phải hành vi cần bảo vệ.

Nếu test có nhiều assertion, người đọc phải nhìn thấy mối liên hệ giữa chúng ngay từ tên test và tên nhóm.

## 9. Tránh những cách dùng nhiều assertion gây khó bảo trì

**Gom assertion không liên quan.** Việc dùng assertAll không biến các hành vi khác nhau thành một hành vi. Nhóm chỉ nên chứa những kiểm tra có chung điều kiện và kết quả nghiệp vụ.

**Assertion trùng lặp.** Kiểm tra cùng một giá trị nhiều lần qua các biểu thức khác nhau làm test dài mà không tăng độ tin cậy. Mỗi assertion nên bổ sung thông tin mới.

**Kiểm tra quá nhiều chi tiết.** Một đối tượng có thể có nhiều trường nội bộ không thuộc hợp đồng công khai. Hãy chọn những thuộc tính mà người gọi cần dựa vào.

**Tính expected bằng cùng logic với production.** Nếu test gọi một hàm tính expected giống hệt công thức sản phẩm, cả hai có thể mắc cùng một lỗi. Ưu tiên giá trị kỳ vọng cụ thể hoặc nguồn dữ liệu độc lập.

**Dùng assertAll khi assertion phụ thuộc nhau.** Nếu bước sau cần kết quả an toàn từ bước trước, hãy dùng assertion thông thường trước hoặc tách test. Ví dụ, kiểm tra đối tượng không null trước khi truy cập thuộc tính.

**Dùng nhiều Act không liên quan trong cùng test.** Một test nên có một hành động chính. Nếu cần kiểm tra nhiều trạng thái sau hành động đó, dùng nhiều assertion; nếu cần thực hiện nhiều kịch bản, tách test.

## 10. Quy trình quyết định số lượng assertion

Khi viết một test trong TDD, hãy làm theo các bước:

1. Viết hành vi cần bảo vệ bằng một câu: “Khi …, hệ thống …”.
2. Chuẩn bị một điều kiện và một bộ dữ liệu cho hành vi đó.
3. Thực hiện một hành động chính.
4. Liệt kê các thuộc tính hoặc hiệu ứng có ý nghĩa để chứng minh hành vi đã xảy ra.
5. Nhóm các assertion nếu chúng cùng mô tả một kết quả và độc lập với nhau.
6. Tách test nếu một phần kiểm tra một kịch bản, điều kiện hoặc quy tắc khác.
7. Chạy test và đọc toàn bộ thông báo thất bại để xác định sai lệch.
8. Khi refactor test, giữ nguyên ý nghĩa của các assertion và chạy lại test.

Sơ đồ lựa chọn:

~~~text
Các assertion cùng một test
          |
          v
Cùng một hành vi hoặc hợp đồng?
       /       \
     Có         Không
     |            |
     v            v
Cùng một kết     Tách thành
quả quan sát?    test riêng
  /      \
Có        Không
|           |
v           v
Có thể     Xem xét tách
nhóm        test hoặc xác định
assertAll   lại hành vi
~~~

## 11. Danh sách tự kiểm tra

- [ ] Tên test mô tả một hành vi có thể quan sát được.
- [ ] Test có một điều kiện và một hành động chính rõ ràng.
- [ ] Mọi assertion đều góp phần xác minh cùng hành vi hoặc hợp đồng.
- [ ] Các assertion độc lập và an toàn khi được thực hiện trong assertAll.
- [ ] Các trường hợp thuộc kịch bản khác được tách thành test riêng.
- [ ] Assertion kiểm tra kết quả có ý nghĩa, không khóa vào chi tiết nội bộ.
- [ ] Dữ liệu expected rõ ràng và không lặp lại logic production.
- [ ] Nhóm assertion có tên giúp thông báo thất bại dễ đọc.
- [ ] Test liên quan vẫn chạy đúng sau khi refactor.

Một test có thể cần nhiều assertion để mô tả đầy đủ một hành vi. Khi các assertion cùng kiểm tra một kết quả nghiệp vụ, nhóm chúng lại giúp test rõ ràng và báo cáo lỗi hữu ích hơn. Khi chúng thuộc các kịch bản hoặc trách nhiệm khác nhau, hãy tách test. Cách tổ chức này giữ cho mỗi test có một mục đích dễ hiểu mà vẫn kiểm tra đủ những gì người gọi cần tin cậy.
