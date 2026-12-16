# Specifying Preconditions, Postconditions, and Shared Invariants

## Learning Objectives

After this lesson, you will be able to:

- Explain why an Implementor needs a behavioral contract in addition to method signatures.
- Identify preconditions, postconditions, and invariants that every Concrete Implementor must obey.
- Design contracts so implementations can be substituted for one another without altering how the Abstraction behaves.
- Detect when an implementation strengthens preconditions, weakens postconditions, or breaks shared invariants.
- Write a contract test suite that can run across multiple Concrete Implementors.

## What is an Implementor Contract?

In Bridge, the Abstraction invokes operations through an Implementor type. An interface or abstract class declares which methods exist, yet method signatures do not fully describe the behavior a caller is entitled to expect.

For example, a `Device` interface might declare `setVolume(int level)`. Looking only at this signature, a reader does not know what volume levels are valid, whether calling the method while the device is turned off is allowed, what value is stored after a successful call, or whether this operation turns the device on. If each Concrete Implementor interprets it differently, the Abstraction behaves inconsistently depending on which backend or device is plugged in.

An Implementor contract specifies the shared semantics that every implementation must provide. The contract includes:

- **Precondition:** input or state conditions that must hold true before invoking an operation.
- **Postcondition:** what the operation guarantees upon normal completion.
- **Invariant:** state rules that must always be maintained at the points specified by the contract.
- **Frame condition:** which parts of state may change and which parts must remain unchanged.
- **Error semantics:** what error types may occur and what state is guaranteed when an operation fails.

These rules allow the Abstraction to rely on stable behavior rather than knowing the details of each Concrete Implementor.

## Preconditions: every implementation must accept valid inputs

Preconditions define the range of inputs the caller is permitted to supply. Suppose `Device.setVolume(level)` specifies that `level` must fall within 0 to 100. A call with `level = 40` is valid under the contract.

Every Concrete Implementor must accept the entire input domain permitted by the contract. An implementation must not arbitrarily narrow that domain. If `Television` accepts levels 0–100 while `Radio` accepts only 0–80, then a contract-valid call `setVolume(90)` fails when substituting Radio for Television. The Abstraction can no longer safely replace one implementation with another.

An implementation may accept additional inputs outside the shared domain, but callers must not rely on that private extension if it is not guaranteed by the contract. When consistent behavior is needed, keep the input domain shared and explicit.

| Rule | Assessment |
|---|---|
| Contract permits 0–100; every implementation accepts 0–100 | Correct |
| Contract permits 0–100; one implementation accepts only 0–80 | Violation: strengthens precondition |
| Contract permits 0–100; one implementation also accepts 120 | Does not break substitutability, though callers must not assume every implementation accepts 120 |

Preconditions can also involve object state. For example, if the contract specifies that `setVolume` may only be called when the device is turned on, all implementations must enforce the same rule. However, avoid adding state preconditions unless genuinely necessary. Allowing volume adjustments while a device is off generally makes the API easier to use and reduces state checks inside the Abstraction.

## Postconditions: every implementation must fulfill promised outcomes

Postconditions describe what the caller can rely on after a method finishes normally. For `setVolume(40)`, the contract may promise that upon successful return, `volume()` returns 40.

An implementation must not weaken that promise. If `Radio` silently rounds 40 to 35, or merely records the request without ensuring the volume level is updated according to the published semantics, the implementation violates the postcondition.

| Contract guarantee | Implementation behavior | Assessment |
|---|---|---|
| Successful `setVolume(40)` implies `volume()` equals 40 | Returned value is 40 | Correct |
| Successful `setVolume(40)` implies `volume()` equals 40 | Returned value is 35 | Violation: weakens postcondition |
| Successful `powerOff()` implies `isPoweredOn()` is `false` | Device still reports powered on | Violation: fails postcondition |

If real hardware cannot represent every exact volume level, the contract must accurately describe the shared capability. It can define a discrete set of levels, or have the operation return the actual level applied. Do not keep the promise `volume() == requestedLevel` and let one implementation silently return a different result.

Postconditions can also specify that an operation leaves unrelated state unchanged. For example, `setVolume` changes only volume and does not automatically power the device on or off. This is a frame condition, yet it is critical to the Abstraction because it lets operations be composed predictably.

## Shared invariants: state always obeys the rules

An invariant is a condition that must always hold for the state exposed by the contract. For `Device`, we can specify:

- Volume always stays within 0–100.
- Power state has only two values: on or off.
- Reading volume does not alter power state or volume.
- After successful initialization, a device starts with a valid volume level, such as 20.

Shared invariants must make sense for every Concrete Implementor. An implementation may maintain additional private invariants—for example, a TV having an HDMI input state—but the Abstraction must not depend on that private state if it is not part of the shared contract.

Distinguish contract invariants from internal details. A backend may store volume as an integer, floating-point number, register code, or proprietary structure. The contract only requires that the observable value stays within the specified domain. Internal representations do not have to match.

## Java Bridge example: a contract for devices

The example below uses two dimensions of variation: remote control types and device types. `RemoteControl` is the Abstraction, while `Device` is the Implementor. Both Television and Radio must obey the same behavioral contract.

```java
/**
 * Shared contract for a device with power and volume.
 *
 * Invariants:
 * - volume() is always within 0..100.
 * - A newly created instance always has a valid volume.
 *
 * Semantics:
 * - powerOn() and powerOff() are safe to call repeatedly.
 * - setVolume() is allowed whether the device is on or off.
 * - setVolume() does not alter power state.
 */
interface Device {
    /** Upon normal return, isPoweredOn() is true. */
    void powerOn();

    /** Upon normal return, isPoweredOn() is false. */
    void powerOff();

    /** Returns current power state without altering state. */
    boolean isPoweredOn();

    /**
     * Precondition: level is within 0..100.
     * Postcondition on normal return: volume() equals level.
     * Frame condition: power state remains unchanged.
     * If level is outside the valid range, throws IllegalArgumentException and leaves state unchanged.
     */
    void setVolume(int level);

    /** Returns current volume within 0..100. */
    int volume();
}

/**
 * Optional base class for sharing invariant enforcement.
 * Concrete Implementors still supply device-specific actions.
 */
abstract class BaseDevice implements Device {
    private boolean poweredOn;
    private int volume = 20;

    @Override
    public final void powerOn() {
        if (!poweredOn) {
            activateHardware();
            poweredOn = true;
        }
    }

    @Override
    public final void powerOff() {
        if (poweredOn) {
            deactivateHardware();
            poweredOn = false;
        }
    }

    @Override
    public final boolean isPoweredOn() {
        return poweredOn;
    }

    @Override
    public final void setVolume(int level) {
        if (level < 0 || level > 100) {
            throw new IllegalArgumentException("level must be within 0..100");
        }
        applyHardwareVolume(level);
        volume = level;
    }

    @Override
    public final int volume() {
        return volume;
    }

    protected abstract void activateHardware();
    protected abstract void deactivateHardware();
    protected abstract void applyHardwareVolume(int level);
}

final class Television extends BaseDevice {
    @Override
    protected void activateHardware() {
        System.out.println("TV powered on");
    }

    @Override
    protected void deactivateHardware() {
        System.out.println("TV powered off");
    }

    @Override
    protected void applyHardwareVolume(int level) {
        System.out.println("TV set volume to " + level);
    }
}

final class Radio extends BaseDevice {
    @Override
    protected void activateHardware() {
        System.out.println("Radio powered on");
    }

    @Override
    protected void deactivateHardware() {
        System.out.println("Radio powered off");
    }

    @Override
    protected void applyHardwareVolume(int level) {
        System.out.println("Radio set volume to " + level);
    }
}

abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = java.util.Objects.requireNonNull(device);
    }

    public void powerOn() {
        device.powerOn();
    }

    public void powerOff() {
        device.powerOff();
    }

    protected void setVolume(int level) {
        device.setVolume(level);
    }

    public void volumeUp() {
        int next = Math.min(100, device.volume() + 10);
        setVolume(next);
    }
}

final class AdvancedRemoteControl extends RemoteControl {
    AdvancedRemoteControl(Device device) {
        super(device);
    }

    public void mute() {
        setVolume(0);
    }
}
```

In this example, `BaseDevice` is an optional implementation strategy for sharing state and guarding shared invariants. Bridge does not require all Concrete Implementors to inherit from the same base class; they can implement `Device` directly if they need a different structure. What matters is that observable behavior satisfies the contract.

Note that `activateHardware`, `deactivateHardware`, and `applyHardwareVolume` in the example simulate hardware and assume they complete successfully. In a real application, if hardware operations can fail, the contract must specify post-failure state and Concrete Implementors must handle or map errors according to that rule.

## Do not change the contract when adding implementations

Suppose the system initially has only `Television`. Later we add `Radio`, an IoT device, or a simulated device for testing. Adding a new class must not change the meaning of `Device`.

A new implementation must:

1. Accept every input permitted by the contract.
2. Satisfy postconditions upon normal completion.
3. Maintain all shared invariants before and after public operations.
4. Produce no side effects that contradict what the contract promises to preserve.
5. Follow the shared error rules so the Abstraction can handle them consistently.

If a device does not support volume adjustment, do not pretend `setVolume` succeeds and silently ignore the request. You can split out a separate capability such as `VolumeControllable` and provide volume control only to devices that support it. Another option is to design an Implementor contract suited to the set of devices actually needed. Avoid making the Abstraction check concrete classes with `instanceof`.

## Relationship to the Liskov Substitution Principle

The Liskov Substitution Principle (LSP) requires that objects of a subtype can be used wherever the supertype is expected without breaking program correctness. In Bridge, the same idea applies to Concrete Implementors: the Abstraction can use any implementation that adheres to the Implementor contract.

An implementation violates LSP if it strengthens preconditions, weakens postconditions, or breaks invariants relied upon by callers. Matching method signatures alone are insufficient to guarantee substitutability.

For example, if `RemoteControl.volumeUp()` relies on every device accepting level 100, a Radio that accepts at most 80 will cause the Abstraction to behave differently depending on the plugged-in object. The proper fix is to adjust Radio to satisfy the contract, or redesign the contract/capability so limits are expressed explicitly and the Abstraction makes no invalid assumptions.

## Testing the contract across all Concrete Implementors

A contract test suite describes behavior that every implementation must satisfy. The exact same test suite runs against each Concrete Implementor. This catches cases where a new backend has matching signatures yet differs semantically from existing implementations.

Example tests with JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.function.Supplier;
import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;

class DeviceContractTest {
    static Stream<Supplier<Device>> devices() {
        return Stream.of(Television::new, Radio::new);
    }

    @ParameterizedTest
    @MethodSource("devices")
    void volumeMustStayWithinContract(Supplier<Device> factory) {
        Device device = factory.get();
        assertEquals(20, device.volume());

        device.setVolume(40);
        assertEquals(40, device.volume());
        assertFalse(device.isPoweredOn());

        device.setVolume(100);
        assertEquals(100, device.volume());
        assertFalse(device.isPoweredOn());

        assertThrows(IllegalArgumentException.class,
                () -> device.setVolume(101));
        assertEquals(100, device.volume());
    }

    @ParameterizedTest
    @MethodSource("devices")
    void powerOperationsMustBeIdempotent(Supplier<Device> factory) {
        Device device = factory.get();

        device.powerOn();
        device.powerOn();
        assertTrue(device.isPoweredOn());

        device.powerOff();
        device.powerOff();
        assertFalse(device.isPoweredOn());
    }
}
```

The test suite above runs with both TV and Radio. In a real project, the factory can be extended to supply every Concrete Implementor, including fakes or adapters to real hardware. You should also add tests for boundary cases such as 0, 100, initial state, hardware failures, and side effects the contract requires to remain untouched.

Contract tests do not replace backend-specific tests. They verify shared semantics; each Concrete Implementor still needs detailed tests for its own protocol, configuration, and error mapping.

## How to review a contract before adding a backend

Before writing a new Concrete Implementor, answer these questions:

1. What are the valid inputs? Are there value bounds, state prerequisites, or call conditions?
2. On normal return, what is guaranteed to the caller?
3. What state must always remain valid? Are there invariants observable through the public API?
4. What is the operation allowed to modify, and what must it preserve?
5. On failure, what error type is raised and what post-failure state is guaranteed?
6. Is any behavior supported by only some implementations? If so, does it need a separate capability or a different contract?
7. Can the existing contract test suite run on the new implementation without branching on concrete class names?

If the answers depend on whether the object is a TV, Radio, or a specific backend class, revisit the abstraction boundary. A well-designed contract lets calling code operate on shared semantics while backend-specific details stay encapsulated inside the Concrete Implementor.

## Key Takeaways

An Implementor contract defines the preconditions callers must satisfy, the postconditions every implementation must guarantee, the shared invariants to maintain, and the permitted side effects. A Concrete Implementor must never strengthen preconditions, weaken postconditions, or break invariants. When all implementations obey the same contract and pass the same contract test suite, the Abstraction can swap them via composition without knowing which concrete class is in use.
