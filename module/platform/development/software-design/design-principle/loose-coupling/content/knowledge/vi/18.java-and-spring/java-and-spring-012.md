# Minh họa thay adapter lưu trữ hoặc nhà cung cấp mà giữ nguyên nghiệp vụ

## Mục tiêu

Một hệ thống có thể cần thay cơ sở dữ liệu, thư viện persistence hoặc nhà cung cấp bên ngoài khi chi phí, khả năng mở rộng, độ tin cậy hay yêu cầu vận hành thay đổi. Nếu logic nghiệp vụ gọi trực tiếp API của nhà cung cấp, thay đổi hạ tầng dễ lan vào use case và domain. Khi đó, một quyết định triển khai trở thành thay đổi nghiệp vụ trên nhiều lớp.

Thiết kế liên kết lỏng đặt một hợp đồng ổn định giữa phần nghiệp vụ và phần tích hợp. Application định nghĩa khả năng mà use case cần thông qua port; adapter triển khai port bằng công nghệ cụ thể; composition root chọn adapter và kết nối chúng. Khi thay JPA bằng JDBC, hoặc thay một cổng thanh toán bằng nhà cung cấp khác, phần nghiệp vụ tiếp tục làm việc với cùng hợp đồng.

Điều này không có nghĩa mọi nhà cung cấp đều tương đương hoặc việc chuyển đổi không cần công việc. Adapter phải ánh xạ khác biệt về dữ liệu, lỗi, transaction, tính nhất quán, bảo mật và semantics. Nếu hai nhà cung cấp có hành vi khác nhau, cần xử lý khác biệt ở ranh giới tích hợp và quyết định rõ hành vi nghiệp vụ được phép.

Bài học này minh họa cách thiết kế port, thay adapter lưu trữ hoặc provider, chọn implementation tại composition root, kiểm thử nhiều adapter theo cùng contract và chuyển đổi dữ liệu an toàn.

Sau bài học, bạn có thể:

- Phân biệt nghiệp vụ với chi tiết lưu trữ hoặc nhà cung cấp.
- Thiết kế port nhỏ do application sở hữu.
- Tách domain model khỏi entity hoặc SDK của nhà cung cấp.
- Thay adapter mà không sửa quy tắc nghiệp vụ.
- Chuyển đổi semantics và lỗi của provider thành hợp đồng ổn định.
- Chọn implementation tại composition root bằng cấu hình có kiểm tra.
- Dùng contract test và integration test để xác minh từng adapter.
- Lập kế hoạch migration, cutover và rollback khi thay hệ thống lưu trữ hoặc provider.

## 1. Xác định phần nào cần ổn định

Giả sử một use case đặt hàng cần:

1. Đọc thông tin đơn hàng.
2. Tính và kiểm tra quy tắc nghiệp vụ.
3. Yêu cầu thanh toán được ủy quyền.
4. Lưu trạng thái đơn hàng.
5. Trả kết quả cho caller.

Quy tắc như đơn hàng phải có ít nhất một dòng, số lượng phải dương, hoặc chỉ đơn ở trạng thái phù hợp mới được xác nhận thuộc về domain/application. Cách lưu đơn bằng JPA, JDBC hay document database là chi tiết triển khai. Cách gọi cổng thanh toán bằng SDK A hay HTTP API B cũng là chi tiết tích hợp.

~~~mermaid
flowchart TD
    U[Use case: place order] --> D[Domain rules]
    U --> P1[OrderRepository port]
    U --> P2[PaymentPort]
    P1 --> A1[JPA adapter]
    P1 --> A2[JDBC adapter]
    P2 --> A3[Provider A adapter]
    P2 --> A4[Provider B adapter]
    C[Composition root] -. selects and wires .-> A1
    C -. selects and wires .-> A3
~~~

Port mô tả điều application cần. Adapter chuyển đổi giữa port và công nghệ bên ngoài. Composition root tạo các implementation và truyền chúng vào use case.

Khi thay provider, thay đổi nên tập trung ở adapter, cấu hình và các kiểm thử tích hợp tương ứng. Nếu phải sửa điều kiện nghiệp vụ, tính giá hoặc quy tắc chuyển trạng thái chỉ vì SDK mới có kiểu dữ liệu khác, ranh giới tích hợp đang để lộ chi tiết nhà cung cấp.

## 2. Định nghĩa port từ nhu cầu nghiệp vụ

Port nên mô tả khả năng mà use case cần, dùng kiểu dữ liệu thuộc application/domain. Nó không nên sao chép API của database hoặc SDK bên ngoài.

Ví dụ port lưu đơn:

~~~java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
~~~

Port thanh toán:

~~~java
public interface PaymentPort {
    PaymentResult authorize(
        PaymentRequest request,
        IdempotencyKey idempotencyKey
    );
}
~~~

Các kiểu như Order, OrderId, PaymentRequest và PaymentResult thuộc ngôn ngữ của application. Chúng không nên là JPA entity, JDBC ResultSet, SDK-specific request hay response object.

Port cần đủ nhỏ cho use case. Nếu application chỉ cần tìm đơn theo ID và lưu thay đổi, không cần expose toàn bộ API của Spring Data repository như query builder, entity manager hoặc specification framework.

### 2.1. Không thiết kế port chỉ để bọc một API

Một interface có tên khác nhưng giữ nguyên mọi method của provider không tạo ranh giới có ích. Port nên thể hiện khả năng và semantics cần thiết:

- Dùng tên theo nghiệp vụ.
- Nhận kiểu dữ liệu do application sở hữu.
- Trả kết quả hoặc lỗi có ý nghĩa ổn định.
- Chỉ công bố thao tác mà consumer cần.
- Không làm lộ transaction handle, session, SDK object hoặc HTTP response không cần thiết.

Nếu application phải gọi một method chỉ tồn tại vì provider cụ thể, hãy xem liệu đó có phải nhu cầu nghiệp vụ thật hay chi tiết cần được adapter xử lý.

## 3. Giữ use case độc lập với adapter

Use case nhận port qua constructor. Nó không biết implementation nào đang được sử dụng:

~~~java
public final class PlaceOrderService {
    private final OrderRepository orders;
    private final PaymentPort payments;

    public PlaceOrderService(
        OrderRepository orders,
        PaymentPort payments
    ) {
        this.orders = Objects.requireNonNull(orders);
        this.payments = Objects.requireNonNull(payments);
    }

    public PlaceOrderResult execute(PlaceOrderCommand command) {
        Order order = Order.create(command.customerId(), command.lines());

        PaymentResult payment = payments.authorize(
            PaymentRequest.from(order),
            command.idempotencyKey()
        );

        if (!payment.authorized()) {
            return PlaceOrderResult.paymentRejected(payment.reason());
        }

        order.markPaid(payment.authorizationId());
        orders.save(order);

        return PlaceOrderResult.placed(order.id());
    }
}
~~~

Đoạn code minh họa một luồng đơn giản; hệ thống thật cần xác định transaction boundary giữa lưu đơn và gọi provider thanh toán, xử lý timeout có kết quả không xác định và đảm bảo idempotency. Điều quan trọng ở đây là use case chỉ gọi hợp đồng PaymentPort và OrderRepository. Nó không cần biết cổng thanh toán nào được dùng hay dữ liệu được lưu theo công nghệ nào.

Khi thay adapter, constructor và logic use case vẫn giữ nguyên nếu hợp đồng không đổi. Nếu cần thay đổi contract vì yêu cầu nghiệp vụ thay đổi thật, đó là một thay đổi có chủ đích và cần được review riêng.

## 4. Thay adapter lưu trữ: JPA sang JDBC

Giả sử ban đầu ứng dụng dùng JPA. Persistence adapter ánh xạ giữa domain object và JPA entity:

~~~java
@Entity
@Table(name = "orders")
class OrderJpaEntity {
    @Id
    private UUID id;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    private BigDecimal total;

    protected OrderJpaEntity() {}

    static OrderJpaEntity fromDomain(Order order) {
        OrderJpaEntity entity = new OrderJpaEntity();
        entity.id = order.id().value();
        entity.status = order.status();
        entity.total = order.total().amount();
        return entity;
    }

    Order toDomain() {
        return Order.restore(
            new OrderId(id),
            status,
            Money.vnd(total)
        );
    }
}
~~~

Adapter triển khai port:

~~~java
@Repository
final class JpaOrderRepositoryAdapter implements OrderRepository {
    private final SpringDataOrderRepository data;

    JpaOrderRepositoryAdapter(SpringDataOrderRepository data) {
        this.data = data;
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return data.findById(id.value())
            .map(OrderJpaEntity::toDomain);
    }

    @Override
    public void save(Order order) {
        data.save(OrderJpaEntity.fromDomain(order));
    }
}
~~~

Khi cần chuyển sang JDBC, tạo adapter khác nhưng giữ cùng port:

~~~java
@Repository
final class JdbcOrderRepositoryAdapter implements OrderRepository {
    private final JdbcTemplate jdbc;

    JdbcOrderRepositoryAdapter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return jdbc.query(
            "select id, status, total from orders where id = ?",
            this::mapOrder,
            id.value()
        ).stream().findFirst();
    }

    @Override
    public void save(Order order) {
        jdbc.update(
            "update orders set status = ?, total = ? where id = ?",
            order.status().name(),
            order.total().amount(),
            order.id().value()
        );
    }

    private Order mapOrder(ResultSet rs, int row) throws SQLException {
        return Order.restore(
            new OrderId(rs.getObject("id", UUID.class)),
            OrderStatus.valueOf(rs.getString("status")),
            Money.vnd(rs.getBigDecimal("total"))
        );
    }
}
~~~

PlaceOrderService không cần biết JPA hay JDBC. Việc thay đổi nằm trong persistence adapter và cấu hình wiring.

Ví dụ này giả định cả hai adapter dùng cùng schema quan hệ. Nếu chuyển sang document database, mapping, truy vấn, transaction và consistency có thể khác nhiều hơn. Khi đó cần kiểm tra kỹ semantics mà port cam kết, không chỉ tạo một class implement interface.

## 5. Thay nhà cung cấp bên ngoài qua adapter

Giả sử ứng dụng dùng Provider A để thanh toán. SDK của A có kiểu request và response riêng. Không nên đưa các kiểu này vào application.

Adapter A chuyển kiểu application sang SDK:

~~~java
final class ProviderAPaymentAdapter implements PaymentPort {
    private final ProviderAClient client;

    ProviderAPaymentAdapter(ProviderAClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult authorize(
        PaymentRequest request,
        IdempotencyKey key
    ) {
        ProviderAResponse response = client.authorize(
            ProviderARequest.from(request),
            key.value()
        );

        return PaymentResult.fromProviderA(response);
    }
}
~~~

Khi đổi sang Provider B, adapter mới ánh xạ cùng hợp đồng:

~~~java
final class ProviderBPaymentAdapter implements PaymentPort {
    private final ProviderBClient client;

    ProviderBPaymentAdapter(ProviderBClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult authorize(
        PaymentRequest request,
        IdempotencyKey key
    ) {
        ProviderBResult response = client.createAuthorization(
            ProviderBPayload.from(request),
            key.value()
        );

        return PaymentResult.fromProviderB(response);
    }
}
~~~

Application vẫn nhận PaymentResult có ngữ nghĩa ổn định, ví dụ authorized, declined hoặc pending. Adapter chuyển đổi status và lỗi riêng của provider sang các trạng thái mà use case hiểu.

Không nên chỉ đổi tên enum cho giống nhau nếu hai provider có semantics khác nhau. Ví dụ, một provider trả authorized khi đã giữ hạn mức, provider khác trả accepted khi mới nhận request xử lý bất đồng bộ. Hai kết quả này không tương đương. Hợp đồng cần phân biệt pending với authorized để nghiệp vụ không đánh dấu thanh toán hoàn tất quá sớm.

## 6. Composition root chọn implementation

Lựa chọn adapter thuộc về composition root, thường là cấu hình Spring hoặc bootstrap code. Application service không tự đọc cấu hình hoặc tra cứu provider.

Ví dụ cấu hình theo loại storage:

~~~yaml
orders:
  storage: jpa
~~~

Một cấu hình Spring có thể chọn adapter:

~~~java
@Configuration
class OrderStorageConfiguration {

    @Bean
    @ConditionalOnProperty(
        name = "orders.storage",
        havingValue = "jpa"
    )
    OrderRepository jpaOrderRepository(
        SpringDataOrderRepository data
    ) {
        return new JpaOrderRepositoryAdapter(data);
    }

    @Bean
    @ConditionalOnProperty(
        name = "orders.storage",
        havingValue = "jdbc"
    )
    OrderRepository jdbcOrderRepository(JdbcTemplate jdbc) {
        return new JdbcOrderRepositoryAdapter(jdbc);
    }
}
~~~

Cần xác định rõ default và hành vi khi cấu hình không hợp lệ. Nếu không có implementation nào được tạo, ứng dụng nên fail-fast khi startup với thông báo dễ hiểu, thay vì khởi động rồi thất bại khi use case đầu tiên chạy.

Có thể dùng enum cấu hình hoặc typed properties để giới hạn giá trị hợp lệ. Không để business service tự gọi ApplicationContext.getBean hoặc dùng string key để tìm implementation.

Với Spring, cần bảo đảm mỗi profile chỉ tạo đúng một bean cho port tương ứng, hoặc có cơ chế lựa chọn tường minh khi nhiều adapter cùng được đăng ký.

## 7. Giữ semantics ổn định khi adapter thay đổi

Adapter không chỉ chuyển kiểu dữ liệu. Nó phải bảo vệ semantics mà application mong đợi.

Với storage, cần làm rõ:

- ID được tạo ở đâu và có ổn định không?
- save là insert, update hay upsert?
- findById có trả dữ liệu đã commit không?
- Thứ tự truy vấn có được bảo đảm không?
- Pagination có dùng cùng quy tắc sắp xếp không?
- Transaction và isolation level có tương đương không?
- Có optimistic locking hoặc version check không?
- Null, precision và timezone được biểu diễn thế nào?
- Một lỗi duplicate key được ánh xạ ra sao?

Với provider bên ngoài, cần làm rõ:

- Timeout có nghĩa request chưa được xử lý hay kết quả chưa biết?
- Retry có thể tạo giao dịch trùng không?
- Idempotency key được giữ bao lâu?
- Status có đồng nghĩa giữa các provider không?
- Rate limit và quota được xử lý thế nào?
- Webhook có thể đến trước response đồng bộ không?
- Provider có hỗ trợ cancel, refund hoặc reconciliation giống nhau không?

Nếu adapter không thể đáp ứng một phần hợp đồng, không được giả vờ thành công. Có thể cần điều chỉnh port để biểu diễn giới hạn thực tế, hoặc xác định rằng provider mới không phù hợp với use case.

## 8. Xử lý khác biệt dữ liệu bằng mapping ở adapter

Domain model không nên bị biến dạng để phù hợp với schema của một provider. Adapter chịu trách nhiệm chuyển đổi.

Ví dụ, provider A dùng trạng thái SUCCESS, provider B dùng SETTLED, trong khi application dùng PaymentStatus.CAPTURED. Adapter có thể ánh xạ từng trạng thái:

~~~java
PaymentStatus mapProviderAStatus(String value) {
    return switch (value) {
        case "SUCCESS" -> PaymentStatus.CAPTURED;
        case "PENDING" -> PaymentStatus.PENDING;
        case "DECLINED" -> PaymentStatus.DECLINED;
        default -> PaymentStatus.UNKNOWN;
    };
}
~~~

Nếu UNKNOWN không thể được xử lý an toàn, adapter cần trả lỗi integration rõ ràng hoặc trạng thái chưa xác định. Không được ánh xạ mọi giá trị lạ thành CAPTURED chỉ để tránh lỗi.

Với storage, adapter có thể ánh xạ cột cũ, tên trường khác hoặc dữ liệu lịch sử sang domain model. Nhưng mapping cần bảo toàn invariant. Nếu dữ liệu cũ không thể biểu diễn bằng domain model hiện tại, cần migration hoặc chính sách xử lý dữ liệu không hợp lệ.

## 9. Transaction và consistency là một phần của hợp đồng

Thay adapter lưu trữ có thể làm thay đổi transaction behavior. Ví dụ, JPA adapter tham gia transaction do Spring quản lý, còn một adapter mới ghi vào hai kho dữ liệu hoặc gọi remote storage không thể dùng cùng transaction ACID.

Application không nên giả định mọi adapter có cùng guarantee nếu port không định nghĩa điều đó.

Hãy xác định:

- Các thao tác nào phải atomic?
- Có cần read-your-writes không?
- Có chấp nhận eventual consistency không?
- Khi save lỗi, use case nhận loại lỗi nào?
- Có optimistic concurrency hoặc version token không?
- Có cần outbox để phát event sau commit không?

Nếu use case cần lưu đơn và phát OrderPlaced event, không nên giả định database transaction tự bao trùm broker. Outbox pattern có thể giúp ghi dữ liệu và event record trong cùng transaction, rồi publisher gửi event sau đó.

Nếu provider thanh toán là hệ thống từ xa, database transaction không thể rollback một khoản tiền đã capture. Cần quy trình saga/compensation hoặc trạng thái pending phù hợp. Thay provider không được làm mất những bảo đảm nghiệp vụ này.

## 10. Kiểm thử cùng một contract trên nhiều adapter

Khi nhiều adapter implement cùng port, hãy chạy một bộ contract test chung để xác nhận semantics giống nhau ở mức application mong đợi.

Ví dụ bộ test cho OrderRepository:

~~~java
abstract class OrderRepositoryContract {

    protected abstract OrderRepository repository();

    @Test
    void savesAndFindsOrder() {
        Order order = sampleOrder();

        repository().save(order);

        Order loaded = repository()
            .findById(order.id())
            .orElseThrow();

        assertEquals(order.id(), loaded.id());
        assertEquals(order.status(), loaded.status());
        assertEquals(order.total(), loaded.total());
    }
}
~~~

Adapter JPA và JDBC có thể kế thừa contract test này, đồng thời chạy với database test riêng:

~~~java
class JpaOrderRepositoryContractTest
    extends OrderRepositoryContract {
    // create JPA adapter backed by test database
}

class JdbcOrderRepositoryContractTest
    extends OrderRepositoryContract {
    // create JDBC adapter backed by test database
}
~~~

Bộ contract chung kiểm tra hành vi port. Integration test riêng vẫn cần xác nhận mapping, transaction, index, locking và cách adapter làm việc với database cụ thể.

Với PaymentPort, contract có thể kiểm tra:

- Authorization thành công trả authorization ID.
- Decline được biểu diễn thành declined, không phải exception chung.
- Timeout có kết quả không xác định được phân biệt với decline.
- Retry cùng idempotency key không tạo giao dịch trùng.
- Provider-specific response được ánh xạ đúng.
- Lỗi xác thực hoặc rate limit được phân loại phù hợp.

Không thể giả định test giả lập đủ chứng minh provider bên ngoài. Cần có sandbox contract/integration test khi phù hợp và kiểm soát chi phí, quota, dữ liệu test.

## 11. Kiểm thử use case không phụ thuộc adapter cụ thể

Application test nên dùng fake port để xác nhận quy tắc nghiệp vụ:

~~~java
@Test
void doesNotMarkOrderPaidWhenPaymentIsDeclined() {
    InMemoryOrderRepository orders = new InMemoryOrderRepository();
    StubPaymentPort payments = StubPaymentPort.declined();

    PlaceOrderService service =
        new PlaceOrderService(orders, payments);

    PlaceOrderResult result = service.execute(sampleCommand());

    assertTrue(result.paymentRejected());
    assertTrue(orders.findAll().isEmpty());
}
~~~

Test này không cần biết storage đang dùng JPA hay JDBC, hoặc provider thanh toán là A hay B. Nó xác nhận use case tuân thủ quy tắc: khi thanh toán bị từ chối, đơn không được đánh dấu đã thanh toán.

Các loại kiểm thử bổ sung:

- **Domain unit test:** bảo vệ invariant và state transition.
- **Application unit test:** dùng fake port để kiểm tra orchestration.
- **Adapter contract test:** mọi implementation đáp ứng cùng port.
- **Adapter integration test:** xác nhận mapping và semantics của công nghệ thật.
- **Composition test:** đúng adapter được chọn theo cấu hình.
- **End-to-end test:** luồng nghiệp vụ quan trọng hoạt động trong môi trường gần production.

## 12. Chuyển đổi storage an toàn

Thay adapter không đồng nghĩa chỉ đổi một property. Nếu dữ liệu đang nằm trong kho cũ, cần kế hoạch migration.

Một quy trình điển hình:

1. **Kiểm kê dữ liệu và truy vấn:** xác định bảng, index, constraint, sequence, query và batch job đang dùng.
2. **Định nghĩa target model:** xác nhận domain có thể biểu diễn dữ liệu ở kho mới mà không mất semantics.
3. **Xây adapter mới:** triển khai cùng port và chạy contract test.
4. **Chuẩn bị schema hoặc collection:** tạo cấu trúc mới và kiểm tra quyền truy cập.
5. **Backfill dữ liệu:** chuyển dữ liệu lịch sử và đối soát số lượng, checksum hoặc invariant.
6. **Kiểm thử đọc:** so sánh kết quả truy vấn giữa kho cũ và mới với tập dữ liệu đại diện.
7. **Chọn chiến lược ghi:** xác định nguồn dữ liệu chuẩn trong giai đoạn chuyển đổi.
8. **Cutover có kiểm soát:** chuyển traffic hoặc cấu hình sang adapter mới theo từng bước.
9. **Theo dõi:** quan sát lỗi, latency, dữ liệu lệch và các chỉ số nghiệp vụ.
10. **Rollback hoặc hoàn tất:** giữ khả năng quay lại trong giới hạn an toàn; chỉ retire kho cũ sau khi có bằng chứng.

Không nên dual-write tùy tiện vào hai kho. Nếu một lần ghi thành công ở kho A nhưng thất bại ở kho B, dữ liệu sẽ lệch. Nếu bắt buộc dual-write, cần cơ chế retry, idempotency, đối soát và xác định source of truth. Có thể dùng outbox hoặc CDC tùy kiến trúc.

## 13. Chuyển nhà cung cấp bên ngoài an toàn

Với provider như thanh toán, email, lưu trữ tệp hoặc định danh, cần đánh giá cả hành vi đồng bộ và bất đồng bộ.

Trước khi thay provider:

- So sánh khả năng API và semantics.
- Kiểm tra SLA, quota, rate limit và chi phí.
- Xác định cách xác thực và quản lý secret.
- So sánh timeout, retry và idempotency.
- Kiểm tra webhook, event và thứ tự thông điệp.
- Xác định cách reconciliation khi kết quả không rõ.
- Kiểm tra yêu cầu dữ liệu, vùng lưu trữ và tuân thủ.
- Xác định khả năng sandbox và test account.

Có thể rollout theo từng nhóm traffic nếu nghiệp vụ cho phép. Nhưng không nên phân luồng tùy tiện theo request nếu cùng một customer/order có thể bị xử lý bởi hai provider với trạng thái và dữ liệu không đồng nhất. Cần xác định khóa định tuyến, nguồn dữ liệu chuẩn và cách tra cứu giao dịch cũ.

Với payment, giao dịch đã tạo ở provider cũ thường cần tiếp tục được truy vấn, refund hoặc reconcile tại chính provider đó. Thay provider cho giao dịch mới không có nghĩa chuyển quyền sở hữu các giao dịch lịch sử.

## 14. Giữ adapter thay thế được nhưng không che giấu khác biệt

Một port ổn định không nên ép mọi provider vào một abstraction quá nghèo hoặc giả định sai.

Ví dụ, hai nhà cung cấp có thể khác nhau:

- Provider A hỗ trợ authorization rồi capture riêng.
- Provider B chỉ hỗ trợ charge ngay.
- Provider A hỗ trợ refund từng phần.
- Provider B chỉ refund toàn phần.
- Một storage hỗ trợ transaction đa bản ghi.
- Storage khác chỉ bảo đảm atomicity theo document.

Nếu use case cần khả năng cụ thể mà provider mới không có, có ba lựa chọn:

1. Không chọn provider đó vì không đáp ứng yêu cầu.
2. Thiết kế một capability bổ sung có kiểu rõ và use case chỉ phụ thuộc khi cần.
3. Thay đổi nghiệp vụ có chủ đích nếu tổ chức chấp nhận semantics mới.

Không nên giấu giới hạn bằng adapter giả lập hành vi không được provider hỗ trợ. Ví dụ, không trả success cho capture nếu provider chỉ mới nhận yêu cầu bất đồng bộ.

Có thể dùng capability interface nhỏ:

~~~java
public interface RefundPort {
    RefundResult refund(
        PaymentReference payment,
        Money amount,
        IdempotencyKey key
    );
}
~~~

Nếu một provider không hỗ trợ refund một phần, adapter phải trả kết quả không hỗ trợ theo hợp đồng hoặc không được đăng ký cho use case yêu cầu capability đó.

## 15. Theo dõi adapter sau khi chuyển đổi

Khi adapter mới được đưa vào production, cần metric theo use case và provider để phát hiện sai khác.

Theo dõi:

- Tỷ lệ thành công/thất bại theo adapter.
- Latency percentile và timeout.
- Retry và idempotency conflict.
- Lỗi mapping hoặc giá trị provider không nhận diện.
- Số bản ghi được đọc/ghi và lỗi đối soát.
- Transaction rollback và optimistic lock conflict.
- Queue backlog hoặc webhook delay.
- Kết quả nghiệp vụ như số đơn đặt thành công, số thanh toán pending.

Không chỉ theo dõi HTTP 2xx hoặc database connection. Adapter có thể trả thành công về kỹ thuật nhưng ánh xạ sai semantics. Nên có metric nghiệp vụ và log correlation ID để truy vết một use case qua ranh giới.

Tránh ghi secret, thông tin thẻ hoặc dữ liệu cá nhân nhạy cảm vào log. Chỉ lưu định danh và metadata cần thiết cho điều tra.

## 16. Những sai lầm thường gặp

**Đưa SDK hoặc entity của provider vào domain/application.** Use case bị khóa vào công nghệ. Dùng kiểu application và adapter mapping.

**Tạo interface sao chép nguyên API nhà cung cấp.** Port không bảo vệ được thay đổi. Thiết kế theo nhu cầu consumer và semantics nghiệp vụ.

**Giả định mọi adapter có hành vi giống nhau.** Transaction, consistency, timeout và status có thể khác. Xác định guarantee trong contract và kiểm thử từng implementation.

**Chỉ đổi cấu hình mà không kiểm thử adapter mới.** Application có thể khởi động nhưng lỗi khi chạy thao tác thực. Chạy contract, integration và composition test.

**Ép provider thiếu capability vào interface quá rộng.** Adapter phải giả vờ hỗ trợ hoặc trả kết quả sai. Tách capability hoặc không chọn provider đó.

**Dual-write mà không có cơ chế đối soát.** Dữ liệu hai kho có thể lệch. Xác định source of truth, idempotency và recovery.

**Chuyển dữ liệu nhưng không kiểm tra semantics.** Số lượng bản ghi bằng nhau không chứng minh giá trị đúng. Đối soát invariant, đơn vị, timezone và trạng thái.

**Đổi provider mà bỏ giao dịch lịch sử.** Webhook, refund hoặc reconciliation có thể vẫn cần provider cũ. Duy trì khả năng xử lý dữ liệu và giao dịch cũ trong thời hạn cần thiết.

**Dùng service locator để chọn adapter.** Consumer phải biết key hoặc container. Để composition root chọn và inject implementation.

**Tách abstraction quá sớm.** Interface không có nhu cầu thay đổi thực tế làm tăng mapping và lớp. Tạo port khi nó bảo vệ ranh giới có ý nghĩa.

## 17. Quy trình review một thay đổi adapter/provider

Khi thay storage hoặc provider, reviewer có thể dùng trình tự sau:

1. **Xác định use case được bảo vệ:** nghiệp vụ nào phải giữ nguyên?
2. **Đọc port:** hợp đồng có diễn đạt đúng nhu cầu application không?
3. **So sánh semantics:** adapter cũ và mới có cùng guarantee không?
4. **Kiểm tra mapping:** kiểu dữ liệu, trạng thái, lỗi, đơn vị và timezone có được chuyển đúng không?
5. **Kiểm tra wiring:** composition root chọn đúng implementation và fail-fast khi config sai không?
6. **Chạy contract test:** cả hai adapter có đáp ứng cùng hành vi công bố không?
7. **Chạy integration test:** transaction, query, SDK, webhook và lifecycle có hoạt động không?
8. **Kiểm tra migration:** dữ liệu cũ được chuyển và đối soát thế nào?
9. **Kiểm tra rollback:** có thể quay lại mà không mất hoặc xử lý trùng dữ liệu không?
10. **Quan sát sau deploy:** metric kỹ thuật và nghiệp vụ có xác nhận hành vi tương đương không?

Bảng kiểm nhanh:

| Tiêu chí | Bằng chứng cần có |
|---|---|
| Nghiệp vụ không đổi | Unit test domain/application giữ nguyên |
| Port ổn định | Chữ ký dùng kiểu application, không lộ SDK/ORM |
| Adapter mới đúng | Contract test pass |
| Công nghệ tích hợp đúng | Integration test với database/provider phù hợp |
| Wiring đúng | Composition test và validation cấu hình |
| Semantics không bị đổi | Mapping test cho status, tiền, thời gian và lỗi |
| Migration an toàn | Backfill, reconciliation và cutover plan |
| Rollback khả thi | Kế hoạch source of truth và dữ liệu phát sinh |
| Production có thể quan sát | Metric, alert, correlation và runbook |

## Kết luận

Có thể thay adapter lưu trữ hoặc nhà cung cấp mà giữ nguyên nghiệp vụ khi application sở hữu một port ổn định, domain không phụ thuộc kiểu của công nghệ bên ngoài và adapter chịu trách nhiệm ánh xạ dữ liệu, lỗi cùng semantics. Composition root chọn implementation và truyền vào use case. Cùng một contract test cần được chạy cho các adapter, kết hợp integration test để xác nhận guarantee riêng của từng công nghệ. Với thay đổi storage hoặc provider đang phục vụ production, phải quản lý migration, consistency, idempotency, cutover và rollback. Mục tiêu không phải làm mọi nhà cung cấp giống hệt nhau, mà là giữ quy tắc nghiệp vụ ổn định và thể hiện rõ những khác biệt mà hệ thống thực sự phải xử lý.
