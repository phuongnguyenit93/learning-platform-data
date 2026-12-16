# Limiting Inheritance Depth and Splitting Responsibilities When the Abstraction Grows Too Large

In the **Bridge** pattern, the Abstraction defines the high-level operations that the Client uses and holds a reference to the Implementor to delegate underlying work. As the Abstraction accumulates more methods, more conditional branches, and more stacked layers of subclass inheritance, this boundary can become hard to understand. A class originally created to hide implementation details risks becoming the dumping ground for every responsibility.

Good design keeps the Abstraction small and focused on the shared behavior the Client needs. Variants that truly belong to the same dimension can be represented as Refined Abstractions; independent capabilities should be separated into distinct interfaces or collaborators and combined via composition. That way, Bridge still lets the two dimensions vary independently without producing a deep, fragile inheritance tree.

## 1. Signs the Abstraction Is Growing Too Large

Consider a device-control application. Initially `RemoteControl` only needs to turn a device on and off. Later, new requirements keep arriving: volume control, channel switching, recording, voice control, network connectivity, firmware updates, and presentation control.

If every operation is added to the same base class, the Abstraction exhibits these symptoms:

- **Bloated API:** many Clients only need `power()`, yet still see methods like `record()`, `selectChannel()`, or `connectWifi()`.
- **Device-type-dependent behavior:** methods contain numerous `instanceof` checks, `switch` statements on device names, or operations meaningful only for certain implementations.
- **Unsupported methods:** subclasses must return dummy values, ignore operations, or throw `UnsupportedOperationException` for capabilities they lack.
- **Multi-level inheritance:** each layer adds a new group of features, and the next layer combines them with another device type or interaction mode.
- **Cascading changes:** adding a single new capability can force edits to the base class, multiple subclasses, and type-checking branches.

An inheritance tree can end up looking like this:

```text
RemoteControl
└── SmartRemoteControl
    └── EntertainmentRemoteControl
        └── VoiceEntertainmentRemoteControl
            ├── VoiceEntertainmentTvRemote
            └── VoiceEntertainmentProjectorRemote
```

This tree mixes multiple axes of change: control style, feature groups, interaction mode, and device type. Every new class must carry decisions from earlier layers even when some responsibilities are irrelevant to that class.

Inheritance depth has no single numeric threshold applicable to all projects. An inheritance layer can be justified if it expresses a clear specialization relationship. What to inspect is whether each layer adds an independent responsibility or depends on unpredictable state and behavior from its superclass.

## 2. Keep the Base Abstraction Focused on the Shared Contract

In Bridge, the base Abstraction should contain only high-level behavior that makes sense for every object under that contract. For device control, power on/off can be shared behavior if all devices support it. Volume adjustment is not shared behavior if a projector has no speaker or does not expose volume control.

A structure with clear boundaries might consist of:

- `RemoteControl`: shared control operations such as power on/off.
- `Device`: Implementor contract for power state and on/off operations.
- `VolumeRemote`: Refined Abstraction solely for devices with volume-adjustment capability.
- `ChannelRemote`: Refined Abstraction solely for devices with channel-selection capability.
- `Tv`, `Projector`: Concrete Implementors supplying the capabilities they actually support.

```mermaid
classDiagram
    class RemoteControl~D~ {
        <<Abstraction>>
        -D device
        +power()
    }
    class BasicRemote~D~ {
        <<Refined Abstraction>>
    }
    class VolumeRemote~D~ {
        <<Refined Abstraction>>
        +volumeUp()
        +mute()
    }
    class ChannelRemote~D~ {
        <<Refined Abstraction>>
        +nextChannel()
    }
    class Device {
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
    class ChannelTunable {
        <<Capability>>
        +channel() int
        +selectChannel(int)
    }
    class Tv
    class Projector
    RemoteControl <|-- BasicRemote
    RemoteControl <|-- VolumeRemote
    RemoteControl <|-- ChannelRemote
    RemoteControl o--> Device
    Device <|-- AdjustableVolume
    Device <|-- ChannelTunable
    AdjustableVolume <|.. Tv
    ChannelTunable <|.. Tv
    Device <|.. Projector
```

All Refined Abstractions inherit directly from the shared Abstraction. They specialize a specific group of behaviors rather than forming a sequential chain of classes accumulating features. The Implementor is split by capability so a device commits only to what it genuinely supports.

## 3. Java Example: A Small Base Class and Specialized Abstractions

The following example can be saved as `BridgeAbstractionDesign.java`. `RemoteControl` handles only power on/off. `VolumeRemote` and `ChannelRemote` extend behavior around two separate capabilities. The TV supports all three capabilities; the projector supports only power on/off.

```java
public class BridgeAbstractionDesign {
    interface Device {
        boolean isEnabled();
        void enable();
        void disable();
    }

    interface AdjustableVolume extends Device {
        int volume();
        void setVolume(int value);
    }

    interface ChannelTunable extends Device {
        int channel();
        void selectChannel(int value);
    }

    static final class Tv implements AdjustableVolume, ChannelTunable {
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

        public void selectChannel(int value) {
            if (value < 1) {
                throw new IllegalArgumentException("Channel must be positive");
            }
            channel = value;
        }
    }

    static final class Projector implements Device {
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

    static abstract class RemoteControl<D extends Device> {
        private final D device;

        protected RemoteControl(D device) {
            this.device = java.util.Objects.requireNonNull(device);
        }

        public final void power() {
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

    static final class BasicRemote<D extends Device> extends RemoteControl<D> {
        BasicRemote(D device) {
            super(device);
        }
    }

    static final class VolumeRemote<D extends AdjustableVolume>
            extends RemoteControl<D> {
        VolumeRemote(D device) {
            super(device);
        }

        public void volumeUp() {
            device().setVolume(device().volume() + 5);
        }

        public void mute() {
            device().setVolume(0);
        }
    }

    static final class ChannelRemote<D extends ChannelTunable>
            extends RemoteControl<D> {
        ChannelRemote(D device) {
            super(device);
        }

        public void nextChannel() {
            device().selectChannel(device().channel() + 1);
        }
    }

    public static void main(String[] args) {
        Tv tv = new Tv();
        Projector projector = new Projector();

        BasicRemote<Projector> projectorRemote = new BasicRemote<>(projector);
        VolumeRemote<Tv> tvVolumeRemote = new VolumeRemote<>(tv);
        ChannelRemote<Tv> tvChannelRemote = new ChannelRemote<>(tv);

        projectorRemote.power();
        tvVolumeRemote.volumeUp();
        tvChannelRemote.nextChannel();
    }
}
```

`BasicRemote<Projector>` is valid because `Projector` implements `Device`. `VolumeRemote<Tv>` is valid because `Tv` implements `AdjustableVolume`; `ChannelRemote<Tv>` requires `ChannelTunable`. Passing the projector into either specialized abstraction is rejected by the compiler because the projector does not satisfy the corresponding capability.

The example uses generic bounds to express requirements at compile time. It avoids building a `RemoteControl` class with dozens of methods and checking device types at runtime. Each abstraction publishes only the behaviors that the required implementor is guaranteed to perform.

## 4. When to Use Refined Abstraction vs. Composition

Inheritance still has a role in Bridge. Refined Abstraction fits when a variant is genuinely a specialized form of the Abstraction and adds a cohesive set of behaviors. For example, `VolumeRemote` is a kind of remote control that adds volume operations.

Composition fits better when features are independent responsibilities that can be combined in many ways. For instance, recording commands, voice recognition, and schedule synchronization can be separate collaborators. A control class can hold references to the collaborators it needs instead of creating a new subclass for every combination.

```mermaid
flowchart TD
    A[Client needs to control device] --> B[RemoteControl]
    B --> C[Device Implementor]
    B --> D{Need extra capability?}
    D -->|Volume| E[VolumeCommands]
    D -->|Channel selection| F[ChannelCommands]
    D -->|Recording| G[RecordingCommands]
    E --> H[Device or service supporting capability]
    F --> H
    G --> H
```

For example, `RecordingCommands` can depend on `RecordingCapability` instead of forcing every `RemoteControl` variant to inherit a `RecordingRemote` class. If an application needs a composite control panel, that panel can receive the required collaborators through its constructor. Adding or swapping a capability then does not require adding another inheritance layer.

Do not split every single method into a separate collaborator. Split only when a group of behaviors has an independent reason to change, lifecycle, or reusability. Too many tiny objects without distinct meaning also make a design hard to trace.

## 5. Recognizing Inheritance Along the Wrong Axis

Before adding a subclass, identify which variation it represents:

| Question | If the answer is... | Design direction |
|---|---|---|
| Is the subclass a type of abstraction with specialized high-level behavior? | Yes, and that behavior is cohesive. | Consider Refined Abstraction. |
| Does the subclass only differ by device type or platform? | Yes. | Put the difference into Concrete Implementor. |
| Does the subclass only add an optional capability? | Yes, and the capability is independent. | Split an interface/collaborator and combine via composition. |
| Does the subclass only represent an interaction mode such as voice or touch? | Yes, and that mode can vary independently. | Consider a separate collaborator or abstraction for the interaction mode. |
| Does the subclass mostly override methods to disable superclass behavior? | Yes. | Re-examine responsibility boundaries and the superclass contract. |

A well-formed subclass must obey its superclass's contract. If it frequently throws errors for inherited methods, returns dummy values, or has to inspect the type of another field, that is a sign the superclass encompasses capabilities that do not apply across all variants.

## 6. Process for Refactoring an Oversized Abstraction

When an Abstraction has already accumulated many features, you can refactor incrementally to reduce risk:

1. **List current responsibilities.** Group methods by purpose: common operations, volume control, channel selection, recording, networking, or interaction policy.
2. **Identify truly shared behavior.** Keep in the base Abstraction only operations supported by all implementors in the contract with the same semantics.
3. **Extract platform details.** Move device- or platform-dependent operations into the Implementor contract and Concrete Implementors.
4. **Extract optional capabilities.** Create small interfaces for independent groups of operations, avoiding forcing unsupported implementors to provide dummy methods.
5. **Flatten the inheritance tree.** Keep Refined Abstractions that represent genuine specialization; move independent feature groups into collaborators.
6. **Move wiring to the composition root.** Construct devices, abstractions, and collaborators at the application configuration boundary; pass required contracts into constructors.
7. **Eliminate concrete class checks.** Replace `instanceof` branches with calls through the appropriate interface or capability.
8. **Test important combinations.** Verify the Client still uses a stable abstraction and every implementor fulfills its contract.

Proceed in small steps: first create the new interface and have existing classes implement it, next migrate one group of call sites to the new contract, and finally remove obsolete methods or inheritance layers. This makes it easy to pinpoint which change broke behavior.

## 7. Pitfalls to Avoid When Flattening an Inheritance Tree

**Mechanically deleting all inheritance.** Inheritance remains useful when expressing a stable specialization relationship. The goal is to remove layers that cannot be justified by a clear responsibility, not to eliminate every Refined Abstraction.

**Turning a giant base class directly into a giant interface.** Changing `abstract class` to `interface` does not solve the problem by itself. Contracts still need to be divided into shared behavior and independent capabilities.

**Using a `Manager` or `Facade` class holding every feature.** Renaming a class does not reduce its responsibilities. A facade should only coordinate collaborators that already have clear boundaries.

**Splitting interfaces too finely.** If operations always change together and are always used together, keeping them inside one meaningful capability can be simpler.

**Letting the Client fall back to depending on Concrete Implementors.** If after refactoring the Client must inspect `Tv`, `Projector`, or a concrete driver class to invoke operations, the abstraction is not hiding implementation details properly.

## 8. Review Checklist

When reviewing a Bridge design, verify:

- Is the base Abstraction focused on a clear high-level contract?
- Does each inheritance layer represent a meaningful specialization?
- Does any subclass exist solely to combine a device type with an independent feature set?
- Are optional capabilities separated so unsupported implementors do not have to provide dummy methods?
- Does the Abstraction depend on the Implementor interface rather than concrete classes?
- Are collaborators wired at configuration boundaries rather than instantiated throughout business code?
- When adding a device type or feature, do unrelated classes need to be modified?

A shallow inheritance tree does not automatically mean good design. Quality comes from each class having an easily explainable responsibility, contracts having consistent semantics, and axes of change being connected via composition where appropriate.

## Conclusion

When an Abstraction grows bloated, identify its shared behavior, specialized variants, and independent capabilities. Keep the base class small, use Refined Abstractions for genuine specialization, extract capabilities into compact contracts, and combine independent responsibilities via composition. Inheritance depth should be treated as a signal to review responsibilities and inter-layer dependencies. Organizing the code this way preserves Bridge's ability to keep two dimensions of variation independent while making both Client code and implementation classes easier to change.
