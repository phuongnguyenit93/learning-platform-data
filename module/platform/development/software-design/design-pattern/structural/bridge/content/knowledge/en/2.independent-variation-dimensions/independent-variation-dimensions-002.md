# Building a Matrix of Abstraction and Implementation Combinations from Requirements

## Context: Two Dimensions of Variation in Bridge

In the **Bridge** structural design pattern, the abstraction and the implementation are organized into two hierarchies that can change independently. The abstraction describes the behavior callers invoke; the implementation provides the underlying operations to carry out that behavior. Both sides connect via composition: the abstraction holds a reference to an implementation through an interface.

The goal of this organization is to avoid creating a subclass for every combination of variants. When two dimensions evolve separately, direct inheritance between them easily causes the class count to grow as the product of the variant counts. Bridge keeps each dimension in its own hierarchy and lets objects combine them at instantiation time or when the implementation needs to change.

After this lesson, you will be able to:

- Read requirements and identify two dimensions of variation with independent reasons to change.
- Build a matrix listing the abstraction and implementation combinations that need to be supported.
- Map the matrix to `Abstraction`, `RefinedAbstraction`, `Implementor`, and `ConcreteImplementor`.
- Use composition in Java to connect or swap implementations.
- Distinguish the intent of Bridge from Adapter and Strategy.

## Start from Requirements, Not from Class Names

Suppose an application controls multiple devices. Users need two types of remote controls:

- Basic remote: turn the device on or off.
- Advanced remote: turn on or off, raise volume, and switch channels.

The application currently supports two types of devices:

- TV: has power state, volume, and TV channels.
- Radio: has power state, volume, and radio channels.

The requirements reveal two dimensions of change:

1. **Remote type** changes according to the features users are allowed to access. A future release may add voice control or administrator-only access.
2. **Device type** changes according to the hardware or integrated system. The application may add projectors, networked speakers, or devices from another manufacturer.

These two dimensions have different reasons to change. Adding remote control features does not necessarily require rewriting how to communicate with each device. Adding a device also does not necessarily require recreating every remote type.

If we combine both dimensions using inheritance, we might have to create classes like `BasicRemoteForTV`, `BasicRemoteForRadio`, `AdvancedRemoteForTV`, and `AdvancedRemoteForRadio`. As more remote types or devices are added, the number of combined classes continues to grow. With n abstraction types and m implementation types, organizing by each combination can require up to n × m classes.

## Building the Combination Matrix

A matrix turns requirements into a verifiable checklist. Place one dimension on the rows and the other on the columns. Each cell describes the required behavior when combining the two variants.

| Abstraction / Implementation | TV | Radio |
| --- | --- | --- |
| Basic remote | Power on, power off | Power on, power off |
| Advanced remote | Power on, power off, increase volume, switch channels | Power on, power off, increase volume, switch channels |

This matrix shows that all four current combinations are valid. It also helps surface design questions before writing code: do TV and Radio truly provide the same set of underlying operations? If a device does not support switching channels, the corresponding cell must be marked unsupported or conditional; never assume every combination is valid merely because an object can be passed into a constructor.

When building a matrix for a real system, explicitly record the status of each cell, such as:

- **Supported:** the combination has all required behavior.
- **Unsupported:** the combination makes no business sense.
- **Conditional:** the combination is valid only when specific configuration, permissions, or device capabilities are met.

A matrix does more than count classes. It serves as a scope-verification tool: the development team knows which combinations must be supported and where constraints must be enforced.

## Mapping the Matrix to Bridge Roles

For the device-control example, responsibilities are assigned as follows:

| Bridge Role | Component in Example | Responsibility |
| --- | --- | --- |
| `Abstraction` | `RemoteControl` | Provides high-level control operations and holds a reference to `Device`. |
| `RefinedAbstraction` | `BasicRemote`, `AdvancedRemote` | Extends control operations according to user needs. |
| `Implementor` | `Device` | Defines the underlying operations that the abstraction needs to call. |
| `ConcreteImplementor` | `Television`, `Radio` | Implements the underlying operations according to each device's characteristics. |

The Bridge connection point is the `Device` reference inside `RemoteControl`. `RemoteControl` does not need to know whether it is controlling a TV or a Radio; it only invokes operations defined by the interface. Conversely, `Television` and `Radio` do not need to know how many remote types are using them.

Bridge can still use inheritance within each dimension. `BasicRemote` and `AdvancedRemote` can inherit from `RemoteControl`; `Television` and `Radio` can both implement `Device`. What to avoid is creating a separate class for each pair, such as `AdvancedRemoteForTV`.

## Implementation in Java

The example below shows two hierarchies connected by composition. The `Device` interface describes the common operations supported by both devices in the matrix.

```java
import java.util.Objects;

public class BridgeExample {
    interface Device {
        void powerOn();
        void powerOff();
        boolean isEnabled();
        int volume();
        void setVolume(int value);
        int channel();
        void setChannel(int value);
    }

    static abstract class RemoteControl {
        private Device device;

        protected RemoteControl(Device device) {
            connect(device);
        }

        public final void connect(Device device) {
            this.device = Objects.requireNonNull(device, "device must not be null");
        }

        protected final Device device() {
            return device;
        }

        public final void togglePower() {
            if (device().isEnabled()) {
                device().powerOff();
            } else {
                device().powerOn();
            }
        }
    }

    static final class BasicRemote extends RemoteControl {
        BasicRemote(Device device) {
            super(device);
        }
    }

    static final class AdvancedRemote extends RemoteControl {
        AdvancedRemote(Device device) {
            super(device);
        }

        void volumeUp() {
            device().setVolume(device().volume() + 10);
        }

        void channelUp() {
            device().setChannel(device().channel() + 1);
        }
    }

    static final class Television implements Device {
        private boolean enabled;
        private int volume = 20;
        private int channel = 1;

        @Override
        public void powerOn() {
            enabled = true;
        }

        @Override
        public void powerOff() {
            enabled = false;
        }

        @Override
        public boolean isEnabled() {
            return enabled;
        }

        @Override
        public int volume() {
            return volume;
        }

        @Override
        public void setVolume(int value) {
            volume = Math.max(0, Math.min(100, value));
        }

        @Override
        public int channel() {
            return channel;
        }

        @Override
        public void setChannel(int value) {
            if (value >= 1) {
                channel = value;
            }
        }
    }

    static final class Radio implements Device {
        private boolean enabled;
        private int volume = 10;
        private int channel = 1;

        @Override
        public void powerOn() {
            enabled = true;
        }

        @Override
        public void powerOff() {
            enabled = false;
        }

        @Override
        public boolean isEnabled() {
            return enabled;
        }

        @Override
        public int volume() {
            return volume;
        }

        @Override
        public void setVolume(int value) {
            volume = Math.max(0, Math.min(30, value));
        }

        @Override
        public int channel() {
            return channel;
        }

        @Override
        public void setChannel(int value) {
            if (value >= 1) {
                channel = value;
            }
        }
    }

    public static void main(String[] args) {
        BasicRemote basicTv = new BasicRemote(new Television());
        BasicRemote basicRadio = new BasicRemote(new Radio());
        basicTv.togglePower();
        basicRadio.togglePower();

        AdvancedRemote advancedTv = new AdvancedRemote(new Television());
        advancedTv.togglePower();
        advancedTv.volumeUp();
        advancedTv.channelUp();

        AdvancedRemote advancedRadio = new AdvancedRemote(new Radio());
        advancedRadio.togglePower();
        advancedRadio.volumeUp();
        advancedRadio.channelUp();

        // Can connect the same remote type to a different implementation.
        advancedTv.connect(new Radio());
        advancedTv.togglePower();
        advancedTv.volumeUp();
    }
}
```

Note the following points:

1. `RemoteControl` holds `Device` in a field. This is the composition relationship forming the bridge between the two dimensions.
2. The constructor accepts `Device`, so the client chooses the concrete combination when instantiating the object. `connect` illustrates swapping the implementation after the object has been created.
3. `AdvancedRemote` only invokes operations through the interface. It does not check `instanceof Television` or `instanceof Radio` to decide how to handle them.
4. Each concrete implementation manages its own details. TV clamps volume between 0–100, whereas Radio clamps it between 0–30.
5. When `advancedTv` is connected to a `Radio`, the advanced remote behavior remains unchanged. The newly connected object supplies the concrete execution.

The snippet focuses on the Bridge structure. In a real application, operation names may need to be abstracted in domain terms; reconnecting a device may also need to handle state, permissions, or connection errors.

## Checking the Matrix When Adding Variants

Suppose the application needs to add `VoiceRemote` and `Projector`.

- When adding `VoiceRemote`, create a new class extending `RemoteControl` and reuse `Device` if the required operations already exist in the contract. There is no need to create `VoiceRemoteForTV` and `VoiceRemoteForRadio`.
- When adding `Projector`, create a concrete implementation of the appropriate interface. Existing remote types can connect to it if the projector supports the operations they call.
- Return to the matrix to mark the new cells. If the projector has no concept of channels, combining it with `AdvancedRemote` may be invalid or require an abstraction with a different feature set.

The `Device` interface in the example includes both volume and channel because both current devices support them. If future implementations have differing capabilities, do not force every class to provide empty methods or throw `UnsupportedOperationException` for nonexistent operations. Consider splitting the contract by capability—for example `PowerDevice`, `VolumeDevice`, and `ChannelDevice`—and let each abstraction depend on the capabilities it actually needs. The matrix will help determine which abstraction types can pair with which implementation types.

A practical workflow for building and using a matrix:

1. **Write down requirements that may change.** Identify parts with independent variation, such as remote interface types and device types.
2. **Name the two dimensions.** Each dimension should have a clear reason to change. If two groups always change together, they may not be two independent dimensions.
3. **List current variants.** Put abstraction variants in rows and implementation variants in columns, or vice versa.
4. **Mark every cell.** Record the behavior, condition, or unsupported status for each combination.
5. **Find the minimal implementation contract.** Include in the interface only stable operations that the abstraction needs to invoke.
6. **Separate the two hierarchies.** Build abstractions and concrete implementations separately, connecting them via composition.
7. **Test valid cells.** Exercise each supported combination and verify that invalid cells are blocked at the appropriate place.

If there are n abstraction variants and m implementation variants, Bridge typically requires roughly n + m variant classes across the two hierarchies, along with the necessary interfaces and base classes. The matrix may still have n × m cells to describe combinations, but a separate Java class is not needed for every cell. The number of valid combinations and wiring rules must still be managed explicitly.

## Distinguishing Bridge from Adapter and Strategy

All three patterns can appear alongside composition or interfaces, yet they solve different problems.

| Pattern | Primary Design Question | Intent | Example |
| --- | --- | --- | --- |
| **Bridge** | Which two dimensions of variation need to evolve independently? | Decouple abstraction from implementation so each side can extend separately. | Multiple remote types working with multiple device types. |
| **Adapter** | How do we use a class whose interface is incompatible with the interface the client needs? | Convert the interface of an existing object into a target interface. | Wrapping a legacy device library so it satisfies the application's `Device` interface. |
| **Strategy** | Which algorithms are interchangeable? | Encapsulate each algorithm and let the context pick one strategy. | Choosing a compression algorithm or pricing formula at runtime. |

Adapter is typically added when an existing component has an unsuitable interface. Bridge is typically designed when recognizing two dimensions of variation that need separation right in the system's structure. Strategy focuses on a family of interchangeable algorithms; it does not necessarily create two independent hierarchies like Bridge.

Patterns can be combined. For instance, a legacy `Radio` with an incompatible interface can be wrapped by an Adapter to become a `Device`; `RemoteControl` then uses that abstraction via a Bridge structure. A Bridge implementation can also use Strategy internally to select a specific algorithm.

## Decision Criteria and Self-Check

Bridge is appropriate when the following signs appear together:

- Requirements have at least two dimensions of variation, each extensible for its own reason.
- Clients need to work with a stable abstraction while implementation details can change.
- Combining variants via inheritance is creating many classes differing only by a combination.
- A sufficiently stable implementation interface can be defined for the abstraction to call through.

If only one dimension changes, a Strategy or a simpler structure may suffice. If the number of combinations is small, fixed, and has no need for independent extension, introducing Bridge can make the design more complex than necessary. If the primary issue is an incompatible legacy interface, consider Adapter.

Before finalizing the design, ask yourself:

1. In the matrix, which variants belong to the abstraction and which belong to the implementation? Why do they vary independently?
2. If a new abstraction type is added, which components must change? Must a combined class be created for each implementation?
3. If a new implementation is added, is the current contract sufficient? Are there any operations not supported by all implementations?
4. Which cells in the matrix are invalid, and where does the system enforce those combinations?
5. Is the problem being solved decoupling two dimensions of variation, converting an incompatible interface, or swapping an algorithm?

A good matrix grounds the decision before writing classes. Once the cells are clear, Bridge turns that matrix into two hierarchies connected by composition, allowing the abstraction and implementation to evolve independently while preserving the system's valid combinations.
