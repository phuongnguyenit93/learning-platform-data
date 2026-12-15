# Nhận diện ranh giới giữa miền nghiệp vụ, ứng dụng và hạ tầng

Khi xây dựng phần mềm bằng Test-Driven Development (TDD), việc xác định đúng ranh giới kiến trúc giúp nhóm biết quy tắc nào cần kiểm tra độc lập, luồng công việc nào cần kiểm tra ở cấp ứng dụng và phần tích hợp nào cần môi trường thật. Một cách phân chia phổ biến là **miền nghiệp vụ (domain)**, **ứng dụng (application)** và **hạ tầng (infrastructure)**.

Miền nghiệp vụ mô tả các khái niệm, quy tắc và trạng thái có ý nghĩa đối với hoạt động của tổ chức. Tầng ứng dụng điều phối các ca sử dụng, xác định trình tự công việc và kết nối các quy tắc miền với những phụ thuộc cần thiết. Tầng hạ tầng cung cấp chi tiết kỹ thuật như cơ sở dữ liệu, mạng, message broker, framework và dịch vụ bên ngoài. Ba phần này phối hợp để thực hiện hành vi, nhưng mỗi phần có lý do thay đổi và cách kiểm thử khác nhau.

## 1. Vì sao cần ranh giới kiến trúc?

Một hệ thống có thể bắt đầu từ một lớp service duy nhất. Theo thời gian, lớp đó vừa kiểm tra quy tắc đặt hàng, tính tổng tiền, truy vấn cơ sở dữ liệu, gọi dịch vụ kho, gửi email và chuyển đổi JSON. Khi một yêu cầu thay đổi, lập trình viên phải hiểu và sửa nhiều loại trách nhiệm cùng lúc. Kiểm thử cũng trở nên nặng nề vì muốn kiểm tra một quy tắc đơn giản lại phải dựng database, mock HTTP và cấu hình framework.

Ranh giới kiến trúc giúp:

- Đặt quy tắc nghiệp vụ gần các khái niệm mà chúng điều khiển.
- Tách trình tự của một ca sử dụng khỏi cách lưu trữ hoặc giao tiếp cụ thể.
- Thay thế cơ sở dữ liệu, dịch vụ bên ngoài hoặc framework mà ít ảnh hưởng đến quy tắc miền.
- Chọn cấp độ kiểm thử phù hợp và giữ phản hồi nhanh trong chu trình Red–Green–Refactor.
- Làm rõ nơi chịu trách nhiệm chuyển đổi dữ liệu giữa mô hình bên ngoài và mô hình nội bộ.

Ranh giới không nhằm tạo càng nhiều package hay interface càng tốt. Một ranh giới có giá trị khi nó tách những phần có lý do thay đổi khác nhau, giảm phụ thuộc không cần thiết hoặc cho phép kiểm tra một hành vi độc lập.

## 2. Ba vùng trách nhiệm chính

### 2.1. Miền nghiệp vụ (Domain)

Domain chứa mô hình và quy tắc trả lời câu hỏi: **nghiệp vụ cho phép điều gì và điều gì phải luôn đúng?** Tùy mức độ phức tạp, domain có thể gồm:

- **Entity:** Đối tượng có danh tính và vòng đời, chẳng hạn `Order`, `Account` hoặc `Subscription`.
- **Value object:** Giá trị được xác định bởi thuộc tính và thường bất biến, chẳng hạn `Money`, `EmailAddress` hoặc `DateRange`.
- **Aggregate:** Nhóm đối tượng có một ranh giới nhất quán và một aggregate root điều khiển thay đổi.
- **Domain service:** Quy tắc nghiệp vụ không thuộc tự nhiên về một entity hay value object cụ thể.
- **Domain event:** Sự kiện biểu đạt điều có ý nghĩa đã xảy ra trong miền, chẳng hạn `OrderConfirmed`.

Ví dụ, domain của bán hàng có thể quy định:

- Đơn hàng phải có ít nhất một dòng hàng trước khi xác nhận.
- Số lượng mỗi dòng phải lớn hơn 0.
- Đơn giá và tổng tiền không được âm.
- Chỉ đơn hàng đã xác nhận mới có thể chuyển sang trạng thái đã thanh toán.
- Đơn hàng đã hủy không thể tiếp tục giao hàng.

Các quy tắc này không cần biết ứng dụng dùng PostgreSQL hay MySQL, gọi dịch vụ kho qua HTTP hay message broker, hoặc được khởi chạy từ REST API hay giao diện dòng lệnh. Vì vậy, domain thường không phụ thuộc vào framework web, ORM, client HTTP hay cấu hình triển khai.

### 2.2. Tầng ứng dụng (Application)

Application chứa các **ca sử dụng (use case)**: hệ thống thực hiện công việc gì khi nhận một yêu cầu từ tác nhân bên ngoài? Tầng này điều phối các bước, quản lý ranh giới giao dịch phù hợp, gọi domain và yêu cầu các phụ thuộc thực hiện công việc bên ngoài.

Ví dụ ca sử dụng `PlaceOrder` có thể:

1. Nhận lệnh đặt hàng từ khách hàng.
2. Lấy thông tin sản phẩm và giá qua một cổng truy cập catalog.
3. Tạo đơn hàng bằng mô hình domain.
4. Yêu cầu giữ tồn kho qua một cổng inventory.
5. Lưu đơn hàng qua một cổng repository.
6. Trả về mã đơn và kết quả cho bên gọi.

Application quyết định **trình tự** và cách phối hợp các bước. Nó không nên tự triển khai công thức nghiệp vụ đã thuộc domain, cũng không nên chứa câu SQL hoặc chi tiết HTTP cụ thể. Các thao tác cần đến bên ngoài thường được biểu diễn qua interface/port mà tầng ứng dụng hoặc lõi nghiệp vụ định nghĩa.

Application có thể xử lý các mối quan tâm của ca sử dụng như quyền truy cập, điều phối giao dịch, idempotency, ánh xạ command/result và xử lý lỗi ở ranh giới. Những quy tắc như “đơn hàng phải có ít nhất một dòng hàng” vẫn nên được bảo vệ trong domain để mọi đường gọi đều tuân thủ.

### 2.3. Tầng hạ tầng (Infrastructure)

Infrastructure chứa cách thực hiện các chi tiết kỹ thuật mà application hoặc domain cần sử dụng:

- Adapter lưu trữ dùng JPA, JDBC, MongoDB hoặc hệ thống tệp.
- Adapter gọi dịch vụ bên ngoài qua HTTP, gRPC hoặc SDK.
- Adapter gửi và nhận message từ broker.
- Cấu hình dependency injection, framework, connection pool và serialization.
- Bộ chuyển đổi giữa mô hình dữ liệu bên ngoài với mô hình nội bộ.

Ví dụ, `JpaOrderRepository` thực hiện interface `OrderRepository` bằng cách ánh xạ aggregate sang entity lưu trữ và gọi ORM. `HttpInventoryAdapter` thực hiện `InventoryPort` bằng cách gửi yêu cầu đến dịch vụ kho. Domain và application chỉ cần biết hợp đồng mà chúng sử dụng; chi tiết kỹ thuật nằm trong adapter.

## 3. Sơ đồ ranh giới và hướng phụ thuộc

Một nguyên tắc quan trọng của kiến trúc hướng phụ thuộc là **mã chi tiết nên phụ thuộc vào chính sách ổn định hơn**, không buộc quy tắc nghiệp vụ phụ thuộc vào framework hoặc nhà cung cấp cụ thể. Interface có thể được đặt ở phía trong ranh giới, còn adapter cụ thể ở phía ngoài thực hiện interface đó.

```mermaid
flowchart TB
    subgraph Outer["Bên ngoài / Infrastructure"]
        API["REST Controller"]
        DB["JPA / Database Adapter"]
        HTTP["HTTP Inventory Adapter"]
    end
    subgraph App["Application"]
        UC["PlaceOrder Use Case"]
        PORTS["Ports: OrderRepository, InventoryPort"]
    end
    subgraph Core["Domain"]
        ORDER["Order Aggregate"]
        RULES["Business Rules / Value Objects"]
    end
    API --> UC
    UC --> PORTS
    UC --> ORDER
    ORDER --> RULES
    DB -. "implements" .-> PORTS
    HTTP -. "implements" .-> PORTS
```

Sơ đồ chỉ ra luồng gọi ở runtime có thể đi từ controller qua use case đến port rồi tới adapter, trong khi quan hệ phụ thuộc mã nguồn hướng vào các hợp đồng ổn định. Adapter phụ thuộc vào interface để triển khai; interface không cần import lớp adapter.

Không có một quy tắc duy nhất bắt buộc mọi port phải nằm trong application. Port phục vụ một ca sử dụng thường hợp lý khi đặt trong application. Nếu một abstraction là khái niệm của domain và cần thiết để diễn đạt quy tắc miền, nó có thể thuộc domain. Điều quan trọng là vị trí phản ánh quyền sở hữu của hợp đồng và giữ cho domain không phụ thuộc vào chi tiết hạ tầng.

## 4. Phân biệt domain rule với application workflow

Hai loại logic thường bị trộn lẫn là quy tắc miền và điều phối ca sử dụng.

| Câu hỏi | Domain | Application |
|---|---|---|
| Điều gì quyết định hành vi? | Quy tắc và trạng thái nghiệp vụ | Yêu cầu/ca sử dụng và trình tự phối hợp |
| Dữ liệu chính | Entity, value object, aggregate | Command, query, DTO, kết quả use case |
| Ví dụ | Không xác nhận đơn hàng rỗng | Nhận lệnh, lấy giá, gọi domain, lưu đơn |
| Phụ thuộc | Ưu tiên không phụ thuộc công nghệ ngoài | Phụ thuộc domain và các port cần cho use case |
| Kiểm thử điển hình | Unit test với đối tượng thật | Test use case với fake/stub/mock ở các port |

Một cách kiểm tra nhanh: nếu quy tắc vẫn đúng dù đổi giao diện từ REST sang batch job, nó có khả năng thuộc domain. Nếu logic mô tả thứ tự gọi catalog, inventory và repository để hoàn thành một yêu cầu cụ thể, nó thường thuộc application.

Ví dụ, “mỗi đơn hàng phải có ít nhất một dòng trước khi xác nhận” là quy tắc domain. “Khi nhận lệnh đặt hàng, lấy giá hiện hành trước khi tạo đơn và lưu kết quả sau khi giữ tồn kho” là luồng application. “Gửi HTTP POST đến `/reservations` với JSON cụ thể” là chi tiết infrastructure.

## 5. Ví dụ xuyên suốt: đặt hàng qua các ranh giới

Giả sử hệ thống cần thực hiện ca sử dụng đặt hàng. Các giả định nghiệp vụ của ví dụ:

- Đơn hàng có ít nhất một dòng hàng.
- Mỗi dòng hàng có số lượng dương và đơn giá không âm.
- Tổng tiền được tính từ các dòng hàng.
- Chỉ lưu đơn hàng sau khi kiểm tra và giữ tồn kho thành công.
- Cổng inventory là hệ thống bên ngoài; cơ sở dữ liệu lưu đơn hàng thuộc hạ tầng.

### 5.1. Domain biểu đạt quy tắc

```java
import java.util.List;

public final class Order {
    private final String id;
    private final List<OrderLine> lines;

    private Order(String id, List<OrderLine> lines) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Order id is required");
        }
        if (lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException("An order needs at least one line");
        }
        this.id = id;
        this.lines = List.copyOf(lines);
    }

    public static Order place(String id, List<OrderLine> lines) {
        return new Order(id, lines);
    }

    public String id() {
        return id;
    }

    public List<OrderLine> lines() {
        return lines;
    }

    public long total() {
        long total = 0L;
        for (OrderLine line : lines) {
            total = Math.addExact(total, line.subtotal());
        }
        return total;
    }
}
```

```java
public record OrderLine(String sku, long unitPrice, int quantity) {
    public OrderLine {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU is required");
        }
        if (unitPrice < 0) {
            throw new IllegalArgumentException("Unit price cannot be negative");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }

    public long subtotal() {
        return Math.multiplyExact(unitPrice, quantity);
    }
}
```

Domain không import JPA annotation, Spring component, HTTP client hay JUnit. Các bất biến được bảo vệ ngay khi tạo đối tượng; `List.copyOf` ngăn bên gọi thay đổi danh sách sau khi aggregate được tạo. `Math.addExact` và `Math.multiplyExact` phát hiện tràn số thay vì âm thầm tạo tổng sai. Trong hệ thống tiền tệ thực tế, nên dùng value object `Money` với đơn vị tiền tệ và quy tắc làm tròn được xác định rõ.

### 5.2. Application định nghĩa port và điều phối use case

```java
import java.util.List;

public interface InventoryPort {
    boolean reserve(List<ReservationLine> lines);
}

public interface OrderRepository {
    void save(Order order);
}

public record ReservationLine(String sku, int quantity) {}

public record PlaceOrderCommand(String orderId, List<RequestedLine> lines) {}

public record RequestedLine(String sku, int quantity) {}

public record PlaceOrderResult(String orderId, long total) {}
```

Use case chuyển command thành mô hình domain, gọi port inventory và lưu aggregate:

```java
import java.util.List;

public final class PlaceOrderHandler {
    private final ProductCatalog catalog;
    private final InventoryPort inventory;
    private final OrderRepository orders;

    public PlaceOrderHandler(
        ProductCatalog catalog,
        InventoryPort inventory,
        OrderRepository orders
    ) {
        this.catalog = catalog;
        this.inventory = inventory;
        this.orders = orders;
    }

    public PlaceOrderResult handle(PlaceOrderCommand command) {
        List<OrderLine> lines = command.lines().stream()
            .map(request -> {
                ProductPrice price = catalog.currentPrice(request.sku());
                return new OrderLine(
                    request.sku(), price.amount(), request.quantity()
                );
            })
            .toList();

        Order order = Order.place(command.orderId(), lines);

        List<ReservationLine> reservation = lines.stream()
            .map(line -> new ReservationLine(line.sku(), line.quantity()))
            .toList();

        if (!inventory.reserve(reservation)) {
            throw new InventoryUnavailableException();
        }

        orders.save(order);
        return new PlaceOrderResult(order.id(), order.total());
    }
}
```

`ProductCatalog`, `ProductPrice` và `InventoryUnavailableException` là các kiểu minh họa cần được định nghĩa trong application/domain phù hợp với hợp đồng của dự án. Điểm chính là handler điều phối công việc và phụ thuộc vào port; nó không biết SQL, URL, JSON hay tên lớp triển khai cụ thể.

Một lưu ý thiết kế quan trọng: ví dụ trên minh họa luồng đơn giản, chưa giải quyết tính nhất quán phân tán. Nếu inventory đã giữ hàng nhưng việc lưu đơn thất bại, hệ thống cần chính sách giải phóng reservation hoặc một quy trình bù trừ. Một transaction cơ sở dữ liệu thông thường không tự rollback được side effect đã xảy ra ở dịch vụ HTTP bên ngoài. Hệ thống thực tế có thể cần reservation có thời hạn, saga/process manager, retry idempotent hoặc outbox tùy yêu cầu.

### 5.3. Infrastructure triển khai các port

Adapter lưu trữ có thể dùng JPA:

```java
public final class JpaOrderRepository implements OrderRepository {
    private final SpringDataOrderRepository repository;
    private final OrderMapper mapper;

    public JpaOrderRepository(
        SpringDataOrderRepository repository,
        OrderMapper mapper
    ) {
        this.repository = repository;
        this.mapper = mapper;
    }

    @Override
    public void save(Order order) {
        repository.save(mapper.toEntity(order));
    }
}
```

Adapter inventory có thể dùng HTTP client:

```java
public final class HttpInventoryAdapter implements InventoryPort {
    private final InventoryHttpClient client;

    public HttpInventoryAdapter(InventoryHttpClient client) {
        this.client = client;
    }

    @Override
    public boolean reserve(List<ReservationLine> lines) {
        ReservationResponse response = client.reserve(lines);
        return response.accepted();
    }
}
```

Các kiểu `SpringDataOrderRepository`, `OrderMapper`, `InventoryHttpClient` và `ReservationResponse` đại diện cho thành phần cụ thể của framework hoặc nhà cung cấp. Chúng thuộc infrastructure. Adapter chuyển đổi giữa hợp đồng nội bộ và định dạng bên ngoài; không để kiểu dữ liệu của nhà cung cấp lan vào domain nếu không có lý do rõ ràng.

## 6. Dùng TDD để kiểm tra từng ranh giới

Khi đã nhận diện ranh giới, có thể thiết kế vòng Red–Green–Refactor và cấp độ kiểm thử phù hợp cho từng vùng.

### 6.1. Domain: unit test với đối tượng thật

Domain thường có thể kiểm tra nhanh mà không khởi động framework hoặc database. Ví dụ:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import org.junit.jupiter.api.Test;

class OrderTest {
    @Test
    void calculatesTotalFromItsLines() {
        Order order = Order.place("ORDER-1", List.of(
            new OrderLine("SKU-A", 10_000L, 2),
            new OrderLine("SKU-B", 5_000L, 1)
        ));

        assertEquals(25_000L, order.total());
    }

    @Test
    void rejectsAnOrderWithoutLines() {
        assertThrows(
            IllegalArgumentException.class,
            () -> Order.place("ORDER-2", List.of())
        );
    }
}
```

Các test này kiểm tra bất biến và phép tính trong domain. Không cần mock `OrderLine` hoặc tạo fake database vì những thành phần đó không nằm trong hành vi đang xét.

### 6.2. Application: kiểm tra use case qua port

Use case thường được kiểm tra bằng fake hoặc stub cho các port. Ví dụ, fake repository lưu aggregate trong bộ nhớ và fake inventory trả về kết quả cấu hình được:

```java
import java.util.HashMap;
import java.util.Map;

final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> stored = new HashMap<>();

    @Override
    public void save(Order order) {
        stored.put(order.id(), order);
    }

    Order find(String id) {
        return stored.get(id);
    }
}

final class AlwaysAvailableInventory implements InventoryPort {
    @Override
    public boolean reserve(List<ReservationLine> lines) {
        return true;
    }
}
```

Với fake, test có thể xác nhận kết quả use case và đơn hàng đã được lưu vào repository trong bộ nhớ. Nếu yêu cầu quan trọng là **không gọi save khi inventory từ chối**, có thể dùng mock để xác minh tương tác bị cấm hoặc dùng fake repository để xác nhận không có đơn hàng. Chọn cách thể hiện rõ hợp đồng nhất.

Không cần mock từng phương thức domain. Hãy dùng aggregate thật để application test xác minh cách use case điều phối domain và các port.

### 6.3. Infrastructure: integration test với công nghệ thật hoặc môi trường tương thích

Adapter JPA nên được kiểm tra với database kiểm thử để xác nhận mapping, truy vấn, transaction và constraint hoạt động. Adapter HTTP nên được kiểm tra với HTTP server giả lập hoặc sandbox để xác nhận serialization, URL, header, timeout và cách xử lý mã phản hồi.

Một mock của `SpringDataOrderRepository` chỉ xác nhận adapter gọi đúng phương thức của mock; nó không chứng minh câu SQL, mapping hoặc schema thật hoạt động. Một mock `InventoryHttpClient` cũng không kiểm tra JSON thực sự được gửi qua mạng. Hãy dùng integration test cho những rủi ro đó.

### 6.4. Kiểm tra quy tắc phụ thuộc

Ngoài kiểm thử hành vi, có thể dùng kiểm thử kiến trúc để bảo vệ hướng phụ thuộc. Ví dụ, quy ước có thể yêu cầu package domain không import package infrastructure hoặc framework web. Công cụ như ArchUnit có thể kiểm tra quy tắc package/import tự động.

Kiểm thử kiến trúc không thay thế review thiết kế. Nó chỉ thực thi những quy tắc cấu trúc đã được nhóm xác định, chẳng hạn “domain không phụ thuộc Spring” hoặc “adapter chỉ gọi vào port được công bố”.

## 7. Ma trận ranh giới và chiến lược kiểm thử

| Vùng | Trách nhiệm | Phụ thuộc được phép | Kiểm thử ưu tiên |
|---|---|---|---|
| Domain | Bất biến, phép tính, chuyển trạng thái, quy tắc nghiệp vụ | Các khái niệm miền và thư viện nền tảng ổn định | Unit test nhanh với đối tượng thật; property-based test nếu có nhiều trường hợp dữ liệu |
| Application | Điều phối use case, giao dịch, quyền truy cập, phối hợp port | Domain và interface/port cần cho use case | Unit test use case với fake/stub/mock ở ranh giới |
| Infrastructure | Lưu trữ, HTTP, message broker, framework, serialization | Application/domain contracts và công nghệ cụ thể | Integration test, contract test, test container hoặc sandbox |
| Inbound adapter | Nhận yêu cầu từ REST, CLI, message hoặc UI | Application input port/use case | Web/API/adapter test và một số system test |
| Composition root | Lắp ghép implementation và cấu hình | Các module cụ thể cần khởi tạo | Smoke test cấu hình và một số end-to-end test |

Không cần chạy end-to-end cho mọi quy tắc. Hãy đặt phần lớn ví dụ nghiệp vụ ở domain unit tests, kiểm tra trình tự use case trong application tests, rồi dành integration/system tests cho các ranh giới có rủi ro kỹ thuật hoặc nghiệp vụ cao.

## 8. Cách nhận diện ranh giới trong mã hiện có

Khi đọc một codebase chưa có phân lớp rõ, có thể lần theo các câu hỏi sau:

1. **Quy tắc này có còn đúng nếu đổi công nghệ?** Nếu có, nó thường thuộc domain hoặc application. Nếu nó nói về cách dùng ORM, HTTP hay broker cụ thể, nó thuộc infrastructure.
2. **Quy tắc này trả lời điều gì được phép trong nghiệp vụ?** Nếu nó kiểm tra bất biến hoặc chuyển trạng thái, hãy xem xét domain.
3. **Đoạn mã đang điều phối những bước nào của một yêu cầu?** Nếu nó quyết định trình tự gọi các thành phần để hoàn thành use case, hãy xem xét application.
4. **Đoạn mã có biết URL, SQL, annotation ORM, JSON hoặc SDK không?** Đây là dấu hiệu của infrastructure hoặc adapter.
5. **Có chuyển đổi giữa hai mô hình dữ liệu không?** Mapper ở ranh giới thường thuộc adapter; quy tắc chuyển đổi mang ý nghĩa nghiệp vụ có thể cần đặt trong domain.
6. **Ai hoặc điều gì có thể làm phần này thay đổi?** Nếu một thay đổi chính sách nghiệp vụ buộc phải sửa adapter, có thể ranh giới đang bị rò rỉ.

### Dấu hiệu domain bị rò rỉ hạ tầng

- Entity mang annotation ORM hoặc import lớp framework chỉ để được lưu.
- Quy tắc nghiệp vụ gọi trực tiếp repository cụ thể hoặc HTTP client.
- Domain model chứa `HttpServletRequest`, `ResponseEntity`, `JpaRepository` hoặc kiểu SDK nhà cung cấp.
- Kiểm thử quy tắc đơn giản phải khởi động Spring context hoặc database.
- Thay database buộc phải sửa nhiều quy tắc nghiệp vụ.

Không phải annotation hoặc thư viện nào cũng làm thiết kế sai. Một số hệ thống chấp nhận dùng ORM annotation trong domain để giảm chi phí mapping. Hãy đánh giá trade-off: mức độ coupling, khả năng thay thế, độ rõ của mô hình và yêu cầu vận hành. Nguyên tắc là hiểu rõ phụ thuộc đang được chấp nhận, không áp dụng giáo điều.

## 9. Ports and Adapters và Clean Architecture

Hai cách diễn đạt kiến trúc thường gặp giúp mô tả các ranh giới trên:

- **Hexagonal Architecture (Ports and Adapters):** Lõi ứng dụng/domain công bố port cho tương tác cần thiết. Adapter bên ngoài thực hiện port để kết nối database, HTTP, UI hoặc broker. Cùng một port có thể có adapter thật, fake hoặc adapter kiểm thử.
- **Clean Architecture:** Các vòng trong chứa chính sách ổn định hơn; các vòng ngoài chứa chi tiết. Quy tắc phụ thuộc hướng vào trong, vì vậy framework và database không điều khiển mô hình miền.

Hai cách tiếp cận có nhiều điểm chung nhưng không yêu cầu một cấu trúc thư mục cụ thể. Một dự án có thể đặt use case và port trong module application, domain trong module riêng, adapter trong module infrastructure; dự án khác có thể tổ chức theo feature rồi chia domain/application/adapter bên trong từng feature.

Điều quan trọng là ranh giới được thể hiện trong mã nguồn và được kiểm tra, không chỉ xuất hiện trong sơ đồ tài liệu.

## 10. Các lỗi phân lớp thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Đưa toàn bộ logic vào application service | Service phình to; domain model chỉ còn dữ liệu | Chuyển bất biến và hành vi thuộc nghiệp vụ về entity/value object/domain service. |
| Để domain gọi trực tiếp database hoặc HTTP | Quy tắc bị gắn với công nghệ và khó kiểm thử độc lập | Định nghĩa port phù hợp ở phía trong và triển khai adapter ở ngoài. |
| Đưa mọi thứ vào domain | Domain chứa điều phối, DTO hoặc chi tiết giao tiếp | Phân biệt quy tắc nghiệp vụ với workflow và mapping. |
| Tạo interface cho mọi lớp | Nhiều abstraction không có ý nghĩa, khó điều hướng mã | Tạo port tại ranh giới biến động hoặc cần thay thế. |
| Controller chứa quy tắc nghiệp vụ | REST, CLI và batch có thể thực hiện khác nhau | Controller chỉ chuyển yêu cầu sang input port/use case. |
| Repository trả entity ORM vào domain | Mô hình miền phụ thuộc persistence model | Dùng mapper hoặc persistence model riêng khi coupling gây vấn đề. |
| Dùng mock thay cho mọi integration test | Không phát hiện lỗi mapping, serialization hoặc cấu hình thật | Bổ sung integration/contract tests ở ranh giới. |
| Dùng một transaction DB để giả định rollback cả dịch vụ ngoài | Side effect từ xa có thể đã xảy ra | Thiết kế retry, idempotency, compensation hoặc outbox theo yêu cầu. |

## 11. Quy trình áp dụng TDD khi thiết kế ranh giới

1. **Bắt đầu từ hành vi người dùng:** Viết một ví dụ cho ca sử dụng, đầu vào, kết quả và các side effect quan trọng.
2. **Tách quy tắc miền:** Xác định bất biến, phép tính và chuyển trạng thái; viết unit test với domain object thật.
3. **Xác định workflow:** Mô tả các bước cần phối hợp; viết application test qua port với fake/stub/mock tối thiểu.
4. **Định nghĩa hợp đồng port:** Chỉ tạo interface khi use case cần một khả năng bên ngoài hoặc cần tách biến động kỹ thuật.
5. **Triển khai adapter:** Viết adapter cho database, HTTP hoặc broker; kiểm thử bằng môi trường tích hợp phù hợp.
6. **Giữ hướng phụ thuộc:** Đảm bảo domain không import chi tiết infrastructure; thêm architecture test nếu quy tắc này cần được bảo vệ tự động.
7. **Refactor theo bằng chứng:** Khi ví dụ mới cho thấy ranh giới chưa hợp lý, di chuyển trách nhiệm và chạy lại các kiểm thử liên quan.

Trong mỗi vòng Red–Green–Refactor, ưu tiên một hành vi nhỏ. Không cần thiết kế đầy đủ mọi module trước khi có ví dụ đầu tiên; cũng không nên để một service lớn tích tụ mọi quy tắc chỉ vì ban đầu dễ viết hơn.

## 12. Bài tập thực hành

Một hệ thống đặt lịch có yêu cầu: người dùng chỉ được đặt khung giờ còn trống; một khung giờ không được có hai lịch đã xác nhận; khi đặt thành công, hệ thống lưu lịch và gửi thông báo.

Hãy thực hiện:

1. Liệt kê các bất biến domain về khung giờ, trạng thái lịch và xung đột thời gian.
2. Xác định ca sử dụng `BookAppointment` cần phối hợp những bước nào và port nào.
3. Chỉ ra adapter hạ tầng có thể cần cho database, dịch vụ lịch ngoài và email.
4. Viết unit test cho quy tắc miền về khung giờ không hợp lệ và trạng thái lịch.
5. Viết application test bằng fake calendar và fake repository để kiểm tra luồng đặt lịch.
6. Xác định tương tác nào cần xác minh, ví dụ không gửi email khi khung giờ đã bị chiếm.
7. Đề xuất integration test cho repository và adapter gửi thông báo.
8. Vẽ hướng phụ thuộc và giải thích vì sao domain không nên import lớp email client hoặc ORM entity.

Khi hoàn thành, hãy giải thích một thay đổi chính sách nghiệp vụ sẽ tác động đến vùng nào, còn việc đổi nhà cung cấp email sẽ tác động đến vùng nào. Đây là cách kiểm tra xem ranh giới đã phản ánh đúng lý do thay đổi hay chưa.

## Kết luận

Domain bảo vệ khái niệm, bất biến và quy tắc nghiệp vụ; application điều phối ca sử dụng qua các hợp đồng; infrastructure hiện thực hóa kết nối với database, mạng, framework và dịch vụ ngoài. Khi các ranh giới rõ ràng và phụ thuộc hướng vào những hợp đồng ổn định, TDD có thể kiểm tra domain nhanh, kiểm tra workflow bằng test double và xác minh adapter bằng integration test. Hãy chọn ranh giới theo trách nhiệm và lý do thay đổi thực tế, sau đó dùng kiểm thử và review để giữ chúng rõ ràng khi hệ thống phát triển.
