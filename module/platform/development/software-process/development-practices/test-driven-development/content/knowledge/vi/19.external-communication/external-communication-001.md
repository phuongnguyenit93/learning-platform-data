# Phát triển client hoặc bộ chuyển đổi từ hợp đồng giao tiếp

Khi một ứng dụng cần gọi dịch vụ HTTP, gửi message hoặc tích hợp với một hệ thống bên ngoài, nhóm phát triển cần biết chính xác hai phía trao đổi dữ liệu và xử lý kết quả như thế nào. **Hợp đồng giao tiếp** mô tả những điều đó: địa chỉ và phương thức, cấu trúc request/response, ý nghĩa trường dữ liệu, mã lỗi, xác thực, giới hạn thời gian, retry, phiên bản và các quy tắc tương thích.

Phát triển client hoặc adapter từ hợp đồng có nghĩa là bắt đầu bằng hành vi giao tiếp đã thống nhất, sau đó xây một thành phần chuyển hợp đồng đó thành API phù hợp với ứng dụng. Client chịu trách nhiệm tạo request đúng, gửi request và nhận response. Adapter chuyển đổi dữ liệu, mã lỗi và ngữ nghĩa của giao thức bên ngoài thành khái niệm mà miền nghiệp vụ sử dụng. Trong Test-Driven Development (TDD), ta kiểm tra từng phần bằng test nhỏ và dùng contract test hoặc integration test để xác nhận client thực sự tuân thủ hợp đồng.

Không nên để logic nghiệp vụ phụ thuộc trực tiếp vào URL, JSON DTO, mã HTTP hoặc SDK của nhà cung cấp. Một ranh giới giao tiếp rõ giúp thay nhà cung cấp, cập nhật phiên bản API và xử lý lỗi mà không làm lan chi tiết hạ tầng vào toàn bộ ứng dụng.

## 1. Hợp đồng giao tiếp là cơ sở của thiết kế

Hợp đồng giao tiếp là thỏa thuận giữa consumer (bên gọi) và provider (bên cung cấp). Nó có thể được thể hiện bằng OpenAPI cho HTTP, AsyncAPI cho message/event, protobuf cho gRPC, schema Avro hoặc tài liệu giao thức được hai bên thống nhất.

Với một endpoint HTTP, cần xác định ít nhất:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Method và path | Dùng `GET`, `POST`, `PUT`, `PATCH` hay `DELETE`? Tài nguyên nằm ở đường dẫn nào? |
| Query và path parameter | Tên, kiểu, định dạng, giá trị hợp lệ và quy tắc mã hóa là gì? |
| Header | Có `Accept`, `Content-Type`, correlation ID, version hoặc idempotency key không? |
| Request body | Trường nào bắt buộc, trường nào tùy chọn, giới hạn kích thước và ý nghĩa dữ liệu? |
| Response | Status code nào tương ứng với thành công, không tìm thấy, từ chối hoặc lỗi hệ thống? |
| Schema | Kiểu dữ liệu, nullability, định dạng ngày giờ, tiền tệ và enum được biểu diễn ra sao? |
| Xác thực | Dùng OAuth2, API key, mTLS hay cơ chế khác? Token được làm mới thế nào? |
| Timeout và retry | Thời gian chờ, lỗi nào có thể retry và số lần retry tối đa? |
| Pagination và giới hạn | Có cursor, page token, rate limit hoặc giới hạn số bản ghi không? |
| Tương thích | Trường mới, trường bị bỏ, enum mới và phiên bản API được xử lý thế nào? |

Không suy đoán hợp đồng từ một response mẫu duy nhất. Ví dụ JSON có trường `status` không cho biết nó luôn hiện diện, có thể null hay chỉ xuất hiện khi lỗi. Hãy kiểm tra schema, ví dụ, mô tả và quyết định tương thích của provider.

## 2. Phân biệt port, client và adapter

Trong kiến trúc hướng cổng và bộ chuyển đổi (Ports and Adapters), mỗi thành phần có trách nhiệm riêng:

- **Port:** giao diện mà ứng dụng cần, được diễn đạt theo ngôn ngữ miền nghiệp vụ.
- **Client:** mã thực hiện giao tiếp theo giao thức, ví dụ tạo HTTP request hoặc gọi gRPC stub.
- **Adapter:** hiện thực port bằng cách sử dụng client, ánh xạ dữ liệu và chuyển lỗi của provider thành kết quả mà ứng dụng hiểu.
- **Provider:** hệ thống bên ngoài công bố hợp đồng giao tiếp.

Luồng phụ thuộc có thể hình dung như sau:

```mermaid
flowchart LR
    A[Use case / Domain] --> B[Port: ProductPriceCatalog]
    B -. implementation .-> C[HTTP Adapter]
    C --> D[HTTP Client]
    D --> E[External Pricing API]
    E --> D
    D --> C
    C --> A
```

Ví dụ, use case chỉ cần hỏi giá của một sản phẩm theo tiền tệ. Nó không cần biết provider dùng `GET /v1/prices/{sku}`, JSON hay mã trạng thái HTTP 404. Adapter chịu trách nhiệm chuyển các chi tiết đó thành kết quả miền như `Optional<Money>`.

Không cần tạo ba lớp riêng biệt nếu client và adapter quá nhỏ. Điều quan trọng là trách nhiệm và ranh giới được thể hiện rõ. Với một API đơn giản, một class adapter có thể vừa tạo request vừa ánh xạ response; khi giao thức phức tạp hoặc dùng lại nhiều nơi, tách HTTP client thành thành phần riêng sẽ hữu ích.

## 3. Đọc hợp đồng trước khi viết mã

Trước khi bắt đầu TDD, hãy trích xuất những ví dụ có thể kiểm thử từ hợp đồng. Giả sử provider công bố endpoint tra giá:

```http
GET /v1/prices/{sku}?currency={currency}
Accept: application/json
Authorization: Bearer <access-token>
```

Response thành công:

```json
{
  "sku": "BOOK-01",
  "currency": "VND",
  "unitAmount": "125000.00"
}
```

Các trường hợp đã thống nhất:

| Kết quả provider | Ý nghĩa theo hợp đồng | Hành vi ứng dụng mong đợi |
|---|---|---|
| `200 OK` | Có giá cho SKU và currency được yêu cầu. | Trả về `Money` với đúng giá trị và mã tiền tệ. |
| `404 Not Found` | SKU không có giá trong catalog. | Trả về `Optional.empty()`. |
| `400 Bad Request` | Tham số không hợp lệ. | Chuyển thành lỗi request hoặc lỗi cấu hình đầu vào. |
| `401` / `403` | Credential không hợp lệ hoặc không đủ quyền. | Báo lỗi xác thực/cấu hình, không retry vô hạn. |
| `429 Too Many Requests` | Đã vượt giới hạn gọi. | Chuyển thành lỗi tạm thời; tôn trọng `Retry-After` nếu chính sách cho phép. |
| `5xx` | Provider gặp lỗi. | Chuyển thành lỗi dịch vụ tạm thời; retry có giới hạn nếu thao tác an toàn. |
| Timeout hoặc mất kết nối | Không nhận được kết quả đúng hạn. | Phân loại là lỗi giao tiếp; với thao tác ghi, kết quả có thể chưa rõ. |

Trong ví dụ này, `404` được định nghĩa là không có giá. Với một API khác, `404` có thể có nghĩa endpoint hoặc tài nguyên sai; adapter phải tuân theo hợp đồng thực tế, không áp dụng máy móc bảng trên.

## 4. Thiết kế API miền độc lập với giao thức

Trước tiên, xác định port mà use case cần. Ví dụ:

```java
import java.math.BigDecimal;
import java.util.Currency;
import java.util.Optional;

record Sku(String value) {}

record Money(BigDecimal amount, Currency currency) {}

interface ProductPriceCatalog {
    Optional<Money> findUnitPrice(Sku sku, Currency currency);
}
```

Port không nhắc đến HTTP, JSON, status code hay tên trường của provider. `Optional.empty()` biểu diễn trường hợp không có giá theo ngữ nghĩa ứng dụng. Những lỗi giao tiếp có thể được biểu diễn bằng các exception có ý nghĩa như `CatalogUnavailableException` hoặc `CatalogAccessDeniedException`.

Giữ DTO giao tiếp riêng:

```java
record PriceResponse(
    String sku,
    String currency,
    String unitAmount
) {}

record ProviderError(
    String code,
    String message
) {}
```

`PriceResponse` phản ánh schema provider; `Money` là kiểu miền. Hai kiểu có thể giống nhau ở ví dụ đơn giản nhưng không nên gộp chỉ vì chúng có cùng trường hôm nay. Provider có thể đổi tên `unitAmount` hoặc thêm metadata mà miền nghiệp vụ không cần biết.

## 5. Xác định cách ánh xạ dữ liệu

Adapter cần chuyển đổi dữ liệu ở cả hai chiều:

- **Request mapping:** kiểu miền thành path, query, header và body theo schema provider.
- **Response mapping:** JSON/protobuf thành kiểu miền với đơn vị và bất biến phù hợp.
- **Error mapping:** status code và error body thành lỗi mà caller có thể xử lý.
- **Metadata mapping:** request ID, correlation ID, pagination token, version hoặc thông tin rate limit nếu ứng dụng cần.

Hãy xác định các quy tắc có thể gây sai lệch:

- `unitAmount` là chuỗi thập phân hay số JSON? Có bao gồm thuế không?
- `currency` là mã ISO 4217 hay tên hiển thị?
- Timestamp có timezone và độ chính xác nào?
- Trường thiếu khác gì với trường có giá trị `null`?
- Enum provider có thể thêm giá trị mới không?
- Provider có thể trả trường bổ sung mà consumer phải bỏ qua không?

Không ép kiểu bằng cách đoán. Ví dụ, không chuyển một giá trị tiền sang `double` rồi tạo lại `BigDecimal`, vì có thể đưa sai số nhị phân vào tiền tệ. Dùng chuỗi thập phân hoặc kiểu số nguyên theo đơn vị nhỏ nhất nếu hợp đồng định nghĩa như vậy.

## 6. TDD cho client: bắt đầu từ request chính xác

Một client tốt tạo request đúng theo hợp đồng. Hãy viết test trước để xác nhận method, path, query, header và body. Có thể dùng WireMock, MockWebServer hoặc HTTP test server của framework.

Ví dụ dùng WireMock theo phong cách JUnit 5:

```java
import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static org.junit.jupiter.api.Assertions.assertEquals;

class PricingHttpAdapterTest {
    private WireMockServer server;
    private PricingHttpAdapter adapter;

    @BeforeEach
    void setUp() {
        server = new WireMockServer(options().dynamicPort());
        server.start();
        adapter = new PricingHttpAdapter(server.baseUrl(), "test-token");
    }

    @AfterEach
    void tearDown() {
        server.stop();
    }

    @Test
    void requestsPriceUsingContractPathQueryAndHeaders() {
        server.stubFor(get(urlPathEqualTo("/v1/prices/BOOK-01"))
            .withQueryParam("currency", equalTo("VND"))
            .withHeader("Accept", equalTo("application/json"))
            .withHeader("Authorization", equalTo("Bearer test-token"))
            .willReturn(okJson("""
                {
                  "sku": "BOOK-01",
                  "currency": "VND",
                  "unitAmount": "125000.00"
                }
                """)));

        Money price = adapter.findUnitPrice(
            new Sku("BOOK-01"), Currency.getInstance("VND")
        ).orElseThrow();

        assertEquals("125000.00", price.amount().toPlainString());
        server.verify(getRequestedFor(urlPathEqualTo("/v1/prices/BOOK-01"))
            .withQueryParam("currency", equalTo("VND")));
    }
}
```

Đây là ví dụ minh họa; constructor và thư viện JSON của adapter có thể khác theo dự án. Điểm quan trọng là test xác minh request quan sát được ở ranh giới HTTP, không kiểm tra private method tạo URL. Server giả lập chạy trên cổng động để tránh xung đột khi nhiều test chạy song song.

## 7. Tách cấu hình endpoint, xác thực và timeout

Không hardcode URL production hoặc token trong logic nghiệp vụ. Adapter nên nhận cấu hình qua constructor hoặc cấu hình ứng dụng:

```java
record PricingApiConfig(
    URI baseUri,
    Duration requestTimeout,
    String accessToken
) {}
```

Các cấu hình cần được quản lý theo môi trường:

- Base URI của provider.
- Credential hoặc token supplier có khả năng làm mới token.
- Timeout kết nối và timeout từng request.
- Proxy, TLS và trust store khi cần.
- Giới hạn connection pool nếu client hỗ trợ.
- User agent, correlation ID và header bắt buộc.

Không ghi access token hoặc secret vào log, exception message hay test fixture được commit. Test dùng token giả, không dùng credential production. Nếu token hết hạn, adapter có thể gọi thành phần cung cấp token; logic refresh nên có test riêng và tránh nhiều request đồng thời cùng refresh gây bão token endpoint.

Timeout cần được xác định tường minh. Timeout quá dài làm request treo và chiếm tài nguyên; quá ngắn tạo lỗi giả khi provider chậm hợp lệ. Với Java `HttpClient`, có thể cấu hình connect timeout khi tạo client và request timeout trên từng `HttpRequest`.

## 8. Chuyển status code thành lỗi miền có ý nghĩa

Không nên để mọi lỗi HTTP trở thành `RuntimeException` chung hoặc trả `null`. Caller cần phân biệt những trường hợp có cách xử lý khác nhau.

Ví dụ kiểu lỗi:

```java
final class CatalogUnavailableException extends RuntimeException {
    CatalogUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}

final class CatalogAccessDeniedException extends RuntimeException {
    CatalogAccessDeniedException(String message) {
        super(message);
    }
}

final class CatalogRequestRejectedException extends RuntimeException {
    CatalogRequestRejectedException(String message) {
        super(message);
    }
}
```

Ánh xạ lỗi nên dựa trên hợp đồng provider:

| Response | Cách adapter xử lý thường gặp |
|---|---|
| `400` | Lỗi request; giữ error code có ích nhưng không phơi dữ liệu nhạy cảm. |
| `401` | Token thiếu/hết hạn; chỉ refresh và thử lại nếu có quy trình xác thực đã định. |
| `403` | Không đủ quyền; thường là lỗi cấu hình hoặc phân quyền. |
| `404` | Chuyển theo ý nghĩa tài nguyên cụ thể trong hợp đồng. |
| `409` | Xung đột trạng thái hoặc idempotency; caller cần hiểu loại xung đột. |
| `429` | Giới hạn tốc độ; có thể đọc `Retry-After`. |
| `5xx` | Lỗi provider; retry có giới hạn nếu thao tác an toàn. |
| Timeout | Không rõ provider đã xử lý hay chưa, đặc biệt với request ghi. |

Không trả nguyên văn error body cho người dùng nếu nó có thể chứa stack trace, thông tin nội bộ hoặc dữ liệu cá nhân. Có thể ghi log có kiểm soát cùng correlation ID và trả lỗi miền đã chuẩn hóa.

## 9. TDD cho response mapping và trường hợp biên

Sau test request, viết test cho mapping response. Với ví dụ giá sản phẩm, cần kiểm tra:

- Giá trị thập phân được giữ nguyên.
- Currency code được chuyển thành `Currency` hợp lệ.
- SKU trong response khớp với tài nguyên đã yêu cầu nếu hợp đồng yêu cầu.
- Response thiếu trường bắt buộc bị từ chối rõ ràng.
- JSON không hợp lệ được chuyển thành lỗi giao tiếp có nguyên nhân.
- Trường không biết được xử lý theo chính sách tương thích, thường là bỏ qua nếu schema cho phép.

Ví dụ test cho `404`:

```java
@Test
void returnsEmptyWhenProviderReportsUnknownSku() {
    server.stubFor(get(urlPathEqualTo("/v1/prices/MISSING"))
        .withQueryParam("currency", equalTo("VND"))
        .willReturn(notFound()));

    Optional<Money> result = adapter.findUnitPrice(
        new Sku("MISSING"), Currency.getInstance("VND")
    );

    assertTrue(result.isEmpty());
}
```

Ví dụ test cho lỗi provider:

```java
@Test
void translatesServerErrorToCatalogUnavailable() {
    server.stubFor(get(urlPathEqualTo("/v1/prices/BOOK-01"))
        .willReturn(serverError()));

    assertThrows(
        CatalogUnavailableException.class,
        () -> adapter.findUnitPrice(
            new Sku("BOOK-01"), Currency.getInstance("VND")
        )
    );
}
```

Test không nên kiểm tra một lỗi `500` được chuyển thành chuỗi message chính xác nếu message đó không thuộc hợp đồng. Hãy kiểm tra loại lỗi, mã lỗi ổn định hoặc thông tin mà caller thực sự cần.

## 10. Phân biệt lỗi giao tiếp, lỗi nghiệp vụ và lỗi cấu hình

Một adapter cần giữ đúng ngữ nghĩa khi chuyển lỗi:

- **Lỗi giao tiếp:** DNS, TLS, timeout, connection reset hoặc provider không khả dụng.
- **Lỗi nghiệp vụ từ provider:** sản phẩm không đủ điều kiện, tài khoản bị khóa hoặc giao dịch bị từ chối.
- **Lỗi request:** dữ liệu gửi lên không đúng schema hoặc không thỏa ràng buộc.
- **Lỗi cấu hình/quyền:** token sai, scope thiếu hoặc endpoint không đúng môi trường.
- **Lỗi mapping/schema:** provider trả dữ liệu không tuân thủ hợp đồng mà client đang hiểu.

Các nhóm lỗi này có chính sách khác nhau. Lỗi giao tiếp tạm thời có thể retry; lỗi nghiệp vụ thường cần trả về use case để quyết định; lỗi request thường cần sửa dữ liệu; lỗi quyền cần xử lý cấu hình; lỗi schema có thể cần cảnh báo và cập nhật client.

Không retry mọi exception. Retry lỗi `400` hoặc `403` thường không giúp ích. Retry request tạo giao dịch sau timeout có thể tạo tác dụng phụ trùng nếu provider không hỗ trợ idempotency. Chính sách retry phải dựa trên loại thao tác và hợp đồng của provider.

## 11. Thiết kế retry, backoff và idempotency

Retry là một phần của hợp đồng vận hành, không chỉ là vòng lặp bắt exception. Cần xác định:

- Lỗi nào được retry?
- Tối đa bao nhiêu lần?
- Có exponential backoff và jitter không?
- Có tôn trọng `Retry-After` không?
- Tổng thời gian retry có nằm trong deadline của caller không?
- Request có idempotent không?
- Nếu timeout sau khi provider có thể đã xử lý, làm sao tra cứu kết quả?

Với thao tác đọc như `GET`, retry thường ít rủi ro hơn, nhưng vẫn cần giới hạn để tránh gây tải quá mức. Với thao tác ghi như `POST /payments`, cần idempotency key theo hợp đồng provider. Khi retry, dùng lại cùng key và cùng payload đại diện cho cùng ý định.

Ví dụ, một payment adapter có thể truyền `Idempotency-Key` header. Test cần xác nhận cùng command khi retry vẫn dùng cùng key. Không sinh UUID mới bên trong mỗi lần gọi HTTP nếu mục tiêu là nhận diện cùng giao dịch.

Backoff có thể dùng thời gian tăng dần, ví dụ 200 ms, 400 ms, 800 ms, cộng jitter. Các giá trị này chỉ là ví dụ; chọn theo SLA, rate limit và deadline. Trong unit test, inject `Sleeper` hoặc clock nếu cần kiểm soát thời gian, nhưng tránh tạo abstraction chỉ để mock `Thread.sleep` khi có thể test policy riêng bằng đầu vào xác định.

## 12. Tách retry policy khỏi logic ánh xạ

Adapter không nên có một khối `catch (Exception)` rồi retry vô điều kiện. Có thể tách quyết định retry thành một policy nhỏ:

```java
interface RetryPolicy {
    boolean shouldRetry(int attempt, int statusCode);
    Duration delayBeforeNextAttempt(int attempt);
}
```

Test policy bằng các giá trị trực tiếp:

```java
@Test
void retriesServerErrorsButNotClientErrors() {
    RetryPolicy policy = new DefaultRetryPolicy(3);

    assertTrue(policy.shouldRetry(1, 503));
    assertFalse(policy.shouldRetry(1, 400));
    assertFalse(policy.shouldRetry(3, 503));
}
```

Đây là ví dụ khi chính sách retry có đủ quy tắc để được kiểm tra độc lập. Với client đơn giản, một hàm private có thể đủ; không cần tạo interface cho mọi policy. Nếu retry cần phụ thuộc vào loại thao tác, idempotency hoặc `Retry-After`, hãy đưa những thông tin đó vào quyết định thay vì chỉ xét status code.

## 13. Contract test và consumer-driven contract

Unit test với WireMock xác nhận client gửi đúng request và xử lý response như kỳ vọng. Tuy nhiên, WireMock chỉ trả dữ liệu do test cấu hình. Nó không chứng minh provider thật vẫn tuân thủ hợp đồng.

Contract test giúp kiểm tra tương thích giữa consumer và provider. Có hai cách phổ biến:

- **Schema/OpenAPI validation:** xác nhận request và response phù hợp schema được công bố, đồng thời kiểm tra thay đổi schema có phá vỡ consumer không.
- **Consumer-driven contract:** consumer ghi lại những tương tác mà nó cần; provider chạy verification để chứng minh phiên bản triển khai đáp ứng những tương tác đó.

Ví dụ, consumer cần response `200` chứa `sku`, `currency` và `unitAmount`. Provider verification phải xác nhận response thực tế có các trường và kiểu dữ liệu tương ứng. Nếu provider đổi `unitAmount` thành `amount`, contract verification sẽ phát hiện thay đổi trước khi deploy gây lỗi runtime.

Pact là một công cụ phổ biến cho consumer-driven contract testing. Các nhóm cũng có thể dùng OpenAPI diff, schema registry hoặc công cụ nội bộ. Chọn công cụ theo giao thức và quy trình phát hành của tổ chức.

Contract test không thay thế integration test. Contract xác nhận hai phía đồng ý về giao tiếp; integration test xác nhận cấu hình, xác thực, TLS, DNS và adapter hoạt động trong môi trường thực tế.

## 14. Tương thích ngược và thay đổi schema

Provider và consumer thường được phát hành độc lập. Vì vậy, adapter cần xử lý thay đổi theo chính sách tương thích đã thống nhất.

Những thay đổi thường tương thích nếu consumer được thiết kế phù hợp:

- Provider thêm trường tùy chọn mà consumer bỏ qua.
- Provider thêm một endpoint mới mà không đổi endpoint cũ.
- Provider thêm metadata không ảnh hưởng ngữ nghĩa hiện tại.

Những thay đổi có thể phá vỡ consumer:

- Đổi tên hoặc xóa trường bắt buộc.
- Đổi kiểu dữ liệu, đơn vị hoặc ý nghĩa trường.
- Đổi status code hoặc cấu trúc lỗi mà consumer dựa vào.
- Thêm giá trị enum mới trong khi consumer từ chối mọi giá trị chưa biết.
- Đổi timezone, precision hoặc quy tắc làm tròn.
- Thay đổi pagination hoặc giới hạn mặc định.

Không phải mọi trường hợp đều có thể xử lý bằng “bỏ qua trường lạ”. Nếu enum mới ảnh hưởng quyết định nghiệp vụ, cần có giá trị `UNKNOWN` hoặc lỗi tương thích rõ ràng. Nếu trường mới làm thay đổi ý nghĩa số tiền, consumer không được âm thầm bỏ qua.

Hãy giữ DTO giao tiếp tách biệt để có thể cập nhật mapping mà không phải thay đổi toàn bộ mô hình miền. Khi cần hỗ trợ hai phiên bản provider, có thể tạo adapter theo phiên bản hoặc một lớp mapping tương thích ở ranh giới.

## 15. Pagination, rate limit và dữ liệu lớn

Một client cần tuân thủ các quy tắc phân trang thay vì giả định một response chứa toàn bộ dữ liệu. Hợp đồng có thể dùng `page`, `size`, `nextCursor` hoặc `nextPageToken`.

Test nên xác nhận:

- Request đầu tiên không gửi cursor hoặc gửi cursor theo hợp đồng.
- Response có `nextCursor` thì client tiếp tục đúng trang kế tiếp.
- Response cuối không có cursor thì dừng.
- Không lặp vô hạn nếu provider trả cursor không đổi.
- Thứ tự và tính duy nhất của kết quả được giữ theo hợp đồng.
- Rate limit `429` được xử lý đúng và không retry vượt deadline.

Với dữ liệu lớn, cân nhắc streaming hoặc xử lý từng trang thay vì tải toàn bộ vào bộ nhớ. Đặt giới hạn số trang, số bản ghi và tổng thời gian. Một client không có giới hạn có thể tạo vòng lặp vô hạn hoặc làm cạn bộ nhớ nếu provider trả dữ liệu lỗi.

## 16. Không để chi tiết HTTP rò vào miền nghiệp vụ

Tránh trả `HttpResponse`, `ResponseEntity`, `JsonNode` hoặc DTO của SDK trực tiếp cho use case. Điều đó buộc logic nghiệp vụ biết status code, header và cấu trúc JSON.

Thay vào đó, adapter chuyển thành kiểu miền:

```java
Optional<Money> price = catalog.findUnitPrice(sku, currency);

if (price.isEmpty()) {
    // Quyết định nghiệp vụ khi chưa có giá.
}
```

Use case không cần biết `404` là cách provider biểu diễn không tìm thấy. Nếu provider đổi từ HTTP sang gRPC, chỉ adapter cần thay đổi miễn là port vẫn giữ ngữ nghĩa ổn định.

Tương tự, không để tên trường JSON như `unitAmount` xuất hiện trong logic tính giá nếu đó chỉ là chi tiết provider. Chuyển nó thành `Money` ở biên giao tiếp.

## 17. Kiểm thử xác thực và secret mà không lộ thông tin

Client cần gửi đúng credential nhưng test không được dùng secret production. Có thể kiểm tra header bằng token giả:

```java
server.verify(getRequestedFor(urlPathEqualTo("/v1/prices/BOOK-01"))
    .withHeader("Authorization", equalTo("Bearer test-token")));
```

Không log header Authorization hoặc query parameter chứa token. Với OAuth2, test token refresh có thể dùng token endpoint giả lập để kiểm tra:

- Access token hợp lệ được sử dụng.
- Token hết hạn kích hoạt refresh theo chính sách.
- Nhiều request đồng thời không tạo nhiều lần refresh không cần thiết.
- Refresh thất bại được ánh xạ thành lỗi xác thực phù hợp.
- Token mới không bị ghi ra log.

Kiểm thử mTLS hoặc TLS trust có thể cần integration test riêng với certificate test. Không tắt xác minh TLS trong production chỉ để test dễ chạy.

## 18. Tổ chức test theo tầng

Một bộ test client/adapter thường gồm nhiều tầng:

| Tầng | Công cụ hoặc cách làm | Điều được xác nhận |
|---|---|---|
| Unit test cho mapping/policy | JUnit, dữ liệu trực tiếp | Quy tắc chuyển đổi, phân loại lỗi, retry policy. |
| HTTP client test | WireMock hoặc MockWebServer | Method, path, query, header, body, timeout và response mapping. |
| Contract test | OpenAPI, Pact hoặc schema registry | Consumer và provider cùng tuân thủ hợp đồng. |
| Integration test | Provider sandbox hoặc môi trường tích hợp | Credential, TLS, cấu hình endpoint và hành vi thực tế. |
| End-to-end test | Môi trường gần production | Một số luồng quan trọng xuyên nhiều hệ thống. |

Không gọi provider production trong mọi unit test. Việc đó làm test chậm, phụ thuộc mạng, quota và dữ liệu thật. Dùng mock server cho phản hồi xác định; dùng sandbox hoặc provider verification ở pipeline phù hợp.

## 19. Quy trình TDD phát triển client từ hợp đồng

Một trình tự thực hành có thể là:

1. **Đọc và xác nhận hợp đồng:** method, path, schema, lỗi, auth, timeout, retry, pagination và version.
2. **Thiết kế port miền:** mô tả khả năng ứng dụng cần bằng kiểu và tên nghiệp vụ.
3. **Viết test request Red:** xác nhận method, path, query, header và body qua mock HTTP server.
4. **Triển khai request Green:** tạo request tối thiểu đúng hợp đồng.
5. **Viết test response mapping:** success, not found, error body, trường thiếu và dữ liệu không hợp lệ.
6. **Triển khai adapter:** ánh xạ DTO giao tiếp sang kiểu miền và status sang lỗi có nghĩa.
7. **Viết test timeout/retry:** chỉ rõ lỗi nào có thể retry, số lần và idempotency behavior.
8. **Refactor:** tách cấu hình, mapping và policy khi trách nhiệm đã đủ rõ; tránh tạo lớp không cần thiết.
9. **Chạy contract verification:** xác nhận provider đáp ứng tương tác consumer yêu cầu.
10. **Chạy integration test:** xác nhận credential, TLS, endpoint và wiring trong môi trường được kiểm soát.
11. **Kiểm tra tương thích:** đánh giá thay đổi schema và phiên bản trước khi phát hành.

```mermaid
flowchart TD
    A[Hợp đồng giao tiếp] --> B[Thiết kế port miền]
    B --> C[Test request: RED]
    C --> D[Client tạo request đúng]
    D --> E[Test response và lỗi: RED]
    E --> F[Adapter ánh xạ sang miền]
    F --> G[Test timeout, retry và edge cases]
    G --> H[Refactor và chạy unit/client tests]
    H --> I[Contract verification với provider]
    I --> J[Integration test môi trường]
    J --> K[Phát hành tương thích]
```

## 20. Những lỗi thường gặp khi phát triển client/adapter

- **Viết client trước khi hiểu hợp đồng:** tự đoán trường, mã lỗi hoặc cách phân trang.
- **Để DTO provider lan vào domain:** thay đổi schema làm ảnh hưởng nhiều use case.
- **Trả `null` cho mọi trường hợp không tìm thấy hoặc lỗi:** caller không phân biệt được kết quả.
- **Gộp mọi status thành exception chung:** mất ngữ nghĩa và khó áp dụng retry đúng.
- **Retry mọi lỗi:** lặp request không an toàn hoặc gây tải thêm cho provider.
- **Tạo idempotency key mới khi retry:** provider có thể tạo giao dịch thứ hai.
- **Không đặt timeout:** request treo và chiếm thread/connection.
- **Hardcode URL hoặc credential:** khó cấu hình theo môi trường và có nguy cơ lộ secret.
- **Chỉ test bằng JSON stub do chính mình viết:** không xác nhận provider thật tuân thủ schema.
- **Chỉ kiểm tra status code:** bỏ sót sai request header, query, payload hoặc mapping.
- **Không kiểm tra trường thiếu và enum mới:** adapter có thể hỏng khi provider mở rộng schema.
- **Dùng provider production trong unit test:** test chậm, chập chờn và có thể tạo dữ liệu thật.
- **Mock mọi thành phần nội bộ:** test xác nhận cấu hình mock thay vì hành vi của client và adapter.

## 21. Checklist review client hoặc adapter

Trước khi hoàn tất, hãy kiểm tra:

- [ ] Hợp đồng giao tiếp và phiên bản được xác định rõ chưa?
- [ ] Method, path, query, header và body có đúng schema không?
- [ ] DTO giao tiếp có được tách khỏi kiểu miền khi cần không?
- [ ] Đơn vị, tiền tệ, thời gian, null và enum được ánh xạ đúng không?
- [ ] Các status và error body quan trọng có được chuyển thành kết quả/lỗi có nghĩa không?
- [ ] Timeout và giới hạn tài nguyên đã được cấu hình chưa?
- [ ] Retry chỉ áp dụng cho lỗi phù hợp và thao tác an toàn chưa?
- [ ] Request ghi có idempotency key ổn định nếu hợp đồng yêu cầu không?
- [ ] Credential và secret được quản lý ngoài mã nguồn và không bị log không?
- [ ] Pagination, rate limit và response lớn được xử lý theo hợp đồng chưa?
- [ ] Unit test kiểm tra mapping/policy và mock HTTP server kiểm tra request thực tế chưa?
- [ ] Contract/provider verification và integration test có bao phủ ranh giới cần thiết không?
- [ ] Thay đổi schema có được đánh giá tương thích ngược không?

Phát triển client hoặc adapter từ hợp đồng giúp biến một giao thức bên ngoài thành khả năng có ý nghĩa đối với ứng dụng. Hợp đồng xác định điều gì được gửi và nhận; port giữ logic nghiệp vụ độc lập; client thực hiện giao tiếp; adapter ánh xạ dữ liệu và lỗi. TDD tạo phản hồi nhanh cho từng phần, còn contract và integration test xác nhận hai hệ thống thực sự tương thích. Khi các ranh giới này rõ ràng, nhóm có thể thay đổi provider hoặc phiên bản giao thức mà không làm chi tiết bên ngoài lan khắp mã nghiệp vụ.
