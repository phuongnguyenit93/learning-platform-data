# Tách phụ thuộc bên ngoài qua adapter

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Nhận diện những phụ thuộc bên ngoài khiến mô hình nghiệp vụ bị gắn với SDK, framework hoặc giao thức của nhà cung cấp.
- Phân biệt port và adapter trong kiến trúc Ports and Adapters.
- Thiết kế port theo nhu cầu của consumer và đặt adapter tại ranh giới tích hợp.
- Chuyển đổi request, response, exception, trạng thái và kiểu dữ liệu bên ngoài thành hợp đồng nội bộ ổn định.
- Quản lý cấu hình, credential, timeout, retry và lifecycle của client bên ngoài.
- Kiểm thử adapter bằng unit test, contract test và integration test.
- Thay provider hoặc thư viện mà không buộc toàn bộ consumer thay đổi theo.

## 1. Vì sao cần tách phụ thuộc bên ngoài?

Ứng dụng thường cộng tác với thành phần nằm ngoài quyền kiểm soát của nhóm phát triển:

- SDK của cổng thanh toán, nhà vận chuyển hoặc dịch vụ gửi email.
- HTTP API của đối tác.
- Database driver, message broker hoặc object storage client.
- Thư viện xác thực, mã hóa, tìm kiếm hoặc phân tích dữ liệu.
- Framework cung cấp cơ chế scheduling, cache hoặc persistence.

Các thành phần này có API, kiểu dữ liệu, quy tắc lỗi và vòng đời riêng. Chúng có thể thay đổi khi nhà cung cấp phát hành phiên bản mới, đổi giao thức, ngừng hỗ trợ một endpoint hoặc điều chỉnh chính sách vận hành.

Nếu domain service gọi trực tiếp SDK, mô hình nghiệp vụ phải biết những chi tiết như VendorRequest, VendorResponse, HTTP status, exception class, token, connection pool hoặc cách SDK biểu diễn tiền. Khi đó, một thay đổi ở nhà cung cấp có thể lan sang nhiều use case.

Adapter tạo một ranh giới chuyển đổi. Phía trong ứng dụng dùng ngôn ngữ và hợp đồng do ứng dụng sở hữu; phía ngoài adapter sử dụng API của thư viện hoặc nhà cung cấp. Adapter chịu trách nhiệm chuyển đổi giữa hai thế giới.

Mục tiêu không phải tạo thêm một lớp cho mọi lời gọi. Mục tiêu là cô lập một quyết định dễ thay đổi để consumer không phải phụ thuộc vào chi tiết của provider.

## 2. Port và adapter trong kiến trúc Ports and Adapters

Kiến trúc Ports and Adapters (còn gọi là Hexagonal Architecture) phân biệt:

- **Port:** hợp đồng mô tả một khả năng mà application core cần hoặc công bố.
- **Adapter:** thành phần chuyển đổi giữa port và một công nghệ, giao thức hoặc actor bên ngoài.

Port thể hiện nhu cầu hoặc capability theo ngôn ngữ của ứng dụng. Adapter biết cách kết nối với hệ thống cụ thể.

~~~mermaid
flowchart LR
    A[External payment provider] --> B[Payment SDK]
    B --> C[Payment adapter]
    C --> D[PaymentGateway port]
    D --> E[Application core]
    E --> F[Order use case]
~~~

Sơ đồ trên minh họa một adapter phía ngoài ứng dụng. Trong code, application core định nghĩa port và adapter triển khai port đó. Composition root lắp implementation cụ thể vào consumer.

### 2.1. Outbound port

Outbound port mô tả điều application cần từ hệ thống bên ngoài. Ví dụ:

- PaymentGateway: yêu cầu thanh toán và tra cứu kết quả.
- ShippingLabelProvider: tạo nhãn vận chuyển.
- DocumentStore: lưu và đọc tài liệu.
- NotificationSender: gửi thông báo.

Port nên được đặt ở phía consumer hoặc một module contract mà consumer thực sự sở hữu. Nó không nên chỉ sao chép nguyên xi API của SDK.

### 2.2. Outbound adapter

Outbound adapter triển khai port bằng một công nghệ cụ thể. Ví dụ VendorPaymentGateway dùng SDK của nhà cung cấp A; HttpShippingAdapter gọi REST API của hãng vận chuyển B.

Adapter chịu trách nhiệm:

- Tạo request theo schema bên ngoài.
- Gọi API hoặc SDK.
- Chuyển response thành kiểu nội bộ.
- Ánh xạ lỗi bên ngoài thành nhóm lỗi ổn định.
- Áp dụng timeout, authentication và retry policy.
- Quản lý resource và cấu hình client.

### 2.3. Inbound adapter

Inbound adapter nhận yêu cầu từ actor bên ngoài và gọi use case trong application core. Ví dụ REST controller, message listener hoặc command-line handler.

Inbound adapter cũng có vai trò bảo vệ boundary: chuyển HTTP request hoặc message payload thành command nội bộ, xác thực dữ liệu và chuyển kết quả use case thành response phù hợp.

Bài học này tập trung vào việc tách phụ thuộc bên ngoài mà ứng dụng gọi đến, nhưng cùng một nguyên tắc boundary có thể áp dụng cho cả hai chiều.

## 3. Thiết kế port theo nhu cầu của consumer

Hãy bắt đầu từ use case và câu hỏi: consumer cần provider thực hiện điều gì?

Giả sử Order Application cần thu tiền cho một đơn hàng. Consumer cần:

- Mã đơn hàng.
- Số tiền và currency.
- Idempotency key để retry cùng một ý định.
- Kết quả phân biệt được đã chấp nhận, bị từ chối và chưa xác định.

Consumer không cần biết SDK dùng class nào, endpoint nào hoặc JSON field nào.

Một port có thể được định nghĩa:

~~~java
public interface PaymentGateway {
    PaymentResult charge(ChargeCommand command);
}

public record ChargeCommand(
    String orderId,
    Money amount,
    String idempotencyKey
) {}

public sealed interface PaymentResult {
    record Approved(String paymentReference) implements PaymentResult {}
    record Declined(String reasonCode) implements PaymentResult {}
    record Unknown(String correlationReference) implements PaymentResult {}
}
~~~

Port dùng Money và các kiểu do ứng dụng sở hữu. Nó không nhận VendorPaymentRequest hoặc trả VendorPaymentResponse.

### 3.1. Port phải công bố đủ semantics

Một hợp đồng quá mỏng có thể khiến consumer vẫn phải đoán:

- Approved nghĩa là đã capture tiền hay chỉ authorize?
- Declined là từ chối nghiệp vụ hay lỗi kỹ thuật?
- Unknown có thể xảy ra khi timeout sau khi provider đã xử lý không?
- Retry cùng idempotency key có an toàn không?
- Số tiền dùng đơn vị nhỏ nhất hay decimal?

Hãy công bố những semantics consumer cần để ra quyết định đúng. Giảm phụ thuộc không có nghĩa làm hợp đồng mơ hồ.

### 3.2. Không sao chép toàn bộ API của provider

Nếu SDK có hàng chục method nhưng use case chỉ cần charge và query status, port không cần phơi bày mọi method đó. Hợp đồng nên phản ánh capability được ứng dụng sử dụng.

Nếu một consumer khác cần refund, có thể thêm một capability riêng hoặc mở rộng port theo nhu cầu thật. Tránh tạo một interface tổng quát với nhiều method mà phần lớn consumer không dùng.

### 3.3. Kiểu dữ liệu thuộc về ai?

Các kiểu nằm trong port nên thuộc ngôn ngữ của ứng dụng:

- Money thay vì VendorAmount.
- PaymentReference thay vì VendorTransactionObject.
- ShippingAddress thay vì SDKAddress.
- NotificationMessage thay vì ProviderPayload.

Nếu port dùng trực tiếp kiểu của provider, consumer vẫn phụ thuộc vào provider dù lời gọi đã đi qua interface.

## 4. Adapter chuyển đổi giữa hai mô hình

Adapter là nơi ánh xạ từ hợp đồng nội bộ sang API bên ngoài và ngược lại.

~~~java
public final class VendorPaymentGateway implements PaymentGateway {
    private final VendorClient client;

    public VendorPaymentGateway(VendorClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult charge(ChargeCommand command) {
        VendorRequest request = new VendorRequest(
            command.orderId(),
            command.amount().minorUnits(),
            command.amount().currency(),
            command.idempotencyKey()
        );

        try {
            VendorResponse response = client.createPayment(request);
            return mapResponse(response);
        } catch (VendorTimeoutException exception) {
            return new PaymentResult.Unknown(command.idempotencyKey());
        } catch (VendorDeclinedException exception) {
            return new PaymentResult.Declined(mapReason(exception));
        } catch (VendorClientException exception) {
            throw new PaymentProviderUnavailableException(
                safeErrorCode(exception)
            );
        }
    }

    private PaymentResult mapResponse(VendorResponse response) {
        return switch (response.status()) {
            case ACCEPTED ->
                new PaymentResult.Approved(response.reference());
            case REJECTED ->
                new PaymentResult.Declined(response.reasonCode());
            case PROCESSING ->
                new PaymentResult.Unknown(response.reference());
        };
    }
}
~~~

Đây là ví dụ minh họa; class và exception cụ thể phụ thuộc SDK thực tế. Adapter chuyển kiểu dữ liệu, trạng thái và lỗi bên ngoài thành hợp đồng nội bộ.

### 4.1. Ánh xạ request

Adapter có thể:

- Chuyển Money thành amount và currency theo schema provider.
- Chuyển địa chỉ nội bộ thành cấu trúc mà hãng vận chuyển yêu cầu.
- Chuẩn hóa timezone và định dạng ngày giờ.
- Gắn idempotency key, correlation ID hoặc header cần thiết.
- Loại bỏ field nội bộ không được phép gửi ra ngoài.

Consumer không nên tự tạo VendorRequest vì khi schema provider đổi, mọi consumer sẽ phải cập nhật.

### 4.2. Ánh xạ response

Adapter chuyển response bên ngoài thành kiểu nội bộ có semantics rõ. Không nên trả nguyên response object cho consumer rồi yêu cầu họ tự kiểm tra status, field tùy chọn hoặc mã lỗi của provider.

Nếu provider thêm một trạng thái mới, adapter có thể ánh xạ nó sang một trạng thái nội bộ an toàn như Unknown hoặc UnsupportedOutcome, tùy hợp đồng. Không nên mặc định mọi trạng thái chưa biết là Approved.

### 4.3. Ánh xạ exception

Exception từ SDK có thể thay đổi theo phiên bản. Adapter nên chuyển chúng thành nhóm lỗi ổn định mà consumer hiểu:

- InvalidRequest: input không hợp lệ.
- Rejected: provider từ chối theo quy tắc nghiệp vụ.
- Unavailable: không thể liên lạc hoặc dịch vụ tạm thời không sẵn sàng.
- UnknownOutcome: request có thể đã được xử lý nhưng caller chưa biết kết quả.
- ConfigurationFailure: credential hoặc cấu hình không hợp lệ.

Không nên bắt mọi exception rồi trả một giá trị mặc định. Làm vậy có thể biến lỗi kỹ thuật thành kết quả nghiệp vụ sai.

## 5. Adapter bảo vệ mô hình nghiệp vụ khỏi ngôn ngữ bên ngoài

Provider thường có mô hình và thuật ngữ riêng. Một payment provider có thể dùng trạng thái `authorized`, `captured`, `pending_review` và `reversed`; ứng dụng có thể dùng `PaymentAuthorized`, `PaymentSettled` hoặc `PaymentUnknown`.

Nếu hai mô hình không khớp, adapter có thể đóng vai trò Anti-Corruption Layer: chuyển đổi ngữ nghĩa của hệ thống bên ngoài để mô hình nội bộ không bị chi phối bởi khái niệm của provider.

Ví dụ:

| Provider concept | Internal concept | Lưu ý |
| --- | --- | --- |
| `CAPTURED` | `PaymentSettled` | Chỉ dùng khi provider xác nhận đã capture. |
| `DECLINED` | `PaymentRejected` | Giữ reason code đã chuẩn hóa. |
| `PROCESSING` | `PaymentUnknown` hoặc `PaymentPending` | Phân biệt chưa biết kết quả với đang xử lý đã xác nhận. |
| `REVERSED` | `PaymentReversed` | Không tự coi là refund nếu semantics khác. |

Không nên dịch máy móc tên enum. Hãy xác định ý nghĩa nghiệp vụ và tác động của từng trạng thái.

Adapter cũng có thể chuẩn hóa:

- Đơn vị tiền và precision.
- Timezone và timestamp.
- Mã địa chỉ, quốc gia và postal code.
- Pagination và sort order.
- Error code và retry classification.
- Quy tắc null, missing field và default.

## 6. Đặt adapter tại boundary và lắp ghép ở composition root

Application core chỉ phụ thuộc port. Adapter triển khai port. Một composition root (điểm lắp ghép) chọn adapter cụ thể và inject vào consumer.

~~~mermaid
flowchart TD
    A[OrderApplicationService] --> P[PaymentGateway port]
    P -. implemented by .-> B[VendorPaymentGateway]
    B --> C[VendorClient]
    D[Spring Configuration] --> A
    D --> B
~~~

Trong Spring:

~~~java
@Configuration
class PaymentConfiguration {

    @Bean
    VendorClient vendorClient(PaymentProperties properties) {
        return VendorClient.builder()
            .apiKey(properties.apiKey())
            .connectTimeout(properties.connectTimeout())
            .readTimeout(properties.readTimeout())
            .build();
    }

    @Bean
    PaymentGateway paymentGateway(VendorClient client) {
        return new VendorPaymentGateway(client);
    }
}
~~~

Consumer nhận port:

~~~java
@Service
class OrderApplicationService {
    private final PaymentGateway paymentGateway;

    OrderApplicationService(PaymentGateway paymentGateway) {
        this.paymentGateway = paymentGateway;
    }
}
~~~

OrderApplicationService không biết bean VendorClient tồn tại. Nó chỉ biết PaymentGateway.

### 6.1. Một port có thể có nhiều adapter

Có thể có:

- VendorAPaymentGateway cho provider A.
- VendorBPaymentGateway cho provider B.
- SandboxPaymentGateway cho môi trường kiểm thử.
- FakePaymentGateway cho unit test.

Composition root chọn implementation theo cấu hình hoặc môi trường. Nếu có nhiều implementation cùng lúc, cần quy tắc chọn rõ ràng bằng qualifier, profile hoặc factory; tránh để consumer biết cách phân biệt provider.

### 6.2. Không để Service Locator phá boundary

Nếu application service gọi `ApplicationContext.getBean(VendorClient.class)`, dependency bên ngoài lại bị ẩn bên trong consumer. Điều này làm khó test và khiến application core biết framework.

Hãy inject port qua constructor. Việc tạo và chọn adapter thuộc composition root.

## 7. Cấu hình, credential và lifecycle của dependency bên ngoài

Adapter thường chịu trách nhiệm quản lý những chi tiết mà consumer không cần biết.

### 7.1. Cấu hình tập trung

Các giá trị như endpoint, timeout, retry limit, region và feature flag nên được quản lý qua cấu hình có kiểu và validation.

Không hard-code credential trong adapter hoặc commit secret vào source control. Dùng secret manager hoặc cơ chế cấu hình bảo mật của môi trường.

### 7.2. Timeout

Timeout cần được phân biệt:

- Connection timeout: thời gian thiết lập kết nối.
- Read/response timeout: thời gian chờ phản hồi.
- Overall deadline: ngân sách thời gian cho toàn bộ thao tác, kể cả retry.

Nếu SDK retry nhiều lần, overall deadline nên giới hạn tổng thời gian. Nếu không, mỗi lần retry có thể tiêu tốn timeout riêng và làm use case vượt quá thời gian mà caller cho phép.

### 7.3. Retry và idempotency

Retry phù hợp với một số lỗi tạm thời, nhưng không an toàn cho mọi thao tác. Nếu request có side effect, retry cần idempotency key hoặc cơ chế đối soát.

Adapter nên:

- Phân biệt lỗi retryable với permanent failure.
- Giữ cùng idempotency key cho các lần retry của cùng ý định.
- Dùng backoff và giới hạn số lần thử.
- Không retry một kết quả từ chối nghiệp vụ như thể đó là lỗi mạng.
- Trả Unknown khi không thể xác định thao tác đã xảy ra hay chưa.

Không để adapter, SDK và consumer tự retry không giới hạn ở nhiều tầng. Hãy xác định ngân sách retry và nơi chịu trách nhiệm.

### 7.4. Resource lifecycle

HTTP client, connection pool, executor, stream hoặc database connection có thể cần được đóng đúng cách. Adapter hoặc factory sở hữu resource nên chịu trách nhiệm lifecycle.

Trong Spring, bean singleton có thể quản lý một client dùng chung nếu SDK cho phép thread-safe. Cần kiểm tra tài liệu của thư viện trước khi chia sẻ instance giữa nhiều request. Khi ApplicationContext dừng, resource phải được đóng theo cơ chế phù hợp.

Consumer không nên tự gọi `close()` cho client dùng chung sau mỗi lần charge nếu adapter là owner của client đó.

## 8. Không để transaction nội bộ phụ thuộc transaction của provider

Một lời gọi đến provider bên ngoài thường không tham gia transaction database của ứng dụng. Nếu Order Service cập nhật order rồi gọi Payment Gateway, lỗi mạng không thể tự rollback một khoản tiền đã được capture ở provider.

Hãy xác định rõ:

- Thời điểm cập nhật trạng thái order.
- Trạng thái trung gian khi kết quả thanh toán chưa rõ.
- Cách retry hoặc đối soát.
- Compensation nếu một bước sau thất bại.
- Cách phát event sau khi trạng thái nội bộ được commit.

Với workflow nhiều bước, có thể cần Saga hoặc process manager. Adapter chỉ cô lập giao tiếp với provider; nó không tự giải quyết transaction xuyên dịch vụ.

Ví dụ, nếu provider timeout sau khi đã nhận yêu cầu capture, adapter không nên trả Declined chỉ vì không nhận được response. Nó cần trả Unknown hoặc ném một lỗi có semantics tương đương để use case thực hiện đối soát bằng idempotency key.

## 9. Kiểm thử port và adapter

Tách port khỏi adapter giúp kiểm thử consumer mà không cần gọi hệ thống bên ngoài trong mọi test.

### 9.1. Unit test consumer với fake

Một fake triển khai port có thể trả kết quả được kiểm soát:

~~~java
final class FakePaymentGateway implements PaymentGateway {
    private PaymentResult nextResult;
    private final List<ChargeCommand> received = new ArrayList<>();

    void returns(PaymentResult result) {
        this.nextResult = result;
    }

    @Override
    public PaymentResult charge(ChargeCommand command) {
        received.add(command);
        return nextResult;
    }

    List<ChargeCommand> receivedCommands() {
        return List.copyOf(received);
    }
}
~~~

Test OrderApplicationService có thể xác minh command gửi đúng và xử lý Approved, Declined hoặc Unknown mà không cần SDK thật.

Fake cần tuân theo contract. Nếu fake luôn trả kết quả tức thời trong khi port thực tế có thể timeout hoặc trả Unknown, test có thể tạo cảm giác an toàn sai.

### 9.2. Unit test adapter với stub hoặc mock server

Kiểm tra:

- Request được serialize đúng.
- Header, authentication và idempotency key được gửi đúng.
- Response được ánh xạ thành trạng thái nội bộ.
- HTTP status và exception được phân loại đúng.
- Unknown field hoặc response thiếu dữ liệu được xử lý an toàn.
- Secret không xuất hiện trong log.

Với HTTP adapter, mock server như WireMock hoặc MockWebServer có thể mô phỏng response, timeout và lỗi mạng. Với SDK có thể chạy cục bộ, dùng fake transport hoặc fixture theo khả năng thư viện.

### 9.3. Contract test

Một contract suite có thể chạy trên nhiều implementation của cùng port:

~~~java
abstract class PaymentGatewayContractTest {

    protected abstract PaymentGateway gateway();

    @Test
    void mapsAcceptedPayment() {
        PaymentResult result = gateway().charge(validCommand());
        assertThat(result)
            .isInstanceOf(PaymentResult.Approved.class);
    }

    @Test
    void preservesIdempotencyForRepeatedCommand() {
        ChargeCommand command = validCommandWithStableKey();
        PaymentResult first = gateway().charge(command);
        PaymentResult second = gateway().charge(command);
        assertThat(second).isEqualTo(first);
    }
}
~~~

Test trên là khung minh họa. Với adapter dùng provider thật, fixture cần sandbox hoặc test environment và xác minh side effect thực tế, không chỉ so sánh hai response object.

### 9.4. Integration test với provider hoặc môi trường tương thích

Integration test xác minh giao thức và hành vi thật hơn:

- Credential và TLS.
- Request/response schema.
- Provider sandbox.
- Connection pool và timeout.
- Retry, idempotency và lỗi thực tế.
- Resource cleanup.

Không nên chạy mọi unit test qua provider thật vì test sẽ chậm, phụ thuộc mạng và có thể tạo side effect hoặc chi phí. Chọn một tập integration test nhỏ nhưng đại diện.

### 9.5. Kiểm thử khi provider không sẵn sàng

Giả lập:

- DNS hoặc connection failure.
- Timeout trước khi provider nhận request.
- Timeout sau khi provider đã xử lý.
- HTTP 429 hoặc 5xx.
- Credential hết hạn.
- Response không hợp lệ hoặc thiếu trường.
- Provider trả trạng thái mới chưa biết.

Consumer cần nhận semantics ổn định cho từng trường hợp. Adapter không nên để exception tùy ý của SDK lan khắp application core.

## 10. Thay provider mà không đổi consumer

Một lý do quan trọng để có adapter là khả năng thay implementation.

~~~mermaid
flowchart TD
    A[OrderApplicationService] --> P[PaymentGateway]
    P --> B[Vendor A adapter]
    P --> C[Vendor B adapter]
    P --> D[Sandbox adapter]
~~~

Nếu chuyển từ Vendor A sang Vendor B:

1. Giữ port và semantics mà consumer đang sử dụng nếu chúng vẫn phù hợp.
2. Tạo adapter mới cho API Vendor B.
3. Ánh xạ trạng thái, tiền, lỗi và idempotency sang hợp đồng nội bộ.
4. Chạy cùng contract suite trên adapter mới.
5. Chạy integration test với sandbox của Vendor B.
6. Chọn adapter qua composition root hoặc cấu hình rollout.
7. Theo dõi kết quả và giữ phương án quay lại nếu dữ liệu và giao dịch cho phép.

Consumer không cần sửa chỉ vì provider đổi tên class hoặc endpoint. Tuy nhiên, nếu provider mới không cung cấp một bảo đảm mà use case cần, phải thay đổi hợp đồng hoặc quy trình một cách rõ ràng. Adapter không thể tạo ra semantics mà provider không hỗ trợ.

## 11. Những trường hợp adapter không nên che giấu

Adapter có trách nhiệm cô lập chi tiết kỹ thuật, nhưng không được làm mất thông tin quan trọng với nghiệp vụ.

Không nên:

- Chuyển mọi trạng thái thành Success/Failure nếu consumer cần phân biệt Pending và Unknown.
- Nuốt exception rồi trả dữ liệu rỗng.
- Tự retry vô hạn và che giấu latency.
- Làm tròn tiền mà không theo quy tắc nghiệp vụ đã định.
- Chuyển timezone mà không xác định semantics.
- Biến provider rejection thành lỗi hệ thống chung.
- Che giấu việc provider chỉ hỗ trợ eventual consistency.
- Bỏ qua version hoặc idempotency khi provider yêu cầu.

Một abstraction tốt ẩn cách thực hiện nhưng vẫn công bố các bảo đảm và giới hạn cần thiết để consumer sử dụng đúng.

## 12. Kịch bản thực tế: tách SDK thanh toán khỏi Order

Giả sử OrderService đang gọi SDK trực tiếp:

~~~java
VendorResponse response = vendorClient.createPayment(
    new VendorRequest(
        order.getId(),
        order.getTotal().minorUnits(),
        order.getTotal().currency()
    )
);

if (response.status() == VendorStatus.CAPTURED) {
    order.markPaid(response.reference());
}
~~~

Các vấn đề:

- Order biết VendorClient, VendorRequest và VendorStatus.
- Order phải biết đơn vị tiền provider yêu cầu.
- Order phụ thuộc vào status và exception của SDK.
- Nếu đổi provider, logic trong Order phải sửa.
- Unit test cần mock SDK hoặc kéo dependency bên ngoài vào.

### 12.1. Tạo port theo nghiệp vụ

~~~java
public interface PaymentGateway {
    PaymentResult capture(ChargeCommand command);
}
~~~

### 12.2. Đưa SDK vào adapter

~~~java
public final class VendorPaymentAdapter implements PaymentGateway {
    private final VendorClient client;

    public VendorPaymentAdapter(VendorClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult capture(ChargeCommand command) {
        VendorRequest request = mapRequest(command);
        VendorResponse response = client.createPayment(request);
        return mapResult(response);
    }
}
~~~

### 12.3. Consumer chỉ dùng port

~~~java
public final class OrderPaymentService {
    private final PaymentGateway gateway;

    public OrderPaymentService(PaymentGateway gateway) {
        this.gateway = gateway;
    }

    public void pay(Order order) {
        PaymentResult result = gateway.capture(
            new ChargeCommand(
                order.id(),
                order.total(),
                order.paymentIdempotencyKey()
            )
        );

        if (result instanceof PaymentResult.Approved approved) {
            order.markPaid(approved.paymentReference());
        } else if (result instanceof PaymentResult.Declined declined) {
            order.markPaymentRejected(declined.reasonCode());
        } else {
            order.markPaymentPending();
        }
    }
}
~~~

OrderPaymentService không biết provider cụ thể. Nó vẫn biết các trạng thái nghiệp vụ cần thiết. Adapter cô lập SDK, còn application service điều phối use case và cập nhật Order theo kết quả.

Trong hệ thống dùng database transaction và provider bên ngoài, không giữ transaction database mở trong khi chờ network call dài nếu không cần. Cần xác định state transition, idempotency và quy trình đối soát cho kết quả Unknown.

## 13. Khi nào không cần adapter riêng?

Adapter có chi phí: thêm class, mapping, test và indirection. Không phải mọi thư viện đều cần một lớp bọc.

Có thể không cần adapter riêng khi:

- Dependency nhỏ, ổn định và chỉ được dùng tại một điểm.
- Kiểu của thư viện không lan vào domain hoặc public contract.
- Không có nhu cầu thay implementation và rủi ro thay đổi thấp.
- Một wrapper chỉ chuyển tiếp từng method mà không bảo vệ semantics hay lifecycle.

Nên cân nhắc adapter khi:

- Dependency xuất hiện trong nhiều consumer.
- API của provider không khớp ngôn ngữ nghiệp vụ.
- Cần chuyển đổi error, status, unit hoặc schema.
- Cần kiểm soát timeout, retry, authentication và lifecycle.
- Có khả năng thay provider hoặc thư viện.
- Muốn test application core độc lập với hạ tầng.

Đừng tạo `GenericExternalService` chỉ để gom tất cả lời gọi bên ngoài. Mỗi port nên thể hiện một capability cohesive với owner và consumer rõ ràng.

## 14. Quy trình tách một phụ thuộc bên ngoài

1. **Tìm điểm phụ thuộc:** xác định nơi SDK, framework hoặc API bên ngoài đang được gọi.
2. **Liệt kê consumer:** tìm các use case và module đang dùng kiểu hoặc exception của provider.
3. **Xác định nhu cầu:** ghi input, output, lỗi, side effect, timing và lifecycle mà consumer thực sự cần.
4. **Định nghĩa port:** dùng kiểu dữ liệu và ngôn ngữ của ứng dụng.
5. **Viết adapter:** ánh xạ request, response, lỗi và cấu hình của provider.
6. **Lắp ở composition root:** inject port vào consumer bằng dependency injection.
7. **Kiểm thử consumer:** dùng fake hoặc mock port để xác minh hành vi use case.
8. **Kiểm thử adapter:** xác minh mapping và lỗi với fixture hoặc mock server.
9. **Kiểm thử tích hợp:** chạy một tập test với SDK/provider thực tế hoặc sandbox.
10. **Đánh giá failure modes:** timeout, retry, duplicate, rate limit và kết quả chưa xác định.
11. **Chuyển consumer:** loại bỏ import và kiểu provider khỏi application core.
12. **Kiểm tra dependency graph:** xác minh hướng phụ thuộc không quay ngược từ core sang adapter.

Nếu phải thay đổi hợp đồng port, hãy xem đó là thay đổi API nội bộ và đánh giá tất cả consumer của port. Không nên chỉnh port theo từng chi tiết SDK mới nếu điều đó làm lộ provider trở lại.

## 15. Những sai lầm thường gặp

**Chỉ đổi tên SDK bằng một interface.** Nếu port vẫn nhận và trả kiểu của provider, coupling chưa được cô lập. Dùng model thuộc ứng dụng.

**Đặt port ở module provider.** Consumer vẫn phụ thuộc vào module bên ngoài để lấy abstraction. Đặt contract ở phía consumer hoặc module contract ổn định có owner rõ.

**Đưa logic nghiệp vụ vào adapter.** Adapter nên chuyển đổi và giao tiếp. Invariant và quyết định nghiệp vụ thuộc domain/application layer tương ứng.

**Nuốt mọi exception.** Consumer mất khả năng phân biệt từ chối, lỗi tạm thời và kết quả chưa xác định. Ánh xạ lỗi theo semantics.

**Retry không có idempotency.** Thao tác có side effect có thể xảy ra nhiều lần. Giữ key ổn định và giới hạn retry.

**Để consumer quản lý credential và client lifecycle.** Cấu hình và resource của provider bị lặp ở nhiều nơi. Đưa chúng vào adapter/factory và composition root.

**Tạo một adapter khổng lồ cho mọi provider.** Các capability không liên quan bị gom chung, làm thay đổi một provider ảnh hưởng phần khác. Tách theo trách nhiệm.

**Dùng fake không giống contract thật.** Test pass nhưng adapter thật có timeout, trạng thái hoặc lỗi khác. Chạy contract suite và integration test phù hợp.

**Che giấu trạng thái Unknown.** Timeout có thể xảy ra sau khi provider đã thực hiện side effect. Giữ trạng thái chưa xác định và có quy trình đối soát.

**Tạo abstraction cho mọi dependency.** Wrapper chuyển tiếp không bảo vệ quyết định thay đổi sẽ tăng độ phức tạp mà không giảm coupling. Chỉ tạo boundary khi có lợi ích cụ thể.

## 16. Checklist review

- Consumer có phụ thuộc trực tiếp vào SDK hoặc kiểu của provider không?
- Port có diễn đạt capability bằng ngôn ngữ của ứng dụng không?
- Port có đủ input, output, error và timing semantics không?
- Adapter có chuyển đổi request, response, status và exception không?
- Có kiểu dữ liệu hoặc enum của provider rò rỉ qua boundary không?
- Credential, endpoint, timeout và retry được quản lý tập trung chưa?
- Idempotency có bảo vệ side effect khi retry không?
- Kết quả Unknown hoặc timeout có được biểu diễn đúng không?
- Resource và client lifecycle có owner rõ không?
- Composition root có lắp adapter mà không làm consumer biết implementation không?
- Consumer có thể unit test bằng fake port không?
- Adapter có contract test và integration test phù hợp không?
- Có thể thay provider mà không sửa consumer khi semantics vẫn giữ nguyên không?
- Adapter có đang che giấu giới hạn thực tế hoặc chứa logic nghiệp vụ không?
- Abstraction có đủ nhỏ và cohesive để xứng đáng với chi phí duy trì không?

Adapter giúp đặt phụ thuộc bên ngoài phía sau một hợp đồng mà ứng dụng kiểm soát. Consumer biết capability, dữ liệu và semantics cần thiết; adapter chịu trách nhiệm giao tiếp với SDK hoặc provider, chuyển đổi mô hình và quản lý lỗi, cấu hình cùng lifecycle. Khi port được thiết kế theo nhu cầu thật, ứng dụng có thể thay thư viện hoặc nhà cung cấp với tác động tập trung ở boundary. Contract tests và integration tests xác minh adapter vẫn thực hiện đúng cam kết, còn application core giữ được tính độc lập và dễ bảo trì.
