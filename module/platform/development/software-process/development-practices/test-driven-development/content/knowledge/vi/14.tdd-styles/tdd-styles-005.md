# Cách tiếp cận từ ngoài vào trong từ một hành vi người dùng

Trong Test-Driven Development (TDD), ta có thể bắt đầu thiết kế từ một quy tắc nhỏ của miền nghiệp vụ hoặc từ một hành vi hoàn chỉnh mà người dùng muốn thực hiện. Cách tiếp cận **từ ngoài vào trong (Outside-in TDD)** bắt đầu ở ranh giới gần người dùng nhất, mô tả kết quả mà họ mong đợi, rồi lần lượt đi sâu vào các thành phần cần thiết để tạo ra kết quả đó.

Thay vì quyết định trước toàn bộ lớp, interface và phương thức, nhóm viết một kiểm thử ở cấp hành vi người dùng hoặc ứng dụng. Khi triển khai hành vi đó, các cộng tác viên và ranh giới bên trong dần được phát hiện. Ta viết kiểm thử nhỏ hơn cho từng quy tắc hoặc thành phần được phát hiện, dùng test double để điều khiển phụ thuộc bên ngoài khi cần, rồi triển khai từng phần. Kiểm thử ở lớp ngoài tiếp tục giữ vai trò xác nhận rằng toàn bộ lát cắt vẫn đáp ứng nhu cầu ban đầu.

Outside-in là một phong cách tổ chức TDD, thường gắn với cách tiếp cận mockist hoặc London School khi dùng mock để dẫn dắt thiết kế cộng tác giữa các đối tượng. Tuy nhiên, điểm cốt lõi không phải là mock mọi thứ. Điểm cốt lõi là bắt đầu từ một hành vi có giá trị với người dùng, khám phá thiết kế từ ranh giới vào trong và giữ các kiểm thử ở những mức phù hợp.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích cách Outside-in TDD bắt đầu từ một hành vi người dùng và đi sâu qua các lớp của ứng dụng.
- Chọn một lát cắt chức năng nhỏ, có kết quả quan sát được ở ranh giới ngoài.
- Viết kiểm thử chấp nhận hoặc kiểm thử ứng dụng trước khi quyết định cấu trúc bên trong.
- Dùng mock, stub hoặc fake để khám phá và kiểm soát các cộng tác viên được phát hiện trong quá trình triển khai.
- Phân rã một kiểm thử ngoài thành các kiểm thử nhỏ cho quy tắc nghiệp vụ và thành phần bên trong.
- Giữ liên kết giữa kiểm thử ở cấp người dùng, kiểm thử đơn vị và kiểm thử tích hợp.
- Nhận biết khi nào Outside-in hữu ích và khi nào nó tạo ra quá nhiều mock hoặc kiểm thử giòn.

## 1. Outside-in TDD bắt đầu từ đâu?

Outside-in bắt đầu bằng câu hỏi: **Người dùng muốn hoàn thành việc gì và họ nhận biết thành công bằng cách nào?** Câu trả lời có thể là một câu chuyện người dùng, một luồng nghiệp vụ, một yêu cầu API hoặc một tiêu chí chấp nhận.

Ví dụ:

> Là khách hàng, tôi muốn đặt hàng từ giỏ hàng hợp lệ và nhận xác nhận đơn hàng sau khi thanh toán được chấp nhận.

Đây là hành vi ở cấp người dùng. Nó chưa nói ứng dụng phải có `CheckoutController`, `CheckoutService`, `PaymentGateway` hay `OrderRepository`. Những thành phần đó sẽ được phát hiện khi nhóm tìm cách thực hiện hành vi.

Một hành vi ngoài đủ rõ thường xác định được:

- Tác nhân và thao tác bắt đầu.
- Điều kiện ban đầu, chẳng hạn giỏ hàng có sản phẩm hợp lệ.
- Kết quả mà người dùng nhìn thấy, chẳng hạn thông tin xác nhận đơn hàng.
- Tác động nghiệp vụ quan trọng, chẳng hạn khoản thanh toán được chấp nhận và đơn được lưu ở trạng thái phù hợp.
- Những trường hợp cần phản hồi khác, chẳng hạn thanh toán bị từ chối.

### Bắt đầu ở ranh giới phù hợp

“Ngoài” không nhất thiết có nghĩa là phải điều khiển trình duyệt thật hoặc chạy toàn bộ hệ thống qua giao diện đồ họa. Ranh giới ngoài có thể là:

- Một hành động giao diện người dùng.
- Một endpoint HTTP mà ứng dụng công khai.
- Một lệnh CLI hoặc thông điệp đầu vào.
- Một API ứng dụng mà bên gọi sử dụng.
- Một luồng nghiệp vụ xuyên qua nhiều thành phần.

Hãy chọn ranh giới cho phép diễn đạt hành vi mà người dùng quan tâm, đồng thời giữ thời gian chạy và thiết lập ở mức hợp lý. Một kiểm thử chấp nhận có thể gọi adapter HTTP trong bộ nhớ với các phụ thuộc hạ tầng giả; không nhất thiết phải khởi chạy trình duyệt hoặc kết nối hệ thống thanh toán thật.

## 2. Luồng từ ngoài vào trong

Một vòng Outside-in thường đi qua các lớp sau:

1. **Hành vi người dùng:** mô tả mục tiêu và kết quả quan sát được.
2. **Kiểm thử ngoài:** tạo một ví dụ đi qua ranh giới ứng dụng và xác nhận kết quả tổng thể.
3. **Adapter ngoài:** triển khai phần nhận đầu vào và chuyển nó thành yêu cầu ứng dụng.
4. **Ca sử dụng hoặc dịch vụ ứng dụng:** điều phối quy tắc và các cộng tác viên cần thiết.
5. **Quy tắc miền:** xác thực, tính toán và chuyển trạng thái theo chính sách nghiệp vụ.
6. **Adapter hạ tầng:** kết nối cơ sở dữ liệu, cổng thanh toán, email hoặc hệ thống khác.

Không phải ứng dụng nào cũng có đúng sáu lớp hoặc cùng tên gọi. Đây là cách hình dung hướng khám phá thiết kế. Một ứng dụng nhỏ có thể chỉ có một handler và một đối tượng miền; một hệ thống lớn có thể có nhiều ranh giới và adapter.

```mermaid
flowchart TB
    User[Hành vi người dùng]
    Acceptance[Kiểm thử ngoài / chấp nhận]
    Adapter[Controller hoặc API adapter]
    UseCase[Ca sử dụng / dịch vụ ứng dụng]
    Domain[Đối tượng và quy tắc miền]
    Ports[Hợp đồng cộng tác]
    Infra[Adapter hạ tầng]
    User --> Acceptance --> Adapter --> UseCase --> Domain
    UseCase --> Ports --> Infra
```

Mũi tên thể hiện cách kiểm thử và triển khai khám phá các trách nhiệm từ ranh giới ngoài vào bên trong. Khi đi đến phụ thuộc bên ngoài, ta thường tạo một hợp đồng nhỏ để logic ứng dụng có thể gọi mà không biết chi tiết hạ tầng.

### Vì sao gọi là “từ ngoài vào trong”?

Nhóm không cần thiết kế trước toàn bộ mô hình bên trong. Kiểm thử ngoài chỉ ra kết quả cần có; khi bắt đầu triển khai, ta phát hiện cần một thành phần nào đó và viết kiểm thử cho hành vi của thành phần đó. Quá trình tiếp tục đi sâu đến khi các quy tắc cần thiết được triển khai. Sau đó, kiểm thử ngoài xác nhận các phần phối hợp đúng với nhau.

## 3. Chọn một lát cắt dọc nhỏ

Một lát cắt dọc (vertical slice) đi xuyên qua các phần cần thiết để hoàn thành một hành vi cụ thể. Nó có thể chạm đến giao diện, ca sử dụng, miền và lưu trữ, nhưng chỉ thực hiện một phần nhỏ của chức năng.

Với checkout, đừng bắt đầu bằng mục tiêu lớn như “xây toàn bộ hệ thống đặt hàng”. Hãy chọn một hành vi nhỏ:

> Khi khách hàng gửi một giỏ hàng hợp lệ và cổng thanh toán chấp nhận khoản thu, ứng dụng tạo đơn hàng đã thanh toán và trả về mã đơn.

Một lát cắt nhỏ có thể gồm:

- Một loại sản phẩm và số lượng hợp lệ.
- Một phương thức thanh toán được chấp nhận.
- Một kết quả xác nhận đơn hàng.
- Một repository có thể lưu và đọc lại đơn hàng.

Những quy tắc khác như mã giảm giá, thuế theo vùng, nhiều phương thức vận chuyển, hoàn tiền và xử lý retry có thể được thêm qua các lát cắt tiếp theo. Chọn phạm vi nhỏ giúp kiểm thử ngoài dễ hiểu và giảm số cộng tác viên cần thiết.

## 4. Viết kiểm thử ngoài trước

Giả sử nhóm đã thống nhất scenario:

```gherkin
Scenario: Khách hàng đặt hàng và thanh toán thành công
  Given khách hàng có một giỏ hàng hợp lệ
  When khách hàng xác nhận đặt hàng
    And cổng thanh toán chấp nhận khoản thu
  Then ứng dụng trả về mã đơn hàng
    And đơn hàng được lưu ở trạng thái PAID
    And khoản thanh toán được gửi đúng số tiền
```

Scenario này tập trung vào kết quả của người dùng và các tác động nghiệp vụ có ý nghĩa. Nó không yêu cầu một tên lớp hay phương thức nội bộ cụ thể.

### Ví dụ kiểm thử cấp ứng dụng với JUnit 5

Một kiểm thử ngoài có thể gọi entry point ứng dụng, dùng các triển khai giả có thể điều khiển cho những hệ thống bên ngoài:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.util.List;
import org.junit.jupiter.api.Test;

class CheckoutAcceptanceTest {
    @Test
    void customerReceivesOrderConfirmationAfterApprovedPayment() {
        CheckoutTestHarness app = CheckoutTestHarness.withApprovedPayment();

        CheckoutResponse response = app.submitCheckout(
                new CheckoutRequest(
                        "CUS-7",
                        List.of(new CartLine("BOOK-1", 2, 5000))));

        assertEquals(201, response.statusCode());
        assertNotNull(response.orderId());
        assertEquals(OrderStatus.PAID, app.findOrder(response.orderId()).status());
        assertEquals(10000, app.lastPaymentRequest().amountInCents());
    }
}
```

`CheckoutTestHarness` là fixture kiểm thử của ví dụ: nó kết nối controller hoặc API adapter thật, ca sử dụng thật, các đối tượng miền thật và fake cho cổng thanh toán/kho đơn hàng. Chi tiết dựng fixture được đặt riêng để phần test thể hiện hành vi. Khi test đầu tiên được viết, một số kiểu hoặc thành phần có thể chưa tồn tại; đó là trạng thái Red cần được xác nhận sau khi tạo khung tối thiểu để test biên dịch và chạy.

Kiểm thử này xác nhận kết quả mà người dùng và hệ thống bên ngoài có thể quan sát: phản hồi thành công, có mã đơn, đơn được lưu ở trạng thái `PAID` và khoản thu có đúng tổng tiền. Nó không kiểm tra controller đã gọi một helper cụ thể hoặc dịch vụ đã tạo đối tượng theo một thứ tự nội bộ không thuộc hợp đồng.

### Đảm bảo Red có ý nghĩa

Khi chạy test đầu tiên, có thể gặp một trong các tình huống:

- Test chưa biên dịch vì entry point hoặc kiểu dữ liệu chưa tồn tại.
- Test biên dịch nhưng thất bại vì phản hồi chưa đúng.
- Test không chạy do cấu hình JUnit hoặc fixture sai.
- Test chạy nhưng thất bại vì một phụ thuộc bên ngoài chưa được thay thế hoặc chuẩn bị.

Chỉ trường hợp test đã thực thi và chứng minh hành vi chưa được đáp ứng mới là tín hiệu Red mong muốn. Lỗi biên dịch hoặc setup cần được xử lý để có thể quan sát hành vi trước khi tiếp tục TDD.

## 5. Triển khai lớp ngoài và khám phá cộng tác viên

Sau khi có test ngoài, hãy triển khai phần ranh giới gần người dùng nhất đủ để nhận đầu vào và chuyển yêu cầu vào ứng dụng. Trong quá trình đó, nhóm sẽ phát hiện những cộng tác viên cần thiết.

Ví dụ, endpoint checkout cần một ca sử dụng để xử lý yêu cầu. Ca sử dụng cần xác thực giỏ hàng, tính tổng, yêu cầu thanh toán và lưu đơn. Ta có thể phát hiện các hợp đồng như:

- `CheckoutUseCase`: thực hiện hành vi đặt hàng.
- `PaymentGateway`: gửi yêu cầu thu tiền và nhận kết quả.
- `OrderRepository`: lưu và tìm đơn hàng.
- `Clock`: cung cấp thời điểm tạo đơn nếu thời gian là một phần của hành vi.

Đừng tạo mọi interface ngay từ đầu. Hãy thêm một hợp đồng khi có một cộng tác viên thực sự cần được thay thế, kiểm soát hoặc tách khỏi chi tiết hạ tầng.

### Ví dụ adapter ngoài

```java
class CheckoutController {
    private final CheckoutUseCase checkout;

    CheckoutController(CheckoutUseCase checkout) {
        this.checkout = checkout;
    }

    CheckoutResponse submit(CheckoutRequest request) {
        CheckoutResult result = checkout.execute(request.toCommand());
        return new CheckoutResponse(201, result.orderId());
    }
}
```

Controller chuyển yêu cầu giao tiếp thành command và chuyển kết quả ứng dụng thành phản hồi. Quy tắc thanh toán hoặc tính tiền không nên được đặt trong controller. Khi test ngoài chạy, nếu ca sử dụng chưa có, ta tạo hợp đồng và tiếp tục đi vào trong.

## 6. Viết kiểm thử cho cộng tác viên tiếp theo

Khi lớp ngoài cần một ca sử dụng, ta có thể viết kiểm thử cho ca sử dụng trước khi triển khai nó. Ở đây, mock giúp mô tả cách dịch vụ phối hợp với các collaborator. Kiểm thử nhỏ hơn không thay thế kiểm thử ngoài; nó giúp phát triển logic bên trong với phản hồi nhanh.

Ví dụ, checkout cần yêu cầu thanh toán và lưu đơn khi khoản thu được chấp nhận. Một test cho dịch vụ có thể dùng mock:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock
    PaymentGateway paymentGateway;

    @Mock
    OrderRepository orderRepository;

    @Test
    void storesPaidOrderWhenPaymentIsApproved() {
        when(paymentGateway.charge("CUS-7", 10000))
                .thenReturn(PaymentResult.APPROVED);

        CheckoutService service = new CheckoutService(paymentGateway, orderRepository);

        CheckoutResult result = service.checkout("CUS-7", 10000);

        assertEquals(CheckoutStatus.COMPLETED, result.status());
        verify(paymentGateway).charge("CUS-7", 10000);
        verify(orderRepository).savePaidOrder("CUS-7", 10000);
    }
}
```

Đây là ví dụ rút gọn về cách dùng mock để dẫn dắt hợp đồng cộng tác; chữ ký cụ thể của các kiểu được xác định trong quá trình phát triển. Trong test thực tế, nên xác nhận đối tượng đơn hàng hoặc kết quả được lưu theo hợp đồng miền thay vì giữ một API repository quá tổng quát nếu hệ thống cần mã đơn, dòng hàng hoặc thông tin thanh toán.

Khi test dịch vụ đỏ, triển khai phần tối thiểu để nó gọi gateway, xử lý kết quả và lưu trạng thái đúng. Nếu phát hiện phép tính tổng tiền hoặc quy tắc số lượng, hãy tiếp tục đi vào trong bằng kiểm thử cho đối tượng miền hoặc dịch vụ tính toán.

### Không mock mọi lớp

Mock có ích để xác định cách một dịch vụ cộng tác với ranh giới bên ngoài. Đối tượng miền thuần, value object và phép tính xác định thường nên được tạo thật. Nếu mock từng đối tượng nhỏ, test sẽ kiểm tra cách triển khai nhiều hơn là quy tắc nghiệp vụ.

## 7. Tiếp tục đi vào quy tắc miền

Giả sử test của `CheckoutService` phát hiện dịch vụ cần tính tổng giỏ hàng. Hãy tạo một test riêng cho quy tắc đó:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class CartTotalTest {
    @Test
    void totalsAllLinesUsingQuantityAndUnitPrice() {
        Cart cart = new Cart(List.of(
                new CartLine("BOOK-1", 2, 5000),
                new CartLine("PEN-2", 3, 1000)));

        assertEquals(13000, cart.totalInCents());
    }
}
```

Test miền này không cần biết HTTP, repository hay cổng thanh toán. Nó xác nhận một quy tắc thuần: tổng tiền là tổng giá từng dòng nhân số lượng. Khi test đỏ, triển khai phép tính nhỏ nhất để test xanh. Tiếp theo, có thể bổ sung trường hợp giỏ rỗng, số lượng không hợp lệ hoặc giới hạn tiền theo chính sách đã xác nhận.

Khi quy tắc miền được bảo vệ, quay lại test dịch vụ và cuối cùng chạy lại test ngoài. Như vậy, thiết kế được khám phá từ ngoài vào trong nhưng mỗi thành phần vẫn có kiểm thử phù hợp với trách nhiệm của nó.

## 8. Vai trò của test double trong Outside-in

Outside-in thường sử dụng test double tại ranh giới để test ở lớp ngoài không phải khởi động mọi hệ thống thật. Tùy mục tiêu, có thể chọn:

| Test double | Vai trò trong cách tiếp cận ngoài vào trong |
|---|---|
| Mock | Xác nhận một cộng tác viên được gọi với dữ liệu hoặc điều kiện thuộc hợp đồng |
| Stub | Cung cấp kết quả như thanh toán được chấp nhận hoặc bị từ chối |
| Fake | Lưu dữ liệu trong bộ nhớ để kiểm thử trạng thái của luồng ứng dụng |
| Spy | Quan sát một đối tượng thật khi cần, nhưng nên dùng thận trọng |

Ví dụ, test ngoài có thể dùng fake `OrderRepository` để đọc lại đơn hàng sau khi checkout, và fake `PaymentGateway` để ghi nhận khoản thu. Test dịch vụ có thể dùng mock để xác nhận điều kiện gọi. Test adapter thanh toán riêng sẽ kiểm tra request HTTP thật bằng một server giả hoặc môi trường sandbox.

### Giữ test double ở đúng ranh giới

Một fake repository ở test ngoài giúp xác nhận luồng ứng dụng tạo và lưu đơn. Nó không chứng minh câu lệnh SQL hoặc transaction trong adapter cơ sở dữ liệu là đúng. Điều đó cần kiểm thử tích hợp cho adapter thật.

Tương tự, mock payment gateway chứng minh dịch vụ yêu cầu thanh toán với dữ liệu đã định. Nó không chứng minh nhà cung cấp thật chấp nhận request. Hãy có test adapter hoặc sandbox phù hợp để xác nhận giao thức và ánh xạ lỗi.

## 9. Red–Green–Refactor theo từng lớp

Outside-in không thay thế chu trình Red–Green–Refactor. Nó định hướng thứ tự khám phá: bắt đầu với test ngoài, sau đó lặp lại chu trình cho các thành phần được phát hiện.

### Red

Viết test cho hành vi người dùng và chạy nó. Sau đó, khi cần triển khai một collaborator, viết test cho hành vi của collaborator đó và xác nhận test đỏ. Mỗi test cần thất bại vì hành vi chưa được đáp ứng, không phải vì môi trường hoặc test setup sai.

### Green

Triển khai tối thiểu ở lớp đang được kiểm tra. Khi test dịch vụ cần một kết quả từ gateway, dùng stub để cung cấp kết quả đó. Khi test miền cần phép tính, triển khai phép tính. Chạy test mới và các test trước đó liên quan.

### Refactor

Khi test ở lớp trong và lớp ngoài đều xanh, cải thiện cấu trúc: đặt tên rõ, tách trách nhiệm, giảm phụ thuộc hoặc làm gọn adapter. Chạy lại test liên quan để xác nhận hành vi từ ranh giới người dùng vẫn giữ nguyên.

### Chu trình lồng nhau

```mermaid
flowchart TD
    A[Viết test hành vi người dùng] --> B[Chạy test ngoài: Red]
    B --> C[Triển khai adapter ngoài tối thiểu]
    C --> D{Cần collaborator hoặc quy tắc bên trong?}
    D -- Có --> E[Viết test cho collaborator tiếp theo]
    E --> F[Red: xác nhận thiếu hành vi]
    F --> G[Green: triển khai tối thiểu]
    G --> H[Refactor nhỏ và chạy test liên quan]
    H --> D
    D -- Không --> I[Chạy lại test ngoài]
    I --> J[Green toàn lát cắt]
    J --> K[Refactor ở ranh giới nếu cần]
    K --> L[Chạy lại test ngoài và suite liên quan]
```

Sơ đồ cho thấy test ngoài giữ mục tiêu xuyên suốt, trong khi các test bên trong hỗ trợ khám phá và triển khai từng trách nhiệm.

## 10. Outside-in và Inside-out khác nhau thế nào?

Inside-out TDD thường bắt đầu từ một quy tắc hoặc đối tượng miền nhỏ, sau đó kết hợp chúng thành dịch vụ và luồng người dùng. Outside-in bắt đầu từ hành vi người dùng, rồi đi vào các thành phần cần thiết để hoàn thành hành vi.

| Khía cạnh | Outside-in | Inside-out |
|---|---|---|
| Điểm bắt đầu | Hành vi người dùng hoặc tiêu chí chấp nhận | Quy tắc miền hoặc đối tượng nhỏ |
| Hướng khám phá | Từ ranh giới ứng dụng vào trong | Từ thành phần lõi ra ngoài |
| Câu hỏi đầu tiên | Người dùng cần hoàn thành việc gì? | Quy tắc hoặc đối tượng này phải làm gì? |
| Test double | Thường dùng mock ở các cộng tác viên được phát hiện | Có thể ít mock hơn, ưu tiên đối tượng thật ở lõi |
| Điểm mạnh | Giữ liên kết với giá trị người dùng và khám phá hợp đồng giữa các thành phần | Làm rõ mô hình miền và quy tắc cốt lõi sớm |
| Rủi ro | Nhiều mock, test gắn với thiết kế cộng tác hoặc bắt đầu từ scenario quá lớn | Thiết kế có thể tối ưu cho mô hình nội bộ nhưng chưa khớp luồng người dùng |

Hai cách có thể bổ sung cho nhau. Một nhóm có thể bắt đầu ngoài để xác định lát cắt có giá trị, rồi dùng kiểm thử trạng thái và đối tượng thật khi phát triển quy tắc miền bên trong. Không cần áp dụng một phong cách cứng nhắc cho mọi loại chức năng.

## 11. Lợi ích của cách tiếp cận từ ngoài vào trong

### Giữ trọng tâm vào nhu cầu người dùng

Test đầu tiên mô tả một kết quả có giá trị, nên nhóm ít có nguy cơ tạo ra các lớp và API không phục vụ hành vi thực tế. Khi một thay đổi không giúp hoàn thành lát cắt, nó có thể chưa cần thiết.

### Khám phá thiết kế theo nhu cầu thực

Các cộng tác viên và interface được tạo khi có một lý do cụ thể. Điều này giúp tránh thiết kế toàn bộ hệ thống trước khi có ví dụ chứng minh nhu cầu.

### Làm rõ hợp đồng giữa các thành phần

Khi dịch vụ cần một cổng thanh toán, test có thể cho thấy dữ liệu đầu vào, kết quả và cách xử lý từ chối. Hợp đồng được thiết kế từ góc nhìn của bên sử dụng nó.

### Bảo vệ một lát cắt hoàn chỉnh

Test ngoài xác nhận các phần phối hợp để tạo ra kết quả cuối cùng. Test đơn vị bên trong giúp chẩn đoán lỗi nhanh; test ngoài xác nhận chúng vẫn hoạt động cùng nhau.

## 12. Hạn chế và cách tránh lạm dụng

### Test ngoài quá lớn hoặc quá chậm

Một test đầu-cuối có thể phải khởi động trình duyệt, database, broker và dịch vụ thanh toán. Nếu mọi vòng TDD đều phụ thuộc vào test này, phản hồi sẽ chậm. Hãy giữ một số test chấp nhận có giá trị ở ranh giới, còn phần lớn ví dụ nên chạy nhanh ở lớp trong.

### Mock quá nhiều

Nếu mỗi đối tượng đều được mock, test có thể trở thành mô tả cấu trúc lớp hiện tại. Một refactor đổi cách chia nhỏ phương thức sẽ làm hàng loạt test thất bại dù hành vi không đổi. Chỉ mock collaborator có ranh giới hoặc tương tác thuộc hợp đồng; dùng đối tượng thật cho value object và quy tắc miền thuần.

### Đặc tả thiết kế quá sớm bằng mock

Một test mock có thể vô tình yêu cầu một thứ tự gọi hoặc một interface cụ thể trước khi nhóm hiểu hành vi. Hãy suy ra hợp đồng từ yêu cầu và tác động quan sát được. Nếu hai lời gọi có thể đổi thứ tự mà kết quả vẫn đúng, không cần khóa thứ tự trong test.

### Chỉ kiểm thử luồng thành công

Hành vi người dùng còn có thể thất bại vì dữ liệu sai, quyền không đủ hoặc phụ thuộc từ chối. Sau lát cắt thành công, bổ sung các scenario có rủi ro cao như thanh toán bị từ chối, giỏ rỗng hoặc sản phẩm không còn bán.

### Nhầm kiểm thử ngoài với kiểm thử tích hợp thật

Một test đi qua controller và dịch vụ nhưng dùng fake repository vẫn chưa xác nhận SQL hoặc cấu hình mạng thật. Gọi đúng tên và phạm vi cho từng test để người đọc hiểu bằng chứng nó cung cấp.

## 13. Khi nào nên chọn Outside-in?

Outside-in đặc biệt hữu ích khi:

- Yêu cầu được diễn đạt tốt qua câu chuyện người dùng hoặc tiêu chí chấp nhận.
- Chức năng phối hợp nhiều thành phần và ranh giới giao tiếp cần được khám phá.
- Nhóm cần bảo đảm mỗi thay đổi tạo ra giá trị có thể quan sát ở cấp ứng dụng.
- Thiết kế nội bộ chưa rõ và muốn để nhu cầu thực dẫn dắt các collaborator.
- Một luồng mới cần được triển khai thành lát cắt dọc nhỏ qua nhiều lớp.

Inside-out có thể phù hợp hơn khi công việc chủ yếu là một thuật toán hoặc quy tắc miền rõ ràng, không cần nhiều lớp phối hợp. Với chức năng đã có kiến trúc ổn định, có thể dùng cách kết hợp: test ngoài để xác nhận luồng, test trong để phát triển quy tắc.

## 14. Checklist thực hành Outside-in TDD

Trước và trong một lát cắt, hãy kiểm tra:

- [ ] Hành vi bắt đầu từ nhu cầu người dùng hoặc tiêu chí chấp nhận rõ ràng.
- [ ] Kết quả quan sát được ở ranh giới ngoài đã được xác định.
- [ ] Phạm vi là một lát cắt nhỏ, không phải toàn bộ tính năng lớn.
- [ ] Test ngoài được viết trước và chạy đỏ vì hành vi chưa được đáp ứng.
- [ ] Adapter ngoài chỉ chuyển đổi đầu vào/đầu ra và không ôm quy tắc miền.
- [ ] Collaborator mới được phát hiện từ nhu cầu thực, không tạo abstraction tùy tiện.
- [ ] Mỗi collaborator quan trọng có test phù hợp với trách nhiệm của nó.
- [ ] Mock, stub hoặc fake chỉ được dùng ở ranh giới cần kiểm soát.
- [ ] Quy tắc miền được kiểm tra bằng đối tượng thật khi có thể.
- [ ] Test mới và các test trước đó tiếp tục xanh qua từng vòng Red–Green–Refactor.
- [ ] Test ngoài được chạy lại để xác nhận toàn lát cắt hoạt động.
- [ ] Adapter và hệ thống hạ tầng có test tích hợp riêng khi cần.
- [ ] Test không ràng buộc thứ tự hoặc lời gọi nội bộ nếu chúng không thuộc hợp đồng.

Outside-in TDD giúp nhóm bắt đầu từ điều người dùng cần, rồi khám phá các thành phần và hợp đồng bên trong theo từng bước nhỏ. Khi kiểm thử ngoài giữ mục tiêu của lát cắt và kiểm thử bên trong bảo vệ từng quy tắc, nhóm có thể phát triển thiết kế theo nhu cầu thực, nhận phản hồi nhanh và duy trì khả năng thay đổi mã an toàn qua các vòng Red–Green–Refactor.
