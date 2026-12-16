# Ensuring Consistency When Swapping Implementations Under Concurrency

In the **Bridge** pattern, the Abstraction holds a reference to the Implementor and delegates underlying operations through a contract. When an application allows replacing the implementation at runtime, the problem is no longer just assigning a new reference. Multiple threads may be using the old backend, the new backend must be initialized, old resources must be released, and in-flight operations must observe a consistent state.

A safe design must clearly define the **point at which the switch takes effect**, how in-flight operations are handled, lifecycle ownership of each backend, and behavior when preparation or resource cleanup fails. This lesson uses a device remote control to illustrate swapping implementations with a read/write lock, prepare–commit steps, error handling, and deterministic concurrency testing.

## 1. Why Swapping a Reference Is Not Enough

Suppose `RemoteControl` holds the field `Device device`. A naive method might look like this:

```java
private Device device;

public void connect(Device next) {
    device = next;
}
```

This snippet does not define what happens if one thread is calling `device.enable()` while another thread replaces `device`. One thread may read the old reference, while another assigns the new reference and closes the old backend, leaving the first call running against a just-closed backend.

A `volatile` field or `AtomicReference<Device>` publishes the new reference safely with respect to visibility, but by itself does not guarantee backend lifecycle safety. Reading the reference and using the resource are two separate actions: a thread may obtain the old reference right before another thread replaces it and closes the resource.

Before choosing a synchronization mechanism, define the requirements:

- Each in-flight operation must use one consistent backend for the entire operation.
- Never close the old backend while operations are still using it.
- The new backend must be initialized and validated before becoming the current backend.
- If preparing the new backend fails, the old backend continues operating.
- After the commit point, new operations must use the new backend.
- Failures when closing the old backend after commit must be reported separately, because the swap has already taken effect.

## 2. Defining When the Switch Takes Effect

A straightforward approach is using `ReentrantReadWriteLock` to protect the current reference:

- Every operation using the backend acquires the **read lock**, reads the current backend, and holds the lock for the duration of the operation.
- The swap operation prepares the candidate while normal operations continue running on the old backend.
- Once the candidate is ready, the swap operation acquires the **write lock**. This lock waits for all existing read locks to finish and blocks new operations from starting.
- Under the write lock, update the current reference to the candidate. This is the **commit point**.
- After releasing the write lock, new operations can use the new backend. The old backend no longer has users holding read locks, so it can be closed.

```mermaid
sequenceDiagram
    participant A as Operation Thread
    participant R as RemoteControl
    participant B as Old Backend
    participant S as Swap Thread
    participant N as New Backend
    A->>R: Acquire read lock
    R->>B: Execute operation
    S->>N: prepare()
    N-->>S: Ready
    S->>R: Request write lock
    Note over S,R: Wait for operations holding read lock to finish
    B-->>A: Complete operation
    A->>R: Release read lock
    R->>R: Set current = new backend
    Note over R: Commit point
    R-->>S: Release write lock
    S->>B: close() old backend
    A->>R: Next operation
    R->>N: Use new backend
```

This rule creates a clear boundary: operations started before commit complete on the old backend; operations started after commit use the new backend. It avoids the situation where an operation reads one backend at the beginning and accidentally invokes subsequent methods on a different backend.

## 3. Separating Prepare, Commit, and Resource Cleanup

Lifecycle-aware implementation swapping typically consists of three phases:

1. **Prepare:** initialize the candidate backend, open connections, validate configuration, and check capabilities. The current backend continues serving requests during this phase.
2. **Commit:** once the candidate is ready, wait for in-flight operations on the old backend to finish, then swap the current reference inside the synchronized region.
3. **Cleanup:** after commit, close the old backend and release its resources.

If `prepare()` fails, do not commit. The old backend remains current. The candidate backend must be closed or have its partially allocated resources released; any additional cleanup error should be attached to the original prepare failure.

If commit succeeds but `close()` on the old backend fails, the new backend remains current. Do not silently roll back to the old backend because it may already be partially closed or in an unknown state. Report separately that **the swap succeeded while cleanup failed** so the system can log, alert, or schedule resource cleanup.

| Phase | Failure | Current Backend | Action |
|---|---|---|---|
| Prepare candidate | Initialization or validation fails | Old backend | Close candidate, keep old backend. |
| Wait for commit | Thread using old backend has not finished | Old backend | Keep waiting or apply a timeout per policy. |
| Commit | Candidate lacks required capability | Old backend | Reject before swapping reference. |
| Cleanup after commit | Closing old backend fails | New backend | Keep new backend, report cleanup failure separately. |

## 4. Implementor Ownership and Lifecycle

When an Abstraction manages a resource-holding backend, specify who owns the object:

- If `RemoteControl` owns the backend, it is responsible for closing the current backend when closed and closing the old backend after a successful swap.
- If the backend is shared across multiple abstractions, a single remote must not arbitrarily close it. In that case, a separate owner or resource manager, or an explicit reference-counting/lease mechanism, is required.
- Do not allow Clients to keep calling a backend directly after transferring ownership to `RemoteControl`.
- Do not pass the same instance as a candidate to two owning remotes unless the contract supports sharing with a matching lifecycle mechanism.

The example below assumes each `RemoteControl` exclusively owns the `Device` it receives. `prepare()` is called before a new backend is committed. If prepare fails, the remote closes the candidate. When commit succeeds, the remote closes the previous backend. If you need to share backends, design ownership differently rather than mechanically applying this closing rule.

## 5. Java Example: Synchronized Backend Swapping and Lifecycle Management

The following example can be saved as `BridgeLifecycleExample.java`. It uses Java 8 or later. It illustrates read/write locking, serializing backend swaps, keeping the old backend when prepare fails, and reporting post-commit cleanup failures separately.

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
            // Base abstraction accepts any Device.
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

                // Reject incompatible candidate before taking ownership.
                validateCandidate(candidate);

                // Prepare outside write lock: old backend keeps serving requests.
                try {
                    candidate.prepare();
                } catch (RuntimeException failure) {
                    closeAfterFailure(candidate, failure);
                    throw failure;
                }

                Device previous;
                deviceLock.writeLock().lock();
                try {
                    // Write lock waits for all old operations to release read lock.
                    previous = requireCurrent();
                    current = candidate; // Commit point.
                } finally {
                    deviceLock.writeLock().unlock();
                }

                // No remaining operation can be using previous.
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

    // Simulated device that can block an operation or fail prepare/close.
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

Compile and run with Java 8 or later:

```bash
javac BridgeLifecycleExample.java
java BridgeLifecycleExample
```

The example illustrates the key rules:

- `withDevice()` holds the read lock throughout the operation, so the backend cannot be closed mid-call.
- `replace()` uses `replacementLock` to serialize backend swaps and `close()` operations.
- The candidate's capability is validated and `prepare()` runs before acquiring the write lock; normal requests keep being served by the old backend during preparation.
- The write lock waits for old operations to finish; assigning `current = candidate` is the commit point.
- The old backend is closed only after the write lock has blocked and drained operations using it.
- If cleaning up the old backend fails, `SwapResult` reports the failure while the new backend remains active.

This is an in-process synchronous example, not a complete solution for every backend. Systems needing cancellation, timeouts, retries, health checks, or crash recovery must extend the contract and operational policies accordingly.

## 6. Why Use Both a Read/Write Lock and a Replacement Lock?

The two locks protect two different kinds of invariants:

| Lock | What Does It Protect? | Who Uses It? |
|---|---|---|
| `deviceLock` | Prevents swapping or closing the backend while an operation is using it; publishes a clear commit point. | Each operation acquires the read lock; swapping or closing the backend acquires the write lock. |
| `replacementLock` | Prevents two `replace` calls or `replace`/`close` from overlapping and corrupting ownership. | Backend swap operations and closing the remote. |

With only a read/write lock, two replace threads could prepare candidates concurrently, then swap one after the other and require more complex cleanup ordering. `replacementLock` serializes lifecycle requests. In the example, it is held across prepare, commit, and cleanup. This simplifies ownership but means a hung prepare or close blocks the next swap/close. Timeouts must be set at the backend layer if resource operations might not terminate.

Do not hold the write lock while preparing the new backend. Prepare can be slow due to opening connections or authentication; holding the write lock from the start would block all normal operations throughout preparation even though the old backend is still ready.

## 7. Limitations of Read/Write Locks and Policy Alternatives

A read/write lock is a good choice when each operation has bounded duration and can wait for the old backend to finish before commit. However, it is not the only option.

**Locking for the entire operation:** simple and guarantees the backend is not closed while in use. The downside is that slow operations hold the read lock for a long time, making swaps wait.

**Leases or reference counting:** each operation acquires a lease to the backend; when swapping the reference, the old backend enters a retiring state and is closed only when its lease count drops to 0. This is useful when you do not want to hold a read lock around long operations, but requires exact lease acquisition and release, including on exceptions or cancellation.

**Atomic reference with a lifecycle manager:** atomic swap publishes the new reference, while a separate manager tracks the old backend and waits for active operation leases to finish before closing. Using `AtomicReference` alone without lifecycle management is insufficient.

**Creating a new abstraction instead of mutating the current one:** if business logic does not require preserving `RemoteControl`'s object identity, you can prepare the new backend, construct a new `RemoteControl`, and swap the reference at the application level. This reduces mutable state inside Bridge, though Clients or containers need a consistent reference-update point.

Choose the simplest approach that satisfies latency, throughput, and lifecycle requirements. Do not introduce a lease manager or complex state machine if operations are short and a read/write lock meets the need.

## 8. Is Device State Transferred to the New Backend?

Replacing an implementation does not automatically mean transferring state. If the old TV was powered on at volume 40, the new backend may initialize powered off at a default volume. Define the policy before implementing:

- **No state transfer:** the new backend starts in its own state; the Client is notified or the UI re-reads the new state after commit.
- **Transfer desired configuration:** before commit, read a snapshot of logical settings such as desired volume or operating mode, and apply them to the new backend during prepare.
- **Transfer confirmed state:** do this only if the old backend can provide a reliable snapshot and the new backend can restore an equivalent state.
- **Bounded transfer:** migrate only fields with identical semantics. Do not copy one vendor's internal data directly to another backend.

If state cannot be transferred completely, document post-swap behavior. For example, the remote keeps the desired volume setting while the new device's power state is re-read from hardware. Do not assume two backends share the same representation or recovery capabilities.

## 9. Error Handling and Post-Phase Consistency

Define the observable state of the remote for each outcome:

| Scenario | Current Backend After Operation | Candidate/Old State | What Client Needs to Know |
|---|---|---|---|
| Incompatible candidate | Old | Candidate not prepared | Request rejected; connection unchanged. |
| Candidate prepare failed | Old | Candidate cleaned up best-effort | Swap did not happen; prepare error reported. |
| Waiting for write lock | Old | Candidate ready | Switch is waiting for old operations to finish. |
| Commit succeeded, old cleanup succeeded | New | Old closed | Switch complete. |
| Commit succeeded, old cleanup failed | New | Old may have leftover resources | Switch took effect; cleanup needs handling. |
| Remote closed | None | Current backend closed | Subsequent operations are rejected. |

A critical failure mode is **not knowing whether commit happened**. The API should avoid throwing a generic exception that leaves the Client uncertain which backend is active. `SwapResult` in the example separates `changed` and `cleanupFailure`, because a post-commit cleanup failure does not mean the backend swap failed.

## 10. Deterministic Concurrency Testing

Concurrency tests should not rely solely on `Thread.sleep()` and hope two threads interleave in the right order. Use `CountDownLatch`, `CyclicBarrier`, or other synchronization primitives to control exact pause points.

The `testSwitchWaitsForInFlightOperation()` example uses three latches:

1. `entered` signals that the operation on the old backend has started and holds the read lock.
2. `candidatePrepared` signals that the new backend has finished prepare.
3. `release` allows the old operation to proceed and finish.

While the old operation is blocked, the test starts `replace` and asserts `replace` has not completed yet. After releasing `release`, the old operation finishes, `replace` commits, the old backend is closed, and the next call goes to the new backend.

Concurrency tests should use timeouts to avoid hanging indefinitely. On timeout, release latches in `finally` and shut down executors so tests do not leave background threads behind.

## 11. Lifecycle Test Matrix

| Scenario | What to Assert |
|---|---|
| Initial backend initialization succeeds | Remote is published only after the backend is ready. |
| Initial backend initialization fails | Candidate is cleaned up; constructor does not produce a half-initialized remote. |
| Candidate has wrong capability | Rejected before prepare; current backend unchanged. |
| Candidate prepare fails | Old backend keeps receiving commands; candidate is cleaned up best-effort. |
| An operation is running during replace | Replace waits for operation to finish; backend in use is not closed. |
| Replace succeeds | Post-commit calls use new backend; old backend closes after drain. |
| Old backend cleanup fails | New backend stays current; cleanup error is reported separately. |
| Two concurrent replace requests | Serialized according to the defined policy. |
| Close concurrent with replace | Ordering is serialized; no backend is closed while in use. |
| Operation after remote closes | Rejected with a clear state error. |
| Repeated backend swaps | No resource leaks and no remaining operations on retiring backends. |

Beyond unit tests, integration tests against real backends or protocol simulators are needed to verify timeouts, connection drops, state confirmation, and resource closing. Unit tests with fakes only prove coordination and synchronization logic within the scope of the fake.

## 12. Locking Pitfalls

**Holding the read lock too long:** an I/O operation without a timeout can make `replace` wait forever. Set timeouts at the transport layer, cancellation, or an explicit drain policy.

**Calling `replace` from inside an operation holding the read lock:** attempting to upgrade a read lock to a write lock can deadlock. Do not call `replace()` synchronously inside a callback executed by `withDevice()`.

**Invoking external callbacks while holding locks:** a callback may call back into the remote or wait on another thread needing the write lock. Keep locked regions small, enclosing only the backend operation being protected; design APIs to avoid arbitrary callbacks.

**Closing the backend inside the write lock:** `close()` can be slow and block all threads. Once the write lock has drained readers and committed, you can close the old backend outside `deviceLock` while still holding `replacementLock` to serialize lifecycle transitions.

**Allowing shared backends while still closing directly:** one remote can close a resource another remote is using. A shared ownership rule or resource manager is required.

**Ignoring cleanup errors:** errors closing sockets or drivers can leak resources. Report the error, mark the backend as retiring, and have a dedicated retry or cleanup process.

## 13. Review Checklist

- Is it clearly defined who owns and closes each Implementor?
- Is the new backend prepared and validated for capabilities before commit?
- Is the current reference changed only inside a defined synchronized region?
- Does each operation retain backend usage rights until completion?
- Is the old backend closed only after all operations using it have finished?
- Does a prepare failure preserve the old backend and clean up the candidate?
- Is an old cleanup failure distinguished from a commit failure?
- Is the state-transfer policy between the two backends documented?
- Do concurrent `replace` and `close` calls have clear ordering?
- Do tests use latches/barriers and timeouts rather than relying on `sleep`?
- Are there integration tests for timeouts, protocols, and real resources?

## Conclusion

Swapping implementations in Bridge under concurrency requires managing both references and resource lifecycles. Prepare the new backend first, use the write lock to wait for old operations to finish and commit the reference at one clear point, and only then close the old backend. Keep the current backend when prepare fails; if old cleanup fails after commit, report it separately because the new backend is already active. Combining clear ownership, state policies, timeouts, and controlled concurrency testing ensures threads observe a consistent implementation throughout the Abstraction's lifecycle.
