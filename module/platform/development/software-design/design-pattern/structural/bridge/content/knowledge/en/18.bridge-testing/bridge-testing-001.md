# Unit Testing the Abstraction with a Fake or Stub Implementor

## Learning Objectives

After this lesson, you will be able to:

- Explain why the Bridge Abstraction should be unit-tested independently from real Concrete Implementors.
- Distinguish a stub that provides fixed data from a fake that simulates behavior and state in memory.
- Inject a substitute Implementor into the Abstraction via its constructor to verify coordination rules.
- Write JUnit 5 tests for forwarding behavior, calculations, boundary clamping, and failure cases.
- Clearly separate Abstraction unit tests, Implementor contract tests, and integration tests for variant pairs.

## What Should Be Tested in Bridge?

Bridge separates two dimensions of variation: the **Abstraction** defines user-level operations, while the **Implementor** provides underlying primitive operations. The two sides are connected via composition. For example, `BasicRemote` and `AdvancedRemote` can control `Television` or `Radio` through the `Device` interface.

When testing `RemoteControl`, we need to know whether the remote class enforces its own rules correctly: calling `powerOn()`, increasing volume by 10 units without exceeding 100, or muting by setting the volume to 0. Checking this outcome does not require a real TV, network connection, heavy device simulator, or vendor library.

Instead of passing `Television` or `Radio` to the constructor, the test passes a **test double** object implementing the same `Device` interface. The Abstraction still uses its dependency just as in production, while the test fully controls the behavior behind the contract.

```mermaid
flowchart TD
    Test[JUnit test] --> Remote[RemoteControl / Abstraction]
    Remote --> Contract[Device / Implementor]
    Contract -. test double .-> Stub[VolumeStub]
    Contract -. test double .-> Fake[RecordingFakeDevice]
    Contract -. production .-> TV[Television]
    Contract -. production .-> Radio
```

Unit tests verify the **logic and delegation behavior of the Abstraction**. Dedicated tests for `Television` and `Radio` must verify how they actually control devices according to the contract; the two kinds of tests have different responsibilities.

## How Do Stubs, Fakes, Spies, and Mocks Differ?

These names refer to ways of replacing dependencies in tests, emphasizing different behaviors.

| Type | Primary Role | Example with `Device` |
|---|---|---|
| **Stub** | Returns predefined data to test the caller's logic | `volume()` always returns 0 to test `isMuted()` |
| **Fake** | Implements a simplified but working version, usually in memory | Stores power state and volume using Java fields |
| **Spy** | Records calls to verify collaboration | Saves operations like `powerOn`, `setVolume:100` in a list |
| **Mock** | Verifies predeclared interactions, usually via a framework | Verifies `setVolume(0)` is called exactly once |

A single object can combine multiple traits. In this lesson, `RecordingFakeDevice` both simulates a device with in-memory state and records operations, so it has traits of both a fake and a spy. `VolumeStub` only returns a fixed volume value to test a query method.

You do not have to use Mockito or another mocking framework to write useful tests. For small contracts, hand-written test double classes can be more transparent and easier to read.

## Example Problem: Controlling a TV and Radio

The application has two remote types:

- `BasicRemote`: turns power on/off, increases/decreases volume, and checks whether the device is muted.
- `AdvancedRemote`: includes all shared operations and adds `mute()`.

Each remote type can be paired with `Television` or `Radio` as long as the device obeys the `Device` contract. In this lesson, every `Device` guarantees:

1. `volume()` returns the current volume level in the range 0 to 100.
2. `setVolume(level)` accepts any integer from 0 to 100 and updates the volume on success.
3. `powerOn()` and `powerOff()` perform the corresponding power operations.
4. When an operation fails, the exception propagates to the caller unless a specific contract defines a different error mapping rule.

To keep testing straightforward, volume increment/decrement logic lives in the Abstraction, while device communication lives in the Implementor.

## Java: Production Code Under Test

Place the following declarations in the `RemoteControl.java` example. To stay focused on Bridge, the example uses only standard Java types.

```java
import java.util.Objects;

// Implementor: shared contract for device types.
interface Device {
    void powerOn();
    void powerOff();
    int volume();
    void setVolume(int level);
}

// Abstraction: holds a dependency typed as Device.
abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = Objects.requireNonNull(device, "device");
    }

    public final void powerOn() {
        device.powerOn();
    }

    public final void powerOff() {
        device.powerOff();
    }

    public final void volumeUp() {
        int next = Math.min(100, device.volume() + 10);
        device.setVolume(next);
    }

    public final void volumeDown() {
        int next = Math.max(0, device.volume() - 10);
        device.setVolume(next);
    }

    public final boolean isMuted() {
        return device.volume() == 0;
    }

    protected final void setVolume(int level) {
        device.setVolume(level);
    }
}

// Refined Abstraction: uses basic behavior.
final class BasicRemote extends RemoteControl {
    BasicRemote(Device device) {
        super(device);
    }
}

// Refined Abstraction: adds a mute operation.
final class AdvancedRemote extends RemoteControl {
    AdvancedRemote(Device device) {
        super(device);
    }

    public void mute() {
        setVolume(0);
    }
}
```

The key point is that `RemoteControl` only knows the `Device` interface. It does not instantiate `Television` or `Radio` and has no `instanceof` branches on concrete device classes. Therefore, a test double can be passed into the constructor without modifying production code.

The methods `volumeUp()`, `volumeDown()`, and `mute()` contain the rules that unit tests should verify. Whether the SDK or hardware receives the right command belongs to Concrete Implementor tests and integration tests.

## Creating a Stub to Test a Logic Branch

Suppose we need to test `isMuted()`. This method only queries the volume and returns a boolean result. A simple stub is enough to drive the Abstraction into both cases: volume equal to 0 and volume non-zero.

```java
// Used in tests: only returns a predefined volume.
final class VolumeStub implements Device {
    private final int reportedVolume;

    VolumeStub(int reportedVolume) {
        this.reportedVolume = reportedVolume;
    }

    @Override
    public int volume() {
        return reportedVolume;
    }

    @Override
    public void powerOn() {
        throw new AssertionError("powerOn must not be called in this test");
    }

    @Override
    public void powerOff() {
        throw new AssertionError("powerOff must not be called in this test");
    }

    @Override
    public void setVolume(int level) {
        throw new AssertionError("setVolume must not be called in this test");
    }
}
```

A stub does not simulate the full device lifecycle. That is intentional: it only supplies the data needed for the behavior under test. Unexpected operations throw `AssertionError` to help detect when the Abstraction calls the wrong dependency method.

If you need to check whether `volumeUp()` updates state properly, a stateful fake is more suitable. If you only need to check that a method called `setVolume(100)` with the exact argument, a spy or mock can be used.

## Creating a Stateful Fake That Records Interactions

The fake below simulates power state and volume in memory. It keeps a list of operations requested by the Abstraction. No files, network, or real devices are needed.

```java
import java.util.ArrayList;
import java.util.List;

final class RecordingFakeDevice implements Device {
    private boolean poweredOn;
    private int currentVolume;
    private final List<String> calls = new ArrayList<>();

    RecordingFakeDevice(int initialVolume) {
        validateVolume(initialVolume);
        this.currentVolume = initialVolume;
    }

    @Override
    public void powerOn() {
        poweredOn = true;
        calls.add("powerOn");
    }

    @Override
    public void powerOff() {
        poweredOn = false;
        calls.add("powerOff");
    }

    @Override
    public int volume() {
        return currentVolume;
    }

    @Override
    public void setVolume(int level) {
        validateVolume(level);
        currentVolume = level;
        calls.add("setVolume:" + level);
    }

    boolean isPoweredOn() {
        return poweredOn;
    }

    List<String> calls() {
        return List.copyOf(calls);
    }

    private static void validateVolume(int level) {
        if (level < 0 || level > 100) {
            throw new IllegalArgumentException(
                    "Volume must be between 0 and 100");
        }
    }
}
```

The fake enforces the same volume domain as the `Device` contract. When `RemoteControl` calls `setVolume(100)`, the fake stores 100 so the final state can be inspected. The `calls` list verifies which operations were sent to the Implementor.

This is a testing tool: `RecordingFakeDevice` does not replace real testing of each backend. A fake can work properly in memory even if a Concrete Implementor has connection failures, mis-maps commands, or violates the contract.

## JUnit 5: Testing the Abstraction Directly

Place `VolumeStub`, `RecordingFakeDevice`, and the following test class in the test source set. The production classes from the example above need to reside in a package accessible to the tests. The snippet uses JUnit Jupiter (JUnit 5).

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.Test;

class RemoteControlTest {

    @Test
    void isMutedUsesStubbedVolume() {
        RemoteControl muted =
                new BasicRemote(new VolumeStub(0));
        RemoteControl audible =
                new BasicRemote(new VolumeStub(35));

        assertTrue(muted.isMuted());
        assertFalse(audible.isMuted());
    }

    @Test
    void volumeUpClampsAtOneHundred() {
        RecordingFakeDevice fake = new RecordingFakeDevice(95);
        RemoteControl remote = new BasicRemote(fake);

        remote.volumeUp();

        assertEquals(100, fake.volume());
        assertEquals(List.of("setVolume:100"), fake.calls());
    }

    @Test
    void volumeDownClampsAtZero() {
        RecordingFakeDevice fake = new RecordingFakeDevice(4);
        RemoteControl remote = new BasicRemote(fake);

        remote.volumeDown();

        assertEquals(0, fake.volume());
        assertEquals(List.of("setVolume:0"), fake.calls());
    }

    @Test
    void remoteDelegatesPowerCommandsInOrder() {
        RecordingFakeDevice fake = new RecordingFakeDevice(20);
        RemoteControl remote = new BasicRemote(fake);

        remote.powerOn();
        assertTrue(fake.isPoweredOn());

        remote.powerOff();
        assertFalse(fake.isPoweredOn());
        assertEquals(List.of("powerOn", "powerOff"), fake.calls());
    }

    @Test
    void advancedRemoteMutesWithoutChangingPower() {
        RecordingFakeDevice fake = new RecordingFakeDevice(60);
        AdvancedRemote remote = new AdvancedRemote(fake);

        remote.powerOn();
        remote.mute();

        assertEquals(0, fake.volume());
        assertTrue(fake.isPoweredOn());
        assertTrue(remote.isMuted());
        assertEquals(
                List.of("powerOn", "setVolume:0"),
                fake.calls());
    }

    @Test
    void rejectsNullImplementor() {
        assertThrows(
                NullPointerException.class,
                () -> new BasicRemote(null));
    }

    @Test
    void propagatesImplementorFailure() {
        Device failing = new Device() {
            @Override
            public void powerOn() {
                throw new IllegalStateException("Device offline");
            }

            @Override
            public void powerOff() {}

            @Override
            public int volume() {
                return 20;
            }

            @Override
            public void setVolume(int level) {}
        };

        RemoteControl remote = new BasicRemote(failing);

        assertThrows(
                IllegalStateException.class,
                remote::powerOn);
    }
}
```

These tests serve distinct purposes:

| Test | Evidence Collected |
|---|---|
| `isMutedUsesStubbedVolume` | The Abstraction interprets values read from the Implementor correctly |
| `volumeUpClampsAtOneHundred` | Does not exceed 100 and passes the exact value 100 to the Implementor |
| `volumeDownClampsAtZero` | Does not drop below 0 when decreasing volume |
| `remoteDelegatesPowerCommandsInOrder` | Forwards power operations and call ordering accurately |
| `advancedRemoteMutesWithoutChangingPower` | Refined Abstraction mutes while preserving power state |
| `rejectsNullImplementor` | Required dependency is validated at construction time |
| `propagatesImplementorFailure` | Implementor failures propagate as expected by the contract |

In `propagatesImplementorFailure`, the test double intentionally throws an exception. This proactively verifies the Abstraction's behavior under failure conditions. If the production contract specifies mapping failures to another exception type, the test should verify the new exception type rather than requiring the original exception to pass through unchanged.

## Avoid Over-Testing Internal Details

A good test focuses on observable outcomes and interactions that are part of the contract, such as `setVolume(100)` or `powerOn()`.

Avoid coupling tests to unnecessary details:

- Do not assert on the Concrete Implementor class name injected into the Abstraction, because the goal of Bridge is independence from concrete classes.
- Do not require every harmless read method to be called an exact number of times if that count or order does not affect behavior.
- Do not make a valid refactoring fail just because the new code extracts a helper or reorders independent operations.
- Do not assume a fake is a complete replica of a real device.
- Do not use a fake to claim that commands actually reached physical hardware.

In the example above, `calls` is used for state-changing operations. Reading `volume()` is deliberately omitted from the recorded list to avoid coupling tests to irrelevant read counts. If the number of reads really is a requirement—for example, avoiding repeated network queries per call—you can record and assert that read count in a dedicated spy.

## Organizing Test Doubles as the System Grows

You do not need one giant fake simulating every feature of every device. Let each test double serve a clear testing purpose:

1. **Small stubs for read-only logic branches.** Configure only the values that the Abstraction logic needs.
2. **Stateful fakes for behavioral flows.** Provide a simple implementation sufficient to test sequences of operations.
3. **Spies or mocks for critical interactions.** Verify exact arguments, call counts, or ordering when required.
4. **Failing test doubles.** Deliberately trigger failures to test error-handling policies in the caller.

Each test should create fresh test doubles to avoid state leaking across tests. When a fake needs multiple options, prefer explicit constructors or builders over a sprawling set of hard-to-control setters.

If the Implementor contract changes, update the test doubles and review tests that rely on the new semantics. Fakes must also obey the interface's preconditions, postconditions, and invariants; an overly permissive fake can hide bugs that real devices will expose.

## Three Complementary Testing Layers

Bridge has two hierarchies of variants, so testing the Abstraction with fakes alone cannot prove all combinations are safe.

| Testing Level | Subject | Goal |
|---|---|---|
| **Abstraction unit tests** | `BasicRemote`, `AdvancedRemote` with stubs/fakes | Verify logic, forwarded values, and error handling on the control side |
| **Implementor contract tests** | `Television`, `Radio`, and other implementations | Verify every implementation satisfies the same `Device` contract |
| **Integration tests** | Real Remote–Device pairs | Verify wiring, configuration, protocols, and end-to-end behavior |

For instance, unit tests verify that `AdvancedRemote.mute()` calls `setVolume(0)`. Contract tests verify that `Television.setVolume(0)` and `Radio.setVolume(0)` actually update volume to 0 with the same semantics. Integration tests verify that an `AdvancedRemote` paired with a `Television` can mute across the full real path.

These layers complement one another. An SDK bug or hardware connection issue will not appear in a fake; conversely, a calculation bug in the Abstraction can be caught very quickly without starting a real backend.

## Self-Practice Exercise

Extend the test suite for the existing `volumeDown()` operation, which has a lower bound of 0. Write unit tests for initial volume levels of 0, 5, and 70, and verify the expected outcomes against the `setVolume()` calls recorded by the fake.

Next, add `doubleVolume()` to a Refined Abstraction in a separate exercise, following the rule of doubling the current volume without exceeding 100. Use a fake to test the cases 20, 60, and 100. Do not modify `Television` or `Radio` when adding features on the Abstraction side.

Finally, use a stub to test a query method such as `isMuted()` without simulating the whole device. Compare the simplicity of a stub with a stateful fake and determine which test double fits each scenario.

## Key Takeaways

Unit testing the Bridge Abstraction relies on the Implementor contract. By injecting a stub or fake via composition, you can test control rules, delegation calls, boundary values, and error handling without a real backend. Stubs fit returning fixed data; fakes fit simulating state; spies or mocks are useful when interactions themselves must be verified. Beyond unit tests, you still need contract tests for each Concrete Implementor and integration tests for supported variant pairs.
