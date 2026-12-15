# Kiểm thử chuyển trạng thái và các thao tác bị cấm trong từng trạng thái

Nhiều đối tượng nghiệp vụ không chỉ lưu dữ liệu; chúng còn có vòng đời với những trạng thái và thao tác được phép ở từng giai đoạn. Đơn hàng có thể đi từ nháp sang đã gửi, đã thanh toán rồi được giao. Phiếu hỗ trợ có thể mở, đang xử lý, chờ khách hàng hoặc đã đóng. Yêu cầu hoàn tiền có thể được tạo, phê duyệt, thực hiện hoặc từ chối. Một thao tác hợp lệ ở trạng thái này có thể bị cấm ở trạng thái khác.

Trong Test-Driven Development (TDD), cần mô tả rõ các chuyển trạng thái hợp lệ và những lệnh phải bị từ chối. Kiểm thử không chỉ xác nhận trạng thái mới sau thao tác thành công, mà còn xác minh trạng thái không bị thay đổi khi thao tác không được phép. Với thao tác có tác động phụ như gửi thanh toán, phát sự kiện hoặc cập nhật kho, test còn cần bảo vệ điều kiện rằng tác động đó không xảy ra khi chuyển trạng thái bị từ chối.

Bài này hướng dẫn mô hình hóa vòng đời bằng bảng chuyển trạng thái, viết test JUnit cho cả đường đi hợp lệ và bị cấm, tạo trạng thái kiểm thử qua hành vi công khai, và nhận diện các vấn đề về sự kiện, tính lặp an toàn và cập nhật đồng thời.

## 1. Trạng thái và chuyển trạng thái là gì?

**Trạng thái (state)** mô tả giai đoạn hiện tại của một đối tượng trong vòng đời nghiệp vụ. Ví dụ, một đơn hàng có thể ở trạng thái DRAFT, SUBMITTED, PAID, SHIPPED hoặc CANCELLED.

**Lệnh (command)** là yêu cầu làm thay đổi trạng thái hoặc yêu cầu đối tượng thực hiện một hành động. Ví dụ: submit(), pay(), ship() và cancel().

**Chuyển trạng thái (state transition)** là sự thay đổi từ một trạng thái hiện tại sang trạng thái kế tiếp sau khi một lệnh được chấp nhận. Một chuyển trạng thái thường có:

- Trạng thái hiện tại.
- Lệnh được yêu cầu.
- Điều kiện bảo vệ (guard) cần thỏa mãn.
- Trạng thái tiếp theo.
- Tác động phụ hoặc sự kiện phát sinh nếu có.

Một lệnh có thể hợp lệ trong trạng thái này nhưng không hợp lệ trong trạng thái khác. Chẳng hạn, pay() chỉ được phép khi đơn hàng đã gửi. Nếu đơn hàng còn là bản nháp hoặc đã bị hủy, yêu cầu thanh toán phải bị từ chối.

Cần phân biệt **trạng thái** với **dữ liệu thuộc tính**. Ví dụ, paymentAmount là dữ liệu; PAID là trạng thái thể hiện rằng quy trình thanh toán đã được xác nhận theo hợp đồng. Không nên tạo trạng thái mới cho mọi giá trị thuộc tính. Trạng thái nên đại diện cho những giai đoạn có ý nghĩa và dẫn đến tập thao tác khác nhau.

## 2. Xác định quy tắc trước khi viết test

Trước khi tạo lớp kiểm thử, hãy làm rõ:

1. Đối tượng có những trạng thái nào?
2. Lệnh nào có thể được gọi ở mỗi trạng thái?
3. Điều kiện nào phải đúng để chấp nhận lệnh?
4. Khi lệnh bị từ chối, hệ thống trả về kết quả hay phát sinh ngoại lệ nào?
5. Trạng thái và dữ liệu có phải giữ nguyên khi lệnh bị từ chối không?
6. Lệnh thành công có phát sinh sự kiện hoặc tác động phụ nào?
7. Có lệnh nào được phép lặp lại một cách idempotent không?

Không nên suy ra quy tắc chỉ từ tên trạng thái. Ví dụ, “đã gửi” có thể được hủy trong một số sản phẩm nhưng không được hủy ở sản phẩm khác. Quy tắc phải xuất phát từ yêu cầu nghiệp vụ đã thống nhất.

Một bảng chuyển trạng thái làm rõ các lựa chọn trước khi triển khai. Nó cũng là nguồn để xây dựng test list, đặc biệt khi số trạng thái và lệnh tăng lên.

## 3. Ví dụ: vòng đời của đơn hàng

Giả sử một hệ thống bán hàng có các trạng thái và quy tắc sau:

- DRAFT: đơn hàng mới tạo, chưa gửi.
- SUBMITTED: đơn hàng đã được gửi để xử lý.
- PAID: thanh toán đã được xác nhận.
- SHIPPED: đơn hàng đã được giao cho đơn vị vận chuyển.
- CANCELLED: đơn hàng đã bị hủy.

Trong ví dụ này, nhóm nghiệp vụ thống nhất:

- Đơn hàng nháp có thể được gửi hoặc hủy.
- Đơn hàng đã gửi có thể được thanh toán hoặc hủy.
- Đơn hàng đã thanh toán có thể được giao.
- Đơn hàng đã giao và đã hủy là trạng thái kết thúc.
- Các lệnh không nằm trong quy tắc trên phải bị từ chối.

Đây là chính sách mẫu để minh họa. Một hệ thống thực tế có thể cho phép hủy sau thanh toán, hoàn tiền sau giao hàng hoặc có thêm trạng thái REFUND_PENDING. Khi quy tắc khác, bảng và test phải được điều chỉnh theo hợp đồng thật.

### Bảng chuyển trạng thái

| Trạng thái hiện tại | Lệnh | Trạng thái sau lệnh | Kết quả |
|---|---|---|---|
| DRAFT | submit | SUBMITTED | Được phép |
| DRAFT | cancel | CANCELLED | Được phép |
| SUBMITTED | pay | PAID | Được phép |
| SUBMITTED | cancel | CANCELLED | Được phép |
| PAID | ship | SHIPPED | Được phép |
| SHIPPED | Bất kỳ lệnh thay đổi trạng thái nào | Không đổi | Bị từ chối |
| CANCELLED | Bất kỳ lệnh thay đổi trạng thái nào | Không đổi | Bị từ chối |

Các cặp trạng thái/lệnh không xuất hiện trong các hàng được phép phải được xác định là bị cấm. Việc viết rõ điều này giúp tránh bỏ sót trường hợp như thanh toán đơn hàng nháp hoặc gửi lại đơn đã gửi.

### Sơ đồ vòng đời

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: submit
    DRAFT --> CANCELLED: cancel
    SUBMITTED --> PAID: pay
    SUBMITTED --> CANCELLED: cancel
    PAID --> SHIPPED: ship
    SHIPPED --> [*]
    CANCELLED --> [*]
~~~

Sơ đồ cho thấy hai trạng thái kết thúc không có đường chuyển tiếp đi ra. Nếu nghiệp vụ cho phép mở lại đơn hàng hoặc hoàn tiền, cần thêm trạng thái và chuyển tiếp rõ ràng thay vì âm thầm cho phép lệnh không được định nghĩa.

## 4. Chuyển bảng nghiệp vụ thành test list

Một test list cần bao gồm cả chuyển tiếp được phép và bị cấm.

| Nhóm | Trạng thái ban đầu | Lệnh | Điều cần xác minh |
|---|---|---|---|
| Thành công | DRAFT | submit | Trạng thái thành SUBMITTED |
| Thành công | DRAFT | cancel | Trạng thái thành CANCELLED |
| Thành công | SUBMITTED | pay | Trạng thái thành PAID |
| Thành công | SUBMITTED | cancel | Trạng thái thành CANCELLED |
| Thành công | PAID | ship | Trạng thái thành SHIPPED |
| Bị cấm | DRAFT | pay, ship | Bị từ chối, vẫn là DRAFT |
| Bị cấm | SUBMITTED | submit, ship | Bị từ chối, vẫn là SUBMITTED |
| Bị cấm | PAID | submit, pay, cancel | Bị từ chối, vẫn là PAID |
| Bị cấm | SHIPPED | submit, pay, ship, cancel | Bị từ chối, vẫn là SHIPPED |
| Bị cấm | CANCELLED | submit, pay, ship, cancel | Bị từ chối, vẫn là CANCELLED |

Bảng giúp nhận ra một điểm quan trọng: test cho lệnh bị cấm phải kiểm tra **cả kết quả từ chối và trạng thái không đổi**. Chỉ xác nhận ngoại lệ được ném ra là chưa đủ nếu mã đã thay đổi trạng thái trước khi phát hiện lệnh không hợp lệ.

Nếu thao tác có tác động phụ, thêm hậu điều kiện tương ứng. Ví dụ, pay() bị từ chối thì không được gửi yêu cầu đến cổng thanh toán; ship() bị từ chối thì không được phát sự kiện giao hàng.

## 5. Xác định cách biểu diễn lệnh không hợp lệ

Có hai cách thường gặp để biểu diễn một lệnh bị cấm:

- **Phát sinh ngoại lệ miền:** phù hợp khi lệnh vi phạm điều kiện của đối tượng và bên gọi phải xử lý trường hợp đó như một lỗi trạng thái.
- **Trả về kết quả nghiệp vụ:** phù hợp khi từ chối là kết quả dự kiến trong luồng sử dụng, ví dụ trả về REJECTED cùng mã lý do.

Không có một lựa chọn duy nhất cho mọi hệ thống. Điều quan trọng là chọn một hợp đồng nhất quán và kiểm thử đúng hợp đồng đó. Không nên có phương thức pay() âm thầm bỏ qua lệnh sai trong khi ship() lại ném ngoại lệ, trừ khi có lý do nghiệp vụ rõ ràng.

Ví dụ dưới đây chọn ngoại lệ InvalidOrderTransitionException để thể hiện lệnh không được phép trong trạng thái hiện tại. Một API ở tầng ứng dụng có thể bắt ngoại lệ miền và ánh xạ thành phản hồi HTTP phù hợp.

## 6. Viết test cho các chuyển trạng thái hợp lệ

Bắt đầu với các chuyển tiếp được phép. Mỗi test chuẩn bị trạng thái ban đầu, thực hiện lệnh và xác minh trạng thái mới.

Ví dụ với JUnit Jupiter:

~~~java
package com.example;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderTransitionTest {

    @Test
    void draftOrderCanBeSubmitted() {
        Order order = new Order();

        order.submit();

        assertEquals(OrderStatus.SUBMITTED, order.status());
    }

    @Test
    void submittedOrderCanBePaid() {
        Order order = new Order();
        order.submit();

        order.pay();

        assertEquals(OrderStatus.PAID, order.status());
    }

    @Test
    void paidOrderCanBeShipped() {
        Order order = new Order();
        order.submit();
        order.pay();

        order.ship();

        assertEquals(OrderStatus.SHIPPED, order.status());
    }

    @Test
    void draftOrderCanBeCancelled() {
        Order order = new Order();

        order.cancel();

        assertEquals(OrderStatus.CANCELLED, order.status());
    }

    @Test
    void submittedOrderCanBeCancelled() {
        Order order = new Order();
        order.submit();

        order.cancel();

        assertEquals(OrderStatus.CANCELLED, order.status());
    }
}
~~~

Các test dùng chuỗi lệnh công khai để tạo trạng thái cần thiết. Ví dụ, muốn kiểm tra chuyển từ PAID sang SHIPPED, test gọi submit() rồi pay() trước khi gọi ship(). Cách này xác minh rằng đối tượng thực sự có thể đi đến trạng thái ban đầu theo hợp đồng.

Không nên dùng reflection hoặc sửa trực tiếp field status trong test chỉ để đưa đối tượng vào trạng thái cần kiểm tra. Làm vậy bỏ qua các chuyển tiếp và bất biến mà chính test cần bảo vệ. Nếu cần tạo nhiều trạng thái phức tạp, có thể dùng fixture/helper gọi chuỗi hành vi công khai.

## 7. Kiểm thử lệnh bị cấm và xác minh trạng thái giữ nguyên

Một test cho lệnh không hợp lệ cần kiểm tra tối thiểu:

1. Lệnh bị từ chối theo đúng cách đã định nghĩa.
2. Trạng thái hiện tại vẫn giữ nguyên.

Ví dụ:

~~~java
@Test
void cannotPayDraftOrder() {
    Order order = new Order();

    assertThrows(
        InvalidOrderTransitionException.class,
        order::pay
    );

    assertEquals(OrderStatus.DRAFT, order.status());
}
~~~

Test này bảo vệ cả quy tắc “không thể thanh toán đơn hàng nháp” và hậu điều kiện “đơn hàng vẫn ở trạng thái nháp”. Nếu implementation đổi thứ tự xử lý và cập nhật status trước khi kiểm tra guard, assertion thứ hai sẽ phát hiện lỗi.

Với một đối tượng có nhiều thuộc tính, hãy kiểm tra cả dữ liệu liên quan. Ví dụ, lệnh bị cấm không được ghi paidAt, tăng số lần thanh toán hoặc tạo mã giao hàng. Các thuộc tính nào cần giữ nguyên phụ thuộc vào hợp đồng của đối tượng.

## 8. Dùng parameterized test để kiểm tra nhiều cặp trạng thái/lệnh bị cấm

Khi nhiều trường hợp cùng có một kết quả: ném ngoại lệ và giữ nguyên trạng thái, có thể dùng parameterized test để tránh lặp mã.

Trước hết, tạo helper dựng đơn hàng ở một trạng thái hợp lệ bằng chuỗi lệnh công khai:

~~~java
private static Order orderIn(OrderStatus target) {
    Order order = new Order();

    switch (target) {
        case DRAFT -> {
        }
        case SUBMITTED -> order.submit();
        case PAID -> {
            order.submit();
            order.pay();
        }
        case SHIPPED -> {
            order.submit();
            order.pay();
            order.ship();
        }
        case CANCELLED -> order.cancel();
    }

    return order;
}
~~~

Sau đó khai báo các trường hợp bị cấm:

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

import java.util.function.Consumer;
import java.util.stream.Stream;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

static Stream<Arguments> forbiddenTransitions() {
    return Stream.of(
        Arguments.of("pay từ DRAFT", orderIn(OrderStatus.DRAFT),
            (Consumer<Order>) Order::pay, OrderStatus.DRAFT),
        Arguments.of("ship từ DRAFT", orderIn(OrderStatus.DRAFT),
            (Consumer<Order>) Order::ship, OrderStatus.DRAFT),

        Arguments.of("submit từ SUBMITTED", orderIn(OrderStatus.SUBMITTED),
            (Consumer<Order>) Order::submit, OrderStatus.SUBMITTED),
        Arguments.of("ship từ SUBMITTED", orderIn(OrderStatus.SUBMITTED),
            (Consumer<Order>) Order::ship, OrderStatus.SUBMITTED),

        Arguments.of("submit từ PAID", orderIn(OrderStatus.PAID),
            (Consumer<Order>) Order::submit, OrderStatus.PAID),
        Arguments.of("pay từ PAID", orderIn(OrderStatus.PAID),
            (Consumer<Order>) Order::pay, OrderStatus.PAID),
        Arguments.of("cancel từ PAID", orderIn(OrderStatus.PAID),
            (Consumer<Order>) Order::cancel, OrderStatus.PAID),

        Arguments.of("submit từ SHIPPED", orderIn(OrderStatus.SHIPPED),
            (Consumer<Order>) Order::submit, OrderStatus.SHIPPED),
        Arguments.of("pay từ SHIPPED", orderIn(OrderStatus.SHIPPED),
            (Consumer<Order>) Order::pay, OrderStatus.SHIPPED),
        Arguments.of("ship từ SHIPPED", orderIn(OrderStatus.SHIPPED),
            (Consumer<Order>) Order::ship, OrderStatus.SHIPPED),
        Arguments.of("cancel từ SHIPPED", orderIn(OrderStatus.SHIPPED),
            (Consumer<Order>) Order::cancel, OrderStatus.SHIPPED),

        Arguments.of("submit từ CANCELLED", orderIn(OrderStatus.CANCELLED),
            (Consumer<Order>) Order::submit, OrderStatus.CANCELLED),
        Arguments.of("pay từ CANCELLED", orderIn(OrderStatus.CANCELLED),
            (Consumer<Order>) Order::pay, OrderStatus.CANCELLED),
        Arguments.of("ship từ CANCELLED", orderIn(OrderStatus.CANCELLED),
            (Consumer<Order>) Order::ship, OrderStatus.CANCELLED),
        Arguments.of("cancel từ CANCELLED", orderIn(OrderStatus.CANCELLED),
            (Consumer<Order>) Order::cancel, OrderStatus.CANCELLED)
    );
}

@ParameterizedTest(name = "{0}")
@MethodSource("forbiddenTransitions")
void rejectsCommandAndKeepsCurrentState(
    String scenario,
    Order order,
    Consumer<Order> command,
    OrderStatus expectedStatus
) {
    assertThrows(
        InvalidOrderTransitionException.class,
        () -> command.accept(order),
        scenario
    );

    assertEquals(expectedStatus, order.status(), scenario);
}
~~~

Mỗi invocation có một đơn hàng riêng, được tạo từ trạng thái hợp lệ. Khi một trường hợp thất bại, tên lần chạy cho biết chính xác lệnh nào bị cấm ở trạng thái nào.

Parameterized test phù hợp ở đây vì các cặp trạng thái/lệnh có cùng hậu điều kiện. Nếu một lệnh bị cấm cần kết quả khác, chẳng hạn trả REJECTED thay vì ném ngoại lệ, hãy tách nhóm hoặc dùng một nguồn dữ liệu mô tả rõ kiểu kết quả tương ứng.

## 9. Triển khai guard để kiểm tra trước khi thay đổi trạng thái

Sau khi test đã mô tả các chuyển tiếp, có thể viết implementation tối thiểu. Ví dụ:

~~~java
package com.example;

public final class Order {

    private OrderStatus status = OrderStatus.DRAFT;

    public OrderStatus status() {
        return status;
    }

    public void submit() {
        requireStatus(OrderStatus.DRAFT, "submit");
        status = OrderStatus.SUBMITTED;
    }

    public void pay() {
        requireStatus(OrderStatus.SUBMITTED, "pay");
        status = OrderStatus.PAID;
    }

    public void ship() {
        requireStatus(OrderStatus.PAID, "ship");
        status = OrderStatus.SHIPPED;
    }

    public void cancel() {
        if (status != OrderStatus.DRAFT
                && status != OrderStatus.SUBMITTED) {
            throw invalidTransition("cancel");
        }

        status = OrderStatus.CANCELLED;
    }

    private void requireStatus(OrderStatus expected, String command) {
        if (status != expected) {
            throw invalidTransition(command);
        }
    }

    private InvalidOrderTransitionException invalidTransition(
        String command
    ) {
        return new InvalidOrderTransitionException(
            "Cannot " + command + " order from state " + status
        );
    }
}
~~~

Enum trạng thái:

~~~java
package com.example;

public enum OrderStatus {
    DRAFT,
    SUBMITTED,
    PAID,
    SHIPPED,
    CANCELLED
}
~~~

Ngoại lệ miền:

~~~java
package com.example;

public final class InvalidOrderTransitionException
        extends IllegalStateException {

    public InvalidOrderTransitionException(String message) {
        super(message);
    }
}
~~~

Điểm quan trọng là mỗi phương thức kiểm tra điều kiện trước khi cập nhật trạng thái. Khi guard không thỏa, ngoại lệ được phát sinh và trạng thái không bị thay đổi.

Trong hệ thống lớn, có thể biểu diễn bảng chuyển tiếp bằng cấu hình hoặc một state machine chuyên biệt. Tuy nhiên, với một vòng đời nhỏ và ổn định, các phương thức có guard rõ ràng thường dễ đọc hơn một framework tổng quát.

## 10. Kiểm tra bất biến và dữ liệu đi kèm trạng thái

Trạng thái không chỉ quyết định lệnh nào được phép. Nó còn có thể ràng buộc dữ liệu của đối tượng.

Ví dụ:

- Đơn hàng ở trạng thái PAID phải có thông tin xác nhận thanh toán.
- Đơn hàng ở trạng thái SHIPPED phải có mã vận đơn.
- Đơn hàng ở trạng thái CANCELLED phải có lý do hủy nếu nghiệp vụ yêu cầu.
- Đơn hàng ở trạng thái DRAFT không được có thời điểm thanh toán.

Những quy tắc này là **bất biến (invariant)** hoặc điều kiện nhất quán gắn với trạng thái. Test chuyển trạng thái nên kiểm tra các thuộc tính liên quan, không chỉ enum status.

Ví dụ, khi thanh toán thành công, hậu điều kiện có thể là:

~~~java
assertAll(
    () -> assertEquals(OrderStatus.PAID, order.status()),
    () -> assertNotNull(order.paidAt()),
    () -> assertEquals(paymentReference, order.paymentReference())
);
~~~

Khi thanh toán bị từ chối, trạng thái phải giữ SUBMITTED, paidAt vẫn rỗng và không lưu mã tham chiếu thành công. Hãy xác định chính xác dữ liệu nào được phép thay đổi trong nhánh lỗi; một số hệ thống vẫn có thể ghi nhận lần thử thanh toán thất bại như một bản ghi riêng.

Không nên áp dụng một quy tắc chung rằng mọi dữ liệu đều phải giữ nguyên khi lệnh thất bại. Hãy phân biệt dữ liệu trạng thái chính, dữ liệu kiểm toán và thông tin chẩn đoán theo hợp đồng nghiệp vụ.

## 11. Kiểm tra tác động phụ khi lệnh bị cấm

Một lệnh bị từ chối có thể gây lỗi nghiêm trọng nếu tác động phụ đã xảy ra trước khi guard được kiểm tra. Ví dụ, pay() gọi cổng thanh toán rồi mới phát hiện đơn hàng đang ở DRAFT. Dù trạng thái không đổi, khách hàng vẫn có thể bị thu tiền.

Với lệnh có phụ thuộc bên ngoài, cần kiểm tra rằng guard được thực thi trước tác động phụ. Có thể dùng recording fake hoặc Mockito để xác minh:

- Không gọi cổng thanh toán khi trạng thái không cho phép.
- Không phát sự kiện OrderPaid nếu thanh toán chưa được chấp nhận.
- Không gửi yêu cầu giao hàng khi đơn chưa thanh toán.
- Không ghi dữ liệu chuyển trạng thái nếu guard thất bại.

Ví dụ với Mockito:

~~~java
@Test
void doesNotCallPaymentGatewayForDraftOrder() {
    Order order = new Order();
    PaymentGateway paymentGateway = mock(PaymentGateway.class);
    OrderApplicationService service =
        new OrderApplicationService(paymentGateway);

    assertThrows(
        InvalidOrderTransitionException.class,
        () -> service.pay(order)
    );

    verifyNoInteractions(paymentGateway);
    assertEquals(OrderStatus.DRAFT, order.status());
}
~~~

Test này chỉ phù hợp nếu OrderApplicationService chịu trách nhiệm gọi cổng thanh toán và kiểm tra trạng thái của aggregate. Cần điều chỉnh tên lớp và API theo thiết kế thật của dự án. Không nên mock mọi lời gọi nội bộ; chỉ xác minh tác động phụ là một phần của hợp đồng.

Với event-driven system, sự kiện chỉ nên được công bố sau khi chuyển trạng thái hợp lệ được ghi nhận. Nếu sự kiện phải nhất quán với dữ liệu lưu trữ, cần kiểm thử transaction/outbox ở tầng tích hợp. Unit test với mock không thể chứng minh giao dịch cơ sở dữ liệu và broker thật cùng nhất quán.

## 12. Phân biệt lệnh bị cấm với yêu cầu lặp lại (idempotency)

Một lệnh được gọi lần thứ hai có thể bị từ chối hoặc được xử lý idempotent tùy hợp đồng.

Ví dụ, sau khi đơn hàng đã SUBMITTED, gọi lại submit() có thể:

- Bị từ chối vì submit chỉ hợp lệ từ DRAFT; hoặc
- Trả lại kết quả đã gửi trước đó mà không tạo thêm đơn hay phát thêm sự kiện.

Cả hai đều có thể đúng trong những bối cảnh khác nhau. API nhận yêu cầu từ client thường cần cân nhắc retry do timeout. Nếu client gửi lại cùng một yêu cầu, hệ thống có thể dùng idempotency key để nhận diện và trả kết quả trước đó.

Cần phân biệt:

- **Lặp lệnh cùng đối tượng:** đối tượng đang ở trạng thái sau lần thực hiện trước.
- **Retry cùng request:** cùng một yêu cầu được gửi lại do không biết lần trước đã thành công hay chưa.
- **Yêu cầu mới:** người dùng thực sự muốn thực hiện một thao tác khác.

Đừng tự động cho phép mọi lệnh lặp lại. Hãy ghi rõ lệnh nào idempotent, khóa định danh nào được dùng và tác động phụ có được thực hiện lần nữa hay không. Test cần xác minh cả kết quả trả về và số lần phát sinh tác động bên ngoài.

## 13. Kiểm thử chuỗi chuyển trạng thái và trạng thái kết thúc

Test từng chuyển tiếp riêng lẻ giúp định vị lỗi, nhưng cũng cần kiểm tra một số chuỗi thao tác đại diện cho vòng đời đầy đủ:

~~~java
@Test
void orderCanMoveFromDraftToShipped() {
    Order order = new Order();

    order.submit();
    order.pay();
    order.ship();

    assertEquals(OrderStatus.SHIPPED, order.status());
}
~~~

Với trạng thái kết thúc, kiểm tra rằng các lệnh tiếp theo đều bị từ chối. Có thể dùng parameterized test như phần trước để xác minh SHIPPED và CANCELLED không có đường chuyển tiếp đi ra.

Không cần kiểm tra mọi hoán vị lệnh nếu chúng không tạo ra hành vi mới. Hãy tập trung vào:

- Mỗi chuyển tiếp được phép.
- Mỗi loại lệnh bị cấm theo trạng thái.
- Các trạng thái kết thúc.
- Các điều kiện biên hoặc guard quan trọng.
- Những chuỗi có thể làm lộ lỗi do tác động phụ hoặc dữ liệu tích lũy.

Nếu số trạng thái lớn, hãy phân vùng các chuyển tiếp theo nhóm có cùng quy tắc, nhưng vẫn giữ tên từng trường hợp đủ cụ thể để chẩn đoán.

## 14. Trạng thái lưu trong cơ sở dữ liệu và cập nhật đồng thời

Unit test trên một đối tượng trong bộ nhớ không thể chứng minh hai tiến trình đồng thời sẽ không thực hiện một chuyển trạng thái trái phép.

Ví dụ, hai yêu cầu cùng đọc đơn hàng ở trạng thái SUBMITTED. Một yêu cầu thanh toán và một yêu cầu hủy có thể cùng vượt qua guard nếu hệ thống không bảo vệ cập nhật. Kết quả cuối cùng có thể không nhất quán.

Ở tầng lưu trữ, cần cân nhắc:

- Giao dịch để cập nhật trạng thái và dữ liệu liên quan một cách nguyên tử.
- Optimistic locking hoặc version column để phát hiện cập nhật cạnh tranh.
- Cập nhật có điều kiện, ví dụ chỉ chuyển trạng thái nếu giá trị hiện tại vẫn là SUBMITTED.
- Ràng buộc cơ sở dữ liệu cho các bất biến có thể biểu diễn.
- Cơ chế xử lý retry khi xung đột được phát hiện.

Integration test nên tạo tình huống cạnh tranh có kiểm soát để xác minh chỉ một chuyển trạng thái được chấp nhận hoặc kết quả xung đột được xử lý theo hợp đồng. Unit test vẫn cần thiết để kiểm tra logic guard; integration test kiểm tra tính đúng đắn của cơ chế lưu trữ và giao dịch thực tế.

Không nên kết luận rằng state machine an toàn đồng thời chỉ vì các unit test tuần tự đều đạt.

## 15. Những lỗi thường gặp khi kiểm thử state transition

**Chỉ kiểm tra trạng thái sau lệnh hợp lệ.** Test không phát hiện lệnh sai được chấp nhận. Hãy liệt kê cả các cặp trạng thái/lệnh bị cấm.

**Chỉ kiểm tra ngoại lệ.** Implementation có thể đã thay đổi dữ liệu rồi mới ném lỗi. Hãy xác minh trạng thái và các hậu điều kiện vẫn đúng sau khi bị từ chối.

**Đặt trực tiếp trạng thái trong test.** Test bỏ qua chuỗi chuyển tiếp hợp lệ và có thể tạo trạng thái không thể xảy ra. Hãy dựng trạng thái bằng hành vi công khai hoặc fixture có kiểm soát.

**Cho phép lệnh theo tên trạng thái mà không có bảng quy tắc.** Các điều kiện rải rác trong nhiều phương thức có thể mâu thuẫn. Hãy ghi bảng chuyển tiếp và dùng nó làm nguồn cho test list.

**Kiểm tra mọi thứ trong một test dài.** Khi test đi qua nhiều chuyển tiếp và nhiều tác động phụ, lỗi khó định vị. Giữ test riêng cho từng chuyển tiếp quan trọng, sau đó thêm một số test chuỗi đại diện.

**Dùng mock cho mọi đối tượng.** State transition thường phù hợp với đối tượng domain thật vì cần kiểm tra trạng thái. Chỉ mock các tác động bên ngoài hoặc collaborator cần cô lập.

**Không xác định hành vi lặp lại.** Gọi lại submit() có thể là lỗi trạng thái hoặc retry hợp lệ tùy hợp đồng. Hãy xác định rõ trước khi viết test.

**Bỏ qua cập nhật đồng thời.** Unit test tuần tự không chứng minh cơ sở dữ liệu bảo vệ được chuyển trạng thái khi nhiều yêu cầu cùng đến. Bổ sung integration test cho ranh giới này.

## 16. Quy trình TDD cho một state machine

Có thể áp dụng trình tự sau:

1. **Liệt kê trạng thái có ý nghĩa.** Chỉ tạo trạng thái khi nó làm thay đổi tập hành vi hoặc quy tắc.
2. **Liệt kê lệnh và điều kiện.** Xác định lệnh nào được phép trong mỗi trạng thái.
3. **Vẽ bảng hoặc sơ đồ chuyển tiếp.** Đánh dấu trạng thái kết thúc và các nhánh bị cấm.
4. **Viết test cho một chuyển tiếp hợp lệ.** Chọn ca nhỏ nhất và quan sát Red.
5. **Viết test cho lệnh bị cấm.** Xác minh từ chối và trạng thái không đổi.
6. **Bổ sung các hậu điều kiện và tác động phụ.** Kiểm tra sự kiện, dữ liệu thời gian hoặc lời gọi dịch vụ nếu thuộc hợp đồng.
7. **Triển khai guard tối thiểu.** Kiểm tra trạng thái trước khi cập nhật.
8. **Tham số hóa các trường hợp cùng quy tắc.** Đặt nhãn để biết cặp trạng thái/lệnh nào thất bại.
9. **Refactor bảng hoặc logic chuyển tiếp.** Giữ toàn bộ test đạt sau từng thay đổi.
10. **Bổ sung integration test khi có lưu trữ hoặc cạnh tranh.** Xác minh giao dịch và cập nhật đồng thời ở tầng phù hợp.

~~~mermaid
flowchart TD
    A["Xác định trạng thái và lệnh"] --> B["Lập bảng chuyển tiếp"]
    B --> C["Viết test cho chuyển tiếp hợp lệ"]
    C --> D["Chạy test: Red"]
    D --> E["Triển khai guard và cập nhật trạng thái"]
    E --> F["Chạy test: Green"]
    F --> G["Viết test cho lệnh bị cấm"]
    G --> H["Xác minh từ chối và trạng thái không đổi"]
    H --> I["Kiểm tra tác động phụ và bất biến"]
    I --> J["Refactor, chạy lại suite"]
    J --> K["Integration test cho lưu trữ/đồng thời"]
~~~

## 17. Checklist rà soát kiểm thử chuyển trạng thái

Trước khi hoàn thành một vòng TDD, hãy kiểm tra:

- [ ] Các trạng thái phản ánh đúng giai đoạn nghiệp vụ.
- [ ] Bảng chuyển trạng thái ghi rõ lệnh được phép và bị cấm.
- [ ] Mỗi chuyển tiếp quan trọng có test riêng hoặc test tham số hóa rõ ràng.
- [ ] Các lệnh bị cấm bị từ chối theo hợp đồng nhất quán.
- [ ] Trạng thái giữ nguyên sau khi lệnh bị từ chối.
- [ ] Dữ liệu liên quan và bất biến vẫn đúng sau thành công hoặc thất bại.
- [ ] Tác động phụ không xảy ra khi guard không thỏa.
- [ ] Trạng thái được tạo trong test qua hành vi công khai.
- [ ] Trạng thái kết thúc không nhận lệnh trái phép.
- [ ] Hành vi retry và idempotency đã được quy định nếu có liên quan.
- [ ] Integration test bảo vệ giao dịch và cập nhật đồng thời khi cần.
- [ ] Test có tên hoặc nhãn giúp nhận diện trạng thái/lệnh thất bại.

Kiểm thử chuyển trạng thái hiệu quả bắt đầu từ một hợp đồng rõ: trạng thái nào tồn tại, lệnh nào được phép, điều kiện nào phải thỏa và điều gì phải giữ nguyên khi bị từ chối. Hãy chuyển hợp đồng đó thành bảng, dùng bảng làm cơ sở cho test JUnit, rồi phát triển guard và implementation theo Red–Green–Refactor. Khi kiểm tra cả đường đi hợp lệ, lệnh bị cấm, bất biến và tác động phụ, bộ test sẽ bảo vệ vòng đời nghiệp vụ trước những thay đổi mã về sau.

