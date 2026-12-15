# Kiểm thử thời hạn chờ, thử lại và tác dụng phụ lặp lại

Khi một ứng dụng gọi dịch vụ bên ngoài, kết quả không phải lúc nào cũng đến ngay hoặc đến một cách rõ ràng. Mạng có thể chậm, server có thể quá tải, kết nối có thể bị ngắt và phản hồi có thể bị thất lạc. Ứng dụng cần quyết định khi nào dừng chờ, lỗi nào có thể thử lại và làm thế nào tránh thực hiện cùng một tác động nhiều lần.

Ba vấn đề này liên quan chặt chẽ với nhau:

- **Timeout (thời hạn chờ):** giới hạn thời gian ứng dụng chờ một thao tác bên ngoài.
- **Retry (thử lại):** thực hiện lại thao tác khi gặp lỗi được xem là tạm thời.
- **Idempotency (tính lặp an toàn):** bảo đảm nhiều lần gửi cùng một yêu cầu logic không tạo ra nhiều tác động nghiệp vụ ngoài ý muốn.

Trong Test-Driven Development (TDD), cần kiểm thử cả ba hành vi. Một timeout có thể xảy ra sau khi server đã hoàn tất công việc nhưng phản hồi chưa về đến client. Nếu client tự động gửi lại một yêu cầu tạo giao dịch, hệ thống có thể thu tiền hai lần. Vì vậy, test cần xác nhận không chỉ số lần gọi mà cả kết quả nghiệp vụ và cách hệ thống xử lý yêu cầu lặp.

Các đoạn mã minh họa dùng Java 17+ và JUnit 5; một số kiểu miền hoặc adapter được định nghĩa ở đoạn gần đó để tập trung vào chính sách timeout, retry và idempotency.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt timeout kết nối, timeout phản hồi và deadline tổng của một thao tác.
- Thiết kế chính sách timeout có giới hạn và kiểm thử cách ứng dụng xử lý khi hết thời gian.
- Xác định lỗi nào có thể retry, lỗi nào không nên retry và số lần thử tối đa.
- Kiểm thử backoff, jitter, `Retry-After` và việc dừng retry khi hết deadline.
- Giải thích vì sao timeout không chứng minh thao tác phía server chưa xảy ra.
- Dùng idempotency key để bảo vệ thao tác có tác dụng phụ trước yêu cầu lặp.
- Viết test JUnit với fake clock, fake sleeper, stub transport và test double có trạng thái.
- Chuyển lỗi chập chờn thành kiểm thử hồi quy ổn định trong chu trình Red–Green–Refactor.

## 1. Vì sao giao tiếp bên ngoài cần timeout?

Một lời gọi ra ngoài có thể bị chậm do DNS, thiết lập kết nối, TLS handshake, mạng, hàng đợi phía server, xử lý nghiệp vụ hoặc truyền response. Nếu ứng dụng chờ vô hạn, thread, connection hoặc tài nguyên khác có thể bị giữ lâu. Khi nhiều yêu cầu cùng bị kẹt, hệ thống có thể cạn thread, cạn connection pool và ngừng phục vụ cả những yêu cầu vốn không gặp vấn đề.

Timeout đặt giới hạn cho thời gian chờ và cho phép ứng dụng chuyển sang một hành vi đã xác định: trả lỗi, dùng dữ liệu dự phòng, hủy công việc hoặc thử lại nếu chính sách cho phép.

### Các loại timeout thường gặp

| Loại timeout | Giới hạn điều gì? | Ví dụ |
|---|---|---|
| Connection timeout | Thời gian thiết lập kết nối tới server | Không kết nối được tới host trong thời gian cho phép |
| Read/response timeout | Thời gian chờ dữ liệu phản hồi sau khi kết nối | Server nhận request nhưng không gửi response kịp |
| Request timeout | Thời gian tối đa cho một request theo API client | HTTP client dừng chờ khi request vượt giới hạn |
| Deadline tổng | Tổng thời gian được phép cho cả quy trình, gồm nhiều lần thử và backoff | Checkout phải hoàn tất hoặc trả lỗi trong 3 giây |

Tên và cách áp dụng timeout tùy thư viện. Một số client có timeout cho từng pha; một số có timeout tổng cho request. Hãy đọc rõ ngữ nghĩa của thư viện đang dùng, vì một `readTimeout` không nhất thiết giới hạn cả thời gian DNS hoặc thời gian chờ connection pool.

### Timeout của một lần gọi và deadline tổng không giống nhau

Giả sử một thao tác được phép chạy tối đa 5 giây, có thể thử tối đa ba lần và chờ 500 ms giữa các lần. Nếu mỗi lần gọi được cấu hình timeout 5 giây, tổng thời gian có thể vượt xa 5 giây.

Deadline tổng cần tính cả:

- Thời gian chuẩn bị và chờ tài nguyên.
- Thời gian của từng lần gọi.
- Khoảng backoff giữa các lần thử.
- Thời gian xử lý kết quả và cleanup.

Mỗi lần thử nên nhận phần thời gian còn lại từ deadline. Không bắt đầu lần thử mới nếu thời gian còn lại không đủ hoặc deadline đã hết.

## 2. Timeout không có nghĩa là thao tác phía server chưa xảy ra

Đây là điểm quan trọng nhất khi kiểm thử giao tiếp có tác dụng phụ. Client có thể gửi request, server thực hiện thành công, nhưng response bị thất lạc hoặc đến sau khi client đã hết thời gian chờ.

Ví dụ với thanh toán:

1. Client gửi yêu cầu thu 250.000 đồng.
2. Nhà cung cấp nhận yêu cầu và ghi nhận giao dịch thành công.
3. Response bị chậm hoặc mất trên đường truyền.
4. Client hết timeout và nhận `PaymentTimeoutException`.
5. Client không biết giao dịch đã thành công hay chưa.

Nếu client coi timeout là “thanh toán chắc chắn chưa xảy ra” rồi gửi một yêu cầu mới với định danh mới, khách hàng có thể bị thu tiền hai lần.

### Phân biệt ba trạng thái kết quả

| Trạng thái | Ý nghĩa | Cách xử lý có thể phù hợp |
|---|---|---|
| Thành công đã xác nhận | Client nhận được phản hồi thành công hợp lệ | Ghi nhận kết quả và không gửi lại thao tác |
| Thất bại đã xác nhận | Server trả kết quả từ chối hoặc lỗi có ngữ nghĩa rõ | Xử lý theo loại lỗi; thường không retry lỗi nghiệp vụ |
| Kết quả chưa xác định | Timeout hoặc mất kết nối sau khi request có thể đã tới server | Tra cứu trạng thái hoặc retry cùng idempotency key theo hợp đồng |

Một lỗi mạng trước khi request được gửi có thể cho biết thao tác chưa tới server, nhưng không phải mọi thư viện đều cung cấp đủ bằng chứng để phân biệt chính xác. Hãy thiết kế theo trường hợp thận trọng: nếu không biết server đã xử lý hay chưa, coi kết quả là chưa xác định.

## 3. Xác định lỗi nào được phép retry

Retry giúp vượt qua lỗi tạm thời, nhưng retry sai loại lỗi có thể làm tăng tải, kéo dài sự cố hoặc lặp lại một tác động nghiệp vụ. Chính sách cần xác định rõ điều kiện được thử lại.

### Lỗi thường có thể tạm thời

- Timeout hoặc kết nối bị ngắt, nếu thao tác có thể retry an toàn.
- HTTP `429 Too Many Requests`, theo hướng dẫn `Retry-After` và giới hạn của ứng dụng.
- Một số mã `5xx` như `502`, `503` hoặc `504`, tùy hợp đồng provider.
- Lỗi tạm thời của database hoặc message broker đã được phân loại rõ.
- Lỗi throttling hoặc service unavailable có khả năng tự phục hồi.

### Lỗi thường không nên retry tự động

- Dữ liệu đầu vào không hợp lệ (`400`, lỗi validation).
- Không được xác thực hoặc không có quyền (`401`, `403`) nếu credential không được làm mới.
- Tài nguyên không tồn tại (`404`) khi đó là kết quả nghiệp vụ cuối cùng.
- Xung đột nghiệp vụ (`409`) cần người gọi thay đổi quyết định.
- Giao dịch bị từ chối rõ ràng như số dư không đủ hoặc thẻ bị từ chối.

Các mã HTTP chỉ là gợi ý; hợp đồng của provider mới quyết định. Một `404` có thể là lỗi tạm thời trong một hệ thống eventual consistency, và một `500` có thể được trả sau khi thao tác đã commit. Không suy luận khả năng retry chỉ từ mã số nếu chưa hiểu ngữ nghĩa.

### Bảng quyết định retry

| Kết quả từ phụ thuộc | Retry mặc định? | Điều kiện cần xem xét |
|---|---|---|
| Timeout, kết quả chưa xác định | Có thể | Thao tác phải idempotent hoặc có cơ chế tra cứu trạng thái |
| Kết nối thất bại trước khi gửi request | Có thể | Client phải xác định được request chưa được xử lý hoặc retry an toàn |
| HTTP 429 | Có thể | Tôn trọng `Retry-After`, retry budget và deadline |
| HTTP 503 | Có thể | Provider cho phép, giới hạn số lần và backoff |
| HTTP 400 do dữ liệu sai | Không | Sửa đầu vào trước khi gửi lại |
| HTTP 401 | Không theo cách lặp vô hạn | Làm mới credential theo chính sách rồi mới cân nhắc một lần thử |
| Thanh toán bị từ chối rõ ràng | Không | Trả kết quả nghiệp vụ cho người dùng |
| Lỗi không được phân loại | Không nên mặc định | Xác minh hợp đồng và phân loại trước khi retry |

## 4. Giới hạn số lần thử và thời gian chờ

Retry phải có giới hạn. Nếu mỗi lần lỗi đều tạo thêm lần gọi mới mà không có điểm dừng, một phụ thuộc đang hỏng có thể khiến toàn hệ thống quá tải.

Một chính sách thường xác định:

- Số lần thử tối đa, tính cả lần đầu hay chỉ số lần retry.
- Các loại lỗi được retry.
- Khoảng chờ giữa các lần thử.
- Deadline tổng.
- Cách xử lý `Retry-After` từ provider.
- Điều kiện dừng khi caller bị hủy hoặc request không còn cần thiết.

Hãy quy định rõ `maxAttempts` là tổng số lần gọi. Ví dụ `maxAttempts = 3` nghĩa là một lần đầu và tối đa hai lần retry.

### Exponential backoff

Exponential backoff tăng khoảng chờ theo cấp số nhân sau mỗi lần thất bại. Ví dụ với khoảng ban đầu 200 ms và giới hạn 2 giây:

| Lần thất bại | Khoảng chờ trước lần tiếp theo |
|---|---:|
| Lần 1 | 200 ms |
| Lần 2 | 400 ms |
| Lần 3 | 800 ms |
| Lần 4 | 1.600 ms |
| Các lần sau | Tối đa 2.000 ms |

Backoff giúp giảm tần suất gọi khi dịch vụ đang gặp sự cố. Nó cần một mức trần để thời gian chờ không tăng vô hạn.

### Jitter

Nếu nhiều client cùng retry với khoảng chờ giống hệt nhau, chúng có thể đồng loạt gửi lại và tạo một đợt tải mới (thundering herd). Jitter thêm một thành phần ngẫu nhiên vào khoảng backoff để phân tán thời điểm retry.

Một cách thường dùng là *full jitter*: chọn ngẫu nhiên khoảng chờ từ 0 đến giá trị backoff đã giới hạn. Khi kiểm thử jitter, hãy tiêm nguồn ngẫu nhiên để test có thể điều khiển giá trị; không để test phụ thuộc vào RNG toàn cục.

### Retry-After

Một số server gửi header `Retry-After` dưới dạng số giây cần chờ hoặc một ngày/giờ HTTP để chỉ thời điểm nên thử lại. Client cần:

- Phân tích đúng định dạng mà provider hỗ trợ.
- Không retry sớm hơn thời điểm được yêu cầu nếu hợp đồng yêu cầu tôn trọng header.
- Áp dụng giới hạn tối đa của ứng dụng.
- Không vượt deadline tổng.
- Xử lý header sai định dạng theo chính sách đã xác định.

Không nên bỏ qua `Retry-After` rồi retry ngay theo backoff nội bộ, đặc biệt khi provider đang giới hạn lưu lượng.

## 5. Kiểm thử timeout bằng cách kiểm soát thời gian

Một test không nên chờ vài giây bằng `Thread.sleep` chỉ để chứng minh timeout. Cách đó làm suite chậm và dễ chập chờn khi máy CI tải cao. Hãy tách logic quyết định thời hạn khỏi cơ chế chờ thật, rồi tiêm đồng hồ hoặc collaborator thời gian để test có thể điều khiển.

### Tiêm nguồn thời gian đơn điệu cho deadline

Java có `Clock` để cung cấp thời gian theo lịch. Tuy nhiên, deadline đo thời lượng đã trôi qua nên dựa trên đồng hồ đơn điệu (monotonic clock), chẳng hạn `System.nanoTime()`. Đồng hồ hệ thống có thể được đồng bộ hoặc chỉnh lùi/tiến, làm phép đo thời lượng không chính xác. Ta có thể bọc nguồn nano time trong một collaborator để test điều khiển.

```java
import java.time.Duration;
import java.util.function.LongSupplier;

final class Deadline {
    private final LongSupplier nanoTime;
    private final long expiresAtNanos;

    Deadline(LongSupplier nanoTime, Duration budget) {
        if (budget.isNegative()) {
            throw new IllegalArgumentException("budget must not be negative");
        }
        this.nanoTime = nanoTime;
        this.expiresAtNanos = nanoTime.getAsLong() + budget.toNanos();
    }

    Duration remaining() {
        long remaining = expiresAtNanos - nanoTime.getAsLong();
        return remaining <= 0 ? Duration.ZERO : Duration.ofNanos(remaining);
    }

    boolean isExpired() {
        return remaining().isZero();
    }
}
```

Test dùng bộ đếm nano giả để tiến thời gian mà không cần chờ thật:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class DeadlineTest {
    @Test
    void reportsRemainingBudgetAndExpiration() {
        AtomicLong nanos = new AtomicLong(0);
        Deadline deadline = new Deadline(nanos::get, Duration.ofSeconds(3));

        assertEquals(Duration.ofSeconds(3), deadline.remaining());

        nanos.set(Duration.ofSeconds(3).toNanos());
        assertEquals(Duration.ZERO, deadline.remaining());
        assertTrue(deadline.isExpired());
    }
}
```

Trong production, truyền `System::nanoTime`; trong test, truyền `AtomicLong::get` hoặc fake ticker tương đương. Nếu cần xử lý `Retry-After` ở dạng ngày/giờ HTTP, dùng `Clock` để diễn giải thời điểm lịch rồi chuyển thành khoảng chờ; khi đo deadline vẫn dùng monotonic time.

### Tách bộ đếm thời gian khỏi HTTP transport

Một adapter HTTP nên nhận timeout qua cấu hình và ánh xạ lỗi của client thành lỗi mà tầng ứng dụng hiểu. Unit test có thể dùng transport giả ném `HttpTimeoutException` hoặc `TimeoutException` để xác nhận ánh xạ.

```java
interface PaymentTransport {
    PaymentResponse send(PaymentRequest request, Duration timeout)
            throws java.util.concurrent.TimeoutException;
}

final class PaymentHttpAdapter {
    private final PaymentTransport transport;
    private final Duration requestTimeout;

    PaymentHttpAdapter(PaymentTransport transport, Duration requestTimeout) {
        this.transport = transport;
        this.requestTimeout = requestTimeout;
    }

    PaymentResponse charge(PaymentRequest request) {
        try {
            return transport.send(request, requestTimeout);
        } catch (java.util.concurrent.TimeoutException ex) {
            throw new PaymentTimeoutException(ex);
        }
    }
}
```

Đây là ví dụ adapter rút gọn; transport thật cần áp dụng timeout cho API HTTP đang dùng và phân biệt timeout với các lỗi khác. Unit test có thể dùng fake transport để ném timeout ngay lập tức, không cần chờ mạng.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.Duration;
import java.util.concurrent.TimeoutException;
import org.junit.jupiter.api.Test;

class PaymentHttpAdapterTest {
    @Test
    void mapsTransportTimeoutToPaymentTimeout() {
        PaymentTransport transport = (request, timeout) -> {
            assertEquals(Duration.ofSeconds(2), timeout);
            throw new TimeoutException("response deadline exceeded");
        };
        PaymentHttpAdapter adapter =
                new PaymentHttpAdapter(transport, Duration.ofSeconds(2));

        assertThrows(
                PaymentTimeoutException.class,
                () -> adapter.charge(new PaymentRequest("ORD-9", 25000, "KEY-9")));
    }
}
```

Unit test này xác nhận cấu hình timeout được truyền đến transport và lỗi được ánh xạ đúng. Nó chưa chứng minh HTTP client thật dừng request đúng hạn. Điều đó cần một integration test với server thử nghiệm có thể trì hoãn response, sau đó xác nhận adapter nhận timeout trong một giới hạn có dư địa phù hợp.

## 6. Kiểm thử retry với Sleeper giả

Để kiểm thử backoff mà không làm chậm suite, tách thao tác chờ thành một phụ thuộc. Trong production, `Sleeper` có thể dùng `Thread.sleep` hoặc cơ chế scheduler; trong test, fake chỉ ghi nhận các khoảng chờ.

```java
import java.time.Duration;

@FunctionalInterface
interface Sleeper {
    void sleep(Duration duration) throws InterruptedException;
}
```

Các kiểu dùng chung trong những ví dụ tiếp theo được rút gọn như sau:

```java
record PaymentRequest(String orderId, long amountInCents, String idempotencyKey) {}

enum PaymentResult {
    APPROVED,
    DECLINED
}

record PaymentResponse(PaymentResult result) {}

interface PaymentGateway {
    PaymentResult charge(PaymentRequest request);
}

class TransientPaymentException extends RuntimeException {
    TransientPaymentException() {
        super("Temporary payment failure");
    }

    TransientPaymentException(String message, Throwable cause) {
        super(message, cause);
    }
}

final class PaymentTimeoutException extends TransientPaymentException {
    PaymentTimeoutException() {
        super("Payment request timed out", null);
    }

    PaymentTimeoutException(Throwable cause) {
        super("Payment request timed out", cause);
    }
}

final class PaymentDeclinedException extends RuntimeException {}

final class RetryInterruptedException extends RuntimeException {
    RetryInterruptedException(Throwable cause) {
        super("Retry wait was interrupted", cause);
    }
}
```

Trong ví dụ, timeout được xem là lỗi tạm thời và có thể được retry theo chính sách. Điều này chỉ an toàn cho thao tác thanh toán khi request có idempotency key được provider hỗ trợ, hoặc ứng dụng có thể tra cứu kết quả trước khi gửi lại.

Một chính sách backoff đơn giản:

```java
import java.time.Duration;

record RetryPolicy(int maxAttempts, Duration initialDelay, Duration maxDelay) {
    RetryPolicy {
        if (maxAttempts < 1) {
            throw new IllegalArgumentException("maxAttempts must be at least one");
        }
        if (initialDelay.isNegative() || maxDelay.isNegative()
                || initialDelay.compareTo(maxDelay) > 0) {
            throw new IllegalArgumentException("Invalid retry delays");
        }
    }

    Duration delayBeforeRetry(int failedAttempt) {
        Duration delay = initialDelay;
        for (int i = 1; i < failedAttempt && delay.compareTo(maxDelay) < 0; i++) {
            if (delay.compareTo(maxDelay.dividedBy(2)) > 0) {
                return maxDelay;
            }
            delay = delay.multipliedBy(2);
        }
        return delay.compareTo(maxDelay) > 0 ? maxDelay : delay;
    }
}
```

`failedAttempt = 1` nghĩa là lần gọi đầu vừa thất bại và đang tính khoảng chờ trước lần thứ hai. Chính sách này minh họa exponential backoff không jitter; nếu production có jitter, hãy đưa việc tạo jitter vào một collaborator riêng để test có thể điều khiển.

Một dịch vụ retry có giới hạn:

```java
final class RetryingPaymentService {
    private final PaymentGateway gateway;
    private final RetryPolicy policy;
    private final Sleeper sleeper;

    RetryingPaymentService(
            PaymentGateway gateway,
            RetryPolicy policy,
            Sleeper sleeper) {
        this.gateway = gateway;
        this.policy = policy;
        this.sleeper = sleeper;
    }

    PaymentResult charge(PaymentRequest request) {
        for (int attempt = 1; ; attempt++) {
            try {
                return gateway.charge(request);
            } catch (TransientPaymentException ex) {
                if (attempt >= policy.maxAttempts()) {
                    throw ex;
                }
                try {
                    sleeper.sleep(policy.delayBeforeRetry(attempt));
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw new RetryInterruptedException(interrupted);
                }
            }
        }
    }
}
```

Ví dụ chỉ retry `TransientPaymentException`. Các lỗi nghiệp vụ hoặc lỗi không được phân loại sẽ truyền lên ngay. Khi thread bị interrupt trong lúc chờ, code khôi phục interrupt flag và dừng retry. Không nuốt `InterruptedException` rồi tiếp tục gọi dịch vụ.

### Fake sleeper ghi lại các khoảng chờ

```java
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;

final class RecordingSleeper implements Sleeper {
    private final List<Duration> delays = new ArrayList<>();

    @Override
    public void sleep(Duration duration) {
        delays.add(duration);
    }

    List<Duration> delays() {
        return List.copyOf(delays);
    }
}
```

Fake này không chờ thật. Nó cho phép test xác nhận số lần chờ và giá trị backoff.

### Test retry thành công sau lỗi tạm thời

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;
import java.util.ArrayDeque;
import java.util.List;
import java.util.Queue;
import org.junit.jupiter.api.Test;

class RetryingPaymentServiceTest {
    @Test
    void retriesTransientFailureWithBoundedBackoffThenSucceeds() {
        Queue<Object> outcomes = new ArrayDeque<>(List.of(
                new TransientPaymentException(),
                new TransientPaymentException(),
                PaymentResult.APPROVED));
        PaymentGateway gateway = request -> {
            Object outcome = outcomes.remove();
            if (outcome instanceof RuntimeException error) {
                throw error;
            }
            return (PaymentResult) outcome;
        };
        RecordingSleeper sleeper = new RecordingSleeper();
        RetryPolicy policy = new RetryPolicy(
                3, Duration.ofMillis(100), Duration.ofMillis(500));
        RetryingPaymentService service =
                new RetryingPaymentService(gateway, policy, sleeper);

        PaymentResult result = service.charge(
                new PaymentRequest("ORD-10", 25000, "IDEMP-10"));

        assertEquals(PaymentResult.APPROVED, result);
        assertEquals(
                List.of(Duration.ofMillis(100), Duration.ofMillis(200)),
                sleeper.delays());
        assertEquals(0, outcomes.size());
    }
}
```

Test xác nhận hai lần lỗi tạm thời được retry, khoảng chờ tăng theo chính sách và lần thứ ba thành công. Không có thời gian chờ thực nên test chạy nhanh và ổn định.

### Test dừng sau số lần tối đa

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertEquals;

@Test
void stopsAfterConfiguredMaximumAttempts() {
    int[] calls = {0};
    PaymentGateway gateway = request -> {
        calls[0]++;
        throw new TransientPaymentException();
    };
    RecordingSleeper sleeper = new RecordingSleeper();
    RetryPolicy policy = new RetryPolicy(
            3, Duration.ofMillis(100), Duration.ofMillis(500));
    RetryingPaymentService service =
            new RetryingPaymentService(gateway, policy, sleeper);

    assertThrows(
            TransientPaymentException.class,
            () -> service.charge(new PaymentRequest("ORD-11", 30000, "IDEMP-11")));

    assertEquals(3, calls[0]);
    assertEquals(2, sleeper.delays().size());
}
```

`maxAttempts = 3` tạo tối đa ba lời gọi và hai khoảng chờ. Test này bảo vệ giới hạn và ngăn retry vô hạn.

### Test không retry lỗi nghiệp vụ

```java
@Test
void doesNotRetryPermanentDecline() {
    int[] calls = {0};
    PaymentGateway gateway = request -> {
        calls[0]++;
        throw new PaymentDeclinedException();
    };
    RecordingSleeper sleeper = new RecordingSleeper();
    RetryingPaymentService service = new RetryingPaymentService(
            gateway,
            new RetryPolicy(4, Duration.ofMillis(100), Duration.ofSeconds(1)),
            sleeper);

    assertThrows(
            PaymentDeclinedException.class,
            () -> service.charge(new PaymentRequest("ORD-12", 50000, "IDEMP-12")));

    assertEquals(1, calls[0]);
    assertEquals(List.of(), sleeper.delays());
}
```

Test xác nhận một kết quả từ chối rõ ràng không bị gửi lại. Nếu ứng dụng retry lỗi này, nó chỉ tăng tải và có thể gây hành vi không mong muốn.

## 7. Dùng cùng idempotency key để tránh tác dụng phụ lặp lại

Với thao tác có tác dụng phụ như thu tiền, tạo đơn, gửi yêu cầu chuyển khoản hoặc tạo phiếu giao hàng, client nên sử dụng một **idempotency key** cho một thao tác logic. Server lưu kết quả gắn với key đó và nhận diện những lần gửi lại.

Nếu request đầu đã được xử lý nhưng response bị mất, client gửi lại cùng key. Provider có thể trả lại kết quả đã lưu thay vì thực hiện tác động lần nữa.

### Quy tắc của idempotency key

- Một thao tác nghiệp vụ có một key ổn định.
- Mọi lần retry của cùng thao tác phải dùng lại key đó.
- Một thao tác mới phải có key mới.
- Cùng key phải đi kèm cùng nội dung nghiệp vụ; không tái sử dụng key cho payload khác.
- Provider cần lưu và kiểm tra key theo một phạm vi xác định, ví dụ tài khoản merchant hoặc endpoint.
- Thời gian lưu key phải đủ dài so với thời gian retry và khả năng client gửi lại sau sự cố.
- Nếu cùng key đi kèm payload khác, provider nên từ chối thay vì đoán ý định.

Idempotency key không phải là một UUID được tạo lại trong mỗi lần gọi. Nếu tạo key bên trong vòng retry, mỗi lần thử sẽ bị xem như một thao tác mới và cơ chế chống trùng không còn tác dụng.

Idempotency không tạo ra bảo đảm “exactly once” tuyệt đối trên mạng. Nó tạo hành vi gần như một lần cho cùng key trong phạm vi, thời gian lưu và hợp đồng deduplication mà provider cam kết. Nếu provider không hỗ trợ idempotency và client không thể tra cứu giao dịch, không nên tự động gửi lại một thao tác có tác dụng phụ khi kết quả timeout còn chưa xác định; cần chuyển sang trạng thái chờ đối soát hoặc quy trình xử lý thủ công phù hợp.

### Tạo key một lần trước khi retry

```java
String idempotencyKey = keyProvider.forOperation(orderId);
PaymentRequest request = new PaymentRequest(
        orderId,
        amountInCents,
        idempotencyKey);

PaymentResult result = retryingPaymentService.charge(request);
```

`PaymentRequest` là immutable và được giữ nguyên trong mọi lần thử. Không gọi `keyProvider` bên trong vòng lặp retry. Nếu thao tác có thể được tiếp tục sau khi tiến trình khởi động lại, hãy lưu key cùng bản ghi thao tác trước khi gọi provider hoặc tạo key ổn định từ một định danh nghiệp vụ đã được bảo vệ.

## 8. Kiểm thử timeout sau khi server đã thực hiện tác động

Đây là một test quan trọng để chứng minh tại sao retry cần idempotency. Ta mô phỏng provider đã áp dụng giao dịch nhưng client nhận timeout. Lần gửi tiếp theo với cùng key phải trả kết quả cũ mà không áp dụng giao dịch lần thứ hai.

### Fake provider có deduplication

```java
import java.util.HashMap;
import java.util.Map;

final class IdempotentFakePaymentGateway implements PaymentGateway {
    private final Map<String, PaymentResult> resultsByKey = new HashMap<>();
    private int appliedCharges;
    private boolean timeoutAfterFirstEffect;

    IdempotentFakePaymentGateway(boolean timeoutAfterFirstEffect) {
        this.timeoutAfterFirstEffect = timeoutAfterFirstEffect;
    }

    @Override
    public PaymentResult charge(PaymentRequest request) {
        PaymentResult previous = resultsByKey.get(request.idempotencyKey());
        if (previous != null) {
            return previous;
        }

        appliedCharges++;
        PaymentResult result = PaymentResult.APPROVED;
        resultsByKey.put(request.idempotencyKey(), result);

        if (timeoutAfterFirstEffect) {
            timeoutAfterFirstEffect = false;
            throw new PaymentTimeoutException();
        }

        return result;
    }

    int appliedCharges() {
        return appliedCharges;
    }
}
```

Fake này ghi nhận tác động trước khi ném timeout. Lần gọi sau với cùng key trả kết quả đã lưu. Đây là mô hình rút gọn của provider hỗ trợ idempotency; triển khai thật cần lưu key và kết quả một cách nguyên tử, có xử lý đồng thời và chính sách hết hạn.

### Test chứng minh tác động chỉ được áp dụng một lần

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;
import org.junit.jupiter.api.Test;

class PaymentIdempotencyTest {
    @Test
    void retryAfterResponseTimeoutDoesNotApplyChargeTwice() {
        IdempotentFakePaymentGateway provider =
                new IdempotentFakePaymentGateway(true);
        RecordingSleeper sleeper = new RecordingSleeper();
        RetryingPaymentService service = new RetryingPaymentService(
                provider,
                new RetryPolicy(2, Duration.ofMillis(50), Duration.ofMillis(100)),
                sleeper);
        PaymentRequest sameOperation =
                new PaymentRequest("ORD-20", 75000, "IDEMP-ORDER-20");

        PaymentResult result = service.charge(sameOperation);

        assertEquals(PaymentResult.APPROVED, result);
        assertEquals(1, provider.appliedCharges());
        assertEquals(1, sleeper.delays().size());
    }
}
```

Test mô phỏng tình huống khó: server đã thực hiện tác động nhưng client tưởng request thất bại vì timeout. Client retry cùng request và key; provider trả lại kết quả đã lưu. Số lần áp dụng khoản thu vẫn là một.

### Điều gì xảy ra nếu key thay đổi?

Nếu lần retry dùng key mới, fake provider sẽ xem đó là giao dịch khác và tăng `appliedCharges` lên hai. Có thể viết thêm một test cho chính fake provider để minh họa, nhưng test chính của dịch vụ nên bảo vệ hành vi bắt buộc: key phải ổn định xuyên suốt một lần retry.

## 9. Idempotency ở phía server phải được thực hiện nguyên tử

Client gửi cùng key là chưa đủ. Provider cần bảo đảm hai request đồng thời có cùng key không cùng thực hiện tác động trước khi phát hiện trùng.

Một cách triển khai thường gặp:

1. Nhận key cùng payload.
2. Tạo hoặc khóa bản ghi idempotency theo phạm vi key.
3. Nếu key đã hoàn tất với cùng payload, trả lại kết quả đã lưu.
4. Nếu key đang xử lý, chờ, trả trạng thái đang xử lý hoặc cung cấp cách tra cứu theo hợp đồng.
5. Nếu key đã tồn tại với payload khác, trả lỗi conflict.
6. Nếu key mới, thực hiện tác động và lưu kết quả gắn với key trong cùng ranh giới transaction phù hợp.

Với database, một unique constraint trên phạm vi key giúp ngăn hai request cùng tạo bản ghi idempotency. Tuy nhiên, việc bảo đảm tác động bên ngoài và bản ghi key nhất quán có thể cần transaction, outbox hoặc cơ chế phối hợp riêng.

### Các trạng thái của một key

| Trạng thái | Hành vi với request lặp |
|---|---|
| Chưa tồn tại | Tạo bản ghi và bắt đầu xử lý |
| Đang xử lý | Chờ hoặc trả trạng thái đang xử lý theo hợp đồng |
| Đã hoàn tất | Trả lại kết quả đã lưu |
| Đã thất bại với kết quả cuối | Trả lại lỗi cuối hoặc cho phép xử lý lại theo chính sách đã công bố |
| Cùng key, payload khác | Từ chối conflict |
| Key đã hết hạn | Hành vi phụ thuộc chính sách retention; không giả định provider còn nhớ thao tác cũ |

Không nên mặc định rằng provider lưu key vĩnh viễn. Nếu client có thể retry sau nhiều ngày, phải biết thời gian retention và cách tra cứu giao dịch trước khi gửi lại.

## 10. Kiểm thử thứ tự và tác động phụ khi retry

Retry có thể lặp lại nhiều thao tác nếu ranh giới chưa được đặt đúng. Ví dụ, một quy trình có thể:

1. Thu tiền.
2. Lưu đơn.
3. Gửi email xác nhận.

Nếu toàn bộ quy trình bị đặt trong một vòng retry, timeout ở bước gửi email có thể khiến client chạy lại cả bước thu tiền. Hãy tách các bước có tác dụng phụ và xác định idempotency riêng cho từng thao tác, hoặc thiết kế một workflow có trạng thái và khả năng tiếp tục từ bước đã hoàn tất.

### Retry ở đúng ranh giới

Chỉ retry thao tác gặp lỗi tạm thời, trong khi giữ kết quả của các bước đã hoàn tất. Nếu cần chạy lại toàn workflow, từng bước phải an toàn khi lặp hoặc workflow phải có cơ chế nhận diện bước đã hoàn tất.

### Kiểm tra số lần gọi theo hợp đồng

Test có thể xác nhận:

- Gateway thanh toán được gọi tối đa số lần đã quy định.
- Tất cả lần gọi dùng cùng idempotency key.
- Email chỉ được gửi sau khi kết quả thanh toán đã được xác nhận.
- Retry thanh toán không tạo thêm đơn hàng hoặc thông điệp ngoài ý muốn.
- Lỗi cuối cùng không kích hoạt thêm retry sau khi deadline hết.

Không xác nhận thứ tự của mọi lời gọi nội bộ. Chỉ khóa thứ tự khi nó bảo vệ một tác động nghiệp vụ, ví dụ không gửi email trước khi đơn được lưu.

## 11. Kết hợp deadline với retry

Một chính sách retry cần kiểm tra thời gian còn lại trước mỗi lần thử và trước mỗi khoảng backoff. Nếu deadline tổng còn 100 ms nhưng backoff yêu cầu 500 ms, không nên ngủ rồi gửi request mới.

Một luồng đơn giản:

```text
deadline = now + totalBudget
attempt = 1

while attempt <= maxAttempts:
    remaining = deadline - now
    if remaining <= 0:
        return DeadlineExceeded

    requestTimeout = min(perAttemptTimeout, remaining)
    result = callDependency(requestTimeout)

    if success or permanentFailure:
        return result

    if attempt == maxAttempts:
        return lastTransientFailure

    delay = retryPolicy.delay(attempt)
    if delay >= deadline - now:
        return DeadlineExceeded

    sleep(delay)
    attempt += 1
```

Đây là pseudocode mô tả luồng quyết định. Một triển khai thực tế cần tính đến thời gian lấy connection, hủy request đang chạy, `Retry-After`, jitter và việc deadline có được truyền xuyên qua các service hay không.

### Deadline cần được truyền xuyên các tầng

Nếu API gateway có deadline 3 giây, nhưng service gọi database rồi HTTP client đều tự đặt timeout 10 giây, hệ thống vẫn có thể tiếp tục xử lý sau khi caller đã bỏ cuộc. Truyền deadline hoặc ngân sách thời gian còn lại qua các tầng giúp mỗi phụ thuộc biết giới hạn thực tế.

Không nên đặt timeout ở từng tầng mà không xem xét tổng thời gian. Tổng các timeout và backoff cần nằm trong ngân sách của thao tác bên ngoài.

## 12. Kiểm thử `Retry-After`, jitter và chính sách backoff

Các thành phần tạo độ trễ nên có thể kiểm soát trong test. Thay vì dùng RNG và đồng hồ thật, tiêm `JitterSource`, `Clock` hoặc `Sleeper`.

Ví dụ interface jitter:

```java
import java.time.Duration;

@FunctionalInterface
interface JitterSource {
    Duration choose(Duration upperBound);
}
```

Trong production, triển khai có thể chọn một khoảng ngẫu nhiên từ 0 đến `upperBound`. Trong test, fake trả một giá trị cố định:

```java
JitterSource fixedJitter = upperBound -> upperBound.dividedBy(2);
```

Test có thể xác nhận chính sách truyền đúng upper bound và kết quả cuối nằm trong khoảng cho phép. Nếu có `Retry-After`, test nên xác nhận ứng dụng không retry sớm hơn thời điểm đó và vẫn tôn trọng deadline tối đa.

### Các trường hợp cần test

| Trường hợp | Kết quả mong đợi |
|---|---|
| Không có `Retry-After` | Dùng backoff nội bộ |
| `Retry-After` hợp lệ | Chờ theo hướng dẫn, có giới hạn và deadline |
| Header lớn hơn ngân sách còn lại | Không bắt đầu retry nếu không thể hoàn tất trong deadline |
| Header sai định dạng | Áp dụng fallback đã quy định, không crash ngoài dự kiến |
| Jitter trả 0 | Retry không chờ thêm ngoài phần backoff đã xác định |
| Jitter trả upper bound | Delay không vượt giới hạn |
| RNG/jitter được seed cố định | Test có thể tái lập cùng lựa chọn trong cùng điều kiện |

Không cần kiểm tra một chuỗi jitter ngẫu nhiên trong test nghiệp vụ nếu chỉ cần chứng minh giá trị nằm trong khoảng. Kiểm tra thuộc tính thường bền vững hơn so sánh một con số cụ thể.

## 13. Hủy yêu cầu và dừng retry

Caller có thể hủy thao tác vì người dùng rời màn hình, request gốc bị đóng hoặc deadline đã hết. Retry loop cần tôn trọng cancellation và interruption.

Những quy tắc cần xác định:

- Có bắt đầu lần thử mới sau khi caller hủy không?
- Nếu đang chờ backoff, có thể hủy thời gian chờ không?
- Nếu request đang chạy, transport có hỗ trợ cancel không?
- Nếu server đã thực hiện tác động trước khi cancel, kết quả được tra cứu ra sao?
- Tài nguyên như connection, stream và future được giải phóng thế nào?

Hủy ở client không bảo đảm server dừng xử lý. Với thao tác có tác dụng phụ, vẫn cần idempotency key hoặc API tra cứu trạng thái. Không retry khi thread đã bị interrupt; giữ lại interrupt flag để tầng trên có thể phản ứng.

## 14. Những lỗi thiết kế retry thường gặp

- **Retry mọi exception:** lỗi validation hoặc từ chối nghiệp vụ bị gửi đi nhiều lần. Chỉ retry lỗi được phân loại là tạm thời.
- **Retry vô hạn:** hệ thống tiếp tục tạo tải khi provider đang hỏng. Đặt giới hạn số lần và deadline.
- **Không có backoff:** các client gửi lại liên tục. Dùng backoff và jitter phù hợp.
- **Tạo idempotency key mới mỗi lần thử:** provider xem mỗi lần là một thao tác khác. Tạo key một lần và giữ nguyên xuyên suốt retry.
- **Coi timeout là thất bại chắc chắn:** thao tác có thể đã hoàn tất ở server. Xử lý kết quả chưa xác định bằng tra cứu hoặc idempotency.
- **Retry cả workflow:** bước đã thành công có thể bị thực hiện lại khi bước sau lỗi. Đặt retry tại ranh giới phù hợp hoặc thiết kế workflow có trạng thái.
- **Bỏ qua `Retry-After`:** client có thể vi phạm chính sách throttling của provider. Tôn trọng header và deadline.
- **Không tính deadline tổng:** nhiều lần timeout và backoff làm request kéo dài quá lâu. Truyền ngân sách thời gian còn lại.
- **Retry lồng nhiều tầng:** mỗi tầng nhân số lần gọi của tầng dưới, gây khuếch đại tải. Xác định một chủ sở hữu retry rõ ràng hoặc tính tổng ngân sách.
- **Dùng `Thread.sleep` trong unit test:** test chậm và chập chờn. Tiêm sleeper giả hoặc scheduler có thể điều khiển.
- **Giả định idempotency key được lưu mãi mãi:** key có thể hết hạn. Hiểu retention và cung cấp cơ chế tra cứu phù hợp.
- **Không ghi nhận từng lần thử:** khó phân biệt một thao tác với nhiều request retry. Ghi attempt, delay, kết quả và correlation ID mà không làm lộ dữ liệu nhạy cảm.

## 15. Ghi log và quan sát retry trong vận hành

Retry cần được quan sát như một phần của hành vi hệ thống. Log và metric hữu ích có thể bao gồm:

- Tên phụ thuộc hoặc operation, không chứa bí mật.
- Số lần thử hiện tại và số lần tối đa.
- Loại lỗi đã kích hoạt retry.
- Khoảng backoff và nguồn `Retry-After` nếu có.
- Thời gian còn lại của deadline.
- Kết quả cuối cùng: thành công, lỗi cuối, hết deadline hay bị hủy.
- Correlation ID hoặc mã tác vụ để nối log giữa các tầng.

Không ghi token, thông tin thẻ, mật khẩu hoặc toàn bộ payload nhạy cảm. Idempotency key cũng cần được xử lý theo chính sách bảo mật và logging của hệ thống; nếu cần tra cứu, có thể log một dạng rút gọn hoặc hash.

Metric có thể giúp phát hiện provider đang suy giảm: tỷ lệ retry, số lần thử trung bình, timeout rate, số thao tác hết deadline và số phản hồi `429/503`. Tỷ lệ retry tăng có thể là tín hiệu sự cố dù tỷ lệ thành công cuối cùng vẫn cao.

## 16. Quy trình TDD cho timeout, retry và side effect

Khi thêm một tích hợp bên ngoài, có thể phát triển theo trình tự:

1. **Mô tả hành vi thành công:** xác định tác động bên ngoài và kết quả người dùng nhận được.
2. **Viết test timeout:** giả lập phụ thuộc không phản hồi và xác nhận ứng dụng trả kết quả timeout theo hợp đồng.
3. **Viết test retry:** giả lập lỗi tạm thời rồi thành công; xác nhận số lần gọi và backoff.
4. **Viết test lỗi cuối:** giả lập lỗi không retry được hoặc vượt số lần tối đa; xác nhận hệ thống dừng.
5. **Viết test idempotency:** mô phỏng server đã áp dụng tác động nhưng client nhận timeout; xác nhận lần retry dùng cùng key và không lặp tác động.
6. **Viết test deadline/cancellation:** xác nhận không bắt đầu lần thử mới khi hết thời gian hoặc caller đã hủy.
7. **Triển khai tối thiểu:** thêm timeout, retry policy và idempotency ở ranh giới phù hợp.
8. **Kiểm thử adapter thật:** dùng server hoặc broker thử nghiệm để xác nhận timeout và giao thức được cấu hình đúng.
9. **Refactor:** tách policy, transport và thời gian nếu cần; chạy lại toàn bộ test liên quan.

### Một bộ test tối thiểu cho thanh toán

| Mã | Tình huống | Kết quả cần bảo vệ |
|---|---|---|
| PAY-01 | Provider phản hồi thành công | Trả kết quả thành công, không retry |
| PAY-02 | Provider từ chối rõ ràng | Trả kết quả từ chối, chỉ một lần gọi |
| PAY-03 | Timeout trước khi biết kết quả | Trả timeout hoặc tra cứu theo hợp đồng |
| PAY-04 | Lỗi tạm thời rồi thành công | Retry có giới hạn và backoff |
| PAY-05 | Lỗi tạm thời liên tục | Dừng ở `maxAttempts` |
| PAY-06 | Server đã thu tiền nhưng response mất | Retry cùng key, chỉ một tác động nghiệp vụ |
| PAY-07 | Cùng key nhưng payload khác | Provider từ chối conflict |
| PAY-08 | Deadline hết trong backoff | Không gửi thêm request |
| PAY-09 | Caller hủy | Không bắt đầu retry mới và cleanup tài nguyên |
| PAY-10 | Provider trả `Retry-After` | Tôn trọng thời điểm được yêu cầu trong giới hạn deadline |

Không cần viết mọi test đầu tiên trong một thay đổi. Chọn một hành vi nhỏ, xác nhận Red, triển khai Green và mở rộng dần theo các trường hợp rủi ro.

## 17. Checklist kiểm thử giao tiếp bên ngoài

Trước khi hoàn tất một tích hợp có timeout hoặc retry, hãy kiểm tra:

- [ ] Timeout kết nối và timeout phản hồi được hiểu đúng theo thư viện đang dùng.
- [ ] Có deadline tổng cho toàn thao tác nếu nghiệp vụ cần giới hạn thời gian.
- [ ] Mỗi lần thử dùng timeout không vượt ngân sách còn lại.
- [ ] Lỗi retryable và non-retryable được phân loại rõ.
- [ ] `maxAttempts` có ý nghĩa rõ và không tạo vòng lặp vô hạn.
- [ ] Backoff có giới hạn; jitter được dùng khi cần giảm đồng loạt retry.
- [ ] `Retry-After` được xử lý theo hợp đồng provider.
- [ ] Không retry khi deadline hết hoặc caller đã hủy.
- [ ] Thread interruption được bảo toàn và không bị nuốt.
- [ ] Thao tác có tác dụng phụ dùng idempotency key ổn định qua mọi lần retry.
- [ ] Cùng key với payload khác được xử lý rõ ràng.
- [ ] Provider lưu key và kết quả theo cách an toàn khi có request đồng thời.
- [ ] Test bao gồm trường hợp server đã thực hiện tác động nhưng response bị timeout.
- [ ] Unit test dùng fake clock/sleeper/transport thay vì chờ thật.
- [ ] Integration test xác nhận adapter áp dụng timeout và giao thức thật.
- [ ] Log và metric ghi nhận attempt, delay và kết quả mà không lộ bí mật.

Timeout, retry và idempotency cần được thiết kế cùng nhau. Timeout giới hạn thời gian chờ; retry phục hồi lỗi tạm thời; idempotency bảo vệ tác động nghiệp vụ khi cùng một yêu cầu được gửi nhiều lần. Trong TDD, hãy kiểm soát thời gian và phụ thuộc bằng test double, ghi rõ chính sách retry, mô phỏng tình huống phản hồi bị mất sau khi server đã xử lý và giữ một idempotency key xuyên suốt thao tác. Những kiểm thử này giúp ứng dụng phản hồi có giới hạn, tránh lặp tác động và giữ hành vi ổn định khi giao tiếp bên ngoài không đáng tin cậy.
