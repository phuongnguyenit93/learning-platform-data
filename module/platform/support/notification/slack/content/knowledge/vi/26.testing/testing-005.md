# Kiểm thử rate limit, Retry-After và chính sách retry

Một hệ thống thông báo Slack có thể chạy tốt trong điều kiện bình thường nhưng vẫn thất bại khi nhiều worker gửi cùng lúc, Slack trả HTTP 429 hoặc một request bị timeout sau khi message có thể đã được tạo. Kiểm thử rate limit và retry cần chứng minh ba điều: ứng dụng tôn trọng thời gian Slack yêu cầu, các lớp không retry chồng lặp và trạng thái delivery được lưu đúng qua lỗi, restart hoặc nhiều replica.

Bài học này thuộc chương **Kiểm thử** của module `SUPPORT_NOTIFICATION_SLACK`. Module hướng dẫn xây dựng hệ thống thông báo Slack cho ứng dụng Java/Spring bằng Incoming Webhooks, Web API, Slack SDK và Block Kit; bao gồm định tuyến tới channel hoặc thread, bảo vệ token, xử lý rate limit, retry, lỗi gửi và kiểm thử. Trọng tâm ở đây là xây dựng bộ kiểm thử cho rate limit, `Retry-After`, retry budget, backoff, timeout, SDK và worker, bảo đảm cảnh báo được gửi đáng tin cậy mà không tạo burst hoặc message trùng.

Sau bài học, bạn có thể:

- Thiết kế test pyramid cho rate limiter, Slack API adapter và outbox worker.
- Kiểm thử HTTP 429 và xác minh không retry trước `Retry-After`.
- Phân biệt HTTP 200 với `ok:false`, lỗi tạm thời, lỗi vĩnh viễn và kết quả chưa xác định.
- Dùng fake clock và deterministic jitter để kiểm thử thời gian mà không `Thread.sleep`.
- Kiểm thử retry ownership giữa Slack Java SDK và worker.
- Kiểm tra giới hạn theo app/workspace/method và quy tắc gửi theo channel.
- Kiểm thử retry budget, lease, dead-letter và trạng thái `UNKNOWN`.
- Dùng JUnit 5, Mockito, WireMock và database test để xác minh hành vi end-to-end.

## 1. Kiểm thử phải chứng minh điều gì?

Rate limit không chỉ là một nhánh `if (status == 429)`. Một delivery đi qua worker, SDK, HTTP client, proxy và Slack. Nếu mỗi lớp tự retry, một lần xử lý logic có thể tạo nhiều request HTTP. Nếu worker retry trước thời điểm `Retry-After`, Slack tiếp tục trả 429. Nếu một POST đã tới Slack nhưng response bị mất, retry mù có thể tạo message trùng.

Một bộ test tốt cần xác minh:

1. Khi nhận HTTP 429, hệ thống đọc `Retry-After` và không gửi lại trước thời điểm đó.
2. Các token của cùng app trong cùng workspace dùng chung bucket cho cùng method.
3. Rate limit của một method không vô tình chặn method khác hoặc workspace khác.
4. `chat.postMessage` có nhịp gửi riêng theo channel và giới hạn tổng workspace.
5. Chỉ một lớp sở hữu việc retry HTTP 429: SDK hoặc worker.
6. HTTP 200 với JSON `ok:false` được phân loại theo lỗi Slack, không bị coi là gửi thành công.
7. Timeout sau khi gửi request có thể tạo trạng thái `UNKNOWN`, không tự retry như thể request chắc chắn chưa tới Slack.
8. Retry budget, lease và deadline ngăn job retry vô hạn hoặc bị hai worker xử lý đồng thời.
9. Lỗi và trạng thái được quan sát bằng metrics/log mà không làm lộ token hoặc nội dung nhạy cảm.

## 2. Phân biệt các loại rate limit cần kiểm thử

Slack Web API thường áp dụng bucket theo app, workspace và method. Khi một method bị giới hạn, Slack trả HTTP 429 cùng `Retry-After`; mọi token của cùng app trong workspace đó cùng chịu thời gian chờ cho method này. Method khác hoặc workspace khác không tự động bị khóa.

`chat.postMessage` có quy tắc Special: thường khoảng một message mỗi giây cho mỗi channel và có giới hạn tổng ở cấp workspace. Incoming Webhooks cũng có nhịp gửi riêng. Vì vậy, test cần xác minh nhiều chiều:

| Phạm vi | Khóa kiểm thử gợi ý | Hành vi cần xác minh |
|---|---|---|
| Web API method thông thường | `(appId, workspaceId, method)` | Một method bị 429 không chặn method khác |
| Token trong cùng installation | `(appId, workspaceId, method)` | Bot token và user token của cùng app không tạo bucket riêng |
| Workspace khác | `(appId, workspaceId, method)` | Workspace B vẫn được gọi khi workspace A bị 429 |
| Gửi message theo channel | `(appId, workspaceId, channelId)` | Hai message cùng channel được giãn cách theo policy |
| Tổng message workspace | `(appId, workspaceId, chat.postMessage)` | Nhiều channel không vượt budget tổng |
| Incoming Webhook | Webhook installation/destination | Retry và rate limit được điều khiển riêng theo cấu hình webhook |

Không viết test dựa vào một burst limit không được Slack công bố. Dùng policy nội bộ có thể cấu hình, sau đó kiểm tra ứng dụng tuân thủ policy đó. Tier công bố là mức cơ sở, không phải cam kết rằng Slack sẽ chấp nhận mọi burst.

## 3. Test pyramid cho Slack delivery

Không cần gọi Slack thật trong mọi test. Phần lớn hành vi có thể được kiểm tra bằng unit test và fake clock; chỉ một số kiểm thử tích hợp mới cần HTTP server giả hoặc workspace sandbox.

| Lớp test | Công cụ | Điều cần chứng minh |
|---|---|---|
| Unit | JUnit 5, AssertJ, Mockito | Phân loại lỗi, parse `Retry-After`, backoff, jitter, retry budget và state transition |
| Component | Spring Boot Test, fake repositories, fake clock | Worker, outbox, lease, rate-limit store và transaction phối hợp đúng |
| HTTP contract | WireMock hoặc MockWebServer | Request method/path/header/body, response 429, `Retry-After`, `ok:false`, timeout và 5xx |
| Database integration | Testcontainers PostgreSQL/Redis | Unique constraint, atomic update, concurrent claim và shared limiter |
| SDK contract | Slack Java SDK version đã khóa + local stub server nếu cấu hình endpoint hỗ trợ | SDK tự retry hay reject 429 đúng theo cấu hình |
| Sandbox smoke | Slack workspace thử nghiệm | Scope, membership, rate limit thực tế và response format trên Slack |

Unit test chạy nhanh và ổn định nên bao phủ hầu hết các nhánh. HTTP contract test xác minh adapter diễn giải đúng response. Workspace sandbox chỉ dùng để kiểm tra các khác biệt không mô phỏng được bằng mock, không tạo tải lớn hoặc rate-limit storm trên production.

## 4. Tạo clock giả để test thời gian

Không dùng `Thread.sleep(5_000)` để đợi `Retry-After`. Test như vậy vừa chậm vừa dễ flaky khi CI tải cao. Inject `java.time.Clock` vào retry planner, limiter và worker để test chủ động điều khiển thời gian.

Ví dụ fake clock đơn giản:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.concurrent.atomic.AtomicReference;

public final class MutableClock extends Clock {
    private final AtomicReference<Instant> current;
    private final ZoneId zone;

    public MutableClock(Instant initial) {
        this(new AtomicReference<>(initial), ZoneOffset.UTC);
    }

    private MutableClock(AtomicReference<Instant> current, ZoneId zone) {
        this.current = current;
        this.zone = zone;
    }

    public void advance(Duration duration) {
        current.updateAndGet(instant -> instant.plus(duration));
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId zone) {
        return new MutableClock(current, zone);
    }

    @Override
    public Instant instant() {
        return current.get();
    }
}
```

Test có thể đặt thời điểm ban đầu, chạy worker, xác minh job chưa tới hạn, sau đó gọi `clock.advance(Duration.ofSeconds(30))` và chạy worker lần nữa. Không cần chờ thời gian thật.

Đối với jitter, inject một interface random hoặc `LongUnaryOperator` để test dùng giá trị cố định. Production dùng random generator; test dùng giá trị đã biết. Điều này giúp kiểm tra chính xác rằng jitter không làm retry sớm hơn `Retry-After`.

## 5. Phân loại response trước khi lập lịch retry

Một Slack API response có hai lớp kết quả:

- HTTP transport: status code, header, timeout và lỗi kết nối.
- Slack API body: trường `ok` và `error`.

HTTP 200 không đồng nghĩa thao tác thành công. Ví dụ `chat.postMessage` có thể trả HTTP 200 với `ok:false` và `error=not_in_channel`. Test phải kiểm tra cả hai lớp.

| Tình huống | Phân loại | Hành vi test mong đợi |
|---|---|---|
| HTTP 200, `ok:true`, có `channel` và `ts` | `SENT` | Lưu kết quả và không retry |
| HTTP 200, `ok:false`, `missing_scope` | Permanent/configuration failure | Không retry liên tục |
| HTTP 200, `ok:false`, `not_in_channel` | Route/membership failure | Không retry tới khi sửa nguyên nhân |
| HTTP 429, có `Retry-After` | `RATE_LIMITED` | Lưu `next_attempt_at` theo header |
| Connect failure trước khi gửi request | Transient, nếu chứng minh request chưa được gửi | Retry hữu hạn theo backoff |
| Read timeout sau khi gửi body | `UNKNOWN` | Không tự phát lại message ngay |
| HTTP 5xx từ `chat.postMessage` | Có thể `UNKNOWN` | Đối soát trước khi retry nếu không biết Slack đã xử lý hay chưa |
| Payload invalid hoặc channel không hợp lệ | Permanent | Dead-letter hoặc yêu cầu sửa dữ liệu |

Không viết một `catch (Exception) { retry(); }` cho toàn bộ lỗi. Phân loại lỗi là một phần của contract và phải được test riêng.

## 6. Parse Retry-After an toàn

Slack trả HTTP 429 cùng header `Retry-After`, biểu diễn số giây cần chờ trước khi gọi lại method bị giới hạn. Worker phải chờ ít nhất khoảng thời gian này. Nếu header thiếu hoặc không hợp lệ, dùng fallback bảo thủ được cấu hình và ghi metric; không retry ngay lập tức.

Ví dụ parser:

```java
import java.time.Duration;

public final class RetryAfterParser {
    private RetryAfterParser() {}

    public static Duration parseSeconds(
            String headerValue,
            Duration fallback) {

        if (headerValue == null || headerValue.isBlank()) {
            return fallback;
        }

        try {
            long seconds = Long.parseLong(headerValue.trim());
            if (seconds < 0) {
                return fallback;
            }
            return Duration.ofSeconds(seconds);
        } catch (NumberFormatException invalid) {
            return fallback;
        } catch (ArithmeticException overflow) {
            return fallback;
        }
    }
}
```

Không cắt một `Retry-After` hợp lệ xuống một mức tối đa nhỏ hơn, vì như vậy worker có thể gửi sớm hơn thời gian Slack chỉ định. Nếu thời gian chờ vượt giới hạn vận hành của hệ thống, chuyển job sang trạng thái chờ dài hạn hoặc manual review; không rút ngắn thời gian chờ. Trong code production, nên trả thêm trạng thái `HEADER_MISSING` hoặc `HEADER_INVALID` để metrics phân biệt fallback với header hợp lệ.

Test parser:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Duration;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.api.Test;

class RetryAfterParserTest {
    private static final Duration FALLBACK = Duration.ofSeconds(60);

    @ParameterizedTest
    @CsvSource({
        "0, 0",
        "1, 1",
        "30, 30",
        " 45 , 45"
    })
    void parsesSeconds(String header, long expectedSeconds) {
        assertEquals(Duration.ofSeconds(expectedSeconds),
                RetryAfterParser.parseSeconds(header, FALLBACK));
    }

    @Test
    void usesFallbackForMissingOrInvalidHeader() {
        assertEquals(FALLBACK,
                RetryAfterParser.parseSeconds(null, FALLBACK));
        assertEquals(FALLBACK,
                RetryAfterParser.parseSeconds("soon", FALLBACK));
        assertEquals(FALLBACK,
                RetryAfterParser.parseSeconds("-5", FALLBACK));
    }
}
```

Các test cần bao gồm header viết thường/hoa khi đọc từ HTTP library, giá trị rỗng, số âm, chuỗi không phải số và số vượt giới hạn biểu diễn. HTTP header name không phân biệt hoa thường; hãy dùng API header của HTTP client thay vì tự so sánh tên header bằng chuỗi.

## 7. Kiểm tra retry delay và jitter

Với lỗi tạm thời có thể retry an toàn, exponential backoff kèm full jitter giúp giảm việc nhiều worker đồng loạt gửi lại:

\[
delay_n = U(0, \min(cap, base \times 2^{n-1}))
\]

Với HTTP 429, `Retry-After` là mức chờ tối thiểu. Jitter chỉ được cộng thêm:

\[
delay_{429} = retryAfter + U(0, jitterWindow)
\]

Ví dụ policy có random source được inject:

```java
import java.time.Duration;
import java.util.function.LongUnaryOperator;

public final class RetryDelayPolicy {
    private final LongUnaryOperator randomInclusive;

    public RetryDelayPolicy(LongUnaryOperator randomInclusive) {
        this.randomInclusive = randomInclusive;
    }

    public Duration afterRateLimit(
            Duration retryAfter,
            Duration jitterWindow) {
        long maxJitter = Math.max(0, jitterWindow.toMillis());
        long jitter = randomInclusive.applyAsLong(maxJitter);
        if (jitter < 0 || jitter > maxJitter) {
            throw new IllegalStateException("Random source returned an invalid value");
        }
        return retryAfter.plusMillis(jitter);
    }
}
```

Test có thể inject `max -> max` để tạo jitter tối đa hoặc `max -> 0` để không có jitter. Với mọi giá trị, assertion quan trọng là:

```java
assertTrue(actualDelay.compareTo(retryAfter) >= 0);
```

Không dùng full jitter từ 0 cho HTTP 429 vì kết quả có thể nhỏ hơn `Retry-After`. Nếu Slack yêu cầu chờ 30 giây, retry sau 5 giây là sai dù exponential backoff của ứng dụng tính ra 5 giây.

## 8. Test retry planner bằng fake clock

Retry planner cần tạo `next_attempt_at` từ thời điểm hiện tại, `Retry-After` hoặc backoff. Nó không nên tự gọi Slack hoặc ngủ trong thread.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

public final class RetryPlanner {
    private final Clock clock;
    private final RetryDelayPolicy delayPolicy;

    public RetryPlanner(Clock clock, RetryDelayPolicy delayPolicy) {
        this.clock = clock;
        this.delayPolicy = delayPolicy;
    }

    public Instant nextAfterRateLimit(
            Duration retryAfter,
            Duration jitterWindow) {
        return clock.instant().plus(
                delayPolicy.afterRateLimit(retryAfter, jitterWindow));
    }
}
```

Ví dụ JUnit:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class RetryPlannerTest {
    @Test
    void neverSchedulesRateLimitRetryBeforeRetryAfter() {
        MutableClock clock = new MutableClock(
                Instant.parse("2026-12-13T10:00:00Z"));
        RetryDelayPolicy delay = new RetryDelayPolicy(max -> 0);
        RetryPlanner planner = new RetryPlanner(clock, delay);

        Instant next = planner.nextAfterRateLimit(
                Duration.ofSeconds(30), Duration.ofSeconds(5));

        assertEquals(Instant.parse("2026-12-13T10:00:30Z"), next);
    }
}
```

Thêm test với jitter tối đa để xác minh thời điểm được đẩy muộn hơn, không sớm hơn. Test boundary ở đúng `next_attempt_at`: trước thời điểm đó worker không claim job; đúng thời điểm hoặc sau đó worker có thể claim nếu lease và budget cho phép.

## 9. Test rate-limit key và cách ly bucket

Không gộp tất cả request của một app vào một bucket. Dùng key có đủ ngữ cảnh:

```java
public record MethodRateLimitKey(
        String appId,
        String workspaceId,
        String methodName) {
}

public record MessageRateLimitKey(
        String appId,
        String workspaceId,
        String channelId) {
}
```

Các test quan trọng:

- Hai token khác nhau nhưng cùng app/workspace/method phải nhìn thấy cùng `blockedUntil`.
- Cùng app và workspace nhưng method khác không bị block theo key của method đang rate limit.
- Cùng app và method ở workspace khác có bucket riêng.
- Hai channel khác nhau có bucket gửi message riêng.
- Bucket channel riêng vẫn phải chịu thêm budget tổng workspace nếu ứng dụng triển khai giới hạn này.

Ví dụ unit test key equality:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import org.junit.jupiter.api.Test;

class RateLimitKeyTest {
    @Test
    void tokensDoNotCreateSeparateMethodBuckets() {
        MethodRateLimitKey first = new MethodRateLimitKey(
                "A123", "T_ACME", "conversations.history");
        MethodRateLimitKey second = new MethodRateLimitKey(
                "A123", "T_ACME", "conversations.history");

        assertEquals(first, second);
    }

    @Test
    void methodAndWorkspaceHaveIndependentBuckets() {
        MethodRateLimitKey history = new MethodRateLimitKey(
                "A123", "T_ACME", "conversations.history");
        MethodRateLimitKey users = new MethodRateLimitKey(
                "A123", "T_ACME", "users.list");
        MethodRateLimitKey otherWorkspace = new MethodRateLimitKey(
                "A123", "T_BETA", "conversations.history");

        assertNotEquals(history, users);
        assertNotEquals(history, otherWorkspace);
    }
}
```

Key equality chỉ là bước đầu. Component test cần dùng rate-limit store thật hoặc fake có hành vi atomic để chứng minh nhiều worker cùng đọc/ghi một bucket không vượt giới hạn.

## 10. Test atomic rate-limit store khi có nhiều worker

Nếu app chạy nhiều replica, `ConcurrentHashMap` trong mỗi JVM không đủ. Các replica cần dùng chung Redis/database hoặc một service điều phối. Cập nhật `blockedUntil` phải atomic; nếu hai worker cùng nhận 429, thời điểm chờ dài hơn không được bị ghi đè bởi thời điểm ngắn hơn.

Invariant cần test:

\[
blockedUntil_{new} = \max(blockedUntil_{current}, now + retryAfter)
\]

Ví dụ hai worker nhận `Retry-After` 30 giây và 60 giây gần như cùng lúc. Bucket cuối cùng phải block ít nhất 60 giây. Test concurrency cần dùng barrier để hai transaction cùng bắt đầu, rồi xác minh giá trị cuối cùng.

Với Redis, có thể dùng Testcontainers để chạy Redis thật và kiểm tra Lua script hoặc thao tác atomic. Với PostgreSQL, dùng `INSERT ... ON CONFLICT DO UPDATE` cùng `GREATEST(existing.blocked_until, excluded.blocked_until)` hoặc row lock. Không test distributed coordination chỉ bằng hai object limiter độc lập trong cùng JVM.

## 11. Test state machine của outbox

Worker/outbox thường có các trạng thái như `PENDING`, `PROCESSING`, `RETRY`, `SENT`, `DEAD` và `UNKNOWN`. Kiểm thử phải xác minh cả trạng thái và thời điểm retry.

| Kết quả gửi | Trạng thái sau xử lý | Điều kiện tiếp theo |
|---|---|---|
| Slack trả `ok:true` | `SENT` | Lưu channel và `ts`; không retry |
| HTTP 429 | `RETRY` | `next_attempt_at` không sớm hơn `Retry-After` |
| Connect failure trước khi gửi request | `RETRY` | Backoff hữu hạn |
| Lỗi scope/channel/payload | `DEAD` hoặc trạng thái cần sửa | Không retry tự động liên tục |
| Timeout sau khi gửi body | `UNKNOWN` | Đối soát trước khi phát lại |
| Hết max attempts hoặc max age | `DEAD`/manual review | Không claim lại như job bình thường |
| Lease hết hạn khi worker chết | Có thể claim lại theo lock token | Worker cũ không được ghi đè kết quả worker mới |

Một test nên xác minh rằng `SENT` là terminal đối với cùng delivery, `DEAD` không tự quay về `PENDING`, và `UNKNOWN` không bị poller xem như `RETRY` thông thường. Nếu có chức năng replay thủ công, replay cần tạo audit record và tuân thủ idempotency.

## 12. Test HTTP 429 với WireMock

HTTP contract test nên dựng một server giả trả 429, header `Retry-After` và response body giống dạng Slack API. Sau đó xác minh adapter trả kết quả `RATE_LIMITED` và worker lưu thời điểm thử lại.

Ví dụ WireMock stub:

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;

stubFor(post(urlEqualTo("/api/chat.postMessage"))
        .willReturn(aResponse()
                .withStatus(429)
                .withHeader("Retry-After", "7")
                .withHeader("Content-Type", "application/json")
                .withBody("{\"ok\":false,\"error\":\"ratelimited\"}")));
```

Trong test, cấu hình adapter hoặc HTTP client để gọi base URL của WireMock. Cách override endpoint phụ thuộc phiên bản và transport của Slack Java SDK đang dùng; không giả định mọi phiên bản expose cùng một setter. Nếu SDK adapter không hỗ trợ custom endpoint, kiểm thử `SlackMessagePort` ở mức unit bằng mock và kiểm thử HTTP transport riêng qua adapter có base URL injectable.

Luồng test:

1. Fake clock ở `10:00:00`.
2. Worker claim một delivery và gọi `chat.postMessage`.
3. WireMock trả 429 với `Retry-After: 7`.
4. Xác minh outbox ở `RETRY` và `next_attempt_at >= 10:00:07`.
5. Chạy worker lại ở `10:00:06`; job không được claim và WireMock vẫn chỉ nhận một request.
6. Chạy worker ở `10:00:07`; stub response kế tiếp trả `ok:true`.
7. Xác minh job thành `SENT` và tổng số request bằng hai.

Không dùng `Thread.sleep(7_000)` để thực hiện bước 5–6. Advance fake clock và gọi scheduler/worker trực tiếp để test nhanh, deterministic.

## 13. Test HTTP 200 với `ok:false`

Slack Web API có thể trả HTTP 200 nhưng body chứa `ok:false`. Test cần bảo đảm sender không đánh dấu `SENT` chỉ dựa vào status code.

Ví dụ body:

```json
{
  "ok": false,
  "error": "not_in_channel"
}
```

Test cases:

| Body/error | Kết quả mong đợi |
|---|---|
| `ok=true`, có `channel` và `ts` | `SENT` |
| `ok=false`, `missing_scope` | Permanent/configuration failure |
| `ok=false`, `not_in_channel` | Permanent cho tới khi bot được thêm vào channel |
| `ok=false`, `channel_not_found` | Permanent/route failure; không retry mù |
| `ok=false`, `invalid_auth` | Đánh dấu installation cần reauthorization |
| Body không parse được | Lỗi protocol; phân loại theo khả năng request đã được xử lý, không giả định chưa gửi |

Test cũng cần xác minh error code được ghi vào delivery record và metrics, nhưng token, response body nhạy cảm hoặc payload đầy đủ không bị log.

## 14. Test timeout và kết quả UNKNOWN

Một POST tới `chat.postMessage` có side effect. Nếu client gửi request body rồi read timeout, Slack có thể đã tạo message nhưng response không tới được ứng dụng. Không được viết test giả định mọi timeout đều an toàn để retry.

Tạo hai test khác nhau:

- **Connect failure trước khi gửi:** transport chứng minh chưa gửi request; worker có thể lên lịch retry theo backoff.
- **Read timeout sau khi gửi:** server giả ghi nhận request rồi trì hoãn response tới khi client timeout; delivery phải thành `UNKNOWN` hoặc trạng thái cần reconciliation.

Ví dụ server giả có thể nhận request và không trả response trước timeout. Sau test, xác minh request count là một, trạng thái không phải `SENT`, và worker không tự tạo request thứ hai khi poll lại. Reconciliation hoặc quy trình vận hành sẽ quyết định có thể đánh dấu `SENT` hay chuyển sang retry sau khi có bằng chứng.

HTTP 5xx cũng cần thận trọng với POST tạo message. Nếu không biết Slack đã xử lý request hay chưa, dùng `UNKNOWN`. Với API đọc không có side effect, retry 5xx thường an toàn hơn, nhưng vẫn phải có budget và backoff.

## 15. Test retry budget và max delivery age

Retry budget giới hạn tài nguyên cho một delivery. Nên test riêng:

- `max_delivery_attempts`: số lần worker dispatch tối đa.
- `max_delivery_age`: tuổi tối đa của delivery.
- `max_sdk_wait`: thời gian tối đa future được phép chờ trong SDK queue.
- `connect_timeout`, `read_timeout` và tổng call deadline.
- `lease_duration` và heartbeat.

Ví dụ test budget:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.time.Duration;
import org.junit.jupiter.api.Test;

class RetryBudgetTest {
    @Test
    void stopsSchedulingWhenAttemptLimitIsReached() {
        RetryBudget budget = new RetryBudget(3, Duration.ofMinutes(10));

        assertTrue(budget.canRetry(1, Duration.ofMinutes(1)));
        assertTrue(budget.canRetry(2, Duration.ofMinutes(2)));
        assertFalse(budget.canRetry(3, Duration.ofMinutes(3)));
    }

    @Test
    void stopsSchedulingWhenDeliveryIsTooOld() {
        RetryBudget budget = new RetryBudget(10, Duration.ofMinutes(10));

        assertFalse(budget.canRetry(2, Duration.ofMinutes(11)));
    }
}
```

`RetryBudget` là domain policy minh họa; trong code thật, xác định rõ attempt number đang là lần đã chạy hay lần sắp chạy. Tránh off-by-one khiến hệ thống thực hiện nhiều hơn số lần cấu hình. Test biên ở `max_attempts - 1`, `max_attempts` và đúng `max_delivery_age`.

## 16. Test lease và nhiều worker claim cùng job

Khi có nhiều worker, một delivery chỉ được có một lease owner hợp lệ tại một thời điểm. Component test với PostgreSQL nên tạo hai worker transaction đồng thời:

1. Cả hai cùng tìm job `PENDING` hoặc `RETRY` đã tới hạn.
2. Cả hai cùng thử claim bằng `FOR UPDATE SKIP LOCKED` hoặc câu lệnh claim atomic.
3. Chỉ một worker nhận được row và lock token mới.
4. Worker còn lại không được gửi request.
5. Nếu lease hết hạn, worker mới có thể claim lại theo quy tắc recovery.
6. Worker cũ dùng lock token cũ không được ghi `SENT` hoặc `RETRY` lên row đã thuộc worker mới.

Test này cần database thật qua Testcontainers; mock repository không thể chứng minh row locking và transaction isolation.

Nếu SDK tự giữ request trong queue khi 429, lease phải đủ dài hoặc được heartbeat trong thời gian future pending. Nếu worker sở hữu 429, worker có thể lưu `next_attempt_at`, giải phóng lease và kết thúc lần dispatch hiện tại. Test phải chứng minh không có worker thứ hai claim cùng job trong khi SDK vẫn có thể gửi request.

## 17. Test retry ownership của Slack Java SDK

`AsyncMethodsClient` có cơ chế queue/rate limit. Theo cấu hình mặc định, SDK có thể tự lên lịch lại request sau HTTP 429 dựa trên `Retry-After`. Khi bật `rejectRateLimitedCalls=true`, SDK trả lỗi rate limit cho ứng dụng để worker xử lý.

Chọn một trong hai chế độ và viết test tương ứng:

| Chế độ | Cấu hình | Assertion |
|---|---|---|
| SDK sở hữu 429 | `rejectRateLimitedCalls=false` | Worker không tạo retry job mới cho mỗi 429 nội bộ; một lần dispatch logic chờ future hoàn tất |
| Worker sở hữu 429 | `rejectRateLimitedCalls=true` | Future trả lỗi 429; worker lưu `Retry-After`, giải phóng lease và lên lịch retry bền vững |

Ví dụ cấu hình worker sở hữu 429:

```java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;
import com.slack.api.methods.AsyncMethodsClient;

SlackConfig config = new SlackConfig();
config.getMethodsConfig().setRejectRateLimitedCalls(true);

AsyncMethodsClient methods = Slack.getInstance(config)
        .methodsAsync(botToken);
```

Test contract với version SDK đã khóa. Dùng local stub server hoặc HTTP transport test để trả 429 nhiều lần rồi success; đếm số request HTTP, số lần worker dispatch và số lần outbox attempt riêng biệt. Không giả định số request HTTP luôn bằng `delivery_attempt`.

Nếu SDK sở hữu 429, test phải đặt deadline và lease sao cho worker không đánh dấu job stale khi SDK vẫn chờ. Nếu worker sở hữu 429, test phải xác minh SDK không retry ngầm cùng response. Không để SDK, worker, HTTP client và service mesh cùng phát lại một POST mà không có budget tổng.

## 18. Test distributed limiter và clock skew

Rate-limit store phân tán cần kiểm thử các trường hợp nhiều replica:

- Replica A nhận 429 và ghi `blockedUntil`.
- Replica B đang chuẩn bị gửi cùng method/workspace phải nhìn thấy trạng thái block.
- Một update đến muộn với delay ngắn hơn không được ghi đè thời điểm block dài hơn.
- Workspace khác không bị block.
- Khi block hết hạn, một worker được phép claim slot tiếp theo theo atomic operation.
- Nếu node clock lệch nhau, dùng Redis/server time hoặc một clock strategy nhất quán; không để từng JVM tự quyết định thời điểm retry khác nhau.

Test clock skew có thể mô phỏng hai worker với clock khác nhau và chứng minh store dùng server-side time hoặc so sánh instant đã chuẩn hóa. Nếu dùng Redis TTL, kiểm tra cả key expiry và giá trị `blockedUntil`; không chỉ test một local cache.

## 19. Test retry của Incoming Webhooks và Web API

Incoming Webhooks và Web API đều là outbound HTTP nhưng có adapter, credential và response format khác nhau. Không dùng cùng một parser response cho cả hai nếu contract khác nhau.

| Hạng mục | Web API | Incoming Webhook |
|---|---|---|
| Credential | Bot/user token trong Authorization header | Webhook URL bí mật |
| Endpoint | Method-specific API endpoint | URL cấp cho webhook |
| Response thành công | JSON thường có `ok:true`, channel và timestamp tùy method | Thường là HTTP 200 với body `ok` |
| Rate limit | Theo method/workspace và Special limits | Nhịp gửi webhook riêng; xử lý 429 nếu Slack trả |
| Retry sau timeout | Có thể tạo message trùng | Có thể tạo message trùng |
| Routing | Channel/conversation ID trong request | Channel gắn với webhook configuration |

Test webhook cần xác minh URL không bị log, không xuất hiện trong exception message và không được gửi tới host không tin cậy. Với cả hai adapter, timeout sau khi request đã gửi phải được xử lý như kết quả chưa xác định nếu không có bằng chứng chắc chắn.

## 20. Test scheduler không retry sớm

Worker query thường có điều kiện như `next_attempt_at <= now()` và status `RETRY`. Test scheduler bằng fake clock:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;

@Test
void doesNotClaimDeliveryBeforeNextAttemptAt() {
    Instant retryAt = Instant.parse("2026-12-13T10:00:30Z");
    MutableClock clock = new MutableClock(
            Instant.parse("2026-12-13T10:00:29Z"));

    outbox.scheduleRetry(deliveryId, retryAt);

    assertTrue(worker.pollOnce().isEmpty());
    clock.advance(Duration.ofSeconds(1));
    assertEquals(1, worker.pollOnce().size());
}
```

Ví dụ dùng `outbox` và `worker` test fixture; trong integration test, repository phải chạy query thực với database. Kiểm tra boundary ở đúng thời điểm retry để tránh dùng `<` thay vì `<=` nếu policy mong đợi job tới hạn được claim ngay.

## 21. Test metrics và logging

Observability cũng cần assertion để tránh retry ẩn. Theo dõi riêng:

| Metric | Ý nghĩa |
|---|---|
| `slack_delivery_attempt_total` | Số lần worker dispatch logic |
| `slack_http_request_total` | Số HTTP request thực tế theo method/status |
| `slack_rate_limit_total` | Số response 429 theo app/workspace/method |
| `slack_retry_scheduled_total` | Số lần worker lên lịch retry |
| `slack_sdk_rate_limit_retry_total` | Số lần SDK xử lý rate limit nội bộ nếu đo được |
| `slack_delivery_unknown_total` | Số delivery đang chờ đối soát |
| `slack_delivery_age_seconds` | Tuổi delivery từ lúc tạo đến khi có kết quả |
| `slack_rate_limit_block_seconds` | Thời gian bucket bị block |

Không dùng token, user ID, channel ID hoặc event ID làm metric label có cardinality cao. Có thể dùng method, status class, error category và môi trường. ID chi tiết nên ở log/trace đã làm sạch.

Log test cần xác minh không chứa `xoxb-`, `xoxp-`, webhook URL, refresh token hoặc payload đầy đủ. Ghi `event_id`, delivery ID, attempt và error category đủ để điều tra mà không lộ credential.

## 22. Test matrix tổng hợp

| # | Tình huống | Kết quả bắt buộc |
|---:|---|---|
| 1 | HTTP 429, `Retry-After: 30` | `next_attempt_at` không sớm hơn 30 giây |
| 2 | HTTP 429, header thiếu | Dùng fallback bảo thủ, metric báo thiếu header |
| 3 | HTTP 429, header sai định dạng | Không retry ngay; fallback và metric invalid |
| 4 | HTTP 429, header lớn hơn giới hạn vận hành | Chờ đủ thời gian hoặc chuyển manual review; không rút ngắn |
| 5 | HTTP 200, `ok:true` | `SENT`, lưu `channel` và `ts` |
| 6 | HTTP 200, `ok:false` | Phân loại error, không đánh dấu `SENT` |
| 7 | Connect failure trước request body | Retry hữu hạn nếu chứng minh chưa gửi |
| 8 | Read timeout sau request body | `UNKNOWN`, không retry mù |
| 9 | HTTP 5xx cho POST message | Đối soát khi kết quả chưa rõ |
| 10 | Hai token cùng app/workspace/method | Dùng chung rate-limit bucket |
| 11 | Method khác trong cùng workspace | Không bị block nhầm |
| 12 | Cùng method ở workspace khác | Bucket độc lập |
| 13 | Hai worker cùng nhận 429 | `blockedUntil` là thời điểm lớn nhất |
| 14 | Worker poll trước `next_attempt_at` | Không claim job |
| 15 | Worker poll đúng `next_attempt_at` | Có thể claim một lần |
| 16 | Hai worker claim cùng delivery | Chỉ một lease owner hợp lệ |
| 17 | Lease cũ hết hạn, worker mới claim | Worker cũ không ghi đè kết quả |
| 18 | SDK owns 429 | Worker không tạo retry job trùng |
| 19 | Worker owns 429 | SDK reject, worker lưu lịch retry |
| 20 | Hết max attempts/max age | Chuyển `DEAD` hoặc manual review |
| 21 | Incoming Webhook timeout | Không giả định retry an toàn |
| 22 | Metrics/logging | Không lộ token hoặc webhook URL |
| 23 | Nhiều replica dùng shared limiter | Không vượt policy nội bộ |
| 24 | Rate-limit bucket hết hạn | Request tiếp theo được điều tiết đúng |

## 23. Kiểm thử sandbox với Slack thật

Sau unit và integration test, chạy smoke test trong workspace sandbox:

1. Cài app với đúng scopes và thêm bot vào channel thử nghiệm.
2. Gửi một message đơn giản bằng `chat.postMessage` và lưu `channel`/`ts`.
3. Gọi một method đọc theo pagination để xác nhận token và scope.
4. Gửi một batch nhỏ, có giãn cách, tới channel thử nghiệm để xác nhận limiter hoạt động.
5. Quan sát response headers/status, metrics và log.
6. Xác minh app không gửi burst lớn hoặc làm ảnh hưởng channel thật.

Không cố tình tạo hàng nghìn request để ép Slack trả 429 trong production. HTTP 429 nên được mô phỏng bằng WireMock hoặc sandbox có kiểm soát. Workspace sandbox chỉ xác nhận integration thật, không phải công cụ benchmark rate limit.

## 24. Các lỗi kiểm thử thường gặp

**Dùng `Thread.sleep` trong unit test.** Test chậm và flaky; inject fake clock và gọi worker trực tiếp.

**Chỉ assert HTTP status.** Slack có thể trả HTTP 200 với `ok:false`; kiểm tra response body.

**Chỉ đếm worker attempts.** SDK hoặc proxy có thể retry bên trong; đo riêng HTTP attempts.

**Retry trước `Retry-After`.** Assertion phải so sánh thời điểm gửi thực tế với thời điểm Slack cho phép.

**Cắt `Retry-After` xuống retry cap.** Cap nội bộ không được làm retry sớm hơn header.

**Mock toàn bộ repository rồi tuyên bố đã test concurrency.** Dùng PostgreSQL/Redis thật trong component test cho lock và atomic update.

**Retry mọi timeout.** Với POST tạo message, timeout sau khi gửi body có thể đã tạo message; dùng `UNKNOWN` và reconciliation.

**Để SDK và worker cùng retry 429.** Chọn một owner và test số request HTTP thực tế.

**Dùng workspace production để thử rate-limit storm.** Dùng mock server hoặc sandbox kiểm soát.

**Ghi token vào log để debug.** Test log redaction và chỉ ghi IDs/error category cần thiết.

## Tài liệu tham khảo

- [Slack: Web API rate limits](https://docs.slack.dev/apis/web-api/rate-limits/)
- [Slack: `chat.postMessage`](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack Java SDK: Web API basics](https://docs.slack.dev/tools/java-slack-sdk/guides/web-api-basics/)
- [Slack Java SDK: Async Web API client](https://docs.slack.dev/tools/java-slack-sdk/guides/web-api-basics/)
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/)
- [WireMock: Stubbing](https://wiremock.org/docs/stubbing/)
- [Testcontainers for Java](https://java.testcontainers.org/)
- [Java: `Clock`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Clock.html)

## Kết luận

Kiểm thử rate limit và retry cần xác minh thời gian, số request và trạng thái delivery ở mọi lớp. Dùng fake clock để chứng minh worker không gửi trước `Retry-After`, kiểm tra bucket theo app/workspace/method và theo channel cho message, đồng thời phân biệt `ok:false`, lỗi vĩnh viễn và kết quả chưa xác định. Chọn rõ SDK hoặc worker làm chủ sở hữu retry 429; test lease, retry budget, atomic limiter và outbox bằng database phù hợp. Với POST có side effect, timeout sau khi gửi request cần được đối soát trước khi retry. Bộ test như vậy giúp hệ thống gửi cảnh báo có kiểm soát, không tạo burst và giảm nguy cơ message trùng.
