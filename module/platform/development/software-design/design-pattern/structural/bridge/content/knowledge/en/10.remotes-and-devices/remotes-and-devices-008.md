# Comparing Bridge Structure vs. Creating Device-Specific Remote Classes

## Learning objectives

After this lesson, you will be able to:

- Identify the two dimensions of variation in a remote-control system: control features and device types.
- Explain why creating a remote class for each variant pair causes class count to grow as the product of the two dimensions.
- Compare a combined inheritance structure with a Bridge structure using composition.
- Read and apply a Java example with `RemoteControl` and `Device`.
- Decide when Bridge is advantageous and when a simpler structure is sufficient.

## The problem: remote controls and devices

A device-control application may support multiple types of remotes and multiple types of devices. For instance, the control dimension has `BasicRemote`, `AdvancedRemote`, and `VoiceRemote`; the device dimension has TV, Radio, Projector, and Speaker.

These two dimensions vary for different reasons:

- **Control dimension:** determines which operations the user can request. A basic remote has power on/off and volume adjustment; an advanced remote adds mute or channel switching; a voice remote can accept spoken commands.
- **Device dimension:** determines which device type executes the operations and how that device performs them.

If a separate class is created for each pair, we might get `BasicRemoteTV`, `BasicRemoteRadio`, `AdvancedRemoteTV`, `AdvancedRemoteRadio`, and continue adding classes whenever a new device or remote style arrives. This approach merges both axes of change into a single hierarchy.

Bridge separates the two dimensions into two independent hierarchies. `RemoteControl` is the abstraction, and `Device` is the implementor. Each remote holds a `Device` reference and delegates operations through a shared contract. As a result, one remote style can be combined with multiple compatible devices.

## Creating a separate class per device

Suppose a system has two remote styles and two devices. A combined inheritance structure might look like this:

```mermaid
classDiagram
    class BasicRemoteBase
    class AdvancedRemoteBase
    class BasicRemoteTV
    class BasicRemoteRadio
    class AdvancedRemoteTV
    class AdvancedRemoteRadio
    BasicRemoteBase <|-- BasicRemoteTV
    BasicRemoteBase <|-- BasicRemoteRadio
    AdvancedRemoteBase <|-- AdvancedRemoteTV
    AdvancedRemoteBase <|-- AdvancedRemoteRadio
```

The class names show that each class must represent both a remote type and a device type simultaneously. In real code, classes may inherit from a base remote class or duplicate parts of device logic. Either way, every combination requires its own code point connecting control behavior to device operations.

If there are `M` remote styles and `N` device types, when all pairs are supported, the number of combined classes can reach:

\[
C_{\text{combined}} = M \times N
\]

With 3 remote styles and 4 device types, 12 combined classes may be needed. Adding one new device may require creating 3 more classes. Adding one new remote style may require creating 4 more classes. These classes easily duplicate power or volume handling logic and increase the number of places to update when requirements change.

| Remote style | TV | Radio | Projector | Speaker |
|---|---|---|---|---|
| Basic | BasicRemoteTV | BasicRemoteRadio | BasicRemoteProjector | BasicRemoteSpeaker |
| Advanced | AdvancedRemoteTV | AdvancedRemoteRadio | AdvancedRemoteProjector | AdvancedRemoteSpeaker |
| Voice | VoiceRemoteTV | VoiceRemoteRadio | VoiceRemoteProjector | VoiceRemoteSpeaker |

The matrix above assumes every remote style works with every device. If some pairs are invalid, the actual number of classes may be lower, yet combinations are still hard-coded as separate classes that must be maintained.

## Bridge structure

Bridge replaces combined classes with two independent hierarchies:

| Role | Component in example | Responsibility |
|---|---|---|
| Abstraction | `RemoteControl` | Provides high-level control operations and holds `Device`. |
| Refined Abstraction | `BasicRemote`, `AdvancedRemote` | Adds variants of remote control features. |
| Implementor | `Device` | Declares device operations needed by remotes. |
| Concrete Implementor | `Television`, `Radio` | Implements operations for each device type. |

```mermaid
classDiagram
    class RemoteControl {
        -Device device
        +powerOn()
        +powerOff()
        +volumeUp()
    }
    class BasicRemote
    class AdvancedRemote {
        +mute()
    }
    class Device {
        <<interface>>
        +powerOn()
        +powerOff()
        +setVolume(level)
    }
    class Television
    class Radio
    RemoteControl <|-- BasicRemote
    RemoteControl <|-- AdvancedRemote
    RemoteControl o--> Device
    Device <|.. Television
    Device <|.. Radio
```

`RemoteControl` does not need to know whether the concrete device is a TV or a Radio. It only knows the `Device` contract. `Television` and `Radio` do not need to know how many remote styles use them. The relationship between the two dimensions is formed at object instantiation via composition.

## Java example with Bridge

The code below shows two remote styles and two devices. Remote classes use the same device contract, while each device implements its own behavior.

```java
import java.util.Objects;

// Implementor: shared contract that remote styles use.
interface Device {
    void powerOn();
    void powerOff();
    void setVolume(int level);
    int volume();
}

// Concrete Implementor: TV device.
final class Television implements Device {
    private boolean poweredOn;
    private int volume = 20;

    @Override
    public void powerOn() {
        poweredOn = true;
        System.out.println("TV powered on");
    }

    @Override
    public void powerOff() {
        poweredOn = false;
        System.out.println("TV powered off");
    }

    @Override
    public void setVolume(int level) {
        checkVolume(level);
        volume = level;
        System.out.println("TV volume: " + volume);
    }

    @Override
    public int volume() {
        return volume;
    }

    private void checkVolume(int level) {
        if (level < 0 || level > 100) {
            throw new IllegalArgumentException("Volume must be between 0 and 100");
        }
    }
}

// Concrete Implementor: Radio device complying with the same contract.
final class Radio implements Device {
    private boolean poweredOn;
    private int volume = 15;

    @Override
    public void powerOn() {
        poweredOn = true;
        System.out.println("Radio powered on");
    }

    @Override
    public void powerOff() {
        poweredOn = false;
        System.out.println("Radio powered off");
    }

    @Override
    public void setVolume(int level) {
        if (level < 0 || level > 100) {
            throw new IllegalArgumentException("Volume must be between 0 and 100");
        }
        volume = level;
        System.out.println("Radio volume: " + volume);
    }

    @Override
    public int volume() {
        return volume;
    }
}

// Abstraction: holds Device via composition and delegates operations.
abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = Objects.requireNonNull(device);
    }

    public void powerOn() {
        device.powerOn();
    }

    public void powerOff() {
        device.powerOff();
    }

    public void volumeUp() {
        device.setVolume(Math.min(100, device.volume() + 10));
    }

    protected void setVolume(int level) {
        device.setVolume(level);
    }
}

// Refined Abstraction: basic remote.
final class BasicRemote extends RemoteControl {
    BasicRemote(Device device) {
        super(device);
    }
}

// Refined Abstraction: advanced remote adding mute functionality.
final class AdvancedRemote extends RemoteControl {
    AdvancedRemote(Device device) {
        super(device);
    }

    public void mute() {
        setVolume(0);
    }
}

public class BridgeRemoteDemo {
    public static void main(String[] args) {
        RemoteControl basicTv = new BasicRemote(new Television());
        RemoteControl basicRadio = new BasicRemote(new Radio());
        AdvancedRemote advancedTv = new AdvancedRemote(new Television());
        AdvancedRemote advancedRadio = new AdvancedRemote(new Radio());

        basicTv.powerOn();
        basicTv.volumeUp();

        basicRadio.powerOn();
        basicRadio.volumeUp();

        advancedTv.powerOn();
        advancedTv.mute();

        advancedRadio.powerOn();
        advancedRadio.mute();
    }
}
```

In the example:

- `RemoteControl` holds a `Device` and delegates power-on, power-off, and set-volume operations.
- `BasicRemote` and `AdvancedRemote` are two variants on the control dimension.
- `Device` defines the shared device contract.
- `Television` and `Radio` implement the contract with their own behavior.
- `main` wires together the objects needed. There is no need to create `BasicRemoteTV`, `BasicRemoteRadio`, `AdvancedRemoteTV`, or `AdvancedRemoteRadio`.

The contract in the example assumes both TV and Radio support volume from 0 to 100. If a device without volume is added, do not implement `setVolume` by ignoring the call. Consider splitting out a volume capability or a more suitable device contract so every implementation honors the same semantics.

## Comparing extension cost

Suppose we start with 2 remote styles and 2 devices. When adding variants, the change cost differs:

| Change | Combined classes | Bridge |
|---|---|---|
| Add a remote type | Create a combined class for each compatible device | Add one Refined Abstraction |
| Add a device | Create a combined class for each compatible remote style | Add one Concrete Implementor |
| Modify shared volume-up algorithm | May require editing multiple device-specific remote classes | Edit logic in `RemoteControl` |
| Modify how TV adjusts volume | May require editing remote classes tied to TV | Edit `Television` |

With `M` remote styles and `N` devices, if all pairs are valid:

\[
C_{\text{combined}} = M \times N
\]

Bridge has roughly `M + N` concrete variant classes, plus two shared types `RemoteControl` and `Device`:

\[
C_{\text{Bridge}} = M + N + 2
\]

For example, with 3 remote styles and 4 devices:

| Organization | Variant class count | Shared types | Total types |
|---|---:|---:|---:|
| Combined classes | 12 | 0 or 1 base class depending on design | 12–13 |
| Bridge | 3 + 4 = 7 | 2 | 9 |

This structural count illustrates the trend rather than serving as an exact measure of lines of code or effort. Combined classes can share a base class, while Bridge requires an interface and object-wiring code. Bridge's value comes from letting both dimensions change independently and reducing duplicated combination code.

If only a few pairs are supported, build a compatibility matrix before counting. The number of combined classes may be `K` allowed pairs rather than the full `M × N`. Bridge still needs coordination code to prevent wiring invalid pairs; separating classes does not eliminate compatibility rules automatically.

## When should you choose Bridge?

Bridge fits when:

- There are at least two dimensions of variation and both are likely to expand.
- Adding a device frequently pulls in multiple new remote classes.
- Adding a remote style frequently pulls in corresponding per-device classes.
- Shared device operations can be expressed through a stable contract.
- You want to test control logic and device behavior independently.

A simpler design may suffice if the application has only one remote style, one device, and no plans to support more variants. Bridge adds interfaces, constructors, and wiring code; if the two dimensions do not actually change independently, that extra structure can make the system harder to follow.

Bridge also does not automatically resolve differences in device capabilities. A TV may support channel switching, a projector supports focus adjustment, and a speaker only supports volume. Distinct capabilities should be modeled using specialized interfaces or capabilities, or via appropriate abstractions. Do not expand `Device` into a massive interface and force every device to pretend to support every operation.

## How to refactor from combined classes to Bridge

When refactoring a design that has many device-specific remote classes, follow these steps:

1. **List the two dimensions of variation.** Separate control features from device types.
2. **Find duplicated code.** Identify power, volume, or shared operations copied across combined classes.
3. **Design the `Device` contract.** Include only operations that every device in this group must support with the same semantics.
4. **Create Concrete Implementors.** Move hardware-control or device-API details into `Television`, `Radio`, and corresponding classes.
5. **Create the `RemoteControl` Abstraction.** Hold a `Device` via composition and forward shared operations.
6. **Extract Refined Abstractions.** Move feature variants into `BasicRemote`, `AdvancedRemote`, or specialized remote classes.
7. **Place wiring rules in the composition root or factory.** Instantiate supported pairs and reject invalid combinations.
8. **Test the contract and allowed pairs.** Verify each device honors the contract and each remote style works with compatible devices.

After refactoring, adding a new device primarily affects the Implementor dimension; adding a new remote style primarily affects the Abstraction dimension. If adding a variant still forces edits across all classes in the other dimension, re-examine the contract and concrete dependencies.

## Testing after separating the two dimensions

Organize tests by responsibility:

- **Test `RemoteControl`:** use a fake `Device` to verify control commands are forwarded properly and shared algorithms such as `volumeUp()` compute the right new level.
- **Test each device:** verify `Television` and `Radio` satisfy preconditions, postconditions, and invariants of the `Device` contract.
- **Test combinations:** run each remote type against allowed devices to verify object wiring and integration behavior.

It is unnecessary to test invalid combinations if the business matrix forbids them. However, every supported pair needs appropriate test evidence. If devices can be swapped at runtime, additionally test state handling such as current volume, whether power is on or off, and device-specific settings.

## Key takeaways

Creating per-device remote classes represents two dimensions of variation as combined classes and can lead to `M × N` classes. Bridge separates remote types and device types into two hierarchies, connecting them via composition through the `Device` contract. This reduces combined classes, isolates changes, and allows each dimension to extend independently, provided paired devices follow the same contract and combinations are properly coordinated.
