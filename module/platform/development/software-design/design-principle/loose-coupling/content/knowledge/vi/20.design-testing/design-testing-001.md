# Đánh giá mức thiết lập cần thiết để kiểm thử một trách nhiệm

Một bài kiểm thử tốt cần chuẩn bị dữ liệu và collaborator đủ để thực hiện hành vi đang kiểm tra. Tuy nhiên, nếu chỉ để kiểm thử một quy tắc nhỏ mà phải khởi động nhiều dịch vụ, tạo một object graph lớn, nạp cấu hình phức tạp hoặc thiết lập trạng thái toàn cục, đó có thể là dấu hiệu ranh giới thiết kế chưa rõ.

**Mức thiết lập (test setup)** là toàn bộ công việc cần làm trước khi thực hiện hành động kiểm thử: tạo đối tượng, chuẩn bị dữ liệu, cấu hình collaborator, khởi động hạ tầng, đặt thời gian hoặc trạng thái, và kết nối các thành phần. Mức thiết lập không phải thước đo tuyệt đối của chất lượng. Một integration test cần database thật có thể hợp lý. Điều cần đánh giá là liệu mức thiết lập có tương xứng với trách nhiệm đang kiểm tra hay không.

Trong thiết kế liên kết lỏng, một trách nhiệm có thể được kiểm thử qua hợp đồng nhỏ với những dependency cần thiết. Nếu test cho một quy tắc nghiệp vụ phải biết nhiều chi tiết triển khai, điều đó thường cho thấy dependency bị rò qua ranh giới, trách nhiệm bị trộn hoặc trạng thái khó kiểm soát. Đánh giá setup giúp nhận diện những vấn đề này trước khi chúng làm thay đổi trở nên tốn kém.

Sau bài học, người học có thể xác định setup cần thiết cho một trách nhiệm, phân biệt setup nghiệp vụ với setup hạ tầng, nhận diện dấu hiệu phụ thuộc chặt qua test, giảm setup dư thừa bằng dependency injection và test double, đồng thời chọn đúng loại kiểm thử cho từng ranh giới.

## 1. Một test cần chuẩn bị những gì?

Một bài test thường có ba phần:

1. **Arrange:** tạo đối tượng cần kiểm thử, dữ liệu đầu vào và các collaborator ở trạng thái mong muốn.
2. **Act:** gọi hành vi hoặc use case cần kiểm tra.
3. **Assert:** xác minh kết quả hoặc tương tác có ý nghĩa theo hợp đồng.

Ví dụ, để kiểm tra quy tắc một đơn hàng được chấp nhận khi khách hàng còn hạn mức tín dụng, test có thể cần:

- Một đơn hàng có tổng tiền xác định.
- Một policy trả lời khách hàng còn đủ hạn mức.
- Một repository ghi nhận đơn được chấp nhận.
- Một clock cố định nếu quy tắc phụ thuộc ngày giờ.

Test không nhất thiết cần khởi động web server, database production-like, message broker, payment sandbox hoặc toàn bộ ứng dụng. Những thành phần đó chỉ cần khi mục tiêu kiểm thử bao gồm chính ranh giới hạ tầng hoặc cách các thành phần tích hợp.

### 1.1. Các loại setup

| Loại setup | Ví dụ | Khi hợp lý |
|---|---|---|
| Dữ liệu nghiệp vụ | Order, Customer, Money, trạng thái đơn | Gần như mọi test hành vi cần dữ liệu đại diện |
| Collaborator | Fake repository, stub policy, mock gateway | Khi trách nhiệm gọi qua hợp đồng khác |
| Thời gian/ngẫu nhiên | Fixed clock, seeded random generator | Khi hành vi phụ thuộc thời điểm hoặc tính ngẫu nhiên |
| Cấu hình | Retry limit, locale, feature policy | Khi cấu hình ảnh hưởng trực tiếp đến hành vi đang kiểm tra |
| Hạ tầng | Database, HTTP server, broker, file system | Khi kiểm tra adapter, persistence, protocol hoặc tích hợp thật |
| Runtime ứng dụng | Dependency injection container, web context | Khi kiểm tra wiring, framework lifecycle hoặc application integration |
| Trạng thái toàn cục | Static registry, environment variable, singleton mutable | Thường là dấu hiệu cần xem xét; chỉ dùng khi hệ thống thực sự có hợp đồng toàn cục |

Không phải setup nào nhiều dòng cũng xấu. Một builder tạo dữ liệu domain có thể làm test dễ đọc hơn. Ngược lại, một dòng gọi `startFullApplicationContext()` có thể che giấu việc khởi động hàng chục thành phần không liên quan.

## 2. Setup nên phản ánh trách nhiệm đang kiểm thử

Trước khi viết test, hãy diễn đạt trách nhiệm thành một câu có thể quan sát. Ví dụ:

- “Order approval từ chối đơn vượt hạn mức.”
- “Repository ánh xạ bản ghi database thành Customer.”
- “HTTP adapter chuyển timeout của vendor thành lỗi PaymentUnavailable.”
- “Controller chuyển request hợp lệ thành lệnh gọi application service.”

Sau đó chỉ chuẩn bị những yếu tố có ảnh hưởng trực tiếp đến hành vi đó.

Ví dụ, nếu kiểm tra quy tắc phê duyệt đơn hàng, test cần policy hạn mức và dữ liệu đơn. Nếu kiểm tra repository, test cần database hoặc database test container để xác minh câu truy vấn và mapping. Nếu kiểm tra controller, test có thể dùng fake application service để tập trung vào HTTP mapping.

Một nguyên tắc hữu ích: **mỗi test nên có một lý do chính đáng cho từng dependency và từng bước setup**. Nếu không thể giải thích tại sao một dependency cần có mặt, hãy kiểm tra xem test đang bao phủ quá nhiều trách nhiệm hay component có quá nhiều phụ thuộc.

## 3. Ví dụ: một trách nhiệm nghiệp vụ với setup quá lớn

Giả sử quy tắc phê duyệt đơn hàng được đặt trong một service nhưng service tự tạo repository, client thanh toán, đọc thời gian hệ thống và truy cập cấu hình tĩnh:

```java
final class OrderApprovalService {
    boolean approve(OrderId orderId) {
        var repository = new JdbcOrderRepository(AppConfig.dataSource());
        var paymentClient = new VendorPaymentClient(AppConfig.apiKey());
        var order = repository.findById(orderId).orElse(null);

        if (order == null || order.total().isNegative()) {
            return false;
        }
        if (LocalDate.now().isAfter(order.validUntil())) {
            return false;
        }

        return paymentClient.canCharge(order.customerId(), order.total());
    }
}
```

Để kiểm tra một quy tắc như “đơn hết hạn bị từ chối”, test có thể phải:

1. Khởi tạo cấu hình ứng dụng và API key.
2. Tạo database test và schema.
3. Ghi customer và order vào database.
4. Khởi động hoặc giả lập payment provider.
5. Điều khiển ngày giờ hệ thống để đơn được xem là hết hạn.
6. Gọi service rồi dọn dữ liệu và đóng kết nối.

Setup này cho thấy service đang sở hữu quá nhiều quyết định: truy cập dữ liệu, khởi tạo client, lấy thời gian và quyết định nghiệp vụ. Test cho một quy tắc bị buộc phải kiểm tra cả những chi tiết triển khai không liên quan.

## 4. Tách dependency để setup chỉ còn phần cần thiết

Có thể đưa các dependency qua constructor và định nghĩa hợp đồng phù hợp:

```java
record OrderId(String value) {}
record CustomerId(String value) {}

record Money(long amountInVnd) {
    static Money of(long amountInVnd) {
        return new Money(amountInVnd);
    }

    boolean isNegative() {
        return amountInVnd < 0;
    }
}

record Order(
    OrderId id,
    CustomerId customerId,
    String sku,
    int quantity,
    Money total,
    LocalDate validUntil,
    String paymentReference
) {}

interface OrderRepository {
    Optional<Order> findById(OrderId id);
}

interface PaymentEligibility {
    boolean canCharge(CustomerId customerId, Money amount);
}

interface BusinessDateProvider {
    LocalDate today();
}

final class OrderApprovalService {
    private final OrderRepository orders;
    private final PaymentEligibility paymentEligibility;
    private final BusinessDateProvider clock;

    OrderApprovalService(
        OrderRepository orders,
        PaymentEligibility paymentEligibility,
        BusinessDateProvider clock
    ) {
        this.orders = Objects.requireNonNull(orders);
        this.paymentEligibility = Objects.requireNonNull(paymentEligibility);
        this.clock = Objects.requireNonNull(clock);
    }

    boolean approve(OrderId orderId) {
        Order order = orders.findById(orderId).orElse(null);
        if (order == null || order.total().isNegative()) {
            return false;
        }
        if (clock.today().isAfter(order.validUntil())) {
            return false;
        }
        return paymentEligibility.canCharge(
            order.customerId(), order.total()
        );
    }
}
```

Giờ test có thể tạo service bằng các implementation nhỏ trong bộ nhớ. Nó không cần biết JDBC, vendor SDK, API key hoặc database schema.

```java
final class InMemoryOrderRepository implements OrderRepository {
    private final Map<OrderId, Order> orders = new HashMap<>();

    void add(Order order) {
        orders.put(order.id(), order);
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return Optional.ofNullable(orders.get(id));
    }
}

final class FixedClock implements BusinessDateProvider {
    private final LocalDate today;

    FixedClock(LocalDate today) {
        this.today = today;
    }

    @Override
    public LocalDate today() {
        return today;
    }
}

final class AlwaysEligible implements PaymentEligibility {
    @Override
    public boolean canCharge(CustomerId customerId, Money amount) {
        return true;
    }
}
```

Một test cho trách nhiệm từ chối đơn hết hạn chỉ cần dữ liệu đơn, fixed clock, fake repository và policy không cản trở nhánh đang kiểm tra. Nó không cần gọi payment service thật.

```java
@Test
void rejectsOrderAfterValidityDate() {
    Order order = anOrder()
        .validUntil(LocalDate.of(2026, 5, 10))
        .build();

    InMemoryOrderRepository repository = new InMemoryOrderRepository();
    repository.add(order);

    OrderApprovalService service = new OrderApprovalService(
        repository,
        new AlwaysEligible(),
        new FixedClock(LocalDate.of(2026, 5, 11))
    );

    assertFalse(service.approve(order.id()));
}
```

Đoạn test minh họa mức setup cần thiết cho một quy tắc cụ thể. `anOrder()` là test data builder có thể cung cấp các trường bắt buộc với giá trị mặc định hợp lệ; chỉ trường liên quan đến hành vi hết hạn được thay đổi.

## 5. Đánh giá setup bằng câu hỏi, không chỉ đếm dòng

Đếm số dòng Arrange có thể giúp nhận ra test dài, nhưng không đủ để kết luận chất lượng. Hãy đánh giá setup theo nhiều chiều:

| Chiều đánh giá | Câu hỏi | Dấu hiệu cần xem xét |
|---|---|---|
| Phạm vi | Bao nhiêu thành phần phải được tạo? | Test một quy tắc nhưng khởi động gần như toàn ứng dụng |
| Hạ tầng | Có cần database, mạng hoặc broker thật không? | Unit test phụ thuộc môi trường bên ngoài |
| Dữ liệu | Bao nhiêu dữ liệu không liên quan phải tạo? | Fixture lớn vì model hoặc API đòi nhiều trường không cần cho hành vi |
| Cấu hình | Có phải đặt nhiều biến môi trường hoặc property? | Component đọc cấu hình toàn cục thay vì nhận dependency rõ ràng |
| Thời gian | Có phải chờ thật hoặc chỉnh đồng hồ hệ thống? | Test chậm, không ổn định và khó tái lập |
| Trạng thái | Có phải reset static/singleton hoặc thứ tự chạy test? | Test phụ thuộc lẫn nhau |
| Dọn dẹp | Có nhiều tài nguyên phải đóng hoặc dữ liệu phải xóa? | Test setup đang sở hữu quá nhiều hạ tầng |
| Chẩn đoán | Khi test thất bại, có biết trách nhiệm nào sai? | Nhiều tầng cùng chạy khiến nguyên nhân khó tìm |

Setup nhiều có thể hợp lý với test end-to-end hoặc migration test. Setup ít cũng có thể là dấu hiệu test không kiểm tra đủ điều kiện. Mục tiêu là mức thiết lập tối thiểu nhưng vẫn đại diện đúng cho hợp đồng đang kiểm tra.

## 6. Phân biệt setup cần thiết và setup ngẫu nhiên

**Setup cần thiết** chuẩn bị điều kiện đầu vào và collaborator liên quan trực tiếp đến trách nhiệm. **Setup ngẫu nhiên (incidental setup)** tồn tại do cách component được khởi tạo hoặc do implementation bị lộ, dù hành vi test không phụ thuộc vào nó.

Ví dụ:

- Cần một `Order` có tổng tiền và ngày hết hạn để kiểm tra quyết định phê duyệt.
- Không cần tạo schema database nếu đang kiểm tra quy tắc so sánh ngày.
- Cần fixed clock nếu quy tắc phụ thuộc ngày hiện tại.
- Không cần sửa đồng hồ hệ điều hành của máy chạy test.
- Cần một payment result giả lập nếu đang kiểm tra nhánh xử lý kết quả thanh toán.
- Không cần credential của payment provider nếu test không kiểm tra adapter thanh toán.

Hãy loại bỏ setup ngẫu nhiên bằng cách đưa quyết định khó kiểm soát ra khỏi component, truyền dependency tường minh hoặc đặt test ở đúng ranh giới.

## 7. Khi nào cần fake, stub, mock hoặc implementation thật?

Test double giúp thay collaborator, nhưng không nên dùng một loại cho mọi tình huống.

| Test double | Mục đích | Ví dụ |
|---|---|---|
| Dummy | Được truyền vào nhưng không được sử dụng trong test | Một context không liên quan đến nhánh đang kiểm tra |
| Stub | Trả kết quả định trước | Policy luôn cho phép hoặc luôn từ chối |
| Fake | Có hành vi đơn giản hoạt động trong bộ nhớ | Repository dùng `Map` thay database |
| Mock | Ghi nhận tương tác để xác minh lời gọi | Xác minh gateway nhận đúng payment request |
| Spy | Bọc đối tượng thật và quan sát một phần tương tác | Theo dõi một lời gọi khi vẫn dùng hành vi thật |

Implementation thật nên được dùng khi mục tiêu là kiểm tra chính implementation hoặc tích hợp thật. Ví dụ, repository cần database test để xác minh SQL, transaction và mapping; HTTP adapter cần test server hoặc sandbox phù hợp để xác minh giao thức. Không nên thay toàn bộ hạ tầng thật bằng mock rồi kết luận integration hoạt động đúng.

## 8. Chọn đúng loại test cho trách nhiệm

Một hệ thống thường cần nhiều loại test với mức setup khác nhau:

| Loại test | Mục tiêu | Setup thường gặp |
|---|---|---|
| Unit test | Một hàm/class hoặc một trách nhiệm nhỏ | Dữ liệu domain, fake/stub, fixed clock |
| Component test | Một component cùng các collaborator gần nó | Một số adapter hoặc hạ tầng cục bộ |
| Integration test | Hợp đồng giữa các thành phần thật | Database, broker, HTTP test server, filesystem |
| Contract test | Provider và consumer tuân thủ cùng API/schema | Test harness cho từng implementation/consumer |
| End-to-end test | Một luồng nghiệp vụ qua hệ thống tích hợp | Môi trường ứng dụng và dữ liệu gần thực tế |

Không phải mọi test đều phải có setup nhỏ. Unit test của một quy tắc nên thường không cần khởi động hạ tầng. Integration test của repository thì cần database. End-to-end test cần nhiều thành phần nhưng nên giới hạn số lượng để giữ thời gian và độ ổn định.

Nếu một test được gọi là unit test nhưng phải khởi động toàn bộ Spring context, database và broker, hãy xem xét liệu test đang kiểm tra một unit hay thực chất là integration test. Đặt tên và phân loại đúng giúp nhóm hiểu chi phí và chạy test phù hợp trong pipeline.

## 9. Setup quá lớn có thể chỉ ra trách nhiệm bị trộn

Một class có nhiều dependency có thể làm test phải tạo một object graph lớn. Điều này đôi khi cho thấy class có nhiều lý do thay đổi hoặc đang điều phối những năng lực không cùng trách nhiệm.

Ví dụ, `CustomerService` vừa xác thực hồ sơ, tính điểm, gửi email, lưu dữ liệu, đọc file cấu hình và ghi audit. Một test cho quy tắc tính điểm có thể buộc phải cung cấp tất cả collaborator dù phần lớn không liên quan.

Có thể tách:

- `CustomerEligibilityPolicy` chứa quy tắc đủ điều kiện.
- `CustomerRepository` chịu trách nhiệm lưu và đọc customer.
- `NotificationPort` gửi thông báo.
- `AuditPort` ghi nhận hành động.
- Application service điều phối use case cần các năng lực đó.

Không nên tách class chỉ để làm test ngắn hơn. Hãy tách khi các phần có trách nhiệm, lý do thay đổi hoặc hợp đồng cộng tác khác nhau. Test setup là một tín hiệu để điều tra cohesion và coupling, không phải mục tiêu kiến trúc duy nhất.

## 10. Sử dụng test data builder và fixture có kiểm soát

Khi domain object có nhiều trường bắt buộc, lặp lại constructor dài trong mọi test làm Arrange khó đọc. Test data builder có thể tạo một đối tượng mặc định hợp lệ và cho phép test chỉ thay đổi dữ liệu liên quan.

```java
final class OrderBuilder {
    private String id = "order-100";
    private CustomerId customerId = new CustomerId("customer-42");
    private String sku = "SKU-01";
    private int quantity = 1;
    private Money total = Money.of(100_000);
    private LocalDate validUntil = LocalDate.of(2026, 12, 31);
    private String paymentReference = "test-payment-001";

    OrderBuilder id(String id) {
        this.id = id;
        return this;
    }

    OrderBuilder quantity(int quantity) {
        this.quantity = quantity;
        return this;
    }

    OrderBuilder validUntil(LocalDate date) {
        this.validUntil = date;
        return this;
    }

    Order build() {
        return new Order(
            new OrderId(id), customerId, sku, quantity, total,
            validUntil, paymentReference
        );
    }
}

final class TestOrders {
    static OrderBuilder anOrder() {
        return new OrderBuilder();
    }
}
```

Test có thể viết:

```java
Order expiredOrder = TestOrders.anOrder()
    .validUntil(LocalDate.of(2026, 1, 1))
    .build();
```

Builder tốt cần có mặc định hợp lệ, tên method diễn đạt ý nghĩa nghiệp vụ và không che giấu side effect. Tránh một builder khổng lồ chứa mọi trường của mọi entity hoặc tự tạo database record, user, token và service ngầm. Nếu fixture khó hiểu, test có thể trở nên khó chẩn đoán hơn thay vì dễ đọc.

## 11. Tránh setup qua trạng thái toàn cục

Static mutable field, singleton có trạng thái, environment variable và system property có thể làm test phụ thuộc thứ tự chạy.

Ví dụ, nếu service đọc `System.getProperty("app.mode")` trực tiếp, test phải thay property toàn cục và nhớ khôi phục sau đó. Hai test chạy song song có thể ghi đè giá trị của nhau.

Hãy cân nhắc truyền cấu hình qua constructor hoặc object cấu hình bất biến:

```java
record ApprovalSettings(int maxItems, boolean allowManualReview) {}

final class ApprovalPolicy {
    private final ApprovalSettings settings;

    ApprovalPolicy(ApprovalSettings settings) {
        this.settings = settings;
    }
}
```

Điểm bootstrap đọc environment/configuration một lần và tạo `ApprovalSettings`; phần nghiệp vụ nhận giá trị rõ ràng. Test tạo settings riêng mà không sửa process-wide state.

Nếu trạng thái toàn cục là một phần thật sự của runtime, test cần cô lập và khôi phục nó bằng setup/teardown an toàn, đồng thời tránh chạy song song các test chia sẻ trạng thái đó.

## 12. Làm cho thời gian và ngẫu nhiên có thể kiểm soát

Test phụ thuộc `LocalDate.now()`, `Instant.now()` hoặc `new Random()` trực tiếp có thể thay đổi kết quả theo thời điểm chạy. Điều đó buộc test phải dùng thời gian hiện tại, chờ đến một thời điểm hoặc tạo dữ liệu ngẫu nhiên khó tái lập.

Có thể inject `java.time.Clock` của Java:

```java
import java.time.Clock;

final class ExpirationPolicy {
    private final Clock clock;

    ExpirationPolicy(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(LocalDate validUntil) {
        return LocalDate.now(clock).isAfter(validUntil);
    }
}
```

Test dùng `Clock.fixed(...)` để xác định chính xác ngày. Tương tự, có thể truyền random generator với seed cố định hoặc abstraction tạo ID để test tái lập. Chỉ inject những nguồn biến thiên có ảnh hưởng đến hành vi; không cần tạo interface cho mọi hàm tiện ích.

## 13. Đo setup và nhận diện xu hướng

Không có ngưỡng số dòng Arrange phù hợp cho mọi dự án. Tuy vậy, nhóm có thể theo dõi các dấu hiệu:

- Số dependency cần tạo để test một trách nhiệm.
- Số dịch vụ hạ tầng phải khởi động.
- Thời gian chạy test và tỷ lệ flaky.
- Số lượng fixture không liên quan đến hành vi.
- Mức độ phải sửa test khi thay implementation nội bộ.
- Số bước cleanup và trạng thái toàn cục phải reset.
- Khả năng đọc tên test để hiểu điều kiện, hành động và kết quả.

Có thể so sánh setup trước và sau khi refactor, nhưng không nên biến một tỷ lệ như “Arrange phải ngắn hơn Assert” thành quy tắc cứng. Một test mapping phức tạp có thể cần nhiều dữ liệu; một test use case nhỏ có thể chỉ cần vài đối tượng. Quan trọng là mỗi bước setup có lý do và phạm vi phù hợp.

## 14. Dấu hiệu setup cho thấy coupling hoặc cohesion cần xem lại

| Dấu hiệu | Vấn đề có thể có | Hướng điều tra |
|---|---|---|
| Test một policy cần database thật | Policy phụ thuộc repository cụ thể hoặc trách nhiệm bị trộn | Tách policy và inject repository abstraction |
| Test phải khởi động nhiều service | Unit test đang kiểm tra quá nhiều tầng | Chia unit, contract và integration test |
| Test phải tạo nhiều dependency không liên quan | Class có thể có quá nhiều trách nhiệm | Rà soát cohesion và phân tách collaborator |
| Test cần sửa static/global state | Dependency ẩn hoặc trạng thái chia sẻ | Inject configuration, clock hoặc state provider |
| Test phụ thuộc thứ tự chạy | Fixture hoặc singleton không được cô lập | Loại bỏ shared mutable state và dọn dẹp đúng cách |
| Thay implementation làm test nghiệp vụ hỏng | Test phụ thuộc chi tiết triển khai | Kiểm thử qua API/port và hành vi công khai |
| Test có quá nhiều mock tương tác | Hợp đồng quá chi tiết hoặc object graph khó dùng | Dùng fake ở ranh giới và kiểm tra kết quả quan sát được |
| Setup builder phức tạp hơn hành vi test | Domain/test fixture khó tạo hoặc model quá cứng | Thiết kế factory/builder nhỏ, xem lại model và invariant |

Một dấu hiệu không tự chứng minh thiết kế sai. Hãy xác minh mục tiêu test và loại bỏ các nguyên nhân không liên quan trước khi thay đổi kiến trúc.

## 15. Khi nào nên giữ setup lớn?

Có những trường hợp setup lớn là cần thiết:

- Kiểm tra migration database phải tạo schema và dữ liệu tương ứng.
- Kiểm tra transaction, locking hoặc query plan cần database thực hoặc môi trường tương đương.
- Kiểm tra message broker cần xác minh ack, retry, ordering và dead-letter behavior.
- Kiểm tra HTTP adapter cần test server để xác minh serialization, timeout và status mapping.
- Kiểm tra application wiring cần khởi động container để xác nhận implementation và scope được lắp ráp đúng.
- Kiểm tra end-to-end cần nhiều service để xác nhận quy trình xuyên hệ thống.

Trong các trường hợp này, setup lớn phản ánh chính ranh giới đang được kiểm tra. Cần đặt test ở đúng suite, giới hạn số lượng, dùng fixture có thể tái lập và dọn tài nguyên rõ ràng. Không nên làm test “nhẹ” bằng cách mock chính phần cần xác minh.

## 16. Quy trình đánh giá setup cho một trách nhiệm

Khi một test khó thiết lập, hãy làm theo trình tự:

1. **Viết rõ trách nhiệm.** Nêu hành vi duy nhất mà test cần xác minh.
2. **Xác định điều kiện cần.** Dữ liệu, trạng thái, thời gian và kết quả collaborator nào ảnh hưởng đến hành vi?
3. **Phân loại từng dependency.** Domain collaborator, hạ tầng, cấu hình, thời gian, trạng thái toàn cục hay runtime framework?
4. **Xác định ranh giới test.** Unit, component, contract, integration hay end-to-end?
5. **Loại setup không liên quan.** Dùng fake/stub hoặc dữ liệu trong bộ nhớ khi hạ tầng không phải mục tiêu test.
6. **Làm rõ dependency ẩn.** Đưa clock, configuration hoặc collaborator cần thiết qua constructor/tham số.
7. **Rà soát trách nhiệm class.** Nếu test cần quá nhiều collaborator, kiểm tra cohesion và trách nhiệm có bị trộn không.
8. **Tạo fixture dễ đọc.** Dùng builder nhỏ với mặc định hợp lệ và override các trường liên quan.
9. **Giữ test tích hợp ở đúng tầng.** Dùng implementation thật cho adapter, persistence và wiring khi cần.
10. **Đánh giá lại sau refactor.** Setup có giảm phần ngẫu nhiên mà vẫn giữ đúng phạm vi xác minh không?

## 17. Checklist tự đánh giá

- Hành vi được kiểm thử có được diễn đạt thành một trách nhiệm rõ ràng không?
- Mỗi bước Arrange có lý do liên quan trực tiếp đến hành vi không?
- Test có khởi động hạ tầng chỉ vì component tự tạo dependency không?
- Có thể thay dependency bằng fake hoặc stub qua constructor không?
- Dữ liệu test có chứa nhiều trường không liên quan không?
- Thời gian, random và cấu hình có được kiểm soát để test tái lập không?
- Có shared mutable state hoặc phụ thuộc thứ tự chạy không?
- Loại test có đúng với mục tiêu: unit, contract, integration hay end-to-end không?
- Test có kiểm tra hành vi công khai thay vì chi tiết implementation không?
- Nếu setup quá lớn, nguyên nhân là trách nhiệm bị trộn, dependency ẩn hay ranh giới test đặt sai?
- Nếu giữ setup lớn, nó có xác minh đúng một ranh giới tích hợp cần thiết không?
- Sau khi thay đổi implementation nội bộ, test của trách nhiệm có còn ổn định không?

## Kết luận

Setup của một bài test nên phản ánh đúng điều kiện cần để kiểm tra một trách nhiệm. Setup quá lớn có thể cho thấy dependency bị ẩn, implementation bị lộ, trạng thái khó kiểm soát hoặc class đang ôm nhiều trách nhiệm; nhưng setup lớn vẫn hợp lý khi mục tiêu là kiểm tra tích hợp thật. Hãy xác định hành vi, phân loại dependency, chọn đúng ranh giới test, dùng constructor injection và test double cho collaborator không thuộc phạm vi, đồng thời giữ integration test cho adapter và hạ tầng. Khi mỗi bước chuẩn bị đều có lý do rõ ràng, test dễ đọc, chạy ổn định và giúp đánh giá thiết kế qua mức độ độc lập của từng trách nhiệm.
