# Validating input parameters and keeping the implementation reference final when appropriate

In Bridge, the **Abstraction** side holds a reference to the **Implementor** to delegate underlying operations. When writing Java, two small decisions directly affect the reliability of this link: validating data right at the input boundary and deciding whether the implementation reference needs to change after initialization.

If a remote is created with a `null` `Device`, the failure surfaces late when the user presses a button. If a remote stays bound to a single device throughout its lifecycle, a `final` field expresses that constraint precisely and prevents accidental reference replacement. If the product requires re-pairing the remote with another device at runtime, the reference can be mutable, but the replacement operation needs input validation and clear synchronization rules.

This lesson presents how to validate constructors and method parameters, distinguish rejected data from bounded operations, keep the `Device` reference `final`, and choose a reconnectable design when requirements genuinely call for it.

## 1. Validate inputs at the data-entry boundary

An object should be created in a valid state. With Bridge, the abstraction constructor is where the `Implementor` dependency arrives, so the reference must be validated at initialization.

~~~java
import java.util.Objects;

abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = Objects.requireNonNull(device, "device");
    }
}
~~~

`Objects.requireNonNull` throws `NullPointerException` right in the constructor if the caller passes `null`. The `"device"` message helps identify which parameter is missing. Thanks to early validation, every constructed `RemoteControl` has a valid `Device` object under the type contract.

This is how required dependencies should be checked. If a parameter is truly allowed to be absent, represent that explicitly with a state type or separate API. Do not use `null` as an implicit default if the object cannot function without the dependency.

### Choosing the right exception

| Case | Common handling | Reason |
|---|---|---|
| Required dependency is `null` | `Objects.requireNonNull` | The object cannot be properly constructed without the dependency |
| Parameter is out of valid domain | `IllegalArgumentException` | Caller provided invalid data |
| Internal state or result violates contract | `IllegalStateException` | The object or implementation failed to satisfy committed conditions |
| Backend encounters technical error | Contract exception, preserving the cause | Prevent the abstraction from depending on backend-specific exceptions |

Do not use `assert` to validate public inputs. Assertions can be disabled when running Java; conditions supplied by callers must be checked with normal runtime logic.

## 2. Validate parameters according to the contract

Each method should clearly define its accepted value range. For example, the `Device` contract may specify volume from 0 to 100:

~~~java
interface Device {
    void powerOn();
    void powerOff();
    boolean isOn();
    int getVolume();

    // Values outside 0..100 must be rejected.
    void setVolume(int volume);
}
~~~

A shared helper function can validate the range:

~~~java
final class VolumeRange {
    private VolumeRange() {
    }

    static int requireValid(int volume) {
        if (volume < 0 || volume > 100) {
            throw new IllegalArgumentException(
                    "volume must be between 0 and 100"
            );
        }
        return volume;
    }
}
~~~

ConcreteImplementors invoke this helper in their constructor or methods accepting volume:

~~~java
final class Tv implements Device {
    private boolean on;
    private int volume;

    Tv(int initialVolume) {
        this.volume = VolumeRange.requireValid(initialVolume);
    }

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
    public int getVolume() {
        return volume;
    }

    @Override
    public void setVolume(int volume) {
        this.volume = VolumeRange.requireValid(volume);
    }
}
~~~

`Tv` rejects an invalid initial volume and also rejects invalid values when a caller invokes `setVolume`. The constructor does not allow a TV to exist with an initial state outside the contract.

Another device implementing the same contract:

~~~java
final class Radio implements Device {
    private boolean on;
    private int volume;

    Radio(int initialVolume) {
        this.volume = VolumeRange.requireValid(initialVolume);
    }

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
    public int getVolume() {
        return volume;
    }

    @Override
    public void setVolume(int volume) {
        this.volume = VolumeRange.requireValid(volume);
    }
}
~~~

Validating in the ConcreteImplementor is crucial because `Device` may be used by multiple abstractions or other clients. Do not assume every call goes through a `RemoteControl` that already checked the input.

## 3. Distinguish data rejection from bounded operations

Validating data does not mean every out-of-bounds value must be rejected at every layer. Consider what the operation means to the user.

- For an API setting a specific value like `setVolume(120)`, the contract may require throwing `IllegalArgumentException`, because the caller requested an invalid state.
- For a volume-up button, users typically expect the volume to stop at the maximum level. The abstraction can clamp the result to 0–100 before calling `Device`.
- For a required parameter like `Device`, there is no valid fallback; the constructor must reject `null`.

For example, the remote can implement a volume step adjustment as follows:

~~~java
protected final void changeVolume(int delta) {
    int current = device.getVolume();
    if (current < 0 || current > 100) {
        throw new IllegalStateException(
                "Device returned a volume outside the contract"
        );
    }
    long requested = (long) current + delta;
    int bounded = (int) Math.max(0L, Math.min(100L, requested));
    device.setVolume(bounded);
}
~~~

Using `long` during addition prevents integer overflow if `delta` is very large. The abstraction then clamps the result to the valid range before sending it to the device. Meanwhile, `Device.setVolume` still rejects invalid data if called directly from elsewhere.

This rule should be clearly documented in the API. Do not silently convert an invalid value when the caller needs to know that the original request was invalid. Clamping fits step-based increment/decrement operations; rejection fits exact value-setting operations.

## 4. Keep the implementation reference final

If a remote is bound to a single device at creation time and has no requirement to reconnect, declare the `Device` reference as `final`:

~~~java
import java.util.Objects;

abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = Objects.requireNonNull(device, "device");
    }

    public final void pressPower() {
        if (device.isOn()) {
            device.powerOff();
        } else {
            device.powerOn();
        }
    }

    protected final void setVolume(int volume) {
        device.setVolume(VolumeRange.requireValid(volume));
    }

    protected final void changeVolume(int delta) {
        int current = device.getVolume();
        if (current < 0 || current > 100) {
            throw new IllegalStateException(
                    "Device returned a volume outside the contract"
            );
        }
        long requested = (long) current + delta;
        int bounded = (int) Math.max(0L, Math.min(100L, requested));
        device.setVolume(bounded);
    }
}

final class BasicRemote extends RemoteControl {
    BasicRemote(Device device) {
        super(device);
    }

    public void volumeUp() {
        changeVolume(10);
    }
}

final class AdvancedRemote extends RemoteControl {
    AdvancedRemote(Device device) {
        super(device);
    }

    public void mute() {
        setVolume(0);
    }
}
~~~

The `device` field is assigned only in the constructor. Once the `RemoteControl` object is created, code inside the class cannot accidentally assign another implementation to this field.

This helps by:

- **Keeping the link stable:** all remote operations go through the same implementation reference.
- **Simplifying reasoning:** no need to check whether the remote is connected after the constructor succeeds.
- **Reducing mutable state:** fewer paths that could put the object into an unintended state.
- **Clarifying intent:** readers know the remote is configured once upon creation.

`final` here applies to the reference. It does not make the `Device` object immutable. The TV can still turn on/off, change volume, and update internal state. The remote simply cannot switch its reference from a TV to a radio after being created.

## 5. Pair remotes with multiple implementations

When the reference is fixed, to use a remote type with another device you create a new remote and pass the desired implementation to the constructor:

~~~java
Device tv = new Tv(20);
Device radio = new Radio(15);

BasicRemote basicForTv = new BasicRemote(tv);
AdvancedRemote advancedForRadio = new AdvancedRemote(radio);

basicForTv.pressPower();
basicForTv.volumeUp();

advancedForRadio.mute();
~~~

`BasicRemote` does not depend on the `Tv` class; `AdvancedRemote` does not depend on the `Radio` class either. Both only accept `Device`. This is the Bridge connection point: the abstraction side can be extended independently, while the implementation side can be swapped with a compatible object at assembly time.

If the application needs to switch devices at runtime, prefer creating a new remote when possible. That keeps each instance with a stable link and keeps configuration changes at the object assembly site.

## 6. When should runtime implementation replacement be allowed?

Some applications need a single remote to connect to multiple devices in response to user actions. In that case, the reference cannot be `final`. A replacement method with input validation can be used:

~~~java
abstract class ReconnectableRemoteControl {
    private Device device;

    protected ReconnectableRemoteControl(Device device) {
        connect(device);
    }

    public final void connect(Device nextDevice) {
        this.device = java.util.Objects.requireNonNull(
                nextDevice,
                "nextDevice"
        );
    }

    protected final Device currentDevice() {
        return device;
    }
}
~~~

This design allows swapping the implementation at runtime. However, it introduces another mutable state: the remote may point to the old or new device depending on when `connect()` is called.

Before choosing this approach, answer:

- Does the user or application genuinely need to switch devices after the remote is created?
- Does a sequence of operations need to be guaranteed to go to the same device?
- Could multiple threads call `connect()` and control operations concurrently?
- Who is responsible for managing the lifecycle of the old and new devices?

If multiple threads can replace and use the reference concurrently, a synchronization policy is needed. `volatile` can ensure threads see the latest reference, but it does not automatically make a read-state-then-toggle sequence atomic. One option is `AtomicReference<Device>` where each operation takes a snapshot of the reference before executing:

~~~java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

final class SwitchableRemote {
    private final AtomicReference<Device> device;

    SwitchableRemote(Device initialDevice) {
        device = new AtomicReference<>(
                Objects.requireNonNull(initialDevice, "initialDevice")
        );
    }

    void connect(Device nextDevice) {
        device.set(Objects.requireNonNull(nextDevice, "nextDevice"));
    }

    void pressPower() {
        Device selected = device.get();
        if (selected.isOn()) {
            selected.powerOff();
        } else {
            selected.powerOn();
        }
    }
}
~~~

The snapshot guarantees that a single `pressPower()` call uses the same reference for both the read and write operations. It does not guarantee that the device's own hardware operations are thread-safe; that still belongs to the `Device` contract and implementation.

Even when the reference is read once, two threads calling `pressPower()` concurrently can still read the same state and then both send the same command. If toggling power must be atomic across multiple threads, operations on the device must be synchronized or an atomic method must be designed in the `Device` contract.

Only introduce synchronization mechanisms when there is an actual multithreading requirement. For a remote configured once, a `final` field is usually simpler and easier to control.

## 7. Where should parameter checks be placed?

There is no need to repeat every check in every method. Place checks at the boundary responsible for enforcing the condition:

| Location | Condition to validate | Example |
|---|---|---|
| Abstraction constructor | Required dependencies | `Device` must not be `null` |
| ConcreteImplementor constructor | Initial configuration and state | Initial volume between 0 and 100 |
| Public methods of Implementor | Parameters callers may pass directly | `setVolume` rejects out-of-range values |
| Value object | Data invariants | Device name or identifier non-empty |
| Backend boundary | Technical errors and technology outputs | Convert `IOException` into a contract exception |

Once a class has validated and enforced its own invariants, inner layers can rely on that contract. For example, `RemoteControl` can assume `Device.getVolume()` always returns a value in 0–100 if that is `Device`'s guarantee. If an implementation returns an out-of-range value, that is a contract violation and should be handled as a state error.

Do not validate only in the abstraction and let a public ConcreteImplementor accept invalid data. A `Device` may be used directly elsewhere without going through a remote.

## 8. Testing validation and reference stability

JUnit 5 can be used to verify the critical conditions:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class RemoteControlValidationTest {
    @Test
    void rejectsNullDevice() {
        assertThrows(
                NullPointerException.class,
                () -> new BasicRemote(null)
        );
    }

    @Test
    void rejectsInvalidInitialVolume() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new Tv(101)
        );
    }

    @Test
    void deviceRejectsInvalidVolume() {
        Device tv = new Tv(20);
        assertThrows(
                IllegalArgumentException.class,
                () -> tv.setVolume(-1)
        );
    }

    @Test
    void volumeUpStopsAtMaximum() {
        Device tv = new Tv(95);
        BasicRemote remote = new BasicRemote(tv);

        remote.volumeUp();

        assertEquals(100, tv.getVolume());
    }
}
~~~

These tests assume `Tv`, `Device`, `BasicRemote`, and `VolumeRange` are in the same package or declared with appropriate visibility. They demonstrate four things: null dependencies are rejected at creation, invalid initial states are rejected, the implementation protects its contract when called directly, and volume-up is clamped according to the control button's meaning.

To test implementation swapping, a `FakeDevice` recording the number of calls to `powerOn`, `powerOff`, and `setVolume` can be used. For a remote with a `final` reference, verify that all operations continue targeting the device passed to the constructor. For a remote with `connect()`, verify that after swapping the device, subsequent operations target the new instance.

## 9. Common design mistakes

**Not validating dependencies in the constructor.** The remote constructs successfully while holding `null`; the error only appears when the user interacts with it. Reject required dependencies immediately upon receipt.

**Using `final` and mistakenly thinking the device is immutable.** `final` prevents reassigning the reference, not mutating the object's state. If device state must be protected, design synchronization and access control separately.

**Leaving the field mutable despite no reconnect requirement.** A mutable reference adds extra state and makes testing behavior more complex. If the device is chosen at initialization, use `final`.

**Clamping all inputs silently.** A command to set volume to 150 may be a data error that should be rejected. Only clamp when the operation's semantics call for it, such as a volume-up button at the maximum threshold.

**Validating only in the abstraction.** ConcreteImplementors must still protect the contract when invoked directly from another client.

**Using `volatile` as a complete synchronization solution.** `volatile` guarantees visibility of the new reference value, but does not make sequences of operations on the device atomic. Choose synchronization mechanisms based on the operation that needs protection.

## 10. Checklist before finalizing Bridge classes

Before finalizing Java code, verify:

1. Constructors reject `null` required dependencies.
2. Each parameter has a clearly described valid range and error-reporting behavior.
3. Value objects and ConcreteImplementors cannot be constructed with invalid initial state.
4. Exact value-setting operations reject out-of-range data.
5. Increment/decrement operations only clamp values when that is the intended API behavior.
6. The Implementor reference is `final` if the implementation does not need to change after creation.
7. If reconnection is needed, the replacement method validates the dependency and has appropriate synchronization rules.
8. `final` is understood as fixing the reference, not making the implementation object immutable.
9. Each ConcreteImplementor still protects the contract when invoked directly.
10. Tests cover null dependencies, out-of-range data, operation clamping, and selecting the right implementation.

When validation and reference lifecycle are clearly defined, Bridge has a reliable link between its two sides. The Abstraction can focus on control behavior, while the Implementor is selected and used under a consistent, easily testable set of rules.
