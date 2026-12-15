# Tạo đường kiểm thử cho mã cũ rồi cải tiến thiết kế từng bước

Mã nguồn cũ (legacy code) thường được viết trước khi có bộ kiểm thử tự động đầy đủ. Một lớp có thể vừa đọc database, lấy ngày giờ hệ thống, tính quy tắc nghiệp vụ, cập nhật dữ liệu và gửi email. Khi chưa có đường kiểm thử đáng tin cậy, thay đổi cấu trúc rất rủi ro: một refactor tưởng như chỉ đổi cách tổ chức code có thể vô tình làm thay đổi kết quả, thứ tự side effect hoặc cách xử lý lỗi.

Mục tiêu của bài thực hành này là tạo một **đường kiểm thử an toàn** cho một luồng hiện có, rồi dùng đường đó để cải tiến thiết kế theo từng bước nhỏ. Ta sẽ bắt đầu bằng việc quan sát hành vi qua API công khai, chuẩn bị môi trường kiểm thử cô lập, ghi nhận hành vi hiện tại bằng characterization tests, tạo seam cho phụ thuộc ẩn, rút quy tắc thuần ra khỏi lớp cũ và tiếp tục phát triển theo Red–Green–Refactor.

Không cần viết lại toàn bộ hệ thống trước khi kiểm thử. Cần một lát cắt đủ nhỏ để chạy được, quan sát được và có thể cải tiến mà không làm mất kiểm soát.

## 1. Tình huống thực hành

Giả sử hệ thống đang có chức năng gia hạn thuê bao. Lớp cũ đọc thuê bao từ một DAO tĩnh, lấy ngày hiện tại trực tiếp, tính ngày hết hạn và phí theo gói, cập nhật database rồi gửi email xác nhận.

```java
import java.time.LocalDate;

public final class LegacyRenewalService {
    public RenewalResult renew(String subscriptionId) {
        Subscription subscription = LegacyDatabase.load(subscriptionId);
        if (subscription == null) {
            throw new SubscriptionNotFoundException(subscriptionId);
        }
        if (subscription.status() != SubscriptionStatus.ACTIVE) {
            throw new IllegalStateException("Subscription is not active");
        }

        LocalDate today = LocalDate.now();
        LocalDate baseDate = subscription.expiresOn().isBefore(today)
            ? today
            : subscription.expiresOn();
        LocalDate newExpiry = baseDate.plusMonths(1);

        long fee = subscription.plan() == Plan.PREMIUM
            ? 199_000L
            : 99_000L;

        Subscription renewed = subscription.withExpiry(newExpiry);
        LegacyDatabase.update(renewed);
        LegacyMailer.send(
            subscription.email(),
            "Subscription renewed: " + subscription.id()
        );

        return new RenewalResult(subscription.id(), newExpiry, fee);
    }
}
```

Đoạn code minh họa có một số đặc điểm làm việc kiểm thử khó hơn:

- `LegacyDatabase` là lời gọi tĩnh nên test không thể truyền repository fake trực tiếp.
- `LocalDate.now()` lấy ngày của máy chạy, khiến nhánh thuê bao đã hết hạn khó tái hiện ở một ngày cố định.
- `LegacyMailer.send(...)` tạo side effect bên ngoài.
- Quy tắc ngày gia hạn và phí nằm chung với thao tác đọc/ghi.
- Không thể quan sát rõ thứ tự đọc, cập nhật và gửi thông báo nếu chỉ nhìn vào kết quả trả về.

Các kiểu miền được rút gọn cho ví dụ:

```java
import java.time.LocalDate;

public enum Plan { BASIC, PREMIUM }

public enum SubscriptionStatus { ACTIVE, CANCELLED }

public record Subscription(
    String id,
    Plan plan,
    SubscriptionStatus status,
    LocalDate expiresOn,
    String email
) {
    public Subscription withExpiry(LocalDate newExpiry) {
        return new Subscription(id, plan, status, newExpiry, email);
    }
}

public record RenewalResult(String subscriptionId, LocalDate expiresOn, long fee) {}

public final class SubscriptionNotFoundException extends RuntimeException {
    public SubscriptionNotFoundException(String id) {
        super("Subscription not found: " + id);
    }
}
```

Đây là tình huống giả định để thực hành. Tên lớp, mức phí và chính sách gia hạn phải được thay bằng hợp đồng thật của hệ thống đang làm việc.

## 2. Bước đầu tiên: xác định hành vi cần bảo vệ

Trước khi sửa code, hãy xác định những điều người gọi có thể quan sát. Đừng bắt đầu bằng danh sách private method cần kiểm tra. Hãy mô tả hành vi của `renew(subscriptionId)` qua kết quả, trạng thái lưu và side effect.

Với chính sách minh họa, có thể lập bảng ví dụ ban đầu:

| Trạng thái ban đầu | Kết quả mong đợi | Side effect |
|---|---|---|
| Thuê bao ACTIVE, ngày hết hạn còn ở tương lai, gói BASIC | Ngày hết hạn tăng một tháng; phí 99.000 | Cập nhật thuê bao và yêu cầu gửi một email. |
| Thuê bao ACTIVE, ngày hết hạn còn ở tương lai, gói PREMIUM | Ngày hết hạn tăng một tháng; phí 199.000 | Cập nhật thuê bao và yêu cầu gửi một email. |
| Không tìm thấy ID | Ném `SubscriptionNotFoundException` | Không cập nhật và không gửi email. |
| Thuê bao không ACTIVE | Ném lỗi nghiệp vụ | Không cập nhật và không gửi email. |
| Thuê bao đã hết hạn | Ngày gia hạn tính từ ngày hiện tại rồi cộng một tháng | Cần kiểm soát clock để expected ổn định. |

Bảng này là kế hoạch ví dụ, chưa phải tất cả các test phải viết cùng lúc. Chọn một luồng nhỏ, dễ dựng fixture và ít phụ thuộc trước. Với ví dụ đầu tiên, dùng thuê bao ACTIVE có ngày hết hạn trong tương lai để tránh phụ thuộc vào ranh giới ngày thực tế. Sau khi tạo seam cho thời gian, bổ sung test cho trường hợp hết hạn.

Hãy ghi rõ cả những điều chưa biết: phí được tính trước hay sau khi cập nhật? Email có được gửi nếu cập nhật thất bại không? Nếu gửi email lỗi sau khi database đã cập nhật thì kết quả nghiệp vụ là gì? Không tự suy đoán các câu trả lời này; kiểm tra yêu cầu hoặc hành vi đang tồn tại trong môi trường an toàn.

## 3. Tạo đường chạy test an toàn trước khi refactor

Khi mã cũ gọi trực tiếp database và mail client, characterization test đầu tiên có thể là integration test. Mục tiêu là chạy qua API công khai nhưng kiểm soát được các tài nguyên bên ngoài.

Một test harness phù hợp cần:

- Database riêng cho test, schema riêng hoặc transaction có cleanup đáng tin cậy.
- Mail sink cục bộ hoặc sandbox để không gửi thư thật.
- Dữ liệu fixture được tạo riêng cho từng test.
- Cấu hình endpoint và credential kiểm thử rõ ràng.
- Cơ chế dọn dữ liệu kể cả khi assertion thất bại.
- Log đủ để chẩn đoán nhưng không ghi credential hoặc dữ liệu cá nhân không cần thiết.

Nếu ứng dụng hiện đã có cấu hình để đổi datasource và mail endpoint trong test profile, hãy sử dụng nó. Nếu chưa có, hãy tạo đường cấu hình ở ranh giới hạ tầng trước khi chạy test. Không chạy characterization test trên database production hoặc gửi thông điệp thật chỉ để ghi nhận hành vi.

### Ví dụ characterization test ban đầu

Đoạn test dưới đây minh họa cách gọi API công khai và kiểm tra kết quả qua database test cùng mail sink. `testDatabase` và `mailSink` là fixture của môi trường kiểm thử, không phải API chuẩn của JUnit.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.LocalDate;
import org.junit.jupiter.api.Test;

class LegacyRenewalServiceCharacterizationTest {
    @Test
    void renewsAnActiveBasicSubscription() {
        LocalDate oldExpiry = LocalDate.now().plusMonths(2);
        testDatabase.insert(subscription(
            "SUB-100", Plan.BASIC, SubscriptionStatus.ACTIVE,
            oldExpiry, "learner@example.test"
        ));

        LegacyRenewalService service = new LegacyRenewalService();
        RenewalResult result = service.renew("SUB-100");

        assertEquals(oldExpiry.plusMonths(1), result.expiresOn());
        assertEquals(99_000L, result.fee());
        assertEquals(
            oldExpiry.plusMonths(1),
            testDatabase.load("SUB-100").expiresOn()
        );
        assertEquals(1, mailSink.messages().size());
    }
}
```

Test này chọn ngày hết hạn trong tương lai nên nhánh `baseDate = today` không được sử dụng. Expected được suy ra từ chính sách “ngày hết hạn tương lai cộng một tháng”, không sao chép công thức từ service để tính kết quả. Việc đọc lại database xác nhận service đã lưu thay đổi, còn mail sink xác nhận side effect được yêu cầu.

Trong hệ thống thật, có thể cần fixture `@BeforeEach`/`@AfterEach`, `@TempDir`, Testcontainers hoặc test profile riêng. Hãy dùng cơ chế hiện có của dự án và bảo đảm test có thể chạy độc lập. Nếu không thể kiểm soát một phụ thuộc tĩnh, bước tiếp theo là tạo seam nhỏ thay vì dùng reflection để gọi private helper.

### Characterization test ghi nhận hành vi, không phán xét yêu cầu

Test đầu tiên phản ánh hành vi quan sát được. Nếu phát hiện một bug, ghi lại nó riêng và xác nhận với chủ sở hữu nghiệp vụ trước khi đổi expected. Không âm thầm sửa quy tắc trong một commit chỉ được mô tả là refactor.

## 4. Tạo seam đầu tiên: bọc database tĩnh

Khi characterization test đã chạy được, có thể tạo một interface nhỏ để thay lời gọi database tĩnh. Bắt đầu bằng adapter chuyển tiếp, vẫn gọi API cũ ở bên trong:

```java
import java.util.Optional;

public interface SubscriptionRepository {
    Optional<Subscription> findById(String id);
    void save(Subscription subscription);
}
```

```java
public final class LegacySubscriptionRepository
    implements SubscriptionRepository {

    @Override
    public Optional<Subscription> findById(String id) {
        return Optional.ofNullable(LegacyDatabase.load(id));
    }

    @Override
    public void save(Subscription subscription) {
        LegacyDatabase.update(subscription);
    }
}
```

Adapter này chưa thay database. Nó chỉ đặt một ranh giới có tên và hợp đồng để service không phải gọi `LegacyDatabase` trực tiếp. Bước chuyển tiếp này hữu ích vì có thể thay đổi từng phần mà vẫn dùng hệ thống lưu trữ cũ.

Sau đó thêm constructor nhận repository và giữ constructor cũ để tương thích với các caller hiện tại trong giai đoạn chuyển đổi:

```java
public final class LegacyRenewalService {
    private final SubscriptionRepository subscriptions;

    public LegacyRenewalService() {
        this(new LegacySubscriptionRepository());
    }

    public LegacyRenewalService(SubscriptionRepository subscriptions) {
        this.subscriptions = subscriptions;
    }

    // Hành vi renew được chuyển dần sang dùng subscriptions.
}
```

Không cần thay mọi caller trong cùng một bước. Constructor mặc định có thể giữ hành vi cũ trong lúc các test và caller mới dùng constructor injection. Khi toàn bộ caller đã được chuyển, có thể xem xét loại bỏ constructor mặc định trong một thay đổi riêng.

## 5. Tạo seam cho mail và thời gian

### 5.1. Bọc mail client

Tương tự database, định nghĩa một port cho yêu cầu thông báo:

```java
public interface RenewalNotificationGateway {
    void sendRenewalConfirmation(String email, String subscriptionId);
}
```

Adapter cũ tiếp tục gọi static mail client:

```java
public final class LegacyRenewalNotificationGateway
    implements RenewalNotificationGateway {

    @Override
    public void sendRenewalConfirmation(String email, String subscriptionId) {
        LegacyMailer.send(
            email,
            "Subscription renewed: " + subscriptionId
        );
    }
}
```

Giờ service có thể nhận notification gateway fake trong unit test, trong khi production vẫn dùng adapter cũ.

### 5.2. Tiêm Clock

Thay lời gọi `LocalDate.now()` trực tiếp bằng `Clock`:

```java
import java.time.Clock;
import java.time.LocalDate;
import java.util.Objects;

public final class RenewalDatePolicy {
    private final Clock clock;

    public RenewalDatePolicy(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    public LocalDate nextExpiry(LocalDate currentExpiry) {
        LocalDate today = LocalDate.now(clock);
        LocalDate baseDate = currentExpiry.isBefore(today)
            ? today
            : currentExpiry;
        return baseDate.plusMonths(1);
    }
}
```

Trong production, composition root có thể truyền `Clock.systemDefaultZone()` nếu chính sách sử dụng múi giờ mặc định đã được xác nhận, hoặc một clock theo `ZoneId` nghiệp vụ. Trong test, dùng `Clock.fixed(...)` để đặt thời điểm cụ thể. Không nên thay `LocalDate.now()` bằng một ngày hard-code trong production.

## 6. Trích xuất quy tắc nghiệp vụ thành policy thuần

Sau khi có test characterization và seam, rút phép tính phí ra thành policy không đọc database, không gửi email và không tự lấy thời gian:

```java
public final class RenewalFeePolicy {
    public long feeFor(Plan plan) {
        return switch (plan) {
            case BASIC -> 99_000L;
            case PREMIUM -> 199_000L;
        };
    }
}
```

Policy nhận dữ liệu tường minh và trả kết quả. Test của nó có thể chạy rất nhanh:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class RenewalFeePolicyTest {
    private final RenewalFeePolicy policy = new RenewalFeePolicy();

    @Test
    void chargesTheBasicPlanFee() {
        assertEquals(99_000L, policy.feeFor(Plan.BASIC));
    }

    @Test
    void chargesThePremiumPlanFee() {
        assertEquals(199_000L, policy.feeFor(Plan.PREMIUM));
    }
}
```

Các expected được ghi rõ theo bảng phí của ví dụ. Nếu mức phí đến từ cấu hình hoặc thay đổi theo ngày, hãy mô hình hóa nguồn đó rõ ràng thay vì để policy tự đọc biến môi trường hoặc database.

## 7. Chuyển service thành use case nhận phụ thuộc

Khi các port và policy đã có, service có thể được chuyển dần thành handler điều phối:

```java
import java.time.Clock;
import java.time.LocalDate;
import java.util.Objects;

public final class RenewSubscriptionHandler {
    private final SubscriptionRepository subscriptions;
    private final RenewalNotificationGateway notifications;
    private final RenewalDatePolicy dates;
    private final RenewalFeePolicy fees;

    public RenewSubscriptionHandler(
        SubscriptionRepository subscriptions,
        RenewalNotificationGateway notifications,
        RenewalDatePolicy dates,
        RenewalFeePolicy fees
    ) {
        this.subscriptions = Objects.requireNonNull(subscriptions);
        this.notifications = Objects.requireNonNull(notifications);
        this.dates = Objects.requireNonNull(dates);
        this.fees = Objects.requireNonNull(fees);
    }

    public RenewalResult handle(String subscriptionId) {
        Subscription current = subscriptions.findById(subscriptionId)
            .orElseThrow(() -> new SubscriptionNotFoundException(subscriptionId));

        if (current.status() != SubscriptionStatus.ACTIVE) {
            throw new IllegalStateException("Subscription is not active");
        }

        LocalDate newExpiry = dates.nextExpiry(current.expiresOn());
        long fee = fees.feeFor(current.plan());

        Subscription renewed = current.withExpiry(newExpiry);
        subscriptions.save(renewed);
        notifications.sendRenewalConfirmation(current.email(), current.id());

        return new RenewalResult(current.id(), newExpiry, fee);
    }
}
```

Ví dụ này giữ thứ tự lưu trước rồi gửi thông báo như đoạn code cũ. Trong hệ thống thực tế, nếu việc gửi thông báo thất bại sau khi lưu thành công, cần xác định chính sách retry, outbox hoặc trạng thái gửi riêng. Không tự ý thay đổi thứ tự side effect trong một bước refactor.

Handler hiện dùng `RenewalDatePolicy` đã được tiêm vào constructor. Như vậy, phép tính ngày được kiểm thử độc lập; handler chỉ điều phối việc đọc, kiểm tra trạng thái, tính kết quả, lưu và gửi thông báo.

## 8. Kiểm thử handler bằng fake trong bộ nhớ

Sau khi handler nhận port qua constructor, ta có thể thay database và mail client bằng fake. Ví dụ repository fake:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

public final class InMemorySubscriptionRepository
    implements SubscriptionRepository {

    private final Map<String, Subscription> data = new HashMap<>();

    public InMemorySubscriptionRepository(Subscription... initial) {
        for (Subscription subscription : initial) {
            data.put(subscription.id(), subscription);
        }
    }

    @Override
    public Optional<Subscription> findById(String id) {
        return Optional.ofNullable(data.get(id));
    }

    @Override
    public void save(Subscription subscription) {
        data.put(subscription.id(), subscription);
    }
}
```

Recording fake cho notification:

```java
import java.util.ArrayList;
import java.util.List;

public final class RecordingRenewalNotificationGateway
    implements RenewalNotificationGateway {

    private final List<String> recipients = new ArrayList<>();

    @Override
    public void sendRenewalConfirmation(String email, String subscriptionId) {
        recipients.add(email + "|" + subscriptionId);
    }

    public List<String> sentRequests() {
        return List.copyOf(recipients);
    }
}
```

Test với clock cố định:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.List;
import org.junit.jupiter.api.Test;

class RenewSubscriptionHandlerTest {
    private static final Clock FIXED_CLOCK = Clock.fixed(
        Instant.parse("2026-05-10T10:00:00Z"), ZoneOffset.UTC
    );

    @Test
    void renewsAnActiveSubscriptionAndRecordsNotification() {
        var current = new Subscription(
            "SUB-1", Plan.BASIC, SubscriptionStatus.ACTIVE,
            LocalDate.of(2026, 7, 10), "learner@example.test"
        );
        var repository = new InMemorySubscriptionRepository(current);
        var notifications = new RecordingRenewalNotificationGateway();
        var dates = new RenewalDatePolicy(FIXED_CLOCK);
        var handler = new RenewSubscriptionHandler(
            repository, notifications, dates, new RenewalFeePolicy()
        );

        RenewalResult result = handler.handle("SUB-1");

        assertEquals(LocalDate.of(2026, 8, 10), result.expiresOn());
        assertEquals(99_000L, result.fee());
        assertEquals(
            LocalDate.of(2026, 8, 10),
            repository.findById("SUB-1").orElseThrow().expiresOn()
        );
        assertEquals(
            List.of("learner@example.test|SUB-1"),
            notifications.sentRequests()
        );
    }

    @Test
    void extendsAnExpiredSubscriptionFromTheFixedCurrentDate() {
        var expired = new Subscription(
            "SUB-2", Plan.PREMIUM, SubscriptionStatus.ACTIVE,
            LocalDate.of(2026, 4, 1), "premium@example.test"
        );
        var repository = new InMemorySubscriptionRepository(expired);
        var notifications = new RecordingRenewalNotificationGateway();
        var dates = new RenewalDatePolicy(FIXED_CLOCK);
        var handler = new RenewSubscriptionHandler(
            repository, notifications, dates, new RenewalFeePolicy()
        );

        RenewalResult result = handler.handle("SUB-2");

        assertEquals(LocalDate.of(2026, 6, 10), result.expiresOn());
        assertEquals(199_000L, result.fee());
    }

    @Test
    void doesNotNotifyWhenSubscriptionIsNotActive() {
        var cancelled = new Subscription(
            "SUB-3", Plan.BASIC, SubscriptionStatus.CANCELLED,
            LocalDate.of(2026, 7, 10), "cancelled@example.test"
        );
        var repository = new InMemorySubscriptionRepository(cancelled);
        var notifications = new RecordingRenewalNotificationGateway();
        var dates = new RenewalDatePolicy(FIXED_CLOCK);
        var handler = new RenewSubscriptionHandler(
            repository, notifications, dates, new RenewalFeePolicy()
        );

        assertThrows(IllegalStateException.class, () -> handler.handle("SUB-3"));

        assertEquals(List.of(), notifications.sentRequests());
        assertEquals(
            SubscriptionStatus.CANCELLED,
            repository.findById("SUB-3").orElseThrow().status()
        );
    }
}
```

Các kiểu `Subscription`, `Plan`, `SubscriptionStatus`, `RenewalResult` và exception là mô hình miền/ứng dụng minh họa. Test dùng `Clock.fixed` nên ngày gia hạn có kết quả ổn định. Fake repository và notification gateway được tạo riêng trong từng test, tránh trạng thái dùng chung và cho phép xác minh dữ liệu sau khi lưu.

## 9. Giữ characterization tests trong khi bổ sung unit tests

Sau khi có unit tests cho policy và handler, không nên xóa ngay characterization test ban đầu. Hai nhóm test bảo vệ các rủi ro khác nhau:

| Nhóm test | Điều được bảo vệ | Hạ tầng cần thiết |
|---|---|---|
| Characterization/integration test | Luồng cũ qua API công khai, mapping database và kết nối mail sink | Database test và mail sink/sandbox. |
| Unit test policy | Quy tắc phí, ngày gia hạn và trường hợp biên | Đối tượng thật, clock cố định. |
| Unit test handler | Điều phối đọc, kiểm tra, lưu và thông báo | Fake repository và recording gateway. |
| Adapter integration test | SQL/ORM mapping, transaction, request/response nhà cung cấp | Database hoặc HTTP server/sandbox tương thích. |

Khi adapter thật đã được kiểm tra đầy đủ và characterization test cũ không còn giá trị bổ sung, có thể xem xét rút gọn hoặc thay thế nó. Việc bỏ test phải có căn cứ về độ bao phủ rủi ro, không chỉ vì unit test mới chạy nhanh hơn.

## 10. Cải tiến thiết kế theo từng bước nhỏ

Một lộ trình thực hành có thể được chia như sau:

1. **Bước A — tạo baseline:** Chạy luồng công khai trong môi trường cô lập và ghi lại kết quả, dữ liệu lưu cùng side effect.
2. **Bước B — bọc một phụ thuộc:** Tạo adapter repository chuyển tiếp đến static DAO; chạy lại characterization test.
3. **Bước C — tiêm repository:** Thêm constructor nhận port, giữ đường khởi tạo cũ trong giai đoạn chuyển đổi; chạy lại test.
4. **Bước D — bọc notification:** Tạo gateway và adapter chuyển tiếp; xác nhận email vẫn được yêu cầu đúng như trước.
5. **Bước E — kiểm soát thời gian:** Tiêm `Clock`, thêm test cố định ngày và kiểm tra trường hợp hết hạn.
6. **Bước F — rút policy:** Tách phép tính phí/ngày thành thành phần thuần, viết unit tests độc lập.
7. **Bước G — kiểm thử handler:** Dùng fake để kiểm tra kết quả và side effect mà không cần database hoặc mail provider.
8. **Bước H — loại bỏ đường cũ:** Khi caller đã chuyển và test xác nhận, bỏ constructor mặc định hoặc adapter tạm không còn cần thiết.
9. **Bước I — kiểm thử tích hợp:** Xác nhận adapter database và notification hoạt động với hạ tầng tương thích.

Sau mỗi bước, chạy test liên quan trước khi chuyển sang bước tiếp theo. Nếu một test đỏ, xác định nó đỏ vì thay đổi hành vi, fixture sai hay adapter bị cấu hình sai. Không gom nhiều bước lớn vào một lần sửa rồi mới chạy test.

## 11. Giữ nguyên hành vi trong lúc refactor

Khi mục tiêu là cải thiện cấu trúc, hãy đặc biệt chú ý những chi tiết có thể bị thay đổi ngoài ý muốn:

- Điều kiện ngày hết hạn: `isBefore` khác `isEqual` và `isAfter`.
- Cách cộng tháng ở cuối tháng, ví dụ ngày 31 cộng một tháng có thể thành ngày cuối tháng tiếp theo.
- Múi giờ dùng để chuyển instant thành ngày nghiệp vụ.
- Đơn vị tiền, kiểu số, overflow và cách làm tròn.
- Trạng thái nào được phép gia hạn.
- Thứ tự lưu database và gửi thông báo.
- Loại exception và thời điểm exception được ném.
- Hành vi khi database thành công nhưng gửi email thất bại.
- Tính lặp lại an toàn (idempotency) khi client retry yêu cầu.

Không tự đổi chính sách chỉ vì thấy cách cũ chưa đẹp. Nếu muốn sửa một bug, hãy tạo test thể hiện hành vi mong muốn và tách thay đổi đó khỏi refactor thuần khi có thể.

## 12. Xử lý khi chưa thể tạo characterization test đầy đủ

Có thể gặp trường hợp lớp cũ phụ thuộc vào dịch vụ không có sandbox, dữ liệu không thể sao chép hoặc một API tĩnh không thể cấu hình. Hãy giảm phạm vi thay vì bỏ qua kiểm chứng:

- Tìm một luồng công khai nhỏ hơn có thể chạy trong môi trường test.
- Dùng database snapshot hoặc fixture đã được ẩn danh nếu chính sách dữ liệu cho phép.
- Tạo adapter chuyển tiếp ở ranh giới gần nhất để thay endpoint hoặc nguồn dữ liệu.
- Chỉ kiểm tra phần tính toán thuần sau khi trích xuất nó bằng một thay đổi nhỏ có thể review.
- Ghi rõ phần nào chưa được kiểm tra và bổ sung integration/contract test khi môi trường sẵn sàng.

Không giả vờ rằng fake database chứng minh SQL thật đúng, hoặc mock mail client chứng minh provider nhận được email. Ghi rõ giới hạn của từng test giúp reviewer hiểu bằng chứng đang có.

## 13. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Refactor toàn bộ lớp trước khi có baseline | Không biết hành vi nào đã thay đổi | Tạo characterization test cho một luồng quan trọng trước. |
| Test trực tiếp private method | Test gắn với cấu trúc nội bộ | Gọi API công khai hoặc use case; trích xuất policy nếu có trách nhiệm độc lập. |
| Mock mọi thứ ngay từ đầu | Test có thể xác nhận tương tác giả mà không bảo vệ trạng thái | Dùng integration test ban đầu khi cần, sau đó thêm fake ở port phù hợp. |
| Dùng database production để ghi nhận hành vi | Có nguy cơ thay đổi dữ liệu thật | Dùng database/schema test và dữ liệu riêng. |
| Giữ `LocalDate.now()` trong policy cần kiểm tra ngày biên | Test thay đổi theo ngày chạy | Tiêm `Clock` hoặc truyền ngày tường minh. |
| Tách logic và đổi quy tắc cùng lúc | Khó phân biệt refactor với sửa bug | Ghi nhận hành vi trước, tách thay đổi nghiệp vụ thành test riêng. |
| Xóa characterization tests quá sớm | Mất bằng chứng về hành vi xuyên adapter | Giữ test cho đến khi rủi ro tương ứng được kiểm tra ở cấp phù hợp. |
| Cho rằng fake chứng minh database thật | Bỏ sót query, transaction, constraint và locking | Bổ sung integration test với database tương thích. |

## 14. Checklist hoàn thành đường kiểm thử cho mã cũ

- [ ] Chọn được một luồng công khai có giá trị để bắt đầu.
- [ ] Có môi trường test cô lập, không chạm database hoặc dịch vụ production.
- [ ] Characterization test ghi lại kết quả, trạng thái lưu và side effect quan trọng.
- [ ] Expected được suy ra từ yêu cầu hoặc hành vi đã xác nhận, không sao chép thuật toán.
- [ ] Phụ thuộc ẩn đã được liệt kê: database, mail, clock, random, file và cấu hình.
- [ ] Mỗi seam mới được thêm bằng một thay đổi nhỏ và có test bảo vệ.
- [ ] Quy tắc thuần đã được tách với đầu vào tường minh và unit tests.
- [ ] Handler có thể kiểm thử bằng fake mà không cần hạ tầng thật.
- [ ] Test xác nhận cả kết quả và trạng thái/side effect thuộc hợp đồng.
- [ ] Thứ tự side effect, exception, transaction và trường hợp biên được giữ nguyên.
- [ ] Adapter thật có integration tests cho những thuộc tính fake không thể mô phỏng.
- [ ] Các test trước đó vẫn chạy sau mỗi bước refactor.

## 15. Bài tập thực hành

Một `LegacySubscriptionService` có phương thức `renew(subscriptionId)` với các đặc điểm:

- Đọc thuê bao bằng static DAO.
- Dùng ngày hiện tại của hệ thống để tính ngày hết hạn mới.
- Tính phí theo gói BASIC hoặc PREMIUM.
- Cập nhật database rồi gửi email xác nhận.
- Chưa có unit test.

Hãy thực hiện theo trình tự:

1. Viết bảng hành vi cho thuê bao ACTIVE, CANCELLED và ID không tồn tại.
2. Dựng database test và mail sink; viết characterization test qua `renew` cho một thuê bao ACTIVE có ngày hết hạn ở tương lai.
3. Xác nhận kết quả trả về, dữ liệu đọc lại từ database và thông điệp được ghi nhận.
4. Tạo `SubscriptionRepository` cùng adapter chuyển tiếp đến DAO tĩnh; chạy lại characterization test.
5. Tiêm repository qua constructor và tạo fake repository trong unit test.
6. Tạo `RenewalNotificationGateway` và recording fake; kiểm tra trường hợp bị từ chối không gửi thông báo.
7. Tiêm `Clock.fixed` và bổ sung test cho thuê bao đã hết hạn, ngày gia hạn được tính từ ngày cố định.
8. Trích xuất `RenewalFeePolicy` và viết test cho BASIC/PREMIUM.
9. Thay đổi một private helper hoặc gộp hai helper, rồi chạy lại test để xác nhận test không phụ thuộc tên và cấu trúc nội bộ.
10. Viết một integration test cho adapter database và giải thích vì sao fake repository không thay thế được test đó.

Sau mỗi bước, ghi lại test nào đã chạy, điều gì được thay đổi và vì sao kết quả vẫn tương đương. Nếu phát hiện một hành vi cũ sai, hãy ghi nhận riêng yêu cầu sửa và test mong muốn thay vì âm thầm đổi expected.

## Kết luận

Để cải tiến mã cũ an toàn, hãy tạo một đường kiểm thử qua hành vi công khai trước khi thay đổi cấu trúc. Bắt đầu bằng môi trường cô lập và characterization test, sau đó bọc từng phụ thuộc ẩn bằng seam nhỏ, tiêm repository/gateway/clock, rút quy tắc thuần ra thành policy và kiểm thử handler bằng fake. Giữ test xuyên adapter cho những rủi ro mà fake không mô phỏng được. Mỗi bước cần nhỏ, có thể chạy lại và bảo toàn hành vi đã xác nhận; nhờ vậy mã cũ có thể dần tham gia chu trình Red–Green–Refactor mà không cần viết lại toàn bộ trong một lần.
