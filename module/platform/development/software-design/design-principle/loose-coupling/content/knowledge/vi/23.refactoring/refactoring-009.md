# Loại bỏ trạng thái toàn cục và kiểm soát vòng đời

Các ví dụ dưới đây là những đoạn minh họa độc lập theo từng ranh giới; các kiểu được nhắc tới như repository, command hoặc domain model được định nghĩa trong module tương ứng. Khi một snippet có nhiều khai báo `public`, hãy đặt mỗi top-level type trong file `.java` riêng theo tên type.

Trạng thái toàn cục là dữ liệu có thể được nhiều phần của chương trình truy cập hoặc thay đổi mà không cần nhận nó qua một hợp đồng cộng tác rõ ràng. Trong Java, trạng thái đó thường xuất hiện dưới dạng `static` mutable field, singleton có dữ liệu thay đổi, registry dùng chung, biến môi trường được đọc tùy ý, `ThreadLocal` hoặc cache toàn cục. Nó làm cho hành vi của một thành phần phụ thuộc vào lịch sử chạy và thứ tự tương tác ở nơi khác.

Loại bỏ trạng thái toàn cục không có nghĩa là cấm mọi dữ liệu dùng chung. Một ứng dụng vẫn có thể có cache, connection pool, scheduler hoặc bộ đếm dùng chung. Điều cần làm là xác định **ai sở hữu trạng thái, ai được phép đọc/ghi, phạm vi chia sẻ là gì và khi nào trạng thái hoặc tài nguyên kết thúc vòng đời**. Khi các quyết định này được thể hiện qua constructor, factory, scope và `close()`, dependency trở nên quan sát được, kiểm thử dễ cô lập và tài nguyên có thể được giải phóng đúng lúc.

Bài học hướng dẫn nhận diện trạng thái toàn cục, chuyển nó thành dependency có owner, chọn scope phù hợp, quản lý tài nguyên và tác vụ nền, đồng thời kiểm thử tính độc lập và cleanup. Ví dụ sử dụng Java thuần để làm rõ nguyên tắc có thể áp dụng trong ứng dụng Spring hoặc framework DI khác.

## 1. Trạng thái toàn cục là gì?

Một giá trị là trạng thái khi nó có thể thay đổi theo thời gian và ảnh hưởng đến kết quả của những lần xử lý sau. Trạng thái trở thành toàn cục khi nhiều thành phần có thể truy cập nó qua một điểm chung mà không cần khai báo dependency trực tiếp.

Các dạng thường gặp:

| Dạng | Ví dụ | Rủi ro chính |
|---|---|---|
| `static` mutable field | `static Map`, `static AtomicLong` | Mọi instance chia sẻ dữ liệu và ảnh hưởng lẫn nhau |
| Singleton mutable | `Registry.getInstance()` | Consumer có thể sửa trạng thái ngoài quyền sở hữu của nó |
| Global service locator | `Services.get(PaymentClient.class)` | Dependency bị ẩn trong thân hàm |
| Environment/system property đọc tùy ý | `System.getenv()` ở nhiều class | Test và runtime phụ thuộc cấu hình process |
| `ThreadLocal` | User/session context gắn với thread | Dữ liệu có thể sót lại khi thread được tái sử dụng |
| Global cache | `static ConcurrentHashMap` | Khó kiểm soát invalidation, memory và tenant isolation |
| Static mutable test fixture | Dữ liệu test dùng chung | Test phụ thuộc thứ tự hoặc chạy song song không ổn định |

Không phải mọi `static` đều là trạng thái toàn cục có vấn đề. Hằng số bất biến như `static final` value object, hàm thuần và utility stateless thường an toàn. Cần chú ý đến khả năng thay đổi, ownership và tác động quan sát được, không chỉ nhìn modifier `static`.

## 2. Vì sao trạng thái toàn cục làm tăng coupling?

Giả sử dịch vụ tạo mã đơn hàng dùng bộ đếm static:

```java
public final class OrderNumberService {
    private static long nextNumber = 1;

    public String next() {
        return "ORD-" + nextNumber++;
    }
}
```

Mọi instance của `OrderNumberService` dùng chung `nextNumber`. Kết quả phụ thuộc vào số lần gọi trước đó trong toàn bộ process. Test chạy trước có thể làm test sau nhận số khác dự kiến. Khi nhiều thread gọi đồng thời, phép tăng `nextNumber++` không phải thao tác atomic; hai request có thể đọc cùng giá trị và tạo mã trùng.

Thành phần sử dụng cũng không thể quyết định phạm vi của bộ đếm. Một test muốn bắt đầu từ số 1, một tenant muốn có sequence riêng hoặc một ứng dụng muốn khởi tạo lại service đều bị ràng buộc bởi cùng một biến.

Trạng thái toàn cục còn che giấu quan hệ cộng tác. Khi đọc thân hàm, chữ ký `next()` không cho biết nó phụ thuộc một bộ cấp số, một database sequence hay một dịch vụ từ xa. Consumer không thể thay dependency bằng fake một cách tường minh.

## 3. Phân biệt hằng số toàn cục với trạng thái mutable

Các dạng sau thường không tạo ra shared mutable state:

```java
public final class OrderRules {
    public static final int MAX_ITEMS_PER_ORDER = 100;
    public static final String DEFAULT_CURRENCY = "VND";

    private OrderRules() {}
}
```

Các giá trị là hằng số, không thay đổi sau khi class được nạp. Một immutable object cũng có thể được chia sẻ an toàn nếu mọi thành phần chỉ đọc và nó không giữ tham chiếu tới dữ liệu mutable có thể bị sửa từ bên ngoài.

Ngược lại, `static final List<String>` chỉ cố định tham chiếu list; nội dung list vẫn có thể thay đổi nếu list mutable. `final` không làm object trở nên bất biến.

```java
import java.util.HashMap;
import java.util.Map;

public final class FeatureFlags {
    public static final Map<String, Boolean> FLAGS = new HashMap<>();
}
```

Đoạn này vẫn là trạng thái mutable toàn cục. Nếu dữ liệu cần cấu hình theo môi trường, tenant hoặc phiên bản, hãy tạo object cấu hình bất biến và truyền nó tới thành phần sở hữu hành vi liên quan.

## 4. Xác định owner trước khi refactor

Trước khi thay một biến global, hãy trả lời bốn câu hỏi:

1. **Ai tạo trạng thái?** Application bootstrap, request handler, factory hay domain object?
2. **Ai được phép thay đổi?** Một service duy nhất, nhiều worker hay mọi consumer?
3. **Ai quan sát trạng thái?** Một use case, một request, toàn ứng dụng hay nhiều process?
4. **Khi nào trạng thái kết thúc?** Sau một method, request, job, application shutdown hay được lưu bền vững?

Ví dụ, một bộ đếm số đơn hàng có thể cần tồn tại suốt vòng đời ứng dụng. Một biến lưu `currentUserId` chỉ có ý nghĩa trong request hoặc security context. Một JDBC connection thường chỉ thuộc về một thao tác hoặc transaction. Ba trạng thái này cần owner và lifecycle khác nhau.

Nếu không thể chỉ ra owner, đừng vội chuyển biến static sang một singleton khác. Singleton vẫn có thể giữ nguyên vấn đề nếu mọi thành phần tùy ý đọc và ghi nó.

## 5. Refactor bộ đếm global thành dependency tường minh

Định nghĩa hợp đồng theo nhu cầu của consumer:

```java
public interface OrderNumberGenerator {
    String nextOrderNumber();
}
```

Implementation trong bộ nhớ giữ trạng thái bên trong object:

```java
import java.util.concurrent.atomic.AtomicLong;

public final class SequentialOrderNumberGenerator
        implements OrderNumberGenerator {
    private final AtomicLong nextNumber;

    public SequentialOrderNumberGenerator(long firstNumber) {
        this.nextNumber = new AtomicLong(firstNumber);
    }

    @Override
    public String nextOrderNumber() {
        return "ORD-" + nextNumber.getAndIncrement();
    }
}
```

`AtomicLong` bảo vệ thao tác tăng trong một process có nhiều thread. Trạng thái vẫn tồn tại, nhưng đã có owner là instance `SequentialOrderNumberGenerator`. Phạm vi chia sẻ do composition root quyết định: có thể tạo một instance cho toàn ứng dụng hoặc một instance cho một tác vụ riêng.

Consumer nhận generator qua constructor:

```java
import java.util.List;
import java.util.Objects;

public record CreateOrderCommand(List<OrderItem> items) {
    public CreateOrderCommand {
        items = List.copyOf(items);
    }
}
public record OrderItem(String sku, int quantity) {}
public record Order(String number, List<OrderItem> items) {
    public Order {
        items = List.copyOf(items);
    }
}

public interface OrderRepository {
    void save(Order order);
}

public final class CreateOrderService {
    private final OrderNumberGenerator numbers;
    private final OrderRepository orders;

    public CreateOrderService(
        OrderNumberGenerator numbers,
        OrderRepository orders
    ) {
        this.numbers = Objects.requireNonNull(numbers);
        this.orders = Objects.requireNonNull(orders);
    }

    public Order create(CreateOrderCommand command) {
        Order order = new Order(numbers.nextOrderNumber(), command.items());
        orders.save(order);
        return order;
    }
}
```

Giờ service không cần biết sequence được tạo bằng bộ đếm, database hay dịch vụ bên ngoài. Dependency xuất hiện rõ trong constructor và test có thể cung cấp implementation riêng.

### 5.1. Test không phụ thuộc lịch sử chạy

```java
final class FixedOrderNumberGenerator implements OrderNumberGenerator {
    private final String value;

    FixedOrderNumberGenerator(String value) {
        this.value = value;
    }

    @Override
    public String nextOrderNumber() {
        return value;
    }
}
```

Mỗi test tạo generator với mã xác định. Test không cần reset static field và không phụ thuộc test khác đã gọi service bao nhiêu lần.

### 5.2. Atomic trong process không bảo đảm uniqueness phân tán

`AtomicLong` chỉ đồng bộ các thread dùng cùng instance trong một JVM. Nó không chia sẻ sequence giữa nhiều process, container hoặc node; sau khi restart, bộ đếm có thể quay lại giá trị ban đầu. Nếu mã đơn phải duy nhất trong toàn hệ thống, hãy dùng database sequence, UUID/ULID hoặc dịch vụ cấp mã phù hợp. Đặt lựa chọn đó sau `OrderNumberGenerator` để consumer không phụ thuộc cơ chế cụ thể.

## 6. Chuyển thời gian hệ thống và random thành dependency

Code gọi trực tiếp `LocalDate.now()` hoặc `Instant.now()` phụ thuộc đồng hồ của máy. Điều này khiến test thay đổi theo thời điểm chạy và khó mô phỏng chính xác ranh giới hết hạn.

Java cung cấp `java.time.Clock` để truyền nguồn thời gian:

```java
import java.time.Clock;
import java.time.LocalDate;
import java.util.Objects;

public final class SubscriptionPolicy {
    private final Clock clock;

    public SubscriptionPolicy(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    public boolean isActiveUntil(LocalDate validUntil) {
        return !LocalDate.now(clock).isAfter(validUntil);
    }
}
```

Production có thể inject `Clock.systemUTC()`; nếu quy tắc dùng ngày lịch địa phương, hãy cấu hình `Clock` với `ZoneId` nghiệp vụ phù hợp. Test có thể inject `Clock.fixed(...)` với cùng zone để kết quả không phụ thuộc đồng hồ thật.

Tương tự, nếu hành vi phụ thuộc random, ID hoặc nguồn dữ liệu bên ngoài, hãy xác định một abstraction nhỏ cho nhu cầu đó. Không cần bọc mọi hàm tiện ích; chỉ đưa dependency ra ngoài khi consumer cần kiểm soát, thay thế hoặc xác định lifecycle của nó.

## 7. Đưa cấu hình từ process vào object bất biến

Đọc environment variable ở bất kỳ class nào khiến cấu hình trở thành dependency ẩn:

```java
final class EmailSender {
    void send(Email email) {
        String host = System.getenv("SMTP_HOST");
        String apiKey = System.getenv("SMTP_API_KEY");
        // Tạo client và gửi email...
    }
}
```

Test phải sửa environment hoặc phụ thuộc máy chạy. Mỗi lần gọi còn đọc lại cùng một nguồn cấu hình và có thể tạo client lặp lại.

Hãy đọc cấu hình ở bootstrap, xác thực một lần và truyền object bất biến:

```java
import java.util.Objects;

public record MailSettings(String host, int port) {
    public MailSettings {
        if (host == null || host.isBlank()) {
            throw new IllegalArgumentException("SMTP host is required");
        }
        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException("SMTP port is invalid");
        }
    }
}

public record Email(String recipient, String subject, String body) {}

public interface MailTransport {
    void send(MailSettings settings, Email email);
}

public final class EmailSender {
    private final MailSettings settings;
    private final MailTransport transport;

    public EmailSender(MailSettings settings, MailTransport transport) {
        this.settings = Objects.requireNonNull(settings);
        this.transport = Objects.requireNonNull(transport);
    }

    public void send(Email email) {
        transport.send(settings, email);
    }
}
```

`MailSettings` là snapshot cấu hình không chứa secret cho một instance; credential nên được lấy từ secret provider ở bootstrap và đưa vào transport đã cấu hình, đồng thời tránh log giá trị nhạy cảm. Nếu cấu hình cần reload khi ứng dụng chạy, hãy mô hình hóa việc reload bằng một provider có hợp đồng rõ ràng, đồng thời xác định thread-safety và thời điểm consumer quan sát phiên bản mới.

## 8. Xác định scope cho từng loại trạng thái

Scope là phạm vi mà một object hoặc trạng thái được chia sẻ. Scope nên phản ánh nhu cầu nghiệp vụ và vòng đời thực tế.

| Scope | Owner thường gặp | Ví dụ | Điều cần bảo vệ |
|---|---|---|---|
| Method / operation | Method hoặc operation | Biến cục bộ, JDBC connection | Không để tham chiếu thoát ra ngoài khi không cần |
| Request | Request handler hoặc request scope | Request context, correlation ID | Không rò dữ liệu giữa request |
| Job / task | Job runner | Bộ đếm retry hoặc trạng thái xử lý job | Cleanup khi job hoàn tất hoặc thất bại |
| Session | Session manager | Trạng thái phiên đăng nhập | Expiration, isolation và cleanup |
| Application | Application runtime / composition root | HTTP client dùng chung, cache, scheduler | Thread-safety, giới hạn bộ nhớ và shutdown |
| Persistent | Database hoặc durable store | Sequence, order, account balance | Transaction, consistency và recovery |

Không nên dùng application singleton để giữ dữ liệu thuộc request. Một singleton mutable có thể được nhiều request truy cập đồng thời; nếu nó lưu `currentUser`, dữ liệu của người này có thể bị đọc bởi request khác.

Ngược lại, không cần tạo một HTTP client mới cho mọi request nếu client được thiết kế thread-safe và tài liệu khuyến nghị tái sử dụng. Hãy chia sẻ nó trong scope ứng dụng, nhưng xác định owner đóng client khi ứng dụng dừng.

## 9. Singleton không đồng nghĩa với trạng thái toàn cục an toàn

Một singleton là một cách kiểm soát số instance. Nó không tự giải quyết ownership, quyền ghi hoặc thread-safety.

```java
public final class CurrentUser {
    private static final CurrentUser INSTANCE = new CurrentUser();
    private String userId;

    private CurrentUser() {}

    public static CurrentUser getInstance() {
        return INSTANCE;
    }

    public void setUserId(String userId) {
        this.userId = userId;
    }

    public String getUserId() {
        return userId;
    }
}
```

Instance được tạo an toàn nhưng field `userId` vẫn mutable và được mọi request chia sẻ. Hai request đồng thời có thể ghi đè dữ liệu của nhau.

Nếu user ID thuộc request, hãy truyền nó trong `RequestContext` hoặc tham số use case. Nếu một object application-scoped có trạng thái dùng chung hợp lệ, hãy giới hạn API ghi, bảo vệ cập nhật đồng thời và quy định lifecycle rõ ràng.

## 10. Kiểm soát quyền đọc và ghi trạng thái dùng chung

Khi trạng thái thực sự cần chia sẻ, hãy xác định các thao tác được phép thay đổi nó. Tránh trả về tham chiếu mutable để consumer tùy ý sửa.

```java
import java.util.HashMap;
import java.util.Map;

public final class InMemoryInventory {
    private final Map<String, Integer> quantities = new HashMap<>();

    public synchronized void add(String sku, int amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        quantities.merge(sku, amount, Integer::sum);
    }

    public synchronized int available(String sku) {
        return quantities.getOrDefault(sku, 0);
    }
}
```

Ở đây object sở hữu map, không trả map cho consumer. Các thao tác đồng bộ tạo một ranh giới đọc/ghi rõ ràng. Trong hệ thống thực tế, có thể dùng lock, concurrent collection, actor/queue hoặc database transaction tùy mức độ tranh chấp và yêu cầu consistency.

Đồng bộ hóa không thay thế thiết kế ownership. Cần xác định ai được phép gọi `add`, ai chịu trách nhiệm khởi tạo dữ liệu, dữ liệu có cần lưu bền vững không và cách xử lý khi process restart.

## 11. Thận trọng với ThreadLocal và context ngầm

`ThreadLocal` đôi khi được dùng để lưu user context, transaction hoặc request metadata. Nó tạo cảm giác như biến cục bộ, nhưng thực chất gắn dữ liệu vào thread và làm dependency khó nhìn thấy.

Trong thread pool, thread được tái sử dụng cho request tiếp theo. Nếu không gọi `remove()` trong `finally`, dữ liệu request trước có thể còn lại. Async task có thể chạy trên thread khác và không tự nhận context; reactive pipeline cũng không bảo đảm cùng thread trong toàn bộ luồng xử lý.

Ưu tiên truyền context tường minh:

```java
public record RequestContext(String requestId, String actorId) {}

public final class ApproveOrderService {
    public ApprovalResult approve(
        RequestContext context,
        String orderId
    ) {
        // Dùng actorId/requestId theo hợp đồng đã định nghĩa.
        return new ApprovalResult(true, orderId, context.requestId());
    }
}

record ApprovalResult(boolean approved, String orderId, String requestId) {}
```

Nếu framework yêu cầu ThreadLocal cho một integration boundary, hãy giới hạn nó trong adapter/filter/interceptor, đặt và xóa context ở cùng lifecycle boundary, đồng thời kiểm tra propagation sang async task. Không để domain/application tự đọc ThreadLocal toàn cục.

## 12. Vòng đời object: ai tạo thì thường chịu trách nhiệm kết thúc

Một dependency có thể tồn tại lâu hơn method đã tạo nó. Khi object giữ tài nguyên ngoài heap hoặc chạy tác vụ nền, cần có owner chịu trách nhiệm kết thúc.

Các trách nhiệm lifecycle thường gồm:

- Khởi tạo với cấu hình hợp lệ.
- Công bố object sau khi đã sẵn sàng.
- Ngừng nhận công việc mới khi shutdown.
- Chờ công việc đang chạy hoàn tất trong giới hạn cho phép.
- Đóng connection, stream, socket, client hoặc executor do object sở hữu.
- Giải phóng cache/session/request state đúng scope.
- Xử lý lỗi cleanup và tránh đóng cùng một resource nhiều lần khi ownership không cho phép.

Một nguyên tắc hữu ích là **resource owner phải rõ ràng**. Nếu một method mở file hoặc connection chỉ để thực hiện thao tác, method đó có thể sở hữu và đóng tài nguyên trong `try-with-resources`. Nếu một client được chia sẻ suốt vòng đời ứng dụng, application runtime sở hữu và đóng nó khi shutdown.

## 13. Quản lý resource ngắn hạn bằng try-with-resources

Java `AutoCloseable` cho phép đóng tài nguyên tự động khi rời khỏi block:

```java
public final class OrderStoreUnavailable extends RuntimeException {
    public OrderStoreUnavailable(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Đây là lỗi thuộc hợp đồng application để consumer không phải phụ thuộc `SQLException`. `OrderId` và `Order` là các kiểu miền của repository.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public Order load(OrderId id) {
    String sql = "select id, amount, currency from orders where id = ?";
    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, id.value());
        try (ResultSet result = statement.executeQuery()) {
            if (!result.next()) {
                return null;
            }
            return mapOrder(result);
        }
    } catch (SQLException ex) {
        throw new OrderStoreUnavailable("Cannot load order", ex);
    }
}
```

Đây là phần thân method trong một repository có field `DataSource` và helper `mapOrder(ResultSet)`.

Connection, statement và result set được đóng kể cả khi query hoặc mapping phát sinh exception. Nếu connection thuộc transaction do caller quản lý, repository không được tự ý đóng connection do caller sở hữu; ownership phải khớp với abstraction transaction của hệ thống.

Không giữ connection trong static field hoặc singleton field để tái sử dụng tùy tiện. Connection pool hoặc `DataSource` quản lý pool; mỗi thao tác mượn connection và trả lại bằng cách đóng handle theo hợp đồng của pool.

## 14. Quản lý resource dài hạn ở application lifecycle

Một HTTP client hoặc scheduler có thể được chia sẻ suốt vòng đời ứng dụng. Application runtime tạo nó, inject vào adapter và đóng khi dừng.

```java
import java.util.Objects;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

public interface PaymentHttpClient extends AutoCloseable {
    @Override
    void close();
}

public final class ApplicationRuntime implements AutoCloseable {
    private final PaymentHttpClient paymentClient;
    private final ScheduledExecutorService scheduler;

    public ApplicationRuntime(
        PaymentHttpClient paymentClient,
        ScheduledExecutorService scheduler
    ) {
        this.paymentClient = Objects.requireNonNull(paymentClient);
        this.scheduler = Objects.requireNonNull(scheduler);
    }

    @Override
    public void close() {
        scheduler.shutdown();
        boolean terminated;
        try {
            terminated = scheduler.awaitTermination(10, TimeUnit.SECONDS);
            if (!terminated) {
                scheduler.shutdownNow();
                terminated = scheduler.awaitTermination(10, TimeUnit.SECONDS);
            }
        } catch (InterruptedException ex) {
            scheduler.shutdownNow();
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted while stopping workers", ex);
        }
        if (!terminated) {
            throw new IllegalStateException("Workers did not stop within the shutdown deadline");
        }
        paymentClient.close();
    }
}
```

`PaymentHttpClient` trong ví dụ là abstraction giả định có `close()`. Nếu worker không dừng sau thời hạn, runtime báo lỗi và giữ client chưa đóng để tránh đóng dependency trong khi task còn sử dụng nó; shutdown coordinator cần quyết định cách xử lý tiếp theo. Production shutdown cũng có thể cần ghi nhận lỗi cleanup và tiếp tục đóng các resource độc lập khác. Chính sách đó nên nằm ở owner lifecycle thay vì rải trong service nghiệp vụ.

Ở bootstrap, runtime có thể được quản lý bằng `try-with-resources` nếu ứng dụng có điểm kết thúc rõ ràng:

```java
try (ApplicationRuntime runtime = createRuntime()) {
    startServer(runtime);
    awaitShutdownSignal();
}
```

Khi block kết thúc, `close()` được gọi. Với server chạy liên tục, framework hoặc shutdown coordinator sẽ gọi lifecycle callback tương ứng. Không nên chỉ dựa vào garbage collector để giải phóng socket, thread hoặc file handle.

## 15. Xử lý cache và registry có vòng đời rõ

Cache thường cần trạng thái dùng chung, nhưng cần giới hạn phạm vi và chính sách:

- Owner là application, tenant hay request?
- Dữ liệu có thể stale bao lâu?
- Ai invalidate khi dữ liệu gốc thay đổi?
- Giới hạn kích thước và eviction là gì?
- Cache có cần tách theo tenant hoặc security principal không?
- Có thể bỏ cache và đọc nguồn chính mà vẫn đúng nghiệp vụ không?

Một cache application-scoped nên được inject vào những thành phần cần nó. Không dùng `static Map` chỉ vì dễ truy cập. Nếu cache là chi tiết tối ưu hóa, API consumer nên mô tả hành vi cần thiết như `CustomerLookup`, không phơi cấu trúc map và thao tác quản trị nội bộ.

Registry plugin cũng cần owner và thời điểm đăng ký rõ ràng. Đăng ký toàn cục trong static initializer có thể khiến thứ tự nạp class ảnh hưởng kết quả. Thay vào đó, bootstrap có thể tạo registry, đăng ký adapter đã cấu hình rồi truyền registry chỉ tới thành phần có trách nhiệm tra cứu.

## 16. Refactor trạng thái toàn cục theo từng bước an toàn

Không nên xóa biến global trước khi hiểu các consumer đang dựa vào hành vi nào. Có thể thực hiện theo trình tự:

1. **Tìm tất cả nơi đọc và ghi.** Dùng tìm kiếm mã nguồn để liệt kê consumer, mutation và test đang phụ thuộc trạng thái.
2. **Mô tả hành vi hiện tại.** Ghi nhận phạm vi chia sẻ, reset, thứ tự cập nhật, thread-safety và persistence.
3. **Thêm characterization tests.** Khóa lại hành vi cần giữ trước khi đổi cấu trúc.
4. **Xác định owner và scope.** Chọn request, job, application hoặc persistent store.
5. **Định nghĩa abstraction theo nhu cầu.** Chỉ tạo port nếu consumer cần thay thế hoặc kiểm soát dependency.
6. **Inject qua constructor/tham số.** Thay truy cập global bằng dependency tường minh.
7. **Tạo object ở composition root.** Chọn implementation và phạm vi instance tại bootstrap.
8. **Giới hạn quyền ghi.** Không trả mutable reference; cung cấp các thao tác có ý nghĩa.
9. **Bổ sung cleanup.** Đặt `close()` hoặc `try-with-resources` tại owner phù hợp.
10. **Xóa đường truy cập global cũ.** Chỉ xóa sau khi mọi consumer đã chuyển và test xác nhận.
11. **Kiểm thử song song và nhiều scope.** Xác minh không rò trạng thái giữa request, tenant hoặc test.

Thay đổi từng bước giúp giảm rủi ro. Trong giai đoạn chuyển tiếp, có thể dùng adapter tạm thời để bọc global state cũ, nhưng cần giới hạn consumer mới và có kế hoạch loại bỏ adapter đó.

## 17. Kiểm thử tính độc lập và lifecycle

Một thiết kế tốt cho phép test tạo dependency với trạng thái ban đầu xác định:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

@Test
void eachGeneratorStartsFromItsOwnInitialValue() {
    OrderNumberGenerator first = new SequentialOrderNumberGenerator(1);
    OrderNumberGenerator second = new SequentialOrderNumberGenerator(1);

    assertEquals("ORD-1", first.nextOrderNumber());
    assertEquals("ORD-1", second.nextOrderNumber());
    assertEquals("ORD-2", first.nextOrderNumber());
}
```

Test xác nhận mỗi instance có state riêng và không phụ thuộc lịch sử của instance khác.

Với resource owner, test nên xác minh cleanup được gọi đúng lúc:

```java
final class RecordingPaymentClient implements PaymentHttpClient {
    private boolean closed;

    @Override
    public void close() {
        closed = true;
    }

    boolean isClosed() {
        return closed;
    }
}
```

Sau khi đóng `ApplicationRuntime`, test xác minh client đã đóng và scheduler đã dừng. Test có thể dùng fake resource hoặc test double; integration test riêng xác minh client thật đóng socket/connection đúng hợp đồng.

Các nhóm kiểm thử cần cân nhắc:

- **Isolation:** hai service/request không đọc ghi trạng thái của nhau ngoài chủ đích.
- **Determinism:** clock, random và ID source có thể kiểm soát trong test.
- **Concurrency:** cập nhật dùng chung không mất dữ liệu hoặc tạo trạng thái không hợp lệ.
- **Scope:** request-scoped dependency không bị giữ trong singleton lâu hơn request.
- **Cleanup:** resource đóng khi thành công, exception và shutdown.
- **Restart/recovery:** trạng thái cần bền vững không mất hoặc quay lại giá trị không an toàn sau restart.

## 18. Các lỗi thường gặp khi loại bỏ global state

| Cách làm | Vấn đề còn lại | Hướng xử lý |
|---|---|---|
| Chuyển `static Map` thành singleton mutable | Mọi consumer vẫn truy cập cùng state ẩn | Inject instance tới đúng owner và giới hạn API ghi |
| Inject một singleton giữ request data | Dữ liệu request có thể rò giữa người dùng | Dùng request scope hoặc truyền context qua tham số |
| Dùng `AtomicLong` cho mã duy nhất toàn cluster | Atomic chỉ đồng bộ trong một JVM | Dùng sequence/store/service phân tán |
| Đọc environment trong mọi service | Cấu hình vẫn là dependency ẩn | Đọc và xác thực ở bootstrap, inject settings |
| Dùng `ThreadLocal` mà không `remove()` | Context có thể rò qua thread pool | Dùng context tường minh hoặc cleanup trong `finally` |
| Để garbage collector tự đóng resource | File/socket/thread có thể tồn tại quá lâu | Dùng owner, `AutoCloseable` và shutdown lifecycle |
| Đóng shared client trong từng request | Request khác có thể dùng resource đã đóng | Owner application đóng một lần khi shutdown |
| Không chờ task nền trước khi đóng client | Worker đang chạy có thể dùng resource đã đóng | Dừng nhận task, drain/cancel theo policy rồi đóng dependency |
| Xóa global state mà không characterization test | Có thể vô tình thay đổi semantics | Ghi nhận và kiểm thử hành vi trước refactor |

## 19. Quyết định giữa chia sẻ và tạo instance mới

Không có quy tắc “mỗi request phải tạo mọi dependency mới” hoặc “mọi dependency nên là singleton”. Hãy dựa vào semantics, chi phí, thread-safety và lifecycle:

| Dependency | Cách dùng thường phù hợp | Lý do |
|---|---|---|
| Immutable configuration | Chia sẻ trong scope ứng dụng | Không có mutation sau khi khởi tạo |
| Stateless service | Có thể chia sẻ nếu thread-safe | Không giữ state theo request |
| HTTP client thread-safe | Chia sẻ theo application lifecycle | Tái sử dụng connection pool và tài nguyên |
| JDBC connection | Mượn theo operation/transaction | Không chia sẻ tùy tiện giữa request/thread |
| Request context | Một instance cho mỗi request | Cô lập actor và correlation metadata |
| Mutable cache | Chia sẻ có owner và concurrency policy | Cần kiểm soát mutation, eviction và invalidation |
| Domain entity | Tạo theo aggregate/use case | State thuộc một đối tượng nghiệp vụ cụ thể |

Nếu không chắc object có thread-safe không, hãy xem hợp đồng thư viện và giả định an toàn là không chia sẻ mutable instance cho tới khi xác minh. Đặt scope tại composition root hoặc framework configuration, không để từng consumer tự quyết định ngẫu nhiên.

## 20. Checklist tự đánh giá

- Có `static` mutable field, singleton mutable hoặc global registry nào không?
- Mọi trạng thái dùng chung có owner và scope được xác định không?
- Consumer có đọc/ghi trạng thái qua dependency tường minh không?
- Cấu hình, clock, random và ID source có thể thay trong test không?
- Request/session state có bị giữ trong application singleton không?
- `ThreadLocal` có được giới hạn và dọn dẹp đúng lifecycle không?
- Shared state có chính sách thread-safety và quyền ghi rõ ràng không?
- Resource được tạo bởi ai và ai chịu trách nhiệm đóng?
- Connection, stream và file ngắn hạn có dùng `try-with-resources` không?
- HTTP client, scheduler và worker pool có được đóng khi application shutdown không?
- Cleanup có được kiểm thử khi thành công và khi xảy ra exception không?
- Trạng thái cần tồn tại qua restart có được lưu trong durable store không?
- Refactor có characterization test và kiểm tra isolation giữa các scope không?

## Kết luận

Loại bỏ trạng thái toàn cục là làm cho ownership, quyền đọc/ghi và phạm vi chia sẻ trở nên rõ ràng. Thay static mutable field bằng dependency được inject giúp consumer kiểm soát implementation và test có trạng thái ban đầu xác định. Chọn scope phù hợp để cô lập request, job và application; dùng `try-with-resources`, `AutoCloseable` và lifecycle owner để giải phóng tài nguyên đúng lúc. Trạng thái dùng chung vẫn có thể cần thiết, nhưng phải có chính sách concurrency, cleanup và persistence. Khi owner và vòng đời được thể hiện rõ trong thiết kế, thành phần ít phụ thuộc vào lịch sử chạy ẩn và thay đổi triển khai dễ được kiểm soát hơn.
