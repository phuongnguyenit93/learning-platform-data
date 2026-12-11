# Bảo đảm tính nhất quán khi thay implementation trong môi trường đồng thời

Trong mẫu **Bridge (Cầu nối)**, Abstraction giữ một tham chiếu đến Implementor và ủy quyền các thao tác nền tảng qua hợp đồng. Khi ứng dụng cho phép thay implementation trong lúc đang chạy, bài toán không còn chỉ là gán một tham chiếu mới. Nhiều luồng có thể đang sử dụng backend cũ, backend mới cần được khởi tạo, tài nguyên cũ phải được giải phóng và các thao tác đang diễn ra cần nhìn thấy một trạng thái nhất quán.

Một thiết kế an toàn phải xác định rõ **thời điểm chuyển đổi có hiệu lực**, cách xử lý các thao tác đang chạy, quyền sở hữu vòng đời của từng backend và hành vi khi chuẩn bị hoặc dọn tài nguyên thất bại. Bài học này dùng remote điều khiển thiết bị để minh họa quy trình thay implementation với khóa đọc/ghi, bước prepare–commit, xử lý lỗi và kiểm thử đồng thời.

## 1. Vì sao thay một tham chiếu chưa đủ?

Giả sử `RemoteControl` giữ trường `Device device`. Một phương thức đơn giản có thể trông như sau:

```java
private Device device;

public void connect(Device next) {
    device = next;
}
```

Đoạn mã này không xác định được điều gì xảy ra nếu một luồng đang gọi `device.enable()` trong lúc luồng khác thay `device`. Một luồng có thể đọc tham chiếu cũ, luồng khác gán tham chiếu mới rồi đóng backend cũ, trong khi lời gọi đầu tiên vẫn đang chạy trên backend vừa bị đóng.

Một trường `volatile` hoặc `AtomicReference<Device>` giúp công bố tham chiếu mới một cách an toàn về mặt visibility, nhưng tự nó không bảo đảm vòng đời backend. Thao tác đọc tham chiếu và sử dụng tài nguyên là hai hành động khác nhau: một luồng có thể lấy được tham chiếu cũ ngay trước khi luồng khác thay nó và đóng tài nguyên.

Trước khi chọn cơ chế đồng bộ, hãy xác định các yêu cầu:

- Mỗi thao tác đang chạy phải sử dụng một backend nhất quán trong toàn bộ thao tác.
- Không đóng backend cũ khi vẫn còn thao tác đang sử dụng nó.
- Backend mới phải được khởi tạo và kiểm tra trước khi trở thành backend hiện hành.
- Nếu chuẩn bị backend mới thất bại, backend cũ tiếp tục hoạt động.
- Sau thời điểm commit, các thao tác mới phải dùng backend mới.
- Lỗi khi đóng backend cũ sau commit phải được báo riêng, vì việc thay backend đã có hiệu lực.

## 2. Xác định thời điểm chuyển đổi có hiệu lực

Một cách dễ hiểu là dùng `ReentrantReadWriteLock` để bảo vệ tham chiếu hiện hành:

- Mỗi thao tác sử dụng backend lấy **read lock**, đọc backend hiện hành và giữ khóa trong suốt thao tác.
- Thao tác thay backend chuẩn bị ứng viên trong khi các thao tác bình thường vẫn chạy trên backend cũ.
- Khi ứng viên đã sẵn sàng, thao tác thay backend lấy **write lock**. Khóa này đợi tất cả read lock hiện có kết thúc và ngăn thao tác mới bắt đầu.
- Trong write lock, thay tham chiếu hiện hành sang ứng viên. Đây là **điểm commit**.
- Sau khi nhả write lock, thao tác mới có thể sử dụng backend mới. Backend cũ đã không còn người dùng đang giữ read lock nên có thể được đóng.

```mermaid
sequenceDiagram
    participant A as Luồng thao tác
    participant R as RemoteControl
    participant B as Backend cũ
    participant S as Luồng thay backend
    participant N as Backend mới
    A->>R: Lấy read lock
    R->>B: Thực hiện thao tác
    S->>N: prepare()
    N-->>S: Sẵn sàng
    S->>R: Yêu cầu write lock
    Note over S,R: Chờ thao tác đang giữ read lock kết thúc
    B-->>A: Hoàn tất thao tác
    A->>R: Nhả read lock
    R->>R: Gán current = backend mới
    Note over R: Điểm commit
    R-->>S: Nhả write lock
    S->>B: close() backend cũ
    A->>R: Thao tác tiếp theo
    R->>N: Sử dụng backend mới
```

Quy tắc này tạo ra một ranh giới rõ: thao tác bắt đầu trước commit hoàn tất trên backend cũ; thao tác bắt đầu sau commit sử dụng backend mới. Nó tránh tình trạng một thao tác đọc backend ở đầu rồi vô tình gọi các phương thức tiếp theo trên backend khác.

## 3. Tách chuẩn bị, commit và giải phóng tài nguyên

Thay implementation có vòng đời thường gồm ba giai đoạn:

1. **Prepare:** khởi tạo backend ứng viên, mở kết nối, xác thực cấu hình và kiểm tra capability. Backend hiện hành vẫn phục vụ yêu cầu trong giai đoạn này.
2. **Commit:** khi ứng viên sẵn sàng, chờ các thao tác đang chạy trên backend cũ hoàn tất, rồi thay tham chiếu hiện hành trong vùng đồng bộ.
3. **Cleanup:** sau commit, đóng backend cũ và giải phóng tài nguyên của nó.

Nếu `prepare()` thất bại, không thực hiện commit. Backend cũ tiếp tục là backend hiện hành. Backend ứng viên cần được đóng hoặc giải phóng phần tài nguyên đã cấp phát dở; lỗi cleanup bổ sung nên được gắn vào lỗi prepare ban đầu.

Nếu commit thành công nhưng `close()` backend cũ thất bại, backend mới vẫn là backend hiện hành. Không nên âm thầm rollback sang backend cũ vì backend đó có thể đã đóng một phần hoặc ở trạng thái không xác định. Hãy báo riêng rằng **chuyển đổi đã thành công nhưng cleanup thất bại** để hệ thống có thể ghi log, cảnh báo hoặc lên lịch dọn tài nguyên.

| Giai đoạn | Lỗi | Backend hiện hành | Hành động |
|---|---|---|---|
| Prepare ứng viên | Khởi tạo hoặc kiểm tra thất bại | Backend cũ | Đóng ứng viên, giữ backend cũ. |
| Chờ commit | Luồng đang sử dụng backend cũ chưa kết thúc | Backend cũ | Tiếp tục chờ hoặc áp dụng timeout theo chính sách. |
| Commit | Ứng viên không đáp ứng capability | Backend cũ | Từ chối trước khi thay tham chiếu. |
| Cleanup sau commit | Đóng backend cũ thất bại | Backend mới | Giữ backend mới, báo lỗi cleanup riêng. |

## 4. Quyền sở hữu và vòng đời Implementor

Khi một Abstraction quản lý backend có tài nguyên, cần quy định ai sở hữu đối tượng:

- Nếu `RemoteControl` sở hữu backend, nó có trách nhiệm đóng backend hiện hành khi bị đóng và đóng backend cũ sau khi thay thành công.
- Nếu backend được chia sẻ giữa nhiều abstraction, một remote không được tự ý đóng nó. Khi đó cần một owner hoặc resource manager riêng, hoặc cơ chế tham chiếu/lease rõ ràng.
- Không để Client tiếp tục gọi trực tiếp một backend sau khi đã chuyển quyền sở hữu cho `RemoteControl`.
- Không truyền cùng một instance làm ứng viên cho hai remote cùng sở hữu, trừ khi contract hỗ trợ chia sẻ và có cơ chế vòng đời tương ứng.

Ví dụ dưới đây giả định mỗi `RemoteControl` sở hữu độc quyền `Device` mà nó nhận. `prepare()` được gọi trước khi một backend mới được commit. Nếu prepare thất bại, remote đóng ứng viên. Khi commit thành công, remote đóng backend trước đó. Nếu cần chia sẻ backend, hãy thiết kế ownership khác thay vì áp dụng quy tắc đóng này một cách máy móc.

## 5. Ví dụ Java: thay backend có đồng bộ và quản lý vòng đời

Ví dụ sau có thể lưu thành `BridgeLifecycleExample.java`. Mã sử dụng Java 8 trở lên. Nó minh họa read/write lock, tuần tự hóa các lần thay backend, giữ backend cũ khi prepare thất bại và biểu diễn riêng lỗi cleanup sau commit.

```java
import java.util.Objects;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.locks.ReentrantLock;
import java.util.concurrent.locks.ReentrantReadWriteLock;
import java.util.function.Consumer;

public final class BridgeLifecycleExample {
    interface Device {
        void prepare();
        boolean isEnabled();
        void enable();
        void disable();
        void close();
    }

    interface VolumeDevice extends Device {
        int volume();
        void setVolume(int value);
    }

    static final class SwapResult {
        private final boolean changed;
        private final RuntimeException cleanupFailure;

        SwapResult(boolean changed, RuntimeException cleanupFailure) {
            this.changed = changed;
            this.cleanupFailure = cleanupFailure;
        }

        boolean changed() {
            return changed;
        }

        RuntimeException cleanupFailure() {
            return cleanupFailure;
        }
    }

    static abstract class RemoteControl implements AutoCloseable {
        private final ReentrantReadWriteLock deviceLock =
                new ReentrantReadWriteLock();
        private final ReentrantLock replacementLock = new ReentrantLock();
        private Device current;

        protected RemoteControl(Device initial) {
            Device candidate = Objects.requireNonNull(initial, "initial");
            try {
                candidate.prepare();
                current = candidate;
            } catch (RuntimeException failure) {
                closeAfterFailure(candidate, failure);
                throw failure;
            }
        }

        public final void power() {
            withDevice(active -> {
                if (active.isEnabled()) {
                    active.disable();
                } else {
                    active.enable();
                }
            });
        }

        protected final void withDevice(Consumer<Device> action) {
            deviceLock.readLock().lock();
            try {
                Device active = requireCurrent();
                action.accept(active);
            } finally {
                deviceLock.readLock().unlock();
            }
        }

        protected void validateCandidate(Device candidate) {
            // Abstraction cơ bản chấp nhận mọi Device.
        }

        public final SwapResult replace(Device candidate) {
            Objects.requireNonNull(candidate, "candidate");
            replacementLock.lock();
            try {
                deviceLock.readLock().lock();
                try {
                    if (requireCurrent() == candidate) {
                        return new SwapResult(false, null);
                    }
                } finally {
                    deviceLock.readLock().unlock();
                }

                // Từ chối ứng viên không phù hợp trước khi nhận ownership.
                validateCandidate(candidate);

                // Prepare ngoài write lock: backend cũ vẫn phục vụ yêu cầu.
                try {
                    candidate.prepare();
                } catch (RuntimeException failure) {
                    closeAfterFailure(candidate, failure);
                    throw failure;
                }

                Device previous;
                deviceLock.writeLock().lock();
                try {
                    // Write lock đợi mọi thao tác cũ nhả read lock.
                    previous = requireCurrent();
                    current = candidate; // Điểm commit.
                } finally {
                    deviceLock.writeLock().unlock();
                }

                // Không còn thao tác nào có thể đang dùng previous.
                RuntimeException cleanupFailure = null;
                try {
                    previous.close();
                } catch (RuntimeException failure) {
                    cleanupFailure = failure;
                }
                return new SwapResult(true, cleanupFailure);
            } finally {
                replacementLock.unlock();
            }
        }

        private Device requireCurrent() {
            if (current == null) {
                throw new IllegalStateException("RemoteControl is closed");
            }
            return current;
        }

        private static void closeAfterFailure(
                Device candidate, RuntimeException originalFailure) {
            try {
                candidate.close();
            } catch (RuntimeException cleanupFailure) {
                originalFailure.addSuppressed(cleanupFailure);
            }
        }

        @Override
        public final void close() {
            replacementLock.lock();
            try {
                Device previous;
                deviceLock.writeLock().lock();
                try {
                    previous = current;
                    current = null;
                } finally {
                    deviceLock.writeLock().unlock();
                }
                if (previous != null) {
                    previous.close();
                }
            } finally {
                replacementLock.unlock();
            }
        }
    }

    static final class BasicRemote extends RemoteControl {
        BasicRemote(Device initial) {
            super(initial);
        }
    }

    static final class VolumeRemote extends RemoteControl {
        VolumeRemote(VolumeDevice initial) {
            super(initial);
        }

        @Override
        protected void validateCandidate(Device candidate) {
            if (!(candidate instanceof VolumeDevice)) {
                throw new IllegalArgumentException(
                        "VolumeRemote requires VolumeDevice");
            }
        }

        public void mute() {
            withDevice(active -> ((VolumeDevice) active).setVolume(0));
        }
    }

    // Thiết bị giả lập có thể chặn một thao tác hoặc làm prepare/close thất bại.
    static final class MemoryTelevision implements VolumeDevice {
        private final String name;
        private final CountDownLatch enableEntered;
        private final CountDownLatch releaseEnable;
        private final CountDownLatch preparedSignal;
        private final boolean failPrepare;
        private final boolean failClose;
        private volatile boolean enabled;
        private volatile int volume = 20;
        private volatile boolean closed;
        private volatile boolean closedWhileInUse;
        private volatile boolean operationActive;

        MemoryTelevision(String name) {
            this(name, null, null, null, false, false);
        }

        MemoryTelevision(
                String name,
                CountDownLatch enableEntered,
                CountDownLatch releaseEnable,
                CountDownLatch preparedSignal,
                boolean failPrepare,
                boolean failClose) {
            this.name = name;
            this.enableEntered = enableEntered;
            this.releaseEnable = releaseEnable;
            this.preparedSignal = preparedSignal;
            this.failPrepare = failPrepare;
            this.failClose = failClose;
        }

        public void prepare() {
            if (preparedSignal != null) {
                preparedSignal.countDown();
            }
            if (failPrepare) {
                throw new IllegalStateException(name + " prepare failed");
            }
        }

        public boolean isEnabled() {
            return enabled;
        }

        public void enable() {
            operationActive = true;
            try {
                if (enableEntered != null) {
                    enableEntered.countDown();
                }
                if (releaseEnable != null) {
                    await(releaseEnable);
                }
                enabled = true;
            } finally {
                operationActive = false;
            }
        }

        public void disable() {
            enabled = false;
        }

        public int volume() {
            return volume;
        }

        public void setVolume(int value) {
            if (value < 0 || value > 100) {
                throw new IllegalArgumentException("Volume must be 0..100");
            }
            volume = value;
        }

        public void close() {
            if (operationActive) {
                closedWhileInUse = true;
            }
            closed = true;
            if (failClose) {
                throw new IllegalStateException(name + " close failed");
            }
        }
    }

    static final class Projector implements Device {
        private boolean enabled;
        private boolean prepared;
        private boolean closed;

        public void prepare() {
            prepared = true;
        }

        public boolean isEnabled() {
            return enabled;
        }

        public void enable() {
            enabled = true;
        }

        public void disable() {
            enabled = false;
        }

        public void close() {
            closed = true;
        }
    }

    static void await(CountDownLatch latch) {
        try {
            latch.await();
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Operation interrupted", interrupted);
        }
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void expectThrows(Class<? extends RuntimeException> type,
                             Runnable action) {
        try {
            action.run();
        } catch (RuntimeException failure) {
            if (type.isInstance(failure)) {
                return;
            }
            throw new AssertionError("Unexpected exception: " + failure, failure);
        }
        throw new AssertionError("Expected " + type.getSimpleName());
    }

    static void testPrepareFailureKeepsOldDevice() {
        MemoryTelevision active = new MemoryTelevision("active");
        MemoryTelevision candidate = new MemoryTelevision(
                "candidate", null, null, null, true, false);
        VolumeRemote remote = new VolumeRemote(active);

        expectThrows(IllegalStateException.class,
                () -> remote.replace(candidate));
        check(candidate.closed, "Failed candidate must be closed");
        check(!active.closed, "Active device must remain open");

        remote.mute();
        check(active.volume() == 0, "Old device must remain active");
        remote.close();
    }

    static void testIncompatibleCandidateIsRejected() {
        MemoryTelevision active = new MemoryTelevision("active");
        Projector projector = new Projector();
        VolumeRemote remote = new VolumeRemote(active);

        expectThrows(IllegalArgumentException.class,
                () -> remote.replace(projector));
        check(!projector.prepared,
                "Incompatible candidate must be rejected before prepare");
        remote.mute();
        check(active.volume() == 0, "Old device must remain connected");
        remote.close();
    }

    static void testCleanupFailureDoesNotUndoCommit() {
        MemoryTelevision oldDevice = new MemoryTelevision(
                "old", null, null, null, false, true);
        MemoryTelevision newDevice = new MemoryTelevision("new");
        VolumeRemote remote = new VolumeRemote(oldDevice);

        SwapResult result = remote.replace(newDevice);
        check(result.changed(), "Replacement should be committed");
        check(result.cleanupFailure() != null,
                "Old device cleanup failure must be reported");

        remote.mute();
        check(newDevice.volume() == 0,
                "New device must remain active after old cleanup failure");
        remote.close();
    }

    static void testSwitchWaitsForInFlightOperation() throws Exception {
        CountDownLatch entered = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        CountDownLatch candidatePrepared = new CountDownLatch(1);
        MemoryTelevision oldDevice = new MemoryTelevision(
                "old", entered, release, null, false, false);
        MemoryTelevision newDevice = new MemoryTelevision(
                "new", null, null, candidatePrepared, false, false);
        BasicRemote remote = new BasicRemote(oldDevice);
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            Future<?> operation = pool.submit(remote::power);
            check(entered.await(2, TimeUnit.SECONDS),
                    "Old operation did not start");

            Future<SwapResult> replacement =
                    pool.submit(() -> remote.replace(newDevice));
            check(candidatePrepared.await(2, TimeUnit.SECONDS),
                    "Candidate was not prepared");

            try {
                replacement.get(100, TimeUnit.MILLISECONDS);
                throw new AssertionError(
                        "Replacement must wait for the active read lock");
            } catch (TimeoutException expected) {
                // Expected: operation still uses oldDevice.
            }

            check(!oldDevice.closed,
                    "Old device must not close while operation is active");
            release.countDown();
            operation.get(2, TimeUnit.SECONDS);
            SwapResult result = replacement.get(2, TimeUnit.SECONDS);

            check(result.changed(), "Replacement did not commit");
            check(oldDevice.closed, "Old device should close after commit");
            check(!oldDevice.closedWhileInUse,
                    "Old device was closed during an operation");

            remote.power();
            check(newDevice.isEnabled(),
                    "Calls after commit must use the new device");
        } finally {
            release.countDown();
            pool.shutdownNow();
            remote.close();
        }
    }

    public static void main(String[] args) throws Exception {
        testPrepareFailureKeepsOldDevice();
        testIncompatibleCandidateIsRejected();
        testCleanupFailureDoesNotUndoCommit();
        testSwitchWaitsForInFlightOperation();
        System.out.println("All lifecycle tests passed.");
    }
}
```

Biên dịch và chạy bằng Java 8 trở lên:

```bash
javac BridgeLifecycleExample.java
java BridgeLifecycleExample
```

Ví dụ minh họa các quy tắc chính:

- `withDevice()` giữ read lock trong suốt thao tác, nên backend không bị đóng giữa chừng.
- `replace()` dùng `replacementLock` để tuần tự hóa các lần thay backend và thao tác `close()`.
- Ứng viên được kiểm tra capability và `prepare()` trước khi lấy write lock; yêu cầu bình thường vẫn được phục vụ bằng backend cũ trong lúc chuẩn bị.
- Write lock đợi các thao tác cũ kết thúc; phép gán `current = candidate` là điểm commit.
- Backend cũ chỉ được đóng sau khi write lock đã chặn và drain các thao tác đang sử dụng nó.
- Nếu cleanup backend cũ thất bại, `SwapResult` báo lỗi nhưng backend mới vẫn hoạt động.

Đây là ví dụ đồng bộ trong một tiến trình, không phải giải pháp hoàn chỉnh cho mọi backend. Các hệ thống cần cancellation, timeout, retry, health check hoặc phục hồi sau crash cần mở rộng contract và chính sách vận hành tương ứng.

## 6. Vì sao dùng cả read/write lock và replacement lock?

Hai khóa bảo vệ hai loại bất biến khác nhau:

| Khóa | Bảo vệ điều gì? | Ai sử dụng? |
|---|---|---|
| `deviceLock` | Không thay hoặc đóng backend khi thao tác đang sử dụng nó; công bố một điểm commit rõ ràng. | Mỗi thao tác lấy read lock; thay hoặc đóng backend lấy write lock. |
| `replacementLock` | Không cho hai lần replace hoặc replace/close chạy chồng lấn và làm lẫn ownership. | Các thao tác thay backend và đóng remote. |

Nếu chỉ có read/write lock, hai luồng replace có thể cùng chuẩn bị ứng viên, sau đó thay lần lượt và phải xử lý phức tạp hơn về thứ tự cleanup. `replacementLock` tuần tự hóa các yêu cầu vòng đời. Trong ví dụ, nó được giữ trong suốt prepare, commit và cleanup. Điều này đơn giản hóa ownership nhưng có nghĩa một lần prepare hoặc close bị treo sẽ chặn lần thay/đóng tiếp theo. Cần đặt timeout ở tầng backend nếu thao tác tài nguyên có thể không kết thúc.

Không giữ write lock trong khi chuẩn bị backend mới. Prepare có thể chậm vì mở kết nối hoặc xác thực; nếu giữ write lock từ đầu, mọi thao tác bình thường sẽ bị chặn trong suốt quá trình đó dù backend cũ vẫn sẵn sàng.

## 7. Giới hạn của read/write lock và lựa chọn chính sách

Read/write lock là một lựa chọn phù hợp khi mỗi thao tác có thời gian hữu hạn và có thể chờ backend cũ hoàn tất trước khi commit. Nhưng nó không phải lựa chọn duy nhất.

**Khóa trong suốt thao tác:** đơn giản và đảm bảo backend không bị đóng khi đang được sử dụng. Nhược điểm là thao tác chậm giữ read lock lâu, làm thay backend phải chờ.

**Lease hoặc reference counting:** mỗi thao tác lấy một lease đến backend; khi thay tham chiếu, backend cũ chuyển sang trạng thái retiring và chỉ được đóng khi số lease về 0. Cách này hữu ích khi không muốn giữ một khóa đọc quanh thao tác dài, nhưng cần quản lý cấp/nhả lease chính xác, kể cả khi exception hoặc cancellation.

**Atomic reference kèm lifecycle manager:** atomic swap giúp công bố tham chiếu mới, còn một manager riêng theo dõi backend cũ và chờ các operation lease kết thúc trước khi close. Chỉ dùng `AtomicReference` mà không có phần quản lý vòng đời là chưa đủ.

**Tạo abstraction mới thay vì mutate abstraction hiện tại:** nếu nghiệp vụ không cần giữ nguyên identity của RemoteControl, có thể chuẩn bị backend mới, tạo RemoteControl mới rồi thay tham chiếu ở cấp ứng dụng. Cách này giảm trạng thái mutable trong Bridge, nhưng Client hoặc container cần có điểm cập nhật tham chiếu nhất quán.

Chọn cách đơn giản nhất đáp ứng thời gian chờ, thông lượng và yêu cầu vòng đời. Đừng thêm lease manager hoặc state machine phức tạp nếu thao tác ngắn và khóa đọc/ghi đáp ứng được.

## 8. Trạng thái thiết bị có được chuyển sang backend mới không?

Thay implementation không tự động có nghĩa là chuyển trạng thái. Nếu TV cũ đang bật ở âm lượng 40, backend mới có thể khởi tạo ở trạng thái tắt với âm lượng mặc định. Hãy xác định chính sách trước khi triển khai:

- **Không chuyển trạng thái:** backend mới bắt đầu theo trạng thái riêng; Client được thông báo hoặc giao diện đọc trạng thái mới sau commit.
- **Chuyển cấu hình mong muốn:** trước commit, đọc một snapshot cấu hình logic như âm lượng mong muốn hoặc chế độ hoạt động, rồi áp dụng cho backend mới trong prepare.
- **Chuyển trạng thái đã xác nhận:** chỉ thực hiện nếu backend cũ có thể cung cấp snapshot đáng tin cậy và backend mới có thể khôi phục trạng thái tương đương.
- **Chuyển có giới hạn:** chỉ di chuyển những trường có cùng ngữ nghĩa. Không sao chép trực tiếp dữ liệu nội bộ của một nhà sản xuất sang backend khác.

Nếu trạng thái không thể chuyển đầy đủ, hãy công bố hành vi sau thay đổi. Ví dụ, remote vẫn giữ cấu hình âm lượng mong muốn nhưng trạng thái nguồn của thiết bị mới được đọc lại từ phần cứng. Không nên giả định hai backend có cùng cách biểu diễn hoặc cùng khả năng khôi phục.

## 9. Xử lý lỗi và tính nhất quán sau mỗi giai đoạn

Hãy định nghĩa trạng thái quan sát được của remote ở từng kết quả:

| Tình huống | Backend hiện hành sau thao tác | Trạng thái ứng viên/cũ | Điều Client cần biết |
|---|---|---|---|
| Candidate không tương thích | Cũ | Ứng viên chưa được prepare | Yêu cầu bị từ chối; không thay đổi kết nối. |
| Candidate prepare thất bại | Cũ | Ứng viên được cleanup best-effort | Thay đổi không xảy ra; lỗi prepare được báo. |
| Chờ write lock | Cũ | Ứng viên đã sẵn sàng | Chuyển đổi đang chờ thao tác cũ hoàn tất. |
| Commit thành công, cleanup cũ thành công | Mới | Cũ đã đóng | Chuyển đổi hoàn tất. |
| Commit thành công, cleanup cũ thất bại | Mới | Cũ có thể còn tài nguyên sót | Chuyển đổi đã có hiệu lực; cần xử lý cleanup. |
| Remote đóng | Không có | Backend hiện hành được đóng | Các thao tác sau đó bị từ chối. |

Một lỗi quan trọng là **không rõ commit đã xảy ra hay chưa**. API nên tránh ném một exception chung khiến Client không biết backend nào đang hoạt động. `SwapResult` trong ví dụ tách `changed` và `cleanupFailure`, vì lỗi cleanup xảy ra sau commit không đồng nghĩa thao tác thay backend thất bại.

## 10. Kiểm thử đồng thời một cách xác định

Kiểm thử concurrency không nên chỉ dựa vào `Thread.sleep()` rồi hy vọng hai luồng chạy đúng thứ tự. Hãy dùng `CountDownLatch`, `CyclicBarrier` hoặc công cụ đồng bộ khác để điều khiển chính xác điểm dừng.

Ví dụ trong `testSwitchWaitsForInFlightOperation()` sử dụng ba latch:

1. `entered` báo rằng thao tác trên backend cũ đã bắt đầu và đang giữ read lock.
2. `candidatePrepared` báo backend mới đã hoàn tất prepare.
3. `release` cho phép thao tác cũ tiếp tục và kết thúc.

Khi thao tác cũ đang bị chặn, test bắt đầu replace và xác nhận replace chưa hoàn tất. Sau khi nhả `release`, thao tác cũ kết thúc, replace commit, backend cũ được đóng và lời gọi tiếp theo đi đến backend mới.

Các test concurrency nên có timeout để tránh treo vô hạn. Khi timeout, cần giải phóng latch trong `finally` và dọn executor để test không để lại luồng nền.

## 11. Ma trận kiểm thử vòng đời

| Kịch bản | Kết quả cần xác nhận |
|---|---|
| Khởi tạo backend ban đầu thành công | Remote chỉ được công bố sau khi backend sẵn sàng. |
| Khởi tạo backend ban đầu thất bại | Candidate được cleanup; constructor không tạo remote nửa khởi tạo. |
| Candidate sai capability | Bị từ chối trước prepare; backend hiện hành không đổi. |
| Candidate prepare thất bại | Backend cũ tiếp tục nhận lệnh; candidate được cleanup best-effort. |
| Một thao tác đang chạy khi replace | Replace đợi thao tác kết thúc; không đóng backend đang được dùng. |
| Replace thành công | Lời gọi sau commit dùng backend mới; backend cũ được đóng sau drain. |
| Cleanup backend cũ thất bại | Backend mới vẫn là hiện hành; lỗi cleanup được báo riêng. |
| Hai yêu cầu replace đồng thời | Được tuần tự hóa theo chính sách đã định. |
| Close đồng thời với replace | Thứ tự được tuần tự hóa; không có backend bị đóng khi đang dùng. |
| Thao tác sau khi remote đóng | Bị từ chối bằng lỗi trạng thái rõ ràng. |
| Thay backend lặp lại nhiều lần | Không rò tài nguyên và không còn thao tác trên backend đã retiring. |

Ngoài unit test, cần integration test với backend thật hoặc môi trường giả lập giao thức để xác minh timeout, mất kết nối, xác nhận trạng thái và đóng tài nguyên. Unit test với fake chỉ chứng minh logic điều phối và đồng bộ trong phạm vi fake.

## 12. Các rủi ro khi dùng khóa

**Giữ read lock quá lâu:** một thao tác I/O không có timeout có thể khiến replace chờ mãi. Đặt timeout ở tầng giao tiếp, cancellation hoặc chính sách drain rõ ràng.

**Gọi replace từ bên trong thao tác đang giữ read lock:** cố nâng cấp read lock thành write lock có thể gây deadlock. Không gọi `replace()` đồng bộ bên trong callback được thực thi bởi `withDevice()`.

**Gọi callback bên ngoài trong khi giữ khóa:** callback có thể gọi ngược vào remote hoặc chờ một luồng khác cần write lock. Giữ vùng khóa nhỏ, chỉ bao quanh thao tác backend cần bảo vệ; thiết kế API tránh callback tùy ý.

**Đóng backend trong write lock:** thao tác `close()` có thể chậm và chặn mọi luồng. Sau khi write lock đã drain các reader và commit xong, có thể đóng backend cũ ngoài `deviceLock` nhưng vẫn giữ `replacementLock` để tuần tự hóa vòng đời.

**Cho phép backend được chia sẻ mà vẫn đóng trực tiếp:** một remote có thể đóng tài nguyên mà remote khác đang dùng. Phải có quy tắc ownership hoặc resource manager chung.

**Bỏ qua lỗi cleanup:** lỗi đóng socket hoặc driver có thể gây rò tài nguyên. Báo lỗi, ghi nhận backend đã retiring và có quy trình retry hoặc dọn dẹp riêng.

## 13. Checklist review

- Có xác định rõ ai sở hữu và đóng mỗi Implementor không?
- Backend mới được prepare và kiểm tra capability trước commit không?
- Tham chiếu hiện hành chỉ thay trong vùng đồng bộ xác định không?
- Mỗi thao tác giữ quyền sử dụng backend đến khi kết thúc không?
- Backend cũ chỉ đóng sau khi mọi thao tác đang dùng nó đã kết thúc không?
- Prepare thất bại có giữ backend cũ và cleanup ứng viên không?
- Cleanup cũ thất bại có được phân biệt với commit thất bại không?
- Chính sách chuyển trạng thái giữa hai backend đã được công bố không?
- Các lần replace và close đồng thời có thứ tự rõ ràng không?
- Test dùng latch/barrier và timeout thay vì dựa vào sleep không?
- Có kiểm thử integration cho timeout, giao thức và tài nguyên thật không?

## Kết luận

Thay implementation trong Bridge ở môi trường đồng thời cần quản lý cả tham chiếu và vòng đời tài nguyên. Hãy chuẩn bị backend mới trước, dùng write lock để chờ thao tác cũ kết thúc và commit tham chiếu tại một điểm rõ ràng, rồi mới đóng backend cũ. Giữ backend hiện hành khi prepare thất bại; nếu cleanup cũ thất bại sau commit, báo riêng vì backend mới vẫn đang hoạt động. Kết hợp ownership rõ ràng, chính sách trạng thái, timeout và kiểm thử đồng thời có điều khiển sẽ giúp các luồng quan sát một implementation nhất quán trong suốt vòng đời của Abstraction.
