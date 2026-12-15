# Phát triển ca sử dụng với cổng lưu trữ và triển khai giả trong bộ nhớ

Một ca sử dụng thường cần đọc hoặc ghi dữ liệu để hoàn thành hành vi nghiệp vụ. Nếu kiểm thử đơn vị phải khởi động cơ sở dữ liệu cho mọi thay đổi nhỏ, phản hồi TDD sẽ chậm và việc chẩn đoán lỗi trở nên khó khăn. Một cách tổ chức phổ biến là định nghĩa **cổng lưu trữ (storage port)** mô tả khả năng mà ca sử dụng cần, rồi dùng một **fake trong bộ nhớ (in-memory fake)** để kiểm thử luồng ứng dụng mà không cần hạ tầng thật.

Cổng lưu trữ là hợp đồng do phần lõi ứng dụng sở hữu; adapter cơ sở dữ liệu triển khai hợp đồng đó trong môi trường chạy thật. Fake là một triển khai đơn giản có thể hoạt động, lưu dữ liệu trong bộ nhớ và cung cấp hành vi đủ gần với hợp đồng để kiểm tra use case. Cách làm này hỗ trợ chu trình Red–Green–Refactor: kiểm thử hành vi trước, triển khai tối thiểu, rồi cải thiện thiết kế trong khi hợp đồng vẫn được bảo vệ.

Các ví dụ Java dùng `record` (Java 16 trở lên) và `String.isBlank()` (Java 11 trở lên), cùng JUnit Jupiter. Với dự án dùng JDK cũ hơn, thay record bằng lớp thông thường có constructor/accessor tương đương và dùng cách kiểm tra chuỗi phù hợp với phiên bản đang hỗ trợ.

## 1. Cổng lưu trữ giải quyết vấn đề gì?

Giả sử một ca sử dụng xác nhận đơn hàng cần tìm đơn hàng theo mã, áp dụng quy tắc miền và lưu trạng thái mới. Nếu lớp use case tự tạo kết nối JDBC, viết SQL và ánh xạ kết quả, nó sẽ phụ thuộc trực tiếp vào công nghệ lưu trữ. Unit test khi đó có thể phải chuẩn bị database, schema, transaction và dữ liệu nền chỉ để kiểm tra một quy tắc đơn giản.

Thay vào đó, use case có thể phụ thuộc vào một interface mô tả đúng nhu cầu:

```java
import java.util.Optional;

public interface OrderRepository {
    Optional<Order> findById(String orderId);
    void save(Order order);
}
```

Interface này là cổng lưu trữ. Nó mô tả các thao tác mà use case cần: tìm một đơn hàng và lưu một đơn hàng. Nó không nói dữ liệu nằm trong bảng SQL, document store, file hay bộ nhớ.

Một adapter production có thể triển khai `OrderRepository` bằng JPA hoặc JDBC. Một fake kiểm thử có thể triển khai cùng interface bằng `HashMap`. Use case sử dụng cùng hợp đồng trong cả hai trường hợp.

```mermaid
flowchart LR
    U["ConfirmOrder use case"] --> P["OrderRepository port"]
    P -. "được triển khai bởi" .-> F["InMemoryOrderRepository fake"]
    P -. "được triển khai bởi" .-> D["Database repository adapter"]
```

Ở thời điểm chạy, dependency injection cung cấp implementation phù hợp. Trong unit test, cung cấp fake; trong ứng dụng, cung cấp adapter kết nối database.

## 2. Đặt hợp đồng ở phía use case

Một port tốt phản ánh ngôn ngữ và nhu cầu của ca sử dụng, không sao chép nguyên xi API của thư viện persistence. Ví dụ, `findById` và `save` diễn đạt nhu cầu của use case. Một interface tổng quát có hàng chục phương thức như `flush`, `detach`, `getEntityManager` hoặc `executeNativeQuery` có thể làm application phụ thuộc vào chi tiết ORM.

Hãy xác định rõ ngữ nghĩa của từng phương thức:

| Phương thức | Hợp đồng cần làm rõ |
|---|---|
| `findById(id)` | Trả về `Optional.empty()` khi không có bản ghi; không trả về `null`. |
| `save(order)` | Khi hoàn tất thành công, dữ liệu được lưu theo mã đơn hàng và có thể được đọc lại trong phạm vi nhất quán đã cam kết. |
| Lỗi lưu trữ | Quy định lỗi nào được chuyển thành lỗi nghiệp vụ, lỗi nào được truyền lên hoặc chuyển thành lỗi hạ tầng. |
| Giao dịch | Xác định ranh giới transaction và thời điểm commit thuộc trách nhiệm của adapter/framework hay use case. |

Đừng giả định một lời gọi `save` đồng nghĩa dữ liệu đã được commit bền vững ngay lập tức. Với ORM, thay đổi có thể chỉ nằm trong persistence context cho đến khi flush/commit. Hợp đồng cần phù hợp với transaction model của ứng dụng.

## 3. Ví dụ xuyên suốt: xác nhận đơn hàng

Ta xây dựng ca sử dụng `ConfirmOrder` với các quy tắc đơn giản:

- Đơn hàng có mã định danh và trạng thái.
- Đơn hàng ở trạng thái `DRAFT` có thể được xác nhận.
- Đơn hàng đã xác nhận không thể xác nhận lần nữa.
- Nếu không tìm thấy đơn hàng, use case báo lỗi không tìm thấy.
- Khi xác nhận thành công, trạng thái mới phải được lưu qua repository.

Ví dụ tập trung vào luồng application và cổng lưu trữ. Một hệ thống thực tế có thể có thêm dòng hàng, thanh toán, tồn kho và lịch sử trạng thái.

### 3.1. Mô hình miền bất biến

Dùng một record bất biến để biểu diễn đơn hàng trong ví dụ:

```java
public enum OrderStatus {
    DRAFT,
    CONFIRMED
}
```

```java
public record Order(String id, OrderStatus status) {
    public Order {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Order id is required");
        }
        if (status == null) {
            throw new IllegalArgumentException("Order status is required");
        }
    }

    public static Order draft(String id) {
        return new Order(id, OrderStatus.DRAFT);
    }

    public Order confirm() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only a draft order can be confirmed");
        }
        return new Order(id, OrderStatus.CONFIRMED);
    }
}
```

`Order.confirm()` bảo vệ quy tắc miền. Phương thức không ghi database và không biết repository tồn tại. Nó nhận trạng thái hiện tại, kiểm tra điều kiện và trả về một đơn hàng mới với trạng thái `CONFIRMED`.

### 3.2. Định nghĩa cổng lưu trữ

```java
import java.util.Optional;

public interface OrderRepository {
    Optional<Order> findById(String orderId);
    void save(Order order);
}
```

Port dùng `Optional` để biểu diễn trường hợp không tìm thấy. Việc lưu không trả về entity ORM hay kiểu dữ liệu của database. Nhờ đó, application chỉ phụ thuộc vào hợp đồng của chính nó.

### 3.3. Viết ca sử dụng

```java
public final class OrderNotFoundException extends RuntimeException {
    public OrderNotFoundException(String orderId) {
        super("Order not found: " + orderId);
    }
}
```

```java
public final class ConfirmOrderHandler {
    private final OrderRepository orders;

    public ConfirmOrderHandler(OrderRepository orders) {
        this.orders = orders;
    }

    public Order handle(String orderId) {
        Order current = orders.findById(orderId)
            .orElseThrow(() -> new OrderNotFoundException(orderId));

        Order confirmed = current.confirm();
        orders.save(confirmed);
        return confirmed;
    }
}
```

Handler điều phối các bước: tải đơn hàng, gọi hành vi miền, lưu kết quả và trả kết quả cho bên gọi. Quy tắc trạng thái vẫn nằm trong `Order`; chi tiết lưu trữ vẫn nằm sau `OrderRepository`.

## 4. Tạo fake repository trong bộ nhớ

Fake là một triển khai đơn giản có thể hoạt động của một hợp đồng. Với ví dụ này, fake dùng `Map` để lưu đơn hàng theo ID:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

public final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> data = new HashMap<>();

    public InMemoryOrderRepository(Order... initialOrders) {
        for (Order order : initialOrders) {
            data.put(order.id(), order);
        }
    }

    @Override
    public Optional<Order> findById(String orderId) {
        return Optional.ofNullable(data.get(orderId));
    }

    @Override
    public void save(Order order) {
        data.put(order.id(), order);
    }
}
```

Fake hỗ trợ các thao tác mà use case cần: tìm và lưu. Vì `Order` là immutable record, fake có thể giữ tham chiếu đến đối tượng mà không lo một test thay đổi trạng thái của nó qua tham chiếu khác. Nếu mô hình miền mutable, fake nên sao chép dữ liệu khi đọc/ghi hoặc dùng fixture riêng để tránh thay đổi ngoài ý muốn.

Constructor nhận dữ liệu ban đầu để mỗi test có thể tạo repository ở trạng thái cụ thể. Không dùng một instance `static` cho cả lớp test; mỗi test nên tạo fake riêng để không phụ thuộc thứ tự chạy.

## 5. Kiểm thử use case với fake bằng JUnit Jupiter

Kiểm thử nên tập trung vào kết quả quan sát được qua use case và repository fake. Ta không cần kiểm tra `HashMap.put` được gọi hay số lần `findById` nội bộ, trừ khi số lần tương tác là một phần của hợp đồng.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class ConfirmOrderHandlerTest {
    private InMemoryOrderRepository orders;
    private ConfirmOrderHandler handler;

    @BeforeEach
    void setUp() {
        orders = new InMemoryOrderRepository(Order.draft("ORDER-42"));
        handler = new ConfirmOrderHandler(orders);
    }

    @Test
    void confirmsAndPersistsDraftOrder() {
        Order result = handler.handle("ORDER-42");

        assertEquals(OrderStatus.CONFIRMED, result.status());

        Order stored = orders.findById("ORDER-42").orElseThrow();
        assertEquals(OrderStatus.CONFIRMED, stored.status());
    }

    @Test
    void reportsWhenOrderDoesNotExist() {
        assertThrows(
            OrderNotFoundException.class,
            () -> handler.handle("MISSING")
        );
    }

    @Test
    void doesNotChangeAnOrderThatCannotBeConfirmedAgain() {
        orders = new InMemoryOrderRepository(
            new Order("ORDER-99", OrderStatus.CONFIRMED)
        );
        handler = new ConfirmOrderHandler(orders);

        assertThrows(
            IllegalStateException.class,
            () -> handler.handle("ORDER-99")
        );

        Order stored = orders.findById("ORDER-99").orElseThrow();
        assertEquals(OrderStatus.CONFIRMED, stored.status());
    }
}
```

Test đầu xác nhận cả kết quả trả về lẫn trạng thái được lưu trong fake. Điều này quan trọng: nếu chỉ kiểm tra `result.status()`, một handler có thể trả về đối tượng mới nhưng quên gọi `save`, trong khi kiểm thử vẫn đạt. Đọc lại từ repository fake giúp kiểm tra use case đã hoàn tất hợp đồng lưu trữ.

Test thứ hai xác nhận lỗi khi ID không tồn tại. Test thứ ba xác nhận quy tắc miền từ chối xác nhận lần hai và dữ liệu trong fake vẫn giữ trạng thái trước đó. Mỗi test tự tạo repository và handler; không chia sẻ trạng thái mutable giữa các test.

## 6. TDD từng bước với storage port và fake

Có thể phát triển ví dụ theo vòng Red–Green–Refactor như sau:

1. **Red – mô tả hành vi:** Viết test cho một đơn hàng `DRAFT` đã tồn tại. Mong đợi `handle` trả về `CONFIRMED` và đọc lại từ repository cũng thấy `CONFIRMED`.
2. **Làm lộ nhu cầu lưu trữ:** Test cần một cách nạp dữ liệu ban đầu và đọc lại kết quả. Điều này giúp xác định port tối thiểu: `findById` và `save`.
3. **Green – triển khai đơn giản:** Tạo fake bằng `HashMap`, mô hình `Order` với hành vi `confirm`, và handler điều phối hai thao tác repository.
4. **Thêm ví dụ thất bại:** Viết test cho ID không tồn tại và đơn hàng đã được xác nhận. Bảo đảm expected đến từ quy tắc nghiệp vụ.
5. **Refactor:** Cải thiện tên, chia package domain/application, loại bỏ chi tiết không cần thiết và giữ nguyên kết quả kiểm thử.
6. **Triển khai adapter thật:** Khi use case ổn định, tạo adapter cho database thực hiện cùng `OrderRepository` contract.
7. **Kiểm thử tích hợp:** Xác nhận adapter lưu và đọc đúng dữ liệu với database kiểm thử.

Không cần tạo một repository tổng quát cho mọi entity ngay từ đầu. Hãy bắt đầu bằng những truy vấn và thao tác mà use case hiện tại thực sự cần. Khi yêu cầu mới xuất hiện, mở rộng port theo ngôn ngữ use case.

## 7. Fake, stub và mock khác nhau thế nào?

Ba loại test double thường bị gọi chung là mock, nhưng vai trò khác nhau:

| Loại | Đặc điểm | Ví dụ trong bài |
|---|---|---|
| Stub | Trả về câu trả lời đã định trước | Một stub repository trả về đơn hàng `DRAFT` khi được tìm theo ID. |
| Fake | Triển khai đơn giản có thể hoạt động | `InMemoryOrderRepository` lưu nhiều đơn hàng trong `HashMap`. |
| Mock | Ghi nhận lời gọi để xác minh tương tác | Mockito mock xác nhận `save` được gọi với đơn hàng đã xác nhận. |

Fake phù hợp khi use case cần thao tác trên dữ liệu qua nhiều bước và test cần quan sát trạng thái sau cùng. Stub phù hợp khi chỉ cần điều khiển một câu trả lời. Mock hữu ích khi tương tác cụ thể là một phần của hợp đồng, ví dụ bảo đảm không lưu đơn khi quy tắc miền từ chối.

Không nên mock mọi phương thức repository nếu fake đơn giản có thể diễn đạt hành vi tự nhiên hơn. Kiểm tra trạng thái sau thao tác thường ít gắn với chi tiết triển khai hơn xác minh mọi lời gọi.

## 8. Kiểm tra hợp đồng chung giữa fake và adapter thật

Fake chỉ hữu ích nếu nó mô phỏng đúng hợp đồng mà application dựa vào. Nếu fake cho phép hành vi mà database thật từ chối, unit test có thể đạt nhưng production thất bại.

Ví dụ, hợp đồng repository có thể yêu cầu:

- Tìm ID không tồn tại trả về `Optional.empty()`.
- Lưu một đơn hàng rồi tìm lại theo ID trả về cùng dữ liệu nghiệp vụ.
- Lưu lại cùng ID cập nhật bản ghi theo chính sách đã quy định.
- Lỗi dữ liệu không hợp lệ được xử lý theo một loại lỗi đã xác định.
- Ranh giới transaction và tính nhất quán tuân theo cam kết của adapter.

Có thể viết một bộ contract tests dùng chung cho nhiều implementation. Mỗi implementation cung cấp factory tạo repository và cơ chế làm sạch dữ liệu, còn các test chung kiểm tra hành vi hợp đồng. Cùng một bộ test có thể chạy với fake trong bộ nhớ và adapter database, miễn là cả hai có thể đáp ứng cùng ngữ nghĩa.

Ví dụ ý tưởng:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

abstract class OrderRepositoryContractTest {
    protected abstract OrderRepository newRepository();

    @Test
    void savesAndFindsAnOrderById() {
        OrderRepository repository = newRepository();
        Order order = Order.draft("ORDER-CONTRACT-1");

        repository.save(order);

        assertEquals(
            order,
            repository.findById("ORDER-CONTRACT-1").orElseThrow()
        );
    }
}
```

Đây là khung minh họa: lớp con cần cung cấp repository sạch cho mỗi test và quản lý việc dọn dữ liệu. Với database adapter, nên chạy contract tests trong transaction hoặc schema riêng theo khả năng của hệ thống. Không dùng cùng ID cố định trong database dùng chung nếu các test có thể chạy song song.

Contract test giúp phát hiện fake và adapter lệch hợp đồng. Tuy nhiên, nó không biến fake thành bằng chứng cho các thuộc tính chỉ database thật mới có, như SQL dialect, index, constraint, locking, isolation hoặc transaction commit.

## 9. Fake trong bộ nhớ không thay thế kiểm thử database thật

Một fake repository thường dùng cấu trúc dữ liệu đơn giản, chẳng hạn `HashMap`. Nó nhanh và tiện nhưng không mô phỏng đầy đủ một hệ quản trị cơ sở dữ liệu.

| Khía cạnh | Fake trong bộ nhớ | Database adapter thật |
|---|---|---|
| Tốc độ | Rất nhanh, không cần khởi động hạ tầng | Chậm hơn, cần database hoặc container |
| Truy vấn | Thường chỉ hỗ trợ logic đơn giản | Chịu ảnh hưởng SQL, index, collation và query planner |
| Transaction | Thường không có transaction thực | Có commit, rollback và isolation level |
| Đồng thời | `HashMap` đơn giản không đại diện locking hoặc optimistic concurrency | Có thể dùng version, lock và constraint của database |
| Kiểu dữ liệu | Lưu object trực tiếp | Có mapping, serialization, precision và null semantics |
| Constraint | Chỉ có những kiểm tra được fake cài đặt | Có unique, foreign key, check constraint và schema |
| Khả năng tồn tại dữ liệu | Mất khi tiến trình kết thúc | Có lưu trữ bền vững và phục hồi |

Vì vậy, dùng fake cho unit test của use case, nhưng vẫn cần integration test cho adapter thật. Một kiểm thử fake đạt không chứng minh mapping ORM đúng, migration chạy được hoặc transaction rollback hoạt động.

### Những trường hợp cần database integration test

- Mapping entity/record sang bảng hoặc document.
- Truy vấn có join, filter, sort, pagination hoặc aggregation.
- Unique constraint, foreign key và check constraint.
- Transaction commit/rollback và propagation.
- Optimistic/pessimistic locking và xử lý cập nhật đồng thời.
- Độ chính xác tiền tệ, timestamp, timezone và kiểu dữ liệu.
- Migration schema giữa các phiên bản.

Có thể dùng Testcontainers hoặc database test instance tương thích để kiểm tra adapter trong môi trường gần production. Cấu hình này nên được tách khỏi unit test nhanh để nhóm biết rõ test nào cần hạ tầng.

## 10. Những giới hạn của fake và cách tránh sai lệch

### 10.1. Fake đơn giản hóa quá nhiều

Nếu fake chỉ ghi dữ liệu vào map nhưng database thật có unique constraint, test có thể bỏ sót xung đột. Hãy xác định các quy tắc thuộc hợp đồng và mô phỏng những hành vi quan trọng; phần phụ thuộc engine phải được kiểm thử trên database thật.

### 10.2. Fake chia sẻ trạng thái giữa các test

Không dùng một fake `static` cho cả suite. Mỗi test nên tạo repository mới, hoặc dùng setup/teardown có bảo đảm để dữ liệu không rò rỉ. Nếu fake chứa object mutable, cần sao chép hoặc thiết kế fixture riêng.

### 10.3. Fake dùng thuật toán khác hẳn adapter

Một fake lọc dữ liệu bằng `String.equals` trong khi database dùng collation không phân biệt hoa thường có thể cho kết quả khác. Một fake so sánh ngày theo timezone máy trong khi database lưu UTC cũng có thể lệch. Ghi rõ những khác biệt này và bổ sung integration test ở nơi ngữ nghĩa phụ thuộc công nghệ.

### 10.4. Kiểm thử chỉ xác nhận fake

Nếu tất cả test đều chạy qua fake, nhóm chỉ biết use case hoạt động với fake. Cần ít nhất một nhóm test xác nhận adapter production thực hiện đúng port contract với hạ tầng tương ứng.

## 11. Ranh giới transaction và lỗi khi lưu

Use case có thể gọi nhiều thao tác lưu trữ trong cùng một nghiệp vụ. Khi đó cần xác định tính nguyên tử: hoặc toàn bộ thay đổi được commit, hoặc không thay đổi nào được commit. Một fake map đơn giản thường không tự cung cấp transaction semantics.

Ví dụ, nếu use case cập nhật đơn hàng và ghi lịch sử trong hai repository khác nhau, lỗi ở thao tác thứ hai có thể để lại trạng thái dở dang nếu không có transaction hoặc cơ chế bù trừ. Cần quyết định:

- Hai thao tác có nằm trong cùng database transaction không?
- Ranh giới transaction nằm ở application service, decorator hay framework adapter?
- Side effect bên ngoài như gửi email hoặc publish message có thể rollback không?
- Nếu không thể rollback, có cần outbox, retry idempotent hoặc compensation không?

Fake có thể kiểm tra thứ tự và kết quả ở mức use case, nhưng không nên giả vờ mô phỏng transaction của database nếu nó không có cơ chế đó. Hãy kiểm tra transaction semantics bằng integration test với adapter thật.

## 12. Quy trình phát triển use case với storage port

1. **Mô tả hành vi nghiệp vụ:** Viết ví dụ thành công, không tìm thấy dữ liệu và trường hợp bị từ chối.
2. **Viết test use case trước:** Dùng một repository fake đơn giản hoặc định nghĩa test double tối thiểu để thể hiện dữ liệu ban đầu và kết quả cần lưu.
3. **Xác định port nhỏ nhất:** Chỉ thêm các thao tác đọc/ghi mà use case cần; làm rõ `Optional`, lỗi, tính nhất quán và transaction.
4. **Triển khai domain:** Đặt bất biến và chuyển trạng thái trong entity/value object.
5. **Triển khai handler:** Điều phối đọc, gọi domain, lưu và trả kết quả.
6. **Làm cho fake đúng hợp đồng:** Tạo dữ liệu mới cho mỗi test, tránh trạng thái dùng chung và bổ sung contract tests khi có nhiều implementation.
7. **Refactor:** Đặt tên và package theo trách nhiệm; không đưa API ORM hoặc SQL vào application.
8. **Xây dựng adapter thật:** Triển khai port bằng database hoặc kho lưu trữ phù hợp.
9. **Kiểm thử tích hợp:** Xác nhận mapping, query, constraint và transaction trên hạ tầng thật hoặc tương thích.

## 13. Checklist đánh giá thiết kế

- [ ] Use case phụ thuộc vào interface/port thay vì lớp repository cụ thể.
- [ ] Port phản ánh nhu cầu nghiệp vụ của use case, không phơi bày API ORM.
- [ ] Domain giữ bất biến và hành vi, không tự kết nối database.
- [ ] Fake triển khai cùng hợp đồng và đủ khả năng kiểm tra luồng use case.
- [ ] Mỗi test có fake riêng hoặc dữ liệu được cô lập rõ ràng.
- [ ] Test xác nhận dữ liệu sau khi lưu, không chỉ xác nhận giá trị trả về.
- [ ] Các trường hợp không tìm thấy, dữ liệu không hợp lệ và lỗi lưu được xác định.
- [ ] Khác biệt về constraint, query, transaction và concurrency được kiểm tra bằng integration tests.
- [ ] Không nhầm fake trong bộ nhớ với bằng chứng database thật hoạt động đúng.

## 14. Bài tập thực hành

Hãy xây dựng use case `RegisterMember` với yêu cầu:

- Mỗi thành viên có ID, email và trạng thái `ACTIVE`.
- Email không được để trống.
- Use case kiểm tra email đã tồn tại trước khi đăng ký.
- Nếu email đã tồn tại, trả lỗi nghiệp vụ và không lưu thành viên mới.
- Nếu email chưa tồn tại, tạo thành viên và lưu qua repository.

Thực hiện:

1. Viết `MemberRepository` port với các thao tác tìm theo email và lưu thành viên.
2. Tạo `InMemoryMemberRepository` dùng `Map` hoặc cấu trúc phù hợp.
3. Viết JUnit test cho đăng ký thành công, email trùng và email không hợp lệ.
4. Sau khi đăng ký thành công, đọc lại thành viên từ fake để xác nhận dữ liệu đã được lưu.
5. Viết contract test để xác nhận fake và adapter database cùng tuân thủ ngữ nghĩa tìm/lưu.
6. Giải thích vì sao kiểm tra “email chưa tồn tại rồi mới lưu” có thể gặp race condition khi hai yêu cầu đồng thời.
7. Đề xuất cách bảo vệ tính duy nhất ở database bằng unique constraint và cách chuyển lỗi constraint thành lỗi nghiệp vụ phù hợp.

Trong bài này, fake có thể giúp kiểm tra luồng đơn lẻ. Tính duy nhất dưới tải đồng thời phải được bảo vệ ở tầng lưu trữ thật; không giả định một lần `find` trước `save` là thao tác nguyên tử.

## Kết luận

Cổng lưu trữ giúp use case phụ thuộc vào hợp đồng đọc/ghi ổn định thay vì chi tiết database. Fake trong bộ nhớ cung cấp một triển khai nhanh để kiểm thử luồng ứng dụng, xác nhận dữ liệu sau thao tác và phát triển theo Red–Green–Refactor. Hãy giữ bất biến trong domain, điều phối trong application, triển khai database ở adapter và kiểm thử tích hợp những thuộc tính mà fake không mô phỏng được. Khi hợp đồng được làm rõ và các giới hạn của fake được hiểu đúng, nhóm có thể nhận phản hồi nhanh mà vẫn duy trì niềm tin vào hệ thống lưu trữ thật.
