# Kiểm tra giá trị, trạng thái và tác dụng phụ qua ranh giới công khai

Trong Test-Driven Development (TDD), một kiểm thử có giá trị khi nó xác nhận điều mà người dùng hoặc thành phần gọi có thể quan sát và dựa vào. Assertion (khẳng định kiểm thử) là phép kiểm tra biến kết quả mong đợi thành điều kiện có thể chạy tự động. Khi kiểm thử một nghiệp vụ, thường cần xác nhận ba nhóm kết quả: **giá trị trả về**, **trạng thái được tạo hoặc thay đổi**, và **tác dụng phụ tại các ranh giới bên ngoài**.

Ví dụ, khi đặt hàng thành công, chỉ kiểm tra tổng tiền trả về có thể chưa đủ. Hệ thống còn phải lưu đơn hàng ở trạng thái đúng và phát sự kiện xác nhận đơn hàng. Ngược lại, nếu thanh toán bị từ chối, đơn hàng không được lưu ở trạng thái đã xác nhận và không được phát sự kiện `OrderPlaced`. Những điều này có thể được kiểm tra qua API nghiệp vụ và các cổng mà hệ thống sử dụng, mà không cần đọc biến private hoặc gọi helper nội bộ.

## Assertion và ranh giới công khai

Một assertion so sánh kết quả thực tế với tiêu chí mong đợi hoặc xác nhận một điều kiện phải đúng. Trong JUnit 5, các assertion thường dùng gồm `assertEquals`, `assertTrue`, `assertFalse`, `assertNull`, `assertNotNull`, `assertThrows`, `assertIterableEquals` và `assertAll`.

Ranh giới công khai không đồng nghĩa với mọi phương thức Java có modifier `public`. Đó là hợp đồng mà một thành phần cung cấp cho người sử dụng nó: use case, API nghiệp vụ, phương thức miền, cổng truy cập dữ liệu, cổng thanh toán, sự kiện hoặc endpoint. Một phương thức package-private có thể là API phù hợp trong phạm vi module; một phương thức `public` chỉ được tạo để test gọi helper nội bộ vẫn có thể là thiết kế sai.

Khi viết assertion, hãy hỏi: “Một thành phần khác có quyền dựa vào kết quả hoặc tương tác này không?” Nếu câu trả lời là có, đó có thể là hành vi cần kiểm thử. Nếu chỉ có mã nội bộ biết đến một biến tạm, thứ tự gọi helper hoặc cấu trúc map private, đó thường không phải điều cần khóa chặt trong kiểm thử nghiệp vụ.

## Ba nhóm kết quả cần xác nhận

| Nhóm | Câu hỏi | Ví dụ |
|---|---|---|
| Giá trị | API trả về kết quả nào? | Phí giao hàng bằng `0` khi đơn hàng đạt ngưỡng miễn phí. |
| Trạng thái | Sau thao tác, dữ liệu hoặc trạng thái có thể quan sát ra sao? | Đơn hàng được lưu với trạng thái `CONFIRMED`. |
| Tác dụng phụ | Hệ thống đã gửi yêu cầu hoặc phát sự kiện nào qua ranh giới? | Gửi yêu cầu ủy quyền thanh toán và phát `OrderPlaced` sau khi lưu thành công. |

Một kiểm thử có thể cần cả ba nhóm. Tuy nhiên, không phải lúc nào cũng cần assertion cho mọi nhóm trong mọi test. Hãy chọn những điều kiện thể hiện hợp đồng của tình huống đang kiểm tra. Nếu một kết quả trả về đã bao hàm trạng thái mà bên gọi cần biết, không cần lặp lại cùng thông tin qua một getter nội bộ.

## Ví dụ xuyên suốt: đặt hàng và xác nhận thanh toán

Giả sử nghiệp vụ có hợp đồng sau:

- Một yêu cầu đặt hàng phải có mã đơn, mã khách hàng và ít nhất một dòng hàng hợp lệ.
- Tổng đơn hàng bằng tổng `đơn giá × số lượng` của các dòng hàng.
- Hệ thống gửi yêu cầu ủy quyền thanh toán với đúng mã đơn và tổng tiền.
- Chỉ khi thanh toán được chấp thuận, hệ thống mới lưu đơn hàng ở trạng thái `CONFIRMED` và phát sự kiện `OrderPlaced`.
- Nếu thanh toán bị từ chối, thao tác phát sinh lỗi nghiệp vụ; đơn hàng không được lưu ở trạng thái đã xác nhận và không phát sự kiện.
- Đầu vào không hợp lệ bị từ chối trước khi gọi cổng thanh toán.

Đây là hợp đồng minh họa. Hệ thống thực tế có thể cần trạng thái `PENDING`, giao dịch outbox hoặc quy trình thanh toán bất đồng bộ. Khi đó, expected phải phản ánh hợp đồng đã được thống nhất.

### Các kiểu dữ liệu và cổng phụ thuộc

Ví dụ dùng Java 17 và JUnit 5. Các kiểu sau tạo nên API và những ranh giới mà dịch vụ cần sử dụng:

```java
import java.util.List;
import java.util.Optional;

enum OrderStatus {
    CONFIRMED
}

record OrderLine(String sku, int quantity, int unitPrice) {
    int lineTotal() {
        return quantity * unitPrice;
    }
}

record PlaceOrderCommand(
        String orderId,
        String customerId,
        List<OrderLine> lines
) {}

record PaymentRequest(String orderId, int amount) {}

record PaymentResult(boolean approved, String authorizationCode) {}

record Order(
        String id,
        String customerId,
        int total,
        OrderStatus status
) {}

record OrderPlaced(String orderId, int total) {}

interface PaymentGateway {
    PaymentResult authorize(PaymentRequest request);
}

interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(String id);
}

interface EventPublisher {
    void publish(OrderPlaced event);
}
```

Các interface là cổng (port) ở ranh giới giữa nghiệp vụ và hạ tầng. `OrderService` không cần biết thanh toán được thực hiện qua HTTP hay SDK nào, dữ liệu được lưu bằng SQL hay kho dữ liệu khác, hoặc sự kiện được gửi qua message broker nào. Điều quan trọng với dịch vụ là hợp đồng của các cổng.

### Dịch vụ nghiệp vụ

```java
final class PaymentDeclinedException extends RuntimeException {
    PaymentDeclinedException(String orderId) {
        super("Payment was declined for order " + orderId);
    }
}

final class OrderService {
    private final PaymentGateway paymentGateway;
    private final OrderRepository repository;
    private final EventPublisher eventPublisher;

    OrderService(
            PaymentGateway paymentGateway,
            OrderRepository repository,
            EventPublisher eventPublisher
    ) {
        this.paymentGateway = paymentGateway;
        this.repository = repository;
        this.eventPublisher = eventPublisher;
    }

    Order placeOrder(PlaceOrderCommand command) {
        validate(command);

        int total = command.lines().stream()
                .mapToInt(OrderLine::lineTotal)
                .sum();

        PaymentResult payment = paymentGateway.authorize(
                new PaymentRequest(command.orderId(), total)
        );

        if (!payment.approved()) {
            throw new PaymentDeclinedException(command.orderId());
        }

        Order order = new Order(
                command.orderId(),
                command.customerId(),
                total,
                OrderStatus.CONFIRMED
        );

        repository.save(order);
        eventPublisher.publish(new OrderPlaced(order.id(), order.total()));
        return order;
    }

    private void validate(PlaceOrderCommand command) {
        if (command == null
                || command.orderId() == null
                || command.orderId().isBlank()
                || command.customerId() == null
                || command.customerId().isBlank()
                || command.lines() == null
                || command.lines().isEmpty()) {
            throw new IllegalArgumentException("Invalid order command");
        }

        boolean invalidLine = command.lines().stream().anyMatch(line ->
                line == null
                        || line.sku() == null
                        || line.sku().isBlank()
                        || line.quantity() <= 0
                        || line.unitPrice() < 0
        );

        if (invalidLine) {
            throw new IllegalArgumentException("Invalid order line");
        }
    }
}
```

Trong ví dụ, `placeOrder` là API nghiệp vụ. Phương thức `validate` là chi tiết nội bộ nên được giữ private. Kiểm thử sẽ quan sát kết quả trả về, repository và event publisher qua các hợp đồng của chúng.

## Dùng fake và recording double để quan sát trạng thái, tác dụng phụ

Một fake là triển khai đơn giản có thể hoạt động trong kiểm thử, còn recording test double ghi lại những yêu cầu hoặc sự kiện đã nhận để assertion kiểm tra. Chúng giúp kiểm thử nhanh và tái lập mà không cần kết nối cơ sở dữ liệu, cổng thanh toán hoặc message broker thật.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;

class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> orders = new HashMap<>();

    @Override
    public void save(Order order) {
        orders.put(order.id(), order);
    }

    @Override
    public Optional<Order> findById(String id) {
        return Optional.ofNullable(orders.get(id));
    }
}

final class RecordingPaymentGateway implements PaymentGateway {
    private final List<PaymentRequest> requests = new ArrayList<>();
    private final PaymentResult result;

    RecordingPaymentGateway(PaymentResult result) {
        this.result = result;
    }

    @Override
    public PaymentResult authorize(PaymentRequest request) {
        requests.add(request);
        return result;
    }

    List<PaymentRequest> requests() {
        return List.copyOf(requests);
    }
}

final class RecordingEventPublisher implements EventPublisher {
    private final List<OrderPlaced> events = new ArrayList<>();

    @Override
    public void publish(OrderPlaced event) {
        events.add(event);
    }

    List<OrderPlaced> events() {
        return List.copyOf(events);
    }
}
```

`InMemoryOrderRepository.findById` là cách quan sát trạng thái qua API repository. Kiểm thử không đọc trực tiếp map `orders`. `RecordingPaymentGateway.requests()` và `RecordingEventPublisher.events()` cung cấp bản ghi về các tương tác tại ranh giới. Chúng là bề mặt quan sát được thiết kế cho test double, không phải getter được thêm vào lớp sản phẩm chỉ để kiểm thử.

### Kiểm tra giá trị, trạng thái và tác dụng phụ khi thành công

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class OrderServiceTest {
    @Test
    void confirmsOrderAndPublishesEventAfterApprovedPayment() {
        InMemoryOrderRepository repository = new InMemoryOrderRepository();
        RecordingPaymentGateway paymentGateway = new RecordingPaymentGateway(
                new PaymentResult(true, "AUTH-123")
        );
        RecordingEventPublisher eventPublisher = new RecordingEventPublisher();
        OrderService service = new OrderService(
                paymentGateway,
                repository,
                eventPublisher
        );

        PlaceOrderCommand command = new PlaceOrderCommand(
                "O-100",
                "C-10",
                List.of(new OrderLine("SKU-1", 2, 100_000))
        );

        Order actual = service.placeOrder(command);
        Order expected = new Order(
                "O-100",
                "C-10",
                200_000,
                OrderStatus.CONFIRMED
        );

        assertEquals(expected, actual);
        assertEquals(Optional.of(expected), repository.findById("O-100"));
        assertEquals(
                List.of(new PaymentRequest("O-100", 200_000)),
                paymentGateway.requests()
        );
        assertEquals(
                List.of(new OrderPlaced("O-100", 200_000)),
                eventPublisher.events()
        );
    }
}
```

Kiểm thử này xác nhận bốn điều có ý nghĩa:

1. API trả về đơn hàng đúng mã, khách hàng, tổng tiền và trạng thái.
2. Repository có thể tìm lại đơn hàng đã lưu.
3. Cổng thanh toán nhận đúng mã đơn và số tiền.
4. Sự kiện `OrderPlaced` được phát với dữ liệu đúng.

Đây là một kiểm thử đơn vị ở cấp dịch vụ với các phụ thuộc được thay bằng test double. Nó chứng minh dịch vụ phối hợp đúng theo các hợp đồng đã mô phỏng. Nó chưa chứng minh database adapter ghi dữ liệu đúng hoặc message broker chuyển sự kiện thành công; các hành vi đó cần kiểm thử tích hợp riêng.

## Kiểm tra trạng thái khi nghiệp vụ thất bại

Một kiểm thử không chỉ xác nhận điều xảy ra. Nó cũng cần xác nhận những tác dụng phụ không được phép xảy ra. Nếu thanh toán bị từ chối, hệ thống không được lưu đơn hàng đã xác nhận và không được phát sự kiện `OrderPlaced`.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class OrderServiceFailureTest {
    @Test
    void doesNotSaveOrPublishWhenPaymentIsDeclined() {
        InMemoryOrderRepository repository = new InMemoryOrderRepository();
        RecordingPaymentGateway paymentGateway = new RecordingPaymentGateway(
                new PaymentResult(false, null)
        );
        RecordingEventPublisher eventPublisher = new RecordingEventPublisher();
        OrderService service = new OrderService(
                paymentGateway,
                repository,
                eventPublisher
        );

        PlaceOrderCommand command = new PlaceOrderCommand(
                "O-101",
                "C-10",
                List.of(new OrderLine("SKU-1", 1, 200_000))
        );

        assertThrows(
                PaymentDeclinedException.class,
                () -> service.placeOrder(command)
        );

        assertEquals(Optional.empty(), repository.findById("O-101"));
        assertEquals(List.of(), eventPublisher.events());
        assertEquals(
                List.of(new PaymentRequest("O-101", 200_000)),
                paymentGateway.requests()
        );
    }
}
```

`assertThrows` xác nhận lỗi nghiệp vụ đúng loại. Các assertion tiếp theo xác nhận repository không có đơn hàng và event publisher không nhận sự kiện. Kiểm thử vẫn xác nhận cổng thanh toán đã được gọi đúng một lần với số tiền cần thiết. Đây là cách kiểm tra cả kết quả lỗi lẫn các tác dụng phụ có hoặc không được phép.

### Kiểm tra đầu vào không hợp lệ trước khi gọi phụ thuộc

```java
@Test
void rejectsInvalidLineWithoutCallingPaymentGateway() {
    InMemoryOrderRepository repository = new InMemoryOrderRepository();
    RecordingPaymentGateway paymentGateway = new RecordingPaymentGateway(
            new PaymentResult(true, "AUTH-123")
    );
    RecordingEventPublisher eventPublisher = new RecordingEventPublisher();
    OrderService service = new OrderService(
            paymentGateway,
            repository,
            eventPublisher
    );

    PlaceOrderCommand command = new PlaceOrderCommand(
            "O-102",
            "C-10",
            List.of(new OrderLine("SKU-1", 0, 200_000))
    );

    assertThrows(
            IllegalArgumentException.class,
            () -> service.placeOrder(command)
    );

    assertEquals(List.of(), paymentGateway.requests());
    assertEquals(Optional.empty(), repository.findById("O-102"));
    assertEquals(List.of(), eventPublisher.events());
}
```

Ở đây, việc không gọi `PaymentGateway` là một phần của hợp đồng: dữ liệu không hợp lệ phải bị chặn trước khi tạo tác dụng phụ thanh toán. Assertion trên recording gateway là kiểm tra tương tác tại ranh giới nghiệp vụ, không phải kiểm tra thứ tự gọi helper private.

## Chọn assertion phù hợp

JUnit có nhiều assertion. Chọn loại làm cho ý định kiểm thử rõ ràng và thông báo lỗi hữu ích.

| Assertion | Mục đích | Ví dụ |
|---|---|---|
| `assertEquals(expected, actual)` | So sánh giá trị hoặc đối tượng. | `assertEquals(200_000, order.total())` |
| `assertTrue(condition)` | Xác nhận điều kiện phải đúng. | `assertTrue(order.status() == OrderStatus.CONFIRMED)` |
| `assertFalse(condition)` | Xác nhận điều kiện phải sai. | `assertFalse(repository.findById("O-1").isPresent())` |
| `assertNull(actual)` / `assertNotNull(actual)` | Kiểm tra null khi null thuộc hợp đồng. | `assertNotNull(response)` |
| `assertThrows(Type.class, executable)` | Xác nhận thao tác phát sinh ngoại lệ mong đợi. | `assertThrows(PaymentDeclinedException.class, action)` |
| `assertIterableEquals(expected, actual)` | So sánh nội dung và thứ tự iterable. | So sánh danh sách sự kiện theo thứ tự được cam kết. |
| `assertAll(...)` | Chạy nhiều assertion độc lập và báo tất cả lỗi. | Kiểm tra nhiều trường của một kết quả. |

Với `assertEquals`, tham số đầu là expected và tham số thứ hai là actual. Viết theo thứ tự này giúp người đọc và báo cáo JUnit nhất quán. Với đối tượng, equality cần phản ánh điều cần so sánh; `record` của Java có equality theo thành phần, còn lớp thông thường có thể cần triển khai `equals`/`hashCode` hoặc kiểm tra từng trường qua API.

### Dùng `assertAll` cho nhiều thuộc tính độc lập

```java
assertAll(
        () -> assertEquals("O-100", order.id()),
        () -> assertEquals("C-10", order.customerId()),
        () -> assertEquals(200_000, order.total()),
        () -> assertEquals(OrderStatus.CONFIRMED, order.status())
);
```

`assertAll` chạy các assertion trong nhóm và tổng hợp những lỗi độc lập, giúp báo cáo cho biết nhiều thuộc tính sai trong cùng một lần chạy. Chỉ nhóm các kiểm tra không phụ thuộc nhau. Nếu assertion thứ hai chỉ có ý nghĩa khi assertion đầu tiên đã đạt, nên tách hoặc kiểm tra điều kiện tiên quyết trước.

### Kiểm tra ngoại lệ và thông tin lỗi

Khi loại ngoại lệ là một phần hợp đồng, `assertThrows` là đủ. Nếu mã lỗi hoặc thông tin cụ thể cũng là cam kết với bên gọi, có thể kiểm tra thêm:

```java
PaymentDeclinedException error = assertThrows(
        PaymentDeclinedException.class,
        () -> service.placeOrder(command)
);

assertEquals(
        "Payment was declined for order O-101",
        error.getMessage()
);
```

Không nên kiểm tra toàn bộ thông điệp nếu nó chỉ dành cho log nội bộ và có thể thay đổi. Kiểm tra phần cần thiết để người gọi xử lý lỗi; tránh làm test phụ thuộc vào câu chữ không thuộc hợp đồng.

## Kiểm tra tác dụng phụ bằng Mockito

Recording fake phù hợp khi muốn quan sát dữ liệu được gửi qua cổng. Mockito hữu ích khi cần xác minh một tương tác cụ thể hoặc số lần gọi. Ví dụ, với một `PaymentGateway` được mock:

```java
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

import static org.mockito.ArgumentMatchers.any;

// Sau khi gọi service với đầu vào không hợp lệ:
verify(paymentGateway, never()).authorize(any());
```

Hoặc sau khi đặt hàng thành công:

```java
verify(paymentGateway).authorize(new PaymentRequest("O-100", 200_000));
verify(eventPublisher).publish(new OrderPlaced("O-100", 200_000));
```

Những assertion này phù hợp nếu việc gửi yêu cầu thanh toán và phát sự kiện là một phần hợp đồng. Đừng xác minh mọi lời gọi hoặc thứ tự helper nội bộ. Ví dụ, nếu `OrderService` gọi `calculateTotal()` rồi `validate()` hay ngược lại nhưng bên gọi không quan sát được thứ tự đó, test không nên khóa chặt nó.

Một quy tắc hữu ích là ưu tiên kiểm tra trạng thái/kết quả khi chúng đủ để chứng minh hành vi, và xác minh tương tác khi chính lời gọi hoặc việc không gọi có ý nghĩa. Nếu kiểm tra cả kết quả lẫn tương tác, mỗi assertion cần bổ sung một góc nhìn thực sự có giá trị.

## Kiểm tra thứ tự tác dụng phụ khi thứ tự là hợp đồng

Không phải thứ tự nào cũng là chi tiết nội bộ. Trong ví dụ đặt hàng, yêu cầu nêu rõ đơn hàng phải được lưu trước khi phát sự kiện `OrderPlaced`. Nếu sự kiện được phát trước rồi thao tác lưu thất bại, người tiêu thụ sự kiện có thể tin rằng đơn hàng đã tồn tại trong khi thực tế chưa được lưu.

Có thể dùng một recording double chung để lưu thứ tự sự kiện tại hai cổng:

```java
List<String> timeline = new ArrayList<>();

OrderRepository repository = new InMemoryOrderRepository() {
    @Override
    public void save(Order order) {
        super.save(order);
        timeline.add("saved");
    }
};

EventPublisher publisher = event -> timeline.add("published");
```

Trong mã thực tế, nếu cần dùng cách này, `InMemoryOrderRepository` có thể được thiết kế không `final` hoặc dùng một fake riêng triển khai interface. Sau khi gọi API đặt hàng, assertion có thể là:

```java
assertEquals(List.of("saved", "published"), timeline);
```

Chỉ kiểm tra thứ tự khi yêu cầu hoặc hợp đồng tích hợp thực sự phụ thuộc vào nó. Nếu thứ tự gọi hai helper nội bộ có thể thay đổi mà không ảnh hưởng kết quả, kiểm tra thứ tự đó làm test mong manh.

Với hệ thống phân tán, lưu dữ liệu và phát sự kiện thường không thể được bảo đảm nguyên tử chỉ bằng hai lời gọi tuần tự. Pattern transactional outbox hoặc cơ chế tương đương có thể cần thiết. Kiểm thử đơn vị xác nhận quyết định của dịch vụ; kiểm thử tích hợp cần xác nhận giao dịch và outbox thật bảo đảm sự kiện không bị mất hoặc phát sai trạng thái.

## Trạng thái nên được quan sát qua hợp đồng

Trạng thái có thể nằm trong bộ nhớ, cơ sở dữ liệu, aggregate, session hoặc một hệ thống bên ngoài. Hãy chọn ranh giới phù hợp để xác nhận:

- Với aggregate miền, đọc trạng thái qua phương thức hoặc thuộc tính công khai của aggregate.
- Với dữ liệu đã lưu, truy vấn qua repository hoặc API đọc được hỗ trợ.
- Với trạng thái của quy trình, quan sát trạng thái nghiệp vụ như `PENDING`, `CONFIRMED`, `CANCELLED`.
- Với trạng thái bên ngoài, dùng API của adapter hoặc kiểm thử tích hợp với dịch vụ thử nghiệm.

Không dùng reflection để đọc trường private chỉ vì không có getter. Nếu trạng thái đó quan trọng với bên gọi, cân nhắc đưa nó vào kết quả hoặc API đọc có ý nghĩa. Nếu trạng thái chỉ là chi tiết tạm thời, không cần assertion trực tiếp; kiểm tra kết quả cuối cùng mà nó tạo ra.

Một số hành vi không thể quan sát đồng bộ ngay sau lời gọi. Ví dụ, hệ thống gửi lệnh vào hàng đợi và worker xử lý sau. Khi đó, kiểm thử có thể quan sát thông điệp đã được gửi tại publisher, sau đó dùng kiểm thử tích hợp hoặc kiểm thử chấp nhận để xác nhận worker cập nhật trạng thái. Không nên thêm `sleep` tùy tiện để chờ; dùng cơ chế đồng bộ hoặc chờ điều kiện có timeout phù hợp với framework.

## Tránh assertion yếu và assertion gắn với chi tiết nội bộ

Assertion yếu có thể khiến kiểm thử xanh dù hành vi sai:

```java
assertNotNull(service.placeOrder(command));
```

Nếu hợp đồng yêu cầu đúng tổng tiền, trạng thái và tác dụng phụ, chỉ kiểm tra khác `null` không đủ. Hãy xác nhận những kết quả quan trọng:

```java
Order order = service.placeOrder(command);

assertEquals(200_000, order.total());
assertEquals(OrderStatus.CONFIRMED, order.status());
```

Ngược lại, assertion quá chi tiết có thể khóa chặt cách triển khai:

```java
assertEquals("validate", invocationLog.get(0));
assertEquals("calculate", invocationLog.get(1));
assertEquals("map", invocationLog.get(2));
```

Nếu thứ tự này không thuộc hợp đồng, việc thay đổi cấu trúc sẽ làm test hỏng mà không có lỗi nghiệp vụ. Hãy xác nhận kết quả trả về, trạng thái đã lưu hoặc tác dụng phụ thực sự quan trọng.

Các lỗi thường gặp khác:

- **Chỉ kiểm tra giá trị trả về:** bỏ qua trạng thái đã lưu hoặc sự kiện cần phát.
- **Chỉ kiểm tra tương tác:** xác nhận phương thức đã được gọi nhưng không xác nhận dữ liệu đúng hoặc trạng thái cuối cùng.
- **Kiểm tra private field bằng reflection:** làm test phụ thuộc cấu trúc và gây khó refactor.
- **Xác minh quá nhiều lời gọi:** biến test thành bản sao của implementation.
- **Dùng mock cho mọi đối tượng:** làm setup phức tạp và có thể mô phỏng sai hành vi của phụ thuộc. Dùng object thật cho value object và fake/stub cho ranh giới cần điều khiển.
- **Bỏ kiểm tra trường hợp không xảy ra:** lỗi nghiệp vụ thường nằm ở việc một tác dụng phụ vẫn xảy ra khi điều kiện không cho phép.
- **Không phân biệt fake với tích hợp thật:** fake repository không chứng minh SQL, transaction hoặc mapping của database adapter đúng.
- **Kiểm tra thông điệp nội bộ không ổn định:** chỉ xác nhận thông tin lỗi mà người gọi thực sự cần dựa vào.

## Phân chia kiểm thử theo cấp

Assertion qua ranh giới công khai được dùng ở nhiều cấp kiểm thử, nhưng loại bằng chứng khác nhau:

| Cấp | Ranh giới quan sát | Điều được xác nhận |
|---|---|---|
| Unit test | API của lớp/use case và test double của các cổng. | Quyết định nghiệp vụ, giá trị, trạng thái mô phỏng và tương tác theo hợp đồng. |
| Integration test | Adapter thật, database thử nghiệm, message broker hoặc dịch vụ sandbox. | Mapping, transaction, serialization, cấu hình và giao tiếp thực tế. |
| Contract test | API hoặc thông điệp giữa consumer và provider. | Cấu trúc và ngữ nghĩa của hợp đồng tích hợp. |
| Acceptance/end-to-end | Luồng nghiệp vụ từ góc nhìn người dùng. | Kết quả và tác dụng phụ xuyên nhiều thành phần trong hành trình quan trọng. |

Không cần đưa mọi kiểm tra vào một kiểm thử đầu cuối. Dùng unit test để phản hồi nhanh, integration test để xác nhận adapter và contract test để bảo vệ giao tiếp. Giữ một số luồng đầu cuối có giá trị cao để xác nhận các thành phần phối hợp đúng trong môi trường gần thực tế.

## Quy trình viết assertion trong vòng TDD

1. **Mô tả hành vi qua API nghiệp vụ.** Viết rõ ai gọi thao tác nào, với đầu vào gì và điều gì có thể quan sát sau đó.
2. **Xác định ba nhóm kết quả.** Quyết định có cần kiểm tra giá trị trả về, trạng thái và tác dụng phụ hay không.
3. **Xác định oracle.** Lấy expected từ yêu cầu, tiêu chí chấp nhận hoặc ví dụ được xác nhận; không gọi lại cùng logic sản phẩm để tự tạo expected.
4. **Chuẩn bị test double ở ranh giới.** Dùng stub để điều khiển phản hồi, fake để mô phỏng trạng thái đơn giản và recording spy để ghi nhận tương tác có ý nghĩa.
5. **Viết assertion đủ mạnh.** Kiểm tra các thuộc tính và tác dụng phụ thuộc hợp đồng; tránh đọc chi tiết private.
6. **Chạy Red.** Xác nhận kiểm thử thất bại vì hành vi chưa có hoặc sai. Lỗi biên dịch, discovery hay setup không phải bằng chứng Red của nghiệp vụ.
7. **Viết mã tối thiểu để Green.** Làm cho các assertion đạt mà không thêm hành vi chưa được yêu cầu.
8. **Refactor.** Cải thiện cấu trúc và chạy lại kiểm thử; giữ nguyên expected và ý nghĩa assertion.
9. **Mở rộng bằng chứng.** Chạy integration, contract hoặc acceptance test khi thay đổi chạm đến ranh giới tương ứng.

```mermaid
flowchart TD
    A[Chọn hành vi nghiệp vụ] --> B[Xác định giá trị, trạng thái, tác dụng phụ]
    B --> C[Viết assertion qua API công khai]
    C --> D[Chạy Red]
    D --> E[Triển khai tối thiểu]
    E --> F[Chạy Green]
    F --> G[Refactor, giữ nguyên hợp đồng]
    G --> H[Chạy lại và kiểm tra ranh giới liên quan]
    H --> I[Hoàn tất bằng chứng]
```

## Checklist review assertion

- [ ] Tên kiểm thử mô tả điều kiện và kết quả nghiệp vụ.
- [ ] Expected có nguồn gốc rõ ràng và độc lập với logic đang kiểm thử.
- [ ] Assertion xác nhận giá trị trả về có ý nghĩa, không chỉ khác `null`.
- [ ] Trạng thái được quan sát qua API/repository hoặc ranh giới được hỗ trợ.
- [ ] Tác dụng phụ quan trọng được xác nhận bằng dữ liệu gửi đi hoặc sự kiện được ghi nhận.
- [ ] Các trường hợp thất bại xác nhận cả lỗi đúng và việc không tạo tác dụng phụ bị cấm.
- [ ] Tương tác chỉ được xác minh khi nó thuộc hợp đồng; không khóa thứ tự helper nội bộ.
- [ ] Test double được dùng cho ranh giới phù hợp; adapter thật có kiểm thử tích hợp riêng.
- [ ] Assertion đủ mạnh để phát hiện lỗi quan trọng nhưng không phụ thuộc chi tiết triển khai.
- [ ] Kiểm thử vẫn có thể giữ nguyên khi đổi tên, tách hoặc gộp helper nội bộ.

Kiểm tra giá trị, trạng thái và tác dụng phụ qua ranh giới công khai giúp kiểm thử phản ánh đúng điều phần mềm cam kết. Khi assertion dựa trên oracle đáng tin, quan sát qua API nghiệp vụ và chỉ xác minh những tương tác có ý nghĩa, bộ kiểm thử vừa phát hiện lỗi thực tế vừa cho phép thay đổi cấu trúc bên trong an toàn. Đây là nền tảng để chu trình Red–Green–Refactor tạo phản hồi nhanh và giữ chất lượng hành vi theo thời gian.
