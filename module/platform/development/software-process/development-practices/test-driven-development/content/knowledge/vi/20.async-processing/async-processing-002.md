# Kiểm soát executor, scheduler hoặc đồng hồ thử nghiệm khi có thể

Kiểm thử mã bất đồng bộ thường khó ổn định vì kết quả phụ thuộc vào thời điểm một tác vụ được chạy, thứ tự các tác vụ, thời gian hệ thống hoặc lịch hẹn trong tương lai. Nếu test phải chờ bằng `Thread.sleep()`, nó có thể chạy chậm và vẫn thất bại ngẫu nhiên trên máy có tải cao. Trong Test-Driven Development (TDD), cách tốt hơn là đưa cơ chế thực thi và thời gian qua các phụ thuộc có thể điều khiển, để test chủ động quyết định khi nào tác vụ chạy và thời điểm hiện tại là lúc nào.

Với module **Thực hành Test-Driven Development theo chu trình Red–Green–Refactor**, kiểm soát `Executor`, scheduler và `Clock` giúp kiểm thử bất đồng bộ nhanh, xác định và có thể lặp lại. Bài viết hướng dẫn cách tiêm phụ thuộc, dùng executor chạy trực tiếp hoặc executor xếp hàng trong unit test, xây scheduler thủ công cho thời gian ảo, cố định đồng hồ bằng `Clock.fixed`, và dùng latch/timeout khi thực sự cần kiểm tra hành vi đa luồng.

## Vì sao thời gian và lịch thực thi cần được kiểm soát?

Một đoạn mã có thể phụ thuộc vào nhiều yếu tố ngoài logic nghiệp vụ:

- **Executor:** quyết định tác vụ được chạy trên luồng nào và khi nào worker nhận tác vụ.
- **Scheduler:** quyết định một tác vụ được thực hiện sau một khoảng trễ hoặc theo lịch định kỳ.
- **Clock:** cung cấp thời điểm hiện tại để kiểm tra hạn dùng, thời hạn, thời gian chờ hoặc ngày nghiệp vụ.
- **Concurrency:** nhiều tác vụ có thể chạy cùng lúc, hoàn tất theo thứ tự khác với thứ tự gửi hoặc tranh chấp cùng một trạng thái.

Nếu test dùng executor thật, scheduler thật và đồng hồ hệ thống, kết quả có thể thay đổi theo tốc độ máy, tải CI, múi giờ hoặc thời điểm chạy. Test có thể cần chờ nhiều giây chỉ để kiểm tra một nhánh logic. Khi thay các yếu tố này bằng phụ thuộc có thể điều khiển, test có thể chạy tác vụ ngay lập tức, chạy từng tác vụ theo lệnh hoặc chuyển đồng hồ đến một thời điểm xác định.

Mục tiêu không phải giả lập mọi đặc tính của hệ điều hành. Hãy kiểm soát những yếu tố thời gian và lập lịch có ảnh hưởng đến hành vi đang kiểm thử; dành một số integration test hoặc concurrency test riêng để xác nhận ứng dụng hoạt động đúng với executor và scheduler thật.

## Tiêm Executor thay vì tạo luồng bên trong thành phần

`Executor` là abstraction đơn giản của Java để nhận một `Runnable` và quyết định cách thực thi nó. Thành phần nên nhận `Executor` qua constructor thay vì tự gọi `Executors.newFixedThreadPool(...)` hoặc dựa ngầm vào `ForkJoinPool.commonPool()`.

Ví dụ một service xử lý báo cáo bất đồng bộ:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

record Report(String id, String content) {}

interface ReportRepository {
    Report load(String reportId);
}

final class ReportService {
    private final ReportRepository reports;
    private final Executor executor;

    ReportService(ReportRepository reports, Executor executor) {
        this.reports = reports;
        this.executor = executor;
    }

    CompletableFuture<Report> loadAsync(String reportId) {
        return CompletableFuture.supplyAsync(
                () -> reports.load(reportId), executor);
    }
}
```

`ReportService` chỉ biết nó cần một executor. Ứng dụng có thể truyền thread pool dùng trong production; unit test có thể truyền executor chạy trực tiếp hoặc executor xếp hàng. Repository cũng là phụ thuộc riêng để test điều khiển dữ liệu trả về.

### Dùng direct executor cho logic hoàn tất bất đồng bộ

Với những test chỉ cần kiểm tra kết quả của một pipeline `CompletableFuture`, có thể dùng executor chạy tác vụ ngay trên luồng gọi:

```java
import java.util.concurrent.Executor;

final class DirectExecutor implements Executor {
    @Override
    public void execute(Runnable command) {
        command.run();
    }
}
```

JUnit 5 test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class ReportServiceTest {
    @Test
    void returnsReportLoadedByRepository() {
        ReportRepository repository = id -> new Report(id, "ready");
        var service = new ReportService(repository, new DirectExecutor());

        Report result = service.loadAsync("R-42").join();

        assertEquals(new Report("R-42", "ready"), result);
    }
}
```

Direct executor giúp kiểm thử kết quả mà không cần tạo thread hoặc chờ scheduler. Tuy nhiên, nó thực thi đồng bộ: `loadAsync` có thể hoàn tất trước khi trả về `CompletableFuture`. Vì vậy, direct executor **không kiểm tra** việc chuyển luồng, chạy song song, visibility giữa các thread hoặc race condition. Chỉ dùng nó khi mục tiêu là logic của pipeline và cách xử lý kết quả.

### Dùng queued executor để quyết định lúc tác vụ chạy

Nếu cần xác nhận tác vụ đã được gửi đi nhưng chưa được thực thi, dùng executor giữ các `Runnable` trong hàng đợi. Test sẽ gọi `runNext()` hoặc `runAll()` để cho phép tác vụ chạy theo đúng thời điểm mong muốn.

```java
import java.util.ArrayDeque;
import java.util.Queue;
import java.util.concurrent.Executor;

final class QueuedExecutor implements Executor {
    private final Queue<Runnable> tasks = new ArrayDeque<>();

    @Override
    public void execute(Runnable command) {
        tasks.add(command);
    }

    boolean hasTasks() {
        return !tasks.isEmpty();
    }

    void runNext() {
        Runnable task = tasks.poll();
        if (task == null) {
            throw new IllegalStateException("no queued task");
        }
        task.run();
    }

    void runAll() {
        while (hasTasks()) {
            runNext();
        }
    }
}
```

Test có thể quan sát trạng thái trước và sau khi tác vụ được chạy:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class QueuedReportServiceTest {
    @Test
    void completesOnlyAfterExecutorRunsQueuedWork() {
        var executor = new QueuedExecutor();
        ReportRepository repository = id -> new Report(id, "generated");
        var service = new ReportService(repository, executor);

        var result = service.loadAsync("R-43");

        assertFalse(result.isDone());
        assertTrue(executor.hasTasks());

        executor.runNext();

        assertTrue(result.isDone());
        assertEquals(new Report("R-43", "generated"), result.join());
    }
}
```

Queued executor rất hữu ích để kiểm tra việc gửi tác vụ, thứ tự xử lý tuần tự hoặc trạng thái trước/sau khi công việc được thực thi. Nó không mô phỏng thread pool thực, giới hạn số worker, khả năng tranh chấp hoặc memory visibility. Nếu những đặc tính đó thuộc yêu cầu, cần kiểm thử với executor thật ở một test riêng.

## Đưa scheduler qua một port có thể thay thế

`ScheduledExecutorService` hỗ trợ chạy tác vụ sau một khoảng trễ hoặc lặp theo chu kỳ. Nếu thành phần tự tạo scheduler, test sẽ khó điều khiển thời điểm tác vụ được kích hoạt. Có thể định nghĩa một abstraction nhỏ theo nhu cầu ứng dụng:

```java
import java.time.Duration;

interface Cancellable {
    boolean cancel();
}

interface TaskScheduler {
    Cancellable schedule(Duration delay, Runnable task);
}
```

Adapter production triển khai port bằng `ScheduledExecutorService`:

```java
import java.time.Duration;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

final class ExecutorTaskScheduler implements TaskScheduler {
    private final ScheduledExecutorService executor;

    ExecutorTaskScheduler(ScheduledExecutorService executor) {
        this.executor = executor;
    }

    @Override
    public Cancellable schedule(Duration delay, Runnable task) {
        if (delay.isNegative()) {
            throw new IllegalArgumentException("delay must not be negative");
        }
        var future = executor.schedule(task, delay.toNanos(), TimeUnit.NANOSECONDS);
        return () -> future.cancel(false);
    }
}
```

Ứng dụng có thể quản lý vòng đời `ScheduledExecutorService` ở composition root hoặc dependency injection container. `ExecutorTaskScheduler` nhận scheduler được quản lý từ bên ngoài; nó không tự đóng executor dùng chung. Điều này tránh việc một thành phần vô tình tắt scheduler mà các thành phần khác vẫn cần.

## Tạo manual scheduler cho test

Một manual scheduler giữ các tác vụ cùng thời điểm đến hạn. Test chủ động tiến thời gian ảo bằng `advanceBy(...)`; scheduler chạy những tác vụ đã đến hạn theo thứ tự. Không cần đợi đồng hồ thực hoặc gọi `Thread.sleep()`.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

final class ManualTaskScheduler implements TaskScheduler {
    private static final class Entry {
        private final Instant dueAt;
        private final Runnable task;
        private boolean cancelled;
        private boolean completed;

        private Entry(Instant dueAt, Runnable task) {
            this.dueAt = dueAt;
            this.task = task;
        }
    }

    private Instant now;
    private final List<Entry> entries = new ArrayList<>();

    ManualTaskScheduler(Instant initialTime) {
        this.now = initialTime;
    }

    @Override
    public Cancellable schedule(Duration delay, Runnable task) {
        if (delay.isNegative()) {
            throw new IllegalArgumentException("delay must not be negative");
        }
        var entry = new Entry(now.plus(delay), task);
        entries.add(entry);
        return () -> {
            if (entry.cancelled || entry.completed) {
                return false;
            }
            entry.cancelled = true;
            return true;
        };
    }

    void advanceBy(Duration amount) {
        if (amount.isNegative()) {
            throw new IllegalArgumentException("amount must not be negative");
        }
        Instant targetTime = now.plus(amount);

        while (true) {
            Entry next = entries.stream()
                    .filter(entry -> !entry.cancelled && !entry.completed)
                    .filter(entry -> !entry.dueAt.isAfter(targetTime))
                    .min(Comparator.comparing(entry -> entry.dueAt))
                    .orElse(null);
            if (next == null) {
                now = targetTime;
                return;
            }
            now = next.dueAt;
            next.completed = true;
            next.task.run();
        }
    }

    int pendingTaskCount() {
        return (int) entries.stream()
                .filter(entry -> !entry.cancelled && !entry.completed)
                .count();
    }
}
```

Manual scheduler này chỉ hỗ trợ tác vụ một lần, đủ cho ví dụ và test lịch hẹn đơn giản. Nếu ứng dụng cần tác vụ lặp, cần mở rộng hợp đồng và fake để mô tả chu kỳ, chính sách bỏ lỡ tick, hủy tác vụ và xử lý lỗi. Không nên giả định một fake nhỏ mô phỏng đầy đủ mọi ngữ nghĩa của `ScheduledExecutorService`.

### Kiểm thử tác vụ chỉ chạy khi đến hạn

Ví dụ service lên lịch gửi lời nhắc:

```java
import java.time.Duration;

record Reminder(String id, String message) {}

interface ReminderSender {
    void send(Reminder reminder);
}

final class ReminderService {
    private final TaskScheduler scheduler;
    private final ReminderSender sender;

    ReminderService(TaskScheduler scheduler, ReminderSender sender) {
        this.scheduler = scheduler;
        this.sender = sender;
    }

    Cancellable remindLater(Reminder reminder, Duration delay) {
        return scheduler.schedule(delay, () -> sender.send(reminder));
    }
}
```

Test dùng manual scheduler và sender ghi nhận lời nhắc:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class ReminderServiceTest {
    @Test
    void sendsReminderWhenScheduledDelayHasElapsed() {
        var scheduler = new ManualTaskScheduler(Instant.parse("2026-05-01T09:00:00Z"));
        var sent = new ArrayList<Reminder>();
        ReminderSender sender = sent::add;
        var service = new ReminderService(scheduler, sender);
        var reminder = new Reminder("REM-7", "Review the order");

        service.remindLater(reminder, Duration.ofMinutes(10));

        assertTrue(sent.isEmpty());
        assertEquals(1, scheduler.pendingTaskCount());

        scheduler.advanceBy(Duration.ofMinutes(9));
        assertTrue(sent.isEmpty());

        scheduler.advanceBy(Duration.ofMinutes(1));
        assertEquals(List.of(reminder), sent);
        assertEquals(0, scheduler.pendingTaskCount());
    }
}
```

Test chạy tức thì dù mô phỏng khoảng thời gian mười phút. Nó kiểm tra hợp đồng của service: lời nhắc chưa được gửi trước hạn và được gửi khi scheduler được tiến đến thời điểm đến hạn. Test không đo độ chính xác thời gian của hệ điều hành; điều đó thuộc trách nhiệm của adapter production và có thể được kiểm tra ở mức tích hợp khi cần.

### Kiểm thử hủy tác vụ

Hợp đồng hủy cũng cần được kiểm tra nếu người dùng có thể hủy lời nhắc:

```java
@Test
void doesNotSendReminderAfterCancellation() {
    var scheduler = new ManualTaskScheduler(Instant.parse("2026-05-01T09:00:00Z"));
    var sent = new ArrayList<Reminder>();
    var service = new ReminderService(scheduler, sent::add);
    var reminder = new Reminder("REM-8", "Check payment");

    Cancellable scheduled = service.remindLater(reminder, Duration.ofMinutes(5));

    assertTrue(scheduled.cancel());
    scheduler.advanceBy(Duration.ofMinutes(5));

    assertTrue(sent.isEmpty());
    assertEquals(0, scheduler.pendingTaskCount());
}
```

Việc `cancel()` trả về `true` chỉ cho biết manual scheduler đã nhận yêu cầu hủy trước khi tác vụ hoàn tất. Với scheduler thật, một tác vụ có thể đã bắt đầu chạy trước khi hủy; `cancel(false)` không ngắt tác vụ đang chạy. Nếu ứng dụng cần bảo đảm mạnh hơn, phải thiết kế cơ chế phối hợp hoặc token hủy trong chính tác vụ và kiểm thử điều kiện tranh chấp tương ứng.

## Tiêm Clock để kiểm thử logic phụ thuộc thời điểm

Không gọi `Instant.now()` hoặc `LocalDate.now()` trực tiếp ở nhiều nơi trong logic nghiệp vụ. Thay vào đó, nhận `Clock` từ bên ngoài và dùng `clock.instant()`, `LocalDate.now(clock)` hoặc `ZonedDateTime.now(clock)`. Trong production, truyền `Clock.systemUTC()` hoặc clock theo múi giờ nghiệp vụ; trong test, dùng `Clock.fixed(...)`.

Ví dụ kiểm tra thời hạn truy cập:

```java
import java.time.Clock;
import java.time.Instant;

final class TrialAccess {
    private final Clock clock;

    TrialAccess(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}
```

JUnit 5 test cố định thời điểm:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class TrialAccessTest {
    private static final Instant NOW = Instant.parse("2026-05-01T09:00:00Z");

    @Test
    void remainsActiveBeforeExpiration() {
        var access = new TrialAccess(Clock.fixed(NOW, ZoneOffset.UTC));

        assertFalse(access.isExpired(NOW.plusSeconds(1)));
    }

    @Test
    void expiresAtTheExactBoundary() {
        var access = new TrialAccess(Clock.fixed(NOW, ZoneOffset.UTC));

        assertTrue(access.isExpired(NOW));
    }

    @Test
    void isExpiredAfterTheDeadline() {
        var access = new TrialAccess(Clock.fixed(NOW, ZoneOffset.UTC));

        assertTrue(access.isExpired(NOW.minusSeconds(1)));
    }
}
```

`Clock.fixed` làm cho mỗi test nhìn thấy cùng một thời điểm, bất kể test chạy lúc nào. Test cũng làm rõ chính sách tại ranh giới: ví dụ này xem quyền truy cập hết hạn ngay tại thời điểm `expiresAt`. Nếu nghiệp vụ yêu cầu còn hiệu lực đúng tại thời điểm đó, hãy đổi điều kiện và viết test thể hiện rõ quy tắc.

### Kiểm thử ngày và múi giờ

Nếu logic dựa vào ngày lịch, cần quyết định múi giờ nghiệp vụ. `LocalDate.now()` không tham số dùng múi giờ mặc định của máy, nên cùng một test có thể cho kết quả khác trên laptop và CI. Dùng `LocalDate.now(clock)` và tạo clock với `ZoneId` rõ ràng:

```java
import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneId;

final class BillingPeriod {
    private final Clock clock;

    BillingPeriod(Clock clock) {
        this.clock = clock;
    }

    LocalDate currentBillingDate() {
        return LocalDate.now(clock);
    }
}

var billingClock = Clock.fixed(
        Instant.parse("2026-05-01T00:30:00Z"),
        ZoneId.of("Asia/Ho_Chi_Minh"));
```

Thời điểm UTC trên tương ứng ngày lịch theo múi giờ Việt Nam. Với nghiệp vụ toàn cầu, hãy lưu thời điểm tuyệt đối dưới dạng `Instant` khi phù hợp và chỉ chuyển sang ngày/múi giờ tại ranh giới nghiệp vụ cần lịch địa phương.

## Phối hợp Clock và scheduler

Clock và scheduler giải quyết hai khía cạnh liên quan nhưng khác nhau. `Clock` trả lời “bây giờ là lúc nào?”; scheduler trả lời “tác vụ nào sẽ được chạy khi đến lúc?”. Có thể tiêm cả hai nếu logic cần kiểm tra thời điểm và lập lịch.

Không nên giả định thay đổi một `Clock.fixed` sẽ tự làm `ScheduledExecutorService` chạy tác vụ. Scheduler thật dùng thời gian chờ của hệ điều hành; clock chỉ là nguồn thời điểm được đọc bởi mã ứng dụng. Trong unit test, manual scheduler có thời gian ảo riêng để điều khiển tác vụ. Nếu test cần cùng một dòng thời gian, hãy thiết kế một test clock có thể tiến thời gian và để manual scheduler nhận cùng nguồn thời gian, hoặc giữ một API `advanceBy` điều khiển cả hai. Không trộn đồng hồ ảo với scheduler thật.

Với tác vụ định kỳ, cần xác định rõ scheduler dùng fixed-rate hay fixed-delay:

- **Fixed-rate:** các lần chạy được lên lịch theo nhịp cố định tính từ thời điểm bắt đầu lịch. Nếu một lần chạy kéo dài, các lần tiếp theo có thể bị trễ hoặc chạy nối tiếp tùy API và executor.
- **Fixed-delay:** khoảng trễ được tính sau khi lần chạy trước hoàn tất.

Hai chính sách tạo ra hành vi khác nhau khi tác vụ chạy lâu. Hãy chọn theo yêu cầu nghiệp vụ và viết test cho cách tính thời điểm kế tiếp, xử lý lỗi và hủy lịch. Không chỉ kiểm tra rằng phương thức schedule được gọi.

## Khi nào cần kiểm thử với executor thật?

Direct executor và queued executor rất hữu ích cho logic, nhưng không thể phát hiện mọi lỗi đa luồng. Nếu yêu cầu liên quan đến truy cập đồng thời, thứ tự đồng bộ, race condition hoặc giới hạn worker, cần một số test dùng `ExecutorService` thật.

Không dùng `Thread.sleep()` để đoán một tác vụ đã chạy xong. Dùng primitive đồng bộ như `CountDownLatch`, `Semaphore`, `Future.get(timeout, unit)` hoặc `CompletableFuture.orTimeout(...)` để chờ điều kiện có ý nghĩa với timeout giới hạn.

Ví dụ kiểm tra hai tác vụ có thể cùng bắt đầu trên thread pool hai worker:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;

class ExecutorConcurrencyTest {
    @Test
    @Timeout(5)
    void allowsTwoTasksToReachTheStartBarrierConcurrently() throws Exception {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        var bothStarted = new CountDownLatch(2);
        var release = new CountDownLatch(1);

        Runnable task = () -> {
            bothStarted.countDown();
            try {
                if (!release.await(2, TimeUnit.SECONDS)) {
                    throw new AssertionError("release barrier timed out");
                }
            } catch (InterruptedException exception) {
                Thread.currentThread().interrupt();
                throw new RuntimeException(exception);
            }
        };

        try {
            var first = executor.submit(task);
            var second = executor.submit(task);

            assertTrue(bothStarted.await(2, TimeUnit.SECONDS));
            release.countDown();
            first.get(2, TimeUnit.SECONDS);
            second.get(2, TimeUnit.SECONDS);
        } finally {
            release.countDown();
            executor.shutdownNow();
            assertTrue(executor.awaitTermination(2, TimeUnit.SECONDS));
        }
    }
}
```

Barrier giúp test chờ cho cả hai tác vụ đến điểm bắt đầu trước khi cho chúng tiếp tục. Test có timeout để không treo vô hạn nếu executor chỉ chạy một worker hoặc tác vụ bị kẹt. Đây là ví dụ kiểm tra một thuộc tính concurrency thực; không cần dùng kiểu test này cho mọi nhánh nghiệp vụ. Những test đa luồng có thể nhạy với môi trường, vì vậy hãy giữ chúng ít, có điều kiện đồng bộ rõ ràng và không dựa vào khoảng chờ tùy ý.

## Kiểm soát lỗi và timeout trong tác vụ bất đồng bộ

Tác vụ bất đồng bộ có thể hoàn tất thành công, ném ngoại lệ hoặc không hoàn tất trong thời gian cho phép. Test nên xác nhận hợp đồng lỗi:

- `CompletableFuture` hoàn tất exceptional thì thành phần gọi nhận được lỗi theo kiểu mong đợi.
- Timeout được phân biệt với lỗi nghiệp vụ nếu hai tình huống có cách xử lý khác nhau.
- Tác vụ bị hủy không tiếp tục tạo hiệu ứng phụ nếu hợp đồng yêu cầu hủy.
- Lỗi trong một tác vụ định kỳ có chính sách được xác định: dừng lịch, tiếp tục lần sau, ghi nhận lỗi hay chuyển sang trạng thái khác.
- Tài nguyên như executor, scheduler và kết nối được đóng ở đúng nơi sở hữu.

Ví dụ kiểm tra lỗi của `CompletableFuture` có thể dùng repository ném ngoại lệ và direct executor để test không cần chờ:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.concurrent.CompletionException;
import org.junit.jupiter.api.Test;

class ReportServiceFailureTest {
    @Test
    void completesExceptionallyWhenRepositoryFails() {
        ReportRepository repository = id -> {
            throw new IllegalStateException("storage unavailable");
        };
        var service = new ReportService(repository, new DirectExecutor());

        assertThrows(CompletionException.class,
                () -> service.loadAsync("R-500").join());
    }
}
```

`join()` bọc lỗi gốc trong `CompletionException`; nếu API trả về `Future` và dùng `get()`, lỗi thường được bọc trong `ExecutionException`. Test nên kiểm tra nguyên nhân hoặc loại lỗi được công bố nếu đó là một phần hợp đồng. Không bắt mọi ngoại lệ rồi chuyển thành kết quả thành công, vì điều đó có thể che giấu lỗi hệ thống.

## Quản lý vòng đời executor và scheduler

Executor và scheduler thường giữ thread hoặc tài nguyên hệ thống. Cần xác định rõ thành phần nào tạo và sở hữu chúng:

- Nếu composition root hoặc dependency injection container tạo thread pool dùng chung, thành phần nhận executor không nên tự gọi `shutdown()`.
- Nếu test tự tạo `ExecutorService`, test phải đóng nó trong `finally` hoặc dùng cơ chế quản lý tài nguyên phù hợp.
- Tránh executor `static` mutable dùng chung giữa nhiều test vì trạng thái và tác vụ có thể rò rỉ.
- Đặt tên thread và cấu hình số worker hợp lý để log dễ chẩn đoán.
- Không tạo thread pool mới cho mỗi yêu cầu nếu thiết kế yêu cầu một pool dùng chung được quản lý.
- Khi đóng ứng dụng, dừng nhận tác vụ mới, chờ tác vụ cần hoàn tất trong thời hạn rồi mới buộc dừng nếu cần.

Với JUnit 5, có thể dùng `@BeforeEach` để tạo executor riêng cho test và `@AfterEach` để shutdown. Nếu test cần đảm bảo tài nguyên đã dừng, gọi `awaitTermination` với timeout và xác nhận kết quả.

## Lỗi thường gặp khi kiểm thử bất đồng bộ

### Dùng `Thread.sleep()` để đợi kết quả

Sleep không bảo đảm tác vụ đã hoàn tất; nó chỉ làm test tạm dừng một khoảng thời gian. Trên máy chậm, tác vụ có thể chưa chạy; trên máy nhanh, test vẫn lãng phí thời gian. Dùng direct/queued executor, manual scheduler, latch hoặc future với timeout.

### Dùng `Clock.fixed` nhưng vẫn chờ scheduler thật

Clock không điều khiển timer của `ScheduledExecutorService`. Dùng manual scheduler cho unit test thời gian ảo hoặc scheduler thật trong test tích hợp có điều kiện chờ rõ ràng.

### Dùng direct executor để kết luận mã thread-safe

Direct executor chạy tất cả trên cùng luồng nên không bộc lộ race condition hoặc visibility issue. Cần test concurrency riêng với executor thật nếu đặc tính đó quan trọng.

### Dùng queued executor nhưng không chạy hàng đợi

Future sẽ không hoàn tất nếu test quên gọi `runNext()` hoặc `runAll()`. Hãy kiểm tra trạng thái hàng đợi và hoàn tất future rõ ràng.

### Chia sẻ scheduler giữa các test

Task còn chờ từ test trước có thể chạy trong test sau. Tạo manual scheduler mới cho mỗi test hoặc cung cấp thao tác reset có kiểm soát.

### Không kiểm tra chính sách hủy

Hủy một `ScheduledFuture` không đảm bảo tác vụ đang chạy bị dừng. Xác định rõ có chấp nhận tác vụ đang chạy hoàn tất không và kiểm thử đúng hợp đồng đó.

### Không đóng executor thật

Thread không daemon có thể giữ JVM sống sau khi test kết thúc. Luôn shutdown executor do test tạo và chờ nó kết thúc với timeout.

### Dựa vào thứ tự hoàn tất không được bảo đảm

Hai tác vụ gửi theo thứ tự A rồi B có thể hoàn tất theo B rồi A nếu chạy song song. Nếu thứ tự là yêu cầu, dùng cơ chế tuần tự hóa hoặc kiểm tra hợp đồng sắp xếp rõ ràng; không giả định thread pool sẽ bảo toàn thứ tự hoàn tất.

## Quy trình Red–Green–Refactor cho mã bất đồng bộ

Có thể áp dụng TDD theo trình tự:

1. **Red – mô tả hành vi và thời điểm:** viết test cho kết quả, trạng thái trước/sau khi chạy, thời hạn hoặc phản hồi lỗi. Xác định yếu tố nào cần điều khiển: executor, scheduler hay clock.
2. **Green – thêm phụ thuộc có thể tiêm:** nhận `Executor`, `TaskScheduler` hoặc `Clock` qua constructor; triển khai mã tối thiểu để test qua.
3. **Refactor – tách trách nhiệm:** tách logic nghiệp vụ khỏi thread management, timer và API hệ điều hành. Giữ các hợp đồng của port nhỏ và rõ.
4. **Bổ sung trường hợp biên:** tác vụ bị hủy, deadline đúng ranh giới, lỗi phụ thuộc, tác vụ chạy chậm hoặc nhiều tác vụ đến hạn cùng lúc.
5. **Kiểm tra concurrency thật khi cần:** thêm ít test với executor thật và primitive đồng bộ, có timeout và cleanup.
6. **Xác nhận vòng đời tài nguyên:** bảo đảm executor/scheduler được đóng bởi đúng thành phần sở hữu và test không để lại thread hoặc tác vụ chờ.

Không bắt đầu bằng cách dựng một framework scheduler tổng quát nếu ứng dụng chỉ cần lên lịch một lần. Tạo abstraction vừa đủ cho hành vi hiện tại; mở rộng khi có yêu cầu thực tế về lịch định kỳ, hủy, retry hoặc điều phối nhiều nhóm tác vụ.

## Lộ trình thực hành

| Giai đoạn | Bài tập | Dấu hiệu đạt |
| --- | --- | --- |
| 1. Tiêm Executor | Chuyển một `CompletableFuture` sang dùng executor qua constructor | Unit test chạy được với direct executor |
| 2. Điều khiển hàng đợi | Tạo queued executor và chủ động chạy từng tác vụ | Quan sát được trạng thái trước/sau khi tác vụ chạy |
| 3. Kiểm thử lịch hẹn | Tạo `TaskScheduler` port và manual scheduler | Test tiến thời gian ảo, không dùng sleep |
| 4. Kiểm thử deadline | Tiêm `Clock` và dùng `Clock.fixed` | Test xác nhận chính sách trước, tại và sau thời hạn |
| 5. Kiểm thử lỗi/hủy | Điều khiển ngoại lệ, timeout và cancellation | Hành vi lỗi và hủy khớp hợp đồng |
| 6. Kiểm tra đa luồng | Dùng executor thật cùng latch/future timeout | Test xác nhận thuộc tính concurrency cần thiết và luôn cleanup |
| 7. Tích hợp production | Quản lý thread pool và scheduler tại composition root | Không tạo thread pool tùy tiện và không rò rỉ tài nguyên |

## Checklist review kiểm thử bất đồng bộ

- Thành phần nhận executor, scheduler hoặc clock qua phụ thuộc rõ ràng khi cần điều khiển.
- Unit test không dùng `Thread.sleep()` để đoán thời điểm hoàn tất.
- Direct executor chỉ được dùng cho logic không cần xác nhận concurrency.
- Queued executor hoặc manual scheduler giúp test quyết định khi tác vụ chạy.
- `Clock.fixed` được dùng cho logic phụ thuộc thời gian và múi giờ được xác định.
- Test concurrency thật dùng latch/future với timeout và có cleanup.
- Hành vi lỗi, timeout và cancellation được kiểm tra theo hợp đồng.
- Executor/scheduler có chủ sở hữu vòng đời rõ ràng.
- Test độc lập, dữ liệu xác định và không chia sẻ tác vụ chờ giữa các test.

Kiểm soát executor, scheduler và clock biến thời gian cùng lịch thực thi thành những phụ thuộc có thể kiểm thử. Direct executor giúp xác nhận logic pipeline, queued executor và manual scheduler cho phép chủ động chạy tác vụ, còn `Clock.fixed` làm các quy tắc deadline có kết quả xác định. Khi kết hợp các unit test này với một số concurrency test dùng executor thật, nhóm có thể giữ vòng Red–Green–Refactor nhanh mà vẫn kiểm tra những đặc tính đa luồng thực sự quan trọng.
