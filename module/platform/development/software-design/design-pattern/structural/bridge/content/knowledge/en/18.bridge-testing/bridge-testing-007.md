# Regression Testing After Refactoring to Confirm Observable Behavior

## Learning Objectives

After this lesson, you will be able to:

- Explain why refactoring inheritance to Bridge requires a regression suite based on observable behavior.
- Capture the behavior of the legacy design before changing structure.
- Preserve business expectations when moving from combined classes to separate Abstraction and Implementor hierarchies.
- Write JUnit 5 tests that run the same expectations across multiple Concrete Implementors.
- Distinguish regression tests, contract tests, and integration tests during a Bridge refactoring.

## Structural Refactoring Must Still Preserve Behavior

Bridge separates abstraction from implementation so both dimensions of variation can evolve independently. For example, remote controls can operate TVs or Radios through a `Device` contract. Before refactoring, code might live in combined classes such as `BasicRemoteTV` and `AdvancedRemoteRadio`. After refactoring, we have `BasicRemote` and `AdvancedRemote` on the Abstraction side, and `Television` and `Radio` on the Implementor side.

The goal of refactoring is to reorganize code structure. Application users still expect public operations to keep their exact meaning: powering on turns the device on; turning volume up raises volume by the documented rule; muting sets volume to 0; powering off does not erase the saved volume level.

**Regression testing** verifies that previously working behaviors still hold after changes. For a Bridge refactoring, tests should focus on **observable outcomes through the public API**, rather than asserting which class extends which or what order internal methods are called in when that order is not a business guarantee.

## Identify Behavior to Preserve Before Refactoring

Before splitting classes, run representative scenarios on the old version and record the results. This is a **characterization test**: it documents what the system currently does so the team has a baseline to verify behavior after refactoring.

For the device-control example, the observable contract can be recorded as follows:

| Scenario | Expected Outcome |
|---|---|
| Newly created device | Power is off, initial volume is 20 |
| Calling `powerOn()` | `isPoweredOn()` returns `true` |
| Calling `powerOff()` | `isPoweredOn()` returns `false` |
| Increasing volume from 40 | Volume becomes 50 |
| Increasing volume from 95 | Volume does not exceed 100 |
| Decreasing volume from 5 | Volume does not drop below 0 |
| Calling `mute()` while device is on | Volume becomes 0, power stays on |
| Turning power off after setting volume to 35 | Power is off, volume remains 35 |
| Setting volume outside 0–100 | Throws input error and preserves prior state |

These values form the example's contract. In a real project, derive expectations from product requirements, API documentation, and confirmed behavior of the legacy version. Do not blindly treat an old bug or accidental quirk as a requirement to preserve; if fixing a business bug in the same effort, document the intentional change explicitly and add tests for the new behavior.

### Recording the Right Things to Preserve

A solid characterization test suite typically checks:

- Return values or public state after operations.
- Output values, messages, or generated data.
- Meaningful external effects, such as a request being sent once.
- Edge cases and error handling.
- Operation order when ordering is part of a protocol or business rule.

Do not snapshot raw logs containing timestamps, random request IDs, or internal details and force the new version to emit identical strings. Normalize volatile data and assert only what matters to callers.

## Keeping the Observable API While Splitting Both Dimensions

One way to reduce risk is preserving a public contract callers already know while changing the implementation underneath. For instance, callers need `powerOn`, `powerOff`, `volumeUp`, `mute`, `isPoweredOn`, and `volume`. These operations can be expressed as an application interface:

```
interface RemoteOperations {
    void powerOn();
    void powerOff();
    void volumeUp();
    void volumeDown();
    void mute();
    boolean isPoweredOn();
    int volume();
}
```

Before refactoring, the combined control classes can expose that API. After refactoring, `AdvancedRemoteControl` implements the same interface while delegating device operations through `Device`. As a result, regression tests can run against the public API without knowing how the internal structure changed.

You do not always need to add a `RemoteOperations` interface in production. If the existing API is already clean and can be preserved directly by the new Abstraction class, use that API directly. The key idea is maintaining a stable observation point to compare behavior before and after.

## Java Example After Refactoring: Device-Control Bridge

In this example, `RemoteControl` holds shared control rules; `Device` is the Implementor; `Television` and `Radio` are Concrete Implementors. `AdvancedRemoteControl` adds muting behavior.

```java
import java.util.Objects;

// Implementor: shared behavioral contract for devices.
interface Device {
    void powerOn();
    void powerOff();
    boolean isPoweredOn();
    int volume();
    void setVolume(int level);
}

// Abstraction: holds the Implementor via composition.
abstract class RemoteControl implements RemoteOperations {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = Objects.requireNonNull(device, "device");
    }

    @Override
    public final void powerOn() {
        device.powerOn();
    }

    @Override
    public final void powerOff() {
        device.powerOff();
    }

    @Override
    public final boolean isPoweredOn() {
        return device.isPoweredOn();
    }

    @Override
    public final int volume() {
        return device.volume();
    }

    @Override
    public final void volumeUp() {
        device.setVolume(Math.min(100, device.volume() + 10));
    }

    @Override
    public final void volumeDown() {
        device.setVolume(Math.max(0, device.volume() - 10));
    }

    protected final void setVolume(int level) {
        device.setVolume(level);
    }
}

// Refined Abstraction: adds mute operation.
final class AdvancedRemoteControl extends RemoteControl {
    AdvancedRemoteControl(Device device) {
        super(device);
    }

    @Override
    public void mute() {
        setVolume(0);
    }
}

// Concrete Implementor: device state model used in this example.
abstract class StatefulDevice implements Device {
    private boolean poweredOn;
    private int volume = 20;

    @Override
    public final void powerOn() {
        if (!poweredOn) {
            activate();
            poweredOn = true;
        }
    }

    @Override
    public final void powerOff() {
        if (poweredOn) {
            deactivate();
            poweredOn = false;
        }
    }

    @Override
    public final boolean isPoweredOn() {
        return poweredOn;
    }

    @Override
    public final int volume() {
        return volume;
    }

    @Override
    public final void setVolume(int level) {
        if (level < 0 || level > 100) {
            throw new IllegalArgumentException(
                    "Volume must be between 0 and 100");
        }
        applyVolume(level);
        volume = level;
    }

    protected abstract void activate();
    protected abstract void deactivate();
    protected abstract void applyVolume(int level);
}

final class Television extends StatefulDevice {
    @Override
    protected void activate() {
        System.out.println("TV on");
    }

    @Override
    protected void deactivate() {
        System.out.println("TV off");
    }

    @Override
    protected void applyVolume(int level) {
        System.out.println("TV volume set to " + level);
    }
}

final class Radio extends StatefulDevice {
    @Override
    protected void activate() {
        System.out.println("Radio on");
    }

    @Override
    protected void deactivate() {
        System.out.println("Radio off");
    }

    @Override
    protected void applyVolume(int level) {
        System.out.println("Radio volume set to " + level);
    }
}
```

`RemoteOperations` in the snippet is the application contract described earlier. In the same source set, place this interface alongside the classes above or import it from the existing API package.

`StatefulDevice` simulates shared state to keep the example concise. In a real system, Concrete Implementors may call SDKs, network protocols, or hardware. Those details do not alter the public expectations verified by the regression suite.

## Shared Regression Suite Across Multiple Devices

After refactoring, the same set of expectations should run against each supported Concrete Implementor. JUnit 5 `@ParameterizedTest` and `@MethodSource` let you supply factories creating TV and Radio for every scenario.

The example below checks observable behaviors through `RemoteOperations`. It does not assert which fields the remote must contain, which class the device must inherit from, or what exact log format the backend must print.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.stream.Stream;
import java.util.function.Supplier;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

class RemoteControlRegressionTest {

    static Stream<Arguments> supportedDevices() {
        return Stream.of(
                Arguments.of("Television",
                        (Supplier<Device>) Television::new),
                Arguments.of("Radio",
                        (Supplier<Device>) Radio::new)
        );
    }

    private RemoteOperations createRemote(Supplier<Device> factory) {
        return new AdvancedRemoteControl(factory.get());
    }

    @ParameterizedTest(name = "{0}: initial state and power on/off")
    @MethodSource("supportedDevices")
    void preservesPowerBehavior(
            String deviceName,
            Supplier<Device> factory) {

        RemoteOperations remote = createRemote(factory);

        assertFalse(remote.isPoweredOn());
        assertEquals(20, remote.volume());

        remote.powerOn();
        assertTrue(remote.isPoweredOn());

        remote.powerOff();
        assertFalse(remote.isPoweredOn());
    }

    @ParameterizedTest(name = "{0}: increases volume per legacy rule")
    @MethodSource("supportedDevices")
    void preservesVolumeIncreaseAndUpperBound(
            String deviceName,
            Supplier<Device> factory) {

        RemoteOperations remote = createRemote(factory);

        Device midrangeDevice = factory.get();
        midrangeDevice.setVolume(40);
        RemoteOperations midrangeRemote =
                new AdvancedRemoteControl(midrangeDevice);
        midrangeRemote.volumeUp();
        assertEquals(50, midrangeRemote.volume());

        remote.volumeUp();
        assertEquals(30, remote.volume());

        Device device = factory.get();
        device.setVolume(95);
        RemoteOperations boundaryRemote =
                new AdvancedRemoteControl(device);

        boundaryRemote.volumeUp();

        assertEquals(100, boundaryRemote.volume());
    }

    @ParameterizedTest(name = "{0}: volume decrease does not go below 0")
    @MethodSource("supportedDevices")
    void preservesVolumeDecreaseAndLowerBound(
            String deviceName,
            Supplier<Device> factory) {

        Device device = factory.get();
        device.setVolume(5);
        RemoteOperations remote = new AdvancedRemoteControl(device);

        remote.volumeDown();

        assertEquals(0, remote.volume());
    }

    @ParameterizedTest(name = "{0}: muting keeps power on")
    @MethodSource("supportedDevices")
    void mutePreservesPowerState(
            String deviceName,
            Supplier<Device> factory) {

        RemoteOperations remote = createRemote(factory);
        remote.powerOn();

        remote.mute();

        assertEquals(0, remote.volume());
        assertTrue(remote.isPoweredOn());
    }

    @ParameterizedTest(name = "{0}: powering off preserves volume")
    @MethodSource("supportedDevices")
    void powerOffDoesNotResetVolume(
            String deviceName,
            Supplier<Device> factory) {

        Device device = factory.get();
        device.setVolume(35);
        RemoteOperations remote = new AdvancedRemoteControl(device);

        remote.powerOn();
        remote.powerOff();

        assertFalse(remote.isPoweredOn());
        assertEquals(35, remote.volume());
    }
}
```

These tests apply the exact same expectations to TV and Radio. When a new Concrete Implementor is added, simply register its factory in `supportedDevices()` to re-run the shared suite, provided that device truly supports the entire `Device` contract.

Each call to `factory.get()` constructs a fresh device. The `powerOffDoesNotResetVolume` test intentionally sets volume before creating the remote to confirm that powering off does not discard volume state. In a real project, fixture helper methods can make setup even more concise.

## Testing Edge Cases and Errors

Regression testing is not limited to happy paths. Structural changes can alter call ordering or how errors propagate. Capture meaningful edge cases before refactoring and keep them in the post-refactoring suite.

For instance, the `Device.setVolume()` contract rejects values outside 0–100 and leaves the current volume unchanged on bad input. This can be verified directly on each Concrete Implementor:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.stream.Stream;
import java.util.function.Supplier;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

class DeviceContractRegressionTest {

    static Stream<Arguments> devices() {
        return Stream.of(
                Arguments.of("Television",
                        (Supplier<Device>) Television::new),
                Arguments.of("Radio",
                        (Supplier<Device>) Radio::new)
        );
    }

    @ParameterizedTest
    @MethodSource("devices")
    void invalidVolumeDoesNotChangePreviousValue(
            String deviceName,
            Supplier<Device> factory) {

        Device device = factory.get();
        device.setVolume(45);

        assertThrows(
                IllegalArgumentException.class,
                () -> device.setVolume(101));

        assertEquals(45, device.volume());
    }

    @ParameterizedTest
    @MethodSource("devices")
    void lowerAndUpperBoundsRemainValid(
            String deviceName,
            Supplier<Device> factory) {

        Device device = factory.get();

        assertDoesNotThrow(() -> device.setVolume(0));
        assertEquals(0, device.volume());

        assertDoesNotThrow(() -> device.setVolume(100));
        assertEquals(100, device.volume());
    }
}
```

This contract suite tests Concrete Implementors directly. It complements the Abstraction regression suite: Abstraction tests verify how remotes use the contract; contract tests verify each device implements the contract properly.

If a backend operation can fail due to lost connectivity, add failing test doubles or an appropriate integration environment. Document the exact post-failure state guaranteed by the contract. Never assume every error leaves device state untouched if hardware cannot guarantee that.

## Comparing Results Before and After Refactoring

During a refactoring effort, the regression suite can run at two points in time:

1. **Before refactoring:** run against the old combined classes, record results, and save the characterization tests.
2. **After refactoring:** re-run the exact same expectations against the new Bridge classes and supported variant pairs.

Results can be summarized in a table:

| Behavior | Old Version | Bridge Version | Regression Passes When |
|---|---|---|---|
| Power on device | `isPoweredOn() = true` | `isPoweredOn() = true` | Public state matches |
| Power off device | `isPoweredOn() = false` | `isPoweredOn() = false` | Public state matches |
| Increase volume from 40 | 50 | 50 | Final value matches |
| Increase volume from 95 | 100 | 100 | Does not exceed limit |
| Mute | 0, power unchanged | 0, power unchanged | Volume and power match expectations |
| Power off at volume 35 | Volume stays 35 | Volume stays 35 | Unrelated state is not lost |

If a result differs, do not rush to change the assertion to make the test pass. First determine whether the difference is a refactoring bug or an approved business change. If it is a bug, fix the implementation; if it is an intentional change, update the specification and test expectations in the same reviewed change.

## Avoiding Regression Tests Tied to Legacy Structure

Some legacy tests may inspect internal details of combined classes. For example, a test might assert that an instance is `BasicRemoteTV`, or verify a private method was invoked. Those assertions do not describe behavior callers rely on.

After refactoring to Bridge, review every assertion:

- Keep assertions on power state, volume, return values, errors, and external effects.
- Replace assertions on concrete class names with assertions on public APIs or outcomes.
- Assert call counts and ordering only when they are required guarantees.
- Never require the Abstraction to invoke a specific Concrete Implementor.
- Never treat checking the new inheritance hierarchy as a substitute for behavioral testing.

Structural tests can be useful in certain architectural checks, yet they do not replace regression tests. The main goal of this lesson is proving users still observe the right behavior after the internal structure changes.

## Separating Regression Tests, Contract Tests, and Integration Tests

These three test types often appear together in a Bridge refactoring, yet they answer different questions:

| Test Type | Question to Answer | Example |
|---|---|---|
| Regression test | Does legacy behavior still hold after refactoring? | `mute()` still sets volume to 0 and keeps power on |
| Contract test | Do all Concrete Implementors obey the same contract? | Both TV and Radio accept volume 0–100 |
| Integration test | Are components wired and communicating properly in a real environment? | Remote calls the right device through the real SDK or connection |

Regression tests can use fakes to isolate the Abstraction. Contract tests run the same expectations on each Implementor. Integration tests must verify critical real paths—such as configuration picking the right device, connectivity working, and backend errors mapping properly.

Do not turn every test into an integration test. Keeping most calculation and coordination rules in unit tests gives fast feedback; reserve integration tests for boundaries with real technical risk.

## Workflow During a Refactoring Effort

You can follow this sequence:

1. **List public behaviors.** Record operations, state, boundary values, and errors observable by callers.
2. **Write characterization tests.** Run them against the legacy version and confirm expectations against product requirements.
3. **Extract the Implementor.** Create a small contract and Concrete Implementors, keeping compatibility paths if callers have not migrated yet.
4. **Extract the Abstraction.** Move control rules into the Abstraction and Refined Abstractions, connecting the Implementor via composition.
5. **Re-run the regression suite.** Apply the same expectations to the new Bridge and each supported pair.
6. **Run contract tests.** Verify all Concrete Implementors obey preconditions, postconditions, and invariants.
7. **Run necessary integration tests.** Check wiring, configuration, and backend communication.
8. **Review discrepancies.** Distinguish refactoring bugs from intentional business changes; update expectations only upon an explicit decision.
9. **Remove legacy combined classes.** Delete them only after callers have migrated and compatibility APIs are no longer needed.

At each step, keep changes small and run the relevant test suite. If a step breaks the regression suite, isolate the change just made before moving forward.

## Key Takeaways

Regression testing after a Bridge refactoring must verify that behavior observable by callers remains intact when moving from combined classes to separate Abstraction and Implementor hierarchies. Capture a baseline before refactoring, preserve public expectations, and run the same test suite across supported Concrete Implementors. Regression tests verify legacy behavior, contract tests verify each implementation obeys the contract, and integration tests verify components work together.
