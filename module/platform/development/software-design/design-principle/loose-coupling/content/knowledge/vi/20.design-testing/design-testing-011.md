# Kết hợp kiểm thử đơn vị với tích hợp để tránh cảm giác tách rời giả

Một module có thể vượt qua hàng trăm unit test nhưng vẫn thất bại khi được kết nối với phần còn lại của ứng dụng. Các test đơn vị thường thay database, HTTP client, message broker hoặc service khác bằng fake và mock. Cách này giúp kiểm tra quy tắc của module nhanh và độc lập, nhưng không chứng minh rằng adapter thật, cấu hình dependency injection, transaction, serialization và giao thức giữa các thành phần hoạt động đúng.

Đó là **cảm giác tách rời giả**: test cho thấy một thành phần có thể chạy riêng với các collaborator giả lập, trong khi hệ thống thật vẫn có thể ghép sai hợp đồng hoặc không thể cộng tác như dự kiến. Một fake có thể trả dữ liệu đúng hình dạng nhưng khác semantics của database; mock có thể chấp nhận một request mà HTTP adapter thật serialize sai; unit test có thể khởi tạo service bằng constructor trong khi Spring không tạo được bean hoặc chọn nhầm implementation.

Thiết kế liên kết lỏng cần cả hai khả năng: kiểm thử logic qua ranh giới rõ ràng và kiểm chứng rằng các implementation thật tuân thủ hợp đồng khi được kết nối. Unit test và integration test giải quyết những câu hỏi khác nhau. Kết hợp chúng có chủ đích giúp phát hiện phụ thuộc bị ẩn, giữ hợp đồng cộng tác đáng tin cậy và tránh phải dựa hoàn toàn vào các bài kiểm thử end-to-end chậm, khó chẩn đoán.

## 1. Vì sao unit test có thể tạo cảm giác độc lập giả?

Xem use case đặt hàng phụ thuộc vào repository và cổng thanh toán:

~~~java
final class PlaceOrderService {
    private final OrderRepository orders;
    private final PaymentPort payments;

    PlaceOrderService(
            OrderRepository orders,
            PaymentPort payments) {
        this.orders = orders;
        this.payments = payments;
    }

    PlaceOrderResult place(PlaceOrderCommand command) {
        Order order = Order.create(command);
        orders.save(order);

        PaymentResult payment =
                payments.charge(order.toChargeRequest());

        if (payment instanceof PaymentResult.Approved approved) {
            order.markPaid(approved.reference());
            orders.save(order);
            return PlaceOrderResult.accepted(order.id());
        }

        return PlaceOrderResult.paymentNotCompleted(order.id());
    }
}
~~~

Unit test có thể cung cấp fake:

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

final class ApprovedPaymentFake implements PaymentPort {
    @Override
    public PaymentResult charge(ChargeRequest request) {
        return new PaymentResult.Approved(
                new PaymentReference("PAY-100"));
    }
}
~~~

Test này có thể xác minh use case tạo đơn và xử lý kết quả thanh toán được chấp thuận. Nhưng nó không chứng minh:

- Repository SQL ánh xạ Order đúng với schema.
- Transaction có bao trùm các thao tác cần nguyên tử hay không.
- Payment adapter gửi đúng amount, currency và idempotency key.
- Response từ nhà cung cấp được ánh xạ thành đúng PaymentResult.
- Spring chọn đúng bean PaymentPort.
- Proxy transaction hoặc security được áp dụng khi gọi qua bean.
- Khi HTTP timeout sau khi nhà cung cấp đã xử lý, ứng dụng phân biệt được kết quả chưa xác định.

Unit test vẫn có giá trị lớn. Giới hạn nằm ở phạm vi câu hỏi mà nó trả lời. Nếu dùng kết quả unit test để kết luận cả tích hợp đã đúng, nhóm phát triển đang suy diễn vượt quá bằng chứng.

## 2. Mỗi tầng kiểm thử trả lời một câu hỏi khác nhau

Nên xác định rõ mục tiêu của từng loại test:

| Loại kiểm thử | Câu hỏi cần trả lời | Phụ thuộc thường dùng |
|---|---|---|
| Unit test | Quy tắc của thành phần có đúng với đầu vào và kết quả đã biết không? | Giá trị thật, fake hoặc mock ở ranh giới |
| Adapter integration test | Adapter có giao tiếp đúng với công nghệ hoặc hệ thống mà nó bọc không? | Database, mock HTTP server, filesystem hoặc broker test |
| Contract test | Provider và consumer có cùng hiểu hợp đồng đã công bố không? | Schema, fixture, provider/consumer verification |
| Application integration test | Các bean, adapter, transaction và cấu hình có được kết nối đúng không? | Spring context và một số hạ tầng thật |
| End-to-end test | Một luồng quan trọng có hoạt động qua các ranh giới chính trong môi trường gần production không? | Nhiều thành phần thật được triển khai cùng nhau |

Không có một tỷ lệ cố định giữa các loại test cho mọi hệ thống. Phần lớn quy tắc nghiệp vụ nên được kiểm tra ở unit level vì nhanh và dễ định vị lỗi. Những ranh giới công nghệ và cấu hình cần integration test. End-to-end test nên tập trung vào các luồng có giá trị cao, nơi cần xác minh nhiều thành phần hoạt động cùng nhau.

## 3. Giữ unit test tập trung vào hành vi của thành phần

Unit test tốt kiểm tra kết quả quan sát được qua public API của thành phần. Nó không cần biết mọi lời gọi nội bộ hoặc thứ tự các dòng code.

Ví dụ, test use case có thể xác minh:

- Đơn được tạo với dữ liệu hợp lệ.
- Thanh toán được yêu cầu với số tiền và currency đúng.
- Kết quả approved làm đơn chuyển sang trạng thái đã thanh toán.
- Kết quả declined không đánh dấu đơn là đã thanh toán.
- Kết quả unknown tạo trạng thái cần đối soát thay vì tự kết luận thất bại.
- Lỗi lưu trữ được xử lý theo chính sách của use case.

Fake nên mô phỏng semantics mà consumer cần. Một PaymentPort fake có thể lưu request đã nhận và trả về kết quả được cấu hình:

~~~java
final class RecordingPaymentFake implements PaymentPort {
    private PaymentResult nextResult;
    private ChargeRequest lastRequest;

    void returnNext(PaymentResult result) {
        this.nextResult = result;
    }

    @Override
    public PaymentResult charge(ChargeRequest request) {
        this.lastRequest = request;
        return nextResult;
    }

    ChargeRequest lastRequest() {
        return lastRequest;
    }
}
~~~

Test có thể xác minh request và kết quả mà không phụ thuộc HTTP hoặc nhà cung cấp. Fake này chỉ đại diện cho hợp đồng mà use case cần; nó không thay thế việc kiểm thử AcmePaymentAdapter.

Tránh tạo mock cho mọi class nội bộ rồi xác minh từng lời gọi. Test quá gắn với cấu trúc implementation thường thất bại khi refactor dù hành vi không đổi. Hãy dùng collaborator thật cho logic thuần và chỉ thay thế những ranh giới có side effect, tài nguyên hoặc biến thiên khó kiểm soát.

## 4. Kiểm thử adapter với phụ thuộc thật hoặc môi trường kiểm soát

Adapter là nơi chuyển đổi giữa hợp đồng nội bộ và công nghệ bên ngoài. Đây là vị trí cần integration test vì phần chuyển đổi có thể sai dù unit test của use case vẫn pass.

Ví dụ SqlOrderRepository triển khai OrderRepository. Test nên chạy truy vấn với database tương thích production để xác minh:

- Entity được lưu và đọc lại đúng.
- ID, enum, money và timestamp được ánh xạ đúng.
- Quan hệ và constraint được áp dụng.
- Transaction rollback khi có lỗi.
- Query không vô tình bỏ qua điều kiện quan trọng.
- Migration tạo schema mà adapter đang mong đợi.

Có thể dùng Testcontainers để chạy loại database thực tế trong test suite. Nếu production dùng PostgreSQL, test bằng PostgreSQL container thường cung cấp bằng chứng tốt hơn dùng H2 khi ứng dụng dựa vào kiểu dữ liệu, index, SQL hoặc transaction đặc thù PostgreSQL.

Ví dụ khung test:

~~~java
@Testcontainers
@DataJpaTest
class SqlOrderRepositoryIT {
    @Container
    static PostgreSQLContainer<?> database =
            new PostgreSQLContainer<>("postgres:16");

    @Autowired
    TestEntityManager entityManager;

    @Autowired
    OrderJpaRepository jpaRepository;

    @Test
    void persistsAndReloadsOrder() {
        OrderEntity entity = sampleOrderEntity();
        entityManager.persistAndFlush(entity);
        entityManager.clear();

        OrderEntity loaded =
                jpaRepository.findById(entity.getId()).orElseThrow();

        assertEquals(entity.getStatus(), loaded.getStatus());
        assertEquals(entity.getTotal(), loaded.getTotal());
    }
}
~~~

Đoạn code là khung minh họa; cấu hình container, datasource và repository phải phù hợp với phiên bản Spring Boot, JUnit và cấu trúc dự án đang dùng. Điều quan trọng là test đi qua adapter thật và database có semantics gần production.

## 5. Kiểm thử HTTP adapter mà không gọi dịch vụ production

Một HTTP adapter thường chịu trách nhiệm:

- Tạo URL và HTTP method.
- Ánh xạ request nội bộ sang JSON hoặc header.
- Thêm authentication và idempotency key.
- Xử lý status code.
- Parse response.
- Chuyển lỗi mạng và timeout thành lỗi nội bộ phù hợp.

Unit test của use case không kiểm tra các chi tiết này. Có thể dùng mock HTTP server cục bộ như WireMock hoặc MockWebServer để xác minh request và trả response có kiểm soát.

Ví dụ về ý tưởng kiểm thử:

~~~java
@Test
void sendsAmountCurrencyAndIdempotencyKey() {
    mockServer.enqueue(
            new MockResponse()
                    .setResponseCode(200)
                    .setBody("""
                        {
                          "status": "approved",
                          "payment_reference": "PAY-100"
                        }
                        """));

    PaymentPort adapter = createAdapter(mockServer.url("/"));

    PaymentResult result = adapter.charge(
            new ChargeRequest(
                    new OrderId("ORD-10"),
                    new Money(125000, Currency.getInstance("VND")),
                    "order-ORD-10"));

    RecordedRequest request = mockServer.takeRequest();

    assertEquals("POST", request.getMethod());
    assertEquals(
            "order-ORD-10",
            request.getHeader("Idempotency-Key"));
    assertTrue(request.getBody().readUtf8().contains("125000"));
    assertInstanceOf(PaymentResult.Approved.class, result);
}
~~~

Test cần kiểm tra cả trường hợp response lỗi, JSON thiếu trường, status không biết, timeout và connection failure. Đặc biệt, timeout không mặc định có nghĩa nhà cung cấp chưa xử lý giao dịch; adapter phải giữ semantics OutcomeUnknown nếu không thể xác định kết quả.

Mock server kiểm tra giao tiếp HTTP của adapter. Nó không chứng minh nhà cung cấp bên ngoài thực tế đang hoạt động hay giữ đúng tài liệu API. Với tích hợp quan trọng, có thể bổ sung sandbox test theo lịch hoặc trước release, nhưng không nên để unit suite phụ thuộc mạng production.

## 6. Kiểm thử hợp đồng giữa consumer và provider

Một interface Java hoặc schema message là điểm bắt đầu của hợp đồng, nhưng chữ ký kiểu không mô tả hết hành vi. Provider và consumer còn phải thống nhất:

- Trường bắt buộc và tùy chọn.
- Đơn vị, timezone và định dạng.
- Giá trị enum và cách xử lý unknown value.
- Lỗi có thể xảy ra và semantics retry.
- Idempotency và thứ tự message.
- Quy tắc tương thích khi thêm hoặc bỏ trường.

Contract test xác minh các cam kết đó. Consumer-driven contract test ghi nhận những tương tác consumer thực sự cần; provider chạy kiểm tra để bảo đảm vẫn đáp ứng chúng. Với event hoặc API có schema, có thể kiểm tra payload mẫu và compatibility rule trong CI.

Ví dụ, consumer cần PaymentPort trả về OutcomeUnknown khi timeout không thể xác định trạng thái. Nếu provider adapter chuyển timeout thành Declined, chữ ký vẫn biên dịch nhưng behavioral contract bị vi phạm.

Có thể tạo một bộ test dùng chung cho mọi implementation của port:

~~~java
abstract class PaymentPortContract {
    protected abstract PaymentPort createPort();

    @Test
    void approvedPaymentReturnsReference() {
        PaymentResult result = createPort().charge(validRequest());

        assertInstanceOf(PaymentResult.Approved.class, result);
    }

    @Test
    void invalidAmountIsRejectedAccordingToContract() {
        // Xác minh hành vi validation đã được công bố.
    }
}
~~~

Mỗi implementation chạy bộ contract test tương ứng với khả năng của nó. Không nên ép các implementation có semantics khác nhau vào cùng một bộ test; trước tiên phải xác định hợp đồng có thực sự yêu cầu hành vi giống nhau hay không.

## 7. Kiểm tra dependency injection và wiring thực tế

Unit test có thể tạo đối tượng trực tiếp bằng constructor:

~~~java
PlaceOrderService service =
        new PlaceOrderService(fakeOrders, fakePayments);
~~~

Điều này xác minh constructor và logic của service. Nó không xác minh Spring có tìm được bean phù hợp hay không.

Trong ứng dụng Spring, integration test cần kiểm tra những cấu hình quan trọng:

- Có đúng một implementation được tiêm vào consumer không?
- Qualifier hoặc Primary có chọn đúng bean không?
- Bean profile có đúng với môi trường không?
- Configuration properties có được bind và validate không?
- Transaction hoặc security proxy có được áp dụng ở đường gọi thực không?
- Các bean có vòng phụ thuộc hoặc khởi tạo thất bại không?

Có thể dùng SpringBootTest cho một số luồng wiring quan trọng. Nếu chỉ cần kiểm tra một slice, dùng WebMvcTest, DataJpaTest hoặc test context nhỏ phù hợp để giảm thời gian khởi động.

Không cần khởi tạo toàn bộ application context cho mọi unit test. Chỉ kiểm tra wiring ở nơi cấu hình có thể làm thay đổi hành vi hoặc nơi ứng dụng cần chứng minh một tổ hợp bean thực tế.

Ví dụ kiểm tra một bean quan trọng:

~~~java
@SpringBootTest
class PaymentWiringIT {
    @Autowired
    PlaceOrderService placeOrderService;

    @Autowired
    PaymentPort paymentPort;

    @Test
    void applicationResolvesPaymentPort() {
        assertNotNull(placeOrderService);
        assertNotNull(paymentPort);
    }
}
~~~

Test này chỉ chứng minh context khởi tạo được và có bean. Để chứng minh đúng implementation đã được chọn, có thể kiểm tra qualifier, bean type hoặc hành vi tích hợp phù hợp. Đừng nhầm một assertion not null với việc toàn bộ payment flow đã đúng.

## 8. Kiểm thử transaction và ranh giới nhất quán

Transaction là một ví dụ điển hình về khác biệt giữa unit test và integration test. Unit test có thể xác minh service gọi repository theo thứ tự mong muốn, nhưng không chứng minh database rollback khi lỗi hoặc transaction boundary được proxy áp dụng.

Hãy kiểm thử các trường hợp:

- Khi ghi dữ liệu thất bại, các thay đổi trong cùng transaction có rollback không?
- Khi một thao tác gọi ra hệ thống ngoài thất bại, dữ liệu nội bộ ở trạng thái nào?
- Transaction có bị giữ mở trong lúc chờ HTTP lâu không?
- Outbox record và thay đổi aggregate có được ghi cùng transaction không?
- Retry có tạo bản ghi trùng hoặc gửi event trùng không?

Một transaction database không thể tự động rollback side effect đã xảy ra ở HTTP service hoặc message broker. Nếu use case cần phối hợp nhiều hệ thống, cần thiết kế saga, outbox, idempotency hoặc cơ chế bù trừ phù hợp rồi kiểm thử các trạng thái chuyển tiếp.

Ví dụ, nếu đơn hàng và outbox event phải được ghi nguyên tử, integration test nên xác minh cả hai được commit cùng nhau và cùng rollback khi lỗi. Đây là cam kết mà fake repository trong unit test không thể chứng minh.

## 9. Kiểm thử message broker và serialization

Với giao tiếp bất đồng bộ, unit test có thể xác minh application service tạo event đúng. Nhưng integration test cần xác minh adapter serialize event, gửi đến đúng topic/queue và consumer giải mã được.

Những vấn đề thường bị fake che khuất:

- Tên topic hoặc routing key sai.
- Serializer không hỗ trợ kiểu dữ liệu.
- Timestamp hoặc enum được serialize khác schema.
- Message key không bảo đảm partition/order như dự kiến.
- Consumer không xử lý message trùng.
- Retry hoặc dead-letter policy không đúng.
- Broker cấu hình acknowledgment khác với giả định.

Có thể kiểm thử schema và serializer bằng payload fixture mà không cần broker. Với các cam kết về broker, dùng container hoặc broker test riêng để xác minh publish/consume và delivery behavior. Không cần chạy toàn bộ broker integration trong mỗi unit test.

Đối với event versioned, giữ fixture của các schema được hỗ trợ để xác minh consumer hiện tại vẫn đọc được payload cũ và producer mới không phát dữ liệu vi phạm compatibility rule.

## 10. Kết hợp fake và implementation thật theo ranh giới

Một chiến lược hiệu quả không yêu cầu chọn fake hoặc real cho toàn bộ hệ thống. Hãy dùng mỗi loại tại nơi nó trả lời được câu hỏi phù hợp.

| Thành phần | Unit test | Integration test |
|---|---|---|
| Domain policy | Dùng trực tiếp, không cần fake nếu thuần | Thường không cần |
| Application service | Fake repository và port bên ngoài | Kiểm tra wiring và một vài luồng phối hợp |
| SQL repository | Có thể test mapper/helper thuần | Database thật hoặc container |
| HTTP adapter | Test logic chuyển đổi thuần | Mock server kiểm tra HTTP, sandbox khi cần |
| Message adapter | Test mapping event thuần | Broker test và serializer |
| Configuration | Test validation của settings | Test binding/profile trong context |
| Transaction | Test quyết định nghiệp vụ | Database integration test |
| Controller | Test logic mapping đơn giản | MVC slice hoặc HTTP integration test |

Ví dụ, PlaceOrderService có thể được unit test với InMemoryOrderRepository và RecordingPaymentFake. SqlOrderRepository được test riêng với PostgreSQL. AcmePaymentAdapter được test với mock HTTP server. Một SpringBootTest nhỏ xác minh wiring của luồng quan trọng.

Cách này tạo ra nhiều bằng chứng độc lập ở từng ranh giới, thay vì cố dùng một bài test lớn để kiểm tra mọi thứ.

## 11. Fake phải giữ đúng semantics mà consumer dựa vào

Fake đơn giản thường bỏ qua các đặc tính của implementation thật. Điều này chấp nhận được nếu test chỉ cần một kết quả cụ thể, nhưng nguy hiểm khi fake được dùng để mô phỏng các cam kết phức tạp.

Ví dụ, một in-memory repository có thể không mô phỏng:

- Unique constraint.
- Isolation level.
- Locking và concurrent update.
- Transaction rollback.
- Ordering khi query.
- Null handling hoặc collation của database.

Fake payment có thể luôn trả approved và không mô phỏng idempotency, timeout hay trạng thái pending.

Hãy xác định những semantics mà consumer thực sự dựa vào. Nếu một quy tắc nghiệp vụ cần biết repository có bảo đảm unique không, integration test phải chứng minh constraint đó. Nếu application service cần xử lý retry an toàn, test adapter hoặc contract cần kiểm tra idempotency behavior.

Không cần biến fake thành bản sao database hoặc payment provider. Fake chỉ cần đủ cho unit test; các cam kết còn lại phải được kiểm tra ở tầng có implementation thật.

## 12. Test data phải đại diện cho hợp đồng

Dữ liệu kiểm thử quá đơn giản có thể che lỗi mapping và semantics. Ví dụ, nếu mọi test đều dùng amount bằng 100, currency mặc định và timestamp UTC, test có thể bỏ sót:

- Khác currency.
- Số tiền lớn hoặc giá trị biên.
- Timestamp qua nửa đêm theo business zone.
- Null hoặc field thiếu.
- Enum mới hoặc unknown.
- Ký tự Unicode và dữ liệu cần escaping.
- Nhiều dòng hàng hoặc thứ tự không ổn định.

Tạo fixture có ý nghĩa và đặt tên theo tình huống. Tránh dùng một object builder khổng lồ với mọi trường mặc định khiến test không cho thấy dữ liệu nào thực sự quan trọng.

Với integration test, dữ liệu nên được cô lập theo test hoặc test class. Dùng transaction rollback khi phù hợp, schema riêng, database container riêng hoặc cleanup rõ ràng. Không để test phụ thuộc vào dữ liệu đã được tạo bởi test chạy trước.

## 13. Giữ integration test ổn định và có thể chẩn đoán

Integration test chạm hạ tầng có thể chậm và dễ bị ảnh hưởng bởi môi trường. Để giữ suite đáng tin cậy:

- Khởi tạo hạ tầng test có thể tái tạo, ưu tiên container hoặc service test cô lập.
- Không gọi production API hoặc dùng credential production.
- Dùng timeout hữu hạn và thông báo lỗi có ngữ cảnh.
- Cố định clock và seed khi thời gian/ngẫu nhiên ảnh hưởng kết quả.
- Dọn dữ liệu và tài nguyên sau test.
- Tránh chia sẻ mutable state giữa các test chạy song song.
- Ghi log request/response đã loại bỏ bí mật khi test adapter thất bại.
- Chỉ retry test khi có lý do kỹ thuật rõ; không dùng retry để che flakiness.
- Tách suite chậm khỏi unit suite để developer vẫn có feedback nhanh.
- Chạy integration suite trong CI trước khi merge hoặc release theo mức độ rủi ro.

Nếu test chỉ pass khi chạy riêng, hãy tìm shared state, thứ tự thực thi, port cố định, file tạm hoặc tài nguyên dùng chung. Không nên giải quyết bằng cách tắt parallel cho toàn bộ hệ thống nếu chỉ một nhóm test có vấn đề.

## 14. Một luồng kiểm thử từ unit đến integration

Giả sử yêu cầu là đặt đơn, thu tiền và phát event OrderPaid.

Có thể chia bằng chứng như sau:

~~~mermaid
flowchart TD
    A[PlaceOrderService unit test] --> B[Payment adapter integration test]
    A --> C[Order repository integration test]
    A --> D[OrderPaid event contract test]
    B --> E[Application wiring test]
    C --> E
    D --> E
    E --> F[Selected end-to-end flow]
~~~

- Unit test của use case xác minh quy tắc và cách xử lý các kết quả thanh toán.
- Payment adapter integration test xác minh HTTP request, response và timeout mapping.
- Repository integration test xác minh lưu/đọc, constraint và transaction.
- Event contract test xác minh schema, version và semantics.
- Wiring test xác minh Spring cung cấp đúng adapter và proxy.
- End-to-end test chọn lọc xác minh một luồng quan trọng đi qua các thành phần đã triển khai.

Nếu unit test pass nhưng adapter test fail, lỗi có thể nằm ở chuyển đổi hoặc giao thức. Nếu adapter test pass nhưng wiring test fail, cấu hình hoặc bean selection có vấn đề. Nếu các test ranh giới pass nhưng end-to-end fail, hãy điều tra cấu hình môi trường, thứ tự triển khai hoặc tương tác chưa được mô hình hóa.

Phân tầng như vậy giúp định vị nguyên nhân nhanh hơn và giữ được khả năng kiểm thử độc lập.

## 15. Tránh trùng lặp giữa unit và integration test

Không cần viết cùng một ma trận trường hợp ở mọi tầng. Hãy chọn test theo trách nhiệm:

- Unit test bao phủ nhiều nhánh nghiệp vụ, điều kiện biên và kết quả.
- Adapter integration test tập trung vào mapping, giao thức và semantics của công nghệ.
- Contract test xác minh cam kết giữa hai phía.
- Wiring test tập trung vào cấu hình và lựa chọn implementation.
- End-to-end test xác minh một số luồng giá trị cao.

Ví dụ, không cần test mọi loại DeclineReason bằng cách khởi động Spring và database nếu đó là logic thuần của use case. Nhưng cần test rằng HTTP response của nhà cung cấp có mã decline cụ thể được ánh xạ đúng sang PaymentResult.Declined.

Mỗi test nên có câu hỏi rõ ràng. Nếu không thể giải thích lỗi nào test sẽ phát hiện mà các test khác không phát hiện, có thể test đang trùng lặp hoặc ở sai tầng.

## 16. Những sai lầm thường gặp

- **Chỉ có unit test với fake:** không kiểm tra adapter, schema, wiring hoặc transaction thật.
- **Cho rằng mock xác minh API đối tác:** mock chỉ xác minh cách test được cấu hình, không chứng minh request thật đúng giao thức.
- **Dùng H2 thay database production mà không đánh giá khác biệt:** có thể bỏ sót SQL, type, index hoặc isolation behavior.
- **Dùng một integration test end-to-end cho mọi nhánh:** suite chậm và khó định vị lỗi.
- **Dùng fake repository để kết luận transaction đúng:** fake không mô phỏng database transaction.
- **Fake luôn trả kết quả thành công:** bỏ qua lỗi, timeout, unknown outcome và idempotency.
- **Kiểm tra quá nhiều lời gọi nội bộ:** test dễ vỡ khi refactor.
- **Chỉ kiểm tra Spring context khởi tạo:** bean tồn tại không có nghĩa đã chọn đúng implementation.
- **Bỏ qua schema và serialization:** object nội bộ đúng nhưng payload wire có thể sai.
- **Dùng dữ liệu mặc định quá đơn giản:** che lỗi đơn vị, timezone, null và thứ tự.
- **Integration test chia sẻ dữ liệu:** kết quả phụ thuộc thứ tự hoặc chạy song song.
- **Retry để che flaky test:** lỗi không ổn định tiếp tục tồn tại.
- **Chạy test với dịch vụ production:** test có thể gây side effect và phụ thuộc hệ thống thật.

## 17. Quy trình thiết kế bộ kiểm thử cho một ranh giới

Khi thêm hoặc thay đổi một dependency, hãy thực hiện:

1. **Mô tả hợp đồng:** xác định đầu vào, kết quả, lỗi, side effect, idempotency và semantics cần giữ.
2. **Viết unit test cho consumer:** dùng fake để kiểm tra logic với các kết quả đại diện.
3. **Viết adapter test cho provider:** kiểm tra mapping, serialization, giao thức và lỗi với công nghệ thật hoặc test server.
4. **Thêm contract test:** dùng bộ kiểm tra chung hoặc schema fixture để xác minh provider đáp ứng nhu cầu consumer.
5. **Kiểm tra wiring:** xác minh dependency injection, qualifier, profile, transaction và proxy ở context phù hợp.
6. **Kiểm tra persistence/message semantics:** dùng database hoặc broker test khi cam kết phụ thuộc công nghệ.
7. **Chọn một số luồng end-to-end:** xác minh đường đi quan trọng trong môi trường gần production.
8. **Cô lập test data:** dùng fixture, container, schema hoặc temporary resource riêng.
9. **Đặt suite theo tốc độ và rủi ro:** unit test chạy thường xuyên; integration và end-to-end chạy ở CI/release phù hợp.
10. **Theo dõi lỗi theo tầng:** dùng log và assertion có ngữ cảnh để xác định chính xác ranh giới bị vi phạm.

## 18. Checklist

- [ ] Mỗi unit test kiểm tra hành vi của một thành phần qua hợp đồng rõ.
- [ ] Fake và mock chỉ thay thế những ranh giới cần cô lập.
- [ ] Có integration test cho adapter quan trọng với database, HTTP, filesystem hoặc broker phù hợp.
- [ ] Contract test kiểm tra semantics mà chữ ký kiểu không thể diễn tả hết.
- [ ] Có test wiring cho cấu hình Spring, qualifier, profile và proxy quan trọng.
- [ ] Transaction và rollback được kiểm tra với database thật khi cần.
- [ ] Timeout, unknown outcome, retry và idempotency có test phù hợp.
- [ ] Serialization, schema version và unknown value được kiểm tra.
- [ ] Test dùng dữ liệu đại diện cho đơn vị, timezone, null và giá trị biên.
- [ ] Test data và tài nguyên được cô lập, cleanup rõ ràng.
- [ ] Integration test không phụ thuộc dịch vụ production.
- [ ] End-to-end test tập trung vào một số luồng có giá trị cao.
- [ ] Mỗi tầng có mục tiêu riêng, tránh lặp lại cùng một ma trận test.
- [ ] CI chạy đúng các suite theo rủi ro trước merge hoặc release.

Kết hợp kiểm thử đơn vị với tích hợp giúp chứng minh cả hai mặt của liên kết lỏng: một thành phần có thể được kiểm tra qua hợp đồng riêng, và implementation thật vẫn cộng tác đúng khi được kết nối. Unit test nhanh chóng xác minh quy tắc; adapter, contract và wiring test xác minh chuyển đổi, giao thức, cấu hình và semantics; end-to-end test xác nhận một số luồng quan trọng. Khi mỗi tầng trả lời đúng câu hỏi của nó, fake không tạo cảm giác an toàn giả và các ranh giới kiến trúc được bảo vệ bằng bằng chứng phù hợp.

