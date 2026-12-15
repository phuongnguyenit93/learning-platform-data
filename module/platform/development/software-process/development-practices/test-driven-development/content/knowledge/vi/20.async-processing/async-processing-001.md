# Tách hành vi cần kiểm tra khỏi cơ chế lập lịch thực thi

Xử lý bất đồng bộ cho phép một công việc được đưa vào hàng đợi và thực thi sau, trên luồng hoặc tiến trình khác. Cách làm này hữu ích khi gửi thông báo, xử lý đơn hàng, chạy tác vụ nền hoặc gọi dịch vụ từ xa. Tuy nhiên, nếu kiểm thử phải chờ scheduler, executor hoặc đồng hồ hệ thống thực thi công việc, kết quả dễ phụ thuộc vào tốc độ máy, tải CI và thứ tự lập lịch. Những kiểm thử dùng `Thread.sleep()` thường chậm và chập chờn.

Một thiết kế dễ kiểm thử tách **hành vi nghiệp vụ** khỏi **cơ chế quyết định khi nào và ở đâu công việc chạy**. Logic xử lý một thông điệp có thể được gọi trực tiếp trong unit test. Thành phần điều phối nhận một `Executor` hoặc scheduler qua constructor để kiểm soát việc gửi công việc. Trong kiểm thử, dùng executor thủ công hoặc scheduler giả lập để quyết định chính xác khi nào chạy tác vụ. Ở môi trường thật, adapter mới kết nối với thread pool, hàng đợi hoặc bộ lập lịch thực tế.

Trong Test-Driven Development (TDD), cách tách này giúp kiểm thử bắt đầu từ một hành vi nhỏ và có kết quả xác định. Nhóm có thể xác minh logic bằng JUnit 5 mà không cần chờ luồng nền, rồi viết kiểm thử riêng cho việc gửi tác vụ, hoàn tất, lỗi, hủy hoặc tương tác với hạ tầng bất đồng bộ.

## Phân biệt hành vi với cơ chế thực thi

Một luồng xử lý bất đồng bộ thường có ít nhất ba trách nhiệm:

1. **Hành vi nghiệp vụ:** quyết định cần làm gì khi nhận dữ liệu, chẳng hạn xác nhận đơn hàng, tính phí hoặc tạo nội dung thông báo.
2. **Điều phối:** quyết định công việc được gửi đi, chạy lại, hủy hoặc hoàn tất như thế nào.
3. **Hạ tầng thực thi:** cung cấp thread pool, scheduler, message broker hoặc dịch vụ nền thực tế.

Nếu cả ba trách nhiệm nằm trong một phương thức, kiểm thử có thể phải khởi tạo executor thật chỉ để xác minh một quy tắc đơn giản. Khi đó, lỗi nghiệp vụ và lỗi lập lịch bị trộn lẫn; việc chẩn đoán cũng khó hơn.

Ví dụ, khi một đơn hàng được chấp nhận, hệ thống cần gửi email xác nhận. Quy tắc tạo nội dung email và quyết định người nhận là hành vi nghiệp vụ. Việc gửi công việc vào executor là điều phối. Thread pool và máy chủ email thuộc hạ tầng. Mỗi phần có thể được kiểm tra ở mức phù hợp.

| Phần cần kiểm tra | Câu hỏi | Cách kiểm thử thường phù hợp |
|---|---|---|
| Hành vi nghiệp vụ | Nội dung và quyết định có đúng không? | Gọi trực tiếp handler/service với dữ liệu cụ thể |
| Điều phối | Công việc có được gửi hoặc lên lịch đúng không? | Executor thủ công hoặc scheduler giả lập |
| Kết quả bất đồng bộ | Future hoàn tất hoặc báo lỗi đúng không? | Kiểm soát executor, chờ Future có giới hạn thời gian |
| Hạ tầng | Thread pool, broker hoặc adapter có kết nối đúng không? | Kiểm thử tích hợp với hạ tầng thật hoặc môi trường thử nghiệm |

Không phải mọi kiểm thử đều cần xác minh cả ba phần. Hãy bắt đầu từ mục đích của kiểm thử và chỉ đưa cơ chế lập lịch vào khi chính cơ chế đó là điều cần xác minh.

## Đưa logic xử lý vào handler có thể gọi trực tiếp

Giả sử ứng dụng nhận một yêu cầu gửi thông báo đơn hàng. Handler chứa hành vi cần thực hiện và không biết công việc được gọi từ luồng HTTP, executor hay consumer của message broker.

```java
public record OrderConfirmed(String orderId, String customerEmail) {}

public interface EmailGateway {
    void send(String recipient, String subject, String body);
}

public final class OrderConfirmationHandler {
    private final EmailGateway emailGateway;

    public OrderConfirmationHandler(EmailGateway emailGateway) {
        this.emailGateway = emailGateway;
    }

    public void handle(OrderConfirmed event) {
        if (event.orderId() == null || event.orderId().isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }
        if (event.customerEmail() == null || event.customerEmail().isBlank()) {
            throw new IllegalArgumentException("customerEmail is required");
        }

        String subject = "Xác nhận đơn hàng " + event.orderId();
        String body = "Đơn hàng " + event.orderId() + " đã được xác nhận.";
        emailGateway.send(event.customerEmail(), subject, body);
    }
}
```

Handler có thể được kiểm thử trực tiếp. Không cần tạo thread, chờ executor hoặc khởi động scheduler để xác minh nội dung email và dữ liệu gửi đi.

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class OrderConfirmationHandlerTest {
    @Test
    void sendsConfirmationToTheCustomer() {
        RecordingEmailGateway email = new RecordingEmailGateway();
        OrderConfirmationHandler handler = new OrderConfirmationHandler(email);

        handler.handle(new OrderConfirmed("order-42", "customer@example.test"));

        assertEquals(1, email.messages().size());
        assertEquals("customer@example.test", email.messages().get(0).recipient());
        assertEquals("Xác nhận đơn hàng order-42", email.messages().get(0).subject());
    }

    @Test
    void rejectsAnEventWithoutOrderId() {
        OrderConfirmationHandler handler =
            new OrderConfirmationHandler(new RecordingEmailGateway());

        assertThrows(
            IllegalArgumentException.class,
            () -> handler.handle(new OrderConfirmed(" ", "customer@example.test"))
        );
    }
}
```

`RecordingEmailGateway` là test double đơn giản ghi lại thông điệp để kiểm tra. Nó thay thế ranh giới gửi email; nó không giả lập executor. Nhờ vậy, kiểm thử xác minh đúng hành vi của handler mà không phụ thuộc dịch vụ email hoặc lịch chạy luồng.

## Tiêm Executor vào thành phần điều phối

Java cung cấp `Executor` để tách nơi gửi công việc khỏi cách công việc được thực thi. Một dispatcher có thể nhận executor qua constructor:

```java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

public final class AsyncOrderNotifier {
    private final OrderConfirmationHandler handler;
    private final Executor executor;

    public AsyncOrderNotifier(
        OrderConfirmationHandler handler,
        Executor executor
    ) {
        this.handler = Objects.requireNonNull(handler);
        this.executor = Objects.requireNonNull(executor);
    }

    public CompletableFuture<Void> dispatch(OrderConfirmed event) {
        return CompletableFuture.runAsync(() -> handler.handle(event), executor);
    }
}
```

Ở môi trường chạy thật, có thể truyền một `ExecutorService` được cấu hình với số luồng, hàng đợi và chính sách từ chối phù hợp. Ở kiểm thử, truyền một executor thủ công để giữ công việc cho đến khi test chủ động chạy.

```java
import java.util.ArrayDeque;
import java.util.Queue;
import java.util.concurrent.Executor;

final class ManualExecutor implements Executor {
    private final Queue<Runnable> tasks = new ArrayDeque<>();

    @Override
    public void execute(Runnable command) {
        tasks.add(command);
    }

    int queuedTaskCount() {
        return tasks.size();
    }

    void runNext() {
        Runnable task = tasks.poll();
        if (task == null) {
            throw new IllegalStateException("no task is queued");
        }
        task.run();
    }
}
```

`ManualExecutor` không tạo luồng mới. Nó chỉ lưu các `Runnable` và chạy một tác vụ khi kiểm thử gọi `runNext()`. Đây là công cụ kiểm soát thời điểm thực thi, giúp xác minh điều phối mà không phải đợi scheduler của hệ điều hành.

## Kiểm tra việc gửi và hoàn tất công việc một cách xác định

Với executor thủ công, kiểm thử có thể xác nhận rằng công việc đã được gửi nhưng chưa chạy, sau đó chủ động chạy và xác minh kết quả:

```java
import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class AsyncOrderNotifierTest {
    @Test
    void queuesNotificationAndCompletesAfterExecutorRunsIt() {
        ManualExecutor executor = new ManualExecutor();
        RecordingEmailGateway email = new RecordingEmailGateway();
        OrderConfirmationHandler handler = new OrderConfirmationHandler(email);
        AsyncOrderNotifier notifier = new AsyncOrderNotifier(handler, executor);

        CompletableFuture<Void> completion = notifier.dispatch(
            new OrderConfirmed("order-42", "customer@example.test")
        );

        assertEquals(1, executor.queuedTaskCount());
        assertFalse(completion.isDone());
        assertTrue(email.messages().isEmpty());

        executor.runNext();

        assertTrue(completion.isDone());
        completion.join();
        assertEquals(1, email.messages().size());
    }
}
```

Test chủ động kiểm soát thời điểm tác vụ chạy. Trước `runNext()`, future chưa hoàn tất và email chưa được gửi. Sau khi chạy tác vụ, future hoàn tất và gateway ghi nhận một thông điệp. Không cần `Thread.sleep()` hoặc phỏng đoán mất bao lâu để thread pool xử lý.

Executor thủ công chạy tác vụ trên chính luồng kiểm thử, nên nó không chứng minh rằng mã an toàn khi nhiều luồng truy cập đồng thời. Nó xác minh việc gửi công việc và hành vi khi tác vụ được thực thi. Các thuộc tính cạnh tranh, đồng bộ và thread safety cần kiểm thử riêng bằng công cụ phối hợp luồng hoặc kiểm thử tích hợp có kiểm soát.

## Dùng executor trực tiếp cho kiểm thử logic đồng bộ

Với một số trường hợp, có thể truyền `Runnable::run` làm executor:

```java
Executor directExecutor = Runnable::run;
AsyncOrderNotifier notifier = new AsyncOrderNotifier(handler, directExecutor);

CompletableFuture<Void> completion = notifier.dispatch(event);
completion.join();
```

Executor này chạy tác vụ ngay trên luồng gọi. Nó hữu ích khi muốn kiểm tra kết quả xử lý qua API bất đồng bộ mà không tạo thread. Tuy nhiên, do tác vụ chạy ngay, kiểm thử không thể chứng minh rằng dispatcher thực sự trì hoãn hoặc chạy công việc trên thread khác. Dùng `ManualExecutor` khi cần kiểm tra trạng thái trước và sau khi tác vụ được lấy khỏi hàng đợi.

Không nên thay mọi executor trong mọi kiểm thử bằng direct executor. Nếu hành vi cần xác minh phụ thuộc vào tính song song, thứ tự hoặc sự cô lập luồng, cần một kiểm thử riêng cho các đặc tính đó.

## Tách chính sách lập lịch khỏi bộ lập lịch thật

Với công việc chạy sau một khoảng trễ hoặc chạy lại theo lịch, hãy tách quyết định “khi nào cần chạy” khỏi cơ chế timer. Chính sách có thể tính thời gian chờ bằng một hàm thuần, còn scheduler nhận yêu cầu và thực thi sau.

Ví dụ, chính sách retry theo cấp số nhân có thể tính thời gian chờ mà không cần tạo timer:

```java
import java.time.Duration;

public final class RetryDelayPolicy {
    private final Duration initialDelay;
    private final Duration maximumDelay;

    public RetryDelayPolicy(Duration initialDelay, Duration maximumDelay) {
        if (initialDelay.isNegative() || initialDelay.isZero()) {
            throw new IllegalArgumentException("initialDelay must be positive");
        }
        if (maximumDelay.compareTo(initialDelay) < 0) {
            throw new IllegalArgumentException("maximumDelay is too small");
        }
        this.initialDelay = initialDelay;
        this.maximumDelay = maximumDelay;
    }

    public Duration delayForAttempt(int attempt) {
        if (attempt < 1) {
            throw new IllegalArgumentException("attempt must be at least one");
        }

        long multiplier = 1L << Math.min(attempt - 1, 30);
        Duration calculated = initialDelay.multipliedBy(multiplier);
        return calculated.compareTo(maximumDelay) > 0
            ? maximumDelay
            : calculated;
    }
}
```

Kiểm thử chính sách chỉ cần các đầu vào và kết quả:

```java
import java.time.Duration;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class RetryDelayPolicyTest {
    private final RetryDelayPolicy policy = new RetryDelayPolicy(
        Duration.ofSeconds(2), Duration.ofSeconds(10)
    );

    @Test
    void increasesDelayAndCapsItAtMaximum() {
        assertEquals(Duration.ofSeconds(2), policy.delayForAttempt(1));
        assertEquals(Duration.ofSeconds(4), policy.delayForAttempt(2));
        assertEquals(Duration.ofSeconds(8), policy.delayForAttempt(3));
        assertEquals(Duration.ofSeconds(10), policy.delayForAttempt(4));
    }

    @Test
    void rejectsAttemptNumbersBelowOne() {
        assertThrows(IllegalArgumentException.class,
            () -> policy.delayForAttempt(0));
    }
}
```

Ở đây không có scheduler nào được khởi động. Kiểm thử chỉ bảo vệ quy tắc tính delay. Lưu ý rằng chính sách retry thực tế có thể cần jitter để tránh nhiều client thử lại cùng lúc; nếu có jitter, hãy tiêm nguồn ngẫu nhiên có seed hoặc abstraction sinh giá trị để kiểm thử vẫn xác định.

## Kiểm thử scheduler bằng giao diện thay thế

Khi cần xác minh công việc được lên lịch với độ trễ cụ thể, hãy định nghĩa một cổng nhỏ:

```java
import java.time.Duration;

public interface TaskScheduler {
    ScheduledTask schedule(Duration delay, Runnable task);
}

public interface ScheduledTask {
    boolean cancel();
    boolean isCancelled();
}
```

Adapter production có thể triển khai cổng bằng `ScheduledExecutorService`. Trong kiểm thử, dùng scheduler ghi lại độ trễ và tác vụ, sau đó cho chạy thủ công:

```java
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;

final class RecordingScheduler implements TaskScheduler {
    record Entry(Duration delay, Runnable task, ManualScheduledTask handle) {}

    private final List<Entry> entries = new ArrayList<>();

    @Override
    public ScheduledTask schedule(Duration delay, Runnable task) {
        ManualScheduledTask handle = new ManualScheduledTask();
        entries.add(new Entry(delay, task, handle));
        return handle;
    }

    List<Entry> entries() {
        return List.copyOf(entries);
    }

    void runEntry(int index) {
        Entry entry = entries.get(index);
        if (!entry.handle().isCancelled()) {
            entry.task().run();
        }
    }
}

final class ManualScheduledTask implements ScheduledTask {
    private boolean cancelled;

    @Override
    public boolean cancel() {
        if (cancelled) {
            return false;
        }
        cancelled = true;
        return true;
    }

    @Override
    public boolean isCancelled() {
        return cancelled;
    }
}
```

Scheduler giả lập không đo thời gian thực. Nó lưu delay và callback, cho phép kiểm thử gọi callback đúng lúc mong muốn. Ví dụ, một thành phần lên lịch retry có thể được kiểm tra rằng lần thử thứ hai được đặt sau bốn giây và callback không chạy trước khi test yêu cầu.

Nếu cần kiểm tra rằng tác vụ thực sự được kích hoạt sau một khoảng thời gian theo đồng hồ, có thể xây dựng fake scheduler có khái niệm thời gian ảo và phương thức `advanceBy(Duration)`. Cần bảo đảm scheduler giả lập xử lý đúng thứ tự các tác vụ có cùng thời điểm, hủy tác vụ và tác vụ được lên lịch trong lúc đang chạy. Không nên tự viết một bộ scheduler lớn nếu thư viện kiểm thử hiện có đã cung cấp virtual time.

## Kiểm thử CompletableFuture và xử lý lỗi

Khi API trả về `CompletableFuture`, cần xác định hợp đồng hoàn tất:

- Future hoàn tất bình thường khi công việc thành công.
- Future hoàn tất ngoại lệ khi handler ném lỗi.
- Việc hủy có được truyền tới công việc hay chỉ hủy việc chờ kết quả?
- Lỗi được chuyển đổi hay giữ nguyên loại ngoại lệ?
- Có retry hay không, và retry thuộc trách nhiệm của thành phần nào?

Với executor thủ công, có thể kiểm tra lỗi mà không tạo thread:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class AsyncFailureTest {
    @Test
    void completesFutureExceptionallyWhenHandlerFails() {
        ManualExecutor executor = new ManualExecutor();
        OrderConfirmationHandler failingHandler = new OrderConfirmationHandler(
            new FailingEmailGateway()
        );
        AsyncOrderNotifier notifier = new AsyncOrderNotifier(failingHandler, executor);

        CompletableFuture<Void> completion = notifier.dispatch(
            new OrderConfirmed("order-42", "customer@example.test")
        );
        executor.runNext();

        CompletionException error = assertThrows(
            CompletionException.class,
            completion::join
        );
        assertEquals("email provider unavailable", error.getCause().getMessage());
    }
}
```

`FailingEmailGateway` là test double ném ngoại lệ theo kịch bản. Trong dự án thực tế, có thể xác minh kiểu ngoại lệ miền hoặc mã lỗi ổn định thay vì so sánh nguyên văn thông điệp nếu thông điệp không thuộc hợp đồng.

Khi chờ một future được thực thi bởi executor thật, hãy dùng thời hạn chờ để test không treo vô hạn:

```java
completion.get(2, java.util.concurrent.TimeUnit.SECONDS);
```

Thời hạn này là giới hạn bảo vệ kiểm thử, không nên dùng để khẳng định chính xác scheduler phải chạy sau một số mili giây. Không so sánh thời gian thực thi với một giá trị quá chặt vì tải máy và CI có thể thay đổi.

## Kiểm thử đồng thời khác với kiểm thử lập lịch

Executor thủ công giúp kiểm soát thứ tự chạy, nhưng không tạo cạnh tranh thực sự giữa nhiều thread. Nếu mục tiêu là phát hiện race condition, deadlock hoặc lỗi đồng bộ, cần kiểm thử đồng thời có chủ đích.

Một số công cụ phối hợp hữu ích trong Java:

- `CountDownLatch` để đợi một hoặc nhiều tác vụ đạt tới một điểm xác định.
- `CyclicBarrier` hoặc `Phaser` để đồng bộ nhiều luồng ở các pha.
- `Future.get(timeout, unit)` để chờ kết quả với giới hạn.
- `@Timeout` của JUnit 5 để bảo vệ test khỏi chạy vô hạn.
- `ExecutorService` có kích thước luồng được kiểm soát để tạo tình huống cạnh tranh.

Ví dụ, dùng latch để xác nhận tác vụ đã vào vùng xử lý:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;

class WorkerExecutionTest {
    @Test
    void workerSignalsWhenItReachesTheProcessingPoint() throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch started = new CountDownLatch(1);

        try {
            executor.submit(started::countDown);

            assertTrue(started.await(2, TimeUnit.SECONDS));
        } finally {
            executor.shutdownNow();
        }
    }
}
```

Timeout ở đây chỉ giới hạn thời gian chờ để phát hiện lỗi treo. Nó không thay thế đồng bộ hóa. Tránh dùng `Thread.sleep()` để hy vọng một thread đã chạy đến một trạng thái nhất định; dùng latch, barrier hoặc tín hiệu đồng bộ thể hiện trực tiếp điểm cần chờ.

Với các lỗi cạnh tranh khó tái hiện, công cụ như jcstress có thể phù hợp hơn một unit test thông thường. Không nên kỳ vọng một vài lần chạy JUnit chứng minh được chương trình không có race condition.

## Kiểm thử hủy, retry và thứ tự tác vụ

Các hành vi điều phối cũng có thể là một phần hợp đồng. Hãy kiểm tra riêng từng quy tắc:

**Hủy trước khi chạy:** sau khi gọi cancel, callback chưa được thực thi. Scheduler giả lập có thể lưu handle và cho test gọi callback để xác minh nó bị bỏ qua.

**Retry sau lỗi:** khi handler thất bại, thành phần điều phối có lên lịch lần thử tiếp theo với delay đúng không? Chính sách tính delay nên được kiểm tra độc lập với scheduler.

**Giới hạn số lần thử:** khi đã đạt số lần tối đa, hệ thống có dừng retry và báo lỗi cuối cùng không?

**Thứ tự:** nếu yêu cầu quy định các tác vụ phải theo thứ tự, hãy xác minh tại ranh giới được cam kết. Đừng mặc định executor thread pool bảo đảm thứ tự hoàn tất chỉ vì tác vụ được gửi theo thứ tự.

**Chống xử lý lặp:** nếu message broker có thể giao lại thông điệp, hãy kiểm tra tính idempotent của handler hoặc cơ chế deduplication. Việc gửi cùng thông điệp hai lần không nên tạo hai tác dụng phụ nếu hợp đồng yêu cầu xử lý đúng một lần ở mức nghiệp vụ.

Không gom tất cả các tình huống này vào một kiểm thử lớn. Mỗi kiểm thử nên có một mục tiêu rõ để khi thất bại, nhóm biết quy tắc điều phối nào đang sai.

## Phân biệt kiểm thử handler, dispatcher và adapter

Một cấu trúc kiểm thử thực tế có thể gồm:

| Thành phần | Phụ thuộc trong test | Điều cần xác minh |
|---|---|---|
| Handler nghiệp vụ | Gateway fake/spy hoặc đối tượng miền thật | Quyết định nghiệp vụ, dữ liệu gửi đi, validation |
| Dispatcher | Manual executor | Tác vụ được gửi, chưa chạy trước khi được kích hoạt, future hoàn tất đúng |
| Retry coordinator | Recording scheduler và policy thật | Số lần thử, delay, hủy và giới hạn retry |
| Adapter executor/scheduler | Executor hoặc scheduler được cấu hình cho test | Kết nối đúng với API hạ tầng, vòng đời và shutdown |
| Luồng tích hợp | Broker hoặc runtime thật trong môi trường thử nghiệm | Serialization, delivery, ack/retry và cấu hình tích hợp |

Phân lớp này giữ phần lớn kiểm thử nhanh, trong khi vẫn có bằng chứng cho những rủi ro chỉ xuất hiện ở hạ tầng thật.

## Những lỗi thường gặp

- **Dùng `Thread.sleep()` để chờ tác vụ:** kiểm thử chậm và không ổn định. Dùng executor/scheduler điều khiển được hoặc tín hiệu đồng bộ.
- **Đặt logic nghiệp vụ bên trong lambda khó gọi trực tiếp:** kiểm thử phải chạy toàn bộ cơ chế bất đồng bộ chỉ để xác minh một quy tắc. Tách handler hoặc service có thể gọi trực tiếp.
- **Dùng executor trực tiếp rồi kết luận đã kiểm thử concurrency:** `Runnable::run` chạy đồng bộ trên luồng gọi. Nó không chứng minh an toàn đa luồng.
- **Chỉ kiểm tra `isDone()` mà không kiểm tra kết quả:** future có thể hoàn tất ngoại lệ hoặc hoàn tất với dữ liệu sai. Xác minh kết quả hoặc nguyên nhân lỗi.
- **Chờ future vô thời hạn:** lỗi điều phối làm bộ test treo. Dùng timeout cho thao tác chờ và chẩn đoán nguyên nhân.
- **Giả định thứ tự hoàn tất giống thứ tự gửi:** thread pool có thể chạy song song. Chỉ kiểm tra thứ tự nếu hợp đồng quy định và thiết kế bảo đảm điều đó.
- **Trộn retry policy với timer:** kiểm thử phải chờ thời gian thật để xác minh phép tính delay. Tách chính sách thành hàm thuần và scheduler thành adapter.
- **Không kiểm tra ngoại lệ trong tác vụ nền:** lỗi có thể bị nuốt hoặc không truyền tới Future. Xác định rõ nơi ghi nhận và chuyển lỗi.
- **Không dọn executor:** thread nền còn sống khiến test suite không kết thúc hoặc ảnh hưởng test khác. Đóng `ExecutorService` trong `finally` hoặc lifecycle hook.
- **Dùng test double cho mọi thứ:** fake scheduler có thể che giấu lỗi cấu hình adapter thật. Bổ sung integration test cho ranh giới hạ tầng quan trọng.
- **Kiểm tra chi tiết thread thay vì hành vi:** tên thread hoặc số thread thường không thuộc hợp đồng nghiệp vụ. Chỉ kiểm tra chúng khi yêu cầu vận hành thực sự cần.

## Quy trình TDD cho xử lý bất đồng bộ

Có thể phát triển một luồng bất đồng bộ theo nhịp sau:

1. **Chọn hành vi nghiệp vụ:** xác định đầu vào, quyết định và kết quả cần bảo vệ.
2. **Viết kiểm thử handler:** gọi trực tiếp logic và dùng gateway fake để xác minh hành vi.
3. **Red rồi Green:** triển khai tối thiểu cho handler cho đến khi kiểm thử đạt.
4. **Tách điều phối:** tạo dispatcher nhận `Executor` hoặc scheduler qua constructor.
5. **Viết kiểm thử điều phối:** dùng manual executor hoặc recording scheduler để xác minh việc gửi và kích hoạt tác vụ.
6. **Kiểm tra kết quả bất đồng bộ:** xác minh Future thành công, lỗi hoặc hủy theo hợp đồng.
7. **Kiểm thử hạ tầng cần thiết:** dùng executor, broker hoặc scheduler thật trong integration test có phạm vi rõ.
8. **Refactor và dọn tài nguyên:** giữ logic độc lập với cơ chế lập lịch, đóng executor và xóa trạng thái thử nghiệm.

Khi đọc một kiểm thử bất đồng bộ, hãy tự hỏi: nó đang xác minh quy tắc nghiệp vụ, việc gửi tác vụ, kết quả Future hay hành vi của hạ tầng? Nếu một kiểm thử cố gắng trả lời tất cả cùng lúc, hãy xem xét tách thành các kiểm thử nhỏ hơn.

## Checklist rà soát

- [ ] Logic nghiệp vụ có thể được gọi trực tiếp mà không cần khởi động executor hoặc scheduler.
- [ ] Thành phần điều phối nhận executor/scheduler qua constructor hoặc tham số.
- [ ] Unit test dùng executor hoặc scheduler điều khiển được khi cần xác minh việc gửi và thời điểm chạy.
- [ ] Kiểm thử không dùng `Thread.sleep()` để đoán thời điểm tác vụ hoàn tất.
- [ ] Future được kiểm tra cả kết quả thành công và lỗi theo hợp đồng.
- [ ] Các thao tác chờ có timeout để tránh treo suite.
- [ ] Kiểm thử đồng thời dùng latch/barrier hoặc công cụ phù hợp, không nhầm với executor chạy trực tiếp.
- [ ] Retry, hủy, thứ tự và idempotency được kiểm tra nếu là yêu cầu của hệ thống.
- [ ] Executor, scheduler và tài nguyên nền được dọn đúng vòng đời.
- [ ] Có integration test cho những đặc tính không thể chứng minh bằng test double.

## Kết luận

Tách hành vi cần kiểm tra khỏi cơ chế lập lịch giúp kiểm thử bất đồng bộ nhanh và xác định. Đưa logic nghiệp vụ vào handler có thể gọi trực tiếp, tiêm `Executor` hoặc scheduler vào thành phần điều phối, rồi dùng executor thủ công và scheduler giả lập để kiểm soát thời điểm chạy. Dùng Future để xác minh kết quả và lỗi, latch hoặc barrier khi cần kiểm tra đồng thời, đồng thời dành integration test cho hạ tầng thật. Trong TDD, mỗi lớp kiểm thử nên bảo vệ một hợp đồng rõ ràng; nhờ vậy nhóm có thể thay đổi cơ chế thực thi mà vẫn giữ hành vi nghiệp vụ ổn định.
