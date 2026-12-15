# Lạm dụng mock và kiểm tra các tương tác không thuộc hợp đồng

Mock giúp cô lập một thành phần khỏi phụ thuộc, tạo phản hồi xác định và quan sát một số lời gọi. Tuy nhiên, nếu mock mọi đối tượng hoặc xác minh mọi lời gọi nội bộ, test có thể trở nên mong manh: một thay đổi refactor không làm đổi hành vi vẫn khiến nhiều test thất bại. Khi đó, nhóm phải sửa test theo cấu trúc mã thay vì dùng test để bảo vệ điều sản phẩm cam kết.

Trong Test-Driven Development (TDD), test nên mô tả hành vi có ý nghĩa với người gọi hoặc với hệ thống cộng tác. Tương tác chỉ cần được xác minh khi nó là một phần của hợp đồng: chẳng hạn, cổng thanh toán phải nhận đúng số tiền, một thông báo phải được phát sau khi đơn được xác nhận, hoặc một thao tác không được thực hiện hai lần. Các lời gọi trợ giúp nội bộ, getter, mapper hoặc thứ tự gọi tình cờ thường không thuộc hợp đồng đó.

Bài học này giúp nhận diện việc lạm dụng mock, phân biệt kiểm tra trạng thái với kiểm tra hành vi, chọn test double phù hợp và viết test JUnit 5/Mockito tập trung vào hợp đồng. Mục tiêu là giữ test đủ nhạy với lỗi nghiệp vụ nhưng vẫn cho phép thay đổi cách triển khai.

## 1. Test cần bảo vệ hợp đồng nào?

Một test đáng tin bắt đầu từ câu hỏi: người gọi có thể quan sát và dựa vào điều gì?

Hợp đồng có thể gồm:

- Kết quả trả về, ví dụ tổng tiền, trạng thái hoặc danh sách dữ liệu.
- Trạng thái được lưu, ví dụ đơn chuyển sang CONFIRMED.
- Tác động bên ngoài, ví dụ yêu cầu thanh toán hoặc sự kiện được phát.
- Điều kiện từ chối, ví dụ đơn không hợp lệ không được thu tiền.
- Ràng buộc về số lần thực hiện, ví dụ một yêu cầu thanh toán chỉ được gửi một lần.
- Thứ tự bắt buộc giữa các tác động, nếu thứ tự đó có ý nghĩa nghiệp vụ hoặc giao thức.

Hợp đồng thường không bao gồm:

- Phương thức private nào được gọi.
- Một helper được gọi bao nhiêu lần nếu số lần không ảnh hưởng kết quả.
- Một getter hoặc mapper được gọi theo thứ tự nào.
- Đối tượng trung gian nào được tạo.
- Một lớp dùng composition hay kế thừa.
- Cách nội bộ chia một thao tác thành nhiều lời gọi nhỏ.

Ví dụ, yêu cầu “đơn hợp lệ được xác nhận và tổng tiền được tính đúng” không tự động có nghĩa test phải xác minh lần lượt cart.getItems(), item.getPrice(), mapper.toEntity() và repository.save(). Những lời gọi này là chi tiết của implementation. Test nên kiểm tra trạng thái đơn hoặc kết quả được công bố.

Ngược lại, nếu yêu cầu quy định “không được gửi yêu cầu thu tiền khi tồn kho không đủ”, việc xác minh cổng thanh toán không bị gọi là một phần của hợp đồng vì nó bảo vệ một tác động bên ngoài quan trọng.

## 2. Phân biệt kiểm tra trạng thái và kiểm tra tương tác

Có hai cách phổ biến để xác minh hành vi:

**Kiểm tra trạng thái (state verification)** quan sát kết quả hoặc trạng thái sau thao tác. Ví dụ: đơn có trạng thái CONFIRMED, tồn kho còn 3 sản phẩm hoặc tổng tiền bằng 23.500 đồng.

**Kiểm tra tương tác (behavior verification)** quan sát việc một đối tượng cộng tác được gọi như thế nào. Ví dụ: cổng thanh toán nhận một yêu cầu với số tiền 23.500 đồng, hoặc publisher phát sự kiện OrderConfirmed.

| Câu hỏi | Cách kiểm tra thường phù hợp |
|---|---|
| Tổng tiền sau giảm giá là bao nhiêu? | State verification |
| Đơn đã chuyển sang trạng thái xác nhận chưa? | State verification |
| Một yêu cầu thanh toán có được gửi đúng số tiền không? | Behavior verification |
| Đơn không hợp lệ có tránh được tác động thu tiền không? | Behavior verification |
| Một mapper nội bộ có được gọi đúng một lần không? | Chỉ kiểm tra nếu số lần là hợp đồng quan sát được |
| Repository có lưu đúng trạng thái cuối không? | State verification, thường qua repository thật hoặc fake |

Hãy ưu tiên state verification khi kết quả có thể quan sát trực tiếp và ổn định. Dùng behavior verification khi tác động hoặc giao tiếp là điều cần bảo vệ và không thể suy ra đáng tin cậy từ trạng thái cuối.

Hai cách không loại trừ nhau. Một test có thể kiểm tra trạng thái đơn và đồng thời xác minh một yêu cầu thanh toán được gửi đúng một lần. Mỗi assertion cần trả lời một phần rõ ràng của hợp đồng.

## 3. Dấu hiệu của việc lạm dụng mock

Một test có thể đang mock quá mức khi:

- Hầu hết mọi dependency đều được thay bằng mock, kể cả value object, collection hoặc lớp nghiệp vụ đơn giản.
- Phần Arrange dài hơn phần Act và Assert nhiều lần vì phải cấu hình hàng loạt lời gọi.
- Test xác minh getter, setter hoặc helper mà caller không quan sát được.
- Test kiểm tra thứ tự gọi nội bộ dù thứ tự đó không có ý nghĩa nghiệp vụ.
- Refactor đổi tên hoặc tách phương thức làm test thất bại dù kết quả không đổi.
- Test dùng verifyNoMoreInteractions trên nhiều mock và liên tục thất bại khi implementation thêm một lời gọi vô hại.
- Một test cần mock sâu nhiều tầng đối tượng chỉ để dựng dữ liệu.
- Test xanh dù implementation thật của cộng tác viên có thể sai vì tất cả cộng tác viên đều bị thay thế.

Mock quá mức tạo ra hai vấn đề. Thứ nhất, test khóa chặt vào cấu trúc hiện tại. Thứ hai, test tự dựng lại hành vi của cộng tác viên bằng cấu hình mock, nên có thể không kiểm tra cách các thành phần thật phối hợp.

Không phải cứ có nhiều mock là test sai. Một thành phần có thể thật sự có nhiều ranh giới bên ngoài. Điều cần đánh giá là từng mock có đại diện cho một phụ thuộc cần kiểm soát hay chỉ tồn tại để phục vụ cách triển khai hiện tại.

## 4. Ví dụ test mong manh vì xác minh chi tiết nội bộ

Giả sử CheckoutService tính tổng đơn, lưu đơn và gọi một cổng thanh toán. Một test quá phụ thuộc vào cách triển khai có thể trông như sau:

~~~java
@Test
void checkoutUsesEveryInternalCollaboratorInExpectedOrder() {
    when(cart.getItems()).thenReturn(List.of(item));
    when(item.getQuantity()).thenReturn(2);
    when(item.getUnitPrice()).thenReturn(10_000L);
    when(discountPolicy.discountFor(20_000L)).thenReturn(1_000L);
    when(orderMapper.toEntity(cart, 19_000L)).thenReturn(order);
    when(orderRepository.save(order)).thenReturn(order);

    service.checkout(cart);

    InOrder orderOfCalls = inOrder(
        cart, item, discountPolicy, orderMapper, orderRepository
    );
    orderOfCalls.verify(cart).getItems();
    orderOfCalls.verify(item).getQuantity();
    orderOfCalls.verify(item).getUnitPrice();
    orderOfCalls.verify(discountPolicy).discountFor(20_000L);
    orderOfCalls.verify(orderMapper).toEntity(cart, 19_000L);
    orderOfCalls.verify(orderRepository).save(order);
}
~~~

Đoạn mã minh họa này có thể thất bại nếu nhóm:

- Tính subtotal bằng một hàm tổng hợp trên Cart thay vì gọi getter từng item.
- Đưa phép tính giảm giá vào một policy khác.
- Tạo Order trực tiếp thay vì dùng mapper.
- Lưu đơn trước khi thực hiện một phép tính thuần không có tác động phụ.
- Đổi cách tổ chức dữ liệu nhưng vẫn tạo cùng kết quả.

Nếu hợp đồng chỉ yêu cầu đơn được lưu với tổng 19.000 đồng, các assertion về từng getter và thứ tự mapper không giúp bảo vệ hợp đồng. Chúng chỉ mô tả đường đi hiện tại của code.

Một test tốt hơn có thể dùng các đối tượng miền thật và fake repository để quan sát trạng thái đã lưu:

~~~java
final class InMemoryOrderRepository implements OrderRepository {
    private final List<Order> saved = new ArrayList<>();

    @Override
    public Order save(Order order) {
        saved.add(order);
        return order;
    }

    List<Order> savedOrders() {
        return List.copyOf(saved);
    }
}

@Test
void storesOrderWithDiscountedTotal() {
    InMemoryOrderRepository repository = new InMemoryOrderRepository();
    CheckoutService service = new CheckoutService(
        repository,
        new PercentageDiscountPolicy(5)
    );
    Cart cart = Cart.of(new LineItem("P-1", 2, 10_000L));

    service.checkout(cart);

    assertEquals(1, repository.savedOrders().size());
    assertEquals(19_000L, repository.savedOrders().get(0).totalInCents());
}
~~~

Ví dụ giả định các kiểu miền và constructor tương ứng đã tồn tại. Fake repository lưu trạng thái thật trong bộ nhớ; test kiểm tra số đơn được lưu và tổng tiền. Nó không cần biết service gọi getter hay mapper theo thứ tự nào.

## 5. Khi nào tương tác thật sự thuộc hợp đồng?

Một tương tác nên được xác minh khi nó có ý nghĩa độc lập với implementation và người dùng, hệ thống khác hoặc vận hành có thể quan sát được.

Các trường hợp thường cần xác minh:

**Tác động có chi phí hoặc không thể hoàn tác.** Ví dụ gửi tiền, phát hành hóa đơn, gửi thông báo hoặc phát lệnh điều khiển thiết bị.

**Không được phép xảy ra trong một điều kiện cụ thể.** Ví dụ giỏ hàng không hợp lệ thì cổng thanh toán không được gọi.

**Số lần thực hiện có ý nghĩa.** Ví dụ không được thu tiền hai lần cho cùng một lần xác nhận.

**Dữ liệu gửi ra là một phần của hợp đồng.** Ví dụ số tiền, mã giao dịch, mã tương quan hoặc loại sự kiện phải đúng.

**Thứ tự là bắt buộc.** Ví dụ phải xác nhận quyền trước khi thực hiện thao tác nhạy cảm, hoặc phải lưu trạng thái trước khi phát sự kiện theo hợp đồng nhất quán đã chọn.

Các trường hợp thường không cần verify:

- Một getter được gọi để đọc dữ liệu.
- Một helper được gọi đúng một lần.
- Một phương thức mapper được gọi trước hoặc sau một phương thức thuần.
- Một đối tượng nội bộ được tạo bằng factory nào.
- Một cache được đọc bao nhiêu lần nếu kết quả và hiệu năng không nằm trong hợp đồng của test.

Nếu chưa rõ tương tác có thuộc hợp đồng hay không, hãy viết lại yêu cầu thành câu có chủ thể và tác động: “Khi X xảy ra, hệ thống phải/không được gửi Y”. Nếu không thể nêu lý do nghiệp vụ hoặc giao tiếp cho assertion, có thể đó là chi tiết triển khai.

## 6. Ví dụ mock hợp lý: xác minh yêu cầu thanh toán

Giả sử khi checkout thành công, ứng dụng phải gửi đúng số tiền đến PaymentGateway và chỉ gửi một lần. Đây là tác động bên ngoài có thể tạo giao dịch thực, nên xác minh tương tác là hợp lý.

Port:

~~~java
public interface PaymentGateway {
    PaymentResult charge(PaymentRequest request);
}

public record PaymentRequest(String orderId, long amountInCents) {}

public record PaymentResult(String transactionId) {}
~~~

Test dùng Mockito:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class PaymentCheckoutTest {
    @Mock
    private PaymentGateway gateway;

    @InjectMocks
    private PaymentCheckoutService service;

    @Test
    void chargesTheConfirmedOrderAmountExactlyOnce() {
        when(gateway.charge(any(PaymentRequest.class)))
            .thenReturn(new PaymentResult("txn-42"));

        service.payFor(orderWithIdAndTotal("order-7", 23_500L));

        ArgumentCaptor<PaymentRequest> request =
            ArgumentCaptor.forClass(PaymentRequest.class);
        verify(gateway, times(1)).charge(request.capture());

        assertEquals("order-7", request.getValue().orderId());
        assertEquals(23_500L, request.getValue().amountInCents());
    }
}
~~~

Test không xác minh các getter của Order, cách service tạo PaymentRequest hoặc thứ tự các helper. Nó kiểm tra ba điều thuộc hợp đồng: cổng được gọi một lần, đúng đơn hàng và đúng số tiền.

Một test bổ sung có thể bảo vệ điều kiện từ chối:

~~~java
@Test
void doesNotChargeWhenOrderIsNotPayable() {
    assertThrows(
        OrderNotPayableException.class,
        () -> service.payFor(cancelledOrder())
    );

    verifyNoInteractions(gateway);
}
~~~

Ở đây verifyNoInteractions có ý nghĩa vì bất kỳ lời gọi thanh toán nào cũng là tác động không được phép khi đơn đã hủy. Nếu mock còn được dùng cho một tương tác độc lập khác trong cùng test, hãy xác minh chính xác phương thức thanh toán không được gọi thay vì cấm mọi tương tác.

## 7. Tránh verify mọi tương tác sau một assertion quan trọng

Mockito cung cấp verifyNoMoreInteractions, nhưng không nên thêm nó theo thói quen vào mọi test.

Ví dụ:

~~~java
verify(gateway).charge(request);
verifyNoMoreInteractions(gateway);
~~~

Assertion thứ hai yêu cầu không có bất kỳ lời gọi nào khác trên mock. Nếu implementation bổ sung một truy vấn trạng thái hoặc ghi nhận metric không ảnh hưởng hợp đồng thanh toán, test có thể thất bại dù hành vi nghiệp vụ vẫn đúng.

Chỉ dùng verifyNoMoreInteractions khi hợp đồng thật sự yêu cầu mock không nhận thêm tương tác nào, chẳng hạn adapter chỉ được gửi đúng một lệnh đến một thiết bị trong một kịch bản an toàn cụ thể. Trong đa số test, xác minh lời gọi quan trọng là đủ.

Tương tự, verify(mock, times(1)) thường có thể viết ngắn thành verify(mock) vì Mockito mặc định xác minh đúng một lần. Dùng times(1) khi nó làm rõ yêu cầu số lần hoặc khi đang so sánh các số lần khác nhau.

Không nên xác minh mọi tương tác của tất cả mock trong test chỉ để bảo đảm “không có gì thừa”. Hãy tập trung vào các tác động mà hợp đồng yêu cầu hoặc cấm.

## 8. Không kiểm tra thứ tự gọi nếu thứ tự không có ý nghĩa

InOrder hữu ích khi thứ tự là một phần của hợp đồng. Ví dụ, một adapter phải xác thực token trước khi gửi lệnh nhạy cảm, hoặc hệ thống phải ghi nhận một sự kiện trước khi phát nó ra một ranh giới ngoài theo chính sách đã chọn.

Nhưng nếu thứ tự chỉ phản ánh cách viết code, xác minh nó sẽ làm test mong manh:

~~~java
InOrder order = inOrder(repository, mapper);
order.verify(mapper).toEntity(command);
order.verify(repository).save(any(Order.class));
~~~

Nếu hợp đồng chỉ yêu cầu lưu đúng đơn, test có thể xác minh đối tượng được lưu thay vì khóa vào thứ tự mapper rồi repository. Nếu mapper là phép biến đổi thuần, thay đổi vị trí gọi mapper không tạo ra khác biệt quan sát được.

Trước khi dùng InOrder, hãy trả lời:

- Thứ tự này có được yêu cầu nghiệp vụ hoặc giao thức quy định không?
- Đảo thứ tự có thể gây lỗi, tác động phụ hoặc rủi ro nào?
- Có thể xác minh kết quả cuối cùng thay vì trình tự nội bộ không?

Nếu không nêu được hậu quả của việc đảo thứ tự, không cần khóa test vào thứ tự đó.

## 9. Chọn đúng loại test double

Mock không phải lựa chọn mặc định cho mọi phụ thuộc. Chọn test double theo mục đích:

| Loại | Dùng khi | Ví dụ |
|---|---|---|
| Đối tượng thật | Rẻ, xác định và không có tác động phụ | Value object, policy thuần, collection |
| Dummy | Chỉ cần một tham số để đáp ứng chữ ký, test không sử dụng nó | Context không được đọc trong nhánh đang kiểm tra |
| Stub | Cần phản hồi định trước | Gateway trả về thanh toán được chấp thuận |
| Fake | Cần cài đặt đơn giản có trạng thái hoạt động | Repository trong bộ nhớ |
| Spy | Cần quan sát một đối tượng thật và giữ phần lớn hành vi thật | Theo dõi một collection hoặc adapter nhẹ |
| Mock | Cần xác minh một tương tác có ý nghĩa | Gateway nhận đúng yêu cầu thanh toán |

Một mock được cấu hình thenReturn thường đang được dùng như stub. Khi test dùng verify để kiểm tra lời gọi, nó đang dùng mock cho behavior verification. Vai trò của test double được xác định bởi mục tiêu test, không chỉ bởi tên lớp của thư viện.

### Vì sao value object thường nên là đối tượng thật?

Value object như Money, Address, DateRange hoặc OrderLine thường nhỏ, không gọi mạng và có quy tắc rõ. Mock chúng có thể bỏ qua chính logic mà test cần tin cậy.

Ví dụ, thay vì mock Money để trả về 10.000 khi gọi amount(), hãy tạo một Money thật và kiểm tra kết quả. Đối tượng thật làm test dễ đọc và phản ánh đúng phép tính hơn.

## 10. Dùng fake để giảm số mock và kiểm tra trạng thái

Nếu cần xác minh repository đã lưu dữ liệu gì, một fake trong bộ nhớ thường tự nhiên hơn mock với nhiều stub và captor:

~~~java
final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> orders = new HashMap<>();

    @Override
    public Order save(Order order) {
        orders.put(order.id(), order);
        return order;
    }

    @Override
    public Optional<Order> findById(String id) {
        return Optional.ofNullable(orders.get(id));
    }
}
~~~

Test có thể gọi service rồi đọc lại trạng thái:

~~~java
@Test
void savesOrderWithConfirmedStatus() {
    InMemoryOrderRepository repository = new InMemoryOrderRepository();
    OrderService service = new OrderService(repository);

    service.confirm(orderDraft("order-7"));

    Order saved = repository.findById("order-7").orElseThrow();
    assertEquals(OrderStatus.CONFIRMED, saved.status());
}
~~~

Fake giúp kiểm tra hành vi của service qua trạng thái. Tuy nhiên, fake không chứng minh câu SQL, transaction hoặc mapping của database thật hoạt động đúng. Những điều đó cần integration test riêng với hệ quản trị dữ liệu tương ứng.

## 11. Khi nhiều mock cho thấy thiết kế cần xem lại

Một test phải tạo sáu hoặc bảy mock để kiểm tra một thao tác đơn giản có thể cho thấy đối tượng đang kiểm tra có quá nhiều trách nhiệm hoặc ranh giới phụ thuộc chưa rõ.

Hãy xem xét:

- Lớp có điều phối quá nhiều quy tắc không?
- Có thể gom các thao tác liên quan vào một service hoặc port có ý nghĩa không?
- Các dependency có bị lộ ra chỉ để test một chi tiết nội bộ không?
- Có thể tạo các đối tượng miền thật thay cho mock không?
- Một thao tác có đang vừa tính toán, vừa lưu trữ, vừa gửi thông báo, vừa định dạng dữ liệu không?
- Có thể chia use case thành các bước có hợp đồng rõ ràng hơn không?

Không nên tạo interface cho mọi lớp chỉ để dễ mock. Abstraction nên phản ánh một ranh giới có ý nghĩa, chẳng hạn cổng thanh toán, kho dữ liệu hoặc đồng hồ hệ thống. Một lớp tính toán thuần thường có thể được tạo trực tiếp trong test.

Nếu mock quá nhiều là dấu hiệu của thiết kế phức tạp, hãy viết test hành vi trước rồi refactor cấu trúc để giảm phụ thuộc. Đừng thêm nhiều lớp wrapper chỉ để làm test pass.

## 12. TDD giúp giới hạn tương tác ngay từ đầu

Khi bắt đầu Red, hãy mô tả hành vi bằng một câu:

“Khi đơn đã được xác nhận, hệ thống gửi đúng một yêu cầu thu tiền với tổng tiền của đơn.”

Từ câu này, xác định:

- Kết quả hoặc trạng thái nào cần kiểm tra?
- Có tác động bên ngoài nào cần xác minh?
- Số lần và đối số nào thuộc hợp đồng?
- Những lời gọi nào chỉ là cách triển khai?

Sau đó thực hiện Red–Green–Refactor:

### Red — viết assertion cho hợp đồng

Viết test kiểm tra yêu cầu thanh toán đúng một lần với số tiền chính xác. Không thêm verify cho mọi getter hoặc helper.

### Green — triển khai tối thiểu

Tiêm PaymentGateway qua constructor, tạo PaymentRequest từ dữ liệu đơn và gọi cổng. Dùng stub để kiểm soát phản hồi.

### Refactor — giảm phụ thuộc không cần thiết

Nếu test cần nhiều mock cho những đối tượng thuần, thay chúng bằng đối tượng thật. Nếu verify kiểm tra thứ tự nội bộ, bỏ hoặc chuyển thành assertion trạng thái nếu thứ tự không thuộc hợp đồng. Giữ lại verify bảo vệ tác động thanh toán.

Sau refactor, test vẫn phải phát hiện được các lỗi có ý nghĩa: không gọi cổng, gọi hai lần, gửi sai số tiền hoặc gửi tiền cho đơn không được phép thanh toán.

## 13. Đánh giá một assertion tương tác

Trước khi thêm verify, hãy kiểm tra assertion qua các câu hỏi:

| Câu hỏi | Nếu câu trả lời là “không” |
|---|---|
| Tương tác có thể quan sát bởi người dùng, hệ thống ngoài hoặc vận hành không? | Có thể là chi tiết triển khai |
| Hợp đồng có quy định dữ liệu gửi đi không? | Có thể chỉ cần kiểm tra kết quả cuối |
| Số lần gọi có ảnh hưởng chi phí, trạng thái hoặc tính đúng đắn không? | Không cần khóa số lần |
| Thứ tự có hậu quả nếu thay đổi không? | Không cần dùng InOrder |
| Có thể kiểm tra trạng thái hoặc kết quả rõ hơn không? | Ưu tiên assertion trạng thái |
| Mock có đại diện cho một ranh giới thật không? | Cân nhắc đối tượng thật hoặc fake |

Một assertion tương tác tốt nên giải thích được lý do nghiệp vụ. Ví dụ: “xác minh charge được gọi một lần vì gửi hai lần có thể thu tiền khách hàng hai lần”. Lý do như “xác minh repository.save được gọi vì service hiện tại có gọi nó” chưa đủ nếu hợp đồng chỉ quan tâm trạng thái đã lưu.

## 14. Xử lý test thất bại sau refactor

Khi một test dùng mock thất bại sau refactor, hãy xác định loại thay đổi:

| Thay đổi | Cách đánh giá |
|---|---|
| Kết quả nghiệp vụ thay đổi ngoài ý muốn | Test đúng khi phát hiện regression; sửa mã |
| Tác động bên ngoài bị bỏ qua hoặc gửi sai | Giữ test tương tác và sửa mã |
| Số lần gọi thay đổi nhưng hợp đồng không đổi | Assertion có thể đang quá chặt; xem xét bỏ verify số lần |
| Thứ tự nội bộ thay đổi nhưng kết quả giống nhau | Xem xét bỏ InOrder |
| Getter hoặc mapper được thay bằng cách tính khác | Test nên kiểm tra kết quả thay vì lời gọi |
| Cấu trúc mock khó thiết lập sau khi tách lớp | Đánh giá lại ranh giới và dùng đối tượng thật/fake khi phù hợp |

Đừng xóa test chỉ vì nó gây phiền khi refactor. Hãy xác định test đang bảo vệ hợp đồng hay implementation. Nếu nó bảo vệ hợp đồng, sửa mã để đáp ứng. Nếu nó khóa vào chi tiết nội bộ, sửa test để phản ánh hành vi công khai.

## 15. Những sai lầm thường gặp

**Mock tất cả dependency theo thói quen.** Đối tượng thuần, value object và collection thường có thể dùng thật. Mock chúng làm test dài và bỏ qua hành vi thực.

**Verify mọi lời gọi.** Xác minh getter, helper và mapper không thuộc hợp đồng khiến test mong manh. Chỉ kiểm tra tương tác có ý nghĩa.

**Dùng verifyNoMoreInteractions trong mọi test.** Lệnh này khóa mock vào danh sách lời gọi hiện tại và có thể làm refactor vô hại gây lỗi test.

**Dùng InOrder mà không có yêu cầu về thứ tự.** Thứ tự gọi nội bộ có thể thay đổi mà không ảnh hưởng hành vi. Chỉ xác minh thứ tự khi nó có hậu quả thực.

**Mock đối tượng đang được kiểm tra.** Test có thể chỉ xác minh cấu hình mock thay vì logic thật. Giữ SUT là implementation thật.

**Dùng mock repository để kiểm tra mọi chi tiết lưu trữ.** Nếu mục tiêu là trạng thái sau thao tác, fake trong bộ nhớ hoặc repository thật trong integration test có thể phù hợp hơn.

**Bỏ qua tương tác quan trọng vì quá chú trọng state.** Một test chỉ kiểm tra đơn đã CONFIRMED có thể bỏ sót việc gateway bị gọi hai lần. Khi tác động bên ngoài là hợp đồng, cần xác minh nó.

**Tạo abstraction không có ý nghĩa chỉ để mock.** Interface nên đại diện cho ranh giới hoặc vai trò ổn định, không phải một bản sao của mọi lớp.

## 16. Quy trình thực hành

Khi viết hoặc refactor test có mock:

1. Viết hành vi cần bảo vệ bằng ngôn ngữ người gọi hoặc nghiệp vụ.
2. Liệt kê kết quả, trạng thái và tác động bên ngoài có thể quan sát.
3. Phân loại từng dependency: đối tượng thuần, trạng thái trong bộ nhớ, hệ thống ngoài hoặc tài nguyên khó kiểm soát.
4. Dùng đối tượng thật cho value object và logic thuần khi phù hợp.
5. Dùng stub để điều khiển phản hồi, fake để kiểm tra trạng thái và mock để xác minh tương tác thuộc hợp đồng.
6. Viết test với Arrange–Act–Assert và một hành động chính.
7. Chỉ verify dữ liệu, số lần hoặc thứ tự khi hợp đồng quy định.
8. Chạy test trước và sau refactor để xác nhận hành vi không đổi.
9. Khi test thất bại, phân loại regression thật với assertion khóa vào implementation.
10. Loại bỏ cấu hình mock và assertion không còn phục vụ hợp đồng.

## 17. Danh sách tự kiểm tra

- [ ] Mỗi test mô tả một hành vi có thể quan sát được.
- [ ] Tôi biết vì sao từng mock cần tồn tại.
- [ ] SUT là implementation thật, không phải mock của chính nó.
- [ ] Value object, collection và logic thuần được tạo thật khi phù hợp.
- [ ] Stub, fake, spy và mock được chọn theo mục đích rõ ràng.
- [ ] Assertion trạng thái được ưu tiên khi có thể kiểm tra kết quả trực tiếp.
- [ ] Tương tác bên ngoài quan trọng được xác minh với đối số phù hợp.
- [ ] Số lần gọi chỉ được kiểm tra khi có ý nghĩa với hợp đồng.
- [ ] Thứ tự gọi chỉ được xác minh khi đảo thứ tự có hậu quả.
- [ ] Không dùng verifyNoMoreInteractions như một quy tắc mặc định.
- [ ] Test không kiểm tra getter, helper hoặc mapper chỉ vì implementation hiện tại gọi chúng.
- [ ] Fake hoặc integration test được dùng khi cần kiểm tra trạng thái lưu trữ thực tế.
- [ ] Refactor nội bộ không làm test thất bại nếu hành vi công khai vẫn giữ nguyên.

Mock là công cụ hữu ích khi nó đại diện cho một ranh giới cần kiểm soát hoặc một tương tác cần bảo vệ. Lạm dụng mock và xác minh các lời gọi không thuộc hợp đồng sẽ khiến test mô tả implementation thay vì hành vi. Bắt đầu từ kết quả người gọi quan sát được, dùng đối tượng thật hoặc fake cho logic thuần, và chỉ xác minh tương tác có ý nghĩa sẽ giúp test bền vững hơn qua refactor mà vẫn phát hiện được lỗi quan trọng.
