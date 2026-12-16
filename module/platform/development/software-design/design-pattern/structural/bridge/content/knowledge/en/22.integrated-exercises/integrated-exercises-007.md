# Java Review Checklist for Contracts, Composition, Compatibility, Lifecycle, and Testability

## Learning objectives

After this lesson, you will be able to:
- Review a Bridge design using verifiable criteria.
- Evaluate an Implementor contract on preconditions, postconditions, invariants, data units, and errors.
- Verify that the Abstraction holds the Implementor via composition and depends only on the required contract type.
- Evaluate substitutability of Concrete Implementors and supported capabilities.
- Verify ownership, lifecycle, thread safety, and implementation swapping.
- Select appropriate unit tests, contract tests, and integration tests.

## Using the checklist in code reviews

Bridge separates two dimensions of variation: Abstraction describes high-level behavior used by clients; Implementor describes primitive operations needed by Abstraction. Both sides are connected via composition. In Java, Abstraction holds an interface-typed reference; Refined Abstraction extends behavior; Concrete Implementor provides concrete execution.

A good review must answer two questions:

1. **Are the boundaries right?** Business logic belongs to Abstraction; technology details belong to Concrete Implementor; the contract is clear enough that implementations are substitutable.
2. **Do the boundaries operate safely?** Objects are created and owned in the right place; configuration picks valid pairs; errors and state are handled; both sides can be tested independently.

Ask for concrete evidence in constructors, interfaces, implementations, factories, tests, and configuration. Do not mark a criterion as passed merely because class names resemble pattern roles.

## Overview checklist

| Review area | Core question | Warning signs to review |
|---|---|---|
| Implementor contract | Are semantics, data ranges, and error rules clear? | Overly broad interface, inconsistent units, or dummy methods |
| Composition | Does Abstraction receive its dependency via constructor? | Instantiating Concrete Implementor directly or querying a service locator |
| Compatibility | Can every Concrete Implementor be substituted under the same contract? | Implementations ignoring operations or tightening preconditions |
| Capability | Does Abstraction require only the capabilities it actually uses? | Forcing every device to implement unsupported operations |
| Wiring | Does the composition root validate and build valid combinations? | Backend selection scattered throughout business logic |
| Lifecycle | Who owns, shares, closes, and swaps implementations? | Closing borrowed dependencies or sharing unsafe mutable state |
| Testability | Can Abstraction be tested with fakes and Implementor with contract tests? | Tests requiring real hardware for every unit rule |
| Extensibility | Does adding one dimension force modifying the other? | Every combination requires a new combined class |

## 1. Reviewing the Implementor contract

Implementor is the boundary Abstraction relies upon. The interface should describe operations at a level stable enough for multiple Concrete Implementors to carry out with the same semantics.

Using the device-control example, the core contract and volume capability can be separated:

```java
interface Device {
    void powerOn();
    void powerOff();
    boolean isPoweredOn();
}

interface VolumeDevice extends Device {
    int volume();
    void setVolume(int level);
}
```

When reviewing, do not inspect only method signatures. Look for documentation or tests specifying:

- **Preconditions:** what is the valid input range? For example, `setVolume(level)` accepts integers from 0 to 100.
- **Postconditions:** if the method returns normally, what must the observable state be? After `setVolume(40)`, `volume()` returns 40.
- **Invariants:** what state must always hold? For example, volume always remains within 0–100.
- **State semantics:** is calling `powerOn()` twice allowed? Does `powerOff()` preserve volume?
- **Error rules:** how are invalid inputs, disconnected devices, or unavailable operations represented?
- **Units and data ranges:** is volume a percentage or raw device value; is distance in meters or pixels; is duration in seconds or milliseconds?

Do not let one implementation interpret `volume()` as a 0–100 percentage while another returns a raw 0–30 level. If each device has a different physical range, Concrete Implementor must map to the shared logical range and convert back when sending commands.

### Signs of an overly broad contract

A `Device` interface containing `setVolume`, `setChannel`, `setFocus`, `startRecording`, and `setTemperature` can force many devices to provide meaningless methods. Avoid implementations like:

```java
@Override
public void setFocus(int level) {
    // Speakers do not have focus.
}
```

A no-op method misleads callers into thinking the operation succeeded. Throwing `UnsupportedOperationException` on every call is also a sign the contract demands the wrong capability. Split small capabilities such as `VolumeDevice`, `ChannelDevice`, and `FocusDevice`; Abstraction accepts only the type it needs.

## 2. Reviewing composition and dependency direction

Abstraction should receive Implementor via constructor. The dependency field is usually `private final`, and the constructor rejects `null`. That makes the relationship explicit at object creation and prevents unexpected dependency mutation.

```java
import java.util.Objects;

abstract class RemoteControl<D extends Device> {
    private final D device;

    protected RemoteControl(D device) {
        this.device = Objects.requireNonNull(device, "device");
    }

    public final void powerOn() {
        device.powerOn();
    }

    public final void powerOff() {
        device.powerOff();
    }

    protected final D device() {
        return device;
    }
}

final class BasicRemoteControl extends RemoteControl<Device> {
    BasicRemoteControl(Device device) {
        super(device);
    }
}

final class VolumeRemoteControl extends RemoteControl<VolumeDevice> {
    VolumeRemoteControl(VolumeDevice device) {
        super(device);
    }

    public void volumeUp() {
        VolumeDevice target = device();
        target.setVolume(Math.min(100, target.volume() + 10));
    }

    public void mute() {
        device().setVolume(0);
    }
}
```

Generics ensure `VolumeRemoteControl` accepts only `VolumeDevice`. A Projector without volume capability cannot be passed to the constructor if it implements only `Device`. The constraint is expressed in the type system rather than waiting until runtime to check concrete classes.

During review, look for these signs:

- Does Abstraction instantiate `new Television()` or `new Radio()` internally?
- Does Abstraction import vendor SDKs or concrete vendor classes?
- Are there branches inspecting device classes to pick specific behavior?
- Is the dependency passed via constructor or fetched from static fields/service locators?
- Can the dependency field be arbitrarily reassigned after initialization?
- Do Refined Abstractions collaborate through the contract or interact directly with backend APIs?

An Abstraction calling only interface methods is a good sign. If it has to know class names or internal backend structure, the Bridge boundary is leaky.

## 3. Reviewing substitutability of Concrete Implementors

Every Concrete Implementor implementing the same contract must behave compatibly. This relates directly to the Liskov Substitution Principle: callers using the abstract type must continue to work when one implementation is replaced with another.

Suppose the `VolumeDevice` contract specifies:

- Valid volume lies in the range 0–100.
- `setVolume(x)` with a valid value updates the logical volume level to `x`.
- Reading `volume()` after updating returns the logical value that was set.
- Out-of-range inputs are rejected with the specified error and do not modify logical state if rejected prior to sending a command.

If TV meets these rules while Radio accepts only 0–30 and returns raw hardware levels, Radio is not yet compatible. It needs to translate between the logical range and the physical range inside the Concrete Implementor.

Review failure cases as well. With networked devices, a command might reach the device while the response is lost. In that case, it is not always possible to guarantee physical state did not change. Contracts need to distinguish input validation errors (which can be rejected before acting) from communication errors whose outcome may be indeterminate.

### Compatibility checklist

- [ ] Every implementation satisfies the same preconditions.
- [ ] No implementation requires stricter inputs than the shared contract.
- [ ] Each implementation's postconditions satisfy what Abstraction relies on.
- [ ] Invariants are preserved after successful operations.
- [ ] Units, data ranges, and rounding rules are consistent.
- [ ] Errors are represented per contract; not swallowed or faking success.
- [ ] Unsupported operations are separated into distinct capabilities.
- [ ] Contract tests run against every Concrete Implementor.

## 4. Reviewing composition root and combination compatibility

The composition root is where concrete objects are created and both dimensions are wired together. Abstraction should not read configuration or pick backends itself. Factories or DI containers can help, provided one place is responsible for validating legal combinations.

If `VolumeRemoteControl` requires `VolumeDevice`, the factory should construct it only from devices possessing this capability. Do not construct an arbitrary `Device` and cast it at call sites.

```java
final class RemoteFactory {
    private RemoteFactory() {}

    static RemoteControl<?> create(
            String remoteType,
            String deviceType) {

        if (remoteType == null || deviceType == null) {
            throw new IllegalArgumentException(
                    "Missing remote.type or device.type");
        }

        String remote = remoteType.trim().toLowerCase(
                java.util.Locale.ROOT);
        String device = deviceType.trim().toLowerCase(
                java.util.Locale.ROOT);

        switch (remote) {
            case "basic":
                return new BasicRemoteControl(createDevice(device));
            case "volume":
                return new VolumeRemoteControl(createVolumeDevice(device));
            default:
                throw new IllegalArgumentException(
                        "Unsupported remote: " + remoteType);
        }
    }

    private static Device createDevice(String type) {
        switch (type) {
            case "tv": return new Television();
            case "projector": return new Projector();
            default:
                throw new IllegalArgumentException(
                        "Unsupported device: " + type);
        }
    }

    private static VolumeDevice createVolumeDevice(String type) {
        switch (type) {
            case "tv": return new Television();
            default:
                throw new IllegalArgumentException(
                        "Device does not support volume: " + type);
        }
    }
}
```

This is an example of checking combinations at the initialization boundary. In a real project, `Television` and `Projector` need to implement the corresponding interfaces. If the device list comes from plugins, a registry needs to declare supported capabilities and validate before assembly.

When reviewing, check:

- Are missing or unrecognized configuration values rejected clearly?
- Are incompatible combinations blocked before entering business logic?
- Is there an unintended fallback backend when configuration is invalid?
- Is backend selection duplicated across multiple services?
- Are secrets or credentials logged when initialization fails?
- Do factory tests cover both valid and invalid combinations?

## 5. Reviewing lifecycle, ownership, and thread safety

Composition defines which object holds a reference to which, but does not by itself decide resource ownership. A `Device` may be a pure in-memory object or a wrapper holding a socket, serial port, SDK session, or hardware handle.

The review must clarify:

**Who creates?** Does the composition root, factory, or container create the Concrete Implementor?

**Who owns?** If Remote receives an externally created Device, Remote usually only borrows the dependency. Do not arbitrarily close it when Remote finishes if ownership belongs to the composition root.

**Who closes?** The component owning the resource must call `close()` at the right time. A dependency needing cleanup can be modeled via a dedicated lifecycle capability:

```java
interface ManagedDevice extends Device, AutoCloseable {
    @Override
    void close();
}
```

A Remote does not necessarily close Device. If the composition root creates and owns it, the root can use `try-with-resources` or container lifecycle hooks to release it. If Remote creates and owns the dependency itself, ownership must be explicit in the API and documentation.

**What is the scope?** Singleton, per-session, or per-operation? A physical device usually should not be opened repeatedly at random; user state should not be shared across sessions if it is private.

**Is it thread-safe?** Multiple Remotes may share one Device. If two threads concurrently change volume or power state, synchronization or sharing limits must be specified.

**How are implementations swapped?** If hot-swapping is needed, construct and validate the new object before swapping, define how in-flight calls are handled, transfer state if necessary, and close the old implementation once it is no longer in use. Do not add a backend-swapping setter without specifying state and ownership rules.

### Warning signs to review

- Remote closes a Device created by the caller while still in use elsewhere.
- A singleton with session state is shared across multiple users.
- A factory opens a new connection for every operation even though the backend is designed for reuse.
- Swapping backends loses volume, power state, or active sessions without rules.
- `close()` can run while another request is using the device.
- Resources leak when partial initialization fails.

## 6. Reviewing testability

A Bridge design is easy to test when Abstraction receives its dependency via constructor and the Implementor contract is small and clear. Fakes or stubs can then be written without real hardware.

```java
final class FakeVolumeDevice implements VolumeDevice {
    private boolean poweredOn;
    private int volume = 20;

    @Override
    public void powerOn() {
        poweredOn = true;
    }

    @Override
    public void powerOff() {
        poweredOn = false;
    }

    @Override
    public boolean isPoweredOn() {
        return poweredOn;
    }

    @Override
    public int volume() {
        return volume;
    }

    @Override
    public void setVolume(int level) {
        if (level < 0 || level > 100) {
            throw new IllegalArgumentException("Invalid volume");
        }
        volume = level;
    }
}
```

With this fake, tests can verify Abstraction's `volumeUp()` and `mute()` logic. There is no need to power on a real TV or initialize a vendor SDK.

A test suite should be organized by responsibility:

| Test level | Target | Evidence |
|---|---|---|
| Abstraction unit tests | Remote with fake/stub | Step-up/down rules, muting, delegation, error handling |
| Contract tests | Each Concrete Implementor | Shared input range, postconditions, invariants, and errors |
| Factory/wiring tests | Composition root or factory | Constructs right pairs and rejects invalid configuration |
| Integration tests | Real Abstraction–Implementor pairs | SDK, protocol, connectivity, timeouts, and lifecycle work properly |

### JUnit 5 example for Abstraction

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class VolumeRemoteControlTest {

    @Test
    void volumeUpIncreasesByTen() {
        FakeVolumeDevice fake = new FakeVolumeDevice();
        VolumeRemoteControl remote = new VolumeRemoteControl(fake);

        remote.volumeUp();

        assertEquals(30, fake.volume());
    }

    @Test
    void volumeUpDoesNotExceedOneHundred() {
        FakeVolumeDevice fake = new FakeVolumeDevice();
        fake.setVolume(95);
        VolumeRemoteControl remote = new VolumeRemoteControl(fake);

        remote.volumeUp();

        assertEquals(100, fake.volume());
    }

    @Test
    void muteDoesNotTurnDeviceOff() {
        FakeVolumeDevice fake = new FakeVolumeDevice();
        VolumeRemoteControl remote = new VolumeRemoteControl(fake);
        remote.powerOn();

        remote.mute();

        assertEquals(0, fake.volume());
        assertTrue(fake.isPoweredOn());
    }
}
```

In review, check that tests verify observable behavior rather than private structure. Tests should not require Abstraction to have a specifically named field or invoke one specific Concrete Implementor. If tests have to boot a real device for a simple calculation, the dependency boundary may be poorly expressed.

## 7. Reviewing extensibility and changeability

Bridge proves its value when adding a variant on one dimension does not force recreating every combination with the other dimension. Try posing two hypothetical changes:

- **Add Abstraction:** add `VoiceRemoteControl`. Do `Television`, `Radio`, or existing renderers have to be modified?
- **Add Implementor:** add `SmartSpeaker`. Do we have to create `BasicRemoteSmartSpeaker` and `AdvancedRemoteSmartSpeaker`, or simply implement the matching contract?

If every combination still needs a dedicated class, the two dimensions may still be coupled. If adding a method to Implementor forces all backends to update, check whether that operation truly belongs to the core contract or should be a separate capability.

Not every interface needs immediate extension. Do not introduce abstractions for hypothetical possibilities without real demand. Bridge clarifies real axes of change; it is not an excuse to build a hierarchy for every option that might ever appear in the future.

## 8. Example review of a change

Suppose a pull request adds `Projector` and `FocusRemoteControl`. When reviewing, follow this sequence:

1. **Contract:** does `FocusDevice` specify focus range, units, and read-back result?
2. **Composition:** does `FocusRemoteControl` receive `FocusDevice` via constructor?
3. **Compatibility:** does `Projector` satisfy the contract without pretending to support unrelated capabilities?
4. **Wiring:** does the factory allow pairing Focus Remote with Projector and reject pairing with Speaker?
5. **Lifecycle:** who owns the projector connection, who closes it, and can it be shared across sessions?
6. **Testability:** is there a fake `FocusDevice` to test focus step-up/down rules?
7. **Regression:** do existing Remotes preserve their behavior after the extension?

A helpful review comment must cite evidence and impact, for example: "`FocusRemoteControl` currently accepts `Device` and then checks concrete device classes. Change the constructor to `FocusDevice` so the contract expresses the required capability and the factory can validate combinations before construction." Such feedback states the cause, risk, and concrete fix.

## Detailed checklist for pull requests

You can copy the following list into a review of a Bridge change:

### Contract

- [ ] Implementor contains only operations with shared semantics.
- [ ] Preconditions, postconditions, invariants, and error rules are documented.
- [ ] Units and data ranges are consistent across implementations.
- [ ] Optional capabilities are separated out.
- [ ] No dummy methods, no-ops, or unspecified errors exist.

### Composition and wiring

- [ ] Abstraction receives Implementor via constructor.
- [ ] Dependency is stored in a `private final` field where appropriate.
- [ ] Abstraction does not instantiate Concrete Implementors.
- [ ] No concrete class inspection is used to compensate for a weak contract.
- [ ] Composition root or factory selects and validates combinations.
- [ ] Missing or invalid configuration produces clear errors.

### Compatibility

- [ ] Every Concrete Implementor satisfies the same contract.
- [ ] No implementation tightens preconditions.
- [ ] State and postconditions are consistently observable.
- [ ] Hardware errors and input validation errors are appropriately distinguished.
- [ ] Unsupported combinations are rejected at the initialization boundary.

### Lifecycle

- [ ] Ownership of each dependency is explicitly defined.
- [ ] Scope matches state and resource characteristics.
- [ ] Resources are closed by the owning component.
- [ ] Thread safety and state sharing are addressed.
- [ ] Swapping implementations has rules for state, in-flight requests, and cleanup.

### Testing

- [ ] Abstraction unit tests use fakes or stubs.
- [ ] Contract tests run against each Concrete Implementor.
- [ ] Factory/wiring tests cover valid and invalid pairs.
- [ ] Integration tests verify critical external boundaries.
- [ ] Regression tests protect public behavior.
- [ ] Tests do not unnecessarily depend on concrete classes or private details.

### Extensibility

- [ ] Adding a Refined Abstraction does not force modifying existing Concrete Implementors.
- [ ] Adding a Concrete Implementor does not force creating combined classes for every Abstraction.
- [ ] Contract changes are evaluated for impact on all implementations.
- [ ] No extra abstraction layer is created without a real axis of variation.

## Key takeaways

A good Bridge review examines both design and operational safety. The Implementor contract must have clear semantics and Concrete Implementors must be substitutable. Abstraction receives dependencies via composition; the composition root handles wiring and compatibility validation. Ownership, lifecycle, thread safety, and implementation swapping must be specified. Fakes/stubs enable testing Abstraction, contract tests verify each Implementor, and integration tests validate real pairs. A checklist has value only when each item is evaluated with concrete evidence in code and tests.
