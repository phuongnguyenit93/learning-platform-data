# Kiểm thử cơ chế thử lại, trì hoãn và giới hạn số lần

Trong hệ thống bất đồng bộ, một tác vụ có thể thất bại tạm thời vì dịch vụ bên ngoài quá tải, kết nối bị ngắt hoặc tài nguyên chưa sẵn sàng. Cơ chế thử lại (retry) cho phép thực hiện lại công việc sau một khoảng trì hoãn. Nếu thiết kế không kiểm soát số lần thử và thời gian chờ, hệ thống có thể tạo vòng lặp vô hạn, làm quá tải dịch vụ đang gặp sự cố hoặc khiến kiểm thử phụ thuộc vào thời gian thực.

Test-Driven Development (TDD) giúp mô tả chính sách retry bằng các ví dụ có thể chạy: lỗi nào được thử lại, lần thất bại thứ mấy được phép thử tiếp, khoảng trì hoãn tăng ra sao và khi nào phải dừng. Để kiểm thử nhanh và xác định, hãy tách chính sách retry khỏi scheduler thực tế. Kiểm thử chính sách bằng giá trị thuần; kiểm thử điều phối bằng scheduler ghi nhận công việc và cho phép kích hoạt callback theo ý muốn.

Bài học thuộc chương **Xử lý bất đồng bộ** của mô-đun `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`. Nội dung tập trung vào cách xác định số lần thử, phân biệt lỗi tạm thời với lỗi vĩnh viễn, tính backoff, kiểm thử trì hoãn mà không `Thread.sleep()`, và xác minh tác vụ dừng đúng giới hạn.

## Làm rõ số lần thử và số lần thử lại

Trước khi viết code, hãy thống nhất ý nghĩa của “số lần thử”. Trong bài này, **maxAttempts là tổng số lần gọi tác vụ, bao gồm lần đầu tiên**. Vì vậy:

- `maxAttempts = 1`: chỉ chạy một lần, không có retry.
- `maxAttempts = 3`: tối đa ba lần gọi; sau lần đầu có thể thử lại tối đa hai lần.
- Nếu lần thứ ba vẫn thất bại, hệ thống báo lỗi cuối cùng và không lên lịch lần thứ tư.

Một số thư viện hoặc tài liệu dùng `maxRetries` để chỉ số lần thử lại sau lần đầu. Hai cách đặt tên không giống nhau. Nếu API dùng `maxRetries = 3`, tổng số lần gọi có thể là bốn. Hãy ghi rõ định nghĩa trong tên thuộc tính, tài liệu và kiểm thử để tránh lỗi lệch một đơn vị.

| Thuật ngữ | Ý nghĩa trong bài này | Ví dụ khi giới hạn là 3 |
|---|---|---:|
| Attempt | Một lần gọi tác vụ, kể cả lần đầu | Tối đa 3 |
| Retry | Một lần gọi lại sau một lần thất bại | Tối đa 2 |
| Failed attempt | Một lần gọi đã kết thúc bằng lỗi | Lần 1, 2 hoặc 3 |
| Exhausted | Đã dùng hết số lần gọi được phép | Sau khi lần 3 thất bại |

Hãy kiểm tra rõ giới hạn ở cả trường hợp thành công và thất bại. Nếu lần đầu thành công, không có retry. Nếu tất cả lần gọi đều thất bại, số lần thực thi không được vượt `maxAttempts`.

## Chỉ thử lại lỗi có khả năng hồi phục

Không phải lỗi nào cũng nên retry. Một lỗi tạm thời có thể biến mất sau một khoảng chờ; một lỗi do dữ liệu hoặc quy tắc nghiệp vụ thường không thay đổi chỉ vì gọi lại.

| Loại lỗi | Ví dụ | Hướng xử lý thường gặp |
|---|---|---|
| Tạm thời | Timeout, kết nối bị reset, HTTP 503, giới hạn tốc độ tạm thời | Có thể retry theo chính sách và giới hạn |
| Vĩnh viễn do đầu vào | Thiếu mã khách hàng, dữ liệu sai định dạng, HTTP 400 | Không retry nếu đầu vào không thay đổi |
| Không được phép | Người dùng không có quyền, HTTP 403 | Thường dừng và trả lỗi |
| Xung đột cần xử lý riêng | Phiên bản dữ liệu đã thay đổi, optimistic lock conflict | Có thể retry sau khi đọc lại và tính toán lại, tùy hợp đồng |
| Không rõ trạng thái kết quả | Timeout sau khi gửi lệnh thanh toán, không biết phía nhận đã xử lý chưa | Cần idempotency hoặc tra cứu trạng thái trước khi gửi lại |

Phân loại nên dựa trên kiểu lỗi, mã lỗi hoặc ngữ cảnh nghiệp vụ ổn định, không dựa vào việc bắt mọi `Exception` rồi retry. Retry một yêu cầu sai dữ liệu chỉ làm tăng tải và kéo dài thời gian báo lỗi.

Đặc biệt, timeout không luôn có nghĩa thao tác chưa xảy ra. Ví dụ, máy khách gửi yêu cầu thu tiền nhưng mất kết nối trước khi nhận phản hồi; phía thanh toán có thể đã thu tiền thành công. Gửi lại vô điều kiện có thể tạo giao dịch trùng. Các thao tác có tác dụng phụ cần khóa idempotency, mã yêu cầu duy nhất hoặc cơ chế tra cứu trước khi retry.

## Chọn chính sách trì hoãn

Nếu retry ngay lập tức, nhiều tác vụ có thể tiếp tục gọi một dịch vụ đang quá tải và làm sự cố nặng hơn. Trì hoãn tạo khoảng thời gian để dịch vụ hồi phục. Một số chiến lược thường gặp:

| Chiến lược | Cách tính | Đặc điểm |
|---|---|---|
| Fixed delay | Mỗi lần chờ cùng một khoảng | Đơn giản, dễ dự đoán |
| Linear backoff | Khoảng chờ tăng theo số lần thất bại | Tăng chậm và đều |
| Exponential backoff | Khoảng chờ tăng theo cấp số nhân | Giảm tần suất gọi khi lỗi kéo dài |
| Exponential backoff có giới hạn | Tăng theo cấp số nhân nhưng không vượt mức tối đa | Tránh thời gian chờ tăng vô hạn |
| Backoff có jitter | Thêm độ ngẫu nhiên vào khoảng chờ | Giảm việc nhiều client retry đồng thời |

Với exponential backoff cơ bản, nếu `initialDelay` là thời gian chờ sau lần thất bại đầu tiên và hệ số tăng là 2, ta có:

\[
d_n = \min(d_{max}, d_0 \times 2^{n-1})
\]

Trong đó `n` là số thứ tự lần thất bại vừa xảy ra, `d0` là khoảng chờ ban đầu và `dmax` là giới hạn tối đa. Ví dụ, với 100 ms và mức tối đa 500 ms, các khoảng chờ lần lượt là 100 ms, 200 ms, 400 ms, 500 ms, 500 ms, ...

Không nên nhầm thời gian trì hoãn với thời gian thực thi tác vụ. Nếu lần gọi thứ hai mất 300 ms và sau đó chờ 200 ms, tổng thời gian từ lần gọi đầu đến lần gọi thứ ba còn bao gồm cả thời gian xử lý và thời gian scheduler. Kiểm thử chính sách chỉ cần xác minh khoảng chờ được yêu cầu; kiểm thử tích hợp mới cần quan sát việc scheduler thực thi theo thời gian.

## Đặt chính sách retry thành thành phần độc lập

Chính sách nên quyết định hai điều: lỗi hiện tại có được thử lại không và nếu được thì cần chờ bao lâu. Nó không nên tự tạo thread hoặc gọi timer.

Ví dụ Java:

```java
import java.time.Duration;
import java.util.Objects;
import java.util.function.Predicate;

public final class RetryPolicy {
    private final int maxAttempts;
    private final Duration initialDelay;
    private final Duration maxDelay;
    private final Predicate<Exception> retryable;

    public RetryPolicy(
        int maxAttempts,
        Duration initialDelay,
        Duration maxDelay,
        Predicate<Exception> retryable
    ) {
        if (maxAttempts < 1) {
            throw new IllegalArgumentException("maxAttempts must be at least one");
        }
        if (initialDelay.isNegative() || maxDelay.isNegative()) {
            throw new IllegalArgumentException("delays must not be negative");
        }
        if (maxDelay.compareTo(initialDelay) < 0) {
            throw new IllegalArgumentException("maxDelay must be >= initialDelay");
        }

        this.maxAttempts = maxAttempts;
        this.initialDelay = initialDelay;
        this.maxDelay = maxDelay;
        this.retryable = Objects.requireNonNull(retryable);
    }

    public boolean shouldRetryAfter(int failedAttempt, Exception error) {
        if (failedAttempt < 1 || failedAttempt > maxAttempts) {
            throw new IllegalArgumentException("failedAttempt is outside the attempt range");
        }
        return failedAttempt < maxAttempts && retryable.test(error);
    }

    public Duration delayAfterFailure(int failedAttempt) {
        if (failedAttempt < 1) {
            throw new IllegalArgumentException("failedAttempt must be at least one");
        }

        int shift = Math.min(failedAttempt - 1, 30);
        long multiplier = 1L << shift;
        try {
            Duration calculated = initialDelay.multipliedBy(multiplier);
            return calculated.compareTo(maxDelay) > 0 ? maxDelay : calculated;
        } catch (ArithmeticException overflow) {
            return maxDelay;
        }
    }
}
```

`failedAttempt = 1` nghĩa là lần gọi đầu tiên vừa thất bại; `delayAfterFailure(1)` trả về thời gian chờ trước lần gọi thứ hai. `shouldRetryAfter(3, error)` luôn trả về `false` khi `maxAttempts = 3`, kể cả lỗi đó có thể hồi phục.

Ví dụ tạo chính sách chỉ retry lỗi I/O:

```java
RetryPolicy policy = new RetryPolicy(
    3,
    Duration.ofMillis(100),
    Duration.ofMillis(500),
    error -> error instanceof java.io.IOException
);
```

Việc tiêm `Predicate<Exception>` giúp chính sách không phụ thuộc trực tiếp vào một thư viện HTTP hoặc database cụ thể. Trong hệ thống lớn, có thể thay predicate bằng một `RetryClassifier` có tên miền rõ ràng và hỗ trợ phân loại theo mã lỗi, status code hoặc metadata.

## Kiểm thử chính sách bằng JUnit 5

Vì `RetryPolicy` không dùng scheduler, có thể kiểm thử trực tiếp và không cần chờ thời gian:

```java
import java.io.IOException;
import java.time.Duration;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class RetryPolicyTest {
    private final RetryPolicy policy = new RetryPolicy(
        3,
        Duration.ofMillis(100),
        Duration.ofMillis(500),
        error -> error instanceof IOException
    );

    @Test
    void allowsRetryForTransientFailureWhileAttemptsRemain() {
        assertTrue(policy.shouldRetryAfter(1, new IOException("temporary")));
        assertTrue(policy.shouldRetryAfter(2, new IOException("temporary")));
    }

    @Test
    void stopsRetryingAfterMaximumAttempt() {
        assertFalse(policy.shouldRetryAfter(3, new IOException("temporary")));
    }

    @Test
    void doesNotRetryPermanentFailure() {
        assertFalse(policy.shouldRetryAfter(
            1, new IllegalArgumentException("invalid request")
        ));
    }

    @Test
    void increasesDelayExponentiallyAndCapsAtMaximum() {
        assertEquals(Duration.ofMillis(100), policy.delayAfterFailure(1));
        assertEquals(Duration.ofMillis(200), policy.delayAfterFailure(2));
        assertEquals(Duration.ofMillis(400), policy.delayAfterFailure(3));
        assertEquals(Duration.ofMillis(500), policy.delayAfterFailure(4));
    }

    @Test
    void rejectsAttemptNumberBelowOne() {
        assertThrows(IllegalArgumentException.class,
            () -> policy.delayAfterFailure(0));
    }
}
```

Kiểm thử thứ tư cố ý gọi `delayAfterFailure(4)` dù `maxAttempts` là 3: hàm tính delay là phép tính chính sách độc lập, còn giới hạn có được phép retry hay không do `shouldRetryAfter` quyết định. Nếu muốn API chỉ cho tính delay trong phạm vi số lần được phép, có thể giới hạn tham số; khi đó phải điều chỉnh ví dụ kiểm thử tương ứng.

Các kiểm thử này xác minh phép tính và quy tắc giới hạn. Chúng không chứng minh scheduler thực sự chờ đủ 100 ms hoặc 200 ms. Đó là trách nhiệm của adapter scheduler và cần được kiểm tra riêng.

## Tách scheduler khỏi coordinator

Thành phần điều phối nhận một cổng scheduler. Scheduler chịu trách nhiệm chạy callback sau khoảng trì hoãn; coordinator quyết định có retry hay không và yêu cầu scheduler đặt tác vụ.

```java
import java.time.Duration;

@FunctionalInterface
public interface RetryScheduler {
    void schedule(Duration delay, Runnable task);
}
```

Coordinator minh họa dùng `Callable` để thực hiện một lần gọi, `Consumer` để báo kết quả và chính sách để quyết định retry:

```java
import java.util.Objects;
import java.util.concurrent.Callable;
import java.util.function.Consumer;

public final class RetryingExecutor {
    private final RetryPolicy policy;
    private final RetryScheduler scheduler;

    public RetryingExecutor(RetryPolicy policy, RetryScheduler scheduler) {
        this.policy = Objects.requireNonNull(policy);
        this.scheduler = Objects.requireNonNull(scheduler);
    }

    public <T> void execute(
        Callable<T> operation,
        Consumer<T> onSuccess,
        Consumer<Exception> onFailure
    ) {
        Objects.requireNonNull(operation);
        Objects.requireNonNull(onSuccess);
        Objects.requireNonNull(onFailure);
        runAttempt(operation, onSuccess, onFailure, 1);
    }

    private <T> void runAttempt(
        Callable<T> operation,
        Consumer<T> onSuccess,
        Consumer<Exception> onFailure,
        int attemptNumber
    ) {
        final T result;
        try {
            result = operation.call();
        } catch (Exception error) {
            if (policy.shouldRetryAfter(attemptNumber, error)) {
                var delay = policy.delayAfterFailure(attemptNumber);
                scheduler.schedule(
                    delay,
                    () -> runAttempt(
                        operation, onSuccess, onFailure, attemptNumber + 1
                    )
                );
            } else {
                onFailure.accept(error);
            }
            return;
        }

        onSuccess.accept(result);
    }
}
```

Coordinator trên chạy lần đầu ngay khi `execute` được gọi; những lần tiếp theo được scheduler kích hoạt. Phần bắt lỗi chỉ bao quanh `operation.call()`, không bao quanh `onSuccess.accept(...)`. Nếu callback thành công ném lỗi do chính callback, coordinator không được nhầm nó với lỗi của thao tác và chạy lại thao tác nghiệp vụ.

Ví dụ là một coordinator tối giản để minh họa ranh giới. Hệ thống thực tế có thể cần thêm xử lý khi scheduler từ chối nhận tác vụ, hủy retry, ghi log, tracing, deadline tổng thể hoặc truyền context. Những hành vi này cần được thêm vào hợp đồng và kiểm thử riêng.

## Dùng scheduler ghi nhận để kiểm thử không cần chờ

Trong unit test, scheduler giả lập lưu thời gian trì hoãn và callback. Kiểm thử quyết định khi nào callback được chạy:

```java
import java.time.Duration;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.List;
import java.util.Queue;

final class RecordingRetryScheduler implements RetryScheduler {
    private record Entry(Duration delay, Runnable task) {}

    private final Queue<Entry> pending = new ArrayDeque<>();
    private final List<Duration> recordedDelays = new ArrayList<>();

    @Override
    public void schedule(Duration delay, Runnable task) {
        recordedDelays.add(delay);
        pending.add(new Entry(delay, task));
    }

    List<Duration> recordedDelays() {
        return List.copyOf(recordedDelays);
    }

    int pendingCount() {
        return pending.size();
    }

    void runNext() {
        Entry entry = pending.poll();
        if (entry == null) {
            throw new IllegalStateException("no retry is scheduled");
        }
        entry.task().run();
    }
}
```

Scheduler giả lập không đo mili giây thực. Nó ghi nhận khoảng chờ mà coordinator yêu cầu và chỉ chạy callback khi test gọi `runNext()`. Nhờ đó, kiểm thử có thể xác minh trạng thái trước và sau retry mà không dùng `Thread.sleep()`.

## Kiểm thử retry thành công sau các lỗi tạm thời

Giả sử một thao tác thất bại hai lần vì lỗi I/O rồi thành công ở lần thứ ba. Kiểm thử có thể xác minh số lần gọi, khoảng chờ và kết quả cuối:

```java
import java.io.IOException;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class RetryingExecutorTest {
    @Test
    void retriesTransientFailuresWithIncreasingDelaysThenSucceeds() {
        RetryPolicy policy = new RetryPolicy(
            3,
            Duration.ofMillis(100),
            Duration.ofMillis(500),
            error -> error instanceof IOException
        );
        RecordingRetryScheduler scheduler = new RecordingRetryScheduler();
        RetryingExecutor executor = new RetryingExecutor(policy, scheduler);
        AtomicInteger attempts = new AtomicInteger();
        List<String> successes = new ArrayList<>();
        List<Exception> failures = new ArrayList<>();

        executor.execute(
            () -> {
                int currentAttempt = attempts.incrementAndGet();
                if (currentAttempt < 3) {
                    throw new IOException("temporary failure");
                }
                return "completed";
            },
            successes::add,
            failures::add
        );

        assertEquals(1, attempts.get());
        assertEquals(List.of(Duration.ofMillis(100)), scheduler.recordedDelays());
        assertEquals(1, scheduler.pendingCount());
        assertTrue(successes.isEmpty());

        scheduler.runNext();

        assertEquals(2, attempts.get());
        assertEquals(
            List.of(Duration.ofMillis(100), Duration.ofMillis(200)),
            scheduler.recordedDelays()
        );

        scheduler.runNext();

        assertEquals(3, attempts.get());
        assertEquals(List.of("completed"), successes);
        assertTrue(failures.isEmpty());
        assertEquals(0, scheduler.pendingCount());
    }
}
```

Kiểm thử xác nhận lần đầu chạy ngay, lần hai chỉ chạy sau khi callback được kích hoạt và khoảng chờ tăng theo chính sách. Không có timer hoặc thread nền thật trong kiểm thử. Đây là kiểm thử xác định cho coordinator và chính sách; adapter scheduler thật cần kiểm thử tích hợp riêng.

## Xác minh giới hạn số lần khi mọi lần đều thất bại

Một lỗi quan trọng là retry mãi mãi. Hãy viết kiểm thử chứng minh tổng số lần gọi không vượt giới hạn:

```java
import java.io.IOException;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class RetryLimitTest {
    @Test
    void stopsAfterMaximumNumberOfAttempts() {
        RetryPolicy policy = new RetryPolicy(
            3,
            Duration.ofMillis(50),
            Duration.ofMillis(200),
            error -> error instanceof IOException
        );
        RecordingRetryScheduler scheduler = new RecordingRetryScheduler();
        RetryingExecutor executor = new RetryingExecutor(policy, scheduler);
        AtomicInteger attempts = new AtomicInteger();
        List<Exception> failures = new ArrayList<>();

        executor.execute(
            () -> {
                attempts.incrementAndGet();
                throw new IOException("still unavailable");
            },
            ignored -> {},
            failures::add
        );

        assertEquals(1, attempts.get());
        assertEquals(1, scheduler.pendingCount());

        scheduler.runNext();
        assertEquals(2, attempts.get());
        assertEquals(1, scheduler.pendingCount());

        scheduler.runNext();
        assertEquals(3, attempts.get());
        assertEquals(0, scheduler.pendingCount());
        assertEquals(1, failures.size());
        assertTrue(failures.get(0) instanceof IOException);
    }
}
```

Với `maxAttempts = 3`, thao tác chạy đúng ba lần: lần đầu và hai lần retry. Sau lần thất bại cuối, callback lỗi được gọi một lần và không còn tác vụ chờ. Kiểm thử này bảo vệ giới hạn quan trọng hơn việc chỉ xác nhận một lần retry thành công.

## Kiểm thử lỗi vĩnh viễn không được retry

Lỗi không thể khắc phục bằng cách chờ cần được chuyển tới callback lỗi ngay sau lần đầu:

```java
@Test
void doesNotRetryPermanentFailure() {
    RetryPolicy policy = new RetryPolicy(
        4,
        Duration.ofMillis(100),
        Duration.ofSeconds(1),
        error -> error instanceof IOException
    );
    RecordingRetryScheduler scheduler = new RecordingRetryScheduler();
    RetryingExecutor executor = new RetryingExecutor(policy, scheduler);
    List<Exception> failures = new ArrayList<>();

    executor.execute(
        () -> { throw new IllegalArgumentException("invalid order"); },
        ignored -> {},
        failures::add
    );

    assertEquals(1, failures.size());
    assertTrue(failures.get(0) instanceof IllegalArgumentException);
    assertEquals(0, scheduler.pendingCount());
}
```

Nếu kiểm thử chỉ xác nhận callback lỗi được gọi mà không xác nhận scheduler không có tác vụ, lỗi vĩnh viễn vẫn có thể bị retry ngoài ý muốn. Hãy kiểm tra cả số lần gọi và số tác vụ đã lên lịch.

## Kiểm thử trường hợp biên của chính sách

Ngoài luồng thành công và thất bại thông thường, hãy xem xét các trường hợp:

- `maxAttempts = 1`: không được lên lịch retry.
- `initialDelay = 0`: chính sách có cho phép retry ngay hay phải từ chối cấu hình?
- `maxDelay = initialDelay`: mọi lần retry đều có cùng mức chờ tối đa.
- `maxDelay < initialDelay`: cấu hình không hợp lệ và nên bị từ chối.
- `failedAttempt = 0` hoặc âm: tham số không hợp lệ.
- Số lần thất bại lớn: phép tính backoff không được tràn số hoặc tạo thời gian âm.
- Lỗi không thuộc loại retryable: dừng ngay.
- Lần cuối thành công: không lên lịch thêm retry.
- Lần cuối thất bại: chỉ báo lỗi cuối cùng một lần.

Có thể dùng kiểm thử tham số hóa để kiểm tra bảng khoảng chờ:

```java
import java.time.Duration;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class RetryBackoffTest {
    private final RetryPolicy policy = new RetryPolicy(
        6,
        Duration.ofMillis(100),
        Duration.ofMillis(500),
        error -> true
    );

    @ParameterizedTest
    @CsvSource({
        "1, 100",
        "2, 200",
        "3, 400",
        "4, 500",
        "5, 500",
        "6, 500"
    })
    void capsExponentialDelay(int failedAttempt, long expectedMillis) {
        assertEquals(
            Duration.ofMillis(expectedMillis),
            policy.delayAfterFailure(failedAttempt)
        );
    }
}
```

Kiểm thử tham số hóa tập trung vào phép tính. Các kiểm thử coordinator riêng xác nhận chính sách được áp dụng đúng khi thực thi tác vụ.

## Jitter và kiểm thử ngẫu nhiên có kiểm soát

Khi nhiều client cùng gặp sự cố, exponential backoff không có jitter có thể khiến tất cả retry cùng thời điểm. Jitter thêm độ ngẫu nhiên vào khoảng chờ để phân tán tải.

Một cách đơn giản là full jitter: trước khi áp dụng giới hạn, tính mức backoff tối đa `cap`, rồi chọn một giá trị ngẫu nhiên trong khoảng từ 0 đến `cap`. Để kiểm thử, không gọi bộ sinh số toàn cục trực tiếp. Tiêm một nguồn ngẫu nhiên hoặc một chiến lược jitter có thể điều khiển:

```java
@FunctionalInterface
interface JitterSource {
    double nextDouble();
}

final class FullJitter {
    private final JitterSource random;

    FullJitter(JitterSource random) {
        this.random = random;
    }

    Duration apply(Duration cap) {
        double sample = random.nextDouble();
        if (sample < 0.0 || sample >= 1.0) {
            throw new IllegalStateException("random sample must be in [0, 1)");
        }
        long upperBoundNanos = cap.toNanos();
        long delayNanos = (long) (sample * upperBoundNanos);
        return Duration.ofNanos(delayNanos);
    }
}
```

Trong kiểm thử, truyền `() -> 0.5` để kết quả luôn bằng một nửa mức cap. Với production, dùng nguồn ngẫu nhiên phù hợp. Ví dụ trên giả định `cap.toNanos()` không tràn; trong hệ thống cần hỗ trợ thời lượng rất lớn, nên tính toán bằng đơn vị và kiểu số có kiểm soát overflow.

Jitter là một chính sách riêng. Hãy kiểm tra riêng rằng kết quả không âm, nhỏ hơn cap và thay đổi theo nguồn được tiêm. Không kiểm tra một giá trị ngẫu nhiên cụ thể khi dùng nguồn thật; hãy kiểm soát nguồn trong unit test.

## Xử lý Retry-After và thời hạn tổng thể

Một số dịch vụ trả về gợi ý thời gian chờ, chẳng hạn header `Retry-After`. Nếu hợp đồng tích hợp yêu cầu tôn trọng gợi ý đó, hãy tách việc phân tích giá trị header khỏi scheduler và kiểm thử các trường hợp:

- Giá trị số giây hợp lệ.
- Ngày HTTP hợp lệ.
- Giá trị sai định dạng hoặc âm.
- Thời gian gợi ý vượt quá giới hạn hệ thống cho phép.
- Gợi ý của server kết hợp với giới hạn retry nội bộ.

Không nên để thời gian chờ từ server vượt qua deadline tổng thể của yêu cầu. Ví dụ, một tác vụ chỉ còn 300 ms trước deadline thì không nên lên lịch retry sau 10 giây nếu kết quả đó không còn giá trị. Cần quyết định chính sách: dừng ngay, dùng phần thời gian còn lại hoặc đưa công việc vào hàng đợi xử lý khác.

Deadline tổng thể khác với `maxAttempts`. Một tác vụ có thể chưa dùng hết số lần nhưng đã hết thời gian được phép. Ngược lại, tác vụ có thể hết số lần trước khi chạm deadline. Nếu hệ thống cần cả hai, kiểm thử riêng từng giới hạn và tình huống cả hai cùng xảy ra.

## Idempotency trước khi retry tác dụng phụ

Retry có thể lặp lại một thao tác đã thành công ở phía nhận nhưng phản hồi bị mất. Với thanh toán, gửi email, tạo đơn hoặc phát lệnh, cần cân nhắc idempotency:

- Dùng idempotency key ổn định cho cùng một yêu cầu nghiệp vụ.
- Lưu kết quả đã xử lý hoặc mã giao dịch để nhận diện yêu cầu trùng.
- Khi timeout không rõ kết quả, tra cứu trạng thái trước khi gửi lại nếu giao thức hỗ trợ.
- Phân biệt retry một thao tác an toàn với retry một thao tác có tác dụng phụ không thể lặp.
- Kiểm thử rằng cùng một key không tạo hai tác dụng phụ ngoài ý muốn.

Một kiểm thử retry tốt không chỉ đếm số lần gọi. Nó còn xác nhận việc gọi lại có an toàn và không làm sai trạng thái nghiệp vụ. Nếu phụ thuộc hỗ trợ idempotency, hãy đưa key vào dữ liệu kiểm thử và xác minh key không thay đổi qua các lần retry của cùng một yêu cầu.

## Những lỗi thường gặp

- **Nhầm maxAttempts với maxRetries:** số lần thực thi vượt giới hạn dự kiến. Ghi rõ lần đầu có được tính hay không và kiểm thử đúng tổng số lần gọi.
- **Retry mọi ngoại lệ:** lỗi dữ liệu hoặc quyền truy cập bị gọi lại vô ích. Phân loại lỗi tạm thời và lỗi vĩnh viễn.
- **Retry không giới hạn:** tác vụ chạy mãi và làm quá tải hệ thống. Đặt giới hạn số lần và thường cả deadline tổng thể.
- **Không có backoff:** các client retry dồn dập khi dịch vụ đang sự cố. Dùng fixed delay hoặc backoff phù hợp, cân nhắc jitter.
- **Khoảng chờ tăng không giới hạn:** tác vụ có thể chờ quá lâu hoặc phép tính tràn. Đặt `maxDelay` và kiểm tra trường hợp biên.
- **Dùng `Thread.sleep()` trong unit test:** suite chậm và chập chờn. Dùng scheduler ghi nhận và kích hoạt callback thủ công.
- **Chỉ kiểm tra kết quả cuối:** bỏ sót số lần gọi hoặc khoảng trì hoãn sai. Xác minh số attempt, số lịch và delay.
- **Không kiểm tra lỗi vĩnh viễn:** một lỗi không retryable vẫn có thể được lên lịch lại. Xác nhận scheduler không có tác vụ chờ.
- **Không kiểm tra khi hết giới hạn:** tác vụ có thể lên lịch thêm sau lần cuối. Xác nhận callback lỗi được gọi một lần và không còn retry.
- **Retry tác dụng phụ không idempotent:** thanh toán hoặc tạo đơn bị lặp. Dùng idempotency key và kiểm tra trạng thái trước khi gửi lại.
- **Bỏ qua deadline hoặc Retry-After:** retry xảy ra khi yêu cầu đã hết giá trị hoặc trái với hướng dẫn của dịch vụ. Kết hợp giới hạn thời gian với chính sách retry.
- **Dùng scheduler giả lập để kết luận timing production chính xác:** fake chỉ xác minh yêu cầu lập lịch và thứ tự callback. Kiểm thử adapter scheduler thật ở lớp tích hợp.

## Quy trình TDD cho retry và trì hoãn

Có thể phát triển cơ chế retry theo từng vòng nhỏ:

1. **Xác định hợp đồng:** quyết định loại lỗi được retry, cách đếm attempt, mức chờ và điều kiện dừng.
2. **Viết test cho giới hạn:** xác nhận `maxAttempts = 1` không retry và giới hạn lớn hơn không vượt tổng số lần cho phép.
3. **Red:** chạy kiểm thử và xác nhận chính sách hiện tại chưa đáp ứng.
4. **Green:** triển khai quyết định retry tối thiểu, chưa cần timer thật.
5. **Bổ sung backoff:** kiểm thử giá trị delay theo từng lần thất bại và mức cap.
6. **Tách scheduler:** tiêm cổng scheduler, dùng recording scheduler để xác minh delay và callback.
7. **Kiểm tra lỗi và thành công:** thử lỗi tạm thời, lỗi vĩnh viễn, thành công sau retry và thất bại hết giới hạn.
8. **Bổ sung rủi ro vận hành:** jitter, deadline, Retry-After, hủy và idempotency nếu thuộc yêu cầu.
9. **Refactor:** làm rõ tên `maxAttempts`, `failedAttempt`, `delayAfterFailure`; giữ chính sách độc lập với adapter thời gian.

Trong code review, hãy tìm vòng lặp retry không có giới hạn, `sleep()` trong logic nghiệp vụ, bắt lỗi quá rộng, delay không có cap và tác vụ có tác dụng phụ nhưng thiếu idempotency. Đây là những dấu hiệu thường dẫn đến sự cố khi dịch vụ bên ngoài không ổn định.

## Checklist rà soát

- [ ] Đã định nghĩa rõ `maxAttempts` có bao gồm lần gọi đầu tiên.
- [ ] Chỉ lỗi được phân loại là retryable mới được thử lại.
- [ ] Lỗi vĩnh viễn được báo ngay và không lên lịch retry.
- [ ] Khoảng trì hoãn được tính theo chính sách đã chọn.
- [ ] Backoff có giới hạn tối đa và xử lý trường hợp số học tràn.
- [ ] Jitter được kiểm soát bằng nguồn ngẫu nhiên có thể thay thế nếu sử dụng.
- [ ] Scheduler được tiêm qua giao diện để kiểm thử không cần chờ thời gian thật.
- [ ] Kiểm thử xác nhận cả số lần gọi, số lần lên lịch và khoảng trì hoãn.
- [ ] Khi hết giới hạn, lỗi cuối cùng được báo đúng một lần và không còn tác vụ retry.
- [ ] Tác vụ có tác dụng phụ có cơ chế idempotency phù hợp.
- [ ] Deadline tổng thể và Retry-After được xử lý nếu thuộc hợp đồng tích hợp.
- [ ] Executor/scheduler và tài nguyên nền được quản lý vòng đời đúng cách.
- [ ] Có kiểm thử tích hợp cho adapter scheduler hoặc dịch vụ bên ngoài khi cần.

## Kết luận

Kiểm thử retry cần chứng minh lỗi nào được thử lại, tổng số lần gọi không vượt giới hạn, khoảng trì hoãn tuân theo chính sách và hệ thống dừng đúng lúc. Tách `RetryPolicy` khỏi scheduler giúp kiểm tra backoff và giới hạn bằng JUnit 5 mà không chờ thời gian thật; scheduler ghi nhận cho phép kích hoạt callback theo ý muốn để kiểm tra luồng điều phối. Với lỗi tạm thời, backoff có cap và jitter có thể giảm tải; với tác dụng phụ, idempotency ngăn việc lặp thao tác gây sai trạng thái. Khi các quy tắc này được mô tả bằng ví dụ nhỏ trong TDD, cơ chế retry dễ hiểu, dễ kiểm soát và an toàn hơn khi dịch vụ gặp sự cố.
