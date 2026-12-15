# Truyền Clock để kiểm soát thời điểm và khoảng thời gian trong Java

Logic phụ thuộc vào thời gian thường khó kiểm thử nếu mã gọi trực tiếp `Instant.now()`, `LocalDate.now()` hoặc `System.currentTimeMillis()`. Kết quả khi đó phụ thuộc vào đồng hồ thật tại thời điểm chạy, khiến kiểm thử có thể chỉ đúng vào một ngày cụ thể, khó tái hiện lỗi tại ranh giới hết hạn hoặc phải chờ bằng `Thread.sleep()`.

Java cung cấp `java.time.Clock` để biểu diễn nguồn thời gian có thể truyền vào thành phần. Trong môi trường chạy thật, ứng dụng dùng clock hệ thống; trong kiểm thử, có thể dùng `Clock.fixed(...)` để đóng băng thời điểm hoặc `Clock.offset(...)` để dịch chuyển thời gian có chủ đích. Nhờ vậy, cùng một quy tắc nghiệp vụ có thể được kiểm tra tại thời điểm trước hạn, đúng hạn và sau hạn một cách nhanh chóng, ổn định.

Trong Test-Driven Development (TDD), truyền Clock giúp tạo ví dụ thời gian xác định ngay ở bước Red. Kiểm thử mô tả một mốc thời gian rõ ràng, mã triển khai dùng nguồn thời gian được tiêm vào, rồi nhóm refactor mà không phụ thuộc vào đồng hồ máy chạy test. Cần phân biệt thời gian lịch (wall-clock time) với thời gian đo độ trôi qua (elapsed time): `Clock` phù hợp cho thời điểm nghiệp vụ, còn đo thời lượng thực thi cần nguồn thời gian đơn điệu như `System.nanoTime()`.

## Vì sao gọi trực tiếp đồng hồ hệ thống làm kiểm thử khó ổn định?

Xét một dịch vụ xác định mã giảm giá đã hết hạn hay chưa:

```java
import java.time.Instant;

final class Coupon {
    private final Instant expiresAt;

    Coupon(Instant expiresAt) {
        this.expiresAt = expiresAt;
    }

    boolean isExpired() {
        return Instant.now().isAfter(expiresAt);
    }
}
```

Phương thức `isExpired()` tự lấy thời điểm hiện tại. Kiểm thử phải đoán đồng hồ đang ở đâu, và rất khó kiểm tra chính xác trường hợp ngay tại `expiresAt`. Một kiểm thử có thể chạy qua ranh giới thời gian giữa lúc chuẩn bị dữ liệu và lúc assertion được thực hiện.

Một cách kiểm thử tệ hơn là chờ:

```java
Thread.sleep(1000);
```

Chờ thật làm bộ kiểm thử chậm, phụ thuộc bộ lập lịch của hệ điều hành và vẫn có thể chập chờn khi máy bận. TDD cần phản hồi nhanh; kiểm thử thời gian nên điều khiển nguồn thời gian thay vì chờ đồng hồ thật tiến lên.

## Clock là nguồn thời gian có thể thay thế

`java.time.Clock` là lớp trừu tượng cung cấp thời điểm hiện tại và múi giờ. Các phương thức thường dùng gồm:

| API | Mục đích |
|---|---|
| `Clock.systemUTC()` | Clock hệ thống theo UTC |
| `Clock.system(ZoneId)` | Clock hệ thống với múi giờ chỉ định |
| `Clock.fixed(Instant, ZoneId)` | Clock luôn trả về một thời điểm cố định |
| `Clock.offset(Clock, Duration)` | Clock trả về thời gian của clock gốc cộng một độ lệch |
| `Clock.tick(Clock, Duration)` | Clock làm tròn thời điểm theo nhịp chỉ định |
| `clock.instant()` | Lấy thời điểm hiện tại dưới dạng `Instant` |
| `clock.getZone()` | Lấy múi giờ của clock |
| `clock.withZone(ZoneId)` | Tạo clock tương đương với múi giờ khác |

`Clock` không phải đồng hồ đếm thời gian đơn điệu. Thời gian hệ thống có thể được điều chỉnh bởi đồng bộ NTP, quản trị viên hoặc hệ điều hành. Vì vậy, dùng Clock cho thời điểm lịch và quy tắc nghiệp vụ; không dùng nó làm đồng hồ bấm giờ để đo chính xác thời gian chạy của một thao tác.

## Truyền Clock qua constructor

Thay vì để lớp nghiệp vụ tự lấy giờ hiện tại, hãy truyền `Clock` vào qua constructor. Ví dụ, dịch vụ kiểm tra thời hạn của phiếu giảm giá:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class CouponExpiryService {
    private final Clock clock;

    public CouponExpiryService(Clock clock) {
        this.clock = Objects.requireNonNull(clock, "clock is required");
    }

    public boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}
```

Điều kiện `!now.isBefore(expiresAt)` có nghĩa là phiếu hết hạn tại đúng thời điểm `expiresAt` hoặc sau đó. Đây là quyết định nghiệp vụ cần được xác nhận. Nếu quy tắc cho phép sử dụng đến hết thời điểm mốc, điều kiện có thể khác; kiểm thử phải thể hiện đúng chính sách đã thống nhất.

Ở cấu hình chạy thật, tạo dịch vụ bằng clock hệ thống:

```java
Clock applicationClock = Clock.systemUTC();
CouponExpiryService service = new CouponExpiryService(applicationClock);
```

Trong kiểm thử, truyền clock cố định. Lớp nghiệp vụ không cần biết clock đến từ hệ điều hành hay fixture kiểm thử; nó chỉ sử dụng hợp đồng `Clock`.

## Dùng Clock.fixed để kiểm thử trước hạn, đúng hạn và sau hạn

`Clock.fixed` tạo clock luôn trả về cùng một `Instant`. Điều này giúp kiểm tra ranh giới mà không cần chờ:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class CouponExpiryServiceTest {
    private static final Instant DEADLINE =
        Instant.parse("2026-06-01T12:00:00Z");

    @Test
    void couponIsNotExpiredOneSecondBeforeDeadline() {
        Clock clock = Clock.fixed(
            DEADLINE.minusSeconds(1), ZoneOffset.UTC
        );
        CouponExpiryService service = new CouponExpiryService(clock);

        assertFalse(service.isExpired(DEADLINE));
    }

    @Test
    void couponIsExpiredExactlyAtDeadline() {
        Clock clock = Clock.fixed(DEADLINE, ZoneOffset.UTC);
        CouponExpiryService service = new CouponExpiryService(clock);

        assertTrue(service.isExpired(DEADLINE));
    }

    @Test
    void couponIsExpiredOneSecondAfterDeadline() {
        Clock clock = Clock.fixed(
            DEADLINE.plusSeconds(1), ZoneOffset.UTC
        );
        CouponExpiryService service = new CouponExpiryService(clock);

        assertTrue(service.isExpired(DEADLINE));
    }
}
```

Ba kiểm thử mô tả rõ ba vùng: trước, đúng tại và sau mốc. Chúng cũng giúp xác nhận toán tử so sánh. Nếu vô tình thay `!isBefore` bằng `isAfter`, kiểm thử đúng tại hạn sẽ phát hiện lỗi.

Với TDD, có thể bắt đầu chỉ bằng kiểm thử đúng tại hạn, xác nhận nó đỏ, triển khai điều kiện tối thiểu để xanh, rồi bổ sung ví dụ trước và sau hạn. Khi đó các ví dụ mới kiểm chứng đầy đủ cách xử lý ranh giới.

## Dùng Clock để kiểm tra khoảng thời gian theo lịch

Một số quy tắc không chỉ so sánh một thời điểm mà còn tính thời lượng còn lại hoặc khoảng thời gian kể từ một mốc. Có thể dùng `Duration` cùng `Clock` để kiểm thử các phép tính dựa trên thời điểm nghiệp vụ.

Ví dụ, dịch vụ tính thời gian còn lại đến hạn:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class DeadlineService {
    private final Clock clock;

    public DeadlineService(Clock clock) {
        this.clock = Objects.requireNonNull(clock, "clock is required");
    }

    public Duration remainingUntil(Instant deadline) {
        return Duration.between(clock.instant(), deadline);
    }
}
```

Kiểm thử dùng thời điểm cố định:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DeadlineServiceTest {
    @Test
    void calculatesRemainingDurationFromFixedInstant() {
        Instant now = Instant.parse("2026-06-01T09:00:00Z");
        Clock clock = Clock.fixed(now, ZoneOffset.UTC);
        DeadlineService service = new DeadlineService(clock);
        Instant deadline = now.plus(Duration.ofHours(3));

        Duration remaining = service.remainingUntil(deadline);

        assertEquals(Duration.ofHours(3), remaining);
    }

    @Test
    void returnsNegativeDurationWhenDeadlineHasPassed() {
        Instant now = Instant.parse("2026-06-01T12:00:00Z");
        Clock clock = Clock.fixed(now, ZoneOffset.UTC);
        DeadlineService service = new DeadlineService(clock);
        Instant deadline = now.minus(Duration.ofMinutes(15));

        assertEquals(Duration.ofMinutes(-15), service.remainingUntil(deadline));
    }
}
```

`Duration.between(start, end)` có thể trả về thời lượng âm nếu `end` nằm trước `start`. Nếu API nghiệp vụ muốn thời gian còn lại không bao giờ âm, hãy áp dụng chính sách đó một cách tường minh, ví dụ trả về `Duration.ZERO` khi đã quá hạn, và viết kiểm thử cho quyết định này.

```java
public Duration nonNegativeRemainingUntil(Instant deadline) {
    Duration remaining = Duration.between(clock.instant(), deadline);
    return remaining.isNegative() ? Duration.ZERO : remaining;
}
```

Không tự ý chặn giá trị âm nếu bên gọi cần biết đã quá hạn bao lâu. Hợp đồng nên nói rõ liệu kết quả là thời lượng có dấu hay thời gian còn lại không âm.

## Dùng LocalDate và ZonedDateTime với Clock

Khi quy tắc nghiệp vụ phụ thuộc ngày theo múi giờ, hãy dùng overload nhận `Clock` thay vì gọi trực tiếp `LocalDate.now()` hoặc `ZonedDateTime.now()`.

Ví dụ, xác định một phiếu có còn hiệu lực trong ngày hết hạn theo múi giờ của cửa hàng:

```java
import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneId;

public final class DailyVoucherPolicy {
    private final Clock clock;
    private final ZoneId businessZone;

    public DailyVoucherPolicy(Clock clock, ZoneId businessZone) {
        this.clock = clock;
        this.businessZone = businessZone;
    }

    public boolean isValidOn(LocalDate lastValidDate) {
        LocalDate today = LocalDate.now(clock.withZone(businessZone));
        return !today.isAfter(lastValidDate);
    }
}
```

Kiểm thử tại cuối ngày theo múi giờ cụ thể:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;

class DailyVoucherPolicyTest {
    @Test
    void voucherRemainsValidOnLastCalendarDateInBusinessZone() {
        ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
        Instant instant = Instant.parse("2026-06-01T16:30:00Z");
        Clock clock = Clock.fixed(instant, ZoneId.of("UTC"));
        DailyVoucherPolicy policy = new DailyVoucherPolicy(clock, businessZone);

        assertTrue(policy.isValidOn(LocalDate.of(2026, 6, 1)));
    }
}
```

Thời điểm `2026-06-01T16:30:00Z` tương ứng ngày 2 tháng 6 ở Việt Nam, nên ví dụ trên sẽ không đúng nếu mục tiêu là ngày 1 tháng 6 theo `Asia/Ho_Chi_Minh`. Để minh họa đúng ranh giới ngày cuối cùng ở Việt Nam, chọn thời điểm trước nửa đêm địa phương, chẳng hạn:

```java
Instant instant = Instant.parse("2026-06-01T16:30:00Z"); // 23:30 tại Việt Nam
```

Khi đó ngày địa phương vẫn là 1 tháng 6 và phiếu còn hiệu lực trong ngày cuối cùng. Hãy luôn chuyển thời điểm sang múi giờ nghiệp vụ trước khi rút ra `LocalDate`; cùng một `Instant` có thể thuộc hai ngày khác nhau ở hai múi giờ.

## Phân biệt Instant, LocalDateTime, ZoneId và Clock

Chọn đúng kiểu thời gian giúp tránh lỗi múi giờ và làm rõ hợp đồng:

| Kiểu | Ý nghĩa | Trường hợp sử dụng |
|---|---|---|
| `Instant` | Một thời điểm trên dòng thời gian UTC | Thời điểm tạo, hết hạn hoặc ghi nhận sự kiện |
| `LocalDate` | Ngày lịch không kèm giờ hoặc múi giờ | Ngày sinh, ngày nghỉ, ngày hiệu lực theo lịch |
| `LocalDateTime` | Ngày và giờ địa phương nhưng không xác định múi giờ | Giờ mở cửa theo lịch địa phương trước khi gắn vùng |
| `ZonedDateTime` | Ngày giờ gắn với múi giờ và quy tắc vùng | Lịch hẹn hoặc thời điểm theo khu vực cụ thể |
| `Duration` | Khoảng thời gian theo giây và nano giây | Thời lượng 90 phút, thời gian còn lại đến hạn |
| `Period` | Khoảng thời gian theo năm, tháng và ngày lịch | Cộng một tháng hoặc một năm theo lịch |
| `Clock` | Nguồn cung cấp thời điểm hiện tại và múi giờ | Tiêm thời gian vào logic nghiệp vụ và kiểm thử |

Không nên dùng `LocalDateTime` để đại diện cho một thời điểm toàn cầu nếu hệ thống cần so sánh hoặc trao đổi qua nhiều múi giờ. Dùng `Instant` cho mốc toàn cục và chuyển sang `ZonedDateTime` hoặc `LocalDate` ở ranh giới hiển thị/nghiệp vụ.

## Clock.offset và Clock.tick trong kiểm thử

`Clock.offset` tạo clock có thời gian dịch chuyển so với clock gốc. Nó hữu ích khi cần kiểm tra logic ở một thời điểm tương lai hoặc quá khứ mà không thay đổi dữ liệu gốc:

```java
Clock base = Clock.fixed(
    Instant.parse("2026-06-01T09:00:00Z"),
    ZoneOffset.UTC
);

Clock oneHourLater = Clock.offset(base, Duration.ofHours(1));
assertEquals(
    Instant.parse("2026-06-01T10:00:00Z"),
    oneHourLater.instant()
);
```

`Clock.tick` tạo clock chỉ cập nhật theo một nhịp, chẳng hạn mỗi giây hoặc mỗi phút. Nó có thể hữu ích khi ứng dụng chủ động làm tròn thời gian theo độ phân giải nhất định. Tuy nhiên, không nên dùng `tick` chỉ để làm kiểm thử ổn định nếu hợp đồng không có quy tắc làm tròn thời gian; dùng `fixed` sẽ rõ ràng hơn cho một thời điểm xác định.

## Đo thời gian thực thi cần đồng hồ đơn điệu

Một nhầm lẫn quan trọng là dùng `Clock` để đo một thao tác mất bao lâu. `Clock` mô tả thời gian lịch; nó có thể nhảy tiến hoặc lùi khi đồng hồ hệ thống được điều chỉnh. Để đo thời gian trôi qua trong cùng một tiến trình, Java cung cấp `System.nanoTime()`.

Ví dụ đo thời gian một thao tác:

```java
long startedAt = System.nanoTime();
performOperation();
long elapsedNanos = System.nanoTime() - startedAt;
```

Không dùng `Instant.now()` hoặc `clock.instant()` để đo latency hay timeout thực thi. Nếu đồng hồ hệ thống bị chỉnh lùi, phép trừ giữa hai thời điểm lịch có thể cho kết quả sai đối với thời lượng thực tế.

Nếu logic cần kiểm thử việc đo thời lượng, có thể bọc nguồn đơn điệu bằng một abstraction nhỏ:

```java
@FunctionalInterface
interface Ticker {
    long readNanos();
}

final class ElapsedTimer {
    private final Ticker ticker;
    private final long startedAt;

    ElapsedTimer(Ticker ticker) {
        this.ticker = ticker;
        this.startedAt = ticker.readNanos();
    }

    long elapsedNanos() {
        return ticker.readNanos() - startedAt;
    }
}
```

Trong môi trường thật, triển khai `Ticker` bằng `System::nanoTime`. Trong kiểm thử, dùng một ticker điều khiển được:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ElapsedTimerTest {
    @Test
    void reportsElapsedTimeFromMonotonicTicker() {
        long[] current = {1_000L};
        Ticker ticker = () -> current[0];
        ElapsedTimer timer = new ElapsedTimer(ticker);

        current[0] = 4_500L;

        assertEquals(3_500L, timer.elapsedNanos());
    }
}
```

Đây là một abstraction riêng cho thời gian đơn điệu, không thay thế `Clock` trong logic ngày giờ nghiệp vụ. Hãy dùng `Duration` để biểu diễn thời lượng ở API khi phù hợp, và chỉ chuyển sang nano giây tại ranh giới cần đo hoặc so sánh hiệu năng.

## Những lỗi thường gặp khi kiểm thử thời gian

- **Gọi `Instant.now()` trực tiếp trong logic:** kiểm thử phụ thuộc thời điểm chạy. Truyền `Clock` qua constructor hoặc tham số.
- **Dùng `Thread.sleep()` để đợi thời gian:** kiểm thử chậm và chập chờn. Dùng `Clock.fixed` hoặc nguồn thời gian giả lập.
- **Kiểm tra ranh giới không rõ ràng:** chỉ thử trước hoặc sau hạn mà bỏ qua đúng tại hạn. Viết ví dụ cho cả ba vị trí khi chính sách cần phân biệt.
- **Nhầm múi giờ với thời điểm:** `LocalDate` thay đổi theo vùng. Chuyển từ `Instant` sang múi giờ nghiệp vụ trước khi lấy ngày.
- **Dùng múi giờ mặc định của máy:** kết quả khác nhau giữa máy phát triển và CI. Chỉ định `ZoneId` rõ ràng, thường dùng UTC cho lưu trữ và vùng nghiệp vụ cho lịch địa phương.
- **Dùng `Clock` đo latency:** đồng hồ lịch có thể bị điều chỉnh. Dùng `System.nanoTime()` hoặc abstraction đơn điệu.
- **Nhầm `Duration` với `Period`:** một tháng lịch không luôn bằng số ngày cố định. Chọn kiểu theo quy tắc thời gian thực hay lịch.
- **Không quyết định thời lượng âm:** dịch vụ tính thời gian còn lại có thể trả số âm sau hạn. Ghi rõ hợp đồng có giữ dấu hay chặn ở `Duration.ZERO`.
- **Dùng `Clock.tick` không đúng mục đích:** làm tròn thời gian có thể che giấu sai lệch nếu hệ thống không cam kết độ phân giải đó.
- **Chia sẻ clock mutable tự tạo giữa các kiểm thử:** trạng thái thời gian của ca trước ảnh hưởng ca sau. Ưu tiên `Clock.fixed` bất biến hoặc tạo clock mới cho mỗi ca.

## Quy trình áp dụng trong TDD

Khi phát triển logic phụ thuộc thời gian, có thể thực hiện theo các bước:

1. **Xác định loại thời gian:** thời điểm lịch, ngày theo múi giờ, thời lượng nghiệp vụ hay thời gian đo thực thi.
2. **Làm rõ ranh giới:** quy tắc xảy ra trước, đúng tại hay sau mốc? Dùng múi giờ nào? Thời lượng âm được xử lý ra sao?
3. **Viết một kiểm thử với thời gian xác định:** tạo `Clock.fixed` hoặc ticker điều khiển được và mô tả kết quả mong đợi.
4. **Chạy Red:** xác nhận kiểm thử thất bại vì hành vi chưa được triển khai.
5. **Tiêm nguồn thời gian:** truyền `Clock` hoặc `Ticker` qua constructor, không gọi trực tiếp nguồn toàn cục trong logic cần kiểm soát.
6. **Green:** viết mã tối thiểu để đáp ứng ví dụ.
7. **Mở rộng trường hợp biên:** thêm ví dụ trước, đúng tại và sau hạn, qua ngày hoặc qua múi giờ nếu có liên quan.
8. **Refactor:** giữ nguồn thời gian ở ranh giới thành phần, loại bỏ lời gọi đồng hồ trực tiếp và chạy lại bộ kiểm thử.

Trong code review, hãy tìm các lời gọi `now()` hoặc `currentTimeMillis()` nằm sâu trong logic nghiệp vụ, kiểm tra việc chỉ định múi giờ và xác nhận rằng phép đo thời lượng dùng nguồn đơn điệu. Những điểm này thường là nguyên nhân làm kiểm thử thời gian không ổn định.

## Checklist rà soát

- [ ] Logic nghiệp vụ nhận `Clock` qua constructor hoặc tham số thay vì tự gọi đồng hồ hệ thống.
- [ ] Kiểm thử dùng `Clock.fixed` cho thời điểm xác định.
- [ ] Các ranh giới trước, đúng tại và sau hạn được kiểm tra khi cần.
- [ ] Múi giờ nghiệp vụ được chỉ định rõ, không phụ thuộc cấu hình máy.
- [ ] `Instant`, `LocalDate`, `ZonedDateTime`, `Duration` và `Period` được dùng đúng ngữ nghĩa.
- [ ] Hợp đồng quy định rõ cách xử lý thời lượng âm hoặc thời điểm đã quá hạn.
- [ ] Không dùng `Thread.sleep()` để kiểm thử logic thời gian.
- [ ] Không dùng `Clock` để đo thời gian thực thi; dùng `System.nanoTime()` hoặc `Ticker` đơn điệu.
- [ ] Mỗi kiểm thử có nguồn thời gian riêng hoặc bất biến, không chia sẻ trạng thái ngoài ý muốn.

## Kết luận

Truyền `Clock` giúp tách nguồn thời gian khỏi logic nghiệp vụ và làm kiểm thử thời điểm trở nên xác định. Dùng `Clock.fixed` để kiểm tra mốc trước, đúng tại và sau hạn; dùng `Clock.offset` khi cần dịch thời gian và chỉ định `ZoneId` rõ ràng cho quy tắc theo ngày địa phương. Với thời lượng nghiệp vụ, kết hợp `Clock` và `Duration`; với thời gian đo thực thi, dùng nguồn đơn điệu như `System.nanoTime()` thay vì Clock. Khi nguồn thời gian được kiểm soát ngay từ bước Red, kiểm thử nhanh và lặp lại được, giúp triển khai và refactor an toàn hơn.
