# Thay implementation tùy ý làm mất trạng thái, tài nguyên hoặc bất biến

## Vì sao thay Implementor không phải lúc nào cũng an toàn?

Bridge tách Abstraction khỏi Implementor bằng composition. Nhờ đó, một `SessionService` có thể làm việc với `InMemorySessionRepository`, `FileSessionRepository` hoặc `RedisSessionRepository` thông qua cùng một hợp đồng. Việc các lớp cùng triển khai một interface giúp chúng có thể được sử dụng ở cùng một vị trí trong mã nguồn; điều đó chưa đủ để khẳng định ta có thể thay một instance đang chạy bằng instance khác vào bất kỳ thời điểm nào.

Một Concrete Implementor có thể sở hữu dữ liệu đang hoạt động, tài nguyên mở hoặc trạng thái giao thức. Khi thay nó, hệ thống có thể:

- Mất dữ liệu chưa được chuyển sang implementation mới.
- Bỏ lại transaction, file handle, socket, connection pool hoặc subscription chưa được đóng.
- Làm mất trạng thái đang chờ xử lý, offset, sequence number hoặc checkpoint.
- Vi phạm bất biến như tính duy nhất, thứ tự, thời hạn hết hạn, tính nguyên tử hoặc quyền sở hữu dữ liệu.
- Đưa các lời gọi đồng thời vào hai implementation khác nhau và tạo ra kết quả không nhất quán.

Vì vậy, Bridge cho phép tách và lựa chọn cách thực hiện; nó không tự cung cấp cơ chế di chuyển trạng thái, quản lý vòng đời hay đồng bộ khi thay thế. Trước khi thay một Implementor, cần xác định nó là stateless hay stateful, ai sở hữu tài nguyên và những cam kết nào phải được giữ qua thời điểm chuyển đổi.

## Phân biệt thay thế một đối tượng với di chuyển một hệ thống đang hoạt động

Thay implementation lúc khởi tạo ứng dụng thường đơn giản hơn thay nó trong lúc hệ thống đang phục vụ request. Nếu repository mới được tạo trước khi nhận traffic và chưa có dữ liệu, việc chọn repository có thể chỉ là cấu hình dependency injection.

Ngược lại, thay repository đang chứa session đang hoạt động là một thao tác di chuyển dữ liệu. Cần bảo toàn nội dung, thời hạn hết hạn, phiên bản, quyền sở hữu và khả năng đọc/ghi của các request đang diễn ra.

| Tình huống | Rủi ro chính | Cách xử lý phù hợp |
|---|---|---|
| Đổi một strategy stateless, không giữ tài nguyên | Hành vi thuật toán mới có thể khác hợp đồng | Kiểm thử tương đương ngữ nghĩa; thay tham chiếu ở ranh giới an toàn. |
| Đổi renderer có cache nội bộ | Cache mất hoặc kết quả cũ không còn hợp lệ | Có thể làm ấm cache mới; cache phải tái tạo được hoặc được chuyển theo quy tắc rõ. |
| Đổi repository đang chứa dữ liệu | Mất hoặc thiếu bản ghi | Snapshot, import, xác minh rồi mới chuyển traffic. |
| Đổi client sở hữu connection pool | Request đang chạy có thể bị ngắt; socket cũ bị rò rỉ | Ngừng nhận việc mới, drain request cũ, đóng pool sau khi không còn người dùng. |
| Đổi consumer có offset hoặc checkpoint | Bỏ sót hoặc xử lý lặp sự kiện | Chuyển checkpoint và dùng cơ chế idempotency hoặc fencing phù hợp. |
| Đổi implementation có transaction đang mở | Transaction bị bỏ dở hoặc commit sai thứ tự | Hoàn tất/rollback transaction trước cutover; không di chuyển transaction tùy ý giữa backend. |

Một interface chung mô tả thao tác mà Abstraction có thể gọi. Để thay thế an toàn, còn cần hợp đồng vòng đời và trạng thái: dữ liệu nào được bảo toàn, khi nào implementation sẵn sàng, khi nào có thể ngừng implementation cũ và cách xử lý nếu chuyển đổi thất bại.

## Ví dụ: Bridge cho dịch vụ quản lý session

Giả sử ứng dụng có Abstraction `SessionService` và hai Concrete Implementor:

- `InMemorySessionRepository` lưu session trong `Map`.
- `RedisSessionRepository` lưu session ở Redis để chia sẻ giữa nhiều instance ứng dụng.

Hai repository cùng hỗ trợ `find`, `save` và `delete`. Tuy nhiên, nếu `SessionService` đang dùng repository trong bộ nhớ với hàng nghìn session, việc thay field bằng một `RedisSessionRepository` mới chỉ làm các session cũ không còn được tìm thấy. Mã vẫn biên dịch và lời gọi vẫn đúng kiểu, nhưng hành vi nghiệp vụ đã thay đổi.

```mermaid
classDiagram
    class SessionService {
        -SessionRepository repository
        +find(id)
        +save(session)
        +delete(id)
        +replaceRepository(candidate)
    }
    class SessionRepository {
        <<interface>>
        +find(id)
        +save(session)
        +delete(id)
        +flush()
        +close()
    }
    class InMemorySessionRepository
    class RedisSessionRepository
    class SnapshotSource {
        <<interface>>
        +snapshotMigrationState()
    }
    class SnapshotTarget {
        <<interface>>
        +importIntoEmptyStore(snapshot)
    }

    SessionService --> SessionRepository : Bridge composition
    SessionRepository <|.. InMemorySessionRepository
    SessionRepository <|.. RedisSessionRepository
    SnapshotSource <|.. InMemorySessionRepository
    SnapshotSource <|.. RedisSessionRepository
    SnapshotTarget <|.. RedisSessionRepository
```

Trong thiết kế này, `SessionRepository` là Implementor. Hai repository là Concrete Implementor. Các capability `SnapshotSource` và `SnapshotTarget` thể hiện khả năng di chuyển trạng thái; không phải mọi Implementor đều phải hỗ trợ snapshot nếu ứng dụng không bao giờ thay chúng trong lúc chạy.

## Xác định trạng thái và bất biến phải bảo toàn

Trước khi viết cơ chế thay thế, hãy ghi rõ dữ liệu và cam kết của repository. Ví dụ, một session có thể gồm:

| Thành phần | Vì sao cần bảo toàn |
|---|---|
| `sessionId` | Khóa định danh phải duy nhất và không đổi. |
| `ownerId` hoặc `tenantId` | Không được chuyển session sang người dùng hoặc tenant khác. |
| Dữ liệu session | Người dùng tiếp tục phiên làm việc với cùng nội dung. |
| `expiresAt` dạng thời điểm tuyệt đối | Di chuyển không được vô tình gia hạn hoặc rút ngắn TTL. |
| `revision` hoặc version | Ngăn ghi đè dữ liệu mới bằng snapshot cũ. |
| Trạng thái thu hồi | Session đã revoke không được sống lại sau khi import. |

Các bất biến có thể gồm:

- Mỗi `sessionId` chỉ ánh xạ đến một session.
- Session hết hạn không được trả về như session còn hiệu lực.
- Tenant A không thể đọc hoặc ghi session của tenant B.
- Bản ghi đã revoke không được khôi phục bởi một snapshot cũ.
- Một thao tác cập nhật phải giữ ngữ nghĩa atomicity đã công bố.
- Thời hạn hết hạn được giữ nguyên theo thời gian tuyệt đối, không tính lại từ lúc import.

Nếu implementation cũ dùng TTL tương đối, còn implementation mới lưu timestamp tuyệt đối, bước chuyển đổi phải quy đổi theo thời điểm snapshot và giữ lại thời gian còn lại. Không nên gán lại một TTL đầy đủ cho tất cả session vì điều đó có thể làm session tồn tại lâu hơn cam kết.

## Hợp đồng repository và capability di chuyển trạng thái

Ví dụ sau dùng Java 8. `SessionRecord` là dữ liệu bất biến để snapshot không bị thay đổi khi repository tiếp tục hoạt động. `snapshotMigrationState()` trả về các session còn hiệu lực cùng những tombstone thu hồi vẫn cần giữ để ngăn bản ghi cũ sống lại. Các implementation thực tế cần bảo đảm snapshot nhất quán tại một thời điểm và `importIntoEmptyStore()` không làm lộ dữ liệu một phần cho traffic thật.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.concurrent.locks.ReentrantReadWriteLock;

final class SessionRecord {
    final String sessionId;
    final String tenantId;
    final String ownerId;
    final long expiresAtEpochMillis;
    final long revision;
    final String payload;
    final boolean revoked;

    SessionRecord(String sessionId, String tenantId, String ownerId,
                  long expiresAtEpochMillis, long revision,
                  String payload, boolean revoked) {
        this.sessionId = Objects.requireNonNull(sessionId, "sessionId");
        this.tenantId = Objects.requireNonNull(tenantId, "tenantId");
        this.ownerId = Objects.requireNonNull(ownerId, "ownerId");
        this.expiresAtEpochMillis = expiresAtEpochMillis;
        this.revision = revision;
        this.payload = Objects.requireNonNull(payload, "payload");
        this.revoked = revoked;
    }

    @Override
    public boolean equals(Object other) {
        if (!(other instanceof SessionRecord)) return false;
        SessionRecord that = (SessionRecord) other;
        return sessionId.equals(that.sessionId)
                && tenantId.equals(that.tenantId)
                && ownerId.equals(that.ownerId)
                && expiresAtEpochMillis == that.expiresAtEpochMillis
                && revision == that.revision
                && payload.equals(that.payload)
                && revoked == that.revoked;
    }

    @Override
    public int hashCode() {
        return Objects.hash(sessionId, tenantId, ownerId,
                expiresAtEpochMillis, revision, payload, revoked);
    }
}

interface SessionRepository {
    Optional<SessionRecord> find(String sessionId);
    void save(SessionRecord session);
    void delete(String sessionId);
    void flush();
    void close();
}

// Capability: nguồn có thể tạo snapshot nhất quán.
interface SnapshotSource {
    List<SessionRecord> snapshotMigrationState();
}

// Capability: đích có thể nhập snapshot vào một namespace mới, rỗng.
interface SnapshotTarget {
    void importIntoEmptyStore(List<SessionRecord> sessions);
}

// Capability: đích phải sẵn sàng trước khi nhận traffic.
interface RepositoryHealthCheck {
    void verifyReady();
}

final class ReplacementResult {
    final boolean oldRepositoryClosed;
    final RuntimeException cleanupFailure;

    ReplacementResult(boolean oldRepositoryClosed,
                      RuntimeException cleanupFailure) {
        this.oldRepositoryClosed = oldRepositoryClosed;
        this.cleanupFailure = cleanupFailure;
    }
}

final class SessionService {
    private final ReentrantReadWriteLock gate = new ReentrantReadWriteLock();
    private SessionRepository repository;

    SessionService(SessionRepository repository) {
        this.repository = Objects.requireNonNull(repository, "repository");
    }

    Optional<SessionRecord> find(String sessionId) {
        gate.readLock().lock();
        try {
            return repository.find(sessionId);
        } finally {
            gate.readLock().unlock();
        }
    }

    void save(SessionRecord session) {
        gate.writeLock().lock();
        try {
            repository.save(session);
        } finally {
            gate.writeLock().unlock();
        }
    }

    void delete(String sessionId) {
        gate.writeLock().lock();
        try {
            repository.delete(sessionId);
        } finally {
            gate.writeLock().unlock();
        }
    }

    ReplacementResult replaceRepository(SessionRepository candidate) {
        Objects.requireNonNull(candidate, "candidate");
        SessionRepository previous;

        gate.writeLock().lock();
        try {
            previous = repository;
            if (previous == candidate) {
                return new ReplacementResult(true, null);
            }

            if (!(previous instanceof SnapshotSource)
                    || !(candidate instanceof SnapshotTarget)
                    || !(candidate instanceof SnapshotSource)
                    || !(candidate instanceof RepositoryHealthCheck)) {
                throw new IllegalArgumentException(
                        "Both repositories must support the required migration capabilities");
            }

            // Chặn request đi qua SessionService trong lúc snapshot và cutover.
            previous.flush();
            List<SessionRecord> expected =
                    ((SnapshotSource) previous).snapshotMigrationState();

            // Candidate phải là repository mới, đang cô lập và chưa nhận traffic.
            ((SnapshotTarget) candidate).importIntoEmptyStore(
                    Collections.unmodifiableList(new ArrayList<>(expected)));
            candidate.flush();
            ((RepositoryHealthCheck) candidate).verifyReady();

            List<SessionRecord> actual =
                    ((SnapshotSource) candidate).snapshotMigrationState();
            if (!sameSnapshot(expected, actual)) {
                throw new IllegalStateException(
                        "Candidate repository does not preserve the session snapshot");
            }

            // Chỉ chuyển tham chiếu sau khi import và xác minh thành công.
            repository = candidate;
        } catch (RuntimeException migrationFailure) {
            // Khi chưa cutover, repository cũ vẫn là nguồn phục vụ.
            if (candidate != repository) {
                try {
                    candidate.close();
                } catch (RuntimeException closeFailure) {
                    migrationFailure.addSuppressed(closeFailure);
                }
            }
            throw migrationFailure;
        } finally {
            gate.writeLock().unlock();
        }

        // Write lock đã đợi các thao tác cũ kết thúc; sau cutover không request
        // mới nào qua service còn sử dụng previous.
        try {
            previous.close();
            return new ReplacementResult(true, null);
        } catch (RuntimeException cleanupFailure) {
            // Repository mới đã hoạt động; lỗi đóng cũ cần được giám sát riêng.
            return new ReplacementResult(false, cleanupFailure);
        }
    }

    private static boolean sameSnapshot(List<SessionRecord> left,
                                        List<SessionRecord> right) {
        if (left.size() != right.size()) {
            return false;
        }
        return indexBySessionId(left).equals(indexBySessionId(right));
    }

    private static Map<String, SessionRecord> indexBySessionId(
            List<SessionRecord> sessions) {
        Map<String, SessionRecord> indexed = new HashMap<>();
        for (SessionRecord session : sessions) {
            if (indexed.put(session.sessionId, session) != null) {
                throw new IllegalStateException(
                        "Duplicate session id in migration snapshot: " + session.sessionId);
            }
        }
        return indexed;
    }
}
```

Đoạn mã minh họa các ý chính của một cutover có kiểm soát:

1. `SessionService` chặn các thao tác đi qua chính instance service trong lúc chuyển đổi bằng write lock.
2. Repository cũ flush dữ liệu rồi tạo snapshot.
3. Repository mới được nhập snapshot trong trạng thái chưa nhận traffic.
4. Repository mới flush, kiểm tra sức khỏe và tạo snapshot lại để đối chiếu.
5. Chỉ sau khi xác minh mới đổi tham chiếu `repository`.
6. Repository cũ được đóng sau khi không còn request nào qua service sử dụng nó.

Đây là ví dụ minh họa, không phải một giao thức migration dùng trực tiếp cho mọi hệ thống. Khóa chỉ bảo vệ các thao tác đi qua cùng một `SessionService` instance. Nó không chặn writer ở instance khác, tiến trình khác, scheduled job hoặc client truy cập thẳng repository. Hệ thống nhiều writer cần cơ chế đồng bộ phân tán, maintenance window, dual-write/change-data-capture, fencing token hoặc một giao thức cutover phù hợp.

Ngoài ra, candidate phải là một repository mới, cô lập và chưa được chia sẻ với service khác. `importIntoEmptyStore()` phải từ chối đích không rỗng hoặc thực hiện trong namespace staging có thể hủy bỏ. Không nên import đè vào một repository đang phục vụ traffic.

## Vì sao phải chuyển trạng thái trước khi đổi tham chiếu?

Một cách triển khai ngây thơ thường có dạng:

```java
public void setRepository(SessionRepository next) {
    this.repository = next;
}
```

Phương thức này chỉ thay reference. Nó không:

- Chuyển session từ repository cũ sang mới.
- Chờ request đang dùng repository cũ kết thúc.
- Kiểm tra repository mới có sẵn sàng hoặc có đúng schema không.
- Đóng connection pool, file handle hoặc listener của repository cũ.
- Giữ thời hạn hết hạn, revision, trạng thái revoke và quyền sở hữu.
- Xử lý trường hợp import dở dang hoặc candidate lỗi.

Nếu implementation chỉ là một thuật toán stateless, việc thay reference có thể đủ sau khi xác nhận hợp đồng. Nếu implementation có state hoặc resource, thao tác thay thế cần một giao thức rõ ràng.

## Vòng đời tài nguyên phải có chủ sở hữu rõ ràng

Concrete Implementor có thể sở hữu tài nguyên không thể tự biến mất khi reference bị thay:

| Tài nguyên | Rủi ro khi thay implementation | Hành động vòng đời |
|---|---|---|
| JDBC connection pool | Kết nối cũ tiếp tục giữ socket và connection ở database. | Ngừng cấp connection mới, chờ connection đang mượn trả về, đóng pool. |
| HTTP client hoặc gRPC channel | Request đang chạy bị ngắt hoặc thread/socket còn tồn tại. | Drain request, đóng channel sau khi hết request đang hoạt động. |
| File handle hoặc memory-mapped file | Dữ liệu chưa flush hoặc file vẫn bị khóa. | Flush, đóng handle và xác nhận dữ liệu đã bền vững. |
| Message consumer | Hai consumer cùng xử lý hoặc consumer mới bắt đầu sai offset. | Chuyển checkpoint, fencing consumer cũ và quản lý duplicate. |
| Event listener/subscription | Listener cũ vẫn nhận event, dẫn đến xử lý hai lần. | Hủy đăng ký cũ sau khi listener mới sẵn sàng và cutover. |
| Thread pool/background worker | Thread cũ tiếp tục chạy hoặc tác vụ bị bỏ dở. | Ngừng nhận việc, drain queue, chờ hoàn tất hoặc hủy theo chính sách. |
| Transaction đang mở | Commit/rollback không rõ ràng khi backend bị thay. | Hoàn tất hoặc rollback trước cutover; không chuyển transaction tùy ý. |

Một quy tắc hữu ích là tài nguyên phải được đóng bởi thành phần đã tạo hoặc nhận quyền sở hữu nó. Abstraction nên điều phối vòng đời ở mức hợp đồng; Concrete Implementor biết cách đóng pool, channel hoặc file cụ thể. Tránh để cả Abstraction lẫn Implementor cùng đóng một tài nguyên mà không có quy tắc ownership, vì có thể đóng hai lần hoặc đóng khi vẫn còn người dùng.

## Chuyển đổi có thể thất bại: cần điểm commit và rollback

Một quy trình thay thế an toàn cần phân biệt rõ giai đoạn chuẩn bị với giai đoạn đã chuyển traffic.

```mermaid
flowchart TD
    A[Khởi tạo candidate mới] --> B[Kiểm tra cấu hình và health]
    B --> C{Candidate sẵn sàng?}
    C -- Không --> X[Đóng candidate; giữ implementation cũ]
    C -- Có --> D[Quiesce writer và flush dữ liệu cũ]
    D --> E[Snapshot trạng thái]
    E --> F[Import vào candidate staging]
    F --> G[Đối chiếu dữ liệu và bất biến]
    G --> H{Xác minh đạt?}
    H -- Không --> X
    H -- Có --> I[Đổi tham chiếu/route traffic]
    I --> J[Drain và đóng implementation cũ]
    J --> K[Theo dõi implementation mới]
```

Trước điểm commit, nếu import hoặc xác minh thất bại, candidate phải được cô lập và hủy bỏ; implementation cũ tiếp tục phục vụ. Sau điểm commit, traffic đã chuyển sang implementation mới. Không nên tự động quay lại implementation cũ nếu nó không nhận các thay đổi phát sinh sau cutover. Rollback sau commit có thể cần reverse replication hoặc một lần migration ngược, chứ không chỉ gán lại reference cũ.

Với hệ thống lớn không thể dừng ghi trong thời gian snapshot, cần một giao thức migration online: snapshot ban đầu, đồng bộ các thay đổi phát sinh trong lúc copy, tạm dừng writer ngắn ở điểm cutover, áp dụng phần thay đổi cuối, xác minh offset/version rồi chuyển traffic. Dual-write phải xử lý trường hợp một phía ghi thành công còn phía kia thất bại; không được giả định hai backend tự tạo thành một transaction phân tán.

## Những bất biến thường bị phá vỡ khi đổi backend

| Bất biến | Ví dụ vi phạm | Cách kiểm tra trước/sau cutover |
|---|---|---|
| Duy nhất | Hai session có cùng ID sau khi import. | Đếm bản ghi, kiểm tra khóa trùng và constraint đích. |
| Quyền sở hữu | Session của tenant này được đọc bởi tenant khác. | Đối chiếu tenant/owner trên snapshot và chạy test truy cập chéo. |
| Thời hạn | TTL được đặt lại đầy đủ khi import. | So sánh `expiresAt` tuyệt đối và kiểm tra session hết hạn. |
| Phiên bản | Bản ghi revision thấp ghi đè bản mới hơn. | So sánh revision và quy tắc optimistic locking. |
| Thu hồi | Session đã revoke xuất hiện lại. | Snapshot bao gồm trạng thái revoke hoặc tombstone cần thiết. |
| Tính nguyên tử | Chỉ một phần batch được ghi nhưng service báo thành công. | Kiểm tra commit marker, batch status và khả năng phục hồi. |
| Thứ tự | Event có sequence nhỏ hơn được xử lý sau event mới. | Đối chiếu offset/sequence và kiểm tra xử lý lặp hoặc bỏ sót. |
| Độ bền | Repository mới trả thành công trước khi dữ liệu được flush. | Xác nhận durability theo cam kết của backend. |

Không phải mọi backend đều có thể cung cấp cùng mức bảo đảm. Ví dụ, một cache có thể không bền vững qua restart trong khi database có durability. Nếu Abstraction yêu cầu dữ liệu bền vững, không thể thay database bằng cache chỉ vì cả hai cùng có `get` và `put`. Phải làm rõ capability và mức bảo đảm trong hợp đồng.

## Khi nào không nên thay nóng implementation?

Có những trường hợp nên chọn implementation lúc khởi động và chỉ thay trong một quy trình bảo trì có kiểm soát:

- Backend không hỗ trợ snapshot hoặc export dữ liệu nhất quán.
- Transaction hoặc stream đang mở không thể di chuyển.
- Hai backend có semantics khác nhau về durability, ordering hoặc isolation.
- Việc đồng bộ dữ liệu cần downtime hoặc một quy trình migration riêng.
- Tài nguyên cũ không có cơ chế drain/close an toàn.
- Không có cách xác minh dữ liệu và bất biến sau import.

Trong trường hợp đó, giữ một implementation ổn định trong suốt vòng đời tiến trình, hoặc thực hiện migration ở cấp vận hành trước khi khởi động phiên bản ứng dụng mới. Bridge vẫn có giá trị vì nó tách Abstraction khỏi Concrete Implementor; không cần biến mọi reference thành một điểm thay nóng công khai.

## Kiểm thử việc thay thế, không chỉ kiểm thử từng implementation

Kiểm thử contract cho từng Concrete Implementor là cần thiết nhưng chưa đủ. Cần kiểm tra cả quá trình chuyển đổi:

1. **Giữ dữ liệu:** tạo nhiều session với tenant, revision và thời hạn khác nhau; thay repository; xác nhận các session hợp lệ vẫn đọc được.
2. **Giữ bất biến:** thử ID trùng, session đã revoke, session hết hạn và quyền truy cập tenant.
3. **Lỗi khi import:** làm candidate thất bại giữa chừng; xác nhận repository cũ vẫn là repository đang hoạt động.
4. **Candidate không khỏe:** health check thất bại; xác nhận traffic chưa chuyển.
5. **Tài nguyên cũ:** sau cutover, xác nhận connection pool, channel hoặc file handle cũ được đóng sau khi drain.
6. **Request đồng thời:** chạy reader/writer qua `SessionService` trong lúc thay thế; xác nhận không có request nào bị chia đôi giữa hai repository theo cách vi phạm hợp đồng.
7. **Lỗi cleanup:** làm `close()` của repository cũ thất bại; xác nhận repository mới vẫn là active và lỗi cleanup được báo/giám sát.
8. **Restart:** nếu hợp đồng yêu cầu durability, khởi động lại implementation mới và xác nhận dữ liệu vẫn tồn tại.

Một kiểm thử quan trọng là xác nhận repository cũ vẫn phục vụ sau lỗi migration. Nếu test chỉ kiểm tra candidate có nhận đủ dữ liệu trong trường hợp thành công, nó có thể bỏ sót trạng thái nửa chuyển đổi.

## Các lỗi thiết kế thường gặp

- **Chỉ gán lại reference:** bỏ quên dữ liệu, trạng thái đang chờ và tài nguyên cũ.
- **Cho rằng cùng interface đồng nghĩa cùng semantics:** hai repository có thể khác nhau về TTL, durability, ordering hoặc transaction.
- **Snapshot không nhất quán:** snapshot được tạo trong lúc writer vẫn cập nhật, làm mất các thay đổi xảy ra giữa lúc copy.
- **Import trực tiếp vào backend đang phục vụ:** client có thể nhìn thấy dữ liệu một phần hoặc ghi đè lẫn nhau.
- **Đóng implementation cũ ngay khi bắt đầu swap:** request đang dùng nó có thể thất bại.
- **Đóng implementation cũ quá muộn hoặc không đóng:** connection, thread và subscription bị rò rỉ.
- **Rollback bằng cách gán lại reference cũ sau khi đã có write mới:** dữ liệu phát sinh ở backend mới bị mất.
- **Không phân biệt lỗi migration với lỗi cleanup:** migration thất bại trước cutover khác với đóng resource cũ thất bại sau cutover.
- **Dùng lock cục bộ để tuyên bố an toàn toàn hệ thống:** lock chỉ bảo vệ những caller cùng đi qua đúng instance; writer khác vẫn có thể thay đổi dữ liệu.
- **Không xác định owner của tài nguyên:** nhiều thành phần cùng đóng hoặc không thành phần nào đóng resource.

## Quy trình quyết định trước khi thay Implementor

1. Xác định implementation đang giữ state nào và tài nguyên nào.
2. Viết rõ các bất biến và semantics mà Abstraction yêu cầu.
3. Xác định candidate có hỗ trợ state import, health check và lifecycle phù hợp không.
4. Chọn thời điểm chuyển đổi: lúc khởi động, maintenance window hay online migration.
5. Chặn hoặc đồng bộ writer theo phạm vi thực tế của hệ thống.
6. Snapshot, import, flush và xác minh dữ liệu cùng bất biến.
7. Chuyển traffic tại một điểm commit rõ ràng.
8. Drain và đóng implementation cũ; giám sát lỗi cleanup.
9. Chuẩn bị kế hoạch rollback phù hợp với những write đã xảy ra sau cutover.
10. Kiểm thử cả thành công, lỗi giữa chừng, request đồng thời và phục hồi sau restart.

## Ghi nhớ

Bridge cho phép thay đổi Concrete Implementor mà không buộc Abstraction phụ thuộc vào lớp cụ thể, nhưng việc thay một implementation đang hoạt động có thể làm mất state, bỏ rò tài nguyên hoặc phá vỡ bất biến. Với implementation stateful, hãy xem thay thế là một quy trình migration: chuẩn bị candidate, quiesce writer, snapshot, import, xác minh, cutover, drain và đóng implementation cũ. Chỉ dùng thay reference trực tiếp khi implementation thực sự stateless hoặc state có thể bỏ đi an toàn và các hợp đồng còn lại vẫn được giữ.
