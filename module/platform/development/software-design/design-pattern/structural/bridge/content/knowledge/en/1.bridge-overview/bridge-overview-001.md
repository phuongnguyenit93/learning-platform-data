# Intent of Bridge: Separating Abstraction and Implementation into Two Independent Dimensions of Variation

Bridge is a structural design pattern that separates an **abstraction** (the high-level functional description) from its **implementation** (the low-level execution of operations) so that the two parts can vary and evolve independently. Bridge links them through **composition**: the abstraction holds a reference to an implementation interface and delegates the appropriate operations to that object.

Within Structural Design Patterns, Bridge addresses a problem that commonly arises when inheritance is used to represent multiple dimensions of variation at the same time. As the number of abstraction types and implementation variants grows, the number of combined classes can grow as the product of the two dimensions. Bridge splits them into two separate hierarchies, reducing coupling and allowing new variants to be added without creating a class for every combination.

## The Problem: One Hierarchy Carrying Two Dimensions of Variation

Suppose an application has device remote controls. One dimension is the **remote control type**: basic, advanced, voice-controlled. The other dimension is the **controlled device**: TV, radio, projector. Every type of remote control can work with every type of device.

If each combination is modeled with inheritance, you might create classes such as `BasicRemoteForTv`, `AdvancedRemoteForTv`, `BasicRemoteForRadio`, `AdvancedRemoteForRadio`, and keep adding classes whenever a new device or remote control is introduced. With `m` remote control types and `n` device types, this organization can lead to around `m × n` combined classes. Adding a new device forces many existing remote classes to be extended or duplicated; adding a new remote type requires creating variants for each device.

The problem is not that inheritance is always bad. The problem is that two independently changing dimensions are forced onto the same inheritance axis. A change in one dimension spreads the number of classes and maintenance scope across the other.

## Intent and Structure of Bridge

Bridge separates the two dimensions into two hierarchies that can evolve separately:

- **Abstraction** defines the functional interface needed by the caller, while holding a reference to `Implementor`.
- **Refined Abstraction** extends the functionality of the abstraction without needing to know the concrete implementation.
- **Implementor** declares the primitive operations that the abstraction needs to delegate.
- **Concrete Implementor** provides the realization of those operations for each specific platform, device, or mechanism.

```mermaid
classDiagram
    direction LR
    class Abstraction {
        -Implementor implementor
        +operation()
    }
    class RefinedAbstraction {
        +extendedOperation()
    }
    class Implementor {
        <<interface>>
        +operationImpl()
    }
    class ConcreteImplementorA {
        +operationImpl()
    }
    class ConcreteImplementorB {
        +operationImpl()
    }
    Abstraction <|-- RefinedAbstraction
    Abstraction *-- Implementor : composition / delegation
    Implementor <|.. ConcreteImplementorA
    Implementor <|.. ConcreteImplementorB
```

Two relationships need to be distinguished:

1. `RefinedAbstraction` inherits from `Abstraction` to add or adjust high-level functionality.
2. `Abstraction` composes with `Implementor` to use a specific implementation. This relationship is composition, not inheritance.

As a result, you can add a new `RefinedAbstraction` without creating additional `ConcreteImplementor` classes, or add a new `ConcreteImplementor` without modifying existing abstractions, as long as both adhere to the `Implementor` contract.

The word "abstraction" in the pattern's name does not mean the Java class must be declared with the `abstract` keyword. It refers to the high-level API or concept that the client works with. Similarly, "implementation" refers to the primitive operations contract and the classes implementing it, not necessarily just operating system details.

## Java Example: Remote Controls and Devices

Let us continue with the two dimensions of variation: basic/advanced remote controls and TV/radio devices. The remote control provides high-level operations such as power toggling, increasing volume, and changing channels. Each device decides how to perform those primitive operations.

In this example, `Device` is the `Implementor`; `Tv` and `Radio` are the `Concrete Implementor`s; `RemoteControl` is the `Abstraction`; `AdvancedRemoteControl` is the `Refined Abstraction`.

```java
import java.util.Objects;

// Implementor: operation contract required by the remote control.
interface Device {
    void powerOn();
    void powerOff();
    boolean isEnabled();
    int getVolume();
    void setVolume(int volume);
    int getChannel();
    void setChannel(int channel);
}

// Concrete Implementor A.
class Tv implements Device {
    private boolean enabled;
    private int volume = 20;
    private int channel = 1;

    @Override
    public void powerOn() {
        enabled = true;
        System.out.println("TV: power on");
    }

    @Override
    public void powerOff() {
        enabled = false;
        System.out.println("TV: power off");
    }

    @Override
    public boolean isEnabled() {
        return enabled;
    }

    @Override
    public int getVolume() {
        return volume;
    }

    @Override
    public void setVolume(int volume) {
        this.volume = Math.max(0, Math.min(100, volume));
        System.out.println("TV: volume = " + this.volume);
    }

    @Override
    public int getChannel() {
        return channel;
    }

    @Override
    public void setChannel(int channel) {
        this.channel = Math.max(1, channel);
        System.out.println("TV: channel = " + this.channel);
    }
}

// Concrete Implementor B.
class Radio implements Device {
    private boolean enabled;
    private int volume = 10;
    private int channel = 1;

    @Override
    public void powerOn() {
        enabled = true;
        System.out.println("Radio: power on");
    }

    @Override
    public void powerOff() {
        enabled = false;
        System.out.println("Radio: power off");
    }

    @Override
    public boolean isEnabled() {
        return enabled;
    }

    @Override
    public int getVolume() {
        return volume;
    }

    @Override
    public void setVolume(int volume) {
        this.volume = Math.max(0, Math.min(100, volume));
        System.out.println("Radio: volume = " + this.volume);
    }

    @Override
    public int getChannel() {
        return channel;
    }

    @Override
    public void setChannel(int channel) {
        this.channel = Math.max(1, channel);
        System.out.println("Radio: channel = " + this.channel);
    }
}

// Abstraction: holds a Device and delegates primitive operations to it.
class RemoteControl {
    private Device device;

    public RemoteControl(Device device) {
        connectTo(device);
    }

    // Can swap the implementation when the application needs to switch the controlled device.
    public void connectTo(Device device) {
        this.device = Objects.requireNonNull(device, "device must not be null");
    }

    public void togglePower() {
        if (device.isEnabled()) {
            device.powerOff();
        } else {
            device.powerOn();
        }
    }

    public void volumeUp() {
        device.setVolume(device.getVolume() + 10);
    }

    public void volumeDown() {
        device.setVolume(device.getVolume() - 10);
    }

    public void channelUp() {
        device.setChannel(device.getChannel() + 1);
    }

    protected Device device() {
        return device;
    }
}

// Refined Abstraction: adds high-level functionality without depending on TV or radio.
class AdvancedRemoteControl extends RemoteControl {
    public AdvancedRemoteControl(Device device) {
        super(device);
    }

    public void mute() {
        device().setVolume(0);
    }
}

public class BridgeDemo {
    public static void main(String[] args) {
        Device tv = new Tv();
        Device radio = new Radio();

        AdvancedRemoteControl remote = new AdvancedRemoteControl(tv);
        remote.togglePower();
        remote.volumeUp();
        remote.channelUp();

        // Keep the same abstraction and swap the connected implementation object.
        remote.connectTo(radio);
        remote.togglePower();
        remote.mute();
    }
}
```

Sample output:

```text
TV: power on
TV: volume = 30
TV: channel = 2
Radio: power on
Radio: volume = 0
```

The key point is that `RemoteControl` does not call `new Tv()` or `new Radio()`, nor does it perform type checks with `instanceof`. It only knows the `Device` interface. Therefore, the same `AdvancedRemoteControl` object can work with a TV and then switch to a radio using `connectTo`. Changing the implementation does not alter the API that the client calls.

The `connectTo` method in the example demonstrates swapping the implementation at runtime. Bridge does not require allowing the reference to change after initialization. If an application only needs to choose an implementation once, the `device` field can be kept `final` and passed only through the constructor. Either way, the abstraction still depends on an interface rather than concrete classes.

## Refactoring from Inheritance to Bridge

When encountering a system with many classes like `BasicRemoteForTv`, `AdvancedRemoteForTv`, `BasicRemoteForRadio`, check whether class names are combining two dimensions of variation into a single type. You can refactor in the following order:

1. **List the dimensions that change independently.** In the example, one dimension is remote control functionality; the other is device type. Do not split differences that always change together just to apply the pattern.
2. **Identify the minimal primitive operations.** From what the abstraction does with subclasses, extract an interface like `Device`. Only include operations in the contract that the abstraction actually needs.
3. **Create the Concrete Implementors.** Have each device implement the interface. Move device-specific code into the corresponding device class.
4. **Introduce the Implementor reference into the Abstraction.** Replace direct calls or device-specific conditional branches with calls through the interface. Pass the object via the constructor to make the dependency explicit.
5. **Keep high-level variants in the Abstraction hierarchy.** Move extensions like `mute()` into `AdvancedRemoteControl`; this class uses the shared contract instead of creating a separate version for each device.
6. **Verify the supported combinations.** Instantiate each remote type with each appropriate device type. If an operation does not make sense on a device, revisit the interface boundary or capability model rather than scattering type checks.

After refactoring, the number of classes is usually close to the sum of abstraction types and implementation types, rather than creating a class for every pair. For instance, with three remote types and four device types, you can maintain three abstraction variants alongside four concrete implementors. The exact count still depends on combination-specific requirements, but the two dimensions now have their own places to evolve.

## Distinguishing Bridge from Adapter and Strategy

These three patterns can all use composition and delegation, but they address different goals.

| Pattern | Core Question | Goal | Example |
|---|---|---|---|
| **Bridge** | How can two dimensions of variation evolve independently? | Separate abstraction from implementation into two hierarchies linked by an interface. | A control API usable across many devices; API types and device types can expand independently. |
| **Adapter** | How do we use a class whose interface is incompatible with what the client expects? | Convert an existing interface into the interface the client needs. | Wrapping a legacy device library with `startDevice()` so it satisfies the `Device` interface with `powerOn()`. |
| **Strategy** | How do we swap an interchangeable algorithm or policy? | Encapsulate algorithms sharing a contract and let a context select one strategy. | `ShippingCalculator` using `StandardShipping`, `ExpressShipping`, or `FreeShipping`. |

### Bridge and Adapter

Adapter usually appears when an already useful class or library exists, but its interface does not match the calling code. Adapter sits in between to translate calls or data from one interface to another. Bridge is typically designed into the system structure so that the two dimensions—abstraction and implementation—can change independently from the start.

For example, if `LegacyRadio` only has `turnOnReceiver()` and `setFrequency()`, a `LegacyRadioAdapter` can translate those operations to `Device`. Adapter resolves `LegacyRadio`'s incompatibility; Bridge is the structure where `RemoteControl` composes `Device` so multiple remote types and devices can evolve together.

### Bridge and Strategy

Strategy also commonly uses composition: a context holds a reference to a strategy interface and delegates an algorithm. Strategy's focus is choosing among ways to perform a single behavior, such as shipping fee calculation policies. Bridge focuses on separating two hierarchies with independent change lifecycles: abstraction on one side and implementation on the other.

In the remote control example, if there is only one fixed `RemoteControl` and you want to swap the volume adjustment algorithm between `LinearVolumePolicy` and `AdaptiveVolumePolicy`, that is closer to Strategy. If you need multiple remote types simultaneously supporting multiple device types, with both dimensions expanding independently, Bridge is the more appropriate perspective. A system can still use Strategy inside one side of a Bridge when each pattern solves a distinct part of the problem.

## When Should You Use Bridge?

Bridge is suitable when:

- There are at least two truly independent dimensions of variation, and both are expected to continue growing.
- Inheritance is creating many classes that differ only by a combination of two dimensions.
- You want to change implementations while keeping the client using the same abstraction.
- You want to separate business APIs from platform, vendor, protocol, or storage mechanism details.

Common examples include graphics APIs running across multiple renderers, notifications sent over multiple channels, or service layers working with multiple storage backends. In those cases, the abstraction describes what the client needs; the implementation provides how it is carried out on each platform or service.

Bridge may be unnecessary if there is only one stable implementation, only one dimension of variation, or variants that are always tightly coupled. Adding interfaces, classes, and a layer of delegation also increases system complexity. Use the pattern when the benefits of separating the two dimensions outweigh the extra structural cost.

## Design Pitfalls to Avoid

- **The abstraction instantiates concrete classes itself.** If `RemoteControl` creates `Tv` itself, it becomes coupled to a concrete implementation again. Accept the interface via a constructor or an intentional assembly point.
- **Using `instanceof` to branch on implementations.** Branches like `if (device instanceof Tv)` make the abstraction know too much about concrete implementors and make adding devices harder.
- **Putting every detail into the Implementor.** The interface should represent exactly the primitive operations the abstraction needs. An overly broad contract forces implementations to support meaningless operations; an overly narrow contract forces the abstraction to access concrete details.
- **Creating a class for every pair of variants.** If classes like `AdvancedRemoteForTv` and `AdvancedRemoteForRadio` still exist just to combine the two dimensions, the Bridge separation has not achieved its goal.
- **Confusing Bridge with a requirement to swap implementations at runtime.** The ability to swap the reference is optional. The core value of the pattern is that the two hierarchies can vary independently, even when the implementation is chosen once at initialization.

When reading or designing a Bridge structure, ask yourself: which interface does the abstraction hold, which concrete implementors realize that interface, and can a variant be added on either side without modifying or duplicating classes on the other side? If the answers are clear, the boundary between the two dimensions is placed correctly.
