# Testing Failures, Incompatible Combinations, and Implementation Switching

In the **Bridge** pattern, the Abstraction does not work directly with concrete implementation classes; instead, it delegates through the Implementor contract. This structure allows control types and devices to vary independently. However, the fact that classes compile does not guarantee that every combination is valid, every backend failure is handled cleanly, or switching implementations at runtime is always safe.

This lesson focuses on three testing groups: **execution failures**, **incompatible abstraction–implementation combinations**, and **switching the Implementor on a live Abstraction**. Java examples use a remote controlling a TV and a projector to show clearly where each failure occurs and which invariants must hold after an error.

## 1. Identify the Boundaries and Behaviors to Protect

In Bridge, the Client calls the Abstraction; the Abstraction coordinates high-level behavior; the Implementor executes primitive operations. Tests must therefore cover both sides as well as the connection point between them.

| Test Target | Question to Answer | Passing Criteria |
|---|---|---|
| Implementor contract | Do all backends share the same semantics? | Power commands, state, and error conventions are consistent. |
| Abstraction | Does it delegate properly through the interface? | Calls the right operations without inspecting concrete class names. |
| Two-sided pairing | Does the chosen backend have sufficient capabilities? | Valid pairings run; invalid pairings are rejected explicitly. |
| Implementation switch | Can the device be swapped without leaving the remote in a bad state? | After a successful switch, subsequent calls reach the new device. |
| Failed switch | Is the old reference preserved? | The old device still receives commands when the switch is rejected. |
| Backend failure | If a command cannot run, what signal does the Client get? | No fake success; errors propagate or translate into meaningful failure results. |

A crucial distinction is **type validity** versus **behavioral validity**. A class may implement an interface while still violating its contract—for instance, `enable()` failing to update state as promised. Conversely, a device might support only power on/off and lack volume control altogether; the design must catch that before an advanced remote invokes volume features.

## 2. Test the Implementor Contract Before Testing Combinations

Suppose the basic contract requires only power on/off:

```java
interface PowerDevice {
    boolean isEnabled();
    void enable();
    void disable();
}
```

Devices supporting volume use a specialized capability:

```java
interface VolumeDevice extends PowerDevice {
    int volume();
    void setVolume(int percent);
}
```

In this example, we specify:

- A newly created device starts powered off.
- After `enable()` succeeds, `isEnabled()` returns `true`; after `disable()` succeeds, it returns `false`.
- For `VolumeDevice`, volume is represented as an integer from 0 to 100. Out-of-range values are rejected with `IllegalArgumentException` and leave the existing volume unchanged.
- Backend communication errors must be reported clearly; a failed call must never silently look like success.

The contract test suite can be re-run against the TV, the projector, and any new device. It catches backends that violate semantics **before** testing remote–device combinations.

> The conventions above are an illustrative contract for this lesson. Real devices may toggle power asynchronously or wait for hardware acknowledgments. In those cases, the interface and tests should express desired state, confirmed state, and timeouts explicitly rather than assuming every operation completes instantaneously.

## 3. Identifying Incompatible Combinations

Consider two remote types and two device types:

- `BasicRemote` needs only `PowerDevice`.
- `AdvancedRemote` needs `VolumeDevice` to perform `mute()`.
- `Television` supports power and volume.
- `Projector` in this example supports only power.

The compatibility matrix is:

| Combination | Expected Result | Reason |
|---|---|---|
| `BasicRemote` + `Television` | Valid | TV satisfies `PowerDevice`. |
| `BasicRemote` + `Projector` | Valid | Projector satisfies `PowerDevice`. |
| `AdvancedRemote` + `Television` | Valid | TV satisfies `VolumeDevice`. |
| `AdvancedRemote` + `Projector` | Invalid | Projector lacks the volume capability. |

There are two points where invalid combinations are caught:

1. **At compile time:** the constructor `AdvancedRemote(VolumeDevice)` cannot accept a `Projector` if `Projector` only implements `PowerDevice`. Java catches the type mismatch before runtime.
2. **At runtime:** if the application reads dynamic configuration and `connect(PowerDevice)` allows swapping devices, capabilities must be checked before assigning the new reference. If incompatible, throw an error and preserve the previous device.

Avoid scattering `instanceof Television` or `instanceof Projector` branches across every business method. Capability contracts suffice to express requirements; capability checks can be centralized at the **connection boundary**, where objects are selected or swapped.

## 4. Safety Rules When Switching Implementations

A remote can hold a `PowerDevice` field and expose `connect(...)` to swap devices. To keep testing clear, define explicit rules:

1. Never allow connecting to `null`.
2. Check compatibility **before** overwriting the active reference.
3. If validation fails, the reference to the previous device must remain intact.
4. If the switch succeeds, subsequent calls route to the new device.
5. Switching connections does not automatically turn on, turn off, or alter the state of the old or new device unless the API explicitly documents that policy.

```mermaid
flowchart TD
    A[Client calls connect with candidate] --> B{Candidate is null?}
    B -->|Yes| C[Reject, keep old device]
    B -->|No| D{Satisfies capability?}
    D -->|No| C
    D -->|Yes| E[Assign new Implementor reference]
    E --> F[Subsequent calls go to new device]
```

Updating the reference as the last step makes device switching atomic **with respect to validation and field assignment** in a single-threaded example. That does not mean a complex hardware connection automatically supports full rollback. With real resources, you must also test initialization, resource closing, timeouts, and cross-thread synchronization requirements.

## 5. Complete Java Example: Testing Contracts, Failures, and Device Switching

Save the snippet below as `BridgeTestingExample.java`. All classes and checks live in one file so they are easy to follow. The program has no JUnit dependency; each check throws `AssertionError` if the result differs from expectations.

```java
import java.util.Objects;
import java.util.function.Supplier;

public final class BridgeTestingExample {
    // Implementor contract and specialized capability.
    interface PowerDevice {
        boolean isEnabled();
        void enable();
        void disable();
    }

    interface VolumeDevice extends PowerDevice {
        int volume();
        void setVolume(int percent);
    }

    // Concrete Implementor with power and volume.
    static final class Television implements VolumeDevice {
        private boolean enabled;
        private int volume = 20;

        public boolean isEnabled() {
            return enabled;
        }

        public void enable() {
            enabled = true;
        }

        public void disable() {
            enabled = false;
        }

        public int volume() {
            return volume;
        }

        public void setVolume(int percent) {
            if (percent < 0 || percent > 100) {
                throw new IllegalArgumentException("Volume must be 0..100");
            }
            volume = percent;
        }
    }

    // Concrete Implementor with power only.
    static final class Projector implements PowerDevice {
        private boolean enabled;

        public boolean isEnabled() {
            return enabled;
        }

        public void enable() {
            enabled = true;
        }

        public void disable() {
            enabled = false;
        }
    }

    static final class DeviceCommunicationException
            extends RuntimeException {
        DeviceCommunicationException(String message) {
            super(message);
        }
    }

    // Simulated backend for unreachable-device scenario.
    static final class UnavailableDevice implements PowerDevice {
        public boolean isEnabled() {
            return false;
        }

        public void enable() {
            throw new DeviceCommunicationException("Backend unreachable");
        }

        public void disable() {
            throw new DeviceCommunicationException("Backend unreachable");
        }
    }

    // Bridge Abstraction.
    static abstract class RemoteControl {
        private PowerDevice device;

        protected RemoteControl(PowerDevice initial) {
            device = Objects.requireNonNull(initial, "initial");
        }

        // Validate first, swap reference afterward.
        public final void connect(PowerDevice next) {
            Objects.requireNonNull(next, "next");
            validateCandidate(next);
            device = next;
        }

        protected void validateCandidate(PowerDevice next) {
            // BasicRemote accepts any PowerDevice.
        }

        protected final PowerDevice device() {
            return device;
        }

        public final void power() {
            PowerDevice active = device;
            if (active.isEnabled()) {
                active.disable();
            } else {
                active.enable();
            }
        }
    }

    static final class BasicRemote extends RemoteControl {
        BasicRemote(PowerDevice initial) {
            super(initial);
        }
    }

    static final class AdvancedRemote extends RemoteControl {
        AdvancedRemote(VolumeDevice initial) {
            super(initial);
        }

        @Override
        protected void validateCandidate(PowerDevice next) {
            if (!(next instanceof VolumeDevice)) {
                throw new IllegalArgumentException(
                        "AdvancedRemote requires VolumeDevice");
            }
        }

        public void mute() {
            // Safe because constructor and connect preserve the invariant.
            ((VolumeDevice) device()).setVolume(0);
        }
    }

    // Framework-free test helpers.
    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void expectThrows(
            Class<? extends RuntimeException> expected, Runnable action) {
        try {
            action.run();
        } catch (RuntimeException actual) {
            if (expected.isInstance(actual)) {
                return;
            }
            throw new AssertionError(
                    "Wrong exception type: " + actual, actual);
        }
        throw new AssertionError(
                "Expected exception: " + expected.getSimpleName());
    }

    static void verifyPowerContract(
            Supplier<? extends PowerDevice> factory) {
        PowerDevice device = factory.get();
        check(!device.isEnabled(), "Device must start disabled");
        device.enable();
        check(device.isEnabled(), "enable() must turn it on");
        device.disable();
        check(!device.isEnabled(), "disable() must turn it off");
    }

    static void testCompatibleSwitch() {
        Television tv = new Television();
        Projector projector = new Projector();
        BasicRemote remote = new BasicRemote(tv);

        remote.power();
        check(tv.isEnabled(), "TV was not enabled");

        remote.connect(projector);
        check(tv.isEnabled(), "Switch must not change old device");
        check(!projector.isEnabled(), "New device must keep its state");

        remote.power();
        check(projector.isEnabled(), "Remote did not use new device");
    }

    static void testIncompatibleSwitch() {
        Television tv = new Television();
        Projector projector = new Projector();
        AdvancedRemote remote = new AdvancedRemote(tv);

        expectThrows(IllegalArgumentException.class,
                () -> remote.connect(projector));

        // Must still operate on the previously connected TV.
        remote.mute();
        check(tv.volume() == 0, "Old TV reference was lost");
        check(!projector.isEnabled(), "Rejected device was modified");
    }

    static void testNullSwitch() {
        Television tv = new Television();
        BasicRemote remote = new BasicRemote(tv);

        expectThrows(NullPointerException.class,
                () -> remote.connect(null));
        remote.power();
        check(tv.isEnabled(), "Null attempt must preserve old device");
    }

    static void testBackendFailure() {
        BasicRemote remote = new BasicRemote(new UnavailableDevice());
        expectThrows(DeviceCommunicationException.class, remote::power);
    }

    static void testVolumeContract() {
        Television tv = new Television();
        expectThrows(IllegalArgumentException.class,
                () -> tv.setVolume(101));
        check(tv.volume() == 20,
                "Invalid volume must not change current volume");
    }

    public static void main(String[] args) {
        verifyPowerContract(Television::new);
        verifyPowerContract(Projector::new);
        testCompatibleSwitch();
        testIncompatibleSwitch();
        testNullSwitch();
        testBackendFailure();
        testVolumeContract();
        System.out.println("All Bridge tests passed.");
    }
}
```

Compile and run the example with Java 8 or later:

```bash
javac BridgeTestingExample.java
java BridgeTestingExample
```

If all checks pass, the program prints `All Bridge tests passed.`. Whenever a condition fails, it throws `AssertionError` or an unexpected exception pinpointing the failure.

The example keeps `connect(PowerDevice)` in the base class to illustrate **runtime** compatibility checking. Meanwhile, `AdvancedRemote`'s constructor requires `VolumeDevice`, so the following statement is rejected by Java at compile time:

```java
// Does not compile: Projector does not implement VolumeDevice.
// AdvancedRemote remote = new AdvancedRemote(new Projector());
```

In systems that do not need dynamic device switching, you can make the Implementor reference `final` and instantiate a new `RemoteControl` whenever switching backends. That cuts down the number of states you need to test. Only add a `connect` mechanism when the business requirement truly calls for swapping implementations on the same instance.

## 6. Interpreting the Test Outcomes

Each check in the example targets a distinct scenario:

| Test | Expected Outcome | Risk Caught |
|---|---|---|
| `verifyPowerContract` | TV and projector turn on/off properly. | Concrete Implementor violates shared semantics. |
| `testCompatibleSwitch` | Remote switches from TV to projector; next command reaches projector. | Remote retains or mistakenly calls the old backend. |
| `testIncompatibleSwitch` | AdvancedRemote rejects projector and can still mute TV. | Assigning reference before checking capability. |
| `testNullSwitch` | Rejects `null` and keeps the existing connection. | Remote left without a valid Implementor. |
| `testBackendFailure` | Connection failure propagates upward. | Swallowing errors and reporting fake success. |
| `testVolumeContract` | Invalid volume is rejected; old level stays intact. | Concrete Implementor corrupts state invariants. |

A test succeeds only when it observes meaningful postconditions. For example, verifying only that `connect(projector)` does not throw an exception is not enough; you must issue another operation to confirm the remote actually targets the projector.

## 7. Testing Execution Failures and Post-Failure State

On real devices, errors can happen at multiple stages:

1. **Creating the backend:** missing configuration, invalid connection details, or resource allocation failure.
2. **Checking compatibility:** missing required capabilities or incompatible protocol versions.
3. **Connecting/initializing:** timeouts, refused connections, or incomplete setup.
4. **Sending commands:** mid-operation disconnect, API error response, or unconfirmed hardware state.
5. **Closing the old connection:** resource release failure or in-flight operations still running.

These failures do not necessarily share the same handling policy. Configuration or capability errors can be rejected before swapping references. Execution failures after sending a command may leave hardware in an **indeterminate** state, so you must not assume the command finished or can be rolled back trivially.

If the API uses exceptions, tests should check **the exact exception type** and post-error state invariants. If the API uses `Result`, `CompletionStage`, or callbacks, tests must verify failure results, timeouts, and the state reported to the Client.

## 8. Switching Resource-Backed Implementations: Testing Prepare–Commit

The Java example swaps only an in-memory reference. For backends holding sockets, drivers, or login sessions, a clearer workflow is typically required:

```mermaid
flowchart TD
    A[Select candidate backend] --> B[Initialize and check capabilities]
    B --> C{Prepare succeeded?}
    C -->|No| D[Close candidate, keep old backend]
    C -->|Yes| E[Commit: swap active backend]
    E --> F[Release old backend per policy]
```

Split testing into three scenarios:

- **Prepare fails:** the old backend keeps receiving commands; the candidate's resources are cleaned up.
- **Commit succeeds:** subsequent calls route to the new backend and old state is handled per documented policy.
- **Old-backend cleanup fails:** the system logs/reports the error and handles remaining resources; it does not claim everything completed cleanly if cleanup failed.

Do not call swapping references a comprehensive hardware transaction. If both devices already received prior commands, swapping references does not automatically undo those external side effects.

## 9. Testing Combination Matrices with Many Variants

With `m` Abstraction types and `n` Implementor types, up to `m × n` pairs may exist to consider. Bridge reduces the number of combined classes you must write, but does not automatically make every pair compatible.

When building a test matrix, categorize pairs into:

- **Supported combinations:** run contract tests, business flows, and typical operations.
- **Unsupported combinations:** confirm rejection at the constructor, factory, or `connect`, with clear error messages.
- **Configuration-dependent combinations:** test valid configurations, missing parameters, and mismatched capability versions.

With multiple backends, parameterized tests can re-run the same test suite across factories. For example, JUnit 5 can supply a list of `Supplier<? extends PowerDevice>` to a contract suite; each new backend simply registers itself in the test list. In practice, some checks run with fakes or mocks, while protocol errors and physical device states require dedicated integration tests.

## 10. Limitations of the Single-Threaded Example

The `RemoteControl.connect` pattern above suits teaching state checks during implementation switching in a **single thread**. If multiple threads can call `power()` and `connect()` concurrently, synchronization must be designed explicitly. Reading the field into a local `active` variable keeps a single `power()` call targeting one object, yet it does not guarantee switching semantics under concurrent threads.

In a concurrent system, determine:

- Should in-flight commands on the old backend finish before switching?
- Is there a lock or transitioning state to prevent `connect` from interleaving with operations?
- When a backend is closed, could any in-flight call still be using it?
- Does the Client need to know the exact boundary when the new backend takes over?

Those answers dictate the race-condition, cancellation, timeout, and resource tests to add. Never rely on `volatile` or a single reference assignment alone to declare an entire device-switching lifecycle thread-safe.

## 11. Common Testing Mistakes

**Testing only the happy path.** A working TV–BasicRemote pair does not prove Projector–AdvancedRemote is valid. Always test rejected combinations as well.

**Checking only the exception and ignoring state.** After a failed `connect`, the remote might already point to the wrong candidate if code assigned first and checked second. Always verify postconditions on the old device.

**Using `instanceof` concrete classes in every operation.** That pulls backend details back into the Abstraction. When checking compatibility at assembly time, check capability interfaces at the connection boundary.

**Assuming catching an exception equals a rollback.** A command already sent may have changed hardware state. Tests must distinguish in-memory reference rollback from external side-effect recovery.

**Testing with fakes and declaring the real backend verified.** Fakes verify coordination and error rules, but do not fully simulate timeouts, protocols, or real resources. Integration tests are needed for those limits.

**Failing to inspect the old backend after switching.** If switching implementations promises to leave old state untouched, tests must assert the old device suffered no unintended side effects.

## 12. Review Checklist

- Is there a shared contract test suite for every Concrete Implementor?
- Are valid and invalid combinations clearly expressed via capabilities?
- Are `null` and invalid configurations rejected before swapping references?
- After a failed connection attempt, can the remote still use the old Implementor?
- After a successful switch, do subsequent calls reach the new Implementor?
- Are backend failures reported clearly to the Client or represented as failure results?
- Are single-threaded logic tests separated from resource-backed and multi-threaded backend tests?
- Is the compatibility matrix updated whenever a new Refined Abstraction or Concrete Implementor is added?
- Do tests assert meaningful postconditions and side effects rather than only checking no exception was thrown?

## Conclusion

Bridge testing must protect the Implementor contract, compatibility between both dimensions of variation, and implementation-switching behavior. Check capabilities before connecting, preserve the old reference on rejection, verify calls reach the new backend after a successful switch, and never hide execution failures. For resource-backed or multi-threaded backends, also test preparation, commit, resource cleanup, and synchronization. These checks keep Abstraction and Implementation decoupled while ensuring reliable behavior as configurations or environments change.
