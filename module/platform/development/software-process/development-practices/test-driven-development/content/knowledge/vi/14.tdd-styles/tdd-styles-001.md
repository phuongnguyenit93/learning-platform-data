# Phân biệt xác minh trạng thái với xác minh tương tác

Khi viết kiểm thử, cần quyết định điều gì chứng minh hành vi đã đúng: **trạng thái hoặc kết quả sau thao tác**, hay **tương tác mà đối tượng thực hiện với các thành phần cộng tác**. Hai cách tiếp cận này thường được gọi là xác minh trạng thái (state verification) và xác minh tương tác (interaction verification).

Xác minh trạng thái kiểm tra điều có thể quan sát sau khi hành vi hoàn tất, chẳng hạn trạng thái đơn hàng, số dư, giá trị trả về hoặc bản ghi đã lưu. Xác minh tương tác kiểm tra một lời gọi có ý nghĩa đã xảy ra, với đối số và số lần gọi phù hợp, chẳng hạn gửi yêu cầu thanh toán hoặc phát thông báo. Trong Test-Driven Development (TDD), hiểu rõ sự khác nhau giúp chọn assertion phù hợp, dùng test double có chủ đích và tránh làm kiểm thử phụ thuộc quá chặt vào chi tiết triển khai.

## 1. Xác minh trạng thái là gì?

Xác minh trạng thái tập trung vào kết quả có thể quan sát của đối tượng sau khi thực hiện hành vi. Kiểm thử chuẩn bị trạng thái ban đầu, gọi hành vi và so sánh trạng thái cuối với yêu cầu.

Ví dụ, khi xác nhận một đơn hàng, điều quan trọng có thể là trạng thái chuyển từ `DRAFT` sang `CONFIRMED` và tổng tiền không thay đổi. Kiểm thử không cần biết đối tượng gọi bao nhiêu phương thức nội bộ để thực hiện chuyển đổi.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class OrderStateTest {
    @Test
    void confirmingDraftOrderChangesItsState() {
        Order order = Order.draft("ORDER-42", 30_000L);

        order.confirm();

        assertEquals(OrderStatus.CONFIRMED, order.status());
        assertEquals(30_000L, order.total());
    }
}
```

Ví dụ giả định miền nghiệp vụ có factory `Order.draft`, phương thức `confirm`, `status` và `total`. Assertion kiểm tra hợp đồng quan sát được: đơn hàng đã được xác nhận và tổng tiền được giữ nguyên. Nếu nhóm thay đổi cách triển khai bên trong nhưng hai kết quả này vẫn đúng, kiểm thử tiếp tục đạt.

Các dạng trạng thái có thể xác minh gồm:

- Giá trị trả về của một hàm hoặc service.
- Trạng thái hiện tại của một entity hoặc aggregate.
- Giá trị thuộc tính sau khi cập nhật.
- Nội dung collection, số dư, tổng tiền hoặc kết quả tính toán.
- Dữ liệu đọc lại từ repository hoặc cơ sở dữ liệu trong một kiểm thử tích hợp.
- Ngoại lệ hoặc kết quả lỗi được trả về theo hợp đồng.

Xác minh trạng thái thường phù hợp với logic miền nghiệp vụ, phép tính và các đối tượng có trạng thái rõ ràng. Nó giúp kiểm thử diễn đạt điều người gọi quan tâm thay vì cách đối tượng thực hiện công việc.

## 2. Xác minh tương tác là gì?

Xác minh tương tác kiểm tra cách đối tượng đang thử nghiệm cộng tác với một thành phần khác. Kiểm thử có thể xác nhận:

- Một phương thức được gọi hoặc không được gọi.
- Lời gọi nhận đúng đối số.
- Lời gọi xảy ra đúng số lần.
- Các lời gọi diễn ra theo thứ tự nếu thứ tự đó là một phần của hợp đồng.
- Một thông điệp hoặc yêu cầu được gửi qua ranh giới cần kiểm tra.

Ví dụ, khi thanh toán đơn hàng, yêu cầu nghiệp vụ có thể quy định hệ thống gửi đúng mã đơn và số tiền đến cổng thanh toán. Ta có thể dùng mock để kiểm tra yêu cầu được gửi:

```java
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceInteractionTest {
    @Mock
    PaymentGateway paymentGateway;

    @Mock
    OrderRepository orderRepository;

    @Mock
    ReceiptSender receiptSender;

    @InjectMocks
    CheckoutService checkoutService;

    @Test
    void sendsTheCorrectPaymentRequest() {
        Order order = Order.confirmed("ORDER-42", 30_000L);

        checkoutService.checkout(order);

        verify(paymentGateway).charge("ORDER-42", 30_000L);
    }
}
```

Đây là ví dụ minh họa dùng Mockito với JUnit Jupiter. `@Mock` tạo mock cho các phụ thuộc, `@InjectMocks` tạo service và đưa các mock vào service, còn `verify` xác nhận lời gọi. Dự án cần dependency `mockito-junit-jupiter` trong test scope và phiên bản tương thích với Mockito đang dùng. Nếu không dùng annotation, có thể tạo mock bằng `Mockito.mock(...)` và khởi tạo service trực tiếp.

Kiểm thử này xác nhận `CheckoutService` đã gửi yêu cầu thanh toán với mã và số tiền đúng. Nó không chứng minh cổng thanh toán thật đã trừ tiền, vì mock chỉ ghi nhận lời gọi. Việc xác minh giao tiếp thật cần kiểm thử tích hợp với adapter hoặc môi trường sandbox phù hợp.

## 3. So sánh hai cách xác minh

| Khía cạnh | Xác minh trạng thái | Xác minh tương tác |
|---|---|---|
| Câu hỏi chính | Sau hành vi, kết quả hoặc trạng thái là gì? | Đối tượng đã cộng tác với ai và như thế nào? |
| Đối tượng quan sát | Giá trị trả về, entity, collection, dữ liệu lưu | Lời gọi, đối số, số lần và thứ tự gọi |
| Cách kiểm tra thường dùng | `assertEquals`, `assertTrue`, `assertThrows` và assertion khác | Mockito `verify`, `never`, `times`, `InOrder` |
| Test double thường gặp | Có thể dùng fake hoặc stub để tạo đầu vào | Thường dùng mock để ghi nhận lời gọi |
| Phù hợp với | Quy tắc miền, phép tính, chuyển trạng thái | Side effect, giao tiếp qua port, thông điệp và lệnh gửi ra ngoài |
| Rủi ro nếu dùng sai | Chỉ kiểm tra một phần kết quả, bỏ sót tác động bắt buộc | Khóa chặt kiểm thử vào chi tiết triển khai và gây brittle tests |

Hai cách này không loại trừ nhau. Một hành vi có thể cần cả trạng thái cuối đúng và một tương tác quan trọng đã xảy ra. Điều cần tránh là xác minh mọi lời gọi nội bộ khi hợp đồng chỉ quan tâm kết quả.

## 4. Khi nào nên ưu tiên xác minh trạng thái?

Hãy ưu tiên xác minh trạng thái khi kết quả của hành vi có thể được quan sát trực tiếp và nó thể hiện đầy đủ yêu cầu.

Các tình huống phù hợp:

- Một entity chuyển trạng thái theo quy tắc nghiệp vụ.
- Một hàm tính phí, thuế, chiết khấu hoặc tổng tiền.
- Một aggregate cập nhật các thuộc tính nhất quán.
- Một service trả về kết quả mà người gọi sử dụng.
- Một repository có thể được kiểm tra bằng cách đọc lại dữ liệu trong kiểm thử tích hợp.

Ví dụ, với quy tắc số dư không được âm, kiểm thử nên xác nhận số dư sau khi rút tiền và trạng thái tài khoản khi yêu cầu bị từ chối:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class AccountStateTest {
    @Test
    void rejectedWithdrawalLeavesBalanceUnchanged() {
        Account account = new Account("ACC-7", 5_000L);

        assertThrows(
            InsufficientFundsException.class,
            () -> account.withdraw(6_000L)
        );

        assertEquals(5_000L, account.balance());
    }
}
```

Kiểm thử xác nhận hậu điều kiện quan trọng: thao tác rút tiền không hợp lệ không làm thay đổi số dư. Không cần mock một phương thức nội bộ như `validateBalance` hoặc kiểm tra số lần getter được gọi.

## 5. Khi nào nên xác minh tương tác?

Xác minh tương tác hữu ích khi lời gọi qua một ranh giới là một phần của yêu cầu và không thể suy ra đầy đủ chỉ từ trạng thái cuối.

Ví dụ:

- Gửi yêu cầu đến cổng thanh toán với đúng số tiền và mã tham chiếu.
- Phát sự kiện sau khi đơn hàng được xác nhận.
- Không gửi email hoặc thông điệp khi nghiệp vụ bị từ chối.
- Gọi dịch vụ vận chuyển một lần với đúng địa chỉ và gói hàng.
- Ghi nhận một lệnh audit bắt buộc.
- Không thực hiện lệnh ghi khi bước xác thực thất bại.

Giả sử yêu cầu quy định: nếu thanh toán bị từ chối, đơn hàng giữ trạng thái `CONFIRMED`, không lưu trạng thái thanh toán và không gửi biên nhận. Kiểm thử có thể kết hợp state verification và interaction verification:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutFailureTest {
    @Mock
    PaymentGateway paymentGateway;

    @Mock
    OrderRepository orderRepository;

    @Mock
    ReceiptSender receiptSender;

    @InjectMocks
    CheckoutService checkoutService;

    @Test
    void rejectedPaymentDoesNotMarkOrderPaidOrSendReceipt() {
        Order order = Order.confirmed("ORDER-42", 30_000L);
        doThrow(new PaymentDeclinedException())
            .when(paymentGateway).charge("ORDER-42", 30_000L);

        assertThrows(
            PaymentDeclinedException.class,
            () -> checkoutService.checkout(order)
        );

        assertEquals(OrderStatus.CONFIRMED, order.status());
        verify(orderRepository, never()).save(order);
        verify(receiptSender, never()).send("ORDER-42");
    }
}
```

Phần assertion xác nhận trạng thái đơn hàng vẫn là `CONFIRMED`. Các lệnh `verify(..., never())` xác nhận hai side effect bị cấm đã không xảy ra. Hai loại kiểm tra bảo vệ hai khía cạnh khác nhau của cùng một yêu cầu.

Lưu ý: ví dụ giả định `CheckoutService.checkout` chỉ lưu và gửi biên nhận sau khi `PaymentGateway.charge` hoàn tất thành công. Tên phương thức và kiểu dữ liệu là minh họa; dự án cần điều chỉnh theo API thực tế.

## 6. Xác minh số lần gọi, đối số và thứ tự

Khi xác minh tương tác, chỉ kiểm tra những chi tiết thực sự quan trọng với hợp đồng.

### Số lần gọi

Mockito cung cấp các cách kiểm tra số lần gọi:

```java
verify(paymentGateway).charge("ORDER-42", 30_000L); // đúng một lần
verify(receiptSender, never()).send("ORDER-42");    // không lần nào
verify(auditLog, times(2)).record("PAYMENT_RETRY"); // đúng hai lần
```

`verify(mock).method(...)` mặc định xác nhận một lần gọi. Chỉ dùng `times(n)` khi số lần gọi được quy định hoặc có ý nghĩa nghiệp vụ, chẳng hạn retry tối đa hai lần.

### Đối số

Kiểm tra đối số chính xác khi giá trị truyền qua ranh giới là một phần của hợp đồng. Với đối số phức tạp, `ArgumentCaptor` có thể giúp kiểm tra nội dung:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

import org.mockito.ArgumentCaptor;

ArgumentCaptor<PaymentRequest> captor =
    ArgumentCaptor.forClass(PaymentRequest.class);

verify(paymentGateway).charge(captor.capture());

PaymentRequest request = captor.getValue();
assertEquals("ORDER-42", request.orderId());
assertEquals(30_000L, request.amount());
```

Captor phù hợp khi cần đọc nhiều thuộc tính của đối tượng được gửi. Nếu `PaymentRequest` có `equals` được định nghĩa theo toàn bộ hợp đồng, so sánh trực tiếp expected và actual có thể đơn giản hơn.

### Thứ tự gọi

Chỉ xác minh thứ tự khi thứ tự đó làm thay đổi ý nghĩa hoặc là yêu cầu bắt buộc. Ví dụ, hệ thống phải xác nhận thanh toán thành công trước khi phát sự kiện `OrderPaid`:

```java
import static org.mockito.Mockito.inOrder;

import org.mockito.InOrder;

InOrder order = inOrder(paymentGateway, eventPublisher);
order.verify(paymentGateway).charge("ORDER-42", 30_000L);
order.verify(eventPublisher).publish(new OrderPaid("ORDER-42"));
```

Nếu hợp đồng chỉ yêu cầu cả hai hành động đều xảy ra mà không quy định thứ tự, hãy xác minh từng lời gọi riêng. Thêm ràng buộc thứ tự không cần thiết sẽ khiến kiểm thử thất bại khi triển khai thay đổi một trình tự vẫn hợp lệ.

## 7. Tránh kiểm thử tương tác quá mức

Một kiểm thử có thể trở nên mong manh nếu xác minh từng lời gọi nội bộ thay vì kết quả có ý nghĩa. Ví dụ, nếu `CheckoutService` gọi `calculateTotal`, `formatOrderId`, `loadCustomerName` và `validateAddress`, việc xác minh chính xác từng lời gọi thường không bảo vệ hợp đồng của người dùng.

Các dấu hiệu overspecification:

- Kiểm thử xác minh getter hoặc helper nội bộ dù kết quả cuối đã thể hiện đầy đủ hành vi.
- Kiểm thử yêu cầu thứ tự lời gọi không được quy định.
- Kiểm thử dùng `verifyNoMoreInteractions` trên mọi mock, khiến một tương tác phụ không liên quan làm test thất bại.
- Thay đổi cách triển khai nhưng giữ nguyên hành vi lại buộc phải sửa nhiều kiểm thử.
- Mock các đối tượng miền có trạng thái thay vì dùng đối tượng thật đơn giản.

`verifyNoMoreInteractions` có thể hữu ích khi hợp đồng thực sự cấm mọi tương tác khác, nhưng không nên dùng mặc định cho mọi mock. Một kiểm thử tốt nên bảo vệ hành vi quan trọng và cho phép refactor nội bộ mà không cần cập nhật assertion vô ích.

## 8. Chọn test double phù hợp

State verification và interaction verification thường dùng test double theo cách khác nhau:

| Test double | Đặc điểm | Cách dùng thường gặp |
|---|---|---|
| Dummy | Đối tượng được truyền vào nhưng không được sử dụng trong tình huống kiểm thử | Điền tham số bắt buộc nhưng không liên quan đến hành vi. |
| Stub | Trả về dữ liệu hoặc kết quả cố định | Tạo phản hồi từ cổng thanh toán hoặc dịch vụ tồn kho. |
| Fake | Triển khai đơn giản có thể hoạt động | Repository trong bộ nhớ để kiểm tra trạng thái hoặc quy tắc. |
| Mock | Ghi nhận và cho phép xác minh tương tác | Xác nhận lệnh thanh toán, phát sự kiện hoặc không gửi thông báo. |
| Spy | Bọc hoặc theo dõi một đối tượng thật | Quan sát tương tác trong trường hợp cần thiết, nhưng có thể làm test phụ thuộc hơn. |

Không phải test double nào cũng là mock. Stub chủ yếu điều khiển đầu vào của tình huống; mock chủ yếu giúp xác minh hành vi cộng tác. Một đối tượng fake có thể cho phép kiểm tra trạng thái sau thao tác mà không cần xác minh lời gọi nội bộ.

Ưu tiên đối tượng thật cho logic miền nhỏ, value object và cấu trúc dữ liệu dễ tạo. Dùng fake khi cần một triển khai đơn giản của ranh giới dữ liệu. Dùng mock khi tương tác với phụ thuộc là một phần quan trọng của yêu cầu.

## 9. State verification và interaction verification trong các phong cách TDD

Hai phong cách thường được nhắc đến là:

- **Classical TDD (Detroit/Chicago style):** Thường ưu tiên đối tượng thật và kiểm tra trạng thái hoặc kết quả quan sát được. Test double được dùng có chọn lọc, thường để thay thế phụ thuộc bên ngoài.
- **Mockist TDD (London style):** Thường dùng mock để kiểm tra cách một đối tượng cộng tác với các đối tượng khác, phát triển thiết kế qua các ranh giới tương tác.

Đây là xu hướng thực hành, không phải hai quy tắc tuyệt đối. Một nhóm có thể dùng state verification cho entity và logic miền, nhưng dùng interaction verification ở ranh giới cổng thanh toán, message broker hoặc dịch vụ thông báo. Chọn cách xác minh theo hợp đồng và rủi ro, không theo nhãn phong cách.

## 10. Ma trận lựa chọn cách xác minh

| Tình huống | Cách xác minh ưu tiên | Lý do |
|---|---|---|
| Hàm tính tổng tiền | Trạng thái/kết quả | Giá trị trả về thể hiện trực tiếp quy tắc. |
| Entity chuyển từ `DRAFT` sang `CONFIRMED` | Trạng thái | Trạng thái mới là kết quả nghiệp vụ. |
| Service gửi yêu cầu thanh toán đúng số tiền | Tương tác | Lời gọi qua cổng thanh toán là hợp đồng cần xác minh. |
| Thanh toán thất bại phải giữ đơn hàng ở `CONFIRMED` và không gửi biên nhận | Kết hợp cả hai | Cần kiểm tra trạng thái và sự vắng mặt của side effect. |
| Repository lưu và đọc đúng dữ liệu với database thật | Trạng thái qua kiểm thử tích hợp | Cần xác minh dữ liệu thực sự được ghi và đọc. |
| Service gọi một helper nội bộ | Thường không cần xác minh tương tác | Đây thường là chi tiết triển khai. |
| Gửi sự kiện sau khi thanh toán, thứ tự được quy định | Tương tác và thứ tự | Trình tự là một phần của hợp đồng. |

## 11. Quy trình viết kiểm thử trong TDD

1. **Đọc yêu cầu:** Xác định kết quả quan sát được, trạng thái phải thay đổi và side effect bắt buộc hoặc bị cấm.
2. **Chọn ranh giới:** Xác định đối tượng nào cần kiểm tra trực tiếp và phụ thuộc nào nằm ngoài phạm vi.
3. **Chọn cách xác minh:** Dùng state verification nếu trạng thái thể hiện đầy đủ yêu cầu; dùng interaction verification nếu lời gọi cộng tác là hợp đồng; kết hợp khi cần.
4. **Viết kiểm thử nhỏ:** Chuẩn bị dữ liệu riêng, gọi một hành vi và chỉ thêm assertion cần thiết.
5. **Quan sát Red:** Xác nhận kiểm thử thất bại vì hành vi còn thiếu, không phải vì cấu hình hoặc fixture sai.
6. **Triển khai Green:** Viết mã vừa đủ để thỏa hợp đồng.
7. **Refactor:** Cải thiện thiết kế và giữ kiểm thử tập trung vào hành vi có ý nghĩa.
8. **Bổ sung kiểm thử tích hợp:** Khi cần xác nhận adapter hoặc dịch vụ thật, dùng môi trường tích hợp phù hợp; mock không chứng minh tích hợp thật hoạt động.

## 12. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ kiểm tra lời gọi mock | Lời gọi có thể đúng nhưng trạng thái cuối sai | Bổ sung assertion trạng thái khi trạng thái thuộc hợp đồng. |
| Chỉ kiểm tra trạng thái | Bỏ sót side effect bắt buộc hoặc bị cấm | Xác minh tương tác ở ranh giới có ý nghĩa. |
| Mock mọi đối tượng | Test khó đọc và gắn chặt với cấu trúc nội bộ | Dùng đối tượng thật cho logic miền; mock phụ thuộc bên ngoài khi cần. |
| Xác minh mọi lời gọi | Refactor vô hại cũng làm test thất bại | Chỉ xác minh tương tác có ý nghĩa nghiệp vụ hoặc kiến trúc. |
| Xác minh thứ tự tùy tiện | Kiểm thử hạn chế cách triển khai hợp lệ | Chỉ dùng `InOrder` khi thứ tự là một phần của hợp đồng. |
| Nghĩ mock chứng minh dịch vụ thật hoạt động | Bỏ sót lỗi mạng, serialization, cấu hình hoặc hợp đồng | Bổ sung kiểm thử tích hợp hoặc contract test. |
| Dùng `verifyNoMoreInteractions` mặc định | Kiểm thử quá nhạy với tương tác phụ | Chỉ dùng khi thật sự cần bảo đảm không có tương tác nào khác. |

## 13. Bài tập thực hành

Một `OrderService` xác nhận đơn hàng, lưu đơn và phát sự kiện `OrderConfirmed`. Yêu cầu quy định:

- Đơn hàng rỗng không được xác nhận.
- Đơn hàng hợp lệ chuyển sang `CONFIRMED`.
- Đơn hàng đã xác nhận được lưu một lần.
- Sự kiện được phát đúng một lần sau khi lưu thành công.
- Nếu lưu thất bại, không phát sự kiện và trạng thái đơn hàng phải được xử lý theo chính sách đã thống nhất.

Hãy thực hiện:

1. Viết kiểm thử state verification cho việc xác nhận đơn hàng rỗng và đơn hàng hợp lệ.
2. Dùng mock cho repository và event publisher để xác minh lời gọi lưu và phát sự kiện.
3. Viết kiểm thử cho trường hợp repository ném lỗi; xác nhận sự kiện không được phát.
4. Chỉ xác minh thứ tự lưu rồi phát sự kiện nếu thứ tự này thuộc hợp đồng.
5. Thử thay đổi cấu trúc nội bộ nhưng giữ nguyên hành vi. Quan sát kiểm thử nào vẫn ổn định và kiểm thử nào đang phụ thuộc quá mức vào triển khai.
6. Đề xuất một kiểm thử tích hợp để xác minh sự kiện thật được publish hoặc được ghi vào broker thử nghiệm.

Sau khi hoàn thành, hãy ghi rõ assertion nào kiểm tra trạng thái, assertion nào kiểm tra tương tác và vì sao mỗi assertion cần thiết để bảo vệ yêu cầu.

## Kết luận

Xác minh trạng thái trả lời câu hỏi “sau hành vi, điều gì đúng?”, còn xác minh tương tác trả lời “đối tượng đã cộng tác như thế nào?”. Dùng state verification cho kết quả và quy tắc miền; dùng interaction verification cho side effect và hợp đồng tại ranh giới; kết hợp khi yêu cầu đòi hỏi cả hai. Trong TDD, chọn đúng cách xác minh giúp kiểm thử vừa bảo vệ hành vi quan trọng vừa đủ linh hoạt để refactor mà không bị ràng buộc vào chi tiết triển khai.
