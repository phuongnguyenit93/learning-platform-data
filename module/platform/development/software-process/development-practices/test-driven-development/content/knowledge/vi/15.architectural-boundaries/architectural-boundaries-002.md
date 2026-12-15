# Dẫn dắt thiết kế cổng và bộ chuyển đổi từ nhu cầu sử dụng

Khi một ứng dụng cần nhận yêu cầu từ HTTP, đọc dữ liệu từ cơ sở dữ liệu hoặc gọi dịch vụ bên ngoài, các chi tiết công nghệ có thể nhanh chóng len vào logic nghiệp vụ. Một cách giữ ranh giới rõ ràng là thiết kế **ports and adapters** (còn gọi là kiến trúc lục giác). Cách làm này bắt đầu từ hành vi mà ứng dụng cần cung cấp và các khả năng mà hành vi đó cần sử dụng. Từ những nhu cầu ấy, ta xác định cổng (port), sau đó viết bộ chuyển đổi (adapter) để kết nối với framework hoặc hệ thống cụ thể.

Trong Test-Driven Development (TDD), kiểm thử giúp khám phá những nhu cầu này trước khi triển khai. Ta có thể mô tả một use case bằng test, xác định dữ liệu đầu vào và kết quả mong đợi, rồi nhận ra ứng dụng cần cộng tác với những khả năng bên ngoài nào. Các cổng được hình thành từ hợp đồng sử dụng đó, thay vì được sao chép từ API của một thư viện hoặc nhà cung cấp.

## 1. Cổng và bộ chuyển đổi là gì?

**Cổng (port)** là một hợp đồng mô tả cách ứng dụng tương tác với một vai trò bên ngoài. Cổng thường được biểu diễn bằng interface hoặc kiểu trừu tượng. Nó thể hiện điều ứng dụng cần hoặc điều ứng dụng cung cấp, bằng ngôn ngữ của use case và miền nghiệp vụ.

**Bộ chuyển đổi (adapter)** là thành phần chuyển đổi giữa hợp đồng của cổng và một thế giới cụ thể. Adapter có thể chuyển HTTP request thành lệnh ứng dụng, chuyển một lệnh lưu đơn hàng thành câu lệnh SQL, hoặc chuyển yêu cầu thanh toán nội bộ thành lời gọi API của nhà cung cấp.

Có hai nhóm cổng thường gặp:

- **Cổng vào (inbound/driver port):** mô tả hành vi mà ứng dụng cung cấp cho actor hoặc hệ thống bên ngoài. Ví dụ: `PlaceOrderUseCase` hoặc `CancelSubscriptionUseCase`.
- **Cổng ra (outbound/driven port):** mô tả khả năng mà ứng dụng cần từ bên ngoài để thực hiện use case. Ví dụ: `OrderRepositoryPort`, `PaymentPort` hoặc `NotificationPort`.

Adapter vào gọi cổng vào. Adapter ra triển khai cổng ra. Logic ứng dụng phụ thuộc vào các hợp đồng mà nó định nghĩa; các adapter phụ thuộc vào những hợp đồng đó để kết nối framework và hạ tầng.

```mermaid
flowchart LR
    Actor[Người dùng hoặc hệ thống gọi] --> InAdapter[Adapter vào: HTTP / CLI]
    InAdapter --> InPort[Cổng vào: Use case]
    InPort --> Core[Logic ứng dụng và miền]
    Core --> OutPort[Cổng ra: Repository / Payment]
    OutPort --> OutAdapter[Adapter ra: SQL / API nhà cung cấp]
    OutAdapter --> External[(Hệ thống bên ngoài)]
```

Sơ đồ thể hiện hướng phụ thuộc ở mức khái niệm: lõi ứng dụng định nghĩa hợp đồng mà nó cần; adapter hiện thực hoặc gọi hợp đồng để kết nối với thế giới bên ngoài.

## 2. Bắt đầu từ nhu cầu sử dụng

Đừng bắt đầu bằng câu hỏi “chúng ta cần interface nào cho framework này?”. Hãy bắt đầu bằng việc xác định ai sử dụng ứng dụng, họ muốn hoàn thành việc gì và hệ thống phải thể hiện kết quả ra sao.

Một quy trình thực tế gồm các bước:

1. **Xác định actor và mục tiêu.** Ví dụ, khách hàng muốn đặt một đơn hàng gồm mã sản phẩm, số lượng và phương thức thanh toán.
2. **Mô tả tình huống bằng ngôn ngữ nghiệp vụ.** Khi còn hàng và thanh toán được duyệt, đơn hàng được xác nhận. Khi hết hàng, đơn hàng không được thanh toán.
3. **Viết test qua cách sử dụng mong muốn.** Tạo test gọi một use case với lệnh đặt hàng và kiểm tra kết quả. Chưa cần quyết định request đến từ REST, GraphQL hay dòng lệnh.
4. **Liệt kê khả năng bên ngoài mà use case cần.** Ví dụ: kiểm tra/giữ tồn kho, thu tiền và lưu đơn hàng.
5. **Định nghĩa cổng tối thiểu cho từng khả năng.** Chọn tên, tham số và kết quả theo ngôn ngữ của ứng dụng. Chỉ đưa vào hợp đồng những thao tác mà use case thực sự cần.
6. **Viết adapter ở ranh giới.** Một adapter chuyển request bên ngoài sang lệnh use case; adapter khác chuyển cổng ra sang SQL hoặc API của nhà cung cấp.
7. **Kiểm thử từng ranh giới.** Kiểm thử lõi với fake/stub; kiểm thử adapter với hợp đồng hoặc hệ thống thử nghiệm phù hợp.

Việc viết test trước giúp làm rõ hợp đồng trước khi chọn chi tiết triển khai. Nếu test rất khó gọi use case vì phải dựng HTTP server, kết nối cơ sở dữ liệu hoặc tạo SDK của nhà cung cấp, đó là tín hiệu ranh giới chưa được tách rõ.

## 3. Ví dụ: use case đặt hàng

Giả sử ứng dụng cần cung cấp hành vi đặt hàng. Quy tắc trong ví dụ là:

- Nếu không giữ được đủ hàng, trả kết quả `OUT_OF_STOCK` và không thu tiền.
- Nếu giữ được hàng nhưng thanh toán bị từ chối, giải phóng phần hàng đã giữ và trả `PAYMENT_DECLINED`.
- Nếu thanh toán thành công, lưu đơn hàng ở trạng thái `PAID` và trả kết quả `PAID`.

Đây là hợp đồng sử dụng của ứng dụng. Ta có thể biểu diễn lệnh, kết quả và cổng vào như sau:

```java
record PlaceOrderCommand(
        String orderId,
        String sku,
        int quantity,
        long amountInCents) {}

enum PlaceOrderStatus {
    PAID,
    OUT_OF_STOCK,
    PAYMENT_DECLINED
}

record PlaceOrderResult(PlaceOrderStatus status) {}

interface PlaceOrderUseCase {
    PlaceOrderResult place(PlaceOrderCommand command);
}
```

`PlaceOrderUseCase` là cổng vào. Nó không nhắc đến HTTP request, controller hoặc framework cụ thể. Một adapter REST có thể gọi cổng này; một adapter dòng lệnh hoặc một consumer từ hàng đợi cũng có thể sử dụng cùng hợp đồng.

### Xác định cổng ra từ nhu cầu của use case

Use case cần ba khả năng: giữ/giải phóng hàng, thu tiền và lưu đơn hàng. Các hợp đồng cổng ra có thể được định nghĩa như sau:

```java
interface InventoryPort {
    boolean reserve(String sku, int quantity);
    void release(String sku, int quantity);
}

enum PaymentStatus {
    APPROVED,
    DECLINED
}

interface PaymentPort {
    PaymentStatus charge(String orderId, long amountInCents);
}

interface OrderRepositoryPort {
    void save(Order order);
}

enum OrderStatus {
    PAID
}

record Order(
        String id,
        String sku,
        int quantity,
        long amountInCents,
        OrderStatus status) {}
```

Các interface trên được đặt tên theo khả năng ứng dụng cần. Chúng không để lộ kiểu request/response của nhà cung cấp thanh toán, câu lệnh SQL hoặc annotation của framework.

### Triển khai use case phụ thuộc vào các cổng

```java
final class PlaceOrderService implements PlaceOrderUseCase {
    private final InventoryPort inventory;
    private final PaymentPort payment;
    private final OrderRepositoryPort orders;

    PlaceOrderService(
            InventoryPort inventory,
            PaymentPort payment,
            OrderRepositoryPort orders) {
        this.inventory = inventory;
        this.payment = payment;
        this.orders = orders;
    }

    @Override
    public PlaceOrderResult place(PlaceOrderCommand command) {
        boolean reserved = inventory.reserve(
                command.sku(), command.quantity());
        if (!reserved) {
            return new PlaceOrderResult(PlaceOrderStatus.OUT_OF_STOCK);
        }

        PaymentStatus paymentStatus = payment.charge(
                command.orderId(), command.amountInCents());
        if (paymentStatus == PaymentStatus.DECLINED) {
            inventory.release(command.sku(), command.quantity());
            return new PlaceOrderResult(PlaceOrderStatus.PAYMENT_DECLINED);
        }

        Order order = new Order(
                command.orderId(),
                command.sku(),
                command.quantity(),
                command.amountInCents(),
                OrderStatus.PAID);
        orders.save(order);
        return new PlaceOrderResult(PlaceOrderStatus.PAID);
    }
}
```

Service không biết kho hàng nằm trong bộ nhớ hay ở dịch vụ tồn kho, thanh toán được thực hiện qua HTTP hay một SDK, và đơn hàng được lưu bằng JDBC hay một kho dữ liệu khác. Nó chỉ điều phối các khả năng đã được thể hiện trong các cổng.

Ví dụ đã lược bỏ các vấn đề như timeout sau khi nhà cung cấp có thể đã thu tiền, xử lý idempotency và lỗi khi lưu sau khi thanh toán thành công. Trong hệ thống thật, các trường hợp này cần được mô tả thành hành vi và chính sách nhất quán riêng trước khi hoàn thiện hợp đồng cổng.

## 4. Dùng test để khám phá hợp đồng cổng

Trước khi viết adapter thật, có thể kiểm tra use case bằng các fake đơn giản. Fake giữ trạng thái trong bộ nhớ; stub cung cấp phản hồi đã định trước. Các test sau tập trung vào hành vi nghiệp vụ và những tương tác cần thiết để duy trì trạng thái nhất quán.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;

final class FakeInventory implements InventoryPort {
    private int available;

    FakeInventory(int available) {
        this.available = available;
    }

    @Override
    public boolean reserve(String sku, int quantity) {
        if (quantity > available) return false;
        available -= quantity;
        return true;
    }

    @Override
    public void release(String sku, int quantity) {
        available += quantity;
    }
}

final class StubPayment implements PaymentPort {
    private final PaymentStatus response;

    StubPayment(PaymentStatus response) {
        this.response = response;
    }

    @Override
    public PaymentStatus charge(String orderId, long amountInCents) {
        return response;
    }
}

final class FakeOrderRepository implements OrderRepositoryPort {
    final List<Order> saved = new ArrayList<>();

    @Override
    public void save(Order order) {
        saved.add(order);
    }
}

class PlaceOrderServiceTest {
    @Test
    void savesPaidOrderWhenInventoryAndPaymentSucceed() {
        FakeInventory inventory = new FakeInventory(5);
        FakeOrderRepository orders = new FakeOrderRepository();
        PlaceOrderService service = new PlaceOrderService(
                inventory,
                new StubPayment(PaymentStatus.APPROVED),
                orders);
        PlaceOrderCommand command = new PlaceOrderCommand(
                "order-1", "BOOK-1", 2, 4_000);

        PlaceOrderResult result = service.place(command);

        assertEquals(PlaceOrderStatus.PAID, result.status());
        assertEquals(1, orders.saved.size());
        assertEquals(OrderStatus.PAID, orders.saved.get(0).status());
    }

    @Test
    void releasesReservedStockWhenPaymentIsDeclined() {
        FakeInventory inventory = new FakeInventory(5);
        FakeOrderRepository orders = new FakeOrderRepository();
        PlaceOrderService service = new PlaceOrderService(
                inventory,
                new StubPayment(PaymentStatus.DECLINED),
                orders);
        PlaceOrderCommand command = new PlaceOrderCommand(
                "order-2", "BOOK-1", 2, 4_000);

        PlaceOrderResult result = service.place(command);

        assertEquals(PlaceOrderStatus.PAYMENT_DECLINED, result.status());
        assertEquals(5, inventory.available);
        assertEquals(0, orders.saved.size());
    }
}
```

Các test gọi cổng vào như một consumer thực sự và thay thế các cổng ra bằng fake/stub. Chúng cho thấy hợp đồng tối thiểu mà use case cần: kho có thể giữ và giải phóng hàng, cổng thanh toán trả kết quả, repository nhận đơn hàng đã thanh toán. Nếu một test buộc phải biết chi tiết SQL hoặc kiểu dữ liệu của SDK thanh toán, có thể hợp đồng đang bị rò rỉ chi tiết adapter.

## 5. Adapter vào chuyển đổi nhu cầu bên ngoài thành use case

Adapter vào nhận định dạng của thế giới bên ngoài và chuyển nó thành lệnh ứng dụng. Ví dụ, một adapter HTTP có thể nhận request JSON, kiểm tra định dạng cơ bản, tạo `PlaceOrderCommand`, gọi `PlaceOrderUseCase` và ánh xạ kết quả sang mã HTTP.

```java
record PlaceOrderHttpRequest(
        String orderId,
        String sku,
        int quantity,
        long amountInCents) {}

record PlaceOrderHttpResponse(String status) {}

final class PlaceOrderHttpAdapter {
    private final PlaceOrderUseCase useCase;

    PlaceOrderHttpAdapter(PlaceOrderUseCase useCase) {
        this.useCase = useCase;
    }

    PlaceOrderHttpResponse handle(PlaceOrderHttpRequest request) {
        PlaceOrderResult result = useCase.place(new PlaceOrderCommand(
                request.orderId(),
                request.sku(),
                request.quantity(),
                request.amountInCents()));

        return new PlaceOrderHttpResponse(result.status().name());
    }
}
```

Đây là ví dụ rút gọn về chuyển đổi dữ liệu. Adapter HTTP thực tế còn cần xác thực, kiểm tra đầu vào, ánh xạ lỗi sang mã phản hồi và xử lý bảo mật. Những chi tiết đó thuộc adapter hoặc lớp biên phù hợp, không nên buộc use case phụ thuộc vào `HttpServletRequest`, annotation controller hoặc kiểu response của framework.

Một adapter vào khác, chẳng hạn consumer từ hàng đợi, có thể tạo cùng `PlaceOrderCommand` từ message. Nhiều cách sử dụng có thể cùng gọi một cổng vào mà không phải nhân đôi logic nghiệp vụ.

## 6. Adapter ra chuyển đổi cổng thành công nghệ cụ thể

Adapter ra triển khai cổng mà ứng dụng định nghĩa. Ví dụ, `SqlOrderRepositoryAdapter` triển khai `OrderRepositoryPort` và ánh xạ `Order` thành câu lệnh lưu trữ. `AcmePaymentAdapter` triển khai `PaymentPort`, chuyển `orderId` và số tiền sang request của SDK thanh toán, rồi chuyển phản hồi của nhà cung cấp thành `PaymentStatus`.

```java
final class AcmePaymentAdapter implements PaymentPort {
    private final AcmePaymentClient client;

    AcmePaymentAdapter(AcmePaymentClient client) {
        this.client = client;
    }

    @Override
    public PaymentStatus charge(String orderId, long amountInCents) {
        AcmeChargeResponse response = client.charge(
                new AcmeChargeRequest(orderId, amountInCents));

        return switch (response.resultCode()) {
            case "00" -> PaymentStatus.APPROVED;
            case "05" -> PaymentStatus.DECLINED;
            default -> throw new PaymentProviderException(
                    "Unexpected payment response: " + response.resultCode());
        };
    }
}
```

Các kiểu `AcmePaymentClient`, `AcmeChargeRequest`, `AcmeChargeResponse` và `PaymentProviderException` đại diện cho API cụ thể của nhà cung cấp. Chúng chỉ xuất hiện ở adapter. Nếu thay nhà cung cấp, phần lớn thay đổi sẽ nằm trong adapter mới và cấu hình lắp ghép ứng dụng; use case vẫn dùng `PaymentPort`.

## 7. Kiểm thử ở từng ranh giới

Một kiến trúc có cổng không có nghĩa chỉ cần kiểm thử lõi. Mỗi lớp có một loại kiểm thử phù hợp:

| Vị trí | Điều cần xác minh | Cách kiểm thử phù hợp |
|---|---|---|
| Use case / lõi ứng dụng | Quy tắc nghiệp vụ, kết quả và phối hợp cổng ra | Unit test với fake, stub hoặc mock tối thiểu |
| Adapter vào | Request/message được chuyển thành lệnh đúng; kết quả và lỗi được ánh xạ đúng | Test adapter với use case fake hoặc mock ở cổng vào |
| Adapter ra | Dữ liệu nội bộ được chuyển đúng thành request/SQL và phản hồi được ánh xạ đúng | Contract test, test với client giả hoặc môi trường thử nghiệm của nhà cung cấp |
| Kết nối thật | Cấu hình, serialization, transaction, truy vấn và giao tiếp thực tế | Integration test với cơ sở dữ liệu hoặc dịch vụ thử nghiệm |

Ví dụ, unit test của `PlaceOrderService` không chứng minh câu SQL trong adapter lưu đúng cột. Một test của `SqlOrderRepositoryAdapter` với cơ sở dữ liệu thử nghiệm có thể xác nhận dữ liệu được lưu và đọc lại. Tương tự, test adapter thanh toán với client giả kiểm tra ánh xạ mã phản hồi; contract hoặc integration test với môi trường thử nghiệm mới xác nhận cách giao tiếp với nhà cung cấp.

## 8. Nguyên tắc thiết kế cổng tốt

- **Thiết kế từ consumer.** Cổng nên phản ánh nhu cầu của use case. Đặt tên theo ngôn ngữ nghiệp vụ như `PaymentPort` hoặc `OrderRepositoryPort`, không sao chép toàn bộ API của SDK.
- **Giữ hợp đồng nhỏ.** Chỉ khai báo những thao tác mà consumer cần. Một interface quá rộng thường buộc test và adapter phụ thuộc vào khả năng không liên quan.
- **Dùng kiểu miền ở ranh giới lõi.** Cổng nên nhận và trả kiểu dữ liệu của ứng dụng, không để lộ `HttpRequest`, `ResultSet` hoặc kiểu riêng của nhà cung cấp.
- **Đảo chiều phụ thuộc.** Lõi định nghĩa cổng ra; adapter bên ngoài triển khai cổng. Mã nghiệp vụ không import framework hoặc SDK hạ tầng.
- **Đừng tạo cổng cho mọi lớp.** Một lớp thuần túy, nội bộ và không có ranh giới thay thế rõ ràng thường không cần interface riêng. Tạo abstraction khi nó biểu diễn một vai trò hoặc ranh giới có ý nghĩa.
- **Đặt chính sách ở lõi, chi tiết ở adapter.** Quyết định nghiệp vụ như có giải phóng hàng khi thanh toán bị từ chối thuộc use case; cách gọi API kho hoặc SQL thuộc adapter.
- **Quy định rõ lỗi và tính nhất quán.** Cổng cần làm rõ lỗi nghiệp vụ, lỗi hạ tầng, retry, timeout và idempotency khi chúng ảnh hưởng đến hành vi của ứng dụng.

## 9. Những dấu hiệu ranh giới chưa tốt

| Dấu hiệu | Rủi ro | Hướng điều chỉnh |
|---|---|---|
| Use case nhận `HttpServletRequest` hoặc trả `ResponseEntity` | Lõi phụ thuộc framework giao tiếp | Chuyển thành command/result của ứng dụng; để adapter ánh xạ HTTP |
| Cổng thanh toán trả trực tiếp kiểu response của SDK | Nhà cung cấp rò rỉ vào logic nghiệp vụ | Ánh xạ sang kiểu kết quả nội bộ tại adapter |
| Interface sao chép hàng chục phương thức SDK nhưng use case chỉ dùng một | Hợp đồng quá rộng, gắn với công nghệ | Thu nhỏ theo nhu cầu consumer |
| Test use case phải chạy cơ sở dữ liệu hoặc server HTTP | Ranh giới chưa được tách hoặc test đang kiểm tra quá nhiều lớp | Test qua cổng vào với fake cho cổng ra; dành test hạ tầng cho integration suite |
| Nhiều lớp chỉ chuyển tiếp một lời gọi mà không thêm ý nghĩa | Abstraction không tạo ranh giới hữu ích | Gộp lớp hoặc chỉ giữ adapter tại nơi thực sự chuyển đổi giao thức |
| Adapter chứa quy tắc quyết định nghiệp vụ | Chính sách bị phân tán theo công nghệ | Đưa quy tắc về use case/domain; adapter chỉ chuyển đổi và giao tiếp |

Khó khăn khi kiểm thử là một tín hiệu để điều tra, không phải lý do tự động tạo thêm interface. Hãy xác định ai cần hợp đồng, điều gì cần được cô lập và sự thay đổi nào ranh giới đó giúp hấp thụ.

## 10. Dẫn dắt thiết kế qua Red–Green–Refactor

Có thể dùng chu trình TDD để phát triển kiến trúc từng bước:

1. **Red – Mô tả cách sử dụng:** viết test gọi use case từ góc nhìn actor và kiểm tra kết quả nghiệp vụ. Test ban đầu thất bại vì use case chưa tồn tại hoặc hành vi chưa được triển khai.
2. **Green – Tạo hợp đồng tối thiểu:** định nghĩa cổng vào, command/result và những cổng ra mà use case thực sự cần. Viết triển khai nhỏ nhất để test thành công; dùng fake/stub cho phụ thuộc.
3. **Refactor – Làm rõ ranh giới:** đặt tên theo ngôn ngữ miền, loại bỏ kiểu công nghệ khỏi lõi, thu nhỏ interface và chuyển đổi dữ liệu ở adapter. Chạy lại test để giữ hành vi.
4. **Kiểm thử adapter:** kiểm tra riêng việc ánh xạ request/response và giao tiếp với hệ thống thật ở tầng phù hợp.
5. **Mở rộng theo nhu cầu mới:** khi có actor hoặc khả năng bên ngoài mới, thêm adapter hoặc mở rộng cổng dựa trên một use case cụ thể, không dự đoán trước mọi công nghệ có thể xuất hiện.

Thiết kế ports and adapters hiệu quả khi các cổng phản ánh cách ứng dụng được sử dụng và những khả năng ứng dụng thực sự cần. Viết test từ nhu cầu đó giúp tìm đúng ranh giới, giữ lõi độc lập với công nghệ và cho phép thay đổi adapter mà không phải viết lại quy tắc nghiệp vụ.
