# Phân biệt trạng thái riêng của backend với trạng thái nghiệp vụ của abstraction

Trong Bridge, abstraction giữ một tham chiếu đến implementor và ủy quyền các thao tác thực thi cho nó. Hai phía có thể có trạng thái riêng, nhưng chúng phục vụ những mục đích khác nhau. **Trạng thái nghiệp vụ** mô tả đối tượng trong miền bài toán đang ở đâu và được phép làm gì; **trạng thái backend** mô tả thành phần triển khai đang vận hành ra sao để thực hiện yêu cầu.

Phân biệt hai loại trạng thái giúp tránh việc lớp abstraction phụ thuộc vào chi tiết hạ tầng, đồng thời tránh việc một backend dùng chung lưu nhầm dữ liệu riêng của từng đối tượng nghiệp vụ. Bài này dùng ví dụ đăng ký dịch vụ và bộ xử lý thanh toán để chỉ ra trạng thái nào thuộc mỗi phía, cách truyền dữ liệu qua lời gọi Bridge và cách xử lý kết quả mà không trộn hai trách nhiệm.

## 1. Hai loại trạng thái trả lời hai câu hỏi khác nhau

Hãy xem một hệ thống quản lý đăng ký dịch vụ. Mỗi đăng ký có thể được gia hạn bằng thẻ hoặc chuyển khoản ngân hàng.

| Phía | Câu hỏi cần trả lời | Ví dụ trạng thái |
|---|---|---|
| Abstraction (`Subscription`) | Đăng ký này đang ở trạng thái nghiệp vụ nào? | Mã đăng ký, gói dịch vụ, số tiền đến hạn, trạng thái `ACTIVE`/`PAST_DUE`/`CANCELLED`, lần thanh toán thành công gần nhất |
| Implementor (`PaymentProcessor`) | Bộ xử lý thanh toán đang vận hành thế nào? | Endpoint nhà cung cấp, client/connection pool, trạng thái kết nối, số lỗi truyền tải liên tiếp, bộ ngắt mạch (circuit breaker), token phiên kỹ thuật |

Trạng thái nghiệp vụ phải có ý nghĩa với quy tắc của sản phẩm. Ví dụ, một đăng ký bị hủy không được gia hạn; một đăng ký quá hạn có thể bị giới hạn quyền sử dụng. Các quy tắc này vẫn đúng dù hệ thống đổi từ xử lý thẻ sang chuyển khoản.

Trạng thái backend phục vụ việc thực hiện thao tác. Ví dụ, một kết nối đang mất, token truy cập cần làm mới hoặc bộ ngắt mạch đang mở có thể khiến một yêu cầu thanh toán tạm thời không thực hiện được. Những trạng thái này có ý nghĩa với bộ xử lý và vận hành hệ thống, nhưng không tự động có nghĩa là đăng ký đã bị hủy hoặc khách hàng đã không thanh toán.

## 2. Nhìn hai phía trong sơ đồ Bridge

Sơ đồ sau cho thấy abstraction và implementor có thể sở hữu những dữ liệu khác nhau:

```mermaid
classDiagram
    class Subscription {
        <<Abstraction>>
        -String subscriptionId
        -SubscriptionStatus status
        -long renewalAmount
        -String lastPaymentReference
        -PaymentProcessor processor
        +renew(billingPeriod)
        +cancel()
    }
    class MonthlySubscription {
        <<Refined Abstraction>>
    }
    class AnnualSubscription {
        <<Refined Abstraction>>
    }
    class PaymentProcessor {
        <<Implementor>>
        +charge(request) PaymentResult
    }
    class CardPaymentProcessor {
        <<Concrete Implementor>>
        -String endpoint
        -int consecutiveTransportFailures
    }
    class BankTransferProcessor {
        <<Concrete Implementor>>
        -boolean connectionReady
    }
    Subscription <|-- MonthlySubscription
    Subscription <|-- AnnualSubscription
    PaymentProcessor <|.. CardPaymentProcessor
    PaymentProcessor <|.. BankTransferProcessor
    Subscription --> PaymentProcessor : delegates payment
```

`Subscription` giữ trạng thái của một đăng ký cụ thể. `MonthlySubscription` và `AnnualSubscription` tinh chỉnh abstraction theo chu kỳ và mức phí. `PaymentProcessor` là hợp đồng thực thi; các concrete implementor giữ cấu hình và trạng thái vận hành riêng của từng backend.

Nếu một backend được chia sẻ bởi nhiều đăng ký, trạng thái kỹ thuật như connection pool hoặc circuit breaker có thể được chia sẻ có chủ đích. Ngược lại, `subscriptionId`, trạng thái đăng ký và số tiền đến hạn không nên nằm trong một bộ xử lý dùng chung. Chúng thuộc về từng đăng ký và phải được quản lý theo đúng vòng đời nghiệp vụ.

## 3. Quy tắc đặt trạng thái đúng chỗ

Có thể dùng các nguyên tắc sau để quyết định một trường dữ liệu nên thuộc abstraction hay implementor:

- **Gắn với danh tính và vòng đời nghiệp vụ:** đặt ở abstraction hoặc đối tượng miền nghiệp vụ mà abstraction đại diện. Ví dụ: mã đăng ký, gói, ngày gia hạn, trạng thái hủy.
- **Gắn với cách gọi dịch vụ hoặc tài nguyên kỹ thuật:** đặt ở implementor hoặc thành phần hạ tầng mà implementor sử dụng. Ví dụ: endpoint, client HTTP, connection pool, token phiên, bộ đếm lỗi truyền tải.
- **Chỉ tồn tại trong một lần thực hiện:** truyền qua tham số hoặc một request object bất biến. Ví dụ: mã đăng ký, số tiền của kỳ hiện tại và idempotency key của lần gia hạn.
- **Là kết quả của một lần thực hiện:** trả về qua result object. Abstraction diễn giải kết quả theo quy tắc nghiệp vụ của nó.

Đừng đặt mọi dữ liệu xuất hiện trong quá trình thanh toán vào backend chỉ vì backend nhìn thấy chúng. Một `PaymentRequest` có thể chứa `subscriptionId` và số tiền để backend gửi yêu cầu tới nhà cung cấp; điều đó không biến chúng thành trạng thái sở hữu của backend. Chúng là dữ liệu đầu vào của một thao tác. Backend chỉ cần sử dụng chúng trong lần gọi và không nên giữ lại làm trạng thái hiện hành của một đăng ký.

Tương tự, một kết quả `TEMPORARY_FAILURE` không đồng nghĩa trạng thái nghiệp vụ phải chuyển thành `PAST_DUE`. Lỗi mạng hoặc circuit breaker đang mở chỉ cho biết chưa thể xác định kết quả thanh toán trong lần gọi này. Chính sách nghiệp vụ có thể giữ nguyên trạng thái đăng ký và lên lịch thử lại. Nếu nhà cung cấp xác nhận giao dịch bị từ chối, abstraction mới quyết định có chuyển đăng ký sang `PAST_DUE` hay áp dụng một quy tắc khác.

## 4. Ví dụ Java: backend giữ trạng thái kỹ thuật, đăng ký giữ trạng thái nghiệp vụ

Ví dụ sau đặt các kiểu trong một tệp `BridgeStateDemo.java` để dễ đọc và có thể biên dịch như một chương trình độc lập. Phần gọi nhà cung cấp được mô phỏng bằng kết quả mẫu; trong ứng dụng thật, đó là vị trí gọi SDK hoặc HTTP client.

```java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicInteger;

enum SubscriptionStatus {
    ACTIVE,
    PAST_DUE,
    CANCELLED
}

enum PaymentOutcome {
    APPROVED,
    DECLINED,
    TEMPORARY_FAILURE
}

final class PaymentRequest {
    private final String subscriptionId;
    private final long amountInMinorUnits;
    private final String idempotencyKey;

    PaymentRequest(String subscriptionId, long amountInMinorUnits,
                   String idempotencyKey) {
        this.subscriptionId = Objects.requireNonNull(subscriptionId);
        this.amountInMinorUnits = amountInMinorUnits;
        this.idempotencyKey = Objects.requireNonNull(idempotencyKey);
    }

    String getSubscriptionId() {
        return subscriptionId;
    }

    long getAmountInMinorUnits() {
        return amountInMinorUnits;
    }

    String getIdempotencyKey() {
        return idempotencyKey;
    }
}

final class PaymentResult {
    private final PaymentOutcome outcome;
    private final String providerReference;

    private PaymentResult(PaymentOutcome outcome, String providerReference) {
        this.outcome = Objects.requireNonNull(outcome);
        this.providerReference = providerReference;
    }

    static PaymentResult approved(String reference) {
        return new PaymentResult(PaymentOutcome.APPROVED, reference);
    }

    static PaymentResult declined(String reference) {
        return new PaymentResult(PaymentOutcome.DECLINED, reference);
    }

    static PaymentResult temporaryFailure() {
        return new PaymentResult(PaymentOutcome.TEMPORARY_FAILURE, null);
    }

    PaymentOutcome getOutcome() {
        return outcome;
    }

    String getProviderReference() {
        return providerReference;
    }
}

// Implementor: chỉ định nghĩa thao tác xử lý thanh toán.
interface PaymentProcessor {
    PaymentResult charge(PaymentRequest request);
}

// Concrete Implementor: giữ cấu hình và trạng thái vận hành của backend thẻ.
final class CardPaymentProcessor implements PaymentProcessor {
    private final String endpoint;
    private final AtomicInteger consecutiveTransportFailures = new AtomicInteger();

    CardPaymentProcessor(String endpoint) {
        this.endpoint = Objects.requireNonNull(endpoint);
    }

    @Override
    public PaymentResult charge(PaymentRequest request) {
        if (consecutiveTransportFailures.get() >= 3) {
            // Circuit breaker đang mở: chưa gửi yêu cầu tới nhà cung cấp.
            return PaymentResult.temporaryFailure();
        }

        try {
            PaymentResult result = callCardProvider(request);
            if (result.getOutcome() == PaymentOutcome.TEMPORARY_FAILURE) {
                consecutiveTransportFailures.incrementAndGet();
            } else {
                consecutiveTransportFailures.set(0);
            }
            return result;
        } catch (RuntimeException exception) {
            consecutiveTransportFailures.incrementAndGet();
            return PaymentResult.temporaryFailure();
        }
    }

    private PaymentResult callCardProvider(PaymentRequest request) {
        // Trong hệ thống thật, dùng endpoint để cấu hình SDK/HTTP client.
        // Kết quả mẫu chỉ minh họa luồng xử lý sau khi nhà cung cấp phản hồi.
        Objects.requireNonNull(endpoint);
        return PaymentResult.approved("card-" + request.getIdempotencyKey());
    }
}

// Concrete Implementor thứ hai: trạng thái kết nối thuộc backend chuyển khoản.
final class BankTransferProcessor implements PaymentProcessor {
    private final String endpoint;
    private volatile boolean connectionReady = true;

    BankTransferProcessor(String endpoint) {
        this.endpoint = Objects.requireNonNull(endpoint);
    }

    void updateConnectionHealth(boolean ready) {
        connectionReady = ready;
    }

    @Override
    public PaymentResult charge(PaymentRequest request) {
        if (!connectionReady) {
            return PaymentResult.temporaryFailure();
        }

        // Trong hệ thống thật, endpoint được dùng để gọi API ngân hàng.
        Objects.requireNonNull(endpoint);
        return PaymentResult.approved("bank-" + request.getIdempotencyKey());
    }
}

// Abstraction: trạng thái của một đăng ký và quy tắc nghiệp vụ gia hạn.
abstract class Subscription {
    private final String subscriptionId;
    private final long renewalAmount;
    private final PaymentProcessor processor;

    private SubscriptionStatus status = SubscriptionStatus.ACTIVE;
    private String lastPaymentReference;

    protected Subscription(String subscriptionId, long renewalAmount,
                           PaymentProcessor processor) {
        this.subscriptionId = Objects.requireNonNull(subscriptionId);
        if (renewalAmount <= 0) {
            throw new IllegalArgumentException("renewalAmount must be positive");
        }
        this.renewalAmount = renewalAmount;
        this.processor = Objects.requireNonNull(processor);
    }

    public final PaymentOutcome renew(String billingPeriod) {
        if (status == SubscriptionStatus.CANCELLED) {
            throw new IllegalStateException("A cancelled subscription cannot renew");
        }

        String idempotencyKey = subscriptionId + ":" + billingPeriod;
        PaymentRequest request = new PaymentRequest(
                subscriptionId, renewalAmount, idempotencyKey);
        PaymentResult result = processor.charge(request);

        switch (result.getOutcome()) {
            case APPROVED:
                status = SubscriptionStatus.ACTIVE;
                lastPaymentReference = result.getProviderReference();
                break;
            case DECLINED:
                status = SubscriptionStatus.PAST_DUE;
                break;
            case TEMPORARY_FAILURE:
                // Chưa có kết luận nghiệp vụ; giữ nguyên status để xử lý lại sau.
                break;
            default:
                throw new IllegalStateException("Unsupported payment outcome");
        }

        return result.getOutcome();
    }

    public final void cancel() {
        status = SubscriptionStatus.CANCELLED;
    }

    public final SubscriptionStatus getStatus() {
        return status;
    }

    public final String getLastPaymentReference() {
        return lastPaymentReference;
    }
}

// Refined Abstraction: quy định số tiền cho chu kỳ tháng.
final class MonthlySubscription extends Subscription {
    MonthlySubscription(String id, PaymentProcessor processor) {
        super(id, 120_000L, processor);
    }
}

// Refined Abstraction: quy định số tiền cho chu kỳ năm.
final class AnnualSubscription extends Subscription {
    AnnualSubscription(String id, PaymentProcessor processor) {
        super(id, 1_200_000L, processor);
    }
}

public class BridgeStateDemo {
    public static void main(String[] args) {
        PaymentProcessor cardProcessor =
                new CardPaymentProcessor("https://card-provider.example");
        PaymentProcessor bankProcessor =
                new BankTransferProcessor("https://bank-provider.example");

        Subscription monthly = new MonthlySubscription("sub-101", cardProcessor);
        Subscription annual = new AnnualSubscription("sub-202", bankProcessor);

        monthly.renew("2026-12");
        annual.renew("2026");

        System.out.println(monthly.getStatus());
        System.out.println(monthly.getLastPaymentReference());
        System.out.println(annual.getStatus());
    }
}
```

Trong ví dụ, `Subscription` giữ `status` và `lastPaymentReference` vì chúng mô tả tình trạng nghiệp vụ của đăng ký. `CardPaymentProcessor` giữ endpoint và số lỗi truyền tải liên tiếp; `BankTransferProcessor` giữ trạng thái kết nối. Hai backend có thể được thay thế hoặc mở rộng mà không cần thay đổi quy tắc `renew()`.

Phần circuit breaker trong ví dụ chỉ minh họa vị trí sở hữu bộ đếm và cách backend từ chối tạm thời khi đã vượt ngưỡng. Một circuit breaker dùng trong production còn cần chính sách thời gian mở, trạng thái half-open, phép thử phục hồi và cơ chế reset. Tương tự, khối `catch` nên bắt các ngoại lệ truyền tải cụ thể của SDK/HTTP client; không nên chuyển mọi `RuntimeException` thành lỗi mạng vì điều đó có thể che giấu lỗi lập trình.

`PaymentRequest` mang dữ liệu cần cho một lần gọi. Nó không phải nơi backend lưu trạng thái đăng ký. `PaymentResult` mang kết quả trả về. Abstraction đọc kết quả rồi áp dụng quy tắc miền: thanh toán được chấp thuận thì ghi nhận tham chiếu và giữ đăng ký hoạt động; bị từ chối thì chuyển sang quá hạn; lỗi tạm thời thì giữ nguyên trạng thái nghiệp vụ để quy trình thử lại xử lý sau.

## 5. Điều gì xảy ra nếu đặt nhầm trạng thái?

Một lỗi phổ biến là lưu trạng thái đăng ký trong implementor:

```java
final class CardPaymentProcessor implements PaymentProcessor {
    private String currentSubscriptionId;
    private SubscriptionStatus currentStatus;
    // ...
}
```

Nếu một `CardPaymentProcessor` được chia sẻ bởi nhiều đăng ký, lần gọi kế tiếp có thể ghi đè `currentSubscriptionId` hoặc `currentStatus` của lần gọi trước. Trạng thái nghiệp vụ trở nên phụ thuộc vào thứ tự gọi và có thể gây lỗi khi xử lý đồng thời. Ngay cả khi mỗi backend hiện chỉ phục vụ một đăng ký, cách đặt này vẫn gắn chặt backend với một miền nghiệp vụ cụ thể và làm giảm khả năng tái sử dụng.

Lỗi ngược lại là để abstraction giữ chi tiết vận hành:

```java
abstract class Subscription {
    private int consecutiveSocketTimeouts;
    private boolean providerCircuitOpen;
    // ...
}
```

Khi đó abstraction phải hiểu timeout, socket và circuit breaker dù các khái niệm này chỉ liên quan đến cách một backend hoạt động. Nếu thay backend, các trường và nhánh xử lý kỹ thuật có thể trở thành mã chết hoặc sai nghĩa.

Có thể tóm tắt nơi đặt dữ liệu như sau:

| Dữ liệu | Nơi sở hữu phù hợp | Lý do |
|---|---|---|
| `subscriptionId`, gói dịch vụ, trạng thái hủy | Abstraction/đối tượng miền | Mô tả một đăng ký cụ thể |
| Số tiền và kỳ gia hạn | Abstraction/đối tượng miền | Theo quy tắc giá và chu kỳ nghiệp vụ |
| Endpoint, HTTP client, connection pool | Implementor hoặc thành phần hạ tầng | Phụ thuộc nhà cung cấp và cách tích hợp |
| Circuit breaker, lỗi truyền tải liên tiếp | Implementor hoặc thư viện hạ tầng | Điều khiển sức khỏe và độ ổn định của backend |
| Idempotency key của một kỳ thanh toán | Request của lần gọi | Là dữ liệu giao dịch cần truyền, không phải trạng thái dùng chung của backend |
| Mã giao dịch đã xác nhận và được nghiệp vụ cần lưu | Abstraction/đối tượng miền hoặc kho dữ liệu nghiệp vụ | Là dấu vết của kết quả nghiệp vụ đã được ghi nhận |

## 6. Backend có trạng thái không có nghĩa là trạng thái nghiệp vụ

Một implementor không bắt buộc phải stateless. Backend có thể cần giữ connection pool, cache, bộ đếm lỗi, token phiên hoặc trạng thái circuit breaker. Đây là trạng thái hợp lệ vì nó giúp triển khai hợp đồng `PaymentProcessor` hiệu quả và an toàn.

Điều cần tránh là để backend trở thành nơi sở hữu trạng thái của từng đối tượng abstraction. Nếu một backend phục vụ nhiều đăng ký, dữ liệu riêng của mỗi lần gia hạn nên được truyền trong `PaymentRequest` hoặc lưu ở kho dữ liệu phù hợp. Trạng thái vận hành dùng chung phải được bảo vệ khi truy cập đồng thời; ví dụ, bộ đếm dùng `AtomicInteger`, còn cờ kết nối có thể cần `volatile` hoặc cơ chế đồng bộ phù hợp. Những cơ chế đồng thời này chỉ bảo vệ trạng thái backend, không thay thế giao dịch hoặc khóa nghiệp vụ của đăng ký.

Một backend có thể trả về kết quả kỹ thuật chưa xác định như timeout. Không được suy diễn timeout là thanh toán bị từ chối: nhà cung cấp có thể đã nhận yêu cầu nhưng phản hồi bị mất. Hệ thống cần idempotency key ổn định và quy trình truy vấn/đối soát để xác định giao dịch trước khi thử lại, tránh thu tiền hai lần. Abstraction chỉ nên cập nhật trạng thái nghiệp vụ khi có kết quả đủ chắc chắn theo hợp đồng và quy tắc của miền.

## 7. Cách kiểm tra ranh giới trạng thái khi thiết kế Bridge

Trước khi chốt thiết kế, hãy thử trả lời các câu hỏi sau:

1. Nếu thay concrete implementor, trường dữ liệu nào vẫn phải giữ nguyên vì nó mô tả đối tượng nghiệp vụ?
2. Nếu chia sẻ một implementor cho nhiều abstraction, có trường nào bị ghi đè hoặc rò rỉ dữ liệu giữa các đối tượng không?
3. Dữ liệu nào chỉ cần tồn tại trong một lần gọi và nên được truyền bằng request object?
4. Kết quả backend trả về là trạng thái kỹ thuật, kết quả nghiệp vụ hay chỉ là tín hiệu tạm thời? Abstraction cần diễn giải nó như thế nào?
5. Có nhánh xử lý timeout, mất kết nối hoặc circuit breaker nào đang bị đặt nhầm trong abstraction không?
6. Có quy tắc nghiệp vụ nào đang bị đặt trong implementor và vì vậy sẽ phải sao chép cho từng backend không?

Một phép thử hữu ích là thay `CardPaymentProcessor` bằng `BankTransferProcessor` trong cùng một `Subscription`. Mã nghiệp vụ vẫn phải biết đăng ký nào đang hoạt động, quá hạn hoặc đã hủy; backend chỉ thay đổi cách gửi yêu cầu và quản lý sức khỏe kỹ thuật của chính nó. Nếu việc thay implementor buộc phải chuyển hoặc tái tạo trạng thái nghiệp vụ, ranh giới trách nhiệm cần được xem lại.

Bridge cho phép abstraction và implementation thay đổi độc lập khi mỗi phía giữ đúng trạng thái thuộc trách nhiệm của mình. Abstraction sở hữu trạng thái và quy tắc nghiệp vụ; implementor sở hữu trạng thái vận hành cần cho cách thực hiện. Request và result truyền thông tin qua ranh giới đó mà không biến một backend dùng chung thành nơi lưu trạng thái của mọi đối tượng nghiệp vụ.
