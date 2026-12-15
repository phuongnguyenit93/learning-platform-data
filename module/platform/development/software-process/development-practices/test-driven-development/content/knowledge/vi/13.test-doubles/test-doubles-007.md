# Tự viết đối tượng thay thế hoặc dùng Mockito theo nhu cầu

Trong Test-Driven Development (TDD), kiểm thử một đơn vị mã thường cần cô lập các phụ thuộc như cơ sở dữ liệu, dịch vụ thanh toán, hệ thống gửi email hoặc đồng hồ. Những phụ thuộc này có thể chậm, khó khởi tạo, không ổn định hoặc nằm ngoài phạm vi hành vi đang kiểm tra. **Test double** là đối tượng thay thế được đưa vào test để kiểm soát hoặc quan sát một phụ thuộc như vậy.

Trong Java, có hai cách thường dùng: tự viết đối tượng thay thế bằng các lớp nhỏ, hoặc dùng Mockito để tạo và cấu hình mock, stub, spy. Không có cách nào luôn tốt hơn. Hãy chọn dựa trên điều test cần chứng minh: kết quả và trạng thái, phản hồi giả lập, hay một tương tác thuộc hợp đồng.

Bài này phân biệt các loại test double, hướng dẫn tự viết stub/fake đơn giản, sử dụng Mockito với JUnit Jupiter và chỉ ra khi nào nên chọn từng cách để giữ test rõ ràng, nhanh và dễ bảo trì.

## 1. Test double giải quyết vấn đề gì?

Giả sử một dịch vụ đặt hàng cần kiểm tra tồn kho và gửi yêu cầu thanh toán. Nếu mỗi unit test đều gọi cơ sở dữ liệu và cổng thanh toán thật, test có thể:

- Chậm do khởi tạo kết nối hoặc chờ mạng.
- Phụ thuộc vào tài khoản, dữ liệu hoặc môi trường dùng chung.
- Gửi giao dịch thật hoặc tạo tác động bên ngoài ngoài ý muốn.
- Thất bại do dịch vụ bên thứ ba tạm thời không khả dụng.
- Khó tái tạo các tình huống hiếm như timeout, từ chối hoặc lỗi xác thực.

Test double cho phép kiểm soát các phụ thuộc đó. Một stub có thể luôn trả về “còn đủ hàng”; một fake repository có thể lưu dữ liệu trong bộ nhớ; một mock có thể xác minh cổng thanh toán được gọi với đúng số tiền.

Mục tiêu là cô lập câu hỏi đang kiểm tra. Nếu test cần xác minh quy tắc nghiệp vụ của OrderService, nó không nhất thiết phải kiểm tra luôn khả năng kết nối của cơ sở dữ liệu hoặc nhà cung cấp thanh toán. Những tích hợp đó cần được kiểm tra ở tầng phù hợp khác.

Không phải phụ thuộc nào cũng cần thay thế. Nếu một đối tượng nhỏ, thuần Java, nhanh và xác định, dùng implementation thật thường làm test đơn giản hơn. Chỉ thay thế những phụ thuộc làm test chậm, không ổn định, khó kiểm soát hoặc nằm ngoài phạm vi.

## 2. Phân biệt các loại test double

Các thuật ngữ thường gặp xuất phát từ cách phân loại test double trong thực hành kiểm thử. Một đối tượng cụ thể có thể mang nhiều đặc điểm, nhưng hiểu mục đích chính sẽ giúp chọn đúng công cụ.

| Loại | Mục đích | Ví dụ |
|---|---|---|
| Dummy | Được truyền vào để đáp ứng chữ ký nhưng test không sử dụng | Logger rỗng khi log không liên quan đến hành vi |
| Stub | Trả về dữ liệu hoặc kết quả được định trước | Kho hàng luôn trả về còn đủ số lượng |
| Fake | Có implementation đơn giản nhưng hoạt động được | Repository lưu dữ liệu trong Map thay cho cơ sở dữ liệu |
| Spy | Ghi nhận hoặc bọc lời gọi để quan sát tương tác | Bộ ghi nhận số lần gửi thông báo |
| Mock | Được cấu hình kỳ vọng và xác minh tương tác | Xác nhận cổng thanh toán nhận đúng số tiền |

**Stub tập trung vào câu trả lời.** Test định trước phụ thuộc sẽ phản hồi thế nào, sau đó kiểm tra kết quả của đối tượng đang thử nghiệm.

**Fake tập trung vào hành vi thay thế có thể chạy.** Fake thực hiện một phần quy tắc hoặc lưu trữ đủ dùng trong phạm vi test. Nó thường có trạng thái nội bộ và có thể được kiểm tra qua dữ liệu sau thao tác.

**Mock tập trung vào tương tác cần xác minh.** Test xác nhận một lời gọi đã xảy ra, với đối số hoặc số lần phù hợp. Chỉ xác minh tương tác khi nó là một phần của hợp đồng cần bảo vệ.

**Spy tập trung vào quan sát lời gọi.** Spy có thể bọc một đối tượng thật hoặc ghi lại các thao tác. Spy dễ làm test phụ thuộc vào chi tiết triển khai nếu dùng quá nhiều.

Trong thực tế, Mockito có thể tạo mock và spy, đồng thời cấu hình hành vi kiểu stub. Tên API của thư viện không thay thế mục đích kiểm thử: một Mockito mock được dùng để trả dữ liệu định trước có thể đang đóng vai trò stub trong test đó.

## 3. Chọn tự viết hay dùng Mockito?

Tự viết test double phù hợp khi hành vi thay thế nhỏ, dễ hiểu và có thể tái sử dụng. Mockito phù hợp khi cần tạo mock nhanh, cấu hình nhiều phản hồi hoặc xác minh tương tác.

| Tiêu chí | Tự viết stub/fake | Mockito |
|---|---|---|
| Độ phức tạp thấp | Rất phù hợp, lớp thay thế thường chỉ vài dòng | Có thể dùng, nhưng đôi khi thêm cú pháp không cần thiết |
| Trạng thái trong bộ nhớ | Fake thể hiện rõ dữ liệu và quy tắc đơn giản | Có thể mock, nhưng thường khó đọc hơn fake có trạng thái |
| Trả lời cố định | Stub viết tay dễ hiểu | when(...).thenReturn(...) ngắn gọn |
| Xác minh tương tác | Có thể dùng recording fake hoặc spy viết tay | verify(...) thuận tiện |
| Nhiều nhánh phản hồi | Có thể tạo nhiều lớp hoặc cấu hình | Dễ cấu hình theo đối số và tình huống |
| Tái sử dụng trong nhiều test | Fake/stub có tên nghiệp vụ và logic rõ | Có thể dùng helper cấu hình mock, nhưng cần tránh helper quá tổng quát |
| Phụ thuộc vào chi tiết lời gọi | Dễ kiểm soát qua API của fake | Dễ vô tình verify quá nhiều chi tiết |

Hãy ưu tiên cách đơn giản nhất mà người đọc test có thể hiểu ngay. Một fake repository mười dòng có thể rõ hơn một chuỗi when và verify dài. Ngược lại, nếu cần xác minh một tương tác cụ thể với nhiều đối số, Mockito thường giảm đáng kể mã phụ trợ.

## 4. Ví dụ xuyên suốt: dịch vụ đặt hàng phụ thuộc vào tồn kho và thanh toán

Giả sử dịch vụ đặt hàng cần:

1. Yêu cầu kho giữ số lượng sản phẩm.
2. Nếu kho từ chối, kết quả đặt hàng là REJECTED và không gửi thanh toán.
3. Nếu kho chấp nhận, dịch vụ gửi yêu cầu thanh toán và trả về ACCEPTED.

Đây là ví dụ nhỏ để minh họa test double. Một quy trình đặt hàng thực tế còn cần xử lý giao dịch, lỗi thanh toán sau khi giữ hàng, hoàn tác hoặc giải phóng giữ chỗ. Những quy tắc đó cần hợp đồng và test riêng.

Các cổng phụ thuộc:

~~~java
package com.example;

interface InventoryPort {
    boolean reserve(String sku, int quantity);
}

interface PaymentGateway {
    void charge(String customerId, long amount);
}

enum PlacementResult {
    ACCEPTED,
    REJECTED
}

record OrderRequest(
    String sku,
    int quantity,
    String customerId,
    long amount
) {}
~~~

Dịch vụ cần kiểm thử:

~~~java
package com.example;

public final class OrderService {

    private final InventoryPort inventory;
    private final PaymentGateway paymentGateway;

    public OrderService(
        InventoryPort inventory,
        PaymentGateway paymentGateway
    ) {
        this.inventory = inventory;
        this.paymentGateway = paymentGateway;
    }

    public PlacementResult place(OrderRequest request) {
        boolean reserved = inventory.reserve(
            request.sku(),
            request.quantity()
        );

        if (!reserved) {
            return PlacementResult.REJECTED;
        }

        paymentGateway.charge(
            request.customerId(),
            request.amount()
        );

        return PlacementResult.ACCEPTED;
    }
}
~~~

Constructor injection giúp test chủ động cung cấp implementation thật hoặc test double cho từng cổng. Dịch vụ không cần tự tạo kết nối cơ sở dữ liệu hay khởi tạo SDK thanh toán.

## 5. Tự viết stub khi chỉ cần phản hồi cố định

Nếu test chỉ cần mô phỏng kho từ chối hoặc chấp nhận một yêu cầu, có thể viết stub nhỏ:

~~~java
final class StubInventory implements InventoryPort {

    private final boolean reservationAccepted;

    StubInventory(boolean reservationAccepted) {
        this.reservationAccepted = reservationAccepted;
    }

    @Override
    public boolean reserve(String sku, int quantity) {
        return reservationAccepted;
    }
}
~~~

Test có thể sử dụng stub để kiểm tra kết quả:

~~~java
@Test
void rejectsOrderWhenInventoryDoesNotAcceptReservation() {
    InventoryPort inventory = new StubInventory(false);
    PaymentGateway paymentGateway = (customerId, amount) -> {};

    OrderService service = new OrderService(inventory, paymentGateway);

    PlacementResult result = service.place(
        new OrderRequest("SKU-1", 2, "customer-1", 150_000)
    );

    assertEquals(PlacementResult.REJECTED, result);
}
~~~

Lambda rỗng ở đây là một dummy implementation cho cổng thanh toán vì test này không cần sử dụng thanh toán. Nếu muốn chứng minh thanh toán không bị gọi, cần một recording fake hoặc mock có thể xác minh tương tác; một lambda rỗng không cho test biết lời gọi có xảy ra hay không.

Stub cố định rất phù hợp khi test chỉ cần một câu trả lời. Nếu kết quả cần phụ thuộc vào SKU, số lượng hoặc trạng thái được lưu, hãy cân nhắc fake thay vì thêm nhiều điều kiện vào stub.

## 6. Tự viết fake để kiểm tra trạng thái có ý nghĩa

Fake có thể mô phỏng một phần hành vi thật bằng cấu trúc dữ liệu trong bộ nhớ. Ví dụ, fake kho giữ số lượng theo SKU:

~~~java
import java.util.HashMap;
import java.util.Map;

final class InMemoryInventory implements InventoryPort {

    private final Map<String, Integer> availableBySku =
        new HashMap<>();

    InMemoryInventory(Map<String, Integer> initialStock) {
        availableBySku.putAll(initialStock);
    }

    @Override
    public boolean reserve(String sku, int quantity) {
        int available = availableBySku.getOrDefault(sku, 0);

        if (quantity <= 0 || quantity > available) {
            return false;
        }

        availableBySku.put(sku, available - quantity);
        return true;
    }

    int available(String sku) {
        return availableBySku.getOrDefault(sku, 0);
    }
}
~~~

Test xác minh trạng thái sau khi giữ hàng:

~~~java
@Test
void fakeInventoryReducesAvailableQuantityAfterReservation() {
    InMemoryInventory inventory = new InMemoryInventory(
        Map.of("SKU-1", 8)
    );

    boolean accepted = inventory.reserve("SKU-1", 3);

    assertAll(
        () -> assertTrue(accepted),
        () -> assertEquals(5, inventory.available("SKU-1"))
    );
}
~~~

Fake này có thể được dùng trong nhiều test dịch vụ mà không cần khởi động cơ sở dữ liệu. Nó thực hiện một quy tắc tối thiểu có ý nghĩa, nên cần được giữ đơn giản và có test riêng nếu logic của fake trở nên đáng kể.

Fake không chứng minh implementation repository thật hoạt động đúng. Nó chỉ giúp kiểm thử các thành phần phụ thuộc vào hợp đồng InventoryPort. Cần integration test riêng để xác minh truy vấn, giao dịch và ràng buộc dữ liệu của repository thật.

## 7. Tự viết recording fake hoặc spy để quan sát tương tác

Nếu muốn xác minh dịch vụ chỉ gửi thanh toán sau khi kho chấp nhận, có thể viết một recording fake:

~~~java
import java.util.ArrayList;
import java.util.List;

record PaymentCall(String customerId, long amount) {}

final class RecordingPaymentGateway implements PaymentGateway {

    private final List<PaymentCall> calls = new ArrayList<>();

    @Override
    public void charge(String customerId, long amount) {
        calls.add(new PaymentCall(customerId, amount));
    }

    List<PaymentCall> calls() {
        return List.copyOf(calls);
    }
}
~~~

Test thành công có thể kiểm tra kết quả và lời gọi:

~~~java
@Test
void chargesCustomerAfterInventoryReservationSucceeds() {
    InventoryPort inventory = new StubInventory(true);
    RecordingPaymentGateway payments = new RecordingPaymentGateway();
    OrderService service = new OrderService(inventory, payments);

    PlacementResult result = service.place(
        new OrderRequest("SKU-1", 2, "customer-1", 150_000)
    );

    assertAll(
        () -> assertEquals(PlacementResult.ACCEPTED, result),
        () -> assertEquals(
            List.of(new PaymentCall("customer-1", 150_000)),
            payments.calls()
        )
    );
}
~~~

Recording fake làm cho tương tác trở thành dữ liệu có thể đọc và kiểm tra. Nó hữu ích khi nhóm muốn giữ một test double thuần Java, không phụ thuộc framework mock.

Để kiểm tra nhánh từ chối, có thể dùng RecordingPaymentGateway cùng StubInventory(false) rồi xác minh danh sách lời gọi rỗng. Như vậy test chứng minh thanh toán không diễn ra khi kho từ chối.

## 8. Dùng Mockito khi cần cấu hình và xác minh nhanh

Mockito giúp tạo đối tượng thay thế mà không cần viết một lớp riêng cho từng test. Với JUnit Jupiter, extension MockitoExtension quản lý các annotation như Mock và việc khởi tạo mock.

Thêm thư viện mockito-junit-jupiter vào dependency dành cho test của dự án. Với Maven, dependency entry có dạng:

~~~xml
<dependency>
    <groupId>org.mockito</groupId>
    <artifactId>mockito-junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>
~~~

Ví dụ này giả định phiên bản Mockito đã được quản lý bởi parent POM hoặc BOM của dự án. Nếu dự án chưa quản lý phiên bản tập trung, hãy khai báo phiên bản tương thích và giữ các thành phần Mockito đồng bộ. Không đưa thư viện kiểm thử vào dependency runtime của ứng dụng.

Ví dụ test cùng nhánh kho từ chối:

~~~java
package com.example;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class OrderServiceMockitoTest {

    @Mock
    InventoryPort inventory;

    @Mock
    PaymentGateway paymentGateway;

    @InjectMocks
    OrderService service;

    @Test
    void rejectsOrderAndDoesNotChargeWhenInventoryIsInsufficient() {
        when(inventory.reserve("SKU-1", 2)).thenReturn(false);

        PlacementResult result = service.place(
            new OrderRequest("SKU-1", 2, "customer-1", 150_000)
        );

        assertEquals(PlacementResult.REJECTED, result);
        verify(inventory).reserve("SKU-1", 2);
        verifyNoInteractions(paymentGateway);
    }
}
~~~

Trong test này:

- Mock tạo các phụ thuộc giả.
- InjectMocks tạo OrderService và đưa mock vào constructor hoặc cơ chế injection phù hợp.
- when(...).thenReturn(false) định nghĩa phản hồi của kho.
- verify(...) xác nhận lời gọi thuộc hợp đồng.
- verifyNoInteractions(...) xác nhận cổng thanh toán chưa được sử dụng.

Với nhánh thành công:

~~~java
@Test
void chargesExpectedAmountWhenInventoryReservationSucceeds() {
    when(inventory.reserve("SKU-1", 2)).thenReturn(true);

    PlacementResult result = service.place(
        new OrderRequest("SKU-1", 2, "customer-1", 150_000)
    );

    assertEquals(PlacementResult.ACCEPTED, result);
    verify(paymentGateway).charge("customer-1", 150_000);
}
~~~

Mockito phù hợp khi việc cấu hình kết quả và xác minh tương tác giúp test ngắn, rõ. Nếu test bắt đầu có nhiều dòng when, verify, matcher và cấu hình lặp, hãy cân nhắc tạo fake hoặc helper có tên nghiệp vụ.

## 9. Dùng ArgumentCaptor khi cần xem đối số được gửi đi

Đôi khi test cần kiểm tra một phần của đối tượng được truyền qua cổng, chẳng hạn yêu cầu thanh toán chứa đúng mã khách hàng, số tiền và mã đơn. ArgumentCaptor cho phép lấy đối số từ lời gọi đã được xác minh.

~~~java
import org.mockito.ArgumentCaptor;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

@Test
void sendsPaymentRequestWithOrderDetails() {
    when(inventory.reserve("SKU-1", 2)).thenReturn(true);

    service.place(
        new OrderRequest("SKU-1", 2, "customer-1", 150_000)
    );

    ArgumentCaptor<String> customerCaptor =
        ArgumentCaptor.forClass(String.class);
    ArgumentCaptor<Long> amountCaptor =
        ArgumentCaptor.forClass(Long.class);

    verify(paymentGateway).charge(
        customerCaptor.capture(),
        amountCaptor.capture()
    );

    assertAll(
        () -> assertEquals("customer-1", customerCaptor.getValue()),
        () -> assertEquals(150_000L, amountCaptor.getValue())
    );
}
~~~

Trong ví dụ này, đối số của charge là một phần hợp đồng giữa dịch vụ và cổng thanh toán, nên kiểm tra có ý nghĩa. Không nên dùng captor để xác minh mọi tham số của mọi lời gọi nếu chúng không ảnh hưởng đến hành vi cần bảo vệ.

Nếu API nhận một request object, thường chỉ cần capture object đó và kiểm tra các thuộc tính nghiệp vụ quan trọng. Hãy giữ assertion tập trung vào dữ liệu mà bên nhận thực sự cần.

## 10. Xử lý phương thức void và lỗi từ phụ thuộc bằng Mockito

Với phương thức trả về void, có thể dùng doThrow(...).when(...) để mô phỏng lỗi:

~~~java
doThrow(new PaymentUnavailableException())
    .when(paymentGateway)
    .charge("customer-1", 150_000);
~~~

Sau đó gọi dịch vụ và kiểm tra cách xử lý theo hợp đồng, ví dụ ngoại lệ được truyền lên hoặc kết quả lỗi được trả về. Test cần xác minh hành vi của lớp đang thử nghiệm, không chỉ xác nhận Mockito có thể ném ngoại lệ.

Với phương thức trả về giá trị, có thể dùng:

~~~java
when(inventory.reserve("SKU-1", 2)).thenReturn(true);
when(inventory.reserve("SKU-2", 5)).thenReturn(false);
~~~

Nếu phản hồi phụ thuộc đối số, có thể dùng argument matcher hoặc thenAnswer. Tuy nhiên, matcher tổng quát có thể làm test khó hiểu. Ưu tiên cấu hình cụ thể cho tình huống đang kiểm tra.

Không nên dùng lenient() để tắt cảnh báo stubbing không cần thiết một cách đại trà. Stubbing không được sử dụng thường cho thấy test có cấu hình thừa hoặc setup chung quá rộng. Hãy xóa cấu hình không cần trước khi nới lỏng kiểm tra.

## 11. Khi nào nên dùng spy?

Spy thường được dùng khi muốn quan sát một đối tượng thật hoặc giữ phần lớn hành vi thật nhưng thay một phần nhỏ. Mockito có thể tạo spy:

~~~java
List<String> names = spy(new ArrayList<>());

names.add("Lan");

verify(names).add("Lan");
assertEquals(List.of("Lan"), names);
~~~

Trong ví dụ này, phương thức add thật vẫn chạy và Mockito đồng thời ghi nhận lời gọi. Spy có thể hữu ích khi kiểm tra một lớp cũ khó thay đổi hoặc cần quan sát một tương tác cụ thể.

Tuy nhiên, spy làm test phụ thuộc nhiều hơn vào cách đối tượng hoạt động bên trong. Khi cấu trúc thay đổi, test có thể thất bại dù kết quả công khai vẫn đúng. Nếu cần thay toàn bộ phụ thuộc, dùng mock hoặc fake thường rõ hơn.

Lưu ý rằng khi stubbing spy, biểu thức when(spy.someMethod()).thenReturn(...) có thể gọi phương thức thật ngay trong lúc cấu hình. Với phương thức có tác động phụ hoặc không thể gọi an toàn, dùng dạng doReturn(...).when(spy).someMethod() nếu thật sự cần. Hãy hạn chế spy và tránh dùng nó để kiểm thử phương thức private.

## 12. Tránh mock quá mức và kiểm thử chi tiết triển khai

Một test có thể dùng rất nhiều mock và verify mọi lời gọi nội bộ. Khi đó, chỉ cần đổi thứ tự gọi hoặc tách một phương thức, test đã thất bại dù hành vi bên ngoài không thay đổi.

Ví dụ, nếu hợp đồng chỉ yêu cầu đơn hàng được xác nhận khi thanh toán thành công, test thường nên kiểm tra trạng thái đơn hàng. Không nhất thiết phải xác minh mọi helper được gọi đúng một lần, trừ khi số lần gọi là một yêu cầu có ý nghĩa như không được thu tiền hai lần.

Một số dấu hiệu mock quá mức:

- Test tạo mock cho các đối tượng thuần dữ liệu hoặc class đơn giản.
- Hầu hết assertion là verify(...) thay vì kết quả nghiệp vụ.
- Test phải stub rất nhiều phương thức chỉ để thực hiện một hành vi nhỏ.
- Thay đổi cấu trúc nội bộ làm test đỏ dù API và kết quả không đổi.
- Setup mock dài hơn phần hành động được kiểm tra.
- Test dùng verifyNoMoreInteractions ở mọi nơi dù các tương tác còn lại không thuộc hợp đồng.

Hãy đặt mock tại ranh giới phụ thuộc và kiểm tra những tương tác có ý nghĩa. Với logic thuần, dùng đối tượng thật. Với trạng thái đơn giản, cân nhắc fake. Với kết quả dễ xác định, dùng stub. Chỉ verify khi tương tác là điều bên gọi hoặc hệ thống bên ngoài cần dựa vào.

## 13. Không để test double che giấu lỗi tích hợp

Một unit test dùng fake repository có thể chứng minh dịch vụ áp dụng đúng quy tắc. Nó không chứng minh repository thật lưu dữ liệu chính xác. Một mock cổng thanh toán có thể xác minh dịch vụ gửi đúng số tiền. Nó không chứng minh nhà cung cấp thanh toán chấp nhận giao dịch.

Vì vậy, hãy phân tầng kiểm thử:

| Tầng | Đối tượng phụ thuộc | Điều cần xác minh |
|---|---|---|
| Unit test | Stub, fake, mock hoặc đối tượng thật đơn giản | Quy tắc và hành vi của một thành phần |
| Integration test | Cơ sở dữ liệu, adapter hoặc broker thật trong môi trường kiểm soát | Cấu hình, truy vấn, giao dịch và giao tiếp thực |
| Contract test | Hợp đồng giữa bên cung cấp và bên sử dụng | Schema, mã phản hồi, phiên bản và khả năng tương thích |
| End-to-end test | Hệ thống gần với môi trường sử dụng thực | Luồng nghiệp vụ xuyên qua nhiều thành phần |

Không cần thay thế toàn bộ test double bằng môi trường thật. Mỗi tầng có mục tiêu khác nhau. Unit test nhanh giúp phản hồi trong vòng Red–Green–Refactor; integration test xác minh các ranh giới mà fake không thể chứng minh.

## 14. Tổ chức test double để dễ bảo trì

Khi test double được dùng ở nhiều test, có thể đặt chúng trong thư mục test support hoặc package kiểm thử phù hợp. Một số nguyên tắc hữu ích:

- Đặt tên thể hiện vai trò như InMemoryInventory, StubExchangeRateProvider, RecordingNotifier.
- Giữ fake nhỏ và chỉ triển khai phần hợp đồng mà test cần.
- Không thêm logic nghiệp vụ phức tạp vào fake nếu logic đó không được kiểm tra.
- Tạo trạng thái mới cho mỗi test để tránh rò rỉ dữ liệu.
- Không chia sẻ mock mutable giữa các test.
- Đặt helper cấu hình Mockito gần test sử dụng nếu chỉ dùng một lần.
- Nếu có bộ cấu hình lặp lại, tạo factory có tên nghiệp vụ và giữ đối số quan trọng hiển thị.

Nếu fake trở nên phức tạp gần bằng implementation thật, cần xem xét dùng implementation thật trong integration test hoặc tách hợp đồng nhỏ hơn. Fake không nên trở thành một hệ thống thứ hai cần bảo trì độc lập.

## 15. Quy trình chọn test double trong TDD

Khi một test cần thay thế phụ thuộc, hãy làm theo các bước:

1. Xác định hành vi của lớp đang kiểm tra và phụ thuộc nào nằm ngoài phạm vi.
2. Xem phụ thuộc có thể dùng thật trong test một cách nhanh, ổn định và an toàn không.
3. Nếu chỉ cần một câu trả lời cố định, viết stub hoặc dùng Mockito stubbing.
4. Nếu cần trạng thái và hành vi đơn giản trong bộ nhớ, viết fake.
5. Nếu cần xác minh một tương tác thuộc hợp đồng, dùng recording fake hoặc Mockito verify.
6. Nếu chỉ cần một đối tượng không được sử dụng để đáp ứng chữ ký, dùng dummy đơn giản.
7. Chỉ dùng spy khi cần quan sát hoặc bọc một đối tượng thật và không có ranh giới thay thế phù hợp hơn.
8. Giữ test tập trung vào kết quả nghiệp vụ và chạy lại sau mỗi thay đổi.
9. Bổ sung integration/contract test cho các phụ thuộc thật mà unit test đã thay thế.

~~~mermaid
flowchart TD
    A["Test cần xử lý một phụ thuộc"] --> B{"Có thể dùng implementation thật an toàn và nhanh?"}
    B -- "Có" --> C["Dùng đối tượng thật"]
    B -- "Không" --> D{"Cần kiểm tra điều gì?"}
    D -- "Phản hồi cố định" --> E["Stub hoặc Mockito stubbing"]
    D -- "Trạng thái đơn giản" --> F["Fake viết tay"]
    D -- "Tương tác thuộc hợp đồng" --> G["Recording fake hoặc Mockito verify"]
    D -- "Đối tượng không được dùng" --> H["Dummy"]
    D -- "Quan sát đối tượng thật" --> I["Spy, dùng có giới hạn"]
    C --> J["Kiểm tra hành vi và hậu điều kiện"]
    E --> J
    F --> J
    G --> J
    H --> J
    I --> J
    J --> K["Bổ sung test tích hợp cho ranh giới thật"]
~~~

## 16. Những sai lầm thường gặp

**Mock mọi phụ thuộc theo thói quen.** Điều này làm test dài và khó đọc. Hãy dùng implementation thật cho đối tượng đơn giản, fake cho trạng thái trong bộ nhớ và mock cho tương tác cần xác minh.

**Dùng mock để kiểm tra chính mock.** Nếu mock được cấu hình trả về 100 rồi test xác nhận nhận 100, test chỉ xác nhận cấu hình Mockito. Hãy gọi lớp production đang cần kiểm tra và xác minh kết quả của nó.

**Fake mô phỏng quá nhiều hệ thống.** Một fake repository có hàng loạt quy tắc và xử lý cạnh tranh phức tạp có thể trở thành implementation thứ hai. Giữ fake ở mức tối thiểu và kiểm thử phần logic thật bằng integration test.

**Verify mọi lời gọi.** Xác minh các phương thức nội bộ làm test dễ vỡ. Chỉ kiểm tra tương tác là một phần của hợp đồng hoặc có tác động bên ngoài cần bảo vệ.

**Dùng spy cho lớp có nhiều tác động phụ.** Spy vẫn chạy phần lớn mã thật, nên test có thể gọi mạng, ghi file hoặc thay đổi trạng thái ngoài dự kiến. Hãy cô lập ranh giới trước khi dùng spy.

**Chia sẻ test double có trạng thái.** Một test làm thay đổi fake có thể ảnh hưởng test sau. Tạo instance mới cho từng test hoặc reset rõ ràng nếu có lý do dùng chung.

**Bỏ qua kiểm thử tích hợp.** Unit test với mock không chứng minh database hoặc dịch vụ thật hoạt động. Bổ sung test ở tầng phù hợp cho các ranh giới quan trọng.

**Stubbing quá rộng hoặc không dùng đến.** Cấu hình nhiều phản hồi không được test sử dụng khiến setup khó hiểu. Chỉ giữ stubbing phục vụ hành vi đang kiểm tra.

## 17. Checklist chọn giữa tự viết và Mockito

Trước khi hoàn thành test, hãy kiểm tra:

- [ ] Phụ thuộc được thay thế vì có lý do rõ ràng.
- [ ] Đối tượng thật được dùng nếu nó nhanh, ổn định và an toàn.
- [ ] Stub chỉ cung cấp phản hồi cần thiết.
- [ ] Fake có hành vi nhỏ, xác định và có tên thể hiện mục đích.
- [ ] Recording fake hoặc mock chỉ xác minh tương tác thuộc hợp đồng.
- [ ] Spy chỉ được dùng khi cần quan sát đối tượng thật.
- [ ] Test gọi implementation production đang cần kiểm tra.
- [ ] Expected result được xác định độc lập với test double.
- [ ] Setup không chứa stubbing thừa.
- [ ] Test double có trạng thái không bị chia sẻ ngoài ý muốn.
- [ ] Test vẫn tập trung vào kết quả nghiệp vụ, không phụ thuộc chi tiết nội bộ.
- [ ] Các ranh giới thật có integration hoặc contract test phù hợp.

Tự viết test double và dùng Mockito là hai công cụ bổ sung cho nhau. Một fake nhỏ có thể làm test dễ hiểu hơn khi cần mô phỏng trạng thái; Mockito có thể làm test gọn hơn khi cần định trước phản hồi hoặc xác minh tương tác. Hãy bắt đầu từ câu hỏi test cần chứng minh, chọn đúng loại thay thế, giữ setup tối thiểu và bảo vệ các tích hợp thật ở tầng kiểm thử phù hợp. Nhờ vậy, các vòng Red–Green–Refactor có phản hồi nhanh mà vẫn giữ được niềm tin vào hành vi của hệ thống.

