# Xử lý kiểm thử vỡ do bám vào cấu trúc triển khai

Trong Test-Driven Development (TDD), bộ kiểm thử giúp bảo vệ hành vi khi mã được thay đổi qua các vòng Red–Green–Refactor. Tuy nhiên, một test có thể thất bại sau khi refactor dù người dùng vẫn nhận đúng kết quả. Điều này thường xảy ra khi test phụ thuộc quá sâu vào cách triển khai: tên hàm nội bộ, thứ tự gọi phương thức, số lần truy cập repository, cấu trúc object hoặc một chuỗi thao tác cụ thể.

Khi gặp test vỡ, việc đầu tiên là xác định hành vi có thực sự thay đổi hay test chỉ bị ảnh hưởng bởi cấu trúc mới. Nếu kết quả quan sát được đã sai, đó có thể là hồi quy cần sửa. Nếu hợp đồng vẫn được đáp ứng nhưng test chỉ thất bại vì một lời gọi nội bộ đã được tách, gộp hoặc thay thế, test đang bảo vệ chi tiết triển khai và cần được điều chỉnh.

Mục tiêu là giữ test nhạy với thay đổi hành vi có ý nghĩa, đồng thời ít bị ảnh hưởng bởi những thay đổi cấu trúc không làm thay đổi hợp đồng. Điều này giúp nhóm refactor tự tin hơn và giảm chi phí bảo trì bộ test.

## 1. Vì sao test có thể vỡ sau refactor?

Một test có thể phụ thuộc vào hai nhóm thông tin:

- **Hành vi có thể quan sát:** giá trị trả về, trạng thái được công bố, dữ liệu đã lưu, thông báo đã gửi hoặc lỗi mà caller nhận được.
- **Cách triển khai bên trong:** phương thức private nào được gọi, bao nhiêu helper được chạy, một thuật toán dùng vòng lặp hay stream, thứ tự các bước nội bộ hoặc object được chia thành bao nhiêu lớp.

Nhóm thứ nhất thường là điều cần bảo vệ. Nhóm thứ hai thường có thể thay đổi trong refactor mà không làm thay đổi hành vi. Nếu test phụ thuộc vào nhóm thứ hai, một thay đổi cấu trúc vô hại cũng có thể khiến nhiều test đỏ.

Ví dụ, một dịch vụ lập hóa đơn ban đầu tính tổng tiền bằng một phương thức `calculateSubtotal`, sau đó gọi `applyDiscount` và cuối cùng tạo hóa đơn. Trong refactor, nhóm có thể đưa phần tính chiết khấu vào một đối tượng chính sách hoặc gộp hai phép tính thành một hàm miền. Nếu test kiểm tra chính xác từng helper đã được gọi, nó sẽ thất bại dù tổng tiền và hóa đơn vẫn đúng.

Các dấu hiệu test đang bám vào triển khai:

- Dùng spy để xác nhận một helper nội bộ được gọi.
- Kiểm tra thứ tự các lời gọi giữa những cộng tác viên khi thứ tự đó không phải hợp đồng.
- Xác nhận chính xác số lần gọi getter, mapper hoặc phương thức truy vấn phụ trợ.
- Truy cập field private bằng reflection để kiểm tra trạng thái nội bộ.
- So sánh toàn bộ cấu trúc object dù chỉ một vài thuộc tính có ý nghĩa với caller.
- Test thất bại khi đổi tên, tách hoặc gộp phương thức dù đầu ra và tác động bên ngoài không đổi.

Không phải mọi kiểm tra tương tác đều sai. Gửi một khoản thanh toán đúng một lần hoặc phát một sự kiện sau khi đơn hàng được xác nhận có thể là hành vi quan trọng. Cần phân biệt tương tác thuộc hợp đồng với lời gọi chỉ là chi tiết tổ chức mã.

## 2. Phân loại lỗi trước khi sửa test

Không nên mặc định rằng mọi test đỏ sau refactor đều là test yếu. Hãy xác định nguyên nhân bằng cách xem thông báo lỗi, dữ liệu và hành vi công khai.

| Dấu hiệu thất bại | Khả năng nguyên nhân | Cách xử lý |
|---|---|---|
| Giá trị trả về khác mong đợi | Hành vi nghiệp vụ có thể đã thay đổi | Kiểm tra thuật toán, điều kiện và yêu cầu; sửa mã nếu có hồi quy. |
| Trạng thái hoặc dữ liệu lưu không đúng | Tác động bên ngoài có thể bị thay đổi | Kiểm tra ranh giới lưu trữ và hợp đồng dữ liệu. |
| Test chỉ thất bại ở `verify(...)` của một helper | Test có thể phụ thuộc cấu trúc nội bộ | Xác định helper có đại diện cho hành vi công khai không; nếu không, chuyển sang assertion kết quả. |
| Test chỉ thất bại do thứ tự gọi mock | Có thể đang khóa chặt thứ tự triển khai | Chỉ giữ kiểm tra thứ tự nếu caller hoặc hệ thống ngoài thực sự phụ thuộc vào thứ tự đó. |
| Test không tìm thấy field hoặc method sau khi đổi tên | Test truy cập chi tiết triển khai | Dùng API công khai và trạng thái quan sát được. |
| Test thất bại ngẫu nhiên hoặc theo thứ tự chạy | Có thể do trạng thái dùng chung hoặc môi trường | Làm test độc lập, cố định dữ liệu và cô lập phụ thuộc. |
| Nhiều test ở các tầng khác nhau cùng thất bại | Thay đổi có thể đã phá một hợp đồng dùng chung | Tìm test nhỏ nhất tái hiện và xác định tầng gây sai lệch. |

Một quy trình chẩn đoán ngắn:

1. Chạy riêng test thất bại để đọc thông báo đầy đủ.
2. Xác định assertion nào hỏng: kết quả, trạng thái, ngoại lệ hay lời gọi mock.
3. Thực hiện cùng hành động qua API công khai và quan sát kết quả.
4. So sánh kết quả với yêu cầu đã thống nhất.
5. Nếu hành vi sai, sửa sản phẩm; nếu hành vi đúng nhưng test đòi hỏi chi tiết đã đổi, sửa test để phản ánh hợp đồng.
6. Chạy lại test liên quan và bộ test phù hợp để phát hiện tác động lan rộng.

Đừng sửa test chỉ để làm pipeline xanh. Trước hết phải biết test đang bảo vệ điều gì và liệu điều đó còn là một phần của hợp đồng hay không.

## 3. Ví dụ về test phụ thuộc vào helper nội bộ

Giả sử `InvoiceService` tạo hóa đơn từ giỏ hàng. Một test dùng spy để kiểm tra các bước nội bộ:

```java
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;

import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verify;

class InvoiceServiceTest {

    @Test
    void usesSubtotalAndDiscountHelpers() {
        InvoiceService service = spy(new InvoiceService());
        Cart cart = Cart.withItem("BOOK", 2, new BigDecimal("100.00"));

        service.createInvoice(cart);

        verify(service).calculateSubtotal(cart);
        verify(service).applyDiscount(new BigDecimal("200.00"));
    }
}
```

Test này có thể thất bại nếu refactor đưa phép tính vào `PricingPolicy`, thay đổi cách biểu diễn trung gian hoặc tính trực tiếp trong một phương thức khác. Nhưng điều người dùng cần biết có thể chỉ là hóa đơn có tổng tiền đúng và mức giảm giá đúng.

Hãy viết test qua hành vi công khai:

```java
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;

import static org.junit.jupiter.api.Assertions.assertEquals;

class InvoiceServiceTest {

    @Test
    void createsInvoiceWithExpectedSubtotalDiscountAndTotal() {
        InvoiceService service = new InvoiceService();
        Cart cart = Cart.withItem("BOOK", 2, new BigDecimal("100.00"));

        Invoice invoice = service.createInvoice(cart);

        assertEquals(new BigDecimal("200.00"), invoice.subtotal());
        assertEquals(new BigDecimal("20.00"), invoice.discount());
        assertEquals(new BigDecimal("180.00"), invoice.total());
    }
}
```

Ví dụ giả định quy tắc giảm giá 10% đã được xác định và `Invoice` công khai các giá trị trên. Nếu scale của `BigDecimal` không thuộc hợp đồng, có thể so sánh bằng `compareTo` hoặc dùng assertion phù hợp để so sánh giá trị số học. Test mới không quan tâm hệ thống dùng helper, stream hay một đối tượng chính sách để tính toán.

## 4. Kiểm tra kết quả quan sát được thay vì cấu trúc trung gian

Khi refactor, hãy xem caller có thể quan sát điều gì. Tùy loại chức năng, đó có thể là:

- Giá trị trả về từ API.
- Trạng thái miền sau thao tác.
- Dữ liệu được ghi vào kho lưu trữ.
- Sự kiện hoặc thông báo được phát ra.
- Kết quả lỗi và khả năng phục hồi đã được công bố.
- Một tác động bên ngoài quan trọng như giao dịch thanh toán.

Ví dụ, nếu phương thức `placeOrder` trả về một `OrderReceipt`, test nên kiểm tra mã đơn, tổng tiền và trạng thái được cam kết. Không cần kiểm tra dịch vụ đã tạo bao nhiêu object trung gian hoặc gọi helper theo trình tự nào.

```java
@Test
void returnsReceiptForAcceptedOrder() {
    OrderService service = orderServiceWithAvailableCartAndApprovedPayment();

    OrderReceipt receipt = service.placeOrder(
        new PlaceOrderRequest("cart-17", "customer-8", "request-42")
    );

    assertEquals("order-91", receipt.orderId());
    assertEquals(OrderStatus.CONFIRMED, receipt.status());
    assertEquals(125_000L, receipt.totalVnd());
}
```

Hàm `orderServiceWithAvailableCartAndApprovedPayment()` ở đây là test fixture do nhóm định nghĩa để chuẩn bị các phụ thuộc có kết quả xác định. Nó nên tạo một kịch bản dễ hiểu, không giấu những điều kiện quan trọng làm test khó đọc.

Nếu API không trả dữ liệu nhưng có tác động phụ, hãy quan sát kết quả ở ranh giới thích hợp. Ví dụ, sau khi lưu một đơn hàng, có thể dùng fake repository để đọc đơn đã lưu và kiểm tra trạng thái, tổng tiền cùng các dòng hàng. Cách này xác nhận dữ liệu có ý nghĩa thay vì xác minh từng phương thức mapper đã được gọi.

## 5. Khi nào kiểm tra tương tác là cần thiết?

Một số hành vi được định nghĩa bởi tương tác với hệ thống khác. Trong các trường hợp đó, mock hoặc spy có thể giúp xác nhận hợp đồng.

Ví dụ, khi đơn hàng được xác nhận, cổng thanh toán phải được gọi đúng một lần với đúng số tiền. Đây là một tác động bên ngoài có thể tạo giao dịch thật, nên số lần gọi có ý nghĩa:

```java
import org.junit.jupiter.api.Test;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.times;

class OrderServiceTest {

    @Test
    void chargesPaymentGatewayOnceForConfirmedOrder() {
        PaymentGateway payments = mock(PaymentGateway.class);
        OrderService service = new OrderService(payments);

        service.charge("customer-8", 125_000L);

        verify(payments, times(1)).charge("customer-8", 125_000L);
    }
}
```

Trong trường hợp này, kiểm tra tương tác bảo vệ yêu cầu không thu tiền nhiều lần. Tuy nhiên, nếu `OrderService` gọi một helper `normalizeAmount` hoặc `buildPaymentCommand`, không cần xác minh helper đó được gọi bao nhiêu lần. Caller quan tâm đến giao dịch thực sự gửi ra cổng thanh toán.

Chỉ kiểm tra thứ tự khi thứ tự là một phần của hợp đồng. Ví dụ, hệ thống phải xác nhận thanh toán trước khi phát sự kiện `OrderConfirmed`; phát sự kiện trước khi thanh toán được chấp nhận có thể khiến hệ thống khác xử lý một đơn chưa hợp lệ. Khi đó, một test thứ tự giữa hai ranh giới bên ngoài có thể có giá trị.

```java
InOrder order = inOrder(payments, events);
order.verify(payments).charge("customer-8", 125_000L);
order.verify(events).publish(any(OrderConfirmed.class));
```

Đoạn trên cần các import Mockito tương ứng (`inOrder`, `InOrder`, `any`) và chỉ phù hợp nếu hợp đồng thực sự yêu cầu thanh toán hoàn tất trước khi phát sự kiện. Nếu thứ tự helper nội bộ có thể đổi mà không ảnh hưởng kết quả, không nên khóa nó trong test.

## 6. Giảm mock sâu và thay bằng fake hoặc đối tượng thật đơn giản

Mock sâu (deep stubbing) hoặc chuỗi mock lồng nhau thường khiến test mô tả cấu trúc object hơn là hành vi. Ví dụ, một test cấu hình nhiều tầng như `when(response.customer().address().city()).thenReturn(...)` có thể vỡ khi mô hình miền được tổ chức lại.

Hãy cân nhắc các lựa chọn sau:

| Cách chuẩn bị | Khi phù hợp | Lợi ích |
|---|---|---|
| Đối tượng giá trị thật | Dữ liệu nhỏ, bất biến và dễ tạo | Test phản ánh mô hình miền thật. |
| Builder hoặc fixture | Object cần nhiều trường nhưng cấu trúc chuẩn bị lặp lại | Giảm nhiễu mà vẫn thể hiện dữ liệu quan trọng. |
| Fake | Cần hành vi đơn giản như repository lưu trong bộ nhớ | Có thể kiểm tra kết quả qua dữ liệu đã lưu. |
| Stub | Cần phản hồi xác định từ một phụ thuộc | Cô lập test khỏi mạng, thời gian hoặc dịch vụ ngoài. |
| Mock | Cần xác minh một tương tác thuộc hợp đồng | Kiểm tra được tác động bên ngoài và số lần thực hiện. |

Không nên thay tất cả mock bằng fake một cách máy móc. Hãy chọn test double theo mục tiêu. Mock hữu ích khi tương tác là hành vi; fake hữu ích khi kết quả trạng thái quan trọng; stub hữu ích khi cần cung cấp dữ liệu xác định.

## 7. Tránh kiểm tra trạng thái private và dùng reflection

Test dùng reflection để đọc field private thường bám vào biểu diễn nội bộ:

```java
// Ví dụ không nên dùng cho test hợp đồng thông thường.
Field field = service.getClass().getDeclaredField("cachedTotal");
field.setAccessible(true);
assertEquals(200_000L, field.get(service));
```

Nếu nhóm đổi tên field, loại bỏ cache hoặc chuyển trạng thái sang một đối tượng khác, test sẽ vỡ dù caller không nhận thấy khác biệt. Hơn nữa, field private có thể không có ý nghĩa ổn định về mặt nghiệp vụ.

Thay vào đó, kiểm tra kết quả mà trạng thái đó tạo ra. Nếu cache là chi tiết tối ưu hóa, gọi API và xác nhận cùng một kết quả đúng. Nếu cache có tác động quan sát được như số lần gọi dịch vụ ngoài giảm xuống, hãy kiểm tra tác động đó ở ranh giới phụ thuộc với số lần gọi có ý nghĩa.

Có trường hợp cần kiểm tra invariant nội bộ, chẳng hạn cấu trúc dữ liệu thuật toán hoặc một thành phần không có API quan sát phù hợp. Khi đó, hãy cân nhắc test riêng cho abstraction sở hữu invariant, hoặc mở một API package-private có lý do thiết kế rõ ràng. Tránh dùng reflection chỉ để vượt qua ranh giới đóng gói.

## 8. Xử lý test vỡ khi đổi cấu trúc object

Một refactor có thể thay đổi cách object được biểu diễn:

- Một class được chuyển thành record.
- Nhiều field được gom vào một value object.
- Một entity được thay bằng DTO ở ranh giới API.
- Collection mutable được thay bằng collection bất biến.
- Quan hệ object được thay bằng ID hoặc tham chiếu.

Nếu test so sánh toàn bộ object hoặc truy cập từng field nội bộ, nó có thể vỡ khi cấu trúc đổi. Hãy xác định thuộc tính nào thuộc hợp đồng với caller rồi kiểm tra những thuộc tính đó.

Ví dụ, thay vì so sánh cả object có nhiều field kỹ thuật:

```java
assertEquals(expectedInternalOrder, actualOrder);
```

có thể kiểm tra những dữ liệu có ý nghĩa:

```java
assertEquals("order-91", actualOrder.id());
assertEquals(OrderStatus.CONFIRMED, actualOrder.status());
assertEquals(125_000L, actualOrder.totalVnd());
```

Nếu toàn bộ cấu trúc object là hợp đồng công khai, so sánh sâu có thể phù hợp. Nhưng nếu object chứa metadata, cache, audit field hoặc trạng thái kỹ thuật không liên quan, hãy giới hạn assertion để test không phụ thuộc những phần có thể thay đổi.

## 9. Dùng test ở đúng tầng để giảm độ nhạy với refactor

Không phải mọi test đều cần kiểm tra cùng một mức chi tiết. Phân chia tầng rõ ràng giúp mỗi test có phạm vi ổn định:

| Tầng test | Nên bảo vệ điều gì? | Tránh làm gì? |
|---|---|---|
| Unit test | Quy tắc miền, tính toán, chuyển trạng thái của thành phần nhỏ | Mock mọi helper nội bộ hoặc kiểm tra private method. |
| Integration test | Tương tác thật giữa repository, transaction, message broker hoặc adapter | Khẳng định chi tiết của mọi lời gọi nội bộ bên trong từng adapter. |
| Contract test | Định dạng, giao thức và hành vi mà hai hệ thống đã thống nhất | Khóa chặt cấu trúc code của provider hoặc consumer. |
| End-to-end test | Luồng quan trọng từ góc nhìn người dùng hoặc hệ thống gọi | Kiểm tra mọi biến thể nhỏ đã được unit test bao phủ. |

Một unit test nên chạy nhanh và cô lập các phụ thuộc bên ngoài. Một integration test xác nhận các adapter thực sự kết nối đúng. Một end-to-end test bảo vệ luồng quan trọng. Khi đặt test ở đúng tầng, refactor bên trong một thành phần ít gây ảnh hưởng đến test ở tầng khác.

Không nên đẩy tất cả test lên end-to-end chỉ để tránh test unit bị vỡ. Test tầng cao thường chậm và khó chẩn đoán hơn. Hãy sửa nguyên nhân phụ thuộc cấu trúc ở tầng unit, đồng thời giữ một số test tích hợp hoặc end-to-end để xác nhận ranh giới thật.

## 10. Quy trình sửa test sau một refactor

Khi test vỡ sau thay đổi cấu trúc, có thể áp dụng quy trình sau:

1. **Xác định phạm vi refactor:** ghi rõ cấu trúc nào được đổi và hành vi nào dự kiến giữ nguyên.
2. **Chạy test thất bại riêng:** đọc assertion, stack trace và báo cáo mock để biết test đang kiểm tra điều gì.
3. **Kiểm tra hành vi qua API:** dùng cùng đầu vào và quan sát kết quả công khai.
4. **So với hợp đồng:** xác định hành vi có đổi ngoài dự kiến hay test chỉ phụ thuộc cấu trúc cũ.
5. **Giữ test nếu nó phát hiện hồi quy:** sửa mã sản phẩm và không làm yếu assertion.
6. **Viết lại test nếu nó phụ thuộc triển khai:** thay kiểm tra helper, field hoặc thứ tự nội bộ bằng kết quả hoặc tác động có ý nghĩa.
7. **Giữ kiểm tra tương tác có chủ đích:** nếu giao dịch, thông báo hoặc thứ tự giữa hai hệ thống ngoài thuộc hợp đồng, vẫn xác nhận chúng.
8. **Chạy lại nhóm test phù hợp:** đảm bảo test mới ổn định và các hành vi cũ không bị ảnh hưởng.

Trong một refactor lớn, hãy làm theo từng bước nhỏ. Sau mỗi thay đổi, chạy bộ test gần nhất để phát hiện thời điểm hành vi thay đổi. Nếu sửa đồng thời cả sản phẩm lẫn test, hãy chắc rằng test mới vẫn kiểm tra yêu cầu cũ, không chỉ phản ánh cách triển khai vừa viết.

## 11. Ví dụ: từ kiểm tra thứ tự nội bộ sang hợp đồng

Giả sử test cũ dùng Mockito `InOrder` để yêu cầu `OrderService` gọi `loadCart`, `calculateTotal`, `saveOrder` theo đúng trình tự. Refactor có thể thay `calculateTotal` bằng một đối tượng `PricingPolicy` hoặc dùng một truy vấn tổng hợp. Thứ tự helper không còn giống cũ nhưng đơn hàng vẫn được tạo đúng.

Hãy viết lại test theo điều caller cần nhận:

```java
@Test
void placesOrderWithExpectedTotal() {
    InMemoryOrderRepository orders = new InMemoryOrderRepository();
    CartReader carts = id -> new Cart(id, "customer-8", 125_000L);
    PaymentGateway payments = (customerId, amount, key) ->
        new PaymentReceipt("payment-91");
    OrderService service = new OrderService(carts, orders, payments);

    OrderReceipt receipt = service.placeOrder(
        new PlaceOrderRequest("cart-17", "customer-8", "request-42")
    );

    assertEquals("payment-91", receipt.paymentReference());
    assertEquals(125_000L, receipt.totalVnd());
    assertEquals(OrderStatus.CONFIRMED, orders.findById(receipt.orderId()).status());
}
```

Ví dụ dùng fake repository để kiểm tra kết quả đã lưu và stub cho cổng thanh toán. Nếu hợp đồng yêu cầu cổng thanh toán chỉ được gọi một lần, có thể bổ sung một kiểm tra tương tác riêng cho `PaymentGateway`. Không cần xác minh thứ tự các helper bên trong `OrderService`.

## 12. Tránh đi quá xa theo hướng ngược lại

Giảm phụ thuộc vào triển khai không có nghĩa là test chỉ cần kiểm tra một kết quả chung chung. Nếu test chỉ xác nhận `receipt != null`, nó có thể bỏ sót sai mã đơn, sai tổng tiền hoặc sai trạng thái. Test cần đủ cụ thể để phát hiện mọi sai lệch có ý nghĩa với hợp đồng.

Hãy giữ những assertion cần thiết:

- Giá trị đầu ra quan trọng.
- Các trạng thái miền được công bố.
- Bất biến như tổng tiền bằng tổng dòng hàng trừ chiết khấu.
- Lỗi thuộc hợp đồng và cách caller phân biệt chúng.
- Tác động phụ bên ngoài cần xảy ra đúng số lần.
- Thứ tự tương tác nếu thứ tự đó ảnh hưởng đến hệ thống khác.

Đồng thời, bỏ các assertion chỉ phản ánh cách code được tổ chức:

- Helper cụ thể được gọi.
- Số lần một hàm tính toán nội bộ chạy.
- Một object trung gian có đúng lớp cụ thể nào.
- Một field private có giá trị tạm thời ra sao.
- Thứ tự gọi getter hoặc mapper không ảnh hưởng kết quả.

Một test tốt không phải test ít assertion nhất; đó là test có những assertion cần thiết để bảo vệ hành vi mà caller dựa vào.

## 13. Checklist khi test vỡ sau refactor

Trước khi sửa test, hãy kiểm tra:

- [ ] Refactor được dự định giữ nguyên hành vi nào?
- [ ] Assertion thất bại đang kiểm tra kết quả công khai hay chi tiết nội bộ?
- [ ] Cùng đầu vào, API công khai còn trả kết quả đúng theo yêu cầu không?
- [ ] Tác động bên ngoài như lưu dữ liệu, thanh toán hoặc phát sự kiện có còn đúng không?
- [ ] Thứ tự hoặc số lần gọi mock có phải một phần của hợp đồng không?
- [ ] Có thể thay mock sâu bằng value object, stub hoặc fake đơn giản không?
- [ ] Test có thể kiểm tra một vài thuộc tính có ý nghĩa thay vì toàn bộ cấu trúc nội bộ không?
- [ ] Test mới vẫn đủ nhạy để phát hiện hồi quy thật không?
- [ ] Các test ở tầng unit, integration và end-to-end được đặt đúng trách nhiệm chưa?

Trong TDD, test là hàng rào bảo vệ hành vi qua nhiều lần thay đổi. Khi test vỡ do bám vào cấu trúc triển khai, hãy xác định trước hành vi có thực sự sai hay không. Giữ những kiểm tra bảo vệ hợp đồng, viết lại những kiểm tra chỉ phụ thuộc helper và trạng thái private, đồng thời duy trì các tương tác bên ngoài có ý nghĩa. Cách làm này giúp bộ test ổn định hơn và cho phép refactor cấu trúc mà không làm mất khả năng phát hiện lỗi thực tế.
