# Designing High-Cohesion, Low-Coupling Implementor Interfaces

In the **Bridge** pattern, the `Implementor` interface serves as the boundary between the abstraction and how foundational operations are carried out. The Abstraction holds a reference to this interface and delegates necessary work to it. Consequently, the quality of the Implementor contract determines whether the two hierarchies are truly independent or remain tightly coupled together.

A good contract needs **high cohesion**: its methods work together to serve a single clear responsibility. It also needs **low coupling**: it exposes only the stable types and concepts that the Abstraction requires, without pulling concrete classes, frameworks, or platform details across to the other side.

## 1. Role of the Implementor in Bridge

Bridge separates two dimensions of variation:

- **Abstraction** describes the high-level behavior used by the Client.
- **Refined Abstraction** extends or specializes the Abstraction's behavior.
- **Implementor** defines the contract for foundational operations that the Abstraction needs to delegate.
- **Concrete Implementor** implements that contract for a specific device, platform, or mechanism.

For example, `RemoteControl` can operate multiple kinds of devices. The control side needs to know how to turn a device on and off; an advanced remote may additionally need the ability to adjust volume. Television and projector classes implement the capabilities they support.

```mermaid
classDiagram
    class RemoteControl {
        <<Abstraction>>
        -SwitchableDevice device
        +power()
    }
    class AdvancedRemote {
        <<Refined Abstraction>>
        +volumeUp()
        +mute()
    }
    class SwitchableDevice {
        <<Implementor>>
        +isEnabled() boolean
        +enable()
        +disable()
    }
    class AdjustableVolume {
        <<Capability>>
        +volume() int
        +setVolume(int)
    }
    class Tv {
        <<Concrete Implementor>>
    }
    class Projector {
        <<Concrete Implementor>>
    }
    RemoteControl o--> SwitchableDevice
    RemoteControl <|-- AdvancedRemote
    SwitchableDevice <|-- AdjustableVolume
    AdjustableVolume <|.. Tv
    SwitchableDevice <|.. Projector
```

The Abstraction should depend only on the contract it needs. `RemoteControl` does not need to know which library the TV uses to turn on the screen, or which protocol the projector uses to talk to hardware. Those details belong to the Concrete Implementor.

## 2. Start from the Abstraction's needs

Do not design an Implementor by listing every operation a concrete class happens to have. Start by asking: **Which foundational tasks does the Abstraction need to delegate to fulfill its responsibility?**

You can follow this sequence:

1. List the Abstraction's high-level behaviors, such as turning a device on/off, raising volume, or displaying content.
2. Identify which parts are the Abstraction's domain orchestration and which parts must be executed by the platform or device.
3. Turn the foundational work into operations on the Implementor contract.
4. Use common, stable data types to pass parameters and return results.
5. Verify whether every anticipated Concrete Implementor can fulfill the contract with the same meaning.

For example, `RemoteControl.power()` can decide whether to turn on or off based on the current state. The actual state change is delegated through `enable()` or `disable()`. The rule for choosing the action lives in the Abstraction; how the device performs the action lives in the Concrete Implementor.

```java
interface SwitchableDevice {
    boolean isEnabled();
    void enable();
    void disable();
}

abstract class RemoteControl {
    private final SwitchableDevice device;

    protected RemoteControl(SwitchableDevice device) {
        this.device = java.util.Objects.requireNonNull(device);
    }

    public void power() {
        if (device.isEnabled()) {
            device.disable();
        } else {
            device.enable();
        }
    }
}
```

`SwitchableDevice` has three methods that together describe a single capability: inspecting and changing power state. The Abstraction does not need to know the device type to use this capability.

## 3. High cohesion: methods serving one responsibility

A cohesive interface groups operations that are commonly used together and belong to one concept. Reading the interface name and its methods tells the reader what capability it represents.

For instance, the `SwitchableDevice` contract focuses on power state. Adding `setVolume`, `scanChannels`, `recordVideo`, `updateFirmware`, and `printDocument` to the same interface merely because some devices have those features turns the contract into a bag of unrelated capabilities. Each Concrete Implementor may then be forced to provide unsuitable methods.

Smaller capability interfaces can be used instead:

```java
interface SwitchableDevice {
    boolean isEnabled();
    void enable();
    void disable();
}

interface AdjustableVolume extends SwitchableDevice {
    int volume();
    void setVolume(int value);
}

interface ChannelSelectable extends SwitchableDevice {
    int channel();
    void selectChannel(int channel);
}
```

A TV can implement `AdjustableVolume` and `ChannelSelectable`; a simple projector can implement just `SwitchableDevice`. A Client or Refined Abstraction requests only the capability it actually needs. This applies the Interface Segregation Principle: consumers are not forced to depend on methods they do not use.

You do not always need a separate interface per method. Group operations around a capability that makes sense in the problem domain. If two operations always depend on each other to fulfill a single responsibility, they can live in the same contract. If groups can change or be used independently, consider splitting them.

## 4. Low coupling: communicate only through stable data types

The Implementor should describe what the Abstraction needs, not how the Concrete Implementor works. For example, a device-control contract can use `boolean`, `int`, or a domain value type. It should not require `Tv`, `Radio`, a vendor-specific driver class, or a graphics framework object.

A tightly coupled contract might look like this:

```java
// Design that creates coupling to concrete classes and libraries.
interface DeviceController {
    void connect(SamsungTv tv);
    void render(android.graphics.Canvas canvas);
}
```

`DeviceController` is no longer a neutral boundary if it requires a specific TV model and an Android Canvas type. Other Concrete Implementors would be forced to depend on those types even though they do not belong to their platform.

A more neutral contract:

```java
interface DisplayDevice {
    void show(String content);
    void clear();
}
```

A TV, a presentation monitor, or a mock display can all implement `DisplayDevice`. Each class translates `content` into its own operations. If content requires richer structure than a string, define a shared data type such as `DisplayContent` in a domain layer independent of any display library.

Principles for reducing coupling:

- Reference the Implementor interface rather than Concrete Implementor classes.
- Use domain types or standard types, avoiding proprietary library types unless truly necessary.
- Never put methods in the interface that accept or return internal platform classes.
- Never let the Abstraction probe concrete types via `instanceof` or class names to decide how to call them.
- Clearly define parameter semantics, measurement units, value domains, and error outcomes.

## 5. Design contracts by capability instead of forcing every class onto one large API

Consider an application with TVs that support volume adjustment and projectors that only support power on/off. If `Device` forces every device to have `volume()` and `setVolume()`, the projector may have to return a dummy value or throw `UnsupportedOperationException`. That is a sign the contract promises more capabilities than some implementors can commit to.

Splitting capabilities lets the type system express this boundary at compile time:

```java
interface SwitchableDevice {
    boolean isEnabled();
    void enable();
    void disable();
}

interface AdjustableVolume extends SwitchableDevice {
    int volume();
    void setVolume(int value);
}

final class Tv implements AdjustableVolume {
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

    public void setVolume(int value) {
        volume = Math.max(0, Math.min(100, value));
    }
}

final class Projector implements SwitchableDevice {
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
```

The Abstraction can constrain the Implementor type to the capability it needs:

```java
abstract class RemoteControl<D extends SwitchableDevice> {
    private final D device;

    protected RemoteControl(D device) {
        this.device = java.util.Objects.requireNonNull(device);
    }

    public void power() {
        if (device.isEnabled()) {
            device.disable();
        } else {
            device.enable();
        }
    }

    protected final D device() {
        return device;
    }
}

final class BasicRemote extends RemoteControl<SwitchableDevice> {
    BasicRemote(SwitchableDevice device) {
        super(device);
    }
}

final class AdvancedRemote extends RemoteControl<AdjustableVolume> {
    AdvancedRemote(AdjustableVolume device) {
        super(device);
    }

    public void volumeUp() {
        device().setVolume(device().volume() + 10);
    }

    public void mute() {
        device().setVolume(0);
    }
}
```

`BasicRemote` can operate both TVs and projectors because both implement `SwitchableDevice`. `AdvancedRemote` accepts only `AdjustableVolume`, since its operations require volume control. Passing a `Projector` to `AdvancedRemote` produces a compile-time type error rather than a runtime failure.

This example shows that an Implementor contract does not have to be a monolithic interface. The Abstraction can rely on the smallest contract suited to its responsibility, while a Refined Abstraction can require a more specific capability.

## 6. Specify contract semantics, not just method names

Two classes can implement the same interface yet still not be interchangeable if they interpret methods differently. A contract must describe observable behavior, including:

- **Preconditions:** What state or parameter constraints does the method require? For example, what range of values does `setVolume` accept?
- **Postconditions:** After a successful call, what state must hold true? For example, `enable()` causes `isEnabled()` to return `true`.
- **Constraints:** Is the operation synchronous, can it fail if the device is not ready, and is there a timeout?
- **Units and conventions:** Is volume a percentage or device-specific steps? Is duration in milliseconds or seconds? Can a string be empty?
- **Errors:** Which exceptions represent invalid input, connection failure, or device failure? What state is guaranteed after an error?

For example, if `setVolume(120)` is called, the contract must specify whether the implementor clamps it to 100, rejects it with an exception, or uses a different scale. If TV clamps while Radio throws, the Abstraction has to handle two interpretations and implementor substitutability breaks down.

A contract can use Javadoc to publish these conventions:

```java
/**
 * A device whose volume is represented as a percentage.
 */
interface AdjustableVolume extends SwitchableDevice {
    /** Returns the current volume in the range 0..100. */
    int volume();

    /** Sets the volume; values outside 0..100 are clamped. */
    void setVolume(int value);
}
```

When all Concrete Implementors adhere to the same semantics, the Abstraction can delegate without knowing which class it is working with.

## 7. Avoid two extremes in interface design

A contract that is too broad creates unnecessary coupling; a contract that is too fragmented can also make the design hard to use.

**Overly broad interface:** contains many unrelated methods, forcing implementors to provide stub operations or Clients to depend on unneeded APIs. Split along meaningful capabilities.

**Overly fragmented interface:** gives every small operation its own interface even though they are always used together and represent a single responsibility. This proliferates types and forces the Abstraction to wire too many unnecessary dependencies. Group highly cohesive operations together.

**Contract mirroring a Concrete Implementor's API:** if the interface merely copies the entire API of one specific library, the Abstraction remains tied to that implementation approach. Select a small set of operations driven by the Abstraction's needs.

**Contract containing high-level workflows:** if `Implementor` has a `runCompleteWorkflow()` method that executes business policy itself, the Abstraction may have lost its orchestration role. Keep high-level decisions in the Abstraction and keep the Implementor focused on foundational operations.

## 8. Verify the contract with a fake implementor

One benefit of a small, stable interface is the ability to build a fake implementor to test the Abstraction without real hardware or platforms. For example:

```java
final class FakeDevice implements SwitchableDevice {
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
```

Tests can construct `BasicRemote` with `FakeDevice`, call `power()` twice, and verify that state transitions from off to on and back to off. This test focuses on the Abstraction's orchestration logic; it does not need to spin up a TV or connect to hardware.

When reviewing a contract, check:

1. Does the interface name describe a clear responsibility or capability?
2. Is every method necessary for the Abstraction to fulfill its responsibility?
3. Are methods in the same interface related and usually used together?
4. Does the contract depend on Concrete Implementor classes or specific frameworks?
5. Can different implementors adhere to the exact same semantics?
6. Can a fake implementor satisfy the contract without knowing details of the real environment?

## Conclusion

A good Implementor interface begins with the foundational operations the Abstraction truly needs. Group methods into high-cohesion capabilities, split independent capabilities when needed, and use neutral data types to avoid coupling to concrete classes or frameworks. Also document the semantics and constraints of each method so Concrete Implementors can be substituted consistently. When the contract is lean, stable, and unambiguous, Bridge preserves the independence between Abstraction and Implementation.
