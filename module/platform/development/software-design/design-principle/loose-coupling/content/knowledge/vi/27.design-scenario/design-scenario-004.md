# Tách nguồn thời gian khỏi quy tắc tính hạn sử dụng

## Bối cảnh tình huống

Một hệ thống quản lý gói dịch vụ cần xác định ngày hết hạn và quyền truy cập của khách hàng. Một gói có thể có thời hạn 30 ngày, 12 tháng hoặc kết thúc vào cuối ngày làm việc theo múi giờ của khách hàng. Khi người dùng gia hạn, hệ thống cần tính hạn mới dựa trên chính sách: cộng thời hạn vào ngày hiện tại, cộng tiếp từ hạn cũ nếu còn hiệu lực, hoặc bắt đầu từ thời điểm gia hạn nếu gói đã hết hạn.

Phiên bản đầu tiên gọi trực tiếp `Instant.now()` hoặc `LocalDate.now()` ở nhiều nơi. Unit test phải phụ thuộc thời gian thật, chạy gần nửa đêm có thể cho kết quả khác nhau, và việc đổi quy tắc gia hạn buộc phải sửa code đang đọc đồng hồ hệ thống.

Đây là một tình huống thiết kế liên kết lỏng: nguồn thời gian là một dependency môi trường, còn cách xác định hạn sử dụng là quy tắc nghiệp vụ. Tách hai trách nhiệm giúp thay nguồn thời gian, kiểm thử các mốc biên và thay chính sách mà không làm chúng phụ thuộc lẫn nhau.

Sau bài học, bạn có thể:

- Nhận diện việc đọc đồng hồ hệ thống bị rải rác trong logic nghiệp vụ.
- Tách nguồn thời gian khỏi policy tính hạn bằng `Clock` hoặc một abstraction tương đương.
- Phân biệt `Instant`, `LocalDate`, `LocalDateTime`, `ZonedDateTime`, `ZoneId`, `Duration` và `Period`.
- Xác định rõ hạn sử dụng là inclusive hay exclusive và cách xử lý thời điểm biên.
- Thiết kế quy tắc theo lịch địa phương, múi giờ, DST và ngày làm việc.
- Kiểm thử tất định bằng `Clock.fixed()` và các thời điểm được kiểm soát.
- Lắp nguồn thời gian ở composition root/Spring và tránh phụ thuộc vào đồng hồ toàn cục.

## 1. Nhận diện vấn đề trong thiết kế ban đầu

Giả sử dịch vụ cấp gói 30 ngày:

```java
public final class SubscriptionService {
    public Subscription activate(CustomerId customerId) {
        Instant now = Instant.now();
        Instant expiresAt = now.plus(Duration.ofDays(30));

        Subscription subscription = new Subscription(
            customerId,
            now,
            expiresAt
        );

        // Lưu subscription...
        return subscription;
    }
}
```

Đoạn code có vẻ đơn giản, nhưng `SubscriptionService` vừa thực hiện use case vừa tự chọn nguồn thời gian. Một class khác có thể đọc `LocalDate.now()` theo múi giờ mặc định của máy. Một job gia hạn có thể dùng `ZonedDateTime.now()` theo cấu hình khác. Khi đó các thành phần có thể không thống nhất về cùng một khái niệm “hiện tại”.

### 1.1. Những vấn đề phát sinh

- **Test không tất định:** test chạy hôm nay và ngày mai có thể cho kết quả khác nhau.
- **Khó kiểm tra thời điểm biên:** khó tái hiện chính xác thời điểm ngay trước hoặc ngay sau khi hết hạn.
- **Phụ thuộc môi trường:** `LocalDate.now()` mặc định lấy múi giờ hệ thống; máy chạy ở vùng khác có thể tính ngày khác.
- **Quy tắc và nguồn thời gian bị trộn:** thay cách lấy thời gian có thể buộc sửa policy nghiệp vụ.
- **Nhiều nguồn “now”:** các bước trong cùng một use case có thể đọc thời gian ở những thời điểm hơi khác nhau.
- **Khó mô phỏng thời gian tương lai/quá khứ:** kiểm tra gia hạn, grace period hoặc dữ liệu cũ đòi hỏi chờ hoặc sửa system clock.

### 1.2. Phân biệt hai câu hỏi

**Nguồn thời gian** trả lời: “Bây giờ là thời điểm nào theo clock mà ứng dụng tin cậy?”

**Quy tắc tính hạn** trả lời: “Với thời điểm tham chiếu, thời hạn và chính sách của gói, hạn sử dụng phải là khi nào?”

Hai câu hỏi có thể được xử lý ở hai thành phần riêng. Policy không cần tự đọc đồng hồ; caller cung cấp thời điểm tham chiếu.

## 2. Mô hình hóa thời gian đúng với ý nghĩa nghiệp vụ

Trước khi refactor, cần xác định “hạn sử dụng” biểu diễn một thời điểm tuyệt đối hay một ngày trên lịch địa phương. Chọn sai kiểu thời gian có thể làm policy sai dù đã inject `Clock`.

### 2.1. Các kiểu thời gian trong Java

| Kiểu | Ý nghĩa | Dùng khi |
|---|---|---|
| `Instant` | Một thời điểm tuyệt đối trên timeline UTC | Thời điểm tạo, thanh toán, hết hiệu lực chính xác |
| `LocalDate` | Ngày lịch không có giờ/múi giờ | Hạn nộp hồ sơ vào một ngày địa phương |
| `LocalTime` | Giờ trên đồng hồ không có ngày/múi giờ | Giờ mở cửa hằng ngày |
| `LocalDateTime` | Ngày và giờ không gắn múi giờ | Dữ liệu lịch địa phương cần ghép với `ZoneId` sau |
| `ZonedDateTime` | Ngày giờ cùng múi giờ cụ thể | Tính thời điểm theo lịch của một khu vực |
| `OffsetDateTime` | Ngày giờ với offset UTC cố định | Trao đổi timestamp có offset |
| `ZoneId` | Quy tắc múi giờ, gồm lịch sử và DST | `Asia/Ho_Chi_Minh`, `Europe/Paris` |
| `Duration` | Khoảng thời gian theo giây/nanosecond | 24 giờ, 30 × 24 giờ, timeout |
| `Period` | Khoảng thời gian theo năm/tháng/ngày lịch | 1 tháng, 1 năm, 30 ngày lịch |

### 2.2. Instant và LocalDate không thể thay thế tùy ý

Nếu hợp đồng nói gói hết hạn đúng tại một thời điểm, lưu `Instant`:

```java
Instant expiresAt = activatedAt.plus(Duration.ofDays(30));
```

Nếu hợp đồng nói gói có hiệu lực đến hết ngày 30/06 theo múi giờ của khách hàng, mô hình hóa `LocalDate` cùng `ZoneId` hoặc quy đổi thành một `Instant` kết thúc ngày theo múi giờ đã xác định.

Không lưu một `LocalDateTime` rồi giả định nó tự xác định được một thời điểm tuyệt đối. Khi thiếu `ZoneId` hoặc offset, giá trị có thể mơ hồ trong vùng có DST.

### 2.3. Duration và Period khác nhau

`Duration.ofDays(30)` là 30 khoảng 24 giờ. `Period.ofMonths(1)` là một tháng theo lịch. Hai giá trị này không tương đương.

Ví dụ, một gói “một tháng” kích hoạt ngày 31 có thể cần quy tắc cụ thể cho tháng kế tiếp không có ngày 31: lùi về ngày cuối tháng, từ chối, hoặc áp dụng một cách tính đã được hợp đồng quy định.

Hãy để business rule quyết định ý nghĩa, không để lựa chọn kiểu Java vô tình quyết định chính sách.

## 3. Đưa nguồn thời gian thành dependency

Java cung cấp `java.time.Clock`, một abstraction đọc thời gian có thể thay thế. `Clock` cho phép production dùng đồng hồ hệ thống và test dùng clock cố định.

### 3.1. Inject Clock qua constructor

```java
public final class SubscriptionService {
    private final Clock clock;
    private final SubscriptionRepository subscriptions;
    private final ExpirationPolicy expirationPolicy;

    public SubscriptionService(
            Clock clock,
            SubscriptionRepository subscriptions,
            ExpirationPolicy expirationPolicy) {
        this.clock = clock;
        this.subscriptions = subscriptions;
        this.expirationPolicy = expirationPolicy;
    }

    public Subscription activate(
            CustomerId customerId,
            SubscriptionPlan plan) {
        Instant activatedAt = clock.instant();
        Instant expiresAt = expirationPolicy.expiresAt(activatedAt, plan);

        Subscription subscription = new Subscription(
            customerId,
            activatedAt,
            expiresAt
        );
        subscriptions.save(subscription);
        return subscription;
    }
}
```

Service lấy một thời điểm tham chiếu rồi truyền vào policy. Trong cùng use case, dùng cùng `activatedAt` để tính các giá trị phụ thuộc thời điểm đó, thay vì đọc clock nhiều lần.

### 3.2. Production clock

```java
Clock clock = Clock.systemUTC();
```

`Clock.systemUTC()` cung cấp thời điểm từ đồng hồ hệ thống dưới dạng clock gắn UTC. Nó phù hợp khi domain lưu và so sánh các thời điểm tuyệt đối. Nếu policy cần ngày địa phương, chuyển `Instant` sang `ZoneId` được cung cấp tường minh.

### 3.3. Không cần tự tạo interface Clock nếu Java đã đủ

`java.time.Clock` thường đã là abstraction đủ nhỏ. Chỉ tạo `TimeProvider` riêng nếu domain/application cần một contract hẹp hơn, chẳng hạn chỉ cho phép lấy `Instant` và tổ chức muốn che API của Java time:

```java
public interface TimeProvider {
    Instant now();
}

public final class SystemTimeProvider implements TimeProvider {
    private final Clock clock;

    public SystemTimeProvider(Clock clock) {
        this.clock = clock;
    }

    @Override
    public Instant now() {
        return clock.instant();
    }
}
```

Không nên bọc `Clock` chỉ để đổi tên mà không có lợi ích về ngữ nghĩa, kiểm soát hoặc tương thích. Thêm abstraction cũng có chi phí: thêm type, implementation và wiring.

## 4. Tách policy tính hạn khỏi Clock

Policy nên nhận dữ liệu cần thiết như thời điểm bắt đầu, thời hạn, loại gói, múi giờ hoặc lịch nghiệp vụ. Nó trả kết quả theo quy tắc, không tự đọc thời gian toàn cục.

### 4.1. Policy đơn giản theo thời lượng

```java
public interface ExpirationPolicy {
    Instant expiresAt(Instant startsAt, SubscriptionPlan plan);
}

public final class FixedDurationExpirationPolicy implements ExpirationPolicy {
    @Override
    public Instant expiresAt(Instant startsAt, SubscriptionPlan plan) {
        return startsAt.plus(plan.duration());
    }
}
```

`ExpirationPolicy` không cần biết thời gian hiện tại. Cùng input luôn tạo cùng output, nên dễ kiểm thử và có thể dùng trong nhiều môi trường.

### 4.2. Policy theo tháng lịch

```java
public final class CalendarMonthExpirationPolicy {
    public LocalDate expiresOn(LocalDate startsOn, int months) {
        return startsOn.plusMonths(months);
    }
}
```

`LocalDate.plusMonths()` có quy tắc xử lý ngày không tồn tại bằng cách điều chỉnh về ngày hợp lệ cuối tháng. Nếu hợp đồng nghiệp vụ yêu cầu cách khác, cần triển khai rõ và viết test cho các ngày 29, 30, 31.

### 4.3. Policy theo ngày địa phương và múi giờ

```java
public final class LocalDateExpirationPolicy {
    public Instant endExclusive(
            LocalDate lastValidDate,
            ZoneId customerZone) {
        return lastValidDate.plusDays(1)
            .atStartOfDay(customerZone)
            .toInstant();
    }
}
```

Ở đây policy trả về mốc kết thúc dạng exclusive: thời điểm bắt đầu ngày sau ngày cuối cùng còn hiệu lực. Cách biểu diễn này giúp kiểm tra quyền truy cập bằng phép so sánh đơn giản `now.isBefore(endExclusive)`.

`atStartOfDay(zone)` áp dụng quy tắc múi giờ cho ngày đó. Không tự cộng 24 giờ vào một `Instant` để tìm ngày kế tiếp nếu ý nghĩa nghiệp vụ là “ngày lịch tiếp theo” tại một múi giờ.

## 5. Xác định rõ semantics của hạn sử dụng

Từ “hết hạn ngày 30/06” có thể được hiểu theo ít nhất hai cách:

1. Không còn hiệu lực từ 00:00 đầu ngày 30/06.
2. Có hiệu lực hết ngày 30/06 và hết hiệu lực từ 00:00 ngày 01/07.

Nếu hợp đồng không nói rõ, các service có thể triển khai khác nhau.

### 5.1. Inclusive end và exclusive end

Một cách an toàn là lưu khoảng hiệu lực theo dạng `[startsAt, endsAtExclusive)`:

```java
public record ValidityWindow(Instant startsAt, Instant endsAtExclusive) {
    public boolean contains(Instant instant) {
        return !instant.isBefore(startsAt)
            && instant.isBefore(endsAtExclusive);
    }
}
```

Khoảng này bao gồm thời điểm bắt đầu nhưng không bao gồm thời điểm kết thúc. Hai khoảng liên tiếp có thể chạm nhau mà không bị chồng lấn:

```text
Gói A: [2026-06-01T00:00Z, 2026-07-01T00:00Z)
Gói B: [2026-07-01T00:00Z, 2026-08-01T00:00Z)
```

Tại đúng `2026-07-01T00:00Z`, gói A đã hết hiệu lực và gói B bắt đầu có hiệu lực.

### 5.2. Tránh biểu diễn “23:59:59.999999999”

Không nên tạo mốc cuối ngày bằng cách trừ một nanosecond hoặc millisecond khỏi ngày kế tiếp rồi lưu như một giá trị inclusive. Độ chính xác timestamp có thể khác nhau giữa database, message format và runtime.

Dùng mốc đầu ngày kế tiếp theo zone và semantics exclusive sẽ rõ ràng hơn. Nếu database lưu timestamp với độ chính xác thấp hơn, phép so sánh vẫn ổn định.

### 5.3. Tách thời điểm hết hạn khỏi trạng thái nghiệp vụ

Một subscription có `expiresAt` đã qua chưa chắc tự động chuyển trạng thái thành `EXPIRED` nếu workflow cần job hoặc sự kiện cập nhật. Có thể phân biệt:

- **Validity:** quyền truy cập còn hiệu lực tại thời điểm kiểm tra hay không.
- **Lifecycle state:** subscription đang ở trạng thái ACTIVE, SUSPENDED, CANCELLED hoặc EXPIRED.
- **Processing status:** job hết hạn đã xử lý hay chưa.

Không dùng một timestamp để thay thế toàn bộ state machine. Nếu có độ trễ giữa thời điểm hết hạn và job cập nhật trạng thái, API cần quyết định dựa trên validity hay persisted lifecycle state.

## 6. Múi giờ và DST

Quy tắc theo ngày địa phương cần một `ZoneId` rõ ràng. Múi giờ không chỉ là một offset cố định; nó chứa quy tắc lịch sử và daylight saving time (DST) có thể làm giờ địa phương nhảy tới hoặc lùi.

### 6.1. Không dựa vào system default zone

Code như:

```java
LocalDate today = LocalDate.now();
```

ngầm dùng múi giờ mặc định của máy. Khi ứng dụng chạy trong container hoặc region khác, kết quả có thể thay đổi.

Hãy dùng:

```java
LocalDate today = LocalDate.now(clock.withZone(customerZone));
```

hoặc:

```java
LocalDate today = clock.instant()
    .atZone(customerZone)
    .toLocalDate();
```

Ở đây `customerZone` phải đến từ cấu hình hoặc dữ liệu nghiệp vụ đã được xác thực, không lấy tùy tiện từ timezone mặc định của host.

### 6.2. ZoneId khác offset

`+07:00` là offset tại một thời điểm. `Asia/Ho_Chi_Minh` là định danh múi giờ có quy tắc. Nếu chính sách phụ thuộc lịch địa phương qua nhiều năm, lưu `ZoneId` có ý nghĩa hơn một offset cố định.

Với thời điểm tuyệt đối, lưu `Instant` (UTC). Với ngày hoặc lịch làm việc, lưu thêm `ZoneId` hoặc business calendar tương ứng để có thể diễn giải lại chính sách.

### 6.3. DST tạo ngày không dài đúng 24 giờ

Ở khu vực có DST, một ngày địa phương có thể dài 23 hoặc 25 giờ. Nếu hợp đồng là “thêm một ngày lịch”, hãy dùng `LocalDate.plusDays(1)` rồi chuyển qua `ZoneId`. Nếu hợp đồng là “thêm đúng 24 giờ”, dùng `Duration.ofHours(24)`.

Hai quy tắc này khác nhau và cần được mô tả theo ngôn ngữ nghiệp vụ.

## 7. Các chính sách gia hạn thường gặp

Tách clock khỏi policy giúp thể hiện rõ các cách gia hạn mà không lặp code đọc thời gian.

### 7.1. Gia hạn nối tiếp từ hạn hiện tại

Nếu subscription vẫn còn hiệu lực, cộng thời hạn mới từ hạn cũ; nếu đã hết hạn, bắt đầu từ thời điểm hiện tại:

```java
public final class RenewalPolicy {
    public Instant nextExpiry(
            Instant now,
            Instant currentExpiry,
            Duration extension) {
        Instant base = currentExpiry.isAfter(now) ? currentExpiry : now;
        return base.plus(extension);
    }
}
```

Policy nhận `now` từ caller. Nó không gọi `Instant.now()` bên trong.

### 7.2. Gia hạn theo tháng lịch

```java
public LocalDate nextCalendarExpiry(
        LocalDate today,
        LocalDate currentExpiry,
        Period extension) {
    LocalDate base = currentExpiry.isAfter(today) ? currentExpiry : today;
    return base.plus(extension);
}
```

Nếu hạn hiện tại là ngày cuối tháng, cần xác định việc cộng một tháng sẽ lùi về ngày cuối tháng tiếp theo hay áp dụng một chính sách khác. Viết test để biến quyết định đó thành hợp đồng.

### 7.3. Grace period

Grace period có thể được tính từ `expiresAt` hoặc từ thời điểm hệ thống ghi nhận việc hết hạn. Hai cách có semantics khác nhau nếu job xử lý trễ.

```java
public Instant graceEndsAt(Instant expiresAt, Duration gracePeriod) {
    return expiresAt.plus(gracePeriod);
}
```

Không dùng thời điểm job chạy làm mốc nếu chính sách yêu cầu grace period bắt đầu ngay khi gói hết hạn. Thời điểm tham chiếu phải được xác định từ domain rule.

### 7.4. Ngày làm việc và ngày nghỉ

Một số hạn sử dụng hoặc thời hạn phản hồi được tính theo ngày làm việc, không phải ngày lịch. Khi đó cần `BusinessCalendar` hoặc policy lịch làm việc để biết ngày nghỉ, ngày lễ và cuối tuần.

```java
public interface BusinessCalendar {
    LocalDate nextBusinessDay(LocalDate date, Region region);
}
```

Đừng nhúng danh sách ngày nghỉ vào `Clock`. Clock chỉ cung cấp thời điểm hiện tại; lịch làm việc là một dependency/policy khác.

## 8. Kiểm thử tất định với Clock.fixed

Sau khi inject clock, test có thể cố định thời điểm để tái hiện chính xác trường hợp nghiệp vụ.

```java
class SubscriptionServiceTest {
    private static final Instant NOW = Instant.parse("2026-06-15T10:00:00Z");

    @Test
    void activatesSubscriptionForThirtyDays() {
        Clock clock = Clock.fixed(NOW, ZoneOffset.UTC);
        SubscriptionRepository repository = new InMemorySubscriptionRepository();
        ExpirationPolicy policy = (start, plan) -> start.plus(Duration.ofDays(30));
        SubscriptionService service = new SubscriptionService(clock, repository, policy);

        Subscription subscription = service.activate(
            new CustomerId("C-101"),
            SubscriptionPlan.thirtyDays()
        );

        assertEquals(NOW, subscription.activatedAt());
        assertEquals(NOW.plus(Duration.ofDays(30)), subscription.expiresAt());
    }
}
```

Test không cần chờ 30 ngày hoặc sửa đồng hồ hệ điều hành. Nó luôn chạy với cùng input và cùng kết quả.

### 8.1. Clock.fixed và Clock.offset

- `Clock.fixed(instant, zone)` trả cùng một thời điểm trong mọi lần đọc.
- `Clock.offset(baseClock, duration)` tạo clock lệch một khoảng so với clock nền, hữu ích cho một số test mô phỏng.
- `Clock.system(zone)` dùng đồng hồ hệ thống với zone cụ thể.

Với test cần tiến thời gian từng bước, có thể viết `Clock` test-controlled riêng hoặc dùng một abstraction có thể advance. Không nên sleep thật để đợi thời gian trôi qua.

### 8.2. Kiểm tra thời điểm biên

Với validity window `[start, endExclusive)`, cần test:

| Thời điểm | Kết quả mong đợi |
|---|---|
| `start - 1 ns` | Chưa có hiệu lực |
| `start` | Có hiệu lực |
| `endExclusive - 1 ns` | Còn hiệu lực |
| `endExclusive` | Hết hiệu lực |
| `endExclusive + 1 ns` | Hết hiệu lực |

Các test này phát hiện lỗi dùng `isBefore`/`isAfter` sai chiều hoặc dùng inclusive/exclusive không nhất quán.

### 8.3. Kiểm tra thời điểm được đọc một lần

Nếu use case gọi `clock.instant()` nhiều lần, kết quả có thể khác nhau khi test dùng clock tăng dần hoặc khi chạy thật qua ranh giới giây/ngày. Với nghiệp vụ cần một mốc nhất quán, đọc một lần ở đầu use case và truyền giá trị đó xuống các policy.

## 9. Kiểm thử lịch địa phương và ngày cuối tháng

Một test chỉ dùng UTC và ngày giữa tháng không đủ bao phủ policy lịch.

### 9.1. Kiểm thử tháng ngắn

```java
@Test
void addsOneMonthToEndOfLongMonthUsingCalendarRule() {
    LocalDate start = LocalDate.of(2026, 1, 31);

    LocalDate result = start.plusMonths(1);

    assertEquals(LocalDate.of(2026, 2, 28), result);
}
```

Test thể hiện rõ semantics Java đang dùng. Nếu business yêu cầu một quy tắc khác, thay implementation và expected value theo chính sách đã thống nhất.

### 9.2. Kiểm thử ngày lịch trong múi giờ

```java
@Test
void endsAtStartOfNextLocalDay() {
    ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
    LocalDate lastValidDay = LocalDate.of(2026, 6, 30);

    Instant end = lastValidDay.plusDays(1)
        .atStartOfDay(zone)
        .toInstant();

    assertEquals(
        LocalDateTime.of(2026, 7, 1, 0, 0),
        end.atZone(zone).toLocalDateTime()
    );
}
```

### 9.3. Kiểm thử DST

Với zone có DST, chọn ngày chuyển đổi xuân/thu và xác nhận chính sách. Không nên hardcode rằng mọi ngày có 24 giờ.

```java
ZoneId zone = ZoneId.of("Europe/Paris");
LocalDate dayBeforeTransition = LocalDate.of(2026, 3, 29);

Instant start = dayBeforeTransition.atStartOfDay(zone).toInstant();
Instant nextDay = dayBeforeTransition.plusDays(1).atStartOfDay(zone).toInstant();
Duration elapsed = Duration.between(start, nextDay);
```

Test nên kiểm tra quy tắc lịch mà sản phẩm cần, không chỉ xác nhận một con số cố định cho mọi zone. Cơ sở dữ liệu timezone của JDK cũng được cập nhật theo thay đổi quy định, nên build/runtime cần được duy trì.

## 10. Tích hợp Clock với Spring

Spring có thể cung cấp `Clock` như một bean ở composition root:

```java
@Configuration
public class TimeConfiguration {
    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}
```

Service nhận `Clock` qua constructor:

```java
@Service
public class SubscriptionApplicationService {
    private final Clock clock;
    private final ExpirationPolicy expirationPolicy;

    public SubscriptionApplicationService(
            Clock clock,
            ExpirationPolicy expirationPolicy) {
        this.clock = clock;
        this.expirationPolicy = expirationPolicy;
    }
}
```

Nếu ứng dụng có nhiều clock với zone khác nhau, dùng qualifier hoặc cung cấp `Clock` UTC duy nhất và truyền `ZoneId` theo ngữ cảnh nghiệp vụ. Tránh để mỗi service tự tạo `Clock.systemDefaultZone()`.

### 10.1. Không để profile test làm thay đổi policy

Có thể thay bean `Clock` bằng `Clock.fixed()` trong test context. Policy không cần biết nó đang chạy trong production hay test; nó nhận giá trị thời gian qua dependency.

### 10.2. Cấu hình múi giờ riêng

Nếu hệ thống có múi giờ nghiệp vụ mặc định, khai báo rõ `ZoneId` hoặc configuration property. Nếu múi giờ thuộc khách hàng/chi nhánh, lưu và validate theo domain data. Không coi timezone của server là nguồn chân lý.

## 11. Clock hệ thống, đồng hồ monotonic và đồng hồ phân tán

Không phải mọi nhu cầu đo thời gian đều nên dùng `Clock`.

### 11.1. Wall clock

`Clock`/`Instant` biểu diễn thời gian lịch (wall clock), phù hợp để lưu timestamp, so sánh hạn và trao đổi giữa hệ thống. Wall clock có thể bị điều chỉnh bởi đồng bộ NTP, cấu hình máy hoặc thay đổi thời gian hệ thống.

### 11.2. Monotonic clock

Để đo elapsed time, timeout hoặc duration của một thao tác trong cùng tiến trình, nên dùng nguồn thời gian monotonic như `System.nanoTime()`. Nó không đại diện cho ngày giờ lịch và không nên lưu làm timestamp nghiệp vụ.

Ví dụ:

```java
long started = System.nanoTime();
try {
    performOperation();
} finally {
    long elapsedNanos = System.nanoTime() - started;
    metrics.recordDuration(Duration.ofNanos(elapsedNanos));
}
```

### 11.3. Không giả định đồng hồ các máy hoàn toàn đồng bộ

Trong hệ thống phân tán, clock của hai node có thể lệch nhau. Timestamp từ hai service không luôn cho biết thứ tự nhân quả chính xác. Dùng trace/span relationship, message sequence hoặc version để phân tích thứ tự; đừng dựa duy nhất vào timestamp wall clock.

Với deadline truyền qua network, cần quy định cách biểu diễn và tính thời gian còn lại. Không truyền giá trị monotonic từ process này sang process khác vì origin của nó không dùng chung.

## 12. Tái hiện và kiểm soát thời gian trong job/scheduler

Một scheduler có thể chạy job dọn subscription hết hạn mỗi phút. Job cần xác định thời điểm hiện tại, nhưng policy quyết định record nào đã hết hạn.

```java
public final class ExpirationJob {
    private final Clock clock;
    private final SubscriptionRepository subscriptions;

    public ExpirationJob(Clock clock, SubscriptionRepository subscriptions) {
        this.clock = clock;
        this.subscriptions = subscriptions;
    }

    public int expireDueSubscriptions() {
        Instant now = clock.instant();
        return subscriptions.markExpiredBefore(now);
    }
}
```

Query cần khớp semantics `endExclusive <= now` hoặc điều kiện tương đương. Job có thể chạy trễ hoặc chạy lại; cập nhật trạng thái cần idempotent và có concurrency control.

### 12.1. Scheduler time không phải business policy

Scheduler quyết định khi nào thử chạy công việc. Policy quyết định điều kiện hết hạn. Không nhúng “job chạy lúc 00:00” thành định nghĩa hạn nếu nghiệp vụ yêu cầu một mốc tuyệt đối khác.

### 12.2. Xử lý job chạy trễ

Nếu scheduler ngừng hoạt động một giờ, job tiếp theo cần xử lý tất cả subscription đã đến hạn, không chỉ các record hết hạn đúng tại phút trước. Query theo mốc hiện tại và trạng thái hiện tại thường phù hợp hơn giả định job chạy chính xác mỗi phút.

## 13. Lưu trữ và trao đổi hạn sử dụng

Khi lưu dữ liệu, chọn kiểu và quy ước nhất quán:

- thời điểm tuyệt đối: lưu UTC timestamp/`Instant`;
- ngày lịch: lưu date không kèm giờ;
- múi giờ nghiệp vụ: lưu `ZoneId` khi cần tái diễn giải lịch địa phương;
- thời hạn: lưu duration/period hoặc loại plan để policy có thể áp dụng lại;
- semantics: ghi rõ `endsAt` inclusive hay `endsAtExclusive`.

Không lưu chuỗi “30 ngày” nếu hệ thống cần biết đó là 30 × 24 giờ hay 30 ngày lịch. Nên lưu biểu diễn có kiểu như `Duration`, `Period` hoặc mã plan với quy tắc được version hóa.

### 13.1. API contract

Nếu API trả `expiresAt`, timestamp nên có timezone/offset rõ ràng, thường là ISO-8601 UTC:

```json
{
  "subscriptionId": "sub-204",
  "expiresAt": "2026-07-15T10:00:00Z",
  "validUntilExclusive": true
}
```

Nếu trả ngày lịch:

```json
{
  "validThrough": "2026-06-30",
  "timeZone": "Asia/Ho_Chi_Minh"
}
```

Consumer cần biết semantics và múi giờ để hiển thị đúng. Đừng gửi `LocalDateTime` không zone rồi để mỗi consumer tự đoán.

### 13.2. Version hóa thay đổi policy

Nếu quy tắc tính hạn thay đổi, có thể cần lưu policy version hoặc snapshot của các tham số áp dụng lúc kích hoạt. Nếu không, việc tính lại hạn của subscription cũ bằng policy mới có thể thay đổi kết quả lịch sử ngoài ý muốn.

## 14. Quy trình refactor trong tình huống này

### Bước 1: Tìm mọi nơi đọc thời gian trực tiếp

Tìm `Instant.now()`, `LocalDate.now()`, `ZonedDateTime.now()`, `new Date()` và các wrapper đọc system clock. Phân loại nơi dùng cho nghiệp vụ, logging, đo elapsed time và scheduler.

### Bước 2: Xác định ý nghĩa của hạn

Là thời điểm tuyệt đối, ngày lịch, thời điểm cuối ngày hay deadline theo business calendar? Hạn inclusive hay exclusive? Múi giờ nào được dùng?

### Bước 3: Đưa thời điểm tham chiếu vào use case

Inject `Clock` ở application service hoặc boundary phù hợp. Đọc một lần cho mỗi quyết định nghiệp vụ cần tính nhất quán.

### Bước 4: Tách policy thuần

Tạo policy nhận thời điểm bắt đầu, plan, zone hoặc calendar. Không để policy gọi system clock hoặc đọc environment.

### Bước 5: Chuyển đổi dữ liệu đúng kiểu

Dùng `Instant` cho thời điểm tuyệt đối, `LocalDate` cho ngày lịch, `ZoneId` cho quy tắc múi giờ, `Duration` cho khoảng thời gian chính xác và `Period` cho khoảng lịch.

### Bước 6: Lắp clock ở composition root

Production dùng system clock phù hợp. Test dùng fixed/test-controlled clock. Cấu hình zone ở boundary và truyền tường minh.

### Bước 7: Viết test biên

Test trước/đúng/sau thời điểm hết hạn, cuối tháng, ngày nhuận, DST, grace period và gia hạn. Kiểm tra cả query persistence và API contract.

### Bước 8: Loại bỏ nguồn thời gian ẩn

Sau khi chuyển các consumer, tránh để policy hoặc domain entity tự gọi `now()`. Dùng architecture/static checks nếu dự án cần bảo vệ quy tắc này.

### Bước 9: Theo dõi dữ liệu cũ và rollout

Nếu thay semantics inclusive/exclusive hoặc chuyển kiểu timestamp, cần migration, đối chiếu record và rollout tương thích. Không thay đổi hạn của khách hàng hiện tại mà không có quyết định nghiệp vụ.

## 15. Những lỗi thường gặp

- **Inject Clock nhưng policy vẫn gọi `Instant.now()`:** nguồn thời gian vẫn bị ẩn trong một phần logic.
- **Dùng `LocalDate.now()` mặc định:** kết quả phụ thuộc timezone của máy chạy.
- **Dùng `Duration.ofDays(30)` cho “một tháng”:** nhầm khoảng 30 × 24 giờ với tháng lịch.
- **Dùng `LocalDateTime` như timestamp tuyệt đối:** thiếu zone/offset nên có thể mơ hồ.
- **Cộng 24 giờ để sang ngày kế tiếp:** sai với chính sách ngày lịch ở vùng có DST.
- **Không định nghĩa inclusive/exclusive:** service và database có thể đánh giá khác nhau tại đúng mốc hết hạn.
- **Tạo mốc cuối ngày bằng nanosecond:** phụ thuộc độ chính xác timestamp và dễ lệch khi lưu trữ.
- **Đọc clock nhiều lần trong một use case:** các phép tính trong cùng giao dịch có thể dùng mốc khác nhau.
- **Dùng wall clock để đo timeout:** đồng hồ hệ thống bị chỉnh có thể làm duration sai; dùng monotonic clock.
- **Giả định clock các node đồng bộ hoàn hảo:** timestamp không luôn phản ánh thứ tự nhân quả.
- **Đưa business calendar vào Clock:** trộn nguồn thời gian với chính sách ngày nghỉ.
- **Test bằng sleep hoặc sửa system clock:** chậm, không ổn định và có thể ảnh hưởng môi trường khác.
- **Không lưu ZoneId khi cần diễn giải ngày địa phương:** không thể tái tạo đúng semantics về sau.
- **Tính lại hạn cũ bằng policy mới:** có thể làm thay đổi hợp đồng đã áp dụng cho khách hàng.

## 16. Checklist tự đánh giá

- [ ] Business logic có đọc system clock trực tiếp ở nhiều nơi không?
- [ ] Nguồn thời gian đã được inject qua `Clock` hoặc abstraction có lý do rõ chưa?
- [ ] Policy tính hạn nhận thời điểm tham chiếu thay vì tự đọc `now()` chưa?
- [ ] Đã chọn đúng `Instant`, `LocalDate`, `ZoneId`, `Duration` hoặc `Period` chưa?
- [ ] Hợp đồng có xác định rõ hạn inclusive hay exclusive không?
- [ ] Quy tắc ngày lịch có dùng zone tường minh và xử lý DST không?
- [ ] Quy tắc tháng đã định nghĩa hành vi cho ngày cuối tháng và năm nhuận chưa?
- [ ] Một use case có dùng một mốc thời gian nhất quán khi cần không?
- [ ] Wall clock và monotonic clock được dùng đúng mục đích không?
- [ ] Clock production được lắp ở composition root/Spring config không?
- [ ] Test dùng `Clock.fixed()` hoặc clock có thể điều khiển không?
- [ ] Test bao phủ ngay trước, đúng tại và ngay sau thời điểm hết hạn chưa?
- [ ] API/database lưu timestamp và zone với semantics rõ chưa?
- [ ] Migration có bảo vệ hạn đã cấp cho khách hàng hiện tại không?

## 17. Kết luận

Nguồn thời gian và quy tắc tính hạn là hai trách nhiệm khác nhau. Hãy inject `Clock` ở ranh giới ứng dụng, đọc một mốc tham chiếu nhất quán rồi truyền nó vào policy thuần. Chọn kiểu thời gian theo semantics: `Instant` cho thời điểm tuyệt đối, `LocalDate` và `ZoneId` cho ngày lịch, `Duration` cho khoảng chính xác và `Period` cho lịch tháng/năm. Định nghĩa rõ mốc hết hạn inclusive hay exclusive, xử lý DST và ngày cuối tháng, rồi kiểm thử bằng clock cố định. Cách tách này làm quy tắc dễ kiểm chứng, nguồn thời gian dễ thay thế và hành vi của hệ thống nhất quán giữa môi trường chạy và môi trường kiểm thử.
