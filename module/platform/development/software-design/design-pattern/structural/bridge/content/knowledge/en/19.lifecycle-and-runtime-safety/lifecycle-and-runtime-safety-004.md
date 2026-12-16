# Placing Retries and Timeouts at the Right Responsibility and Evaluating Operation Idempotency

In the **Bridge** design pattern, the abstraction provides a high-level API for clients, while the implementor executes operations through a specific technology or device. This separation becomes especially important when the implementor makes network calls, controls hardware devices, writes data, or depends on external services: those operations can be **slow, time out, or return transient errors**.

When failures occur, we often think of two mechanisms: **timeouts** to limit waiting time and **retries** to try again. However, placing them in the wrong layer can cause a request to be repeated multiple times, lose control over total elapsed time, or produce unintended side effects. An operation like setting power to ON is fundamentally different from toggling power; setting volume to 30 is different from increasing volume by 5.

This lesson explains how to allocate retry and timeout responsibilities between the abstraction and implementor in Bridge, how to use a shared time budget, and how to verify **idempotency** (safe repeatability) before allowing retries.

## 1. The Two Bridge Dimensions and Fault Boundaries

Consider a device control system:

- **Remote** is the abstraction: clients request turning the device on, reading status, or turning the volume up.
- **BasicRemote** and **AdvancedRemote** are refined abstractions: adding business-level control styles.
- **Device** is the implementor contract: reading state, setting power, and setting a target volume level.
- **NetworkDevice** is the concrete implementor: translating operations into network or SDK calls.
- **DeviceTransport** is the communication layer inside NetworkDevice: sending individual requests and applying timeouts to each actual call.

~~~mermaid
classDiagram
    class Remote {
        <<Abstraction>>
        #Device device
        +powerOn(operationId, budget)
        +volumeUp(budget)
    }
    class BasicRemote
    class AdvancedRemote
    class Device {
        <<Implementor>>
        +readState(budget) DeviceState
        +setPower(on, operationId, budget)
        +setVolume(level, operationId, budget)
    }
    class NetworkDevice {
        -DeviceTransport transport
        -retryTransient(...)
    }
    class DeviceTransport {
        <<Transport>>
        +read(timeout)
        +writePower(on, key, timeout)
        +writeVolume(level, key, timeout)
    }

    Remote <|-- BasicRemote
    Remote <|-- AdvancedRemote
    Device <|.. NetworkDevice
    Remote --> Device : Bridge composition
    NetworkDevice --> DeviceTransport : delegates I/O
~~~

Bridge keeps Remote independent of network protocols or device manufacturers. NetworkDevice can switch to another transport without changing Remote, as long as the Device contract and error semantics are preserved.

## 2. Timeouts Have Multiple Levels

**Timeout** is not a single number. When a request traverses multiple layers, we must distinguish:

| Deadline Type | Who Usually Decides | Meaning |
|---|---|---|
| **End-to-end operation deadline** | Request handler or coordinating abstraction | Total time allowed for a single business request |
| **Per-I/O-attempt timeout** | Concrete implementor or transport | Maximum wait time for a single connect/read/write attempt |
| **Backoff delay between attempts** | Layer assigned retry authority | Wait interval before retrying to avoid adding load |
| **Caller-supplied deadline** | Client or upper orchestration layer | Outermost limit that must be respected and propagated downward |

For example, the client gives the turn-TV-on operation a **700 ms** budget. NetworkDevice may cap each network attempt at **180 ms** and retry up to 3 times with backoff. Even if retries remain, it must still stop once the 700 ms budget expires.

If every layer independently applies a 700 ms timeout and retries on its own, total time can exceed the original requirement. The right way is to track a **deadline or remaining budget**, pass it down to nested calls, and cap each attempt's timeout at no more than the remaining budget.

A timeout only indicates that **the caller did not confirm the outcome in time**. It does not prove that the command was not executed. The device may have powered on while the acknowledgment was lost over the network.

## 3. Retrying Is a Semantic Decision, Not Just Exception-Based

Before retrying, answer three questions:

1. **Is the error likely transient?** Examples include brief connection drops, HTTP 503, or rate limits with retry guidance. Invalid inputs, missing permissions, and contract violations usually cannot be fixed by retrying.
2. **Is repeating the operation safe?** Especially when a response is lost after the server has already processed the request.
3. **Is there enough time budget and attempts remaining?** Retrying past the deadline no longer provides value to the current request.

A common decision table:

| Operation | Safe to Blindly Retry? | Reason |
|---|---|---|
| Read device state | Usually yes, if reads have no side effects | Multiple reads do not issue another state-mutating command |
| Set power to ON | Conditionally | Resending a target state may be safe; must inspect side effects and device acknowledgment behavior |
| Set volume to 30 | Conditionally | Repeating the same target value usually preserves the same final state |
| Toggle power | No | Sending twice may turn it on then off |
| Increase volume by 5 | No | Two executions can increase volume by a total of 10 |
| Charge payment or create order | No, unless proper idempotency mechanisms exist | Timeout after commit can lead to duplicate processing |

**Idempotent** means repeating the same operation with the same data produces no additional meaningful change compared to executing it once. This is a property of **actual behavior**, not just the method name. For example, `setPower(true)` might not be idempotent if every call also creates a new session, emits a notification, or records a billable transaction.

For operations with side effects, an **idempotency key** is a unique identifier for a logical request. The server or device must record this key to recognize resends of the same request, avoid re-executing side effects, and return a consistent result. Merely adding a key parameter to a Java signature is **not enough**; the receiving side must actually support storing and matching keys.

## 4. Placing Responsibilities at the Right Layer

Each layer has its own responsibility:

| Layer | Should Be Responsible For | Should Not Do on Its Own |
|---|---|---|
| Client or request handler | Deciding the outer deadline, generating/preserving the idempotency key across retries of the same request | Retrying every operation regardless of side effects |
| **Remote (abstraction)** | Expressing business intent, coordinating steps, splitting the shared budget | Catching network errors and blindly retrying the entire business sequence |
| **Device (implementor contract)** | Defining operation semantics, errors, budget, and key parameters | Leaking SDK-specific exceptions or data types |
| **NetworkDevice (concrete implementor)** | Classifying retryable errors, applying attempt limits and backoff at the I/O boundary | Retrying indefinitely or generating a new key on every attempt |
| **DeviceTransport** | Performing a single actual call and enforcing per-attempt timeout | Adding its own retries when NetworkDevice already owns retries |

This is an appropriate split of responsibilities for this example, not a rigid rule that every Bridge must retry inside the implementor. In another system, a dedicated orchestration layer may own the retry policy. What matters is that **each operation has one clear retry owner** and other layers know that policy.

If the request handler retries 3 times, Remote retries 3 times, and the SDK also retries 3 times, a single request can trigger up to **27 actual calls** in the worst case. Therefore, avoid stacked retry configurations without accounting for total attempts.

## 5. The Danger of Timeout After Execution

Consider the power-on operation:

~~~mermaid
sequenceDiagram
    participant Client
    participant Remote
    participant Device as NetworkDevice
    participant Server as Device Server
    Client->>Remote: powerOn(key=K, budget)
    Remote->>Device: setPower(ON, K, remaining)
    Device->>Server: setPower(ON, K)
    Server->>Server: Record K and power on
    Server--xDevice: Response lost
    Note over Device: Timeout, outcome unknown
    Device->>Server: setPower(ON, K) retry attempt
    Server->>Server: K already processed, skip re-execution
    Server-->>Device: Prior success
    Device-->>Remote: Success
    Remote-->>Client: Success
~~~

Here, retrying is safe because the **same key K** is used on both attempts and the receiver deduplicates requests. If NetworkDevice generated a new key on each attempt, the receiver could treat them as two independent operations.

Without idempotency support from the receiving device or service, a timeout after sending a command can produce an **unknown outcome**. Depending on the operation type, you may re-read state, reconcile by transaction ID, or return an indeterminate status to the business layer. Do not turn every timeout into an immediate retry.

Re-reading state also has limits: data may arrive late, be cached, or another user may have changed the device state. You must choose a confirmation mechanism suited to each backend.

## 6. Java Example: Per-Attempt Timeouts and Bounded Retries

The example below uses Java 11 or later. **BasicRemote** is the refined abstraction. **Device** is the implementor contract. **NetworkDevice** retries errors classified as transient, preserves the idempotency key, and always passes remaining time down to the transport. **FakeTransport** only simulates the device receiving the command while the first acknowledgment is lost; it performs no real network I/O.

~~~java
import java.time.Duration;
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

public final class BridgeRetryTimeoutDemo {
    static final class DeviceState {
        final boolean poweredOn;
        final int volume;

        DeviceState(boolean poweredOn, int volume) {
            this.poweredOn = poweredOn;
            this.volume = volume;
        }
    }

    // Implementor contract: budget is the remaining time for the operation.
    interface Device {
        DeviceState readState(Duration budget);
        void setPower(boolean on, String operationId, Duration budget);
        void setVolume(int target, String operationId, Duration budget);
    }

    // Abstraction: expresses user-meaningful operations.
    abstract static class Remote {
        protected final Device device;

        Remote(Device device) {
            this.device = Objects.requireNonNull(device, "device");
        }

        // Caller provides the key and can preserve it across upper-layer retries.
        public final void powerOn(String operationId, Duration budget) {
            device.setPower(true, operationId, budget);
        }

        // read-modify-write: do not blindly retry the whole volumeUp operation.
        public final void volumeUp(Duration budget) {
            long started = System.nanoTime();
            DeviceState state = device.readState(remaining(started, budget));
            int target = Math.min(100, state.volume + 5);

            // Key protects only resending the setVolume command during this call.
            String key = UUID.randomUUID().toString();
            device.setVolume(target, key, remaining(started, budget));
        }
    }

    static final class BasicRemote extends Remote {
        BasicRemote(Device device) {
            super(device);
        }
    }

    // Transient error: only this error category is allowed into the retry policy.
    static final class TransientTransportException extends RuntimeException {
        TransientTransportException(String message) {
            super(message);
        }
    }

    static final class DeadlineExceededException extends RuntimeException {
        DeadlineExceededException(String message) {
            super(message);
        }
    }

    static Duration remaining(long started, Duration budget) {
        Objects.requireNonNull(budget, "budget");
        if (budget.isZero() || budget.isNegative()) {
            throw new IllegalArgumentException("budget must be positive");
        }
        long left = budget.toNanos() - (System.nanoTime() - started);
        if (left <= 0) {
            throw new DeadlineExceededException("Operation deadline reached");
        }
        return Duration.ofNanos(left);
    }

    // Each transport method sends only once, with its own attempt timeout.
    interface DeviceTransport {
        DeviceState read(Duration attemptTimeout);
        void writePower(
                boolean on, String key, Duration attemptTimeout);
        void writeVolume(
                int target, String key, Duration attemptTimeout);
    }

    // Concrete Implementor: the single place coordinating I/O retries.
    static final class NetworkDevice implements Device {
        private static final int MAX_ATTEMPTS = 3;
        private static final Duration PER_ATTEMPT = Duration.ofMillis(180);
        private final DeviceTransport transport;

        NetworkDevice(DeviceTransport transport) {
            this.transport = Objects.requireNonNull(transport, "transport");
        }

        @Override
        public DeviceState readState(Duration budget) {
            // Assumes read() has no side effects.
            return retryTransient(budget, timeout -> transport.read(timeout));
        }

        @Override
        public void setPower(
                boolean on, String operationId, Duration budget) {
            requireKey(operationId);
            retryTransient(budget, timeout -> {
                transport.writePower(on, operationId, timeout);
                return null;
            });
        }

        @Override
        public void setVolume(
                int target, String operationId, Duration budget) {
            if (target < 0 || target > 100) {
                throw new IllegalArgumentException("volume must be 0..100");
            }
            requireKey(operationId);
            retryTransient(budget, timeout -> {
                transport.writeVolume(target, operationId, timeout);
                return null;
            });
        }

        private void requireKey(String key) {
            if (key == null || key.isBlank()) {
                throw new IllegalArgumentException("operationId is required");
            }
        }

        @FunctionalInterface
        interface Attempt<T> {
            T run(Duration timeout);
        }

        private <T> T retryTransient(Duration budget, Attempt<T> work) {
            long started = System.nanoTime();

            for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
                Duration left = remaining(started, budget);
                Duration perAttempt =
                        left.compareTo(PER_ATTEMPT) < 0 ? left : PER_ATTEMPT;
                try {
                    return work.run(perAttempt);
                } catch (TransientTransportException failure) {
                    if (attempt == MAX_ATTEMPTS) {
                        throw failure;
                    }

                    long backoffMillis = 50L * (1L << (attempt - 1));
                    Duration afterFailure = remaining(started, budget);
                    if (afterFailure.toNanos()
                            <= Duration.ofMillis(backoffMillis).toNanos()) {
                        throw new DeadlineExceededException(
                                "No time left for another attempt");
                    }

                    try {
                        Thread.sleep(backoffMillis);
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                        throw new IllegalStateException(
                                "Retry interrupted", interrupted);
                    }
                }
            }
            throw new AssertionError("Unreachable");
        }
    }

    // Simulates a receiver that stores keys to avoid repeating side effects.
    // Sequential only in this example; does not simulate thread safety or real timeouts.
    static final class FakeTransport implements DeviceTransport {
        private final Set<String> processedKeys = new HashSet<>();
        private boolean poweredOn;
        private int volume = 20;
        private boolean dropFirstPowerAcknowledgement = true;

        @Override
        public DeviceState read(Duration attemptTimeout) {
            return new DeviceState(poweredOn, volume);
        }

        @Override
        public void writePower(
                boolean on, String key, Duration attemptTimeout) {
            if (processedKeys.add(key)) {
                poweredOn = on;
            }

            // Command applied, but first response was lost.
            if (dropFirstPowerAcknowledgement) {
                dropFirstPowerAcknowledgement = false;
                throw new TransientTransportException("ACK lost");
            }
        }

        @Override
        public void writeVolume(
                int target, String key, Duration attemptTimeout) {
            if (processedKeys.add(key)) {
                volume = target;
            }
        }
    }

    public static void main(String[] args) {
        FakeTransport transport = new FakeTransport();
        Remote remote = new BasicRemote(new NetworkDevice(transport));

        // Key represents one logical power-on request.
        String requestId = UUID.randomUUID().toString();
        remote.powerOn(requestId, Duration.ofMillis(700));
        remote.volumeUp(Duration.ofMillis(700));

        DeviceState result = transport.read(Duration.ofMillis(100));
        System.out.println(
                "Power=" + result.poweredOn + ", volume=" + result.volume);
        // Power=true, volume=25
    }
}
~~~

### What the Example Guarantees and What It Does Not

- **Bridge:** Remote knows only the Device contract; NetworkDevice hides the command transport protocol.
- **Bounded retries:** at most three attempts per Device call, only for TransientTransportException. Argument errors are not retried.
- **Budgeted timeouts:** each transport call receives a timeout not exceeding 180 ms and not exceeding the remaining budget. A real transport must actually enforce the passed timeout.
- **Stable key:** when setPower is retried, the same operationId is used; FakeTransport detects the duplicate send.
- **Command executed with lost ACK:** the first attempt powers on, then raises a simulated error; the resend uses the same key so it does not power on again.
- **volumeUp is not business-idempotent:** only the setVolume command with the computed target value can be resent inside the internal retry loop; calling the whole volumeUp again will read the new state and increase by 5 again.

The example has no real network, no jitter, and no multi-threading in FakeTransport. In a real system, the transport must enforce timeouts, the receiver must store idempotency keys long enough, and concurrency must be designed for the actual device or service.

## 7. Be Careful with Read-Modify-Write Operations

**volumeUp()** has two steps: reading the current level, then setting the new level. This is a **read-modify-write** operation. Even if each setVolume command with a specific target value can be safely resent, the overall sequence is not automatically idempotent.

Suppose the initial volume is 20:

1. The first call to volumeUp reads 20 and sets it to 25.
2. The response to the client is lost after the command completes.
3. The client calls volumeUp again, reads 25, and sets it to 30.

The result is that volume increases by 10 even though the user intended to increase by 5 once.

In addition, two remotes calling volumeUp concurrently may both read 20 and both set 25, causing one increment to be lost. Retries do not solve this concurrency conflict. If you need an **exactly-once increment** guarantee, you can:

- Push the increment operation into the receiving device/service and use an idempotency key for the increment command itself.
- Use a compare-and-set operation based on state version, then resolve conflicts by business rules.
- Route volume changes for a single device through a sequential queue.

Each option has its own trade-offs. Choose based on accuracy requirements, latency, and backend support.

## 8. Timeout and Cancellation Do Not Mean Rollback

When a deadline expires, the calling software may stop waiting, return an error, or send a cancellation signal. However, those actions do not guarantee that the device or server has undone the previous command.

For example, a payment capture request may already have been recorded before the client times out. Closing the connection does not automatically cancel the transaction. Similarly, a power-on command may already have been applied even though Remote receives a timeout.

Therefore, the Device contract should clearly describe failure observability possibilities:

| Status | Meaning | Handling |
|---|---|---|
| Confirmed success | Receiver returned a valid result | Continue workflow |
| Confirmed failure before sending | No side effects were created | May fix inputs or retry per policy |
| Timeout after sending | Unclear whether receiver executed it | Reconcile, query by key, or handle indeterminate outcome |
| Confirmed business error | Invalid data, missing permission, conflict | Do not blindly retry |
| Client-side canceled | Client stopped waiting for the result | Still need to check receiver state if side effects exist |

In a real API, you can define error categories such as **TransientFailure**, **DeadlineExceeded**, **PermanentFailure**, and **UnknownOutcome**. The concrete implementor translates SDK-specific errors into these contract-published concepts so the abstraction can handle them consistently.

## 9. Backoff, Jitter, and Retry Limit Rules

Retries should not happen back-to-back at maximum speed. If many clients receive errors simultaneously, immediate retries can add load to a struggling system.

A common policy is:

- Cap the number of attempts, e.g., at most 3 attempts including the first.
- Use **exponential backoff**: delays such as 50 ms, 100 ms, 200 ms.
- Add **jitter** (bounded random offset) so clients do not retry simultaneously at the exact same instant.
- Honor **Retry-After** if supported by the protocol and that timestamp still falls within the deadline.
- Stop when the time budget expires, the request is canceled, or a non-retryable error occurs.
- Combine with a circuit breaker or concurrency limit if there is a risk of overloading the backend.

**There is no fixed set of values that fits every system.** Timeouts and backoff must be based on real latency, error tolerance, operation cost, and response-time targets. In particular, if a request has been canceled, do not keep retrying merely because configured attempts remain.

In Java, `Thread.sleep` as in the example is suitable only for illustration or synchronous code with a controlled number of threads. For asynchronous HTTP clients or event loops, use non-blocking schedulers and appropriate cancellation mechanisms.

## 10. Replacing a ConcreteImplementor While Preserving Operational Semantics

Bridge allows replacing NetworkDevice with UsbDevice, BluetoothDevice, or a simulated backend, but **every implementor must uphold the same contract**:

- readState returns a state with the same meaning.
- setPower(true) means setting the desired state to ON.
- setVolume(target) sets an absolute level, not a relative increment.
- Timeouts and errors are translated into types understood by upper layers.
- When receiving the same operationId, published safe-repeat semantics must be honored; if a backend does not support it, the contract must state the limitation clearly and the coordination layer must use a different strategy.

Do not assume that BluetoothDevice can retry identically to NetworkDevice. A local transport may fail differently, have different command rate limits, or lack deduplication support. Concrete implementors can use different internal policies, but must not alter the business semantics expected by Remote.

If a backend cannot fulfill a required capability, split the capability or adjust the contract. Do not silently throw `UnsupportedOperationException` for an operation that `Device` promised to perform.

## 11. Common Design Mistakes

- **Retrying a toggle operation.** Two calls can cancel each other out. Prefer commands that set a target state with a stable key.
- **Generating a new key for each attempt.** Each retry is treated as a new request by the receiver, defeating idempotency.
- **Using a key the receiver does not store.** The parameter is just data if the server does not enforce deduplication.
- **Multiple layers retrying simultaneously.** I/O attempts grow exponentially and can exceed the deadline.
- **Resetting timeouts on retry.** Each attempt gets the entire original budget, making end-to-end latency too long.
- **Retrying bad data or permission errors.** Non-transient errors do not disappear simply by trying again.
- **Assuming timeout means certain failure.** The command may have succeeded and only the response was lost.
- **Assuming read-then-set is atomic.** Two remotes can overwrite each other's state.
- **Updating the Device interface for SDK exceptions.** Couples the abstraction to technology; normalize errors at the implementor.
- **Not tracking elapsed time and attempt counts.** Cannot tell whether retries improve success rates or add load.

## 12. Suggestions for Refactoring an Existing Bridge

Suppose Remote currently catches all exceptions and retries `Device.togglePower()` three times. You can refactor in this sequence:

1. Document the **business semantics** of each method: read, set target state, relative increment, or create new entity.
2. Mark non-idempotent methods; replace toggle with `setPower(target)` if the backend supports it.
3. Identify who owns the overall deadline and pass the remaining budget down to the implementor.
4. Designate **one layer** responsible for retrying each I/O call; disable hidden retries in other layers or account for them in the overall policy.
5. Normalize transient errors, permanent errors, timeouts, and unknown outcomes in the implementor contract.
6. Ensure the idempotency key is created at the boundary of the **logical request** and preserved across resends of that same request.
7. Add backoff, jitter, attempt limits, and cancellation handling.
8. Test lost-ACK-after-execution scenarios, two concurrent calls, deadline expiration, and backend replacement.

If an operation has side effects that cannot be deduplicated, prefer reconciliation or returning an indeterminate status to the business layer rather than retrying blindly.

## 13. Self-Check

**Scenario A:** Remote calls `togglePower()`. NetworkDevice times out right after the device has toggled power. Should the same toggle command be retried?

**Hint:** Do not blindly retry. Toggle is not idempotent. You need a target-state command, a state check/reconciliation mechanism, or idempotency genuinely supported by the backend.

**Scenario B:** Each attempt has a 250 ms timeout, and the total operation deadline is 500 ms. After the first attempt takes 250 ms and backoff takes 100 ms, can the second attempt use a 250 ms timeout?

**Hint:** No. Only about 150 ms remains before the deadline (ignoring overhead), so the second attempt must use a timeout no larger than the remaining time.

**Scenario C:** An API call is retried twice in the request handler, three times in Remote, and three times in the SDK. How many SDK calls can occur?

**Hint:** If the levels count total attempts respectively, up to 2 × 3 × 3 = 18 attempts can happen. You need a single retry owner and an overall budget.

**Scenario D:** The `setVolume(40)` command carries the same idempotency key on two sends, but the server does not store the key and also emits a billing event each time. Is the command idempotent?

**Hint:** No. The final volume state may be identical, but the billing side effect is duplicated. You must evaluate the entire behavior, not just the final value.

**Scenario E:** A user presses volume-up once, the operation completes, but the response is lost. The client automatically retries the entire `volumeUp()` call. What can happen?

**Hint:** The volume may increase a second time. A key used for the internal `setVolume` command during the first call does not protect the entire read-modify-write operation. Deduplication at the increment-operation level or an appropriate synchronization strategy is required.

When placing retries and timeouts in Bridge, start from **operation semantics and responsibility boundaries**. The abstraction coordinates business requests and time budgets; the implementor hides backend-specific errors and may perform I/O retries under a unified policy; the transport enforces per-attempt timeouts. Retries are safe only when errors are recoverable and timing and repeat behavior are guaranteed by the actual contract.
