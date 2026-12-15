# Phân biệt logic nghiệp vụ phụ thuộc thời gian với việc chờ thực tế

Trong chương **Tính xác định** của module **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT**, thời gian xuất hiện trong nhiều quy tắc nghiệp vụ: một gói dùng thử hết hạn vào một thời điểm, đơn hàng chỉ được hủy trước hạn, mã xác thực chỉ có hiệu lực trong vài phút hoặc một khoản thanh toán chỉ được xem là quá hạn sau ngày đến hạn. Những quy tắc này cần biết thời điểm hiện tại, nhưng bản thân chúng không cần chương trình phải chờ đồng hồ chạy đến thời điểm đó.

Cần phân biệt hai việc:

- **Logic nghiệp vụ phụ thuộc thời gian:** quyết định đúng/sai dựa trên một thời điểm hoặc khoảng thời gian, chẳng hạn xác định thuê bao còn hiệu lực hay đã hết hạn.
- **Chờ thực tế:** trì hoãn một hành động để nó xảy ra sau một khoảng thời gian, chẳng hạn lên lịch gửi thông báo sau 30 phút hoặc chờ một dịch vụ bất đồng bộ hoàn tất.

Trong Test-Driven Development (TDD), hãy kiểm tra quy tắc thời gian bằng một nguồn thời gian có thể kiểm soát. Chỉ kiểm tra việc chờ thật ở cấp tích hợp khi cần xác nhận bộ lập lịch, luồng hoặc hệ thống thời gian thực sự hoạt động. Cách tách này giúp kiểm thử nhanh, ổn định và không phụ thuộc thời điểm chạy.

## Thời gian hiện tại là một phụ thuộc

Một phương thức gọi trực tiếp **Instant.now()** hoặc **LocalDate.now()** đang tự lấy thời gian từ hệ thống. Kết quả của nó phụ thuộc vào thời điểm kiểm thử chạy. Cùng một assertion có thể xanh vào buổi sáng và đỏ sau khi thời hạn đã qua.

Ví dụ:

~~~java
boolean isExpired(Instant expiresAt) {
    return !Instant.now().isBefore(expiresAt);
}
~~~

Logic có thể đúng, nhưng kiểm thử khó xác định chính xác thời điểm hiện tại. Nếu muốn kiểm tra ranh giới hết hạn, phải chọn một thời hạn rất gần hiện tại hoặc chờ đồng hồ chạy qua. Cả hai cách đều dễ gây lỗi không ổn định.

Thay vào đó, đưa nguồn thời gian vào như một phụ thuộc:

~~~java
import java.time.Clock;
import java.time.Instant;

final class SubscriptionPolicy {
    private final Clock clock;

    SubscriptionPolicy(Clock clock) {
        this.clock = clock;
    }

    boolean isActive(Instant expiresAt) {
        return clock.instant().isBefore(expiresAt);
    }
}
~~~

**Clock** là abstraction của Java để lấy thời gian hiện tại và múi giờ. Mã sản phẩm vẫn có thể dùng đồng hồ hệ thống, còn kiểm thử có thể cung cấp một đồng hồ cố định. Quy tắc nghiệp vụ trở nên xác định vì cùng một thời điểm đầu vào luôn cho cùng kết quả.

## Dùng Clock.fixed để kiểm tra thời điểm cụ thể

**Clock.fixed** tạo một đồng hồ luôn trả về cùng một thời điểm. Nó rất phù hợp để kiểm tra các trạng thái trước hạn, đúng hạn và sau hạn mà không phải chờ.

Giả sử quy tắc là thuê bao hoạt động khi thời điểm hiện tại còn trước **expiresAt**. Tại đúng thời điểm hết hạn, thuê bao đã hết hiệu lực.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class SubscriptionPolicyTest {
    private static final Instant EXPIRY =
        Instant.parse("2026-04-01T00:00:00Z");

    @Test
    void isActiveBeforeExpiry() {
        Clock clock = Clock.fixed(
            Instant.parse("2026-03-31T23:59:59Z"),
            ZoneOffset.UTC
        );

        SubscriptionPolicy policy = new SubscriptionPolicy(clock);

        assertTrue(policy.isActive(EXPIRY));
    }

    @Test
    void isInactiveAtExactExpiryInstant() {
        Clock clock = Clock.fixed(EXPIRY, ZoneOffset.UTC);
        SubscriptionPolicy policy = new SubscriptionPolicy(clock);

        assertFalse(policy.isActive(EXPIRY));
    }

    @Test
    void isInactiveAfterExpiry() {
        Clock clock = Clock.fixed(
            Instant.parse("2026-04-01T00:00:01Z"),
            ZoneOffset.UTC
        );

        SubscriptionPolicy policy = new SubscriptionPolicy(clock);

        assertFalse(policy.isActive(EXPIRY));
    }
}
~~~

Ba ca kiểm thử xác định rõ cách xử lý ranh giới. Chúng không chờ một giây để thời gian trôi qua; mỗi ca chỉ cung cấp một thời điểm khác nhau.

Nếu hợp đồng nghiệp vụ quy định thuê bao còn hiệu lực tại đúng thời điểm hết hạn, điều kiện sẽ khác. Hãy xác nhận quy tắc bao gồm hay không bao gồm điểm cuối trước khi viết assertion. Không nên chọn toán tử so sánh chỉ vì nó làm kiểm thử xanh.

## Phát triển quy tắc thời gian bằng Red–Green–Refactor

Có thể phát triển chính sách hết hạn qua các ví dụ nhỏ:

1. Một thời điểm trước hạn: thuê bao còn hiệu lực.
2. Một thời điểm đúng bằng hạn: xác nhận quy tắc tại ranh giới.
3. Một thời điểm sau hạn: thuê bao hết hiệu lực.
4. Một thời điểm xa hơn: kết quả vẫn hết hiệu lực.
5. Nếu có quy tắc gia hạn: kiểm tra hạn mới và trạng thái sau khi gia hạn.

Ở bước Red, viết kiểm thử với **Clock.fixed**. Nếu lớp hoặc phương thức chưa tồn tại, tạo API tối thiểu để test biên dịch và chạy được. Sau đó triển khai điều kiện so sánh nhỏ nhất để đạt Green. Khi các ví dụ đã xanh, refactor cách đặt tên hoặc cấu trúc mà không thay đổi quy tắc.

Không nên dùng **Thread.sleep** để làm kiểm thử hết hạn chuyển từ xanh sang đỏ. Việc hết hạn là phép so sánh giữa hai thời điểm; nó không đòi hỏi kiểm thử phải chờ thời gian thực.

## Kiểm soát thời gian theo múi giờ

Một thời điểm tuyệt đối và một ngày lịch địa phương là hai khái niệm khác nhau.

- **Instant** biểu diễn một thời điểm trên dòng thời gian toàn cầu.
- **LocalDate** biểu diễn ngày lịch, không tự mang múi giờ.
- **ZonedDateTime** biểu diễn ngày giờ gắn với múi giờ cụ thể.
- **Clock** cung cấp thời điểm và zone dùng khi lấy ngày giờ hiện tại.

Nếu quy tắc nói “ưu đãi kết thúc vào cuối ngày theo giờ Việt Nam”, chỉ so sánh **Instant** với một ngày không có zone có thể gây sai lệch. Cần xác định múi giờ nghiệp vụ rồi chuyển thời điểm sang ngày địa phương tương ứng.

~~~java
import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneId;

final class PromotionPolicy {
    private final Clock clock;
    private final ZoneId businessZone;

    PromotionPolicy(Clock clock, ZoneId businessZone) {
        this.clock = clock;
        this.businessZone = businessZone;
    }

    boolean isAvailableOn(LocalDate lastAvailableDate) {
        LocalDate today = LocalDate.now(
            clock.withZone(businessZone)
        );

        return !today.isAfter(lastAvailableDate);
    }
}
~~~

Kiểm thử có thể cố định một instant rồi dùng zone nghiệp vụ để xác định ngày:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;

class PromotionPolicyTest {
    @Test
    void evaluatesDateInBusinessTimezone() {
        ZoneId vietnam = ZoneId.of("Asia/Ho_Chi_Minh");
        Clock clock = Clock.fixed(
            Instant.parse("2026-05-31T17:30:00Z"),
            ZoneId.of("UTC")
        );
        PromotionPolicy policy = new PromotionPolicy(clock, vietnam);

        assertTrue(
            policy.isAvailableOn(LocalDate.of(2026, 6, 1))
        );
    }
}
~~~

Thời điểm UTC trong ví dụ tương ứng với ngày tiếp theo tại Việt Nam. Kiểm thử xác nhận chính sách dùng ngày theo zone nghiệp vụ thay vì ngày UTC của máy chạy. Trong ứng dụng thật, hãy dùng múi giờ được quy định bởi sản phẩm hoặc tài khoản, không lấy múi giờ mặc định của máy làm quy tắc ngầm.

## Phân biệt thời điểm lịch với thời lượng đã trôi qua

Không phải mọi bài toán thời gian đều dùng cùng một loại đồng hồ.

**Thời điểm lịch (wall-clock time)** trả lời câu hỏi “bây giờ là lúc nào?”. Dùng **Instant**, **LocalDate**, **ZonedDateTime** và **Clock** cho hạn thanh toán, ngày hết hạn, lịch khuyến mãi hoặc ngày làm việc.

**Thời lượng đã trôi qua (elapsed time)** trả lời câu hỏi “đã mất bao lâu?”. Khi đo thời gian thực thi, timeout hoặc khoảng cách giữa hai sự kiện trong cùng tiến trình, đồng hồ hệ thống có thể bị điều chỉnh bởi đồng bộ thời gian hoặc người dùng. Java cung cấp **System.nanoTime()** cho phép đo thời lượng đơn điệu.

Không nên lấy hai giá trị **Instant.now()** để đo thời gian thực thi nếu cần bảo đảm phép đo không bị ảnh hưởng bởi việc đồng hồ lịch bị chỉnh. Ngược lại, không dùng **System.nanoTime()** để diễn giải ngày hết hạn hoặc thời điểm trên lịch vì giá trị này không đại diện cho thời điểm toàn cầu.

Một cách tách phụ thuộc cho logic timeout là tiêm một nguồn tick đơn điệu:

~~~java
import java.util.function.LongSupplier;
import java.util.concurrent.TimeUnit;

final class ElapsedTimePolicy {
    private final LongSupplier ticker;

    ElapsedTimePolicy(LongSupplier ticker) {
        this.ticker = ticker;
    }

    boolean hasElapsed(long startedAtNanos, long timeoutMillis) {
        long elapsed = ticker.getAsLong() - startedAtNanos;
        long timeoutNanos =
            TimeUnit.MILLISECONDS.toNanos(timeoutMillis);

        return elapsed >= timeoutNanos;
    }
}
~~~

Trong sản phẩm, có thể truyền **System::nanoTime**. Trong kiểm thử, truyền một **LongSupplier** do test kiểm soát. Nhờ vậy, kiểm thử timeout không cần chờ đồng hồ thật chạy.

## Khi cần thời gian tiến lên trong cùng một kiểm thử

**Clock.fixed** không tự tiến theo thời gian. Mỗi lần gọi **instant()** đều trả về cùng một giá trị. Điều này tốt cho các ví dụ độc lập, nhưng đôi khi cần kiểm tra một đối tượng trước và sau khi thời gian tiến lên.

Có thể tạo một **Clock** điều khiển được chỉ dùng trong test:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.util.Objects;

final class AdjustableClock extends Clock {
    private Instant currentInstant;
    private final ZoneId zone;

    AdjustableClock(Instant initialInstant, ZoneId zone) {
        this.currentInstant = Objects.requireNonNull(initialInstant);
        this.zone = Objects.requireNonNull(zone);
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId newZone) {
        return new AdjustableClock(currentInstant, newZone);
    }

    @Override
    public Instant instant() {
        return currentInstant;
    }

    void advance(Duration duration) {
        currentInstant = currentInstant.plus(duration);
    }
}
~~~

Kiểm thử:

~~~java
@Test
void subscriptionExpiresWhenTestClockAdvances() {
    Instant expiry = Instant.parse("2026-04-01T00:00:00Z");
    AdjustableClock clock = new AdjustableClock(
        Instant.parse("2026-03-31T23:00:00Z"),
        ZoneOffset.UTC
    );
    SubscriptionPolicy policy = new SubscriptionPolicy(clock);

    assertTrue(policy.isActive(expiry));

    clock.advance(Duration.ofHours(1));

    assertFalse(policy.isActive(expiry));
}
~~~

Đồng hồ này chỉ dành cho kiểm thử tuần tự. Nếu nhiều luồng cùng đọc và cập nhật, cần đồng bộ hoặc dùng một test clock an toàn luồng. Không dùng nó làm đồng hồ production thay thế **Clock.systemUTC()**.

## Logic thời gian không đồng nghĩa với việc chờ

Hãy xem hai yêu cầu:

- “Mã xác thực hết hiệu lực sau 5 phút kể từ lúc tạo.”
- “Gửi email nhắc nhở 5 phút sau khi mã được tạo.”

Yêu cầu thứ nhất là quy tắc nghiệp vụ: mã còn hiệu lực hay không phụ thuộc vào thời điểm hiện tại và thời điểm hết hạn. Có thể kiểm tra ngay bằng **Clock.fixed**.

Yêu cầu thứ hai là một hành động được lên lịch. Nó cần bộ lập lịch thực thi callback sau một khoảng thời gian. Kiểm thử không nên phải chờ đủ 5 phút để xác nhận cách tính lịch; hãy kiểm tra rằng dịch vụ yêu cầu scheduler lên lịch đúng độ trễ và callback thực hiện đúng hành động khi được gọi.

Tách phần lập kế hoạch khỏi cơ chế chờ:

~~~java
import java.time.Duration;

interface TaskScheduler {
    void schedule(Duration delay, Runnable task);
}

interface ReminderSender {
    void sendReminder(String codeId);
}

final class VerificationReminder {
    private final TaskScheduler scheduler;
    private final ReminderSender sender;

    VerificationReminder(
        TaskScheduler scheduler,
        ReminderSender sender
    ) {
        this.scheduler = scheduler;
        this.sender = sender;
    }

    void scheduleReminder(String codeId) {
        scheduler.schedule(
            Duration.ofMinutes(5),
            () -> sender.sendReminder(codeId)
        );
    }
}
~~~

Một fake scheduler có thể ghi lại độ trễ và giữ callback để kiểm thử chủ động kích hoạt:

~~~java
import java.time.Duration;

final class ManualTaskScheduler implements TaskScheduler {
    private Duration scheduledDelay;
    private Runnable scheduledTask;

    @Override
    public void schedule(Duration delay, Runnable task) {
        this.scheduledDelay = delay;
        this.scheduledTask = task;
    }

    Duration scheduledDelay() {
        return scheduledDelay;
    }

    void runScheduledTask() {
        if (scheduledTask == null) {
            throw new IllegalStateException("no task was scheduled");
        }

        scheduledTask.run();
    }
}
~~~

Kiểm thử xác nhận lịch và hành động:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

final class RecordingReminderSender implements ReminderSender {
    private String sentCodeId;

    @Override
    public void sendReminder(String codeId) {
        sentCodeId = codeId;
    }

    String sentCodeId() {
        return sentCodeId;
    }
}

class VerificationReminderTest {
    @Test
    void schedulesReminderFiveMinutesLater() {
        ManualTaskScheduler scheduler = new ManualTaskScheduler();
        RecordingReminderSender sender = new RecordingReminderSender();
        VerificationReminder reminder =
            new VerificationReminder(scheduler, sender);

        reminder.scheduleReminder("CODE-7");

        assertEquals(Duration.ofMinutes(5), scheduler.scheduledDelay());
    }

    @Test
    void sendsReminderWhenScheduledTaskRuns() {
        ManualTaskScheduler scheduler = new ManualTaskScheduler();
        RecordingReminderSender sender = new RecordingReminderSender();
        VerificationReminder reminder =
            new VerificationReminder(scheduler, sender);

        reminder.scheduleReminder("CODE-7");
        scheduler.runScheduledTask();

        assertEquals("CODE-7", sender.sentCodeId());
    }
}
~~~

Không có thời gian thực nào trôi qua trong hai kiểm thử. Test xác nhận dịch vụ yêu cầu đúng độ trễ và hành động được thực hiện khi scheduler gọi callback. Cơ chế scheduler thật được kiểm tra riêng ở mức tích hợp.

Trong một hệ thống thực tế, thời điểm nhắc nhở có thể được tính từ **Clock** và hạn nghiệp vụ. Khi đó, dịch vụ nên tính **Duration** từ thời điểm hiện tại đến thời điểm nhắc, rồi chuyển độ trễ cho scheduler. Cách tính thời điểm và cơ chế thực thi vẫn nên có ranh giới rõ ràng.

## Kiểm thử scheduler thật mà không dựa vào sleep cố định

Đôi khi cần xác nhận scheduler được cấu hình đúng và thực sự gọi callback. Đây là kiểm thử tích hợp vì nó dùng cơ chế lập lịch thật. Không nên dùng **Thread.sleep(5000)** rồi giả định callback chắc chắn đã chạy. Thời gian chờ cố định vừa làm test chậm vừa không chứng minh điều kiện đã xảy ra.

Có thể dùng **CountDownLatch** để chờ tín hiệu hoàn tất với giới hạn thời gian:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;

class RealSchedulerIntegrationTest {
    @Test
    void scheduledTaskEventuallyRuns() throws InterruptedException {
        ScheduledExecutorService executor =
            Executors.newSingleThreadScheduledExecutor();
        CountDownLatch completed = new CountDownLatch(1);

        try {
            executor.schedule(
                completed::countDown,
                20,
                TimeUnit.MILLISECONDS
            );

            assertTrue(
                completed.await(2, TimeUnit.SECONDS),
                "scheduled task did not run before timeout"
            );
        } finally {
            executor.shutdownNow();
        }
    }
}
~~~

Kiểm thử này có chờ thật, nhưng chờ theo một điều kiện quan sát được và có timeout để không treo vô hạn. Thời gian 20 mili giây chỉ là độ trễ lập lịch của bài tích hợp; assertion không yêu cầu callback phải chạy chính xác sau 20 mili giây. Hệ điều hành và bộ lập lịch có thể làm tác vụ chạy muộn hơn.

Hãy giữ những kiểm thử kiểu này ít và tách khỏi bộ kiểm thử đơn vị chạy thường xuyên. Nếu thư viện hỗ trợ virtual time hoặc test scheduler, ưu tiên cơ chế đó cho retry, timeout, debounce và tác vụ định kỳ vì có thể tiến thời gian logic mà không phải đợi thật.

## Dùng virtual time cho retry, timeout và tác vụ định kỳ

Một số hệ thống phản ứng theo thời gian nhưng không cần đồng hồ hệ thống thật trong unit test. Ví dụ:

- Thử lại yêu cầu sau 1, 2 rồi 4 giây.
- Hủy một thao tác nếu quá thời hạn.
- Chỉ xử lý sự kiện sau khi không có sự kiện mới trong 300 mili giây.
- Gửi tác vụ định kỳ mỗi giờ.
- Tự động hết hạn một phiên sau một khoảng không hoạt động.

Nếu framework có test scheduler, có thể yêu cầu scheduler tiến 1 giây hoặc 1 giờ ngay lập tức. Các tác vụ đã đến hạn logic sẽ chạy mà không cần **Thread.sleep**.

Cần phân biệt virtual time với **Clock.fixed**. **Clock.fixed** điều khiển thời điểm mà mã đọc từ **Clock**; nó không tự chạy các tác vụ được đăng ký trên một scheduler. Virtual scheduler điều khiển lịch thực thi của tác vụ. Một ứng dụng có thể cần cả hai abstraction nếu vừa có quy tắc đọc thời điểm hiện tại vừa có hành động được lên lịch.

Không nên tự viết một scheduler ảo phức tạp nếu framework đang dùng đã cung cấp công cụ phù hợp. Hãy đặt abstraction thời gian và scheduler ở ranh giới để kiểm thử có thể thay bằng triển khai điều khiển được.

## Tránh những nguồn không xác định khác trong kiểm thử thời gian

Một kiểm thử thời gian có thể không ổn định vì nhiều nguyên nhân ngoài **now()**:

- Múi giờ mặc định của máy khác với múi giờ nghiệp vụ.
- Quy tắc giờ mùa hè làm một số giờ địa phương bị lặp hoặc không tồn tại.
- Độ chính xác của đồng hồ hệ thống khác nhau giữa môi trường.
- Tác vụ bất đồng bộ chạy trên thread khác và chưa hoàn tất khi assertion được gọi.
- Lịch chạy bị ảnh hưởng bởi tải CPU hoặc tài nguyên hệ thống.
- Test phụ thuộc vào ngày hiện tại, cuối tuần hoặc ngày lễ thực tế.
- Đồng hồ lịch bị điều chỉnh trong khi đo thời lượng.

Để giữ kiểm thử xác định:

- Cố định instant và zone trong unit test.
- Truyền **Clock** thay vì gọi trực tiếp **now()** trong logic nghiệp vụ.
- Dùng dữ liệu ngày tháng tường minh thay vì phụ thuộc ngày chạy.
- Dùng scheduler điều khiển được hoặc virtual time cho tác vụ trì hoãn.
- Chờ điều kiện hoàn tất với timeout trong kiểm thử tích hợp.
- Không dùng sleep để đoán khi nào một thread khác đã xong.
- Dùng **System.nanoTime()** hoặc abstraction ticker cho thời lượng đã trôi qua.

## Những lỗi thường gặp

- **Dùng Thread.sleep để kiểm tra hết hạn:** kiểm thử chậm và phụ thuộc độ chính xác của bộ lập lịch.
- **Gọi Instant.now() trực tiếp trong logic:** khó kiểm tra chính xác thời điểm biên.
- **Dùng Clock.fixed để kiểm tra scheduler:** clock không tự kích hoạt callback đã lên lịch.
- **Nhầm thời điểm lịch với thời lượng:** Instant và nanoTime phục vụ hai mục đích khác nhau.
- **Bỏ qua múi giờ nghiệp vụ:** ngày hoặc giờ có thể lệch ở ranh giới ngày.
- **Assertion thời gian quá chính xác:** yêu cầu callback chạy đúng một mili giây thường không thực tế với scheduler hệ điều hành.
- **Chờ không có timeout:** kiểm thử có thể treo vô hạn khi callback không chạy.
- **Dùng timeout quá ngắn:** tải máy có thể làm kiểm thử tích hợp thất bại ngẫu nhiên.
- **Chỉ kiểm tra callback được gọi:** bỏ qua việc dịch vụ có yêu cầu scheduler đúng độ trễ hay không.
- **Kiểm tra scheduler bằng unit test duy nhất:** fake scheduler không xác nhận cấu hình scheduler thật.

## Quy trình chọn cách kiểm thử

Khi gặp một yêu cầu có yếu tố thời gian, hãy đi theo các câu hỏi:

1. **Yêu cầu là quyết định hay hành động?** Nếu cần xác định trạng thái tại một thời điểm, đó là logic nghiệp vụ. Nếu cần thực thi sau một khoảng chờ, đó là scheduling.
2. **Thời gian nào có ý nghĩa?** Thời điểm lịch, ngày theo múi giờ hay thời lượng đã trôi qua?
3. **Đưa nguồn thời gian vào mã:** dùng **Clock** cho thời điểm lịch; dùng ticker đơn điệu cho thời lượng.
4. **Viết ví dụ tại ranh giới:** trước hạn, đúng hạn, sau hạn; hoặc các mốc retry/timeout.
5. **Dùng thời gian kiểm soát được:** **Clock.fixed**, adjustable clock hoặc virtual scheduler.
6. **Tách tác vụ được lên lịch:** kiểm tra độ trễ và callback bằng fake scheduler.
7. **Kiểm tra tích hợp thật khi cần:** dùng chờ theo điều kiện, timeout hữu hạn và dọn tài nguyên.
8. **Chạy lại các ca cũ:** xác nhận việc thay đổi nguồn thời gian không làm thay đổi quy tắc đã thống nhất.

## Danh sách rà soát trước khi hoàn tất

- Logic nghiệp vụ không tự đọc thời gian hệ thống ở giữa quy tắc.
- **Clock** hoặc ticker được tiêm qua ranh giới rõ ràng.
- Các ca trước hạn, đúng hạn và sau hạn có expected cụ thể.
- Zone được xác định theo quy tắc nghiệp vụ.
- Thời điểm lịch được phân biệt với thời lượng đơn điệu.
- Unit test không dùng **Thread.sleep**.
- Scheduler có thể được thay bằng fake hoặc virtual time.
- Kiểm thử callback xác nhận cả độ trễ yêu cầu và hành động được thực thi.
- Integration test dùng scheduler thật có timeout và cleanup.
- Không giả định scheduler chạy chính xác tại một mili giây cụ thể.

Tính xác định trong kiểm thử thời gian đến từ việc kiểm soát nguồn thời gian và tách quy tắc khỏi cơ chế chờ. Dùng **Clock** để kiểm tra quyết định nghiệp vụ tại các thời điểm cụ thể; dùng ticker đơn điệu cho thời lượng; dùng fake hoặc virtual scheduler để kiểm tra tác vụ trì hoãn. Chỉ chờ thật trong kiểm thử tích hợp có giới hạn và điều kiện hoàn tất rõ ràng. Nhờ vậy, vòng Red–Green–Refactor vẫn nhanh và có thể lặp lại, kể cả khi phần mềm xử lý hạn dùng, timeout và tác vụ bất đồng bộ.
