# Classifying Methods into High-Level Responsibilities and Backend Responsibilities

## Why Methods Must Be Classified Before Refactoring

As a device control system grows, a remote class may contain both user commands such as power toggle, mute, and volume up, as well as communication details for a TV or Radio. If each device type has its own remote class, control methods easily become duplicated and directly coupled to hardware.

In the **Bridge** pattern, we separate two dimensions of variation:

- **Abstraction** represents the high-level behaviors the user or client needs to invoke, such as power on/off, mute, or switching channels.
- **Implementor** defines the primitive operations the abstraction needs to carry out those behaviors.
- **ConcreteImplementor** implements those primitive operations according to a specific device, SDK, or protocol.

Before splitting classes, each method must be classified by responsibility. A method belongs to the abstraction if it expresses a policy or behavior meaningful at the control level. A method belongs to the implementor if it is a primitive operation that depends on the device's capabilities or technology. Classification is based on the method's meaning and reason to change, not merely its name or line count.

After this lesson, you will be able to:

- Inventory and classify methods in a control class that mixes user behavior with backend logic.
- Identify high-level methods, primitive operations, and details specific to a concrete backend.
- Extract the `Device` interface and move hardware calls to the implementor.
- Keep control policies in the abstraction and connect both sides via composition.
- Verify the refactoring result by pairing the same remote with multiple devices.

## Distinguishing High-Level Responsibilities from Backend Responsibilities

Ask the question: **Does this method describe what the client wants to achieve, or how a specific device executes an operation?**

For example, in a remote control system:

| Method or Responsibility | Classification | Reason |
| --- | --- | --- |
| `togglePower()` | Abstraction | Coordinates current state with a turn-on or turn-off command. |
| `mute()` and `unmute()` | RefinedAbstraction | Saves the previous volume level, sets it to 0, and restores it. |
| `volumeUp()` | Abstraction | Expresses the intent to increase volume by the step defined by the remote. |
| `nextChannel()` | Abstraction | Expresses the intent to switch to the next channel. |
| `activate()` and `deactivate()` | Implementor | Primitive power operations provided by the device. |
| `isActive()` | Implementor | Reads power state from the device. |
| `readVolume()` and `writeVolume()` | Implementor | Reads or writes volume level according to device capabilities. |
| `readChannel()` and `writeChannel()` | Implementor | Reads or sets channel in the way supported by the device. |
| Maximum volume limits, manufacturer SDK calls, sending commands over a socket | ConcreteImplementor | Details specific to the hardware or protocol. |

Some methods that only forward a single call can still reside in the abstraction. For instance, `turnOn()` is a public command of the remote, even if its body simply calls `device.activate()`. The client uses the language of the abstraction; the implementor provides the primitive operation. Two methods may both mean "turn on" while serving two different contracts.

Do not move every method containing a backend call into the implementor. `togglePower()` calls `isActive()` and then chooses `activate()` or `deactivate()`, but deciding whether to turn on or off is a high-level control policy. Reading the state and sending the command are the backend responsibilities.

## Recognizing Signs of Mixed Responsibilities in Inheritance

A legacy design might pair remote types with device types using inheritance:

```java
// Sketch of the old structure: each remote class is tightly coupled to one device.
class TelevisionRemote extends Television {
    void togglePower() {
        if (isActive()) deactivate();
        else activate();
    }

    void volumeUp() {
        writeVolume(readVolume() + 10);
    }
}

class RadioRemote extends Radio {
    void togglePower() {
        if (isActive()) deactivate();
        else activate();
    }

    void volumeUp() {
        writeVolume(readVolume() + 10);
    }
}
```

Both classes are simultaneously remotes and devices. The `togglePower()` and `volumeUp()` logic is duplicated; when adding `ProjectorRemote`, similar behaviors must be repeated. If one remote type can control multiple devices, inheritance also forces creating a class for every combination.

Signs that refactoring is needed:

- A remote class directly extends a concrete device class.
- High-level methods access manufacturer-specific fields or APIs.
- The same conditional chain or calculation appears across multiple remote classes.
- Adding a new device forces modifying existing remote classes.
- Class names represent a pair of variants such as `AdvancedRemoteForTV` or `BasicRemoteForRadio`.

## Method Classification and Extraction Process

### Step 1: List the API that clients are calling

Record commands meaningful to the user or business domain: `turnOn`, `turnOff`, `togglePower`, `mute`, `volumeUp`, `nextChannel`. These are candidates for the abstraction. They may contain policies, coordination, or simply be public commands forwarding down to the implementor.

### Step 2: Find the primitive operations

Identify the minimum capabilities every compatible device must provide. For example: reading power state, turning on, turning off, reading and setting volume, reading and setting channel. Place these operations into the `Device` interface.

### Step 3: Isolate details specific to each backend

Move SDK calls, protocols, hardware limits, and data conversions into `Television`, `Radio`, or the corresponding concrete implementor. If a TV supports volume 0–100 while a Radio supports 0–30, each concrete implementor retains that rule.

### Step 4: Keep high-level policies in the abstraction

Methods such as `togglePower()` or `mute()` remain on the remote. They use only the `Device` contract without checking concrete classes.

### Step 5: Connect via composition

The abstraction receives `Device` through its constructor and holds an interface-typed reference. The client selects the concrete implementor when instantiating the remote.

### Step 6: Verify that both dimensions can change independently

Try adding one refined abstraction and one concrete implementor. If you have to create a class for each pair, or add conditionals by device type inside the abstraction, responsibility boundaries have not been separated cleanly.

## Refactored Java Example

The example below illustrates the structure after classification. `RemoteControl` provides high-level commands; `Device` defines primitive operations; `Television` and `Radio` implement the operations with their own limits. `AdvancedRemote` extends control behavior by coordinating primitive operations.

```java
import java.util.Objects;

public class BridgeMethodClassificationExample {
    // Implementor: contract of primitive operations the remote needs.
    interface Device {
        void activate();
        void deactivate();
        boolean isActive();
        int readVolume();
        void writeVolume(int value);
        int readChannel();
        void writeChannel(int value);
    }

    // Abstraction: high-level commands used by clients.
    static abstract class RemoteControl {
        private final Device device;

        protected RemoteControl(Device device) {
            this.device = Objects.requireNonNull(device, "device");
        }

        protected final Device device() {
            return device;
        }

        public final void turnOn() {
            device.activate();
        }

        public final void turnOff() {
            device.deactivate();
        }

        public final void togglePower() {
            if (device.isActive()) {
                device.deactivate();
            } else {
                device.activate();
            }
        }
    }

    // RefinedAbstraction: advanced control policies.
    static final class AdvancedRemote extends RemoteControl {
        private boolean muted;
        private int previousVolume;

        AdvancedRemote(Device device) {
            super(device);
        }

        public void volumeUp() {
            device().writeVolume(device().readVolume() + 10);
        }

        public void nextChannel() {
            device().writeChannel(device().readChannel() + 1);
        }

        public void mute() {
            if (muted) {
                return;
            }

            int currentVolume = device().readVolume();
            device().writeVolume(0);
            previousVolume = currentVolume;
            muted = true;
        }

        public void unmute() {
            if (!muted) {
                return;
            }

            device().writeVolume(previousVolume);
            muted = false;
        }

        public boolean isMuted() {
            return muted;
        }
    }

    // ConcreteImplementor: TV-specific details and limits.
    static final class Television implements Device {
        private boolean active;
        private int volume = 20;
        private int channel = 1;

        @Override
        public void activate() {
            active = true;
        }

        @Override
        public void deactivate() {
            active = false;
        }

        @Override
        public boolean isActive() {
            return active;
        }

        @Override
        public int readVolume() {
            return volume;
        }

        @Override
        public void writeVolume(int value) {
            volume = Math.max(0, Math.min(100, value));
        }

        @Override
        public int readChannel() {
            return channel;
        }

        @Override
        public void writeChannel(int value) {
            if (value >= 1) {
                channel = value;
            }
        }
    }

    // ConcreteImplementor: same contract but different volume limit.
    static final class Radio implements Device {
        private boolean active;
        private int volume = 10;
        private int channel = 1;

        @Override
        public void activate() {
            active = true;
        }

        @Override
        public void deactivate() {
            active = false;
        }

        @Override
        public boolean isActive() {
            return active;
        }

        @Override
        public int readVolume() {
            return volume;
        }

        @Override
        public void writeVolume(int value) {
            volume = Math.max(0, Math.min(30, value));
        }

        @Override
        public int readChannel() {
            return channel;
        }

        @Override
        public void writeChannel(int value) {
            if (value >= 1) {
                channel = value;
            }
        }
    }

    public static void main(String[] args) {
        AdvancedRemote tvRemote = new AdvancedRemote(new Television());
        AdvancedRemote radioRemote = new AdvancedRemote(new Radio());

        tvRemote.turnOn();
        tvRemote.volumeUp();
        tvRemote.nextChannel();
        tvRemote.mute();
        tvRemote.unmute();

        radioRemote.togglePower();
        radioRemote.volumeUp();
        radioRemote.nextChannel();
    }
}
```

### Reading the Classification Results

| Code Piece | Responsibility | Why It Belongs There |
| --- | --- | --- |
| `RemoteControl.turnOn()` | High-level API | The client issues commands in the language of the remote. |
| `RemoteControl.togglePower()` | Abstraction policy | Reads state then decides whether to turn on or off. |
| `AdvancedRemote.mute()` | Refined abstraction policy | Saves previous volume and coordinates reading/writing volume. |
| `Device.readVolume()` | Backend contract | Provides a uniform operation for reading volume. |
| `Television.writeVolume()` | Concrete backend detail | Enforces the TV's volume limits. |
| `Radio.writeVolume()` | Concrete backend detail | Enforces the Radio's volume limits. |

Two concrete implementors can have different internal code while adhering to the semantics of `Device`. The remote does not need to know the maximum volume of a TV or Radio; it only sends a request to increase the volume. Each device is responsible for enforcing its own physical limits.

## Handling Methods That Seem to Belong to Both Sides

Some methods are easy to confuse. Consider the reason for change and the abstraction level of the behavior:

- **`volumeUp()`**: if the rule is to increase by a 10-unit step as part of the remote's UX, this is high-level behavior. The concrete implementor decides how to apply the value and hardware limits. If each device has its own step size due to physical characteristics, the step size can become a capability or parameter in the contract.
- **`setVolume(value)`**: this is a backend operation. It receives a specific level and translates it into an action appropriate for the device.
- **`togglePower()`**: this is high-level policy because it combines current state with the on/off choice. `isActive()`, `activate()`, and `deactivate()` are primitive operations.
- **`mute()`**: if mute is defined as saving the current level and setting it to 0, this is an abstraction policy. If the device has its own hardware mute mode with different semantics, the implementor contract can provide a corresponding capability.
- **`connect()` or `close()`**: usually related to backend lifecycle. They should belong to the implementor or a resource management component, unless the client is requesting a higher-level domain action such as `startDeviceSession()`.

There is no fixed list of method names that applies to every system. A method can change position as requirements evolve. Document the reason for change: does control policy change with product requirements, or do technical details change with the device?

## Refactoring Outcomes

Before refactoring, each concrete remote class carried both control behavior and a dependency on a concrete device class. After refactoring:

- High-level commands reside in `RemoteControl` or refined abstractions.
- The `Device` interface serves as a stable boundary for backend operations.
- `Television` and `Radio` are solely responsible for implementing primitive operations.
- Composition allows selecting the device when instantiating the remote.
- The same refined abstraction can work with multiple compatible concrete implementors.

If there are \(n\) remote types and \(m\) device types, an inheritance-paired structure can lead to \(n \times m\) combined classes. Bridge keeps two separate hierarchies, typically requiring around \(n + m\) variant classes along with interfaces and base classes. The matrix of combinations to test still exists; what decreases is the number of classes that must be written and maintained.

## Testing After Classification

Tests should verify both high-level behavior and backend swappability:

1. Call `togglePower()` when the device is off and assert `activate()` is called; call it again when the device is on and assert `deactivate()` is called.
2. Call `mute()` and assert the remote reads volume before writing 0.
3. Call `mute()` a second time and assert the original volume level is not overwritten.
4. Call `unmute()` and assert the previous volume level is restored.
5. Run the same abstraction test suite against a fake `Device`, `Television`, and `Radio`.
6. Verify the remote does not use `instanceof` or cast to concrete implementors.
7. Add a `Projector` or a new mock device and verify existing remotes can use it simply by implementing `Device`.

A fake or spy `Device` can record call sequences. For example, calling `togglePower()` when the device is off must call `isActive()` first and then `activate()`. Such tests confirm that high-level methods coordinate primitive operations in the right order.

## Common Classification Mistakes

| Mistake | Consequence | How to Fix |
| --- | --- | --- |
| Moving `togglePower()` down into every concrete implementor | Identical policy is duplicated across TV, Radio, and new devices | Keep the power toggle decision in the abstraction; the backend provides primitives. |
| Putting per-device volume limits inside the remote | The remote must know device types and easily grows type-based conditionals | Let concrete implementors enforce hardware limits. |
| Moving every method that calls the backend into the implementor | High-level behavior gets fragmented and hard to share | Classify by meaning and reason for change, not by whether a call occurs. |
| Putting SDK or protocol details in the abstraction | The abstraction becomes locked to a backend | Hide details inside concrete implementors. |
| Creating an overly broad backend interface with operations not all devices support | Leads to empty methods or "unsupported" errors | Split contracts by capability or define valid combinations. |
| Keeping remote inheritance from TV or Radio | The two dimensions of variation remain tightly coupled | Replace that relationship with composition via `Device`. |

## Refactoring Checklist

- [ ] List the public methods used by clients.
- [ ] Mark policy or coordination methods at the abstraction level.
- [ ] Mark primitive operations required in `Implementor`.
- [ ] Move SDK, protocol, and hardware limit details into concrete implementors.
- [ ] Keep the abstraction dependent on an interface rather than concrete device classes.
- [ ] Wire implementations via constructor or composition root.
- [ ] Test the same abstraction with multiple concrete implementors.
- [ ] Confirm no per-pair classes remain for remote–device combinations.

Classifying methods by responsibility puts Bridge refactoring on a solid foundation. The abstraction retains high-level decisions and behaviors; the backend retains primitive operations alongside technical details. When the two groups are connected via an interface and composition, each dimension can evolve independently without altering classes in the other dimension.
