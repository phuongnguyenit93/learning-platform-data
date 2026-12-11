# Ngăn kiểu của thư viện bên ngoài lan qua nhiều lớp

**Chương:** Thư viện và phiên bản  
**Phạm vi:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

Thư viện bên ngoài giúp ứng dụng làm việc nhanh hơn: SDK thanh toán cung cấp client và kiểu request/response; thư viện lưu trữ cung cấp object key và stream; framework web cung cấp request, response và kiểu phân trang; ORM cung cấp entity, proxy và transaction API. Vấn đề xuất hiện khi các kiểu này đi qua nhiều tầng và trở thành một phần của hợp đồng nội bộ.

Ví dụ, nếu use case nhận `StripePaymentIntent`, controller trả `S3Object`, hoặc domain method ném `WebClientResponseException`, nhiều lớp đã biết chi tiết của nhà cung cấp hoặc framework. Khi nâng phiên bản SDK, thay provider hay đổi framework, thay đổi có thể lan từ adapter tới application, domain, controller và test. Các lớp còn phải hiểu trạng thái, exception, enum và quy ước riêng của thư viện.

Để giảm liên kết, hãy đặt một ranh giới quanh thư viện. Module sở hữu nhu cầu định nghĩa port và kiểu dữ liệu theo ngôn ngữ của ứng dụng; adapter là nơi duy nhất biết kiểu SDK và chuyển đổi chúng. Cách làm này thường được gọi là **anti-corruption layer** khi adapter còn bảo vệ mô hình nội bộ khỏi mô hình và ngữ nghĩa của hệ thống bên ngoài.

Bài học này trình bày cách nhận diện kiểu thư viện bị rò rỉ, thiết kế hợp đồng do ứng dụng sở hữu, chuyển đổi dữ liệu và lỗi tại adapter, quản lý bất đồng bộ cùng cấu hình, nâng cấp dependency và kiểm thử để bảo vệ ranh giới. Mục tiêu là cho phép thay đổi thư viện hoặc phiên bản với phạm vi ảnh hưởng có thể kiểm soát, đồng thời tránh tạo lớp bọc không có giá trị.

## 1. Kiểu thư viện lan qua nhiều lớp như thế nào?

Giả sử ứng dụng cần thu tiền cho một đơn hàng. Một cách triển khai gắn chặt với SDK có thể như sau:

```java
@Service
public class CheckoutService {
    private final StripeClient stripeClient;

    public CheckoutService(StripeClient stripeClient) {
        this.stripeClient = stripeClient;
    }

    public PaymentIntent pay(Order order) throws StripeException {
        var params = PaymentIntentCreateParams.builder()
            .setAmount(order.totalMinorUnits())
            .setCurrency(order.currency().toLowerCase())
            .putMetadata("order_id", order.id().toString())
            .build();

        return stripeClient.paymentIntents().create(params);
    }
}
```

Controller có thể trả `PaymentIntent` trực tiếp; domain có thể lưu `PaymentIntent.Status`; các lớp khác có thể bắt `StripeException`. Khi đó:

- use case biết tên client, builder và quy ước đơn vị của SDK;
- domain phụ thuộc vào enum trạng thái của provider;
- API vô tình công bố cấu trúc response bên ngoài;
- test cần tạo hoặc mock nhiều kiểu SDK;
- thay provider hoặc phiên bản SDK buộc sửa nhiều tầng.

Đây là **dependency leakage**: chi tiết của một thư viện vượt qua ranh giới nơi nó cần thiết và trở thành phụ thuộc của những thành phần không có trách nhiệm với thư viện đó.

### 1.1. Những kiểu thường bị rò rỉ

| Loại kiểu | Ví dụ | Rủi ro khi lan ra ngoài adapter |
|---|---|---|
| Client và builder | `StripeClient`, `S3Client`, `WebClient` | Caller phải biết cách khởi tạo và gọi SDK |
| Request/response | `PaymentIntent`, `PutObjectRequest`, `JsonNode` | Hợp đồng nội bộ bị chi phối bởi schema bên ngoài |
| Exception | `SdkException`, `WebClientResponseException`, `SQLException` | Caller phải hiểu lỗi của thư viện để quyết định |
| Enum và constant | `ProviderStatus`, `S3StorageClass` | Ngữ nghĩa nghiệp vụ phụ thuộc tên và giá trị provider |
| Resource và stream | `ResponseInputStream`, `EntityManager`, `Session` | Vòng đời tài nguyên và transaction lan qua nhiều tầng |
| Framework abstraction | `Page<T>`, `MultipartFile`, `ResponseEntity<T>` | Application/domain bị gắn với framework web hoặc data |
| Annotation | `@JsonProperty`, `@Type`, `@Entity` | Mô hình nội bộ bị ràng buộc với serialization hoặc ORM |
| Async type | `Mono<T>`, `Flux<T>`, `SdkPublisher<T>` | Mô hình thực thi của một thư viện buộc mọi caller phải theo |

Không phải mọi kiểu từ bên ngoài đều cần được bọc. Một kiểu chuẩn, ổn định và đã là một phần của nền tảng ngôn ngữ như `UUID`, `Instant` hoặc `BigDecimal` thường có thể dùng trực tiếp. Cần quan tâm nhất tới kiểu mang ngữ nghĩa riêng, vòng đời riêng hoặc tốc độ thay đổi của thư viện.

## 2. Xác định ranh giới sở hữu kiểu dữ liệu

Trước khi tạo adapter, hãy xác định module nào cần hành vi và kiểu nào nên thuộc về module đó.

Ví dụ, Checkout cần một khả năng “thu tiền cho đơn hàng”. Nó không cần biết provider gọi thao tác đó là Payment Intent, Charge hay Transaction. Vì vậy, application module có thể sở hữu:

- `PaymentGateway`: port mô tả khả năng thanh toán;
- `PaymentRequest`: dữ liệu cần để yêu cầu thanh toán;
- `PaymentOutcome`: kết quả theo ngữ nghĩa ứng dụng;
- `PaymentStatus`: trạng thái mà use case hiểu;
- các lỗi công khai như `PaymentDeclined`, `PaymentTemporarilyUnavailable` hoặc `PaymentOutcomeUnknown`.

Adapter bên ngoài triển khai port bằng SDK cụ thể. Khi provider đổi tên trường, kiểu tiền hoặc status code, adapter thực hiện mapping mà use case không phải biết.

### 2.1. Hợp đồng nên diễn đạt nhu cầu, không sao chép SDK

Một interface như sau chưa chắc tạo ra ranh giới tốt:

```java
interface PaymentClient {
    PaymentIntent createPaymentIntent(PaymentIntentCreateParams params)
        throws StripeException;
}
```

Interface này chỉ đổi tên client; nó vẫn công bố toàn bộ kiểu và exception của SDK. Caller vẫn phải biết cách tạo `PaymentIntentCreateParams` và hiểu `PaymentIntent`.

Hợp đồng có ý nghĩa hơn:

```java
public interface PaymentGateway {
    PaymentOutcome charge(PaymentRequest request);
}
```

Caller chỉ biết hành vi nghiệp vụ mà nó cần. Hợp đồng không cần phản ánh toàn bộ tính năng của provider; chỉ công bố những khả năng ứng dụng thực sự sử dụng.

### 2.2. Đặt port về phía cần hành vi

Nếu application layer cần thanh toán, `PaymentGateway` nên thuộc package hoặc module application (hoặc domain nếu đó là chính sách miền). Adapter SDK phụ thuộc vào port này và triển khai nó.

Tránh đặt interface trong package `stripe`, `aws` hoặc package adapter rồi yêu cầu use case import nó. Làm như vậy vẫn khiến hướng phụ thuộc của module cấp cao hướng về chi tiết.

## 3. Ví dụ Java: cô lập payment SDK trong adapter

### 3.1. Kiểu dữ liệu do ứng dụng sở hữu

```java
import java.math.BigDecimal;
import java.util.Currency;
import java.util.UUID;

public record Money(BigDecimal amount, Currency currency) {
    public Money {
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        if (currency == null) {
            throw new IllegalArgumentException("currency is required");
        }
    }
}

public record PaymentRequest(
    UUID orderId,
    Money amount,
    String idempotencyKey
) {}

public enum PaymentStatus {
    CAPTURED,
    AUTHORIZED,
    ACTION_REQUIRED,
    PAYMENT_METHOD_REQUIRED,
    DECLINED,
    CANCELED,
    PENDING,
    UNKNOWN
}

public record PaymentOutcome(
    PaymentStatus status,
    String transactionReference
) {}
```

`Money` thể hiện số tiền đi cùng currency; `PaymentRequest` thể hiện một ý định thanh toán; `PaymentStatus` dùng ngôn ngữ của ứng dụng. Không nên dùng `double` cho tiền vì biểu diễn số thực nhị phân có thể tạo sai số. Quy tắc làm tròn và số chữ số thập phân phải dựa trên currency và chính sách ứng dụng.

### 3.2. Định nghĩa port và lỗi công khai

```java
public interface PaymentGateway {
    PaymentOutcome charge(PaymentRequest request);
}

public abstract class PaymentFailure extends RuntimeException {
    protected PaymentFailure(String message, Throwable cause) {
        super(message, cause);
    }
}

public final class PaymentDeclined extends PaymentFailure {
    public PaymentDeclined() {
        super("payment was declined", null);
    }
}

public final class PaymentTemporarilyUnavailable extends PaymentFailure {
    private final Duration retryAfter;

    public PaymentTemporarilyUnavailable(Duration retryAfter, Throwable cause) {
        super("payment provider is temporarily unavailable", cause);
        this.retryAfter = retryAfter;
    }

    public Duration retryAfter() {
        return retryAfter;
    }
}

public final class PaymentOutcomeUnknown extends PaymentFailure {
    private final String idempotencyKey;

    public PaymentOutcomeUnknown(String idempotencyKey, Throwable cause) {
        super("payment outcome is not yet known", cause);
        this.idempotencyKey = idempotencyKey;
    }

    public String idempotencyKey() {
        return idempotencyKey;
    }
}
```

Đây là các kiểu thuộc application contract. Caller có thể quyết định từ chối thanh toán, retry có giới hạn hoặc tra cứu kết quả chưa xác định mà không bắt exception của provider.

### 3.3. Adapter biết SDK và chuyển đổi ở một nơi

```java
@Component
final class StripePaymentGateway implements PaymentGateway {
    private final StripeClient client;

    StripePaymentGateway(StripeClient client) {
        this.client = client;
    }

    @Override
    public PaymentOutcome charge(PaymentRequest request) {
        var params = PaymentIntentCreateParams.builder()
            .setAmount(toMinorUnits(request.amount()))
            .setCurrency(request.amount().currency().getCurrencyCode().toLowerCase())
            .putMetadata("order_id", request.orderId().toString())
            .setConfirm(true)
            .build();

        var options = RequestOptions.builder()
            .setIdempotencyKey(request.idempotencyKey())
            .build();

        try {
            var intent = client.v1().paymentIntents().create(params, options);
            return mapOutcome(intent);
        } catch (StripeException ex) {
            throw mapFailure(ex, request.idempotencyKey());
        }
    }

    private PaymentOutcome mapOutcome(PaymentIntent intent) {
        return switch (intent.getStatus()) {
            case "succeeded" -> new PaymentOutcome(
                PaymentStatus.CAPTURED, intent.getId());
            case "requires_capture" -> new PaymentOutcome(
                PaymentStatus.AUTHORIZED, intent.getId());
            case "requires_action" -> new PaymentOutcome(
                PaymentStatus.ACTION_REQUIRED, intent.getId());
            case "processing" -> new PaymentOutcome(
                PaymentStatus.PENDING, intent.getId());
            case "requires_payment_method" -> new PaymentOutcome(
                PaymentStatus.PAYMENT_METHOD_REQUIRED, intent.getId());
            case "canceled" -> new PaymentOutcome(
                PaymentStatus.CANCELED, intent.getId());
            default -> new PaymentOutcome(PaymentStatus.UNKNOWN, intent.getId());
        };
    }

    private PaymentFailure mapFailure(StripeException ex, String key) {
        if (isDefinitiveDecline(ex)) {
            return new PaymentDeclined();
        }
        if (mayHaveReachedProvider(ex)) {
            return new PaymentOutcomeUnknown(key, ex);
        }
        return new PaymentTemporarilyUnavailable(null, ex);
    }
}
```

Đoạn mã là minh họa cấu trúc adapter; tên API và kiểu exception cụ thể cần đối chiếu phiên bản SDK đang dùng. Các hàm `toMinorUnits`, `isDefinitiveDecline` và `mayHaveReachedProvider` phải được triển khai theo hợp đồng của currency và provider, không được suy đoán chỉ từ tên exception.

Một số điểm quan trọng trong mapping:

- `succeeded` được ánh xạ sang `CAPTURED` theo semantics của ứng dụng;
- `requires_capture` được giữ riêng là `AUTHORIZED`, không gộp thành đã thu tiền;
- `requires_action`, `requires_payment_method` và `canceled` giữ các ý nghĩa riêng, không bị gộp thành một lần từ chối;
- trạng thái đang xử lý không bị xem là từ chối;
- trạng thái SDK mới hoặc chưa biết không được âm thầm coi là thành công;
- lỗi timeout sau khi request có thể đã được provider tiếp nhận được biểu diễn là `PaymentOutcomeUnknown`;
- idempotency key được truyền xuyên qua adapter để retry cùng một ý định không tạo giao dịch mới.

Nếu nghiệp vụ cần phân biệt thêm các trạng thái như xác thực bổ sung, hoàn tiền hoặc chargeback, hãy mở rộng hợp đồng theo nhu cầu thực tế. Không cần đưa toàn bộ state machine của provider vào application model.

### 3.4. Use case chỉ phụ thuộc vào port

```java
@Service
public class CheckoutService {
    private final PaymentGateway payments;

    public CheckoutService(PaymentGateway payments) {
        this.payments = payments;
    }

    public CheckoutResult checkout(Order order) {
        var request = new PaymentRequest(
            order.id(),
            order.total(),
            order.paymentAttemptKey()
        );

        try {
            var outcome = payments.charge(request);
            return switch (outcome.status()) {
                case CAPTURED -> CheckoutResult.paid(outcome.transactionReference());
                case AUTHORIZED -> CheckoutResult.paymentAuthorized(
                    outcome.transactionReference());
                case ACTION_REQUIRED -> CheckoutResult.customerActionRequired(
                    outcome.transactionReference());
                case PAYMENT_METHOD_REQUIRED -> CheckoutResult.paymentMethodRequired();
                case PENDING -> CheckoutResult.paymentPending();
                case UNKNOWN -> CheckoutResult.paymentPendingForReconciliation(
                    request.idempotencyKey());
                case DECLINED -> CheckoutResult.paymentDeclined();
                case CANCELED -> CheckoutResult.paymentCanceled();
            };
        } catch (PaymentOutcomeUnknown ex) {
            return CheckoutResult.paymentPendingForReconciliation(
                ex.idempotencyKey());
        } catch (PaymentTemporarilyUnavailable ex) {
            return CheckoutResult.temporarilyUnavailable();
        }
    }
}
```

Checkout không import Stripe SDK, không biết builder và không phụ thuộc tên trạng thái của provider. Nếu thay Stripe bằng một provider khác, use case chỉ cần biết implementation mới vẫn đáp ứng `PaymentGateway`.

Trong hệ thống thật, không nên bắt `PaymentOutcomeUnknown` rồi đánh dấu thất bại. Cần giữ trạng thái pending, tra cứu theo idempotency key hoặc đưa vào quy trình đối soát. Ví dụ trên rút gọn phần đó thành `paymentPending()` để nhấn mạnh khác biệt giữa kết quả chưa xác định và từ chối.

`order.paymentAttemptKey()` đại diện cho key được tạo khi bắt đầu một lần thử thanh toán. Key phải được giữ nguyên qua các lần retry của cùng ý định, nhưng một lần thử mới sau khi người dùng thay phương thức hoặc chủ động thử lại có thể cần key mới theo chính sách provider. Không nên dùng một key mới chỉ vì request trước timeout.

## 4. Các kiểu thư viện khác cũng cần được cô lập

Nguyên tắc tương tự áp dụng cho nhiều nhóm dependency.

### 4.1. Object storage SDK

Nếu application port trả `S3Object` hoặc `ResponseInputStream<GetObjectResponse>`, domain/use case sẽ biết AWS SDK và cách quản lý stream của nó. Thay vì vậy, có thể định nghĩa:

```java
public record ObjectKey(String value) {}

public record StoredObject(
    ObjectKey key,
    String mediaType,
    long sizeBytes
) {}

public interface DocumentStorage {
    StoredObject store(DocumentContent content);
    DocumentContent load(ObjectKey key);
}
```

`S3DocumentStorageAdapter` sử dụng `S3Client`, `PutObjectRequest`, `GetObjectRequest` và response stream bên trong adapter. Nó chuyển lỗi S3 sang lỗi storage thuộc ứng dụng, quản lý việc đóng stream và không buộc domain biết bucket, region hoặc SDK model.

Nếu tài liệu lớn và cần streaming, hợp đồng nội bộ có thể công bố một abstraction stream do ứng dụng sở hữu hoặc một callback có vòng đời rõ. Không nên trả trực tiếp `ResponseInputStream` của SDK qua nhiều tầng.

### 4.2. HTTP client và serialization

Không để `WebClientResponseException`, `ClientResponse`, `JsonNode` hoặc `ObjectMapper` xuất hiện trong domain/application contract nếu không cần thiết. HTTP adapter nhận response, parse và xác thực payload, sau đó chuyển thành kiểu nội bộ.

Nếu application layer cần gọi bất đồng bộ, hãy chọn một hợp đồng async có chủ đích. Có thể dùng `CompletionStage<T>` nếu đây là abstraction được ứng dụng chấp nhận, hoặc một port riêng mô tả callback/stream. Đừng để `Mono<T>` và `Flux<T>` lan ra toàn bộ module chỉ vì adapter dùng WebFlux. Cũng không được gọi `.block()` tùy tiện để ép reactive thành đồng bộ; điều đó thay đổi semantics về thread và backpressure.

### 4.3. Framework web và phân trang

`MultipartFile`, `HttpServletRequest`, `ResponseEntity`, `Page<T>` và `Pageable` là kiểu thuộc Spring. Controller có thể dùng chúng ở web boundary, nhưng application contract nên dùng kiểu riêng như `UploadContent`, `PageRequest` và `PageSlice<T>` nếu cần tồn tại độc lập với Spring.

Ví dụ:

```java
public record ProductPageRequest(int page, int size, String sortBy) {}

public record PageSlice<T>(
    List<T> items,
    int page,
    int size,
    long totalItems
) {}
```

Controller chuyển `Pageable` thành `ProductPageRequest`; persistence adapter hoặc query service chuyển kết quả Spring Data thành `PageSlice`. Không cần bắt mọi API phải có kiểu phân trang riêng nếu module không cần tính độc lập, nhưng không nên để `Page<Entity>` của Spring Data trở thành hợp đồng domain.

### 4.4. ORM và transaction

`EntityManager`, Hibernate `Session`, proxy và ORM-specific collection nên ở persistence adapter. Application layer có thể định nghĩa port repository và transaction boundary phù hợp. Domain không nên yêu cầu caller mở Hibernate session hoặc gọi `flush()` để quy tắc nghiệp vụ hoạt động.

Trong một ứng dụng CRUD đơn giản, dùng JPA entity làm domain model có thể là lựa chọn có chủ đích. Nhưng nếu đã chọn cách đó, hãy hiểu rằng domain đang phụ thuộc ORM; tối thiểu vẫn giữ API DTO riêng và không để kiểu Hibernate proxy hoặc Spring Data repository lan qua các module khác.

## 5. Cô lập exception, enum, annotation và cấu hình

Rò rỉ thư viện không chỉ nằm ở tham số và kiểu trả về. Các chi tiết sau cũng có thể tạo phụ thuộc ẩn.

### 5.1. Exception

Adapter nên bắt exception của thư viện và chuyển thành nhóm lỗi theo ngữ nghĩa ứng dụng. Caller cần biết lỗi là từ chối nghiệp vụ, tạm thời không sẵn sàng, lỗi cấu hình hay kết quả chưa xác định; caller thường không cần biết class exception của SDK.

Không bắt tất cả lỗi rồi chuyển thành một exception tổng quát nếu điều đó làm mất khả năng quyết định. Cũng không nên chuyển lỗi tạm thời thành lỗi nghiệp vụ hoặc coi timeout là thất bại chắc chắn.

### 5.2. Enum và constant

Tránh lưu enum của provider trực tiếp vào domain entity hoặc database nếu ý nghĩa của nó thuộc bên ngoài. Adapter ánh xạ sang enum ứng dụng. Khi provider thêm trạng thái mới, adapter có thể xử lý theo chính sách `UNKNOWN`, từ chối response hoặc phát cảnh báo thay vì để enum lạ lan ra caller.

### 5.3. Annotation

Annotation cũng là dependency ở compile time. Nếu domain class mang `@JsonProperty`, `@Entity`, `@JsonDeserialize` hoặc annotation của SDK, domain đã biết framework. Có thể chấp nhận với ứng dụng đơn giản, nhưng nếu muốn độc lập, hãy đặt annotation trên DTO/JPA model/adapter tương ứng.

### 5.4. Cấu hình và builder

Không để application service tự tạo `StripeClient`, `S3Client` hoặc đọc `StripeOptions` ở nhiều nơi. Cấu hình provider-specific nên nằm trong configuration module hoặc composition root. Các adapter nhận client đã được khởi tạo và được DI cung cấp.

Application contract có thể nhận các chính sách trung lập như timeout nghiệp vụ hoặc giới hạn kích thước nếu caller thực sự cần kiểm soát. Không nên công bố nguyên một object cấu hình của SDK.

## 6. Tổ chức package để ranh giới dễ nhận biết

Một cấu trúc package có thể như sau:

```text
com.example.checkout
  domain/
    Order.java
    Money.java
  application/
    CheckoutService.java
    PaymentGateway.java
    PaymentRequest.java
    PaymentOutcome.java
    PaymentFailure.java
  adapter/
    payment/
      stripe/
        StripePaymentGateway.java
        StripePaymentConfiguration.java
    persistence/
      JpaOrderRepository.java
  web/
    CheckoutController.java
    CheckoutRequest.java
    CheckoutResponse.java
```

Đây chỉ là một cách tổ chức; dự án có thể dùng module hoặc package khác. Điều quan trọng là hướng phụ thuộc:

- domain không import SDK, Spring Web hoặc persistence framework;
- application định nghĩa port và kiểu use case-owned;
- adapter phụ thuộc vào application contract và thư viện cụ thể;
- web adapter chuyển HTTP DTO thành command và result thành response;
- composition root cấu hình và nối implementation bằng DI.

Không nên dựa vào tên folder để đảm bảo kiến trúc. Có thể dùng module boundary hoặc architecture test để kiểm tra import thực tế.

## 7. Quản lý phiên bản thư viện và giảm phạm vi nâng cấp

Khi kiểu thư viện chỉ xuất hiện trong adapter, nâng phiên bản thường tập trung vào một vùng code. Tuy nhiên, cô lập kiểu không tự động bảo đảm mọi nâng cấp đều tương thích. SDK có thể đổi semantics, retry mặc định, timeout, serialization hoặc hành vi xác thực.

### 7.1. Pin và quản lý phiên bản có chủ đích

Với Gradle, có thể khai báo phiên bản tập trung:

```kotlin
dependencies {
    implementation("com.stripe:stripe-java:PINNED_VERSION")
}
```

`PINNED_VERSION` là placeholder cần thay bằng phiên bản đã được dự án đánh giá; không dùng chuỗi này như phiên bản thật. Dự án có thể quản lý version catalog, platform/BOM hoặc dependency constraints để các module dùng cùng phiên bản có kiểm soát.

Tránh để mỗi module tự chọn một version của cùng SDK. Xung đột transitive dependency có thể gây lỗi runtime dù source code compile được.

### 7.2. Quy trình nâng cấp

Khi nâng SDK:

1. Đọc release notes và migration guide để tìm thay đổi API, exception, status và default behavior.
2. Cập nhật dependency tại nơi quản lý version tập trung.
3. Sửa adapter và configuration để phù hợp API mới.
4. Chạy adapter unit/contract tests và integration tests với sandbox hoặc môi trường test.
5. Kiểm tra timeout, retry, idempotency, serialization và resource lifecycle.
6. Chạy các test application/domain để xác nhận hợp đồng nội bộ không đổi ngoài dự kiến.
7. Theo dõi metric và lỗi sau khi triển khai theo lộ trình phù hợp.

Nếu adapter cần đổi contract nội bộ vì provider mới không thể đáp ứng semantics cũ, đó là thay đổi thiết kế cần được đánh giá với consumer. Không nên âm thầm đổi ý nghĩa chỉ để tương thích SDK.

### 7.3. Không tạo abstraction cho mọi dependency

Không phải mọi thư viện đều cần adapter. Một dependency ổn định, nhỏ và được chấp nhận như nền tảng chung có thể dùng trực tiếp nếu nó không làm lộ semantics không phù hợp. Hãy ưu tiên cô lập thư viện khi:

- SDK có tốc độ thay đổi nhanh hoặc có nguy cơ thay nhà cung cấp;
- kiểu của thư viện mang nhiều semantics riêng;
- nhiều tầng đang import cùng một SDK;
- lỗi và trạng thái của provider ảnh hưởng quyết định nghiệp vụ;
- thư viện quản lý resource, thread, stream hoặc lifecycle phức tạp;
- cần thay implementation trong test hoặc môi trường khác.

Nếu một wrapper chỉ chuyển tiếp từng method và trả nguyên kiểu SDK, nó không tạo ranh giới hữu ích. Abstraction cần thể hiện khả năng mà ứng dụng cần và che giấu những chi tiết mà caller không nên biết.

## 8. Kiểm thử để ngăn dependency leakage

Kiểm thử cần xác nhận cả hành vi lẫn hướng phụ thuộc.

### 8.1. Unit test use case bằng fake port

Use case test chỉ cần fake `PaymentGateway`:

```java
final class FakePaymentGateway implements PaymentGateway {
    private PaymentOutcome nextOutcome;
    private PaymentFailure nextFailure;
    private PaymentRequest lastRequest;

    @Override
    public PaymentOutcome charge(PaymentRequest request) {
        lastRequest = request;
        if (nextFailure != null) {
            throw nextFailure;
        }
        return nextOutcome;
    }
}
```

Test có thể xác nhận Checkout gửi đúng amount, currency và idempotency key; xử lý `DECLINED`, `PENDING` và `UNKNOWN` theo quy tắc. Nó không cần tạo `StripeClient`, mock `PaymentIntent` hoặc khởi tạo Spring context.

### 8.2. Adapter mapping test

Test adapter xác nhận:

- `Money` được đổi sang đơn vị nhỏ nhất đúng theo currency;
- metadata và idempotency key được truyền đúng;
- status của SDK được ánh xạ sang `PaymentStatus` phù hợp;
- exception provider được chuyển sang lỗi công khai đúng;
- timeout không xác định không bị biến thành decline;
- trạng thái SDK mới được xử lý an toàn;
- response thiếu trường bắt buộc trở thành lỗi hợp đồng.

Các test này có thể dùng fake SDK client hoặc HTTP stub. Một số integration test với sandbox kiểm tra request/response thật và cấu hình thực tế.

### 8.3. Architecture test

Có thể dùng ArchUnit để ngăn SDK lan khỏi package adapter:

```java
@AnalyzeClasses(packages = "com.example.checkout")
class DependencyBoundaryTest {
    @ArchTest
    static final ArchRule domain_must_not_depend_on_stripe =
        noClasses().that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage("com.stripe..", "software.amazon.awssdk..", "org.springframework..");

    @ArchTest
    static final ArchRule application_must_not_depend_on_provider_sdk =
        noClasses().that().resideInAPackage("..application..")
            .should().dependOnClassesThat()
            .resideInAnyPackage("com.stripe..", "software.amazon.awssdk..");
}
```

Đây là ví dụ ArchUnit; cần bổ sung import static, dependency test và điều chỉnh package theo dự án. Có thể thêm quy tắc cho API DTO, Spring Data và các SDK khác. Nếu dự án cố ý cho phép một dependency ở application layer, ghi ngoại lệ cụ thể với lý do và phạm vi.

### 8.4. Kiểm tra dependency graph của build

Ngoài source import, kiểm tra dependency tree để biết SDK có bị kéo vào module không cần nó qua transitive dependency hay không. Module domain thuần Java nên tránh phụ thuộc runtime vào SDK chỉ vì một module adapter dùng chung artifact.

## 9. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Tạo interface nhưng method vẫn nhận/trả kiểu SDK | Dependency leakage vẫn tồn tại | Dùng kiểu và ngữ nghĩa do ứng dụng sở hữu |
| Wrapper sao chép từng method của SDK | Thêm lớp điều hướng nhưng không giảm coupling | Chỉ công bố khả năng ứng dụng thực sự cần |
| Domain dùng enum trạng thái provider | Nâng SDK có thể buộc sửa domain | Map sang enum nội bộ tại adapter |
| Ném nguyên exception SDK qua nhiều tầng | Caller phụ thuộc thư viện và mất ổn định | Map sang error contract |
| Dùng DTO provider làm response API | API bị gắn với schema bên ngoài | Tạo response DTO công khai |
| Đưa builder và client vào use case | Application biết cách cấu hình SDK | Khởi tạo tại composition root và inject port |
| Nuốt trạng thái provider không biết | Có thể báo thành công sai | Dùng `UNKNOWN`, lỗi contract hoặc chính sách an toàn |
| Chỉ test fake, không test adapter thật | Bỏ sót mapping và khác biệt provider | Bổ sung contract/integration test |
| Tách mọi kiểu dù không có ranh giới biến động | Tăng boilerplate và chi phí bảo trì | Cân nhắc giá trị của từng abstraction |

## 10. Quy trình cô lập một thư viện đang lan qua codebase

Khi phát hiện nhiều tầng import cùng SDK, có thể thực hiện theo các bước:

1. **Tìm tất cả điểm sử dụng.** Liệt kê client, DTO, exception, enum, annotation và resource type của thư viện.
2. **Xác định hành vi ứng dụng cần.** Viết bằng ngôn ngữ nghiệp vụ thay vì tên method của SDK.
3. **Định nghĩa port và kiểu nội bộ.** Chỉ đưa vào hợp đồng các tham số, kết quả, trạng thái và lỗi caller thực sự cần.
4. **Tạo adapter tại biên.** Chuyển request/response, exception, enum, config và lifecycle ở một nơi.
5. **Nối bằng DI.** Để composition root tạo client và inject implementation.
6. **Di chuyển caller theo từng nhóm.** Chuyển use case và controller sang port; xóa import SDK khỏi các tầng không còn cần nó.
7. **Viết test bảo vệ.** Fake port cho use case, contract test cho adapter và architecture test cho import boundary.
8. **Quản lý version.** Pin dependency, đọc migration guide và kiểm tra transitive dependencies.
9. **Đánh giá phần abstraction còn lại.** Loại bỏ wrapper không che giấu chi tiết hoặc không có consumer thực sự.

Trong review, hãy hỏi: *Nếu thay thư viện này vào ngày mai, những file nào ngoài adapter phải sửa?* Nếu câu trả lời gồm domain, use case hoặc nhiều controller, hãy xác định kiểu hoặc semantics nào đang rò qua ranh giới.

## 11. Kết luận

Kiểu của thư viện bên ngoài lan qua nhiều lớp sẽ khiến ứng dụng phụ thuộc vào API, exception, enum, resource lifecycle và quy ước của nhà cung cấp. Việc nâng cấp hoặc thay thư viện khi đó tạo tác động dây chuyền tới các thành phần không sở hữu dependency.

Hãy để module cần hành vi định nghĩa port và kiểu dữ liệu theo ngữ nghĩa của ứng dụng. Adapter sử dụng SDK cụ thể, chuyển đổi dữ liệu và lỗi, quản lý cấu hình cùng tài nguyên; composition root nối implementation bằng DI. Kết hợp contract test, integration test và architecture rules để ngăn kiểu thư viện rò rỉ trở lại. Chỉ tạo abstraction khi nó bảo vệ một ranh giới có ý nghĩa; một hợp đồng nhỏ và ổn định giúp các lớp còn lại tiến hóa mà không phải theo từng thay đổi của SDK.
