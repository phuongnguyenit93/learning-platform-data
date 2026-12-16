# Analyzing How Combinatorial Class Counts Grow as the Product of Two Dimensions Under Inheritance

In the **Bridge** design pattern, we separate the abstraction and the implementation into two hierarchies that can change independently. The goal is to connect them via composition so we do not have to create a subclass for every combination of variants. This lesson analyzes why inheritance can cause the class count to grow as the product of the two dimensions, and uses a device-control example to show how Bridge solves that problem.

## 1. Identifying the Two Dimensions of Variation

Consider a device-control application. There are two groups of changing requirements:

- **Control style (abstraction):** basic control, advanced control, voice control.
- **Device type (implementation):** TV, radio, projector, smart speaker.

These two groups represent two different dimensions of variation. The control style determines which operations the user can perform; the device determines how those operations are carried out. Advanced control can still be used with a TV or a radio. A device can also be controlled by multiple control styles.

Let:

- `m` be the number of abstraction variants;
- `n` be the number of implementation variants.

If designed with inheritance and a separate class is needed for each pair, the number of combined classes is:

\[
N = m \times n
\]

For example, 3 control styles and 4 device types require 12 classes:

| Control Style | TV | Radio | Projector | Smart Speaker |
|---|---|---|---|---|
| Basic | `BasicRemoteTv` | `BasicRemoteRadio` | `BasicRemoteProjector` | `BasicRemoteSpeaker` |
| Advanced | `AdvancedRemoteTv` | `AdvancedRemoteRadio` | `AdvancedRemoteProjector` | `AdvancedRemoteSpeaker` |
| Voice | `VoiceRemoteTv` | `VoiceRemoteRadio` | `VoiceRemoteProjector` | `VoiceRemoteSpeaker` |

Each cell in the table is a combination that must be represented. When adding a control style, we must consider adding a class for every existing device. When adding a device, we must consider adding a class for every control style. The number of classes therefore grows as the product of the variant counts across both dimensions.

| Number of Control Styles (`m`) | Number of Devices (`n`) | Combined Classes (`m × n`) |
|---:|---:|---:|
| 2 | 3 | 6 |
| 3 | 4 | 12 |
| 4 | 5 | 20 |
| 5 | 6 | 30 |

With `k` independent dimensions of variation, if every combination requires its own class, the class count can grow into the product of the choices across every dimension:

\[
N = \prod_{i=1}^{k} n_i
\]

This represents the combinatorial growth that the design must represent, not a rule claiming every inheritance-based system always has this exact class count. Multiplication occurs when a subclass must encode choices across both dimensions simultaneously and each pair is implemented separately.

## 2. Why Does Inheritance Couple Both Dimensions?

Suppose we create `AdvancedRemoteTv` by inheriting from a TV remote class, and then create `AdvancedRemoteRadio` for radio. Each subclass carries both the behavior of the control style and the specific details of the device. Two responsibilities that change for different reasons are merged into the same class.

This creates several problems:

1. **Code duplication:** `BasicRemoteTv` and `AdvancedRemoteTv` may have to duplicate TV power-toggle operations; radio classes repeat similar logic in radio-specific ways.
2. **Hard to extend:** adding a new control style forces creating corresponding classes for every device. Adding a new device spawns classes for every control style.
3. **Hard to swap at runtime:** a TV remote object is usually bound to the TV-specific class. Switching to a radio may require instantiating an object of a different class.
4. **Spreading changes:** modifying a device's protocol can force updating multiple combined classes, even though the control logic has not changed.

The core problem is not that inheritance is always bad. Inheritance remains useful for representing variants within the same dimension, such as `BasicRemote` and `AdvancedRemote`. Difficulty arises when a single hierarchy is used to encode multiple combinable dimensions at the same time.

## 3. Bridge Separates the Two Hierarchies and Connects Them via Composition

Bridge splits the design into two sides:

- **Abstraction:** defines the business interface that callers work with, while holding a reference to an implementation.
- **Implementor:** defines the underlying operations needed by the abstraction. Concrete implementation classes implement this interface for each device.

Advanced control classes can inherit from `RemoteControl`; TV and radio devices can implement `Device`. `RemoteControl` holds a `Device` via composition and delegates device operations through that interface.

```mermaid
classDiagram
    class RemoteControl {
        -Device device
        +power()
        +volumeUp()
        +volumeDown()
        +connect(Device)
    }
    class BasicRemote
    class AdvancedRemote {
        +mute()
    }
    class Device {
        <<interface>>
        +isEnabled() boolean
        +enable()
        +disable()
        +volume() int
        +setVolume(int)
    }
    class Tv
    class Radio
    RemoteControl <|-- BasicRemote
    RemoteControl <|-- AdvancedRemote
    RemoteControl o--> Device
    Device <|.. Tv
    Device <|.. Radio
```

The diagram shows two independent relationships. `BasicRemote` and `AdvancedRemote` extend the abstraction. `Tv` and `Radio` implement the implementor. A remote object can pair with any device that satisfies the `Device` contract, provided that contract exposes all operations the abstraction requires.

### Java Example

First, define the contract for devices:

```java
interface Device {
    boolean isEnabled();
    void enable();
    void disable();
    int volume();
    void setVolume(int value);
}
```

Each device handles its own details:

```java
final class Tv implements Device {
    private boolean enabled;
    private int volume = 20;

    @Override
    public boolean isEnabled() {
        return enabled;
    }

    @Override
    public void enable() {
        enabled = true;
    }

    @Override
    public void disable() {
        enabled = false;
    }

    @Override
    public int volume() {
        return volume;
    }

    @Override
    public void setVolume(int value) {
        volume = Math.max(0, Math.min(100, value));
    }
}

final class Radio implements Device {
    private boolean enabled;
    private int volume = 10;

    @Override
    public boolean isEnabled() {
        return enabled;
    }

    @Override
    public void enable() {
        enabled = true;
    }

    @Override
    public void disable() {
        enabled = false;
    }

    @Override
    public int volume() {
        return volume;
    }

    @Override
    public void setVolume(int value) {
        volume = Math.max(0, Math.min(100, value));
    }
}
```

The abstraction uses `Device` through composition:

```java
abstract class RemoteControl {
    private Device device;

    protected RemoteControl(Device device) {
        connect(device);
    }

    public void connect(Device device) {
        this.device = java.util.Objects.requireNonNull(device);
    }

    public void power() {
        if (device.isEnabled()) {
            device.disable();
        } else {
            device.enable();
        }
    }

    public void volumeUp() {
        device.setVolume(device.volume() + 10);
    }

    public void volumeDown() {
        device.setVolume(device.volume() - 10);
    }

    protected void setVolume(int value) {
        device.setVolume(value);
    }
}

class BasicRemote extends RemoteControl {
    BasicRemote(Device device) {
        super(device);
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
```

Once the two hierarchies exist, we can form combinations without creating a class for each pair:

```java
Device tv = new Tv();
AdvancedRemote remote = new AdvancedRemote(tv);
remote.power();
remote.volumeUp();

// The same remote object is connected to a different implementation.
remote.connect(new Radio());
remote.power();
remote.volumeDown();
```

Here, `AdvancedRemote` does not need to know whether the current object is a `Tv` or a `Radio`. It invokes operations on `Device`; the concrete device class decides how to carry them out. We can add `Projector implements Device` or `VoiceRemote extends RemoteControl` without having to create classes like `VoiceRemoteProjector` or `AdvancedRemoteRadio`.

## 4. Comparing Class Counts Before and After Bridge

With 3 control styles and 4 devices:

- **Pairwise inheritance:** may require 3 × 4 = 12 combined classes.
- **Bridge:** has 3 remote classes and 4 device classes—that is, 3 + 4 = 7 variant classes, in addition to the base types `RemoteControl` and `Device`.

Bridge does not eliminate the 12 possible combinations. It changes how they are represented: each remote object is paired with a device object upon creation or reconnection. As a result, the number of variant classes grows roughly as the sum of choices across the two dimensions, while the number of runnable configurations can still be the product `m × n`.

This is an important distinction between **classes to write** and **combinations to test**. If every control style must work with every device, the development team should still test the matrix of critical combinations. Bridge reduces coupling between classes; it does not automatically guarantee that every pair works properly.

## 5. How to Refactor a Design Suffering from Class Multiplication

When encountering classes whose names combine two kinds of variants, such as `AdvancedRemoteTv` or `BasicRemoteRadio`, you can refactor in this sequence:

1. **List the dimensions of change.** Identify which parts describe high-level behavior and which contain underlying details. Check whether each dimension has its own reason to change.
2. **Define the implementor.** Create a small interface containing the underlying operations the abstraction actually needs. Avoid putting device-specific APIs into the shared contract if other devices cannot meaningfully implement them.
3. **Extract concrete implementations.** Move TV, radio, or other device-handling code into separate classes implementing the interface.
4. **Inject the implementor reference into the abstraction.** Use constructor injection to require a valid implementation; provide a reconnection method if business logic needs to swap devices at runtime.
5. **Delegate instead of checking concrete types.** `RemoteControl` calls `device.enable()` or `device.setVolume(...)`; avoid `if (device instanceof Tv)` branches in the abstraction because they drag device details back into the remote class.
6. **Create variants independently.** Add control styles by inheriting from the abstraction; add devices by implementing the implementor. Then compose them at the application's instantiation site.
7. **Verify required combinations.** Confirm each control style works with each relevant implementation, including limits and device-specific behavior.

A good sign of a clean refactoring is that adding a new device only requires adding a class that implements the interface and configuring the pairing. Existing remote classes do not all need to be modified.

## 6. Distinguishing Bridge from Adapter and Strategy

All three patterns can use composition and delegation, yet they solve different problems:

| Pattern | Primary Problem | Role of Composition/Delegation |
|---|---|---|
| **Bridge** | Two dimensions of variation need to evolve independently. | Abstraction holds an implementor and delegates underlying operations through a shared contract. |
| **Adapter** | An existing API is incompatible with the API callers expect. | Adapter translates calls or data between two interfaces so they can work together. |
| **Strategy** | An object needs to swap the algorithm or policy carrying out a behavior. | Context holds a strategy and delegates the algorithmic part to that strategy. |

For example, if an application already has a TV control library with a `turnOn()` API while the system expects `enable()`, an Adapter can translate calls between the two APIs. If the application wants to choose a pricing algorithm for regular or loyal customers, Strategy fits swapping the pricing algorithm. If the application needs multiple control interface styles and multiple device types evolving independently, Bridge is a better fit.

Bridge can resemble Strategy because both delegate through an interface. Look at structure and purpose: Strategy typically replaces an algorithm within a context; Bridge proactively separates two hierarchies so two dimensions of variation can extend independently. Adapter typically appears to connect pre-existing incompatible interfaces.

## 7. When Should This Separation Be Used?

Bridge is useful when:

- There are at least two independent dimensions of change and each dimension is expected to add more variants.
- Using inheritance causes class names or class counts to start reflecting every combination pair.
- You want to swap implementations at runtime or configure implementations outside the abstraction.
- You want to test the abstraction with a mock implementation without depending on real hardware, platforms, or services.

There is no need to apply Bridge just because a class has an interface or to avoid all inheritance relationships. If there is only one stable dimension of variation, a few simple subclasses may be easier to understand. Bridge introduces additional types and a layer of indirection; the payoff becomes clear only when both dimensions genuinely need to evolve independently.

When designing, keep the implementor contract focused on the operations the abstraction needs, avoid letting the abstraction probe concrete implementation types, and clearly designate where pairing the two sides takes place. If a specific pair needs special behavior, check whether it is a genuine business rule or a sign that the implementor contract is missing an appropriate operation.

## Conclusion

When inheritance must simultaneously encode `m` abstraction variants and `n` implementation variants, a design can require `m × n` combined classes. Bridge splits the two dimensions into two hierarchies, connecting them with composition and delegation. Consequently, the number of variant classes stays close to `m + n`, while combinations are still assembled from independent components. This approach is especially valuable when both dimensions are likely to expand over time.
