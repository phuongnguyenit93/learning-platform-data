# Viết kiểm thử hợp đồng cùng tình huống phụ thuộc thất bại

## Mục tiêu thực hành

Trong bài thực hành này, bạn sẽ thiết kế và viết kiểm thử cho một consumer sử dụng cổng thanh toán bên ngoài. Bạn sẽ kiểm tra cả hợp đồng cộng tác lẫn cách hệ thống phản ứng khi dependency gặp sự cố.

Sau khi hoàn thành, bạn có thể:

- Xác định phần nào thuộc hợp đồng của consumer và phần nào là chi tiết của provider.
- Viết port có kiểu dữ liệu và semantics rõ ràng.
- Viết contract test dùng chung cho nhiều implementation của port.
- Viết consumer test với fake để kiểm tra hành vi khi provider thành công, từ chối, không sẵn sàng hoặc trả kết quả chưa xác định.
- Viết adapter test để xác minh việc ánh xạ response, exception và timeout của provider.
- Kiểm tra retry, idempotency, circuit breaker và phục hồi sau lỗi mà không tạo giao dịch trùng.
- Phân biệt lỗi chắc chắn chưa thực hiện side effect với lỗi mà kết quả giao dịch chưa thể xác định.

## 1. Bối cảnh và yêu cầu

Một ứng dụng bán hàng có use case thanh toán đơn hàng. `CheckoutApplicationService` sử dụng `PaymentGateway` để yêu cầu nhà cung cấp thanh toán xác thực khoản tiền.

Thiết kế cần bảo đảm:

1. Consumer chỉ phụ thuộc vào port do ứng dụng sở hữu.
2. Port mô tả input, kết quả nghiệp vụ và các tình huống lỗi có ý nghĩa.
3. Adapter chuyển đổi API/SDK của provider sang hợp đồng nội bộ.
4. Consumer không đánh dấu đơn hàng đã thanh toán khi kết quả chưa rõ.
5. Retry cùng một ý định thanh toán phải dùng cùng idempotency key.
6. Test có thể mô phỏng lỗi mà không cần gọi provider thật trong mọi lần chạy.

Sơ đồ cộng tác:

~~~mermaid
flowchart LR
    A[CheckoutApplicationService] --> P[PaymentGateway port]
    P --> D[Payment adapter]
    D --> V[External payment provider]
    A --> O[OrderRepository]
    D --> C[HTTP client / SDK]
~~~

Application service điều phối use case. Port định nghĩa hợp đồng mà consumer cần. Adapter biết cách gọi provider. Test của consumer có thể thay port bằng fake; test của adapter có thể dùng mock server hoặc sandbox.

## 2. Phân loại kết quả và lỗi trước khi viết test

Một lỗi phụ thuộc bên ngoài không phải lúc nào cũng có cùng ý nghĩa. Phải phân biệt ít nhất ba trường hợp:

| Tình huống | Điều có thể kết luận | Cách consumer nên phản ứng |
| --- | --- | --- |
| Kết nối bị từ chối trước khi request được gửi | Provider chưa nhận yêu cầu theo bằng chứng của transport | Giữ trạng thái có thể retry; không đánh dấu đã trả tiền hoặc bị từ chối. |
| Provider từ chối theo quy tắc nghiệp vụ | Có kết quả từ chối rõ ràng | Đánh dấu thanh toán bị từ chối và trả lý do phù hợp. |
| Timeout sau khi request có thể đã đến provider | Không biết provider đã xử lý side effect hay chưa | Đánh dấu kết quả chưa xác định; đối soát hoặc retry cùng idempotency key. |

Không được chuyển mọi exception thành `Declined`. Timeout không đồng nghĩa với từ chối. Nếu provider đã capture tiền nhưng response bị mất, coi timeout là Declined có thể khiến ứng dụng cho phép thanh toán lại.

Tương tự, HTTP 5xx không tự chứng minh request chưa được xử lý. Nếu provider có thể đã commit giao dịch trước khi trả lỗi, adapter phải thể hiện kết quả chưa xác định hoặc dùng API tra cứu để đối soát.

### 2.1. Hợp đồng kết quả nội bộ

Ví dụ dùng Java 17 trở lên:

~~~java
public record Money(long minorUnits, String currency) {}

public record PaymentRequest(
    String orderId,
    Money amount,
    String idempotencyKey
) {}

public sealed interface AuthorizationResult {
    record Approved(String paymentReference)
        implements AuthorizationResult {}

    record Declined(String reasonCode)
        implements AuthorizationResult {}

    record Pending(String providerReference)
        implements AuthorizationResult {}
}
~~~

Port:

~~~java
public interface PaymentGateway {
    AuthorizationResult authorize(PaymentRequest request);
}
~~~

Hai lỗi kỹ thuật có semantics khác nhau:

~~~java
public final class PaymentProviderUnavailableException
        extends RuntimeException {
    public PaymentProviderUnavailableException(String message) {
        super(message);
    }
}

public final class PaymentOutcomeUnknownException
        extends RuntimeException {
    private final String idempotencyKey;

    public PaymentOutcomeUnknownException(
        String idempotencyKey,
        Throwable cause
    ) {
        super("Payment outcome is unknown", cause);
        this.idempotencyKey = idempotencyKey;
    }

    public String idempotencyKey() {
        return idempotencyKey;
    }
}
~~~

`PaymentProviderUnavailableException` chỉ dùng khi adapter biết request chưa được provider tiếp nhận hoặc có bảo đảm tương đương. `PaymentOutcomeUnknownException` dùng khi request có thể đã được xử lý nhưng caller không nhận được kết quả đáng tin cậy.

Port có thể chọn biểu diễn các tình huống này bằng exception hoặc kiểu kết quả riêng. Điều quan trọng là semantics nhất quán, được tài liệu hóa và được contract test bảo vệ.

## 3. Xác định contract trước khi viết test

Contract test kiểm tra các bảo đảm mà mọi implementation của port phải tuân theo. Nó không nên kiểm tra chi tiết nội bộ của một adapter cụ thể.

Với `PaymentGateway`, contract tối thiểu trong bài này gồm:

- Request hợp lệ được gửi với order ID, amount, currency và idempotency key.
- Kết quả Approved chứa payment reference không rỗng.
- Từ chối nghiệp vụ được biểu diễn thành Declined, không bị đổi thành lỗi hạ tầng chung.
- Kết quả đang xử lý được biểu diễn thành Pending.
- Lỗi khi provider chắc chắn chưa nhận request được phân biệt với kết quả chưa xác định.
- Lặp cùng request và cùng idempotency key không tạo thêm một khoản thanh toán.
- Cùng idempotency key nhưng payload khác phải bị từ chối hoặc xử lý theo chính sách xung đột đã công bố.

Không phải provider nào cũng hỗ trợ idempotency giống nhau. Chỉ đưa bảo đảm đó vào contract nếu adapter có thể thực hiện và kiểm chứng được. Nếu provider không hỗ trợ, cần một cơ chế đối soát hoặc lưu dấu phía ứng dụng; không được tuyên bố một bảo đảm mà hệ thống không thể thực hiện.

### 3.1. Ma trận tình huống cần kiểm thử

| Nhóm | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| Thành công | Provider xác nhận giao dịch | Approved và reference hợp lệ. |
| Nghiệp vụ | Provider từ chối thẻ hoặc hạn mức | Declined với reason code đã chuẩn hóa. |
| Bất đồng bộ | Provider chấp nhận xử lý nhưng chưa có kết quả cuối | Pending với reference nếu có. |
| Kết nối | Connection refused trước khi gửi request | PaymentProviderUnavailableException. |
| Timeout | Request đã gửi, response không đến | PaymentOutcomeUnknownException. |
| Server error | Provider trả 5xx, không rõ side effect | Unknown hoặc phân loại theo bảo đảm chính thức của provider. |
| Payload lỗi | Response không parse được sau khi provider có thể đã xử lý | Unknown; không tự chuyển thành Declined. |
| Rate limit | Provider trả 429 cùng Retry-After | Chỉ retry theo chính sách và deadline; giữ idempotency key. |
| Duplicate | Cùng request và cùng key được gửi lại | Cùng kết quả logic, không tạo side effect thứ hai. |
| Key conflict | Cùng key nhưng amount/order khác | Lỗi xung đột rõ ràng, không tạo giao dịch mới. |
| Circuit breaker | Circuit đang mở, request chưa được gửi | Báo unavailable/retryable theo contract. |
| Recovery | Provider hoạt động lại | Request có thể được xử lý an toàn theo cùng key hoặc được đối soát. |

## 4. Viết contract test dùng chung cho port

Một contract suite có thể được chạy với nhiều implementation: fake có state, adapter dùng mock server và adapter kết nối sandbox. Nhờ vậy, mọi implementation phải đáp ứng cùng các quy tắc.

Khung test JUnit 5:

~~~java
abstract class PaymentGatewayContractTest {

    protected abstract PaymentGateway createGateway();

    protected abstract void resetProviderState();

    @BeforeEach
    void reset() {
        resetProviderState();
    }

    @Test
    void returnsApprovedWhenPaymentIsAccepted() {
        PaymentGateway gateway = createGateway();

        AuthorizationResult result = gateway.authorize(
            new PaymentRequest(
                "order-100",
                new Money(2500, "VND"),
                "pay-order-100"
            )
        );

        assertThat(result)
            .isInstanceOf(AuthorizationResult.Approved.class);
        assertThat(((AuthorizationResult.Approved) result)
            .paymentReference()).isNotBlank();
    }

    @Test
    void returnsDeclinedForBusinessRejection() {
        PaymentGateway gateway = createGateway();

        AuthorizationResult result = gateway.authorize(
            requestForDeclinedPayment()
        );

        assertThat(result)
            .isInstanceOf(AuthorizationResult.Declined.class);
    }

    @Test
    void preservesIdempotencyForTheSameRequest() {
        PaymentGateway gateway = createGateway();
        PaymentRequest request = validRequestWithStableKey();

        AuthorizationResult first = gateway.authorize(request);
        AuthorizationResult second = gateway.authorize(request);

        assertThat(second).isEqualTo(first);
        assertThat(numberOfCreatedPayments(request.idempotencyKey()))
            .isEqualTo(1);
    }
}
~~~

Các helper như `requestForDeclinedPayment` và `numberOfCreatedPayments` được cung cấp bởi fixture của từng implementation. Ví dụ minh họa cấu trúc suite; test chạy trên provider thật cần sandbox và cách xác minh side effect do provider hỗ trợ.

### 4.1. Chạy cùng contract suite trên từng implementation

Ví dụ với fake:

~~~java
class FakePaymentGatewayContractTest
        extends PaymentGatewayContractTest {

    private InMemoryPaymentProvider provider;

    @BeforeEach
    void setUpProvider() {
        provider = new InMemoryPaymentProvider();
    }

    @Override
    protected PaymentGateway createGateway() {
        return new InMemoryPaymentGateway(provider);
    }

    @Override
    protected void resetProviderState() {
        if (provider != null) {
            provider.clear();
        }
    }
}
~~~

Với HTTP adapter, một lớp test khác có thể khởi động mock server và trả response theo fixture. Contract test vẫn giữ cùng assertions về semantics; adapter test riêng kiểm tra HTTP mapping.

## 5. Viết consumer test với fake để mô phỏng lỗi

Consumer test kiểm tra use case phản ứng đúng với kết quả port. Test này không nên biết HTTP status, SDK exception hay JSON schema của provider.

Giả sử kết quả use case:

~~~java
public enum CheckoutPaymentStatus {
    PAID,
    DECLINED,
    PENDING,
    RETRYABLE_FAILURE
}

public record CheckoutResult(
    CheckoutPaymentStatus status,
    String reference
) {}
~~~

Service:

~~~java
public final class CheckoutApplicationService {
    private final PaymentGateway gateway;
    private final OrderRepository orders;

    public CheckoutApplicationService(
        PaymentGateway gateway,
        OrderRepository orders
    ) {
        this.gateway = gateway;
        this.orders = orders;
    }

    public CheckoutResult pay(String orderId) {
        Order order = orders.getRequired(orderId);
        PaymentRequest request = new PaymentRequest(
            order.id(),
            order.total(),
            order.paymentIdempotencyKey()
        );

        try {
            AuthorizationResult result = gateway.authorize(request);

            if (result instanceof AuthorizationResult.Approved approved) {
                order.markPaid(approved.paymentReference());
                orders.save(order);
                return new CheckoutResult(
                    CheckoutPaymentStatus.PAID,
                    approved.paymentReference()
                );
            }

            if (result instanceof AuthorizationResult.Declined declined) {
                order.markPaymentDeclined(declined.reasonCode());
                orders.save(order);
                return new CheckoutResult(
                    CheckoutPaymentStatus.DECLINED,
                    null
                );
            }

            AuthorizationResult.Pending pending =
                (AuthorizationResult.Pending) result;
            order.markPaymentPending(pending.providerReference());
            orders.save(order);
            return new CheckoutResult(
                CheckoutPaymentStatus.PENDING,
                pending.providerReference()
            );
        } catch (PaymentProviderUnavailableException exception) {
            order.markPaymentRetryable();
            orders.save(order);
            return new CheckoutResult(
                CheckoutPaymentStatus.RETRYABLE_FAILURE,
                null
            );
        } catch (PaymentOutcomeUnknownException exception) {
            order.markPaymentOutcomeUnknown();
            orders.save(order);
            return new CheckoutResult(
                CheckoutPaymentStatus.PENDING,
                null
            );
        }
    }
}
~~~

Đây là code minh họa. Trong ứng dụng thật, việc lưu order, phát event và thực hiện lời gọi mạng cần được thiết kế theo ranh giới transaction phù hợp. Không nên giữ database transaction mở trong thời gian chờ provider nếu không cần.

Fake có thể được cấu hình cho từng tình huống:

~~~java
final class StubPaymentGateway implements PaymentGateway {
    private AuthorizationResult result;
    private RuntimeException failure;
    private PaymentRequest lastRequest;

    void returns(AuthorizationResult result) {
        this.result = result;
        this.failure = null;
    }

    void throwsException(RuntimeException failure) {
        this.failure = failure;
    }

    PaymentRequest lastRequest() {
        return lastRequest;
    }

    @Override
    public AuthorizationResult authorize(PaymentRequest request) {
        this.lastRequest = request;
        if (failure != null) {
            throw failure;
        }
        return result;
    }
}
~~~

### 5.1. Test khi provider chưa nhận request

~~~java
@Test
void marksPaymentRetryableWhenProviderIsUnavailable() {
    StubPaymentGateway gateway = new StubPaymentGateway();
    gateway.throwsException(
        new PaymentProviderUnavailableException("connection refused")
    );

    CheckoutResult result = serviceUsing(gateway).pay("order-100");

    assertThat(result.status())
        .isEqualTo(CheckoutPaymentStatus.RETRYABLE_FAILURE);
    assertThat(order("order-100").isPaid()).isFalse();
    assertThat(order("order-100").isPaymentRetryable()).isTrue();
}
~~~

Test chứng minh lỗi kết nối không bị hiểu thành thanh toán bị từ chối hoặc thành công. Nó cũng xác minh trạng thái order có thể được xử lý lại.

### 5.2. Test timeout với kết quả chưa xác định

~~~java
@Test
void doesNotTreatUnknownOutcomeAsDeclined() {
    StubPaymentGateway gateway = new StubPaymentGateway();
    gateway.throwsException(
        new PaymentOutcomeUnknownException(
            "pay-order-100",
            new SocketTimeoutException("read timed out")
        )
    );

    CheckoutResult result = serviceUsing(gateway).pay("order-100");

    assertThat(result.status())
        .isEqualTo(CheckoutPaymentStatus.PENDING);
    assertThat(order("order-100").isPaid()).isFalse();
    assertThat(order("order-100").isPaymentDeclined()).isFalse();
    assertThat(order("order-100").requiresPaymentReconciliation()).isTrue();
}
~~~

Đây là kiểm thử quan trọng: consumer không thể kết luận giao dịch thất bại chỉ vì response bị mất.

### 5.3. Test giữ idempotency key qua lần thử lại

~~~java
@Test
void reusesTheSameIdempotencyKeyForTheSamePaymentAttempt() {
    StubPaymentGateway gateway = new StubPaymentGateway();
    gateway.returns(new AuthorizationResult.Pending("provider-ref"));
    CheckoutApplicationService service = serviceUsing(gateway);

    service.pay("order-100");
    String firstKey = gateway.lastRequest().idempotencyKey();

    service.pay("order-100");
    String secondKey = gateway.lastRequest().idempotencyKey();

    assertThat(secondKey).isEqualTo(firstKey);
}
~~~

Test cần mô hình hóa cùng một payment attempt. Nếu người dùng chủ động tạo một lần thanh toán mới sau khi lần trước đã kết thúc, hệ thống có thể tạo key mới theo quy tắc nghiệp vụ. Không tạo key mới chỉ vì một request bị timeout.

## 6. Kiểm thử adapter ánh xạ lỗi provider

Consumer test không kiểm tra việc HTTP 503 được chuyển thành exception nào. Đó là trách nhiệm của adapter test.

Giả sử provider có API trả:

- 200 với status `APPROVED`.
- 200 với status `DECLINED`.
- 202 với status `PROCESSING`.
- 429 với Retry-After.
- 503 hoặc timeout.

Adapter phải ánh xạ theo semantics provider đã cam kết, không chỉ theo con số HTTP.

Ví dụ khung:

~~~java
class HttpPaymentGatewayTest {

    @Test
    void mapsApprovedResponseToInternalResult() {
        mockServer.enqueueJson(
            200,
            """
            {"status":"APPROVED","reference":"p-900"}
            """
        );

        AuthorizationResult result = gateway().authorize(validRequest());

        assertThat(result)
            .isEqualTo(new AuthorizationResult.Approved("p-900"));
    }

    @Test
    void mapsBusinessDeclineWithoutLeakingProviderException() {
        mockServer.enqueueJson(
            200,
            """
            {"status":"DECLINED","reason":"LIMIT_EXCEEDED"}
            """
        );

        AuthorizationResult result = gateway().authorize(validRequest());

        assertThat(result).isEqualTo(
            new AuthorizationResult.Declined("LIMIT_EXCEEDED")
        );
    }
}
~~~

`mockServer` là fixture giả lập HTTP; API cụ thể tùy WireMock, MockWebServer hoặc test server mà dự án sử dụng.

### 6.1. Test connection refused

Cho client gọi một port không có server lắng nghe hoặc dùng transport giả lập connection failure trước khi gửi body.

Kiểm tra:

- Adapter trả `PaymentProviderUnavailableException`.
- Không có provider reference được tạo.
- Không có log chứa credential hoặc dữ liệu nhạy cảm.
- Retry policy chỉ thử lại theo giới hạn đã định.

Chỉ phân loại là unavailable nếu adapter có bằng chứng request chưa được tiếp nhận. Nếu transport không xác định được request đã đến server hay chưa, dùng outcome unknown.

### 6.2. Test timeout sau khi server đã nhận request

Dùng test server ghi nhận idempotency key và request body, sau đó trì hoãn hoặc đóng kết nối trước khi trả response.

Kiểm tra:

- Adapter không chuyển timeout thành Declined.
- Adapter trả `PaymentOutcomeUnknownException` hoặc trạng thái Unknown tương đương.
- Idempotency key trong exception/request vẫn được giữ.
- Lần gọi tiếp theo dùng cùng key hoặc thực hiện query reconciliation.
- Provider fixture chỉ tạo một side effect cho cùng key.

Kịch bản này mô phỏng trường hợp nguy hiểm nhất: server có thể đã xử lý, nhưng caller không biết kết quả.

### 6.3. Test HTTP 5xx

Không giả định tất cả 5xx đều có cùng semantics:

- Nếu provider cam kết request chưa được xử lý khi trả một mã lỗi cụ thể, adapter có thể phân loại là retryable.
- Nếu provider có thể đã xử lý trước khi gặp lỗi, adapter phải biểu diễn kết quả chưa xác định.
- Nếu tài liệu provider không nêu rõ, thiết kế an toàn là không thực hiện một charge mới với key mới; cần tra cứu hoặc đối soát bằng key cũ.

Test phải phản ánh cam kết thực tế của provider.

### 6.4. Test response sai định dạng

Provider có thể trả JSON thiếu field, status không nhận diện hoặc body không parse được. Nếu request có thể đã được xử lý, lỗi parse không có nghĩa giao dịch bị từ chối.

Kiểm tra adapter:

- Không tạo default Approved.
- Không tạo Declined chỉ vì parser lỗi.
- Trả Unknown hoặc exception có semantics tương đương.
- Ghi log có correlation ID và mã lỗi kỹ thuật, không ghi toàn bộ payload nhạy cảm.

## 7. Kiểm thử retry, backoff và circuit breaker

Retry giúp phục hồi từ lỗi tạm thời nhưng có thể tạo duplicate side effect nếu dùng sai.

### 7.1. Retry policy

Một retry policy cần xác định:

- Lỗi nào được retry.
- Số lần thử tối đa.
- Backoff giữa các lần thử.
- Overall deadline.
- Idempotency key có được giữ nguyên không.
- Khi nào dừng và chuyển sang reconciliation.

Không retry vô hạn. Không retry lỗi nghiệp vụ như Declined. Không tạo key mới cho cùng một ý định thanh toán.

### 7.2. Circuit breaker

Circuit breaker có thể ngăn gọi provider liên tục khi dependency đang lỗi. Các trạng thái thường gồm:

- **Closed:** cho phép request đi qua và theo dõi lỗi.
- **Open:** chặn request trong thời gian phục hồi.
- **Half-open:** cho phép một số request thử để xác định provider đã phục hồi chưa.

Khi circuit open, request chưa được gửi. Consumer có thể nhận lỗi unavailable/retryable theo contract. Khi half-open, chỉ những probe được cho phép mới đi đến provider.

### 7.3. Test circuit breaker

Một test nên xác minh:

1. Sau số lỗi liên tiếp vượt ngưỡng, circuit chuyển sang Open.
2. Request tiếp theo không gọi provider.
3. Consumer nhận kết quả unavailable/retryable có semantics rõ.
4. Sau thời gian chờ, circuit cho phép probe ở Half-open.
5. Probe thành công đưa circuit về Closed.
6. Probe thất bại đưa circuit trở lại Open.

Dùng clock giả hoặc scheduler điều khiển được để test ổn định. Tránh dùng sleep dài trong unit test.

### 7.4. Bulkhead và giới hạn tài nguyên

Nếu mọi request dùng chung một executor không giới hạn, provider chậm có thể chiếm hết thread và ảnh hưởng các use case khác. Bulkhead giới hạn số request đồng thời hoặc tách pool theo dependency.

Test nên xác minh khi pool đầy, request mới bị từ chối nhanh theo semantics đã công bố và không làm cạn tài nguyên của phần còn lại của ứng dụng.

## 8. Contract test cho failure semantics

Contract test không chỉ kiểm tra happy path. Các implementation của port phải có cùng cách thể hiện những tình huống quan trọng.

| Điều kiện | Contract phải giữ |
| --- | --- |
| Provider từ chối | Trả Declined và reason code nội bộ. |
| Provider đang xử lý | Trả Pending, không giả định đã hoàn tất. |
| Chắc chắn chưa gửi request | Báo unavailable/retryable. |
| Có thể đã gửi và xử lý | Báo outcome unknown, giữ key để đối soát. |
| Gửi lại cùng key và cùng payload | Không tạo thêm side effect nếu contract bảo đảm idempotency. |
| Cùng key, payload khác | Báo xung đột theo contract. |
| Response mới chưa biết | Không mặc định thành công; xử lý an toàn và quan sát được. |

Nếu fake và adapter thật có semantics khác nhau, consumer test có thể pass nhưng production vẫn lỗi. Vì vậy, contract suite nên chạy trên fake và adapter, còn adapter có thêm integration test với sandbox khi có thể.

## 9. Thiết kế quy trình phục hồi sau lỗi

Một dependency failure cần có cách tiếp tục công việc.

### 9.1. Khi request chắc chắn chưa được gửi

1. Lưu trạng thái thanh toán có thể retry.
2. Giữ payment attempt ID và idempotency key.
3. Thử lại theo retry budget.
4. Nếu vượt deadline, hiển thị trạng thái đang gặp sự cố hoặc cho phép tiếp tục sau.

### 9.2. Khi kết quả chưa xác định

1. Lưu trạng thái `PAYMENT_OUTCOME_UNKNOWN`.
2. Không cho phép tạo charge mới với key khác cho cùng attempt.
3. Query provider bằng reference hoặc idempotency key nếu API hỗ trợ.
4. Chờ webhook/event xác nhận nếu provider hỗ trợ.
5. Nếu không có kết quả, đưa vào reconciliation queue hoặc quy trình vận hành.
6. Chuyển trạng thái thành Paid hoặc Declined chỉ khi có bằng chứng đáng tin cậy.

### 9.3. Khi provider phục hồi

Không nên phát lại tất cả request đang chờ một cách đồng loạt. Cần giới hạn concurrency, giữ key, áp dụng backoff và theo dõi kết quả. Với workflow quan trọng, dùng outbox hoặc job bền vững để không mất yêu cầu sau khi process restart.

### 9.4. Không giữ transaction database qua network call dài

Thường nên lưu payment attempt trước, thực hiện lời gọi bên ngoài ngoài transaction dài, rồi lưu kết quả bằng transaction mới. Cần thiết kế trạng thái trung gian và optimistic locking hoặc version để tránh hai worker xử lý cùng attempt.

## 10. Kịch bản thực hành từng bước

Thực hiện bài tập theo thứ tự:

### Bước 1: Đọc contract hiện tại

- Xác định port mà consumer đang dùng.
- Liệt kê input, output, exception và side effect.
- Ghi rõ idempotency và timeout semantics.
- Tìm kiểu dữ liệu của provider có bị lộ qua port không.

### Bước 2: Viết contract test cho happy path

- Approved trả reference hợp lệ.
- Declined trả reason code.
- Pending không bị hiểu thành hoàn tất.
- Request được chuyển đúng order ID, amount, currency và key.

### Bước 3: Viết consumer test cho failure

- Connection refused.
- Timeout sau khi request có thể đã được xử lý.
- Provider unavailable trong thời gian circuit open.
- Provider trả kết quả chưa xác định.

Xác minh order không bị đánh dấu Paid hoặc Declined sai.

### Bước 4: Viết adapter test

- Map HTTP success sang Approved/Declined/Pending.
- Map lỗi kết nối và timeout theo đúng semantics.
- Xử lý 429/5xx theo chính sách provider.
- Xử lý malformed response an toàn.
- Không để SDK exception rò rỉ vào consumer.

### Bước 5: Kiểm tra idempotency và retry

- Gửi cùng request hai lần với cùng key.
- Xác minh chỉ có một side effect.
- Mô phỏng timeout sau khi provider đã ghi nhận request.
- Retry hoặc query với cùng key.
- Xác minh không có charge thứ hai.

### Bước 6: Kiểm tra recovery

- Mô phỏng provider down.
- Xác minh trạng thái retryable hoặc unknown được lưu bền vững.
- Cho provider hoạt động lại.
- Xác minh worker/reconciliation xử lý attempt cũ.
- Xác minh trạng thái cuối cùng phù hợp với kết quả provider.

## 11. Tiêu chí chấp nhận

Hoàn thành bài thực hành khi:

- [ ] Consumer chỉ phụ thuộc vào port nội bộ.
- [ ] Port không phơi bày SDK type hoặc HTTP response type.
- [ ] Contract test chạy được với ít nhất một fake implementation.
- [ ] Adapter test xác minh mapping của Approved, Declined và Pending.
- [ ] Connection refused được phân biệt với outcome unknown.
- [ ] Timeout sau khi request được nhận không bị coi là Declined.
- [ ] Cùng payment attempt giữ nguyên idempotency key khi retry.
- [ ] Test chứng minh duplicate request không tạo side effect thứ hai khi provider contract hỗ trợ idempotency.
- [ ] Circuit breaker open không gửi request ra provider.
- [ ] Response sai định dạng được xử lý an toàn.
- [ ] Consumer không đánh dấu đơn hàng Paid khi kết quả chưa xác định.
- [ ] Có cách reconciliation hoặc theo dõi attempt chưa xác định.
- [ ] Test không phụ thuộc vào thời gian chờ dài hoặc provider production.

## 12. Câu hỏi phân tích sau thực hành

1. Tại sao connection refused và read timeout không nên được ánh xạ thành cùng một trạng thái?
2. Nếu provider trả HTTP 500 sau khi đã ghi nhận thanh toán, consumer cần làm gì?
3. Idempotency key nên được tạo ở đâu và tồn tại trong bao lâu?
4. Khi provider không hỗ trợ idempotency, hệ thống có thể dùng cơ chế nào để giảm rủi ro duplicate?
5. Contract test nên kiểm tra điều gì chung cho mọi adapter, và điều gì thuộc riêng HTTP adapter?
6. Circuit breaker Open có nghĩa provider từ chối giao dịch không? Vì sao?
7. Vì sao fake chỉ trả success và decline là chưa đủ để kiểm thử failure semantics?
8. Nếu response không parse được, điều kiện nào cho phép kết luận request chưa được xử lý?
9. Có nên retry 429 không? Cần xem header, deadline và semantics nào?
10. Làm thế nào để biết một payment attempt bị kẹt ở trạng thái unknown đã được đối soát?

## 13. Những lỗi thường gặp khi viết contract test

**Chỉ test happy path.** Consumer có thể xử lý đúng khi provider ổn định nhưng sai khi timeout hoặc trả trạng thái pending. Bổ sung failure matrix.

**Mock trực tiếp SDK trong consumer test.** Test bị gắn với provider type và chi tiết HTTP. Consumer nên mock/fake port nội bộ.

**Fake không thực hiện idempotency.** Test không phát hiện duplicate side effect. Fake phải mô phỏng đúng những bảo đảm mà contract công bố.

**Coi timeout là từ chối.** Response có thể bị mất sau khi provider đã xử lý. Dùng outcome unknown và reconciliation.

**Retry bằng key mới.** Mỗi lần thử có thể tạo một giao dịch mới. Giữ key ổn định cho cùng payment attempt.

**Retry mọi 5xx.** Provider có thể đã commit side effect trước khi trả lỗi. Phân loại theo tài liệu và hành vi được kiểm chứng.

**Dùng sleep để test circuit breaker.** Test chậm và không ổn định. Dùng clock giả hoặc scheduler có thể điều khiển.

**Chỉ kiểm thử adapter bằng mock response thành công.** Mapping lỗi và payload sai định dạng vẫn chưa được kiểm tra. Bổ sung fixture failure.

**Để fake và adapter có semantics khác nhau.** Consumer test pass nhưng production có hành vi khác. Chạy contract suite trên nhiều implementation.

**Không lưu trạng thái phục hồi.** Process restart có thể làm mất attempt đang chờ. Dùng state bền vững, outbox hoặc reconciliation job.

## 14. Checklist review cuối cùng

- Contract có mô tả cả kết quả nghiệp vụ và lỗi hạ tầng không?
- Consumer có phân biệt unavailable, declined, pending và unknown không?
- Adapter có che giấu kiểu và exception của provider không?
- Contract test có chạy trên nhiều implementation không?
- Consumer test có bao phủ failure path mà không cần network không?
- Adapter test có kiểm tra request/response mapping và lỗi transport không?
- Retry có giới hạn và có giữ idempotency key không?
- Timeout có thể gây side effect không xác định đã được xử lý không?
- Circuit breaker và bulkhead có semantics dễ hiểu không?
- Có cơ chế reconciliation khi kết quả chưa xác định không?
- Có metric/log/trace đủ để điều tra mà không lộ dữ liệu nhạy cảm không?
- Các test có deterministic và chạy được trong CI không?

## Kết luận

Kiểm thử hợp đồng cần xác minh cả cách cộng tác bình thường lẫn cách consumer phản ứng khi dependency thất bại. Port nên công bố semantics rõ để consumer không phụ thuộc vào SDK hoặc giao thức cụ thể. Adapter chịu trách nhiệm ánh xạ response và lỗi của provider. Đặc biệt, phải phân biệt lỗi chắc chắn chưa gửi request với timeout có thể xảy ra sau khi provider đã thực hiện side effect. Contract tests, consumer tests và adapter tests bổ sung cho nhau; idempotency và reconciliation bảo vệ workflow khi kết quả chưa xác định. Khi các bảo đảm này được kiểm thử, hệ thống có thể thay implementation và phục hồi sau sự cố mà vẫn giữ hợp đồng cộng tác ổn định.
