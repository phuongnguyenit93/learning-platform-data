# Choosing the Cut Line to Extract a Dimension into an Implementor Interface

When an inheritance tree simultaneously represents multiple dimensions of variation, adding an option along any dimension can spawn many combined classes. **Bridge** solves this problem by choosing a boundary in the design, extracting one dimension into an `Implementor` contract, and then connecting both sides via composition.

The most important challenge when refactoring is choosing the right cut line. If the cut is too broad, the `Implementor` interface will contain many unrelated responsibilities. If the cut is too narrow, the abstraction still has to know too many details or wire together a large number of collaborators. The right cut line lies between two groups of responsibilities with independent reasons to change: the abstraction side coordinates high-level behavior; the implementation side executes primitive operations per variant.

## 1. Viewing the Inheritance Tree as a Matrix of Variation Dimensions

Consider a device control application. Existing classes are created from two choices:

- **Control style:** basic or advanced.
- **Device type:** TV or radio.

An inheritance-based implementation might produce four classes:

```text
BasicTelevisionRemote
AdvancedTelevisionRemote
BasicRadioRemote
AdvancedRadioRemote
```

Each class both contains the behavior of a control style and is tied to the state and operations of one device type. Adding a new control style requires considering adding classes for TV and radio. Adding a projector requires adding a projector class for each control style.

| Control Style | Television | Radio | Projector |
|---|---|---|---|
| Basic | `BasicTelevisionRemote` | `BasicRadioRemote` | `BasicProjectorRemote` |
| Advanced | `AdvancedTelevisionRemote` | `AdvancedRadioRemote` | `AdvancedProjectorRemote` |
| Voice | `VoiceTelevisionRemote` | `VoiceRadioRemote` | `VoiceProjectorRemote` |

With `m` control styles and `n` device types, a pairwise design may need `m × n` classes. The issue is not that class count by itself is always bad; the issue is that each class must simultaneously encode two choices that can change independently.

## 2. Finding the Cut Line Between Two Responsibilities

To choose the cut line, examine each behavior and place it into one of three groups:

1. **High-level behavior belonging to the abstraction:** describes operations the client requests and how operations are coordinated. For example, `power()` decides whether to turn on or off based on current state.
2. **Primitive behavior belonging to the implementation:** executes operations on a specific device. For example, TV sends a power command to TV hardware, while radio sends a power command to the radio circuit.
3. **Capability-specific behavior:** supported by only certain device types. For example, TV selects channels; radio tunes frequencies. These behaviors may need separate capability interfaces.

The primary cut line of Bridge lies between the first and second groups. The abstraction calls an interface describing the primitive operations it needs. Concrete Implementors implement that interface and own the device-specific state.

```mermaid
flowchart TD
    A[Inheritance tree mixing two dimensions] --> B[List reasons to change]
    B --> C[Group high-level behaviors]
    B --> D[Group primitive operations]
    B --> E[Identify specific capabilities]
    C --> F[Abstraction and Refined Abstraction]
    D --> G[Choose Implementor interface]
    E --> H[Separate capability interfaces if needed]
    F --> I[Wire via composition]
    G --> I
    H --> I
```

A good Implementor interface is not a copy of the entire device API. It contains only the operations needed for the abstraction to fulfill its responsibility, with semantics stable enough that multiple implementations can substitute for one another.

## 3. Using Questions to Choose the Right Cut Line

Before creating the interface, answer the following questions:

| Question | Indicator | Decision |
|---|---|---|
| What changes when adding a new control style? | High-level operations like mute or voice interface change. | Keep that variation on the Abstraction side. |
| What changes when adding a new device? | Protocol, state, and power-on/off mechanism change. | Extract that part into the Implementor. |
| Which operations does the abstraction actually call? | Only needs power state, on/off, and volume. | Put exactly those operations into the contract. |
| Are there operations supported by only one device group? | TV has channels, radio has frequencies. | Define separate capabilities or specialized abstractions. |
| Do implementations share the same semantics? | Same operation but different units, limits, or error reporting. | Standardize the contract or split into different capabilities. |

Do not choose the cut line solely based on class names. Base it on reasons for change and the operations one side genuinely needs from the other. If a high-level operation makes sense only for one device type, it may belong to a Refined Abstraction or a specialized capability rather than the shared contract.

## 4. Before Refactoring: Classes Combining Two Dimensions

Suppose legacy classes extend directly from a device class. Here is a condensed example illustrating mixed responsibilities:

```java
abstract class Television {
    protected boolean enabled;
    protected int volume = 20;
    protected int channel = 1;

    public void power() {
        enabled = !enabled;
    }

    public void volumeUp() {
        volume = Math.min(100, volume + 5);
    }

    public void nextChannel() {
        channel = channel >= 999 ? 1 : channel + 1;
    }
}

final class BasicTelevisionRemote extends Television {
    // Basic remote uses inherited behavior.
}

final class AdvancedTelevisionRemote extends Television {
    public void mute() {
        volume = 0;
    }
}
```

Radio will need its own base class because it has frequency instead of channels:

```java
abstract class Radio {
    protected boolean enabled;
    protected int volume = 10;
    protected double frequencyMHz = 99.5;

    public void power() {
        enabled = !enabled;
    }

    public void volumeUp() {
        volume = Math.min(100, volume + 5);
    }

    public void nextStation() {
        frequencyMHz = frequencyMHz >= 108.0
                ? 87.5 : frequencyMHz + 0.1;
    }
}

final class BasicRadioRemote extends Radio {
    // Basic remote uses inherited behavior.
}

final class AdvancedRadioRemote extends Radio {
    public void mute() {
        volume = 0;
    }
}
```

Both class hierarchies duplicate `power()` and `volumeUp()` logic. Remote classes also cannot be used with a different device because device state is inherited directly. Adding a new remote type or device causes the class matrix to grow.

## 5. Refactoring: Separating the Implementor Interface from the Abstraction

After analysis, we determine the common abstraction needs power state and volume. Channels and frequencies are specific capabilities, not part of the shared contract.

`Device` contract:

```java
interface Device {
    boolean isEnabled();
    void enable();
    void disable();
    int volume();
    void setVolume(int value);
}
```

Concrete Implementors implement the contract and hold their own state:

```java
final class Television implements Device {
    private boolean enabled;
    private int volume = 20;
    private int channel = 1;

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

    public int channel() {
        return channel;
    }

    public void nextChannel() {
        channel = channel >= 999 ? 1 : channel + 1;
    }
}

final class Radio implements Device {
    private boolean enabled;
    private int volume = 10;
    private double frequencyMHz = 99.5;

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

    public double frequencyMHz() {
        return frequencyMHz;
    }

    public void nextStation() {
        frequencyMHz = frequencyMHz >= 108.0
                ? 87.5 : Math.round((frequencyMHz + 0.1) * 10.0) / 10.0;
    }
}
```

The Abstraction holds a reference to `Device` instead of extending `Television` or `Radio`:

```java
abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = java.util.Objects.requireNonNull(device);
    }

    public final void power() {
        if (device.isEnabled()) {
            device.disable();
        } else {
            device.enable();
        }
    }

    public final void volumeUp() {
        device.setVolume(device.volume() + 5);
    }

    protected final void mute() {
        device.setVolume(0);
    }
}

final class BasicRemote extends RemoteControl {
    BasicRemote(Device device) {
        super(device);
    }
}

final class AdvancedRemote extends RemoteControl {
    AdvancedRemote(Device device) {
        super(device);
    }

    public void muteDevice() {
        mute();
    }
}
```

Both sides can now vary independently: add `VoiceRemote extends RemoteControl` to add a control style, or add `Projector implements Device` to add a device. There is no need to create `VoiceProjectorRemote` unless there is high-level behavior specific to that exact combination.

## 6. Connecting Both Sides via Composition

The composition root instantiates the concrete implementation and passes it into the abstraction:

```java
Device television = new Television();
RemoteControl basicTvRemote = new BasicRemote(television);

Device radio = new Radio();
AdvancedRemote advancedRadioRemote = new AdvancedRemote(radio);

basicTvRemote.power();
basicTvRemote.volumeUp();

advancedRadioRemote.power();
advancedRadioRemote.volumeUp();
advancedRadioRemote.muteDevice();
```

The wiring point can be `main`, a factory, or a dependency injection container. Business clients receive only the API they need and do not instantiate concrete device classes everywhere.

## 7. Specific Capabilities: Do Not Cut Too Broadly

In the example, `Device` contains only the common operations that both TV and radio can perform. If the abstraction needs to control channels or frequencies, we should not add both `nextChannel()` and `nextStation()` to `Device`.

Separate capabilities can be extracted:

```java
interface ChannelSelectable extends Device {
    int channel();
    void selectChannel(int value);
}

interface FrequencyTunable extends Device {
    double frequencyMHz();
    void tune(double value);
}
```

`Television` can implement `ChannelSelectable`, while `Radio` implements `FrequencyTunable`. A Refined Abstraction that needs channel selection accepts `ChannelSelectable`; a tuning abstraction accepts `FrequencyTunable`. These capabilities extend the contract according to real needs without bloating the shared interface.

A good rule for choosing a cut line is to group operations that serve the same responsibility within the same interface. If operations have different lifecycles, units, error rules, or reasons to change, consider splitting them. Conversely, do not create one interface per method if they are always used together and share the same reason to change.

## 8. Step-by-Step Refactoring Process

To reduce risk when migrating a working inheritance tree to Bridge, refactor in sequence:

1. **List combined classes.** Record subclasses and identify each dimension of variation encoded in class names or the inheritance tree.
2. **Classify behaviors.** Mark high-level behaviors, primitive operations, and specific capabilities.
3. **Choose the cut line.** Define the contract the abstraction needs to call. Keep the contract small, semantically stable, and independent of concrete classes.
4. **Create the Implementor interface.** Define primitive operations and conventions for state, parameters, limits, and errors.
5. **Move device state and details.** Have each device class implement the interface; keep hardware data and communication inside the Concrete Implementor.
6. **Replace inheritance with composition.** The Abstraction accepts the Implementor via constructor and delegates instead of extending a device class.
7. **Keep abstraction variants separate.** Create Refined Abstractions for control styles with different high-level behaviors.
8. **Extract optional capabilities.** Do not force unsupported implementors to provide dummy methods.
9. **Move instantiation to the composition root.** Pair abstraction and implementation at a single configuration point.
10. **Run regression tests.** Compare behavior before and after refactoring for key combinations, including state and boundary rules.

You do not need to delete all legacy classes right at the start. You can create the interface, have legacy classes implement it, switch the abstraction to accept the interface, and only then remove combined classes that are no longer needed. Small steps make it easier to pinpoint where any error arises.

## 9. Checking Whether the Cut Line Is Right

After refactoring, check for the following signals:

| Signal | Assessment |
|---|---|
| Adding a new device only requires adding a Concrete Implementor and updating wiring configuration | The cut line is usually appropriate. |
| Adding a new control style does not require modifying device classes | The two dimensions have been separated fairly independently. |
| Abstraction has many `instanceof` branches by device | The contract is insufficient or the abstraction still depends on concrete details. |
| Implementor has to throw `UnsupportedOperationException` for many methods | The interface may be merging different capabilities. |
| Every subclass differs only by a pair of choices | The inheritance tree may still encode combinations rather than independent variants. |
| An overly broad interface contains APIs of many devices | The cut line is too broad; split by capability. |
| An abstraction must hold many fragmented, unrelated collaborators | The cut line may be too fine-grained or responsibilities are not grouped properly. |

A good cut line does not necessarily produce the fewest interfaces. It produces the contract the abstraction needs, with stable semantics, allowing dimensions to change independently without touching unrelated parts.

## 10. Common Mistakes When Choosing a Cut Line

**Designing the interface from existing classes.** Creating `TelevisionInterface` merely because `Television` already exists can copy the concrete API verbatim rather than expressing the abstraction's needs. Start from the calls the abstraction actually needs.

**Moving all behavior to the Implementor.** If the Implementor receives a high-level command like `performAdvancedRemoteWorkflow()`, it may have absorbed the Abstraction's responsibility. Keep orchestration logic on the abstraction side and delegate only primitive operations.

**Putting all behavior in the Abstraction.** When the abstraction has `if/else` per device, the cut line has not separated execution. Move device-dependent operations down into Concrete Implementors.

**Cutting across an invariant that must stay together.** If a group of operations must change atomically to preserve consistent state, do not split them into multiple independent collaborators just to keep interfaces small. Keep them within one capability or one method with a clear contract.

**Creating Bridge when there is only one stable dimension of variation.** If there is only one device type and no other backend is anticipated, a simple abstraction may be easier to understand. Bridge pays off when both dimensions genuinely need to evolve independently.

## 11. Review Checklist

- Dimensions of variation are clearly identified before refactoring.
- The cut line sits between high-level behavior and primitive operations.
- The Implementor interface contains only the operations the abstraction needs.
- Concrete Implementors own device state and details.
- Refined Abstractions represent high-level variants, not per-device pairs.
- Specific capabilities are separated when needed.
- The composition root pairs both sides via composition.
- Clients do not need to check Concrete Implementor types.
- Legacy combinations still satisfy behavior and contracts after refactoring.

## Conclusion

Choose the cut line to create the Implementor interface by analyzing reasons for change and the operations the abstraction genuinely needs. Keep high-level behavior in the Abstraction, move primitive operations and device state into Concrete Implementors, separate specific capabilities when needed, and connect both sides via composition. A proper cut line ensures that adding a new control style or device no longer requires creating classes for every combination, while keeping the contract small and stable enough for components to be interchangeable.
