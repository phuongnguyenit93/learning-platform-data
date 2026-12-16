# Writing a Shared Contract Test Suite for All ConcreteImplementors

## Why Does Bridge Need Contract Testing?

The **Bridge** design pattern separates **abstraction** from **implementation** so both dimensions of variation can evolve independently. The Abstraction works solely with the `Implementor` interface; classes such as `Television`, `Radio`, or a new backend are `ConcreteImplementor`s implementing that interface.

Decoupling through an interface lets the code compile, yet **successful compilation does not prove implementations are behaviorally substitutable**. For example, both TV and Radio have a `setVolume(int)` method, but one class might clamp negative values to 0 while the other silently accepts negative numbers. When a remote relies on the same contract, that discrepancy causes runtime bugs.

**Contract testing** defines a shared suite of scenarios derived from the interface's semantics and runs that exact suite against every compatible ConcreteImplementor. Each implementation still has dedicated tests for its SDK, connectivity, or hardware limits, without duplicating tests that belong to the shared contract.

After this lesson, you will be able to:

- Specify the observable rules every ConcreteImplementor must obey.
- Separate shared contract tests from technology- and device-specific tests.
- Use JUnit 5 and an abstract test class to reuse the same `@Test` methods.
- Provide isolated fixtures per ConcreteImplementor and per test.
- Analyze a contract-violating implementation and see how the shared suite catches it.
- Test the abstraction side separately to verify delegation and implementation swappability.

## Before Writing Tests: Define the Implementor Contract

Suppose the control system has two dimensions of variation. Remotes such as `BasicRemote` and `AdvancedRemote` belong to the abstraction side. `Television` and `Radio` belong to the implementation side. Remotes depend only on the `Device` interface.

In this lesson's example, the `Device` contract is agreed upon as follows:

| Operation | Shared Guarantee |
| --- | --- |
| `powerOn()` | After a successful call, `isOn()` returns `true`. Calling repeatedly keeps it on. |
| `powerOff()` | After a successful call, `isOn()` returns `false`. Calling repeatedly keeps it off. |
| `maxVolume()` | Returns a positive maximum no greater than 100, stable throughout the fixture's lifetime. |
| `volume()` | Returns the current level within the range 0 to `maxVolume()`. |
| `setVolume(x)` | Stores level `x` clamped to the range 0 to `maxVolume()`. |
| Power changes | Turning power on or off does not alter the stored volume level. |

This is a **contract chosen for this learning example**, not a universal rule for every TV, Radio, or Java library. If a real system requires out-of-range input to throw an exception rather than clamping, the test suite must verify that throwing behavior. If a device forbids reading volume while powered off, the contract must state that precondition and tests must run in the appropriate state.

Crucially, every assertion in the shared suite must trace back to the agreed contract, not to assumptions about a specific concrete class.

### What Should Not Go into the Shared Contract

For instance, `Television` has a maximum volume of 100 while `Radio` has a maximum volume of 30. You must not put `assertEquals(100, device.maxVolume())` in the shared suite: that test will fail for Radio even though Radio fulfills the contract.

Likewise, the following details belong in dedicated tests:

- TV sends the right command codes to the infrared controller.
- Radio invokes the proper audio library methods.
- Network backend maps timeout or authentication errors properly.
- A specific device has a volume ceiling of 30 or 100.

The shared test suite only verifies that each implementation **keeps the promises of the interface**.

## Writing Two ConcreteImplementors Sharing an Interface

The Java code below can be split into separate files in the same package in a real project. In this example, the classes live in `Device.java` so the contract and both implementations can be compared side by side.

```java
public interface Device {
    void powerOn();
    void powerOff();
    boolean isOn();

    // Return value within [1, 100].
    int maxVolume();

    // Current value within [0, maxVolume()].
    int volume();

    // Clamps the requested level into [0, maxVolume()].
    void setVolume(int requested);
}

// First ConcreteImplementor.
final class Television implements Device {
    private boolean on;
    private int currentVolume = 20;

    @Override
    public void powerOn() {
        on = true;
    }

    @Override
    public void powerOff() {
        on = false;
    }

    @Override
    public boolean isOn() {
        return on;
    }

    @Override
    public int maxVolume() {
        return 100;
    }

    @Override
    public int volume() {
        return currentVolume;
    }

    @Override
    public void setVolume(int requested) {
        currentVolume = Math.max(0, Math.min(maxVolume(), requested));
    }
}

// Second ConcreteImplementor.
final class Radio implements Device {
    private boolean on;
    private int currentVolume = 10;

    @Override
    public void powerOn() {
        on = true;
    }

    @Override
    public void powerOff() {
        on = false;
    }

    @Override
    public boolean isOn() {
        return on;
    }

    @Override
    public int maxVolume() {
        return 30;
    }

    @Override
    public int volume() {
        return currentVolume;
    }

    @Override
    public void setVolume(int requested) {
        currentVolume = Math.max(0, Math.min(maxVolume(), requested));
    }
}
```

Both classes have different initial states and volume limits. Still, the operations declared in `Device` share the exact same semantics. That is what the shared test suite needs to verify.

## Structuring the Contract Test Suite in JUnit 5

Instead of writing one test suite for TV and an almost identical copy for Radio, create an abstract class `DeviceContractTest`. It provides all shared scenarios while leaving a test factory method `createDevice()` for subclasses.

Each concrete test class decides only how to construct its fixture. Thanks to JUnit Jupiter's inheritance of `@Test` methods, every test in the abstract class runs against every subclass.

```text
                    DeviceContractTest
           @Test powerOnAndOffAreIdempotent()
           @Test volumeIsClampedToValidRange()
           @Test powerChangesPreserveVolume()
           @Test volumeWriteReplacesOldValue()
                         ^
                         |
              +----------+----------+
              |                     |
    TelevisionContractTest   RadioContractTest
    createDevice() -> TV     createDevice() -> Radio
              |                     |
          Television              Radio
```

### Shared Test Suite Code

Place the following code in `DeviceContractTest.java`. The example uses **JUnit Jupiter (JUnit 5)** and assumes `Device`, `Television`, and `Radio` are in the same package as the test classes.

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

abstract class DeviceContractTest {
    private Device device;

    // Each ConcreteImplementor supplies its own fixture creation.
    protected abstract Device createDevice();

    @BeforeEach
    void setUp() {
        device = createDevice();
        assertNotNull(device, "Fixture must provide a Device");
    }

    @AfterEach
    void tearDown() throws Exception {
        // Appropriate only when the test creates and owns the fixture.
        if (device instanceof AutoCloseable) {
            ((AutoCloseable) device).close();
        }
    }

    @Test
    void powerOnAndOffAreIdempotent() {
        device.powerOff();
        assertFalse(device.isOn());

        device.powerOff();
        assertFalse(device.isOn());

        device.powerOn();
        assertTrue(device.isOn());

        device.powerOn();
        assertTrue(device.isOn());
    }

    @Test
    void maxVolumeAndInitialVolumeRespectTheRange() {
        int max = device.maxVolume();

        assertTrue(max >= 1 && max <= 100,
                "maxVolume must be in [1, 100]");
        assertTrue(device.volume() >= 0);
        assertTrue(device.volume() <= max);
    }

    @Test
    void volumeIsClampedToValidRange() {
        device.powerOn();
        int max = device.maxVolume();

        device.setVolume(0);
        assertEquals(0, device.volume());

        device.setVolume(max / 2);
        assertEquals(max / 2, device.volume());

        device.setVolume(max);
        assertEquals(max, device.volume());

        device.setVolume(-10);
        assertEquals(0, device.volume());

        device.setVolume(Integer.MAX_VALUE);
        assertEquals(max, device.volume());
    }

    @Test
    void volumeWriteReplacesThePreviousValue() {
        device.powerOn();
        int first = Math.min(5, device.maxVolume());
        int second = Math.min(9, device.maxVolume());

        device.setVolume(first);
        assertEquals(first, device.volume());

        device.setVolume(second);
        assertEquals(second, device.volume());
    }

    @Test
    void changingPowerDoesNotLoseVolume() {
        device.powerOn();
        int savedVolume = Math.min(7, device.maxVolume());
        device.setVolume(savedVolume);

        device.powerOff();
        assertEquals(savedVolume, device.volume());

        device.powerOn();
        assertEquals(savedVolume, device.volume());
    }

    @Test
    void maxVolumeRemainsStableAcrossOperations() {
        int max = device.maxVolume();

        device.powerOn();
        device.setVolume(Integer.MAX_VALUE);
        device.powerOff();

        assertEquals(max, device.maxVolume());
    }
}
```

The `@Test` methods do not need to know whether the current instance is a TV or a Radio. They simply invoke `Device` operations and assert what is written in the contract.

The `setUp()` method creates a fresh instance for every test, preventing state left by one test from affecting the next. `tearDown()` shows how to close resources when the fixture owns an `AutoCloseable`. For shared resources owned by another system, do not close them arbitrarily here; design dedicated fixture and lifecycle management instead.

### Connecting the Test Suite to Each ConcreteImplementor

Place the two classes below in their corresponding test files or in the same test source file, since JUnit Jupiter allows package-private test classes without `public`:

```java
class TelevisionContractTest extends DeviceContractTest {
    @Override
    protected Device createDevice() {
        return new Television();
    }
}

class RadioContractTest extends DeviceContractTest {
    @Override
    protected Device createDevice() {
        return new Radio();
    }
}
```

Each subclass is responsible only for supplying the right instance. JUnit Jupiter inherits the test methods and lifecycle methods from `DeviceContractTest`, so the same six scenarios execute against both concrete implementors.

In this example, the test matrix looks like:

| Contract | Television | Radio |
| --- | --- | --- |
| Idempotent power on/off | Runs shared test | Runs shared test |
| Volume always within bounds | Runs shared test | Runs shared test |
| Clamps negative and oversized values | Runs shared test | Runs shared test |
| Writing new volume replaces old value | Runs shared test | Runs shared test |
| Power changes preserve volume | Runs shared test | Runs shared test |
| Maximum limit remains stable | Runs shared test | Runs shared test |

When adding `NetworkSpeaker`, you only need to create `NetworkSpeakerContractTest extends DeviceContractTest` and implement `createDevice()`. If the class obeys the same contract, it must pass the test suite without duplicating tests.

## An Example Bug Caught by the Shared Suite

Suppose `Radio` introduces a bug after a refactoring:

```java
@Override
public void setVolume(int requested) {
    // Bug: fails to enforce Device clamping.
    currentVolume = requested;
}
```

`RadioContractTest.volumeIsClampedToValidRange()` will fail when passed `-10` or `Integer.MAX_VALUE`. Meanwhile, `TelevisionContractTest` can still PASS.

This demonstrates a bug in a specific implementation caught by **the very same testing standard**, without writing specialized tests for bugs TV or Radio might encounter.

Conversely, if a shared test checks `assertEquals(100, device.maxVolume())`, Radio fails despite obeying the contract. That is a faulty test because it injects a TV-specific trait into the shared suite.

## How Do Contract Tests Differ from ConcreteImplementor-Specific Tests?

The shared suite does not replace all testing for each backend.

| Test Group | Question Answered | Example |
| --- | --- | --- |
| Contract tests | Do all `Device`s share the same observable semantics? | Calling `setVolume(-10)` reads back 0. |
| Implementation unit tests | Is the backend's internal logic accurate? | TV generates the right hardware control commands. |
| Integration tests | Does the backend communicate properly with the library or device? | Radio SDK receives the right volume level and responds properly. |
| Abstraction tests | Does the remote coordinate and delegate properly? | `togglePower()` checks power state and toggles on/off. |
| Bridge combination tests | Do abstraction and implementation work together properly? | `AdvancedRemote` runs with TV and Radio. |

Contract tests should rely solely on behavior **guaranteed by the interface**. Details such as packet formats, internal retry counts, loggers, or vendor SDK exception names belong to other test layers unless explicitly promoted into the interface contract.

For example, `Television` may cap volume at 100 and `Radio` at 30. Dedicated `Television` tests can verify the exact ceiling of 100; dedicated `Radio` tests verify 30. The shared test suite only checks that returned values never exceed the `maxVolume()` advertised by the implementation itself.

## Testing the Abstraction Side with a Fake Implementor

Even when every ConcreteImplementor passes the contract test suite, that **does not prove the abstraction side coordinates them properly**. You still need to test remote commands independently of real backends.

For example, the abstraction might define:

```java
final class BasicRemote {
    private final Device device;

    BasicRemote(Device device) {
        this.device = java.util.Objects.requireNonNull(device);
    }

    void togglePower() {
        if (device.isOn()) {
            device.powerOff();
        } else {
            device.powerOn();
        }
    }
}
```

To test `togglePower()`, use a Fake `Device` that records state and call counts:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class BasicRemoteTest {
    static final class RecordingDevice implements Device {
        boolean on;
        int powerOnCalls;
        int powerOffCalls;

        @Override
        public void powerOn() {
            powerOnCalls++;
            on = true;
        }

        @Override
        public void powerOff() {
            powerOffCalls++;
            on = false;
        }

        @Override
        public boolean isOn() {
            return on;
        }

        @Override
        public int maxVolume() {
            return 30;
        }

        @Override
        public int volume() {
            return 0;
        }

        @Override
        public void setVolume(int requested) {
            // Unused in this togglePower test.
            throw new AssertionError("Unexpected volume call");
        }
    }

    @Test
    void togglePowerDelegatesToDevice() {
        RecordingDevice device = new RecordingDevice();
        BasicRemote remote = new BasicRemote(device);

        remote.togglePower();
        assertEquals(1, device.powerOnCalls);
        assertEquals(0, device.powerOffCalls);
        assertTrue(device.isOn());

        remote.togglePower();
        assertEquals(1, device.powerOnCalls);
        assertEquals(1, device.powerOffCalls);
        assertFalse(device.isOn());
    }
}
```

`RecordingDevice` here is a **test double to verify how the remote collaborates**, not a ConcreteImplementor intended to prove full `Device` compliance: its `setVolume()` deliberately leaves the contract unimplemented. Therefore **do not run** `DeviceContractTest` against this fake. If you want to run the full contract suite against a fake, it must faithfully implement all operations and semantics required by `Device`.

Separating the two test groups helps localize failures:

- If `RadioContractTest` fails, inspect Radio's contract implementation.
- If both contract tests PASS yet `BasicRemoteTest` fails, inspect how the abstraction coordinates calls.
- If unit tests all PASS yet the system fails when connecting real hardware, inspect integration, configuration, or resource lifecycles.

## Keeping Tests Independent and Repeatable

A shared contract test suite is trustworthy only when fixtures can reproduce state consistently.

### Each Test Gets Its Own Fixture

`@BeforeEach` calls `createDevice()` before each test. In our example, each run creates a fresh TV or Radio instance. That keeps tests independent of execution order.

Do not share a single mutable ConcreteImplementor singleton across all tests and assume it resets itself. If an implementation must use real hardware or a shared session, provide explicit reset mechanisms, resource isolation, and clear sequential execution policies.

### Do Not Rely on Unguaranteed Initial State

For example, TV defaults to volume 20 and Radio defaults to 10. Because the contract does not mandate a single default level, the shared test only verifies that the initial level falls within the valid range. Before assertions requiring a specific volume, the test calls `setVolume()` itself to establish preconditions.

The same rule applies to power state: tests do not assume `isOn()` starts as `false` unless the contract states so. They explicitly call `powerOff()` and then verify the result.

### Clean Up According to Ownership

If a concrete implementor opens a socket or session, the fixture can own the resource and close it in `@AfterEach`. If the fixture merely borrows a backend managed by a test container or test environment, the test class must not close shared resources unilaterally.

With real hardware, tests need run conditions and state-restoration mechanisms to avoid affecting other users. Basic contract verification should usually use simulated implementations or dedicated integration environments rather than devices actively used in production.

## When the Interface Has Asynchronous Results or Exceptions

The example above uses synchronous operations that finish as soon as the call returns. In real applications, an `Implementor` might return `CompletionStage<Result>`, accept callbacks, or return an acknowledgment ID.

In such cases, the shared test suite must rely on **result semantics** rather than implementation details:

- If a successful call only means "accepted," tests must not assert "delivered."
- If every implementation must map authentication failures to the same common error code, tests assert that code.
- If the contract specifies that operations are cancellable, tests verify cancellation behavior under the defined conditions.
- If the contract only guarantees eventual consistency, tests should wait for a condition with a reasonable timeout rather than checking immediate state arbitrarily.

Do not force different backends to throw the same vendor-specific technical exception class. Each ConcreteImplementor is responsible for mapping its internal errors onto the stable result types or exceptions published by the contract.

## Signs a Contract Test Suite Is Poorly Designed

| Sign | Consequence | Fix |
| --- | --- | --- |
| Shared test casts `(Television) device` | Test couples to a concrete class | Call only the `Device` API inside the shared suite. |
| Shared test asserts a volume limit of 100 for all devices | Radio is falsely flagged as failing | Assert against `device.maxVolume()`. |
| Test reads unspecified default state | Flaky failures across implementations | Set preconditions explicitly or add the guarantee to the contract. |
| All tests share one mutable instance | Test execution order alters results | Create a fresh fixture per test or perform controlled resets. |
| Test only asserts no exception is thrown | Fails to prove postconditions | Assert observable state or return values as well. |
| Test calls real devices tied to production | Slow, flaky tests with side effects | Use controlled fixtures and separate integration tests. |
| Mock returns canned values used to claim contract compliance | Only verifies mock configuration | Run the shared suite against real implementations or meaningful implementations. |
| Test swallows backend exceptions and marks PASS | Contract violations go unnoticed | Let the test fail with clear error diagnostics. |

## Workflow for Building a Shared Test Suite

1. **Read the `Implementor` contract.** List preconditions, postconditions, invariants, errors, and results promised to the abstraction.
2. **Select observable scenarios.** Identify what every ConcreteImplementor must satisfy; strip away backend-specific assumptions.
3. **Create a shared test suite.** Use an abstract test class or shared execution mechanism supported by your test framework.
4. **Provide fixtures per implementation.** Each concrete test class supplies only creation and cleanup for its corresponding implementation.
5. **Run the same standard for every implementation.** Any new implementation must pass the exact suite applied to existing implementations.
6. **Add backend-specific tests.** Verify SDK mapping, protocols, hardware limits, retries, and resource lifecycles.
7. **Test the abstraction side separately.** Use fakes or spies to verify delegation, coordination, and remote policies.
8. **Test key combinations.** For supported abstraction–implementation pairs, confirm they work together under realistic integration conditions.

## Pre-Completion Checklist

- [ ] The `Implementor` contract describes shared behavior clearly, not just method signatures.
- [ ] Every shared `@Test` relies solely on agreed-upon guarantees.
- [ ] Concrete test classes reuse the same test suite rather than duplicating code.
- [ ] Fixtures are created per test or have equivalent isolation.
- [ ] Cleanup respects fixture resource ownership.
- [ ] Implementation-specific limits or traits are tested on the corresponding implementation.
- [ ] Failures from a ConcreteImplementor are caught and localized clearly.
- [ ] The Abstraction has delegation tests independent of the contract test suite.
- [ ] New backends must pass the shared test suite before being considered compatible.

Bridge achieves its goal when clients can swap ConcreteImplementors while using the abstraction with unchanged semantics. **A shared contract test suite turns the promises of an interface into executable evidence**: every backend is verified against the same standard, while implementation-specific details continue to be tested at their proper layer.
