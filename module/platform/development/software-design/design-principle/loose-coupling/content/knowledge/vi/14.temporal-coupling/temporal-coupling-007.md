# Tiêm đồng hồ và bộ lập lịch để kiểm soát phụ thuộc thời gian

Thời gian xuất hiện trong nhiều quy tắc phần mềm: đơn hàng hết hạn lúc nào, thời gian dùng thử còn bao lâu, khi nào gửi nhắc việc, một phiên đăng nhập có còn hợp lệ không và tác vụ định kỳ cần chạy vào thời điểm nào. Nếu mã nguồn trực tiếp gọi đồng hồ hệ thống, dùng Thread.sleep() hoặc tự tạo timer ở nhiều nơi, hành vi sẽ phụ thuộc vào thời điểm chạy và môi trường. Kiểm thử trở nên chậm, khó lặp lại và dễ chập chờn.

Thiết kế liên kết lỏng cần xem thời gian là một dependency có thể cung cấp từ bên ngoài. **Clock** cho phép thành phần đọc thời điểm hiện tại theo một nguồn được kiểm soát. **Scheduler** cho phép yêu cầu thực thi một hành động vào một thời điểm hoặc theo một lịch mà không buộc logic nghiệp vụ phải biết cách tạo thread, timer hay kết nối với dịch vụ lập lịch.

Tiêm hai dependency này giúp tách quyết định thời gian khỏi cơ chế thực thi. Logic nghiệp vụ có thể xác định hạn chót hoặc thời điểm nhắc việc dựa trên một clock tường minh; adapter lập lịch chịu trách nhiệm thực thi công việc. Trong kiểm thử, có thể dùng clock cố định hoặc có thể điều khiển và một fake scheduler để tiến thời gian, kích hoạt tác vụ mà không phải chờ thật.

## 1. Phụ thuộc thời gian là gì?

Phụ thuộc thời gian xuất hiện khi kết quả của một thành phần phụ thuộc vào đồng hồ, lịch hoặc thứ tự thực thi. Có thể chia thành các nhóm:

- **Thời điểm hiện tại:** ngày giờ hệ thống tại lúc xử lý, ví dụ kiểm tra đơn hàng đã hết hạn chưa.
- **Khoảng thời gian:** thời lượng đã trôi qua, ví dụ một yêu cầu mất bao lâu hoặc một khóa phải giữ trong bao lâu.
- **Thời điểm tương lai:** hạn chót, thời điểm gửi nhắc việc hoặc thời điểm mở lại một tài nguyên.
- **Lịch lặp:** chạy mỗi ngày, mỗi tuần, vào đầu tháng hoặc theo biểu thức lịch.
- **Thứ tự và độ trễ:** tác vụ A phải hoàn thành trước B, hoặc B chỉ được chạy sau một khoảng chờ.
- **Thời gian theo lịch địa phương:** 9 giờ sáng tại một múi giờ, ngày làm việc tiếp theo hoặc thời điểm chuyển sang giờ mùa hè.

Các nhóm này có ngữ nghĩa khác nhau. Một thời điểm tuyệt đối như 2026-12-11T09:00:00Z không giống một khoảng thời gian 15 phút. “Chạy sau 15 phút” không nhất thiết giống “chạy lúc 9 giờ theo giờ địa phương”. Chọn đúng loại dữ liệu và abstraction giúp tránh lỗi khi đồng hồ hoặc múi giờ thay đổi.

## 2. Vì sao gọi trực tiếp đồng hồ hệ thống làm tăng liên kết?

Một phương thức kiểm tra hạn có thể viết đơn giản:

~~~java
public boolean isExpired(Instant expiresAt) {
    return Instant.now().isAfter(expiresAt);
}
~~~

Mã này tự lấy thời điểm hiện tại. Khi kiểm thử, kết quả phụ thuộc vào đồng hồ thật và thời điểm test được thực thi. Test phải tạo hạn rất xa trong tương lai hoặc quá khứ, hoặc chờ đến đúng thời điểm. Các trường hợp sát ranh giới rất khó kiểm soát.

Một cách khác là truyền thời điểm vào:

~~~java
public boolean isExpired(Instant expiresAt, Instant now) {
    return !now.isBefore(expiresAt);
}
~~~

Hàm này có đầu vào tường minh, nên cùng dữ liệu sẽ cho cùng kết quả. Tuy nhiên, nếu nhiều phương thức cần đọc giờ hiện tại, việc truyền now qua nhiều tầng có thể dài dòng. Java cung cấp java.time.Clock để đóng gói nguồn thời gian và có thể inject qua constructor:

~~~java
public final class SubscriptionPolicy {
    private final Clock clock;

    public SubscriptionPolicy(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    public boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}
~~~

Ứng dụng thật có thể cung cấp Clock.systemUTC(). Kiểm thử có thể cung cấp Clock.fixed(...). Chính sách vẫn dùng cùng API và không cần biết clock đến từ hệ điều hành hay từ test.

Những lời gọi như LocalDate.now(), new Date(), System.currentTimeMillis() hoặc Instant.now() bên trong logic nghiệp vụ cũng tạo phụ thuộc tương tự. Hãy tập trung việc đọc thời gian ở một dependency rõ ràng.

## 3. Phân biệt thời gian lịch và thời gian đo khoảng trôi qua

Không phải mọi thao tác thời gian đều nên dùng cùng một clock.

### Wall-clock time

Wall-clock time là thời gian lịch mà con người sử dụng, thường biểu diễn bằng Instant, LocalDate, LocalDateTime hoặc ZonedDateTime. Nó phù hợp với:

- Hạn thanh toán hoặc hạn nộp hồ sơ.
- Ngày tạo đơn hàng.
- Lịch họp hoặc thời điểm gửi thông báo.
- Báo cáo theo ngày và múi giờ nghiệp vụ.

Đồng hồ lịch có thể được điều chỉnh bởi đồng bộ NTP, quản trị hệ thống hoặc thay đổi múi giờ. Vì vậy, không nên dùng chênh lệch hai lần đọc wall-clock để đo chính xác thời lượng ngắn.

### Monotonic time

Monotonic clock là nguồn thời gian chỉ tiến về phía trước trong phạm vi đo, phù hợp với timeout và đo elapsed time. Trong Java, System.nanoTime() thường được dùng để đo khoảng thời gian trong cùng một tiến trình:

~~~java
long startedAt = System.nanoTime();
performOperation();
long elapsedNanos = System.nanoTime() - startedAt;
~~~

Giá trị nanoTime() không phải timestamp lịch và không dùng để ghi ngày giờ cho người dùng. Chỉ lấy hiệu giữa hai lần đọc trong cùng ngữ cảnh tiến trình.

| Nhu cầu | Nguồn phù hợp |
| --- | --- |
| Kiểm tra ngày hết hạn | Clock / Instant |
| Tạo timestamp nghiệp vụ | Clock / Instant |
| Đo thời gian một lời gọi | Monotonic clock |
| Timeout trong tiến trình | Monotonic clock hoặc cơ chế timeout của runtime |
| Chạy lúc 9 giờ sáng theo múi giờ cụ thể | Lịch địa phương có ZoneId, sau đó xác định Instant |
| Chờ 500 mili giây trước khi thử lại | Scheduler hoặc cơ chế delay phù hợp |

Đừng dùng LocalDateTime không có múi giờ để biểu diễn một thời điểm toàn cầu. Khi cần thời điểm xác định, dùng Instant hoặc ZonedDateTime theo hợp đồng.

## 4. Tiêm Clock để kiểm soát quyết định nghiệp vụ

Clock là abstraction nguồn thời gian. Trong Java, Clock có sẵn các implementation hữu ích:

- Clock.systemUTC() lấy thời gian hiện tại theo UTC.
- Clock.system(ZoneId) lấy clock theo múi giờ chỉ định.
- Clock.fixed(instant, zone) luôn trả về một thời điểm cố định.
- Clock.offset(baseClock, duration) tạo clock lệch một khoảng so với clock gốc.

Ví dụ, chính sách dùng thử:

~~~java
public final class TrialPolicy {
    private final Clock clock;

    public TrialPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean canUseTrial(Instant trialEndsAt) {
        return clock.instant().isBefore(trialEndsAt);
    }
}
~~~

Composition root cung cấp clock cho ứng dụng:

~~~java
Clock applicationClock = Clock.systemUTC();
TrialPolicy trialPolicy = new TrialPolicy(applicationClock);
~~~

Kiểm thử cố định thời điểm:

~~~java
@Test
void trialIsAvailableBeforeEndTime() {
    Instant now = Instant.parse("2026-12-11T02:00:00Z");
    Clock clock = Clock.fixed(now, ZoneOffset.UTC);
    TrialPolicy policy = new TrialPolicy(clock);

    assertTrue(policy.canUseTrial(
            Instant.parse("2026-12-11T03:00:00Z")
    ));
}

@Test
void trialIsUnavailableAtTheExactEndTime() {
    Instant end = Instant.parse("2026-12-11T03:00:00Z");
    TrialPolicy policy = new TrialPolicy(
            Clock.fixed(end, ZoneOffset.UTC)
    );

    assertFalse(policy.canUseTrial(end));
}
~~~

Hai test không cần chờ và không bị ảnh hưởng bởi giờ trên máy. Trường hợp đúng bằng hạn cũng được kiểm tra rõ: ví dụ này định nghĩa trial không còn khả dụng tại chính thời điểm kết thúc.

### Clock có thể điều khiển

Khi cần kiểm thử nhiều thời điểm trong cùng một kịch bản, có thể tạo một clock mutable chỉ dùng trong test:

~~~java
public final class MutableClock extends Clock {
    private Instant current;
    private final ZoneId zone;

    public MutableClock(Instant initial, ZoneId zone) {
        this.current = initial;
        this.zone = zone;
    }

    public void advance(Duration duration) {
        current = current.plus(duration);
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
        return current;
    }
}
~~~

Test có thể gọi advance(Duration.ofMinutes(30)) để mô phỏng thời gian trôi qua. Implementation này là ví dụ tối giản cho test đơn luồng; nếu nhiều thread cùng đọc và thay đổi clock, cần đồng bộ hoặc dùng một test clock có bảo đảm thread-safety. Không nên dùng mutable clock làm clock production.

## 5. Tiêm Scheduler để tách quyết định khỏi cơ chế thực thi

Clock trả lời “bây giờ là lúc nào?”. Scheduler trả lời “hãy thực thi công việc vào lúc nào hoặc theo lịch nào?”. Nếu lớp nghiệp vụ tự tạo Timer, ScheduledExecutorService, thread hoặc gọi Thread.sleep(), nó bị gắn với cơ chế lập lịch và khó kiểm soát trong test.

Có thể định nghĩa một port nhỏ:

~~~java
public interface TaskScheduler {
    ScheduledTask scheduleAt(Instant dueAt, Runnable task);
}

public interface ScheduledTask {
    boolean cancel();
}
~~~

Application service chỉ yêu cầu scheduler lên lịch:

~~~java
public final class ReminderService {
    private final Clock clock;
    private final TaskScheduler scheduler;
    private final ReminderSender sender;

    public ReminderService(
            Clock clock,
            TaskScheduler scheduler,
            ReminderSender sender
    ) {
        this.clock = clock;
        this.scheduler = scheduler;
        this.sender = sender;
    }

    public ScheduledTask schedule(ReminderId id, Duration delay) {
        if (delay.isNegative()) {
            throw new IllegalArgumentException("Delay must not be negative");
        }

        Instant dueAt = clock.instant().plus(delay);
        return scheduler.scheduleAt(dueAt, () -> sender.send(id));
    }
}
~~~

ReminderService tính thời điểm dựa trên clock được inject và yêu cầu scheduler thực thi. Nó không biết scheduler dùng thread pool, timer, dịch vụ cloud hay fake trong test.

Trong một ứng dụng thực tế, cần xác định rõ việc gửi nhắc có phải tác động nghiệp vụ bền vững hay chỉ là tác vụ tạm trong bộ nhớ. Nếu nhắc việc phải tồn tại sau khi tiến trình khởi động lại, không thể chỉ giữ Runnable trong scheduler trong bộ nhớ; cần lưu lịch hoặc command bền vững và dùng worker thực hiện nó.

## 6. Adapter Scheduler dùng ScheduledExecutorService

Với tác vụ trong cùng tiến trình, có thể hiện thực port bằng ScheduledExecutorService. Adapter chuyển thời điểm tuyệt đối thành khoảng delay:

~~~java
public final class ExecutorTaskScheduler implements TaskScheduler {
    private final ScheduledExecutorService executor;
    private final Clock clock;

    public ExecutorTaskScheduler(
            ScheduledExecutorService executor,
            Clock clock
    ) {
        this.executor = executor;
        this.clock = clock;
    }

    @Override
    public ScheduledTask scheduleAt(Instant dueAt, Runnable task) {
        Duration delay = Duration.between(clock.instant(), dueAt);
        long delayNanos = Math.max(0L, delay.toNanos());

        ScheduledFuture<?> future = executor.schedule(
                task,
                delayNanos,
                TimeUnit.NANOSECONDS
        );

        return () -> future.cancel(false);
    }
}
~~~

Đây là adapter minh họa cho tác vụ ngắn hạn trong một tiến trình. Cần giới hạn thời lượng có thể chuyển sang nanosecond để tránh tràn số, xử lý lỗi khi executor đã shutdown và xác định chính sách nếu thời điểm đã qua. Với thời điểm xa trong tương lai, việc chuyển thành delay một lần có thể không phản ánh thay đổi wall-clock sau lúc lên lịch. Nếu hệ thống cần độ chính xác theo lịch địa phương qua điều chỉnh đồng hồ hoặc cần lịch bền vững, nên dùng scheduler chuyên dụng hoặc worker định kỳ đọc lại thời điểm lưu trữ.

Executor có vòng đời cấp ứng dụng nên được tạo và đóng ở composition root:

~~~java
ScheduledExecutorService executor =
        Executors.newScheduledThreadPool(2);

TaskScheduler scheduler =
        new ExecutorTaskScheduler(executor, Clock.systemUTC());

// Inject scheduler vào application service.
~~~

Khi ứng dụng dừng, host cần ngừng nhận công việc mới, quyết định chờ hay hủy tác vụ đang chạy, rồi gọi shutdown() và chờ hoàn tất trong thời hạn phù hợp. Không để mỗi service tự tạo một executor riêng nếu các tác vụ có thể dùng chung một tài nguyên được quản lý.

## 7. Fake Scheduler để kiểm thử mà không phải chờ

Một fake scheduler lưu các tác vụ đã lên lịch và cho phép test chủ động kích hoạt chúng:

~~~java
public final class FakeTaskScheduler implements TaskScheduler {
    private final List<Entry> entries = new ArrayList<>();

    @Override
    public ScheduledTask scheduleAt(Instant dueAt, Runnable task) {
        Entry entry = new Entry(dueAt, task);
        entries.add(entry);
        return () -> {
            entry.cancelled = true;
            return true;
        };
    }

    public void runDueTasks(Instant now) {
        for (Entry entry : entries) {
            if (!entry.cancelled
                    && !entry.executed
                    && !entry.dueAt.isAfter(now)) {
                entry.executed = true;
                entry.task.run();
            }
        }
    }

    private static final class Entry {
        private final Instant dueAt;
        private final Runnable task;
        private boolean cancelled;
        private boolean executed;

        private Entry(Instant dueAt, Runnable task) {
            this.dueAt = dueAt;
            this.task = task;
        }
    }
}
~~~

Fake trên đủ minh họa cho test đơn luồng, không phải implementation scheduler đầy đủ. Nó không tự chạy theo thời gian và không xử lý đồng thời. Trong test, kết hợp MutableClock với fake scheduler:

~~~java
@Test
void reminderIsSentWhenScheduledTimeIsReached() {
    Instant start = Instant.parse("2026-12-11T02:00:00Z");
    MutableClock clock = new MutableClock(start, ZoneOffset.UTC);
    FakeTaskScheduler scheduler = new FakeTaskScheduler();
    FakeReminderSender sender = new FakeReminderSender();

    ReminderService service = new ReminderService(clock, scheduler, sender);
    service.schedule(ReminderId.of("rem-42"), Duration.ofMinutes(10));

    clock.advance(Duration.ofMinutes(9));
    scheduler.runDueTasks(clock.instant());
    assertFalse(sender.wasSent(ReminderId.of("rem-42")));

    clock.advance(Duration.ofMinutes(1));
    scheduler.runDueTasks(clock.instant());
    assertTrue(sender.wasSent(ReminderId.of("rem-42")));
}
~~~

Test tiến thời gian bằng dữ liệu giả và kích hoạt scheduler có chủ đích. Không có sleep, không phụ thuộc tốc độ máy và không phải chờ 10 phút thật.

## 8. Lịch một lần, lịch lặp và chính sách thực thi

Scheduler có thể hỗ trợ nhiều kiểu lịch. Không nên gộp chúng thành một phương thức mơ hồ nếu ngữ nghĩa khác nhau:

| Kiểu lịch | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| One-shot | Chạy một lần tại hoặc sau thời điểm xác định | Gửi lời nhắc lúc 14:00 |
| Fixed delay | Chờ một khoảng sau khi lần chạy trước kết thúc | Kiểm tra queue 30 giây sau mỗi lần xử lý |
| Fixed rate | Duy trì nhịp bắt đầu theo chu kỳ | Lấy mẫu metric mỗi 10 giây |
| Calendar schedule | Chạy theo lịch địa phương hoặc lịch nghiệp vụ | 9:00 sáng các ngày làm việc |
| Delayed retry | Thử lại sau khoảng chờ có chính sách | Thử lại sau 2 phút với backoff |

Fixed rate và fixed delay khác nhau. Với fixed rate, các thời điểm dự kiến được tính theo nhịp cố định; nếu một lần chạy lâu hơn chu kỳ, scheduler có thể phải trì hoãn hoặc xử lý các lần chạy kế tiếp tùy implementation. Với fixed delay, khoảng chờ bắt đầu sau khi lần chạy trước hoàn thành. Hãy chọn theo ý nghĩa công việc và khả năng chịu tải.

Scheduler cũng cần định nghĩa:

- Tác vụ có được phép chạy chồng lấn không?
- Nếu ứng dụng tạm dừng hoặc khởi động lại, lần chạy bị bỏ lỡ được xử lý thế nào?
- Có giới hạn số tác vụ đồng thời không?
- Khi hủy lịch, tác vụ đang chạy có bị interrupt không?
- Lỗi của một lần chạy có làm dừng các lần sau không?
- Tác vụ chạy lại có an toàn và idempotent không?

Các quyết định này là một phần của hợp đồng scheduler hoặc chính sách use case. Không nên để chúng phụ thuộc ngầm vào mặc định của thư viện.

## 9. Múi giờ, giờ mùa hè và lịch địa phương

Một lịch như “chạy lúc 9 giờ sáng mỗi ngày” cần biết múi giờ. Nếu chỉ lưu LocalDateTime mà không lưu ZoneId, cùng một thời gian địa phương có thể tương ứng với thời điểm UTC khác nhau ở các khu vực khác nhau.

Ví dụ:

~~~java
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
ZonedDateTime localRun = LocalDate.now(businessZone)
        .plusDays(1)
        .atTime(9, 0)
        .atZone(businessZone);

Instant dueAt = localRun.toInstant();
~~~

Đoạn mã xác định lần chạy tiếp theo vào 9 giờ sáng ngày kế tiếp theo múi giờ nghiệp vụ. Với múi giờ có chuyển đổi giờ mùa hè, một giờ địa phương có thể bị bỏ qua hoặc xuất hiện hai lần. Hệ thống cần quy định cách xử lý:

- Nếu thời điểm địa phương không tồn tại, chuyển sang thời điểm hợp lệ kế tiếp hay bỏ lần chạy?
- Nếu thời điểm xuất hiện hai lần, chọn offset sớm hay muộn?
- Lịch được tính lại mỗi ngày theo múi giờ hay cố định thành một chuỗi Instant?
- Khi múi giờ hoặc quy tắc lịch thay đổi, các lần chạy đã lưu có được tính lại không?

Với lịch nghiệp vụ dài hạn, thường nên lưu biểu thức lịch, ZoneId và chính sách xử lý trường hợp DST, rồi tính lần chạy kế tiếp. Chỉ lưu một Instant có thể không giữ được ý nghĩa “9 giờ sáng địa phương mỗi ngày” khi quy tắc múi giờ thay đổi.

## 10. Scheduler trong bộ nhớ và lịch bền vững

Scheduler trong bộ nhớ phù hợp với công việc ngắn hạn trong một tiến trình, chẳng hạn debounce, timeout cục bộ hoặc trì hoãn một hành động không cần tồn tại sau restart. Nó có các giới hạn:

- Tác vụ đã lên lịch mất khi tiến trình dừng đột ngột.
- Nhiều instance ứng dụng có thể cùng lên lịch và chạy cùng một công việc.
- Không có lịch sử bền vững nếu không tự lưu.
- Khó bảo đảm thực thi đúng một lần trong môi trường phân tán.

Với nhắc việc, hóa đơn, gia hạn hoặc tác vụ phải tồn tại qua restart, hãy lưu công việc và thời điểm đến hạn vào kho bền vững. Worker đọc các công việc đến hạn, khóa hoặc claim chúng theo cơ chế an toàn, thực hiện và ghi trạng thái:

~~~mermaid
flowchart LR
    A[Use Case] --> B[Persist Scheduled Job]
    B --> DB[(Job Store)]
    W[Worker / Scheduler] --> DB
    W --> C[Claim Due Job]
    C --> D[Execute Handler]
    D --> E[Mark Complete / Retry]
    E --> DB
~~~

Trong hệ thống nhiều worker, cần cơ chế claim hoặc lease để tránh nhiều worker cùng xử lý một job. Tuy vậy, lỗi mạng hoặc crash vẫn có thể khiến một job được thực thi lại. Vì vậy handler nên idempotent, dùng job ID hoặc idempotency key ổn định và cập nhật trạng thái theo transaction phù hợp.

Không nên hứa hẹn “exactly once” chỉ vì scheduler có bảng lưu trạng thái. Thực tế thường cần thiết kế theo hướng at-least-once với xử lý lặp an toàn, hoặc phối hợp giao thức giao dịch phù hợp nếu hạ tầng hỗ trợ.

## 11. Kiểm soát retry và timeout bằng thời gian tường minh

Retry thường kết hợp clock, scheduler và chính sách lỗi. Không nên dùng vòng lặp sleep trong logic nghiệp vụ:

~~~java
while (true) {
    try {
        callProvider();
        break;
    } catch (TemporaryFailure ex) {
        Thread.sleep(5000);
    }
}
~~~

Đoạn mã này giữ thread trong lúc chờ, không có giới hạn thử lại và khó kiểm thử. Một cách tốt hơn là biểu diễn chính sách retry riêng:

- Loại lỗi nào có thể thử lại?
- Số lần thử tối đa là bao nhiêu?
- Khoảng chờ có exponential backoff và jitter ra sao?
- Deadline tổng thể là bao lâu?
- Thao tác có idempotent không?
- Tầng nào sở hữu retry để tránh nhiều lớp retry chồng lặp?

Scheduler có thể lên lịch lần thử kế tiếp, còn policy tính thời điểm dựa trên clock hoặc tính delay từ số lần thử. Với timeout của một lời gọi đang chạy, dùng cơ chế timeout hoặc monotonic time của runtime; đừng so sánh timestamp wall-clock nếu cần đo thời lượng chính xác.

## 12. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Hướng xử lý |
| --- | --- | --- |
| Gọi Instant.now() ở nhiều lớp nghiệp vụ | Test phụ thuộc đồng hồ máy và khó lặp lại | Inject Clock |
| Dùng Thread.sleep() để kiểm thử lịch | Test chậm, flaky và không kiểm soát được thời điểm | Fake scheduler và clock có thể điều khiển |
| Dùng wall-clock để đo timeout ngắn | Điều chỉnh đồng hồ có thể làm sai duration | Dùng monotonic clock hoặc timeout runtime |
| Dùng LocalDateTime không có múi giờ cho lịch toàn cầu | Thời điểm có thể mơ hồ hoặc sai lệch | Lưu ZoneId và chuyển đổi rõ ràng |
| Tạo executor trong từng service | Khó quản lý thread và shutdown | Quản lý scheduler ở composition root |
| Dùng scheduler trong bộ nhớ cho công việc phải tồn tại qua restart | Mất lịch khi tiến trình dừng | Lưu job bền vững và dùng worker |
| Giả định tác vụ chỉ chạy một lần | Tác động trùng khi retry hoặc nhiều worker | Idempotency và claim/lease |
| Không quy định hành vi khi bỏ lỡ lịch | Tác vụ có thể chạy dồn hoặc bị mất | Định nghĩa misfire policy |
| Cho phép tác vụ định kỳ chạy chồng lấn ngoài ý muốn | Cạnh tranh dữ liệu và quá tải | Quy định concurrency và overlap policy |

## 13. Quy trình thiết kế Clock và Scheduler

Khi một use case có phụ thuộc thời gian, hãy làm theo các bước:

1. **Phân loại nhu cầu thời gian.** Cần thời điểm lịch, khoảng thời gian đã trôi qua, timeout, delay hay lịch lặp?
2. **Xác định ngữ nghĩa.** Dùng UTC instant, ngày địa phương, múi giờ nghiệp vụ hay monotonic duration?
3. **Đưa Clock vào thành phần cần đọc thời gian.** Tránh truy cập đồng hồ hệ thống trực tiếp trong logic nghiệp vụ.
4. **Định nghĩa Scheduler port theo nhu cầu.** Một lần, lặp, hủy, retry hoặc lịch bền vững; chỉ đưa vào những thao tác thực sự cần.
5. **Đặt implementation tại adapter/composition root.** Chọn executor, thư viện scheduler hoặc dịch vụ bên ngoài theo môi trường.
6. **Xác định vòng đời và concurrency.** Ai sở hữu thread pool, tác vụ có được chồng lấn và khi shutdown xử lý ra sao?
7. **Chọn mức bền vững.** Tác vụ có cần sống qua restart hoặc chạy trên nhiều instance không?
8. **Kiểm thử bằng clock và scheduler giả.** Tiến thời gian, kích hoạt tác vụ, hủy lịch và mô phỏng lỗi mà không chờ thật.
9. **Thiết kế khả năng phục hồi.** Idempotency, retry, misfire policy, quan sát và xử lý job quá hạn.

Checklist review:

- Logic nghiệp vụ có gọi trực tiếp now() hoặc sleep() không?
- Clock có được inject và có múi giờ rõ ràng không?
- Thời gian lịch có bị dùng nhầm để đo elapsed time không?
- Scheduler port có phản ánh đúng ý nghĩa công việc không?
- Test có thể điều khiển thời gian và kích hoạt tác vụ mà không chờ thật không?
- Tác vụ có cần tồn tại qua restart hoặc được nhiều instance thực thi không?
- Có chính sách cho tác vụ trễ, retry, hủy và chạy chồng lấn không?
- Tác vụ có an toàn khi bị thực thi lại không?
- Scheduler và executor có vòng đời, giới hạn tài nguyên và shutdown rõ ràng không?

## 14. Kết luận

Tiêm Clock và Scheduler giúp kiểm soát phụ thuộc thời gian tại ranh giới. Clock cung cấp nguồn thời gian tường minh để logic nghiệp vụ xác định hạn, thời điểm và điều kiện; Scheduler nhận yêu cầu thực thi công việc mà không để phần lõi phụ thuộc vào timer, thread hoặc dịch vụ lập lịch cụ thể.

Hãy phân biệt thời gian lịch với thời gian đo khoảng trôi qua, xác định múi giờ cho lịch địa phương, và chọn scheduler trong bộ nhớ hay lịch bền vững theo yêu cầu vận hành. Khi clock và scheduler có thể thay thế, kiểm thử có thể tiến thời gian và kích hoạt tác vụ một cách xác định. Điều này giảm liên kết thời gian, làm hành vi dễ dự đoán và giúp các thành phần cộng tác rõ ràng hơn.
