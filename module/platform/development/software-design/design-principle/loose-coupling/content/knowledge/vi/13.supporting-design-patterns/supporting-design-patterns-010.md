# Ports and Adapters để bảo vệ logic bên trong khỏi công nghệ bên ngoài

Một ứng dụng có thể cần nhận yêu cầu qua HTTP, đọc dữ liệu từ database, gọi dịch vụ thanh toán, phát sự kiện lên message broker và gửi thông báo. Nếu logic nghiệp vụ gọi trực tiếp framework, ORM, SDK hoặc giao thức của các hệ thống này, quyết định nghiệp vụ sẽ bị gắn với công nghệ cụ thể. Khi đổi database, thay nhà cung cấp hoặc thêm một cách giao tiếp mới, thay đổi có thể lan sâu vào phần lõi.

Kiến trúc **Ports and Adapters** (còn gọi là Hexagonal Architecture) tổ chức ứng dụng quanh logic bên trong và các hợp đồng cộng tác. **Port** mô tả khả năng hoặc nhu cầu mà phần lõi công bố hay sử dụng. **Adapter** chuyển đổi một công nghệ hoặc giao thức bên ngoài thành cách tương tác phù hợp với port đó.

Phần lõi tập trung vào quy tắc và ca sử dụng. Adapter chịu trách nhiệm chuyển đổi dữ liệu, gọi framework hoặc giao tiếp với hệ thống bên ngoài. Nhờ đó, phần lõi không cần biết yêu cầu đến từ trình duyệt, ứng dụng dòng lệnh hay message broker; nó cũng không cần biết dữ liệu được lưu bằng PostgreSQL, tệp hay một dịch vụ từ xa.

Mục tiêu của mô hình này là kiểm soát hướng phụ thuộc và nơi biến đổi xảy ra. Nó không yêu cầu tạo interface cho mọi lớp hoặc loại bỏ mọi công nghệ khỏi ứng dụng.

## 1. Ý tưởng cốt lõi: phần lõi và các phía bên ngoài

Hãy xem một hệ thống đặt hàng. Người dùng có thể đặt hàng qua REST API; nhân viên có thể tạo đơn từ giao diện nội bộ; một hệ thống đối tác có thể gửi lệnh đặt hàng qua message. Dù đầu vào khác nhau, các yêu cầu vẫn cần tuân thủ cùng quy tắc đặt hàng.

Phần lõi nên cung cấp một khả năng nghiệp vụ như PlaceOrder. Nó nhận dữ liệu theo mô hình của ứng dụng, kiểm tra điều kiện và điều phối các nhu cầu như lưu đơn hàng hoặc thu tiền. Các adapter chuyển đổi từng giao thức bên ngoài sang hợp đồng mà phần lõi hiểu.

~~~mermaid
flowchart TB
    subgraph OUT["Các phía bên ngoài"]
        HTTP[REST Controller]
        CLI[Command Line]
        MSG[Message Consumer]
        DB[(Database)]
        PAY[Payment Provider]
        BUS[Message Broker]
    end
    subgraph CORE["Phần lõi ứng dụng"]
        IN[Inbound Port / Use Case]
        APP[Application Service]
        DOMAIN[Domain Model and Policies]
        OUTPORTS[Outbound Ports]
        IN --> APP
        APP --> DOMAIN
        APP --> OUTPORTS
    end
    HTTP --> IN
    CLI --> IN
    MSG --> IN
    OUTPORTS --> DB
    OUTPORTS --> PAY
    OUTPORTS --> BUS
~~~

Sơ đồ cho thấy nhiều adapter có thể gọi cùng một use case; một use case cũng có thể sử dụng nhiều port để yêu cầu khả năng từ bên ngoài. Trong mã nguồn, outbound adapter hiện thực các port do phần lõi định nghĩa. Vì vậy, chi tiết kỹ thuật phụ thuộc vào hợp đồng bên trong, còn logic bên trong không phụ thuộc vào SDK hoặc framework cụ thể.

Hình lục giác trong tên Hexagonal Architecture chỉ là cách minh họa một lõi có nhiều mặt giao tiếp. Số cạnh không biểu thị số lượng port và cũng không có nghĩa hệ thống phải được chia thành đúng sáu phần.

## 2. Port là gì?

Port là hợp đồng mô tả một điểm tương tác có ý nghĩa. Nó xác định phần lõi cần cung cấp hoặc cần sử dụng điều gì, với ngữ nghĩa và kiểu dữ liệu phù hợp với ứng dụng.

Có hai nhóm port chính:

### Inbound port (driving port)

Inbound port mô tả khả năng mà phần lõi cung cấp cho bên ngoài. Nó thường biểu diễn một ca sử dụng hoặc một hành động ứng dụng:

- Đặt hàng.
- Hủy đơn hàng.
- Tìm thông tin đơn hàng.
- Xác nhận thanh toán.
- Tính báo giá.

Một inbound adapter như HTTP controller, CLI handler hoặc message consumer gọi port này. Phần lõi không cần biết ai gọi hoặc giao thức nào đã mang yêu cầu đến.

### Outbound port (driven port)

Outbound port mô tả khả năng mà phần lõi cần một thành phần bên ngoài cung cấp:

- Lưu và đọc đơn hàng.
- Yêu cầu thanh toán.
- Gửi thông báo.
- Đọc thời gian hiện tại.
- Phát sự kiện.

Phần lõi định nghĩa hợp đồng theo nhu cầu của nó. Adapter ở hạ tầng hiện thực hợp đồng đó bằng database, SDK, HTTP client hoặc broker cụ thể.

| Loại port | Ai sở hữu hợp đồng? | Ai sử dụng hoặc hiện thực? | Ví dụ |
| --- | --- | --- | --- |
| Inbound | Application/core | Inbound adapter gọi; application service cung cấp khả năng | PlaceOrderUseCase |
| Outbound | Application/core | Application service gọi; outbound adapter hiện thực | OrderRepository, PaymentPort |

Tên gọi inbound/outbound đôi khi được dùng khác nhau giữa các tài liệu kiến trúc. Điều cần giữ nhất quán là xác định port thuộc về nhu cầu nào, ai sở hữu hợp đồng và chiều gọi đi qua ranh giới ra sao.

## 3. Adapter là gì?

Adapter nối một port với một công nghệ, giao thức hoặc hệ thống cụ thể. Nó chịu trách nhiệm chuyển đổi hình dạng dữ liệu và ngữ nghĩa cần thiết ở ranh giới.

### Inbound adapter

Inbound adapter nhận yêu cầu từ bên ngoài, xác thực cấu trúc giao thức, chuyển dữ liệu thành command/query nội bộ và gọi inbound port. Ví dụ:

- REST controller chuyển JSON và HTTP headers thành PlaceOrderCommand.
- CLI handler chuyển tham số dòng lệnh thành command.
- Message consumer giải mã event rồi gọi use case.
- Giao diện desktop gọi application service qua một module API.

Inbound adapter không nên tự chứa toàn bộ quy tắc nghiệp vụ. Nó có thể kiểm tra định dạng HTTP hoặc quyền ở tầng giao tiếp, nhưng quyết định nghiệp vụ thuộc phần lõi.

### Outbound adapter

Outbound adapter nhận lời gọi từ phần lõi và thực hiện nó bằng công nghệ cụ thể:

- JpaOrderRepository lưu đơn hàng qua ORM.
- ProviderPaymentAdapter gọi SDK thanh toán.
- KafkaEventPublisher phát event lên Kafka.
- SmtpNotificationAdapter gửi email.
- SystemClockAdapter cung cấp thời gian hệ thống.

Adapter cũng chuyển kết quả và lỗi của công nghệ ngoài thành kiểu dữ liệu và lỗi theo hợp đồng nội bộ. Không để kiểu entity ORM, exception SDK hoặc response HTTP của provider lan ngược vào domain.

## 4. Ví dụ xuyên suốt: ca sử dụng đặt hàng

Giả sử ứng dụng cần nhận một yêu cầu đặt hàng, lưu đơn và yêu cầu thanh toán. Ta bắt đầu bằng hợp đồng inbound:

~~~java
public record PlaceOrderCommand(
        CustomerId customerId,
        List<OrderLineRequest> lines,
        PaymentRequestId paymentRequestId
) {}

public interface PlaceOrderUseCase {
    PlaceOrderResult place(PlaceOrderCommand command);
}
~~~

Kết quả của ca sử dụng dùng ngôn ngữ nội bộ:

~~~java
public record PlaceOrderResult(
        OrderId orderId,
        OrderStatus status
) {}
~~~

Phần lõi cần các khả năng lưu đơn và thanh toán, vì vậy nó định nghĩa outbound ports:

~~~java
public interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(OrderId id);
}

public interface PaymentPort {
    PaymentOutcome collect(
            OrderId orderId,
            Money amount,
            PaymentRequestId requestId
    );
}
~~~

Application service điều phối ca sử dụng:

~~~java
public final class PlaceOrderService implements PlaceOrderUseCase {
    private final OrderRepository orders;
    private final PaymentPort payments;

    public PlaceOrderService(
            OrderRepository orders,
            PaymentPort payments
    ) {
        this.orders = orders;
        this.payments = payments;
    }

    @Override
    public PlaceOrderResult place(PlaceOrderCommand command) {
        Order order = Order.create(
                command.customerId(),
                command.lines()
        );

        orders.save(order);

        PaymentOutcome outcome = payments.collect(
                order.id(),
                order.total(),
                command.paymentRequestId()
        );

        order.applyPaymentOutcome(outcome);
        orders.save(order);

        return new PlaceOrderResult(order.id(), order.status());
    }
}
~~~

Đây là ví dụ luồng đơn giản để làm rõ ranh giới. Trong hệ thống thật, cần xác định transaction, idempotency và trạng thái khi thanh toán đã được xử lý nhưng lần ghi thứ hai thất bại. Không nên giả định transaction database có thể bao trùm một nhà cung cấp thanh toán bên ngoài. Với quy trình phân tán, có thể cần trạng thái chờ, outbox, reconciliation hoặc saga.

Inbound adapter HTTP chuyển request sang command:

~~~java
@RestController
public final class OrderController {
    private final PlaceOrderUseCase placeOrder;

    public OrderController(PlaceOrderUseCase placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping("/orders")
    public ResponseEntity<PlaceOrderResponse> create(
            @RequestBody CreateOrderRequest request
    ) {
        PlaceOrderCommand command = new PlaceOrderCommand(
                CustomerId.parse(request.customerId()),
                request.lines().stream()
                        .map(OrderLineRequest::from)
                        .toList(),
                PaymentRequestId.parse(request.paymentRequestId())
        );

        PlaceOrderResult result = placeOrder.place(command);
        return ResponseEntity.ok(PlaceOrderResponse.from(result));
    }
}
~~~

Controller biết HTTP, JSON và DTO của API. Nó không cần biết đơn hàng được lưu bằng JPA hay thanh toán qua nhà cung cấp nào.

Outbound adapter hiện thực port bằng database:

~~~java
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

    @Override
    public Optional<Order> findById(OrderId id) {
        return repository.findById(id.value())
                .map(mapper::toDomain);
    }
}
~~~

Một adapter khác hiện thực thanh toán:

~~~java
public final class ProviderPaymentAdapter implements PaymentPort {
    private final ProviderClient client;

    public ProviderPaymentAdapter(ProviderClient client) {
        this.client = client;
    }

    @Override
    public PaymentOutcome collect(
            OrderId orderId,
            Money amount,
            PaymentRequestId requestId
    ) {
        ProviderResponse response = client.charge(
                orderId.value(),
                amount.toProviderAmount(),
                requestId.value()
        );

        return switch (response.status()) {
            case "APPROVED" -> PaymentOutcome.approved(
                    PaymentReference.from(response.reference())
            );
            case "PENDING" -> PaymentOutcome.pending();
            case "DECLINED" -> PaymentOutcome.declined();
            default -> throw new UnknownProviderStatusException(
                    response.status()
            );
        };
    }
}
~~~

Adapter chuyển đổi kiểu dữ liệu và trạng thái của provider sang PaymentOutcome. Phần lõi không cần import ProviderClient hoặc ProviderResponse. Trong implementation thực tế, cần ánh xạ trạng thái theo ngữ nghĩa hợp đồng của provider; không suy diễn rằng APPROVED luôn đồng nghĩa với đã quyết toán nếu provider chỉ xác nhận cấp phép.

## 5. Hướng phụ thuộc: lõi định nghĩa nhu cầu, adapter phụ thuộc vào lõi

Một mục tiêu quan trọng của Ports and Adapters là đảo hướng phụ thuộc mã nguồn ở ranh giới:

- Application service phụ thuộc vào outbound port.
- Outbound adapter hiện thực port đó.
- Inbound adapter gọi inbound port.
- Domain model không phụ thuộc vào framework hoặc công nghệ vận chuyển.
- Composition root biết cả phần lõi lẫn adapter để nối chúng.

~~~mermaid
flowchart LR
    subgraph CORE["Inside: Application Core"]
        USE[PlaceOrderUseCase]
        SVC[PlaceOrderService]
        REPO[OrderRepository Port]
        PAY[PaymentPort]
        SVC -. "implements" .-> USE
        SVC --> REPO
        SVC --> PAY
    end
    WEB[HTTP Controller] --> USE
    CLI[CLI Adapter] --> USE
    JPA[JpaOrderRepository] -. "implements" .-> REPO
    PROVIDER[ProviderPaymentAdapter] -. "implements" .-> PAY
~~~

Các mũi tên trong sơ đồ cần được đọc theo quan hệ hợp đồng: service gọi port; adapter thực hiện port; inbound adapter gọi use case. Dù adapter ở ngoài cùng sử dụng công nghệ cụ thể, hợp đồng mà nó thực hiện thuộc về phần lõi.

Đây là cách áp dụng Dependency Inversion Principle. Chính sách cấp cao không phải tham chiếu trực tiếp đến chi tiết cấp thấp. Cả hai gặp nhau ở abstraction có ngữ nghĩa của ứng dụng.

## 6. Composition root nối các port và adapter

Ports và adapters không tự kết nối chỉ vì đã có interface. Ứng dụng cần một composition root để chọn implementation và tạo object graph.

~~~java
DataSource dataSource = createDataSource(config.database());
ProviderClient providerClient = createProviderClient(config.payment());

OrderRepository orders = new JpaOrderRepository(
        new SpringDataOrderRepositoryImpl(dataSource),
        new OrderMapper()
);
PaymentPort payments = new ProviderPaymentAdapter(providerClient);

PlaceOrderUseCase placeOrder =
        new PlaceOrderService(orders, payments);

OrderController controller = new OrderController(placeOrder);
~~~

Trong ứng dụng dùng DI container, việc đăng ký bean có thể thay cho phần ghép nối thủ công. Dù dùng cách nào, việc chọn implementation vẫn thuộc ranh giới khởi tạo. Không để domain service tự tìm bean hoặc tự khởi tạo SDK.

Composition root cũng xác định vòng đời: HTTP client và connection pool thường được chia sẻ theo phạm vi ứng dụng; request context hoặc unit of work có thể có vòng đời ngắn hơn. Cần bảo đảm dependency có vòng đời tương thích và được đóng đúng cách khi ứng dụng dừng.

## 7. Thiết kế port theo nhu cầu của phần lõi

Một port tốt phản ánh nhu cầu của consumer nội bộ, không sao chép API của thư viện bên ngoài. Khi thiết kế port, hãy cân nhắc:

### Dùng ngôn ngữ miền hoặc ngôn ngữ use case

Port thanh toán nên nhận OrderId, Money và PaymentRequestId nếu đó là những khái niệm mà ứng dụng sở hữu. Không nên bắt application service tạo ProviderChargeRequest chỉ để gọi một interface.

### Giữ hợp đồng nhỏ và có mục đích

Nếu một use case chỉ cần lưu đơn, không nên phụ thuộc vào một interface repository khổng lồ có hàng chục phương thức quản trị không liên quan. Có thể tách port theo nhu cầu consumer, miễn mỗi port vẫn biểu đạt một khả năng có ý nghĩa.

### Xác định ngữ nghĩa và lỗi

Hợp đồng cần làm rõ thao tác có thể trả về trạng thái nào, lỗi nào có thể xảy ra và trạng thái sau khi thất bại. Adapter chịu trách nhiệm chuyển lỗi kỹ thuật sang lỗi theo hợp đồng.

### Tránh rò rỉ chi tiết công nghệ

Không để kiểu EntityManager, HttpResponse, ProviderException, KafkaRecord hoặc ORM entity xuất hiện trong port thuộc phần lõi. Nếu consumer cần một phần dữ liệu, chuyển nó sang kiểu nội bộ phù hợp.

### Không trừu tượng hóa quá mức

Không cần tạo một port riêng cho mỗi helper hoặc mỗi hàm thuần. Một phép tính đơn giản không có tác động phụ có thể nằm trực tiếp trong domain model hoặc policy. Port hữu ích nhất ở ranh giới với tài nguyên, hệ thống hoặc khả năng có thể thay implementation.

## 8. Adapter không chỉ đổi tên phương thức

Một adapter có giá trị khi nó chuyển đổi hoặc kiểm soát sự khác biệt giữa hai hợp đồng:

- Ánh xạ DTO bên ngoài sang command hoặc domain object nội bộ.
- Chuyển kiểu tiền, ngày giờ, định danh và trạng thái.
- Chuẩn hóa exception của SDK hoặc driver thành lỗi hợp đồng.
- Áp dụng timeout, retry, authentication hoặc idempotency theo chính sách tích hợp.
- Chuyển đổi schema message hoặc giao thức truyền tải.
- Quản lý vòng đời tài nguyên kỹ thuật.

Nếu adapter chỉ nhận lời gọi rồi chuyển nguyên tham số và kết quả sang một đối tượng khác, không che giấu quyết định hay khác biệt nào, nó có thể chỉ là pass-through wrapper. Hãy giữ adapter khi nó bảo vệ một ranh giới thực hoặc là điểm triển khai port có ý nghĩa; tránh tạo thêm lớp chỉ để tăng số tầng.

Ví dụ, ProviderPaymentAdapter có thể che giấu:

| Khác biệt của provider | Hợp đồng nội bộ |
| --- | --- |
| Mã trạng thái APPROVED/PENDING/DECLINED | PaymentOutcome |
| Số tiền theo đơn vị nhỏ nhất | Money |
| Provider transaction ID | PaymentReference |
| Timeout và lỗi SDK | PaymentUnavailable hoặc PaymentResultUnknown |
| Cấu trúc request/response | PaymentPort |

Việc chuyển đổi phải bảo toàn ngữ nghĩa. Nếu provider có trạng thái “đã cấp phép” khác với “đã quyết toán”, hợp đồng nội bộ cần diễn tả được sự khác biệt thay vì gộp chúng vào một trạng thái chung.

## 9. Dùng nhiều adapter cho cùng một port

Một lợi ích của Ports and Adapters là một port có thể có nhiều adapter:

- PostgreSQL adapter và in-memory adapter cho OrderRepository.
- Provider A và Provider B cho PaymentPort.
- HTTP controller và message consumer cùng gọi PlaceOrderUseCase.
- Email sender và notification gateway có thể hiện thực các port thông báo khác nhau.

Điều này hữu ích khi cần thay công nghệ, chạy test hoặc hỗ trợ nhiều giao thức. Tuy nhiên, các adapter cùng hiện thực một port phải tuân thủ cùng hợp đồng. Nếu hai provider có hành vi khác nhau, adapter phải chuẩn hóa phần khác biệt hoặc hợp đồng cần biểu đạt những trạng thái mà consumer thực sự cần.

Không nên giả định thay adapter luôn không cần thay đổi nghiệp vụ. Nếu implementation mới có semantics, độ tin cậy hoặc giới hạn khác, cần đánh giá tác động đến hợp đồng và consumer.

## 10. Kiểm thử ở từng ranh giới

Ports and Adapters tạo ra các điểm kiểm thử riêng biệt:

| Loại kiểm thử | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Domain/unit test | Kiểm tra quy tắc và bất biến không cần I/O | Order không chấp nhận dòng hàng không hợp lệ |
| Application test | Kiểm tra use case điều phối port đúng cách | PlaceOrderService lưu đơn và gọi PaymentPort |
| Adapter test | Kiểm tra chuyển đổi dữ liệu và lỗi | Provider response được ánh xạ đúng sang PaymentOutcome |
| Contract test | Xác nhận adapter tuân thủ port | Repository thật và fake có cùng hành vi quan sát được |
| Integration test | Kiểm tra kết nối với công nghệ thật | JPA adapter với database thử nghiệm |
| End-to-end test | Kiểm tra luồng qua các ranh giới chính | HTTP request tạo đơn và trả kết quả đúng |

Application test có thể dùng fake:

~~~java
final class InMemoryOrderRepository implements OrderRepository {
    private final Map<OrderId, Order> data = new HashMap<>();

    @Override
    public void save(Order order) {
        data.put(order.id(), order);
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return Optional.ofNullable(data.get(id));
    }
}

final class FakePaymentPort implements PaymentPort {
    private PaymentOutcome nextOutcome = PaymentOutcome.approved(
            PaymentReference.from("test-payment")
    );

    @Override
    public PaymentOutcome collect(
            OrderId orderId,
            Money amount,
            PaymentRequestId requestId
    ) {
        return nextOutcome;
    }
}
~~~

Với fake riêng cho mỗi test, có thể kiểm soát kết quả và trạng thái mà không gọi database hoặc provider thật. Test application service nên tập trung vào hành vi của use case; test adapter riêng kiểm tra việc chuyển đổi và tương tác công nghệ.

Không cần mock mọi thứ. Nếu domain object là implementation thật, thuần và nhẹ, hãy dùng trực tiếp. Test double nên được chọn theo mục tiêu kiểm thử và hợp đồng cần xác nhận.

## 11. Xử lý transaction và tác động phụ

Tách port không tự động giải quyết tính nhất quán giữa nhiều hệ thống. Ví dụ, use case đặt hàng có thể lưu đơn trong database rồi gọi provider thanh toán. Nếu thanh toán thành công nhưng lần ghi trạng thái thất bại, hai hệ thống có thể lệch trạng thái.

Trước khi chọn ranh giới transaction, cần xác định:

- Những thay đổi nào nằm trong cùng một tài nguyên hỗ trợ transaction?
- Có lời gọi từ xa nào xảy ra giữa transaction không?
- Nếu timeout, kết quả bên ngoài đã được thực hiện hay chưa?
- Có khóa idempotency để gửi lại an toàn không?
- Cần trạng thái pending, reconciliation hoặc compensation không?

Một mô hình thường dùng là ghi thay đổi đơn hàng và event cần phát vào outbox trong cùng transaction database. Một worker riêng đọc outbox rồi publish lên broker. Port trong phần lõi có thể mô tả yêu cầu ghi event, còn adapter lưu outbox và dispatcher xử lý giao tiếp với broker.

Không nên đặt một transaction database giả định bao trùm HTTP provider hoặc message broker nếu các hệ thống đó không hỗ trợ giao dịch phân tán tương ứng. Ports and Adapters giúp cô lập công nghệ; chính sách nhất quán vẫn cần được thiết kế theo nghiệp vụ và đặc tính hệ thống.

## 12. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Hướng xử lý |
| --- | --- | --- |
| Domain import framework hoặc SDK | Logic bên trong bị gắn với công nghệ | Đưa kiểu công nghệ vào adapter |
| Port sao chép nguyên API của provider | Hợp đồng nội bộ bị chi phối bởi nhà cung cấp | Thiết kế port theo nhu cầu consumer |
| Controller chứa quy tắc nghiệp vụ | Nhiều adapter có thể lặp quy tắc khác nhau | Chuyển quyết định vào application/domain |
| Adapter chỉ chuyển tiếp không có trách nhiệm | Tăng tầng gián tiếp mà không bảo vệ thay đổi | Bỏ lớp thừa hoặc thêm trách nhiệm chuyển đổi thực |
| Tạo interface cho mọi lớp | Đồ thị phụ thuộc phức tạp và khó điều hướng | Tạo port tại ranh giới có nhu cầu thay thế |
| Dùng một port quá rộng | Consumer phụ thuộc phương thức không cần | Chia port theo khả năng có ý nghĩa |
| Giả định mọi adapter tương đương | Khác biệt ngữ nghĩa bị che giấu | Contract test và kiểm tra semantics |
| Cho rằng tách port giải quyết transaction | Trạng thái có thể lệch giữa các hệ thống | Outbox, idempotency, saga hoặc reconciliation |

Một sơ đồ nhiều lớp chưa chắc là kiến trúc liên kết lỏng. Hãy đánh giá xem phần lõi có thật sự độc lập với công nghệ ngoài, port có ngữ nghĩa ổn định và adapter có bảo vệ được khác biệt hay không.

## 13. Quy trình áp dụng Ports and Adapters

Khi thiết kế hoặc tái cấu trúc một use case, có thể làm theo các bước:

1. **Xác định hành vi lõi.** Viết rõ ca sử dụng và quy tắc nghiệp vụ mà ứng dụng sở hữu.
2. **Liệt kê các điểm tương tác.** Đầu vào đến từ HTTP, CLI, message hay lịch chạy? Phần lõi cần lưu, đọc hoặc gọi dịch vụ nào?
3. **Định nghĩa inbound port.** Mô tả hành động mà application core cung cấp bằng command/query và kiểu kết quả nội bộ.
4. **Định nghĩa outbound ports.** Chỉ mô tả những khả năng mà use case thực sự cần; dùng ngôn ngữ nội bộ.
5. **Viết application/domain logic.** Giữ phần lõi không phụ thuộc framework, ORM hoặc SDK.
6. **Tạo inbound adapters.** Chuyển giao thức bên ngoài thành lời gọi port và chuyển kết quả thành phản hồi phù hợp.
7. **Tạo outbound adapters.** Hiện thực port bằng công nghệ cụ thể và ánh xạ dữ liệu/lỗi ở ranh giới.
8. **Ghép nối tại composition root.** Chọn implementation và quản lý vòng đời.
9. **Kiểm thử từng ranh giới.** Unit, application, adapter, contract và integration test theo rủi ro.
10. **Đánh giá thay đổi và vận hành.** Kiểm tra transaction, retry, idempotency, logging và khả năng thay adapter.

Trước khi hoàn tất, hãy tự hỏi:

- Phần lõi có import framework, ORM, SDK hoặc kiểu dữ liệu giao thức không?
- Inbound port có diễn tả đúng use case mà ứng dụng cung cấp không?
- Outbound port có phản ánh nhu cầu của phần lõi thay vì API của nhà cung cấp không?
- Adapter có chuyển đổi schema, trạng thái và lỗi ở đúng ranh giới không?
- Composition root có là nơi lựa chọn implementation rõ ràng không?
- Các adapter có thể được kiểm thử riêng và thay thế theo cùng hợp đồng không?
- Các tác động phụ nhiều bước có chính sách transaction hoặc phục hồi phù hợp không?

## 14. Kết luận

Ports and Adapters bảo vệ logic bên trong bằng cách đặt các hợp đồng cộng tác tại ranh giới. Inbound ports mô tả ca sử dụng mà phần lõi cung cấp; outbound ports mô tả khả năng mà phần lõi cần; adapters chuyển đổi giữa hợp đồng đó với HTTP, database, SDK, broker hoặc công nghệ khác.

Khi hợp đồng được sở hữu bởi phần lõi, adapter phụ thuộc vào hợp đồng và composition root chịu trách nhiệm ghép nối, công nghệ bên ngoài có thể thay đổi mà ít ảnh hưởng đến quy tắc nghiệp vụ. Giá trị của kiến trúc nằm ở ranh giới có ý nghĩa, hợp đồng nhỏ và ổn định, cùng các kiểm thử xác nhận hành vi. Hãy dùng vừa đủ port và adapter để cô lập những điểm biến động thực tế, tránh biến mô hình thành các lớp chuyển tiếp không có trách nhiệm.
