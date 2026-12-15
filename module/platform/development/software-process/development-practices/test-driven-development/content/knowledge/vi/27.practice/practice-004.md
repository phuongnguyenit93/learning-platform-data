# Phát triển ca sử dụng có kho lưu trữ và thành phần gửi thông báo

Một ca sử dụng thường phối hợp nhiều thành phần để hoàn thành một hành vi nghiệp vụ. Ví dụ, khi nhân viên tạo phiếu bảo trì cho một thiết bị, hệ thống cần kiểm tra dữ liệu, lưu phiếu vào kho lưu trữ và thông báo cho nhóm kỹ thuật. Nếu viết tất cả logic trong một controller hoặc một lớp lớn, quy tắc nghiệp vụ dễ bị trộn với SQL, HTTP và cơ chế gửi thông báo. Việc kiểm thử cũng trở nên khó khăn vì test phải khởi động nhiều hạ tầng chỉ để xác nhận một hành vi.

Trong Test-Driven Development (TDD), ta có thể phát triển ca sử dụng từ các ví dụ quan sát được, bắt đầu với test cho hành vi chính rồi bổ sung các trường hợp lỗi. Ca sử dụng điều phối công việc qua các cổng (port) như repository và notification outbox; adapter cụ thể đảm nhiệm database, hàng đợi và nhà cung cấp thông báo. Nhờ đó, unit test có thể dùng fake hoặc mock để kiểm soát phụ thuộc, còn integration test xác nhận các adapter ghép nối đúng với hạ tầng thật.

Bài thực hành này xây dựng một ca sử dụng tạo phiếu bảo trì và thông báo cho nhóm kỹ thuật. Ta sẽ đi từ yêu cầu đến hợp đồng, viết test trước, triển khai tối thiểu, xử lý transaction và mở rộng thành luồng gửi thông báo đáng tin cậy.

## Mục tiêu thực hành

Sau bài này, bạn có thể:

- Phân tích một ca sử dụng thành đầu vào, quy tắc, kết quả và tác động phụ.
- Tách ca sử dụng khỏi controller, database và nhà cung cấp thông báo.
- Thiết kế repository và notification port theo nhu cầu của nghiệp vụ.
- Dùng dependency injection để kiểm soát phụ thuộc trong unit test.
- Viết test JUnit cho thành công, dữ liệu không hợp lệ và lỗi lưu trữ.
- Bảo đảm dữ liệu nghiệp vụ và yêu cầu thông báo được ghi nguyên tử bằng transactional outbox.
- Phân biệt việc ghi nhận yêu cầu thông báo với việc gửi thông báo thực tế.
- Kiểm thử dispatcher, retry và xử lý thông điệp lặp.
- Chọn đúng loại test để xác minh logic ca sử dụng và tích hợp hạ tầng.

## 1. Mô tả ca sử dụng

Giả sử một hệ thống quản lý tài sản cho phép nhân viên gửi phiếu yêu cầu bảo trì. Khi gửi thành công, hệ thống lưu phiếu và tạo yêu cầu thông báo cho nhóm kỹ thuật phụ trách tài sản.

**Tên ca sử dụng:** Gửi yêu cầu bảo trì.

**Tác nhân:** Nhân viên đang đăng nhập.

**Đầu vào:** Mã nhân viên, mã thiết bị, mô tả sự cố và mức độ ưu tiên.

**Kết quả thành công:** Phiếu bảo trì được lưu với mã định danh và thời điểm tạo; một thông điệp thông báo được ghi nhận để gửi cho nhóm kỹ thuật.

**Quy tắc ban đầu:**

1. Mã nhân viên, mã thiết bị và mô tả không được để trống.
2. Mô tả phải nằm trong giới hạn độ dài đã quy định.
3. Mức độ ưu tiên phải thuộc tập giá trị được hỗ trợ.
4. Phiếu hợp lệ được lưu với trạng thái `OPEN`.
5. Khi phiếu được lưu, hệ thống phải ghi nhận sự kiện `MaintenanceRequestSubmitted`.
6. Nếu không thể lưu phiếu hoặc ghi sự kiện outbox, toàn bộ transaction phải rollback.
7. Lỗi gửi thông báo sau khi transaction đã commit không làm mất phiếu; thông điệp còn pending để dispatcher thử lại.

Các quy tắc về xác thực người dùng, quyền tạo phiếu và việc thiết bị có đang hoạt động hay không có thể được bổ sung khi nghiệp vụ yêu cầu. Trong bài này, ta tập trung vào việc phối hợp repository và thành phần thông báo.

### Luồng chính

1. Controller nhận yêu cầu từ nhân viên và tạo command.
2. `SubmitMaintenanceRequest` kiểm tra dữ liệu đầu vào.
3. Ca sử dụng tạo mã phiếu và thời điểm gửi.
4. Trong một transaction, repository lưu phiếu và outbox ghi sự kiện cần thông báo.
5. Transaction commit và ca sử dụng trả về mã phiếu.
6. Một dispatcher độc lập lấy thông điệp pending từ outbox.
7. Dispatcher gọi nhà cung cấp thông báo và đánh dấu thông điệp đã gửi.

### Luồng lỗi

- Dữ liệu không hợp lệ: trả lỗi validation; không ghi phiếu hoặc thông điệp.
- Repository lỗi: transaction rollback; không có thông điệp được commit.
- Ghi outbox lỗi: transaction rollback cả phiếu lẫn thông điệp.
- Nhà cung cấp thông báo tạm thời không khả dụng: thông điệp được giữ pending và retry theo chính sách.
- Nhà cung cấp đã gửi thành công nhưng dispatcher chưa kịp đánh dấu delivered: lần xử lý sau có thể gửi lại; cần idempotency hoặc deduplication ở ranh giới gửi.

### Sơ đồ thành phần

```mermaid
flowchart LR
    Client[Nhân viên / Client] --> Controller[MaintenanceRequestController]
    Controller --> UseCase[SubmitMaintenanceRequest]
    UseCase --> Repo[MaintenanceRequestRepository]
    UseCase --> Outbox[NotificationOutbox]
    Repo --> DB[(Database)]
    Outbox --> DB
    DB --> Dispatcher[NotificationDispatcher]
    Dispatcher --> Sender[NotificationSender]
    Sender --> Provider[Email / Chat Provider]
```

Repository và outbox cùng ghi trong một transaction của database. Dispatcher đọc thông điệp đã commit rồi mới gọi provider. Controller không trực tiếp tạo SQL hoặc gọi nhà cung cấp thông báo.

## 2. Xác định ranh giới và hợp đồng trước khi viết code

Trước khi tạo class, hãy xác định trách nhiệm của từng thành phần.

| Thành phần | Trách nhiệm | Không nên chịu trách nhiệm |
|---|---|---|
| Controller | Chuyển HTTP request thành command, chuyển kết quả thành response | Quy tắc nghiệp vụ, SQL, retry provider |
| Use case | Điều phối validation, tạo phiếu, ghi outbox và trả kết quả | Chi tiết JDBC, định dạng HTTP, SMTP |
| Domain object | Giữ trạng thái và bất biến của phiếu | Mở kết nối database hoặc gửi email |
| Repository | Lưu và truy xuất phiếu theo hợp đồng | Quyết định nội dung thông báo |
| Notification outbox | Ghi yêu cầu thông báo bền vững trong transaction | Gọi trực tiếp provider từ transaction nghiệp vụ |
| Dispatcher | Lấy thông điệp pending, gửi và cập nhật trạng thái | Thay đổi quy tắc tạo phiếu |
| Notification sender | Chuyển thông điệp sang email, chat hoặc dịch vụ khác | Quyết định phiếu có hợp lệ hay không |

### Repository port

Use case cần khả năng lưu một phiếu. Nếu không cần truy vấn ở luồng hiện tại, không cần thiết kế một generic repository với hàng loạt phương thức CRUD.

```java
public interface MaintenanceRequestRepository {
    void save(MaintenanceRequest request);
}
```

Adapter JDBC hoặc ORM sẽ triển khai interface này. Hợp đồng `save` cần quy định lỗi có thể xảy ra, cách xử lý ID trùng và transaction do ai quản lý.

### Notification outbox port

Use case không gửi email trực tiếp. Nó ghi một sự kiện nghiệp vụ để thành phần thông báo xử lý sau khi commit.

```java
public interface NotificationOutbox {
    void append(MaintenanceRequestSubmitted event);
}
```

Outbox adapter ghi sự kiện vào bảng hoặc cơ chế lưu bền vững tương đương. Việc ghi outbox phải tham gia cùng transaction với repository. Nếu hai thao tác ghi vào hai hệ thống không có transaction chung, cần một thiết kế phối hợp khác; không thể giả định chúng tự động nguyên tử.

### Transaction boundary

Use case cần một ranh giới transaction rõ ràng để cả hai thao tác ghi cùng thành công hoặc cùng rollback.

```java
import java.util.function.Supplier;

public interface TransactionRunner {
    <T> T inTransaction(Supplier<T> work);
}
```

Adapter thực tế có thể dùng transaction manager của framework, JDBC hoặc ORM. Unit test có thể dùng fake để xác nhận repository và outbox được gọi bên trong transaction; integration test phải kiểm tra rollback thực tế với database.

## 3. Tạo mô hình miền và command

Đầu tiên, định nghĩa dữ liệu đầu vào của ca sử dụng. Command thể hiện ý định của caller, còn domain object thể hiện phiếu đã được tạo.

```java
public enum Priority {
    LOW,
    NORMAL,
    HIGH,
    URGENT
}
```

```java
public enum MaintenanceRequestStatus {
    OPEN
}
```

```java
public record MaintenanceRequestId(String value) {}

public record CreateMaintenanceRequestCommand(
        String requesterId,
        String assetId,
        String description,
        Priority priority) {}
```

```java
import java.time.Instant;

public record MaintenanceRequest(
        MaintenanceRequestId id,
        String requesterId,
        String assetId,
        String description,
        Priority priority,
        MaintenanceRequestStatus status,
        Instant submittedAt) {}
```

Sự kiện được ghi vào outbox:

```java
import java.time.Instant;

public record MaintenanceRequestSubmitted(
        String eventId,
        MaintenanceRequestId requestId,
        String requesterId,
        String assetId,
        Priority priority,
        Instant occurredAt) {}
```

`eventId` là định danh ổn định của sự kiện. Nó có thể được dùng làm idempotency key khi gửi thông báo hoặc xử lý deduplication. Sự kiện chỉ chứa dữ liệu cần thiết cho consumer; tránh sao chép thông tin cá nhân hoặc nội dung nhạy cảm nếu không cần.

### Các phụ thuộc tạo ID và thời gian

Để test có tính xác định, không gọi trực tiếp `UUID.randomUUID()` hoặc `Instant.now()` sâu bên trong use case. Đưa nguồn tạo ID và đồng hồ qua constructor:

```java
@FunctionalInterface
public interface MaintenanceRequestIdGenerator {
    MaintenanceRequestId nextId();
}

@FunctionalInterface
public interface EventIdGenerator {
    String nextId();
}
```

Với thời gian, có thể dùng `java.time.Clock`. Test sẽ truyền `Clock.fixed`, còn production dùng `Clock.systemUTC()`.

## 4. Viết test đầu tiên cho hành vi thành công

Trước khi triển khai use case, viết một test mô tả điều người dùng cần nhận được. Ta muốn xác nhận:

- Phiếu được lưu với trạng thái `OPEN`.
- Mã phiếu, người gửi, thiết bị, mô tả, mức ưu tiên và thời điểm được giữ đúng.
- Sự kiện thông báo tương ứng được ghi vào outbox.
- Cả hai thao tác ghi diễn ra trong transaction.
- Use case trả về mã phiếu đã tạo.

### Fake transaction runner có thể quan sát

```java
import java.util.function.Supplier;

final class RecordingTransactionRunner implements TransactionRunner {
    private boolean active;
    private int transactionCount;

    @Override
    public <T> T inTransaction(Supplier<T> work) {
        if (active) {
            throw new IllegalStateException("Nested transaction in this test fake");
        }
        active = true;
        transactionCount++;
        try {
            return work.get();
        } finally {
            active = false;
        }
    }

    boolean isActive() {
        return active;
    }

    int transactionCount() {
        return transactionCount;
    }
}
```

Fake này giúp kiểm tra các port được gọi bên trong transaction boundary. Nó không mô phỏng rollback của database; điều đó sẽ được kiểm tra ở integration test.

### Fake repository và outbox

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.BooleanSupplier;

final class RecordingMaintenanceRequestRepository
        implements MaintenanceRequestRepository {
    private final BooleanSupplier transactionActive;
    private final List<MaintenanceRequest> saved = new ArrayList<>();

    RecordingMaintenanceRequestRepository(BooleanSupplier transactionActive) {
        this.transactionActive = transactionActive;
    }

    @Override
    public void save(MaintenanceRequest request) {
        if (!transactionActive.getAsBoolean()) {
            throw new AssertionError("Repository save must run in a transaction");
        }
        saved.add(request);
    }

    List<MaintenanceRequest> saved() {
        return List.copyOf(saved);
    }
}
```

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.BooleanSupplier;

final class RecordingNotificationOutbox implements NotificationOutbox {
    private final BooleanSupplier transactionActive;
    private final List<MaintenanceRequestSubmitted> events = new ArrayList<>();

    RecordingNotificationOutbox(BooleanSupplier transactionActive) {
        this.transactionActive = transactionActive;
    }

    @Override
    public void append(MaintenanceRequestSubmitted event) {
        if (!transactionActive.getAsBoolean()) {
            throw new AssertionError("Outbox append must run in a transaction");
        }
        events.add(event);
    }

    List<MaintenanceRequestSubmitted> events() {
        return List.copyOf(events);
    }
}
```

### Test JUnit 5

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class SubmitMaintenanceRequestTest {
    @Test
    void savesRequestAndAppendsNotificationEventInOneTransaction() {
        RecordingTransactionRunner transactions = new RecordingTransactionRunner();
        var repository = new RecordingMaintenanceRequestRepository(transactions::isActive);
        var outbox = new RecordingNotificationOutbox(transactions::isActive);
        var fixedTime = Instant.parse("2026-12-01T09:30:00Z");

        SubmitMaintenanceRequest useCase = new SubmitMaintenanceRequest(
                repository,
                outbox,
                transactions,
                () -> new MaintenanceRequestId("MR-100"),
                () -> "EVT-100",
                Clock.fixed(fixedTime, ZoneOffset.UTC));

        var command = new CreateMaintenanceRequestCommand(
                "EMP-12", "ASSET-7", "Máy phát có tiếng ồn bất thường", Priority.HIGH);

        MaintenanceRequestId result = useCase.execute(command);

        assertEquals(new MaintenanceRequestId("MR-100"), result);
        assertEquals(1, transactions.transactionCount());
        assertEquals(1, repository.saved().size());
        assertEquals(1, outbox.events().size());

        MaintenanceRequest saved = repository.saved().get(0);
        assertEquals("EMP-12", saved.requesterId());
        assertEquals("ASSET-7", saved.assetId());
        assertEquals(Priority.HIGH, saved.priority());
        assertEquals(MaintenanceRequestStatus.OPEN, saved.status());
        assertEquals(fixedTime, saved.submittedAt());

        MaintenanceRequestSubmitted event = outbox.events().get(0);
        assertEquals("EVT-100", event.eventId());
        assertEquals(result, event.requestId());
        assertEquals("ASSET-7", event.assetId());
    }
}
```

Test dùng các record và API chuẩn có trong Java 17. Nó kiểm tra hành vi qua các port và dữ liệu đã ghi nhận; nó không phụ thuộc SQL hoặc framework transaction cụ thể.

Ở thời điểm này test chưa compile vì `SubmitMaintenanceRequest` chưa tồn tại. Đây là tín hiệu Red mong muốn nếu lỗi đến từ hành vi chưa được triển khai. Nếu test đỏ do thiếu import, fixture sai hoặc cấu hình JUnit, hãy sửa lỗi test trước khi tiếp tục.

## 5. Triển khai use case tối thiểu

Use case nhận các phụ thuộc qua constructor. Nó xác thực command, tạo đối tượng miền và phối hợp repository với outbox bên trong transaction.

```java
import java.time.Clock;
import java.util.Objects;

public final class SubmitMaintenanceRequest {
    private final MaintenanceRequestRepository repository;
    private final NotificationOutbox outbox;
    private final TransactionRunner transactions;
    private final MaintenanceRequestIdGenerator requestIds;
    private final EventIdGenerator eventIds;
    private final Clock clock;

    public SubmitMaintenanceRequest(
            MaintenanceRequestRepository repository,
            NotificationOutbox outbox,
            TransactionRunner transactions,
            MaintenanceRequestIdGenerator requestIds,
            EventIdGenerator eventIds,
            Clock clock) {
        this.repository = Objects.requireNonNull(repository);
        this.outbox = Objects.requireNonNull(outbox);
        this.transactions = Objects.requireNonNull(transactions);
        this.requestIds = Objects.requireNonNull(requestIds);
        this.eventIds = Objects.requireNonNull(eventIds);
        this.clock = Objects.requireNonNull(clock);
    }

    public MaintenanceRequestId execute(CreateMaintenanceRequestCommand command) {
        validate(command);

        var requestId = requestIds.nextId();
        var eventId = eventIds.nextId();
        var submittedAt = clock.instant();

        var request = new MaintenanceRequest(
                requestId,
                command.requesterId().trim(),
                command.assetId().trim(),
                command.description().trim(),
                command.priority(),
                MaintenanceRequestStatus.OPEN,
                submittedAt);

        var event = new MaintenanceRequestSubmitted(
                eventId,
                requestId,
                request.requesterId(),
                request.assetId(),
                request.priority(),
                submittedAt);

        return transactions.inTransaction(() -> {
            repository.save(request);
            outbox.append(event);
            return requestId;
        });
    }

    private void validate(CreateMaintenanceRequestCommand command) {
        Objects.requireNonNull(command, "command");
        requireText(command.requesterId(), "requesterId");
        requireText(command.assetId(), "assetId");
        requireText(command.description(), "description");
        if (command.description().trim().length() > 2000) {
            throw new InvalidMaintenanceRequestException(
                    "description must not exceed 2000 characters");
        }
        if (command.priority() == null) {
            throw new InvalidMaintenanceRequestException("priority is required");
        }
    }

    private void requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new InvalidMaintenanceRequestException(field + " is required");
        }
    }
}
```

Ngoại lệ nghiệp vụ:

```java
public final class InvalidMaintenanceRequestException extends RuntimeException {
    public InvalidMaintenanceRequestException(String message) {
        super(message);
    }
}
```

Điểm quan trọng là `repository.save` và `outbox.append` nằm trong cùng transaction. Use case không gọi `NotificationSender` trực tiếp. Nó chỉ ghi nhận sự kiện cần gửi; dispatcher xử lý sau khi transaction commit.

### Vì sao validation nằm trước transaction?

Các kiểm tra thuần như trường bắt buộc và độ dài mô tả không cần giữ connection hoặc mở transaction. Kiểm tra phụ thuộc dữ liệu như thiết bị có tồn tại hay nhân viên có quyền truy cập có thể cần repository hoặc service khác; hãy xác định rõ kiểm tra nào phải nằm trong transaction để tránh race condition.

### Không đặt mọi quy tắc vào use case

Use case điều phối quy trình. Những bất biến phức tạp của phiếu nên được đặt trong domain object hoặc domain service. Ví dụ, nếu phiếu có thể chuyển từ `OPEN` sang `IN_PROGRESS`, `RESOLVED` và `CLOSED`, quy tắc chuyển trạng thái nên được kiểm tra ở miền, không phân tán qua controller và repository.

## 6. Bổ sung test cho dữ liệu không hợp lệ

Một ca sử dụng cần xác nhận rằng đầu vào sai không tạo ra dữ liệu hoặc thông điệp ngoài ý muốn.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class SubmitMaintenanceRequestValidationTest {
    @Test
    void rejectsBlankDescriptionWithoutWritingAnything() {
        RecordingTransactionRunner transactions = new RecordingTransactionRunner();
        var repository = new RecordingMaintenanceRequestRepository(transactions::isActive);
        var outbox = new RecordingNotificationOutbox(transactions::isActive);
        var useCase = new SubmitMaintenanceRequest(
                repository,
                outbox,
                transactions,
                () -> new MaintenanceRequestId("MR-101"),
                () -> "EVT-101",
                Clock.fixed(Instant.EPOCH, ZoneOffset.UTC));

        var invalid = new CreateMaintenanceRequestCommand(
                "EMP-12", "ASSET-7", "   ", Priority.NORMAL);

        assertThrows(InvalidMaintenanceRequestException.class,
                () -> useCase.execute(invalid));

        assertEquals(0, transactions.transactionCount());
        assertEquals(0, repository.saved().size());
        assertEquals(0, outbox.events().size());
    }
}
```

Test xác nhận một đầu vào sai không mở transaction và không ghi dữ liệu. Có thể bổ sung các trường hợp thiếu mã nhân viên, thiếu mã thiết bị, mô tả quá dài và priority null bằng parameterized test nếu chúng cùng kiểm tra một quy tắc.

### Kiểm thử các giá trị biên

Với giới hạn mô tả 2.000 ký tự, cần xem xét:

- 1 ký tự: hợp lệ.
- 2.000 ký tự: hợp lệ.
- 2.001 ký tự: bị từ chối.
- Chuỗi chỉ gồm dấu cách: bị từ chối.
- Chuỗi có khoảng trắng đầu/cuối: được trim theo hợp đồng.

Đừng chỉ kiểm tra một chuỗi dài tùy ý; hãy kiểm tra ngay ranh giới đã nêu trong quy tắc.

## 7. Kiểm thử lỗi repository và outbox

Khi repository thất bại, use case không được ghi thông điệp. Khi outbox thất bại, transaction phải rollback cả phiếu. Hai tình huống cần được kiểm tra riêng.

### Repository thất bại

Có thể dùng fake repository ném lỗi khi lưu:

```java
final class FailingMaintenanceRequestRepository
        implements MaintenanceRequestRepository {
    @Override
    public void save(MaintenanceRequest request) {
        throw new PersistenceException("database unavailable");
    }
}
```

`PersistenceException` là kiểu lỗi ứng dụng do adapter ánh xạ từ lỗi lưu trữ:

```java
public final class PersistenceException extends RuntimeException {
    public PersistenceException(String message) {
        super(message);
    }
}
```

Unit test với fake outbox ghi nhận xem nó có bị gọi hay không:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void doesNotAppendNotificationWhenRepositorySaveFails() {
    var outbox = new RecordingNotificationOutbox(() -> true);
    var transactions = new RecordingTransactionRunner();
    var useCase = new SubmitMaintenanceRequest(
            new FailingMaintenanceRequestRepository(),
            outbox,
            transactions,
            () -> new MaintenanceRequestId("MR-102"),
            () -> "EVT-102",
            Clock.systemUTC());

    assertThrows(PersistenceException.class, () -> useCase.execute(
            new CreateMaintenanceRequestCommand(
                    "EMP-12", "ASSET-7", "Không khởi động được", Priority.HIGH)));

    assertEquals(0, outbox.events().size());
}
```

Test này kiểm tra orchestration: khi save ném lỗi, dòng append không được thực hiện. Trong dự án thật, `PersistenceException` nên là lỗi ứng dụng ổn định được adapter ánh xạ từ lỗi driver; không để use case phụ thuộc mã lỗi SQL cụ thể.

### Outbox thất bại

Nếu `outbox.append` ném lỗi sau khi repository đã ghi, transaction phải rollback. Một fake in-memory đơn giản không chứng minh được điều này vì nó không thực hiện transaction rollback. Hãy dùng integration test với database thật hoặc Testcontainers để xác nhận:

1. Bắt đầu transaction.
2. Repository insert phiếu.
3. Outbox insert ném lỗi có chủ đích.
4. Transaction rollback.
5. Truy vấn database xác nhận không có phiếu và không có outbox event.

Đây là bằng chứng quan trọng của thiết kế. Unit test có thể xác nhận use case gọi hai port trong transaction; chỉ integration test mới xác nhận adapter và transaction manager thực sự rollback dữ liệu.

## 8. Vì sao không gửi email trực tiếp bên trong transaction?

Một cách triển khai ban đầu có thể gọi:

```java
transactions.inTransaction(() -> {
    repository.save(request);
    notificationSender.send(message);
    return request.id();
});
```

Cách này có rủi ro vì database transaction không thể rollback email đã gửi. Nếu email gửi thành công nhưng commit database thất bại, người nhận nhận thông báo cho một phiếu không tồn tại. Nếu commit thành công nhưng provider timeout, caller có thể nghĩ thao tác thất bại và gửi lại, dẫn đến thông báo hoặc tác động lặp. Ngoài ra, gọi mạng trong khi giữ transaction làm connection và lock bị giữ lâu.

### Transactional outbox

Transactional outbox giải quyết khoảng trống giữa commit database và gửi sự kiện:

1. Trong cùng transaction, lưu dữ liệu nghiệp vụ và một bản ghi outbox.
2. Commit cả hai cùng lúc.
3. Dispatcher đọc các bản ghi outbox chưa gửi.
4. Dispatcher gọi notification provider.
5. Khi gửi thành công, đánh dấu bản ghi đã gửi.
6. Khi lỗi tạm thời, lưu thời điểm retry và thông tin lỗi phù hợp.

Nếu transaction rollback, không có outbox event được commit. Nếu provider tạm thời không khả dụng, event vẫn còn trong database để xử lý sau.

### Mô hình outbox tối thiểu

Một bản ghi outbox thường cần:

| Trường | Mục đích |
|---|---|
| `event_id` | Định danh duy nhất và idempotency key |
| `event_type` | Loại sự kiện, ví dụ `MAINTENANCE_REQUEST_SUBMITTED` |
| `payload` | Dữ liệu cần cho việc gửi thông báo |
| `created_at` | Thời điểm tạo |
| `status` | `PENDING`, `PROCESSING`, `DELIVERED` hoặc trạng thái tương đương |
| `attempt_count` | Số lần thử |
| `next_attempt_at` | Thời điểm có thể thử lại |
| `last_error` | Thông tin lỗi đã được lọc, không chứa bí mật |
| `lease_until` | Hạn giữ quyền xử lý khi dispatcher claim event |

Schema thực tế tùy database và yêu cầu vận hành. Điều quan trọng là event có thể được phục hồi sau khi process dừng giữa chừng.

## 9. Xây dựng dispatcher và notification sender

Dispatcher là một thành phần chạy riêng, thường được kích hoạt theo lịch hoặc nhận tín hiệu từ queue. Nó đọc các event pending và gọi provider qua interface.

### Hợp đồng sender

```java
public interface NotificationSender {
    void send(MaintenanceRequestSubmitted event, String idempotencyKey);
}
```

Adapter có thể gửi email, tin nhắn chat hoặc push notification. Interface không nên để use case phụ thuộc vào SDK cụ thể của nhà cung cấp.

### Hợp đồng repository cho outbox dispatcher

```java
import java.time.Duration;
import java.time.Instant;
import java.util.List;

public interface OutboxRepository {
    List<OutboxMessage> claimPending(
            Instant now, int limit, Duration leaseDuration);

    void markDelivered(String eventId, Instant deliveredAt);

    void scheduleRetry(
            String eventId, Instant nextAttemptAt, String safeErrorDescription);

    void markFailedPermanently(String eventId, String safeErrorDescription);
}
```

Một kiểu dữ liệu mà dispatcher nhận từ repository:

```java
import java.time.Duration;

public record OutboxMessage(
        String eventId,
        MaintenanceRequestSubmitted event,
        Duration nextDelay) {}
```

`claimPending` cần được triển khai an toàn khi có nhiều dispatcher chạy đồng thời. Có thể dùng row lock, `SKIP LOCKED`, lease hoặc cơ chế claim tương đương tùy database. Nếu không có cơ chế claim, hai worker có thể cùng gửi một event.

### Luồng dispatcher

```java
import java.time.Clock;
import java.time.Duration;

public final class NotificationDispatcher {
    private final OutboxRepository outbox;
    private final NotificationSender sender;
    private final Clock clock;

    public NotificationDispatcher(
            OutboxRepository outbox,
            NotificationSender sender,
            Clock clock) {
        this.outbox = outbox;
        this.sender = sender;
        this.clock = clock;
    }

    public void dispatchBatch() {
        var now = clock.instant();
        var messages = outbox.claimPending(
                now, 50, Duration.ofSeconds(30));

        for (OutboxMessage message : messages) {
            try {
                sender.send(message.event(), message.eventId());
                outbox.markDelivered(message.eventId(), clock.instant());
            } catch (TransientNotificationException ex) {
                outbox.scheduleRetry(
                        message.eventId(),
                        clock.instant().plus(message.nextDelay()),
                        safeDescription(ex));
            } catch (PermanentNotificationException ex) {
                outbox.markFailedPermanently(
                        message.eventId(), safeDescription(ex));
            }
        }
    }

    private String safeDescription(Exception ex) {
        return ex.getClass().getSimpleName();
    }
}
```

Các kiểu lỗi được phân loại theo hợp đồng provider:

```java
public final class TransientNotificationException extends RuntimeException {
    public TransientNotificationException(String message) {
        super(message);
    }
}

public final class PermanentNotificationException extends RuntimeException {
    public PermanentNotificationException(String message) {
        super(message);
    }
}
```

Đoạn dispatcher là khung minh họa. `OutboxMessage.nextDelay()` lấy độ trễ do retry policy tính trước. Cần phân loại lỗi vĩnh viễn và lỗi tạm thời: lỗi cấu hình hoặc địa chỉ người nhận không hợp lệ có thể cần dead-letter/manual review thay vì retry mãi.

### Gửi thành công nhưng mark delivered thất bại

Có một khoảng thời gian giữa provider nhận thông báo thành công và database ghi trạng thái `DELIVERED`. Nếu process dừng trong khoảng đó, event sẽ được gửi lại. Do đó, outbox thường cung cấp giao nhận ít nhất một lần (at-least-once), không bảo đảm exactly-once trên toàn mạng.

Để tránh thông báo trùng, hãy dùng `eventId` ổn định làm idempotency key nếu provider hỗ trợ. Nếu provider không hỗ trợ, consumer có thể lưu deduplication key hoặc chấp nhận rằng thông báo đôi khi được gửi lại và thiết kế nội dung/UX phù hợp. Không được tạo event ID mới cho mỗi lần retry.

## 10. Kiểm thử dispatcher bằng test double

Use case và dispatcher có trách nhiệm khác nhau, vì vậy test cũng nên tách riêng.

### Test gửi event pending thành công

Một recording sender có thể lưu các event đã nhận:

```java
import java.util.ArrayList;
import java.util.List;

final class RecordingNotificationSender implements NotificationSender {
    private final List<String> sentEventIds = new ArrayList<>();

    @Override
    public void send(MaintenanceRequestSubmitted event, String idempotencyKey) {
        sentEventIds.add(idempotencyKey);
    }

    List<String> sentEventIds() {
        return List.copyOf(sentEventIds);
    }
}
```

Test nên xác nhận:

- Sender nhận đúng event.
- Idempotency key bằng event ID ổn định.
- Sau khi gửi thành công, repository được yêu cầu đánh dấu delivered.
- Một batch chỉ xử lý các event được claim.

Fake repository lưu lại các thao tác của dispatcher:

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

record RetrySchedule(String eventId, Instant nextAttemptAt) {}

final class RecordingOutboxRepository implements OutboxRepository {
    private final List<OutboxMessage> claimed;
    private final List<String> delivered = new ArrayList<>();
    private final List<RetrySchedule> retries = new ArrayList<>();
    private final List<String> failedPermanently = new ArrayList<>();

    RecordingOutboxRepository(List<OutboxMessage> claimed) {
        this.claimed = List.copyOf(claimed);
    }

    @Override
    public List<OutboxMessage> claimPending(
            Instant now, int limit, Duration leaseDuration) {
        return claimed.stream().limit(limit).toList();
    }

    @Override
    public void markDelivered(String eventId, Instant deliveredAt) {
        delivered.add(eventId);
    }

    @Override
    public void scheduleRetry(
            String eventId, Instant nextAttemptAt, String safeErrorDescription) {
        retries.add(new RetrySchedule(eventId, nextAttemptAt));
    }

    @Override
    public void markFailedPermanently(String eventId, String safeErrorDescription) {
        failedPermanently.add(eventId);
    }

    List<String> delivered() {
        return List.copyOf(delivered);
    }

    List<RetrySchedule> retries() {
        return List.copyOf(retries);
    }
}
```

Test thành công:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import org.junit.jupiter.api.Test;

class NotificationDispatcherTest {
    @Test
    void sendsClaimedEventAndMarksItDelivered() {
        Instant now = Instant.parse("2026-12-01T10:00:00Z");
        var event = new MaintenanceRequestSubmitted(
                "EVT-200",
                new MaintenanceRequestId("MR-200"),
                "EMP-12",
                "ASSET-7",
                Priority.NORMAL,
                now);
        var message = new OutboxMessage("EVT-200", event, Duration.ofSeconds(30));
        var outbox = new RecordingOutboxRepository(List.of(message));
        var sender = new RecordingNotificationSender();
        var dispatcher = new NotificationDispatcher(
                outbox, sender, Clock.fixed(now, ZoneOffset.UTC));

        dispatcher.dispatchBatch();

        assertEquals(List.of("EVT-200"), sender.sentEventIds());
        assertEquals(List.of("EVT-200"), outbox.delivered());
        assertEquals(List.of(), outbox.retries());
    }
}
```

### Test lỗi tạm thời

Fake sender ném `TransientNotificationException`. Test xác nhận dispatcher gọi `scheduleRetry` với event ID cũ và một thời điểm thử lại trong tương lai. Không dùng `Thread.sleep`; truyền `Clock.fixed` và kiểm soát delay để test xác định.

### Test lỗi vĩnh viễn

Nếu provider từ chối do địa chỉ không hợp lệ, không nên retry vô hạn. Outbox có thể chuyển event sang `DEAD` hoặc `FAILED_PERMANENT` và ghi thông tin cần thiết cho vận hành. Hợp đồng phải nêu rõ ai xử lý trạng thái đó.

### Test xử lý đồng thời

Unit test có thể kiểm tra thuật toán claim với fake, nhưng tính an toàn của row lock hoặc lease phải được kiểm chứng bằng integration test trên database tương thích. Cần kiểm tra hai worker không claim cùng một event đang có lease hợp lệ.

## 11. Phân biệt unit test, integration test và contract test

Không một loại test nào đủ để chứng minh toàn bộ ca sử dụng. Hãy đặt câu hỏi phù hợp cho từng lớp.

| Loại test | Phần chạy thật | Điều cần xác minh |
|---|---|---|
| Unit test use case | Use case và domain object | Điều phối đúng repository/outbox, validation và kết quả |
| Unit test dispatcher | Dispatcher | Gửi event, retry, đánh dấu delivered hoặc failed đúng hợp đồng |
| Repository integration test | Repository adapter và database thử nghiệm | Mapping, constraint, transaction và rollback |
| Outbox integration test | Outbox adapter và database thử nghiệm | Claim, lease, trạng thái và cập nhật retry |
| Contract test sender | Adapter hoặc provider test double | Payload, header, idempotency key và phản hồi theo hợp đồng |
| End-to-end test | Luồng người dùng xuyên hệ thống thử nghiệm | Tạo phiếu và cuối cùng nhận được thông báo theo kịch bản |

### Unit test không chứng minh transaction thật

Fake transaction runner chỉ chứng minh use case gọi các port bên trong một callback transaction. Nó không chứng minh database rollback. Nếu cần xác nhận tính nguyên tử, hãy chạy test tích hợp với database thử nghiệm, gây lỗi ở bước ghi outbox rồi truy vấn xác nhận bản ghi phiếu không tồn tại.

### Integration test không cần gọi provider production

Có thể dùng SMTP server thử nghiệm, mock HTTP server hoặc sandbox provider. Mục tiêu là kiểm tra request thực tế được tạo đúng và timeout/response được xử lý theo hợp đồng. Không dùng tài khoản hoặc dữ liệu production trong test.

## 12. Tổ chức vòng Red–Green–Refactor

Có thể phát triển ca sử dụng theo các bước sau:

### Red 1 — hành vi thành công

Viết test xác nhận phiếu được lưu và event được ghi vào outbox trong cùng transaction. Chạy test và xác nhận thất bại vì use case chưa tồn tại hoặc chưa đáp ứng hợp đồng.

### Green 1 — triển khai điều phối tối thiểu

Tạo command, domain record, repository port, outbox port, transaction runner và use case. Chỉ triển khai phần cần thiết để test thành công.

### Red 2 — validation

Thêm test cho mô tả trống, trường bắt buộc và giới hạn độ dài. Xác nhận không có thao tác ghi khi command không hợp lệ.

### Green 2 — validation tối thiểu

Thêm validation ở ranh giới use case hoặc value object phù hợp. Không đưa logic HTTP vào lớp nghiệp vụ.

### Red 3 — lỗi lưu trữ

Thêm test cho repository ném lỗi và outbox append thất bại. Xác định hành vi trả về cho caller và yêu cầu rollback.

### Green 3 — ánh xạ lỗi và transaction

Triển khai adapter và transaction boundary. Viết integration test xác nhận rollback khi một thao tác ghi thất bại.

### Red 4 — gửi thông báo

Viết test dispatcher cho event pending, lỗi tạm thời và lỗi vĩnh viễn. Xác nhận event ID được giữ nguyên qua retry.

### Green 4 — dispatcher tối thiểu

Triển khai claim, send, mark delivered và schedule retry.

### Refactor

Sau mỗi lát cắt, xem lại tên, trách nhiệm và ranh giới. Nếu use case phải biết HTTP, SQL hoặc SDK provider, hãy chuyển chi tiết đó về adapter. Chạy lại unit test và integration test liên quan sau refactor.

```mermaid
flowchart TD
    A[Ví dụ nghiệp vụ: gửi phiếu bảo trì] --> B[Viết test use case]
    B --> C[Red: test chưa đạt]
    C --> D[Thêm domain, repository port và outbox port]
    D --> E[Green: lưu phiếu và event]
    E --> F[Thêm test validation và lỗi]
    F --> G[Thêm transaction và adapter]
    G --> H[Integration test rollback]
    H --> I[Thêm test dispatcher và retry]
    I --> J[Triển khai sender adapter]
    J --> K[Refactor và chạy lại suite]
```

## 13. Tổ chức package và dependency direction

Một cấu trúc đơn giản có thể như sau:

```text
maintenance/
  domain/
    MaintenanceRequest.java
    MaintenanceRequestId.java
    MaintenanceRequestStatus.java
    Priority.java
    MaintenanceRequestSubmitted.java
  application/
    SubmitMaintenanceRequest.java
    CreateMaintenanceRequestCommand.java
    MaintenanceRequestRepository.java
    NotificationOutbox.java
    TransactionRunner.java
  infrastructure/
    persistence/
      JdbcMaintenanceRequestRepository.java
      JdbcNotificationOutbox.java
      JdbcTransactionRunner.java
    notification/
      NotificationDispatcher.java
      SmtpNotificationSender.java
      OutboxRepositoryJdbc.java
  web/
    MaintenanceRequestController.java
```

Đây chỉ là một cách tổ chức; dự án có thể dùng package theo feature hoặc module. Điều quan trọng là application/domain không phụ thuộc ngược vào JDBC, framework web hoặc SDK notification provider. Adapter phụ thuộc vào interface mà application định nghĩa.

### Composition root

Nơi khởi tạo ứng dụng kết nối implementation cụ thể:

```java
import java.time.Clock;

var repository = new JdbcMaintenanceRequestRepository(dataSource);
var outbox = new JdbcNotificationOutbox(dataSource);
var transactions = new JdbcTransactionRunner(dataSource);
var useCase = new SubmitMaintenanceRequest(
        repository,
        outbox,
        transactions,
        requestIdGenerator,
        eventIdGenerator,
        Clock.systemUTC());
```

Ví dụ minh họa cách wiring. Trong ứng dụng dùng Spring hoặc framework DI khác, container có thể thực hiện việc này. Test vẫn có thể tạo use case trực tiếp với fake mà không khởi động container.

## 14. Xử lý tính lặp của yêu cầu tạo phiếu

Ngoài việc dispatcher có thể gửi lại một notification event, client cũng có thể gửi lại command tạo phiếu nếu response HTTP bị mất. Khi đó, hệ thống có nguy cơ tạo hai phiếu cho cùng một hành động người dùng.

Nếu nghiệp vụ yêu cầu chống tạo trùng, command nên mang một idempotency key hoặc request ID ổn định do client tạo cho thao tác. Repository bảo vệ key bằng unique constraint và use case trả lại kết quả đã tạo khi nhận cùng key và cùng nội dung.

Hợp đồng cần xác định:

- Key có phạm vi theo người dùng, tenant hay toàn hệ thống?
- Cùng key nhưng payload khác bị từ chối như thế nào?
- Kết quả cũ được lưu trong bao lâu?
- Nếu lần đầu commit thành công nhưng response bị mất, lần gọi lại trả ID phiếu cũ ra sao?
- Event outbox có được tạo lại hay dùng event đã có?

Idempotency cho command và idempotency cho notification là hai lớp riêng. Cả hai cần ID ổn định và lưu trạng thái bền vững ở đúng ranh giới.

## 15. Những lỗi thiết kế thường gặp

- **Controller vừa validate, vừa lưu database, vừa gửi email:** trách nhiệm bị trộn và khó test. Đưa điều phối vào use case, chi tiết I/O vào adapter.
- **Use case phụ thuộc trực tiếp SDK provider:** test cần mock sâu và khó đổi nhà cung cấp. Dùng notification port.
- **Gửi email trước khi commit:** người nhận có thể được báo về phiếu chưa tồn tại. Ghi outbox cùng transaction.
- **Lưu phiếu rồi gửi email đồng bộ mà không có chính sách lỗi:** caller có thể retry và tạo tác động lặp. Xác định rõ best-effort hay durable delivery.
- **Coi fake transaction runner là bằng chứng rollback:** fake không mô phỏng database. Bổ sung integration test.
- **Ghi repository và outbox ở hai transaction độc lập:** có thể lưu phiếu nhưng mất event hoặc ngược lại. Dùng transaction chung hoặc thiết kế phối hợp phù hợp.
- **Retry mọi lỗi gửi thông báo:** lỗi vĩnh viễn bị lặp vô hạn. Phân loại lỗi và có dead-letter/manual handling.
- **Tạo event ID mới khi retry:** provider không nhận diện được thông điệp lặp. Giữ event ID ổn định.
- **Giả định exactly-once delivery:** process có thể dừng sau khi provider nhận thông báo nhưng trước khi đánh dấu delivered. Thiết kế idempotent consumer/provider.
- **Mock cả domain object và mọi collaborator:** test khóa chi tiết nội bộ. Dùng domain object thật, thay thế phụ thuộc I/O.
- **Chỉ có unit test:** không phát hiện lỗi mapping, transaction hoặc claim đồng thời. Bổ sung integration/contract test ở ranh giới.
- **Dùng chung database test mà không cô lập dữ liệu:** test phụ thuộc thứ tự và gây flaky. Tạo dữ liệu riêng, cleanup và kiểm soát transaction.

## 16. Checklist hoàn thành ca sử dụng

### Hợp đồng và thiết kế

- [ ] Command mô tả rõ ý định của caller.
- [ ] Quy tắc validation và kết quả thành công/thất bại được xác định.
- [ ] Use case không phụ thuộc framework web, SQL hoặc SDK provider.
- [ ] Repository port chỉ cung cấp thao tác cần thiết cho nghiệp vụ.
- [ ] Notification port thể hiện rõ ghi outbox hay gửi trực tiếp.
- [ ] Transaction boundary bao trùm các thay đổi cần nguyên tử.
- [ ] ID và thời gian có thể kiểm soát trong test.

### Kiểm thử

- [ ] Test thành công xác nhận dữ liệu phiếu và event được ghi đúng.
- [ ] Test validation xác nhận không có side effect.
- [ ] Test repository failure xác nhận outbox không được append.
- [ ] Integration test xác nhận outbox failure rollback phiếu.
- [ ] Test dispatcher xác nhận gửi event và đánh dấu delivered.
- [ ] Test retry xác nhận lỗi tạm thời được xử lý có giới hạn.
- [ ] Test lỗi vĩnh viễn không retry vô hạn.
- [ ] Test xử lý lặp giữ nguyên event ID hoặc idempotency key.
- [ ] Test hạ tầng cô lập dữ liệu và không dùng provider production.

### Vận hành

- [ ] Outbox có cơ chế claim an toàn khi nhiều worker chạy đồng thời.
- [ ] Event pending quá lâu có thể được quan sát và cảnh báo.
- [ ] Retry có giới hạn, backoff và trạng thái dead-letter phù hợp.
- [ ] Log không chứa bí mật hoặc dữ liệu cá nhân không cần thiết.
- [ ] Có cách phát lại hoặc xử lý thủ công event thất bại vĩnh viễn.

## 17. Bài tập mở rộng

Sau khi hoàn thành luồng cơ bản, hãy mở rộng theo từng lát cắt TDD:

1. Thêm quy tắc chỉ nhân viên thuộc bộ phận quản lý tài sản mới được tạo phiếu cho thiết bị đó.
2. Thêm kiểm tra thiết bị tồn tại bằng một `AssetRepository` port.
3. Thêm idempotency key cho command để client retry mà không tạo phiếu trùng.
4. Thêm ưu tiên `URGENT` với nội dung thông báo khác.
5. Thêm retry policy có exponential backoff và giới hạn số lần thử.
6. Thêm dead-letter state và thao tác retry thủ công cho event không thể gửi.
7. Chạy hai dispatcher song song và kiểm tra cơ chế claim không gửi cùng event đồng thời.
8. Viết contract test cho adapter gửi email hoặc chat.

Với mỗi yêu cầu, hãy viết ví dụ và test trước, xác nhận Red, triển khai thay đổi nhỏ để Green rồi Refactor. Không thêm tất cả tính năng cùng lúc.

Phát triển ca sử dụng có repository và thành phần thông báo là bài tập về phối hợp trách nhiệm và ranh giới, không chỉ là gọi hai phương thức. Use case cần bảo vệ hành vi nghiệp vụ; repository chịu trách nhiệm lưu dữ liệu; outbox ghi nhận yêu cầu thông báo cùng transaction; dispatcher và sender xử lý việc giao thông điệp sau commit. TDD giúp xác định từng hợp đồng bằng test nhỏ, kiểm soát phụ thuộc và phân biệt bằng chứng unit test với bằng chứng integration test. Khi thiết kế rõ các ranh giới này, nhóm có thể thay database hoặc nhà cung cấp thông báo, xử lý lỗi và mở rộng workflow mà vẫn giữ hành vi đã thống nhất.
