# RefinedAbstraction: Extending High-Level Behavior on the Same Implementation Contract

In the Bridge pattern, **RefinedAbstraction** is a class that extends **Abstraction** to add or refine behaviors used by the client. It inherits the reference to the **Implementor** already held by Abstraction via composition, so it can coordinate underlying operations through the same implementation contract. As a result, a new high-level behavior can be used with multiple ConcreteImplementors without creating a separate combined class for each type.

For example, a basic remote control can power a device on and off, raise or lower the volume, and change channels. An advanced remote control can add mute functionality or favorite channel selection. Both types of remote controls work with the `Device` contract; they can control a TV or a radio without knowing concrete class details.

## 1. Where Does RefinedAbstraction Sit in Bridge?

Bridge separates two dimensions of change:

- **The abstraction dimension:** the behaviors and feature levels visible to the client. Abstraction defines the high-level interface; RefinedAbstraction inherits that interface to add or specialize behavior.
- **The implementation dimension:** the underlying operations used to execute behavior. Implementor defines the contract; ConcreteImplementor provides how it is carried out on each platform or device type.

RefinedAbstraction belongs to the abstraction dimension. It is not a new implementation of Implementor. This class reuses the Implementor reference managed by Abstraction and invokes operations through that interface.

| Component | Responsibility | Example in this lesson |
|---|---|---|
| Client | Creates and uses the appropriate abstraction | `main()` |
| Abstraction | Holds the Implementor reference and provides basic high-level behavior | `RemoteControl` |
| RefinedAbstraction | Extends or refines Abstraction's behavior | `AdvancedRemoteControl` |
| Implementor | Declares the underlying operations that Abstraction needs | `Device` |
| ConcreteImplementor | Implements the contract on a specific device type | `Television`, `Radio` |

Two relationships to distinguish:

- `AdvancedRemoteControl` **inherits from** `RemoteControl` to receive shared abstraction behavior and state.
- `RemoteControl` **holds a reference** to `Device` to delegate underlying operations.

Class diagram:

```mermaid
classDiagram
    class RemoteControl {
        -Device device
        +togglePower()
        +volumeUp()
        +volumeDown()
        +channelUp()
        +channelDown()
    }
    class AdvancedRemoteControl {
        +mute()
        +unmute()
        +selectChannel(channel)
    }
    class Device {
        <<interface>>
        +powerOn()
        +powerOff()
        +isPoweredOn() boolean
        +getVolume() int
        +setVolume(level)
        +getChannel() int
        +setChannel(channel)
    }
    class Television
    class Radio

    RemoteControl <|-- AdvancedRemoteControl
    Device <|.. Television
    Device <|.. Radio
    RemoteControl o--> Device : composition / delegation
```

The diagram illustrates an important point: `AdvancedRemoteControl` does not inherit from `Television` or `Radio`. It extends the abstraction and continues to work through `Device`. Therefore, a RefinedAbstraction class can be paired with any ConcreteImplementor that adheres to that contract.

## 2. How Does RefinedAbstraction Extend Behavior?

Abstraction typically provides basic operations by coordinating operations in Implementor. RefinedAbstraction can build higher-level behaviors out of those very operations.

In the device control example:

- `RemoteControl.togglePower()` checks the state and calls `powerOn()` or `powerOff()`.
- `RemoteControl.volumeUp()` reads the current volume, computes the new level, and calls `setVolume()`.
- `AdvancedRemoteControl.mute()` remembers the current volume and calls `setVolume(0)`.
- `AdvancedRemoteControl.selectChannel()` validates the selection and calls `setChannel()`.

The `mute()` behavior does not require a separate `mute()` operation in each device type. It is built from the existing shared contract. TV and radio only need to properly implement `getVolume()` and `setVolume()` to use this feature.

Call flow of an extended operation:

```text
Client
  -> AdvancedRemoteControl.mute()
       -> Device.getVolume()
       -> Device.setVolume(0)
            -> Television or Radio
```

RefinedAbstraction should express the high-level intent the client needs, while ConcreteImplementor is responsible for device-specific operations. If `AdvancedRemoteControl` has to check the `Television` class name or cast `Device` to `Radio`, the Bridge boundary is being broken.

## 3. Complete Java Example

The example below includes one `Device` contract, two ConcreteImplementors, and one RefinedAbstraction. All remote control operations go through the `Device` interface.

```java
import java.util.Objects;

interface Device {
    void powerOn();
    void powerOff();
    boolean isPoweredOn();
    int getVolume();
    void setVolume(int level);
    int getChannel();
    void setChannel(int channel);
}

abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = Objects.requireNonNull(device, "device");
    }

    protected final Device device() {
        return device;
    }

    public void togglePower() {
        if (device.isPoweredOn()) {
            device.powerOff();
        } else {
            device.powerOn();
        }
    }

    public void volumeUp() {
        device.setVolume(Math.min(100, device.getVolume() + 5));
    }

    public void volumeDown() {
        device.setVolume(Math.max(0, device.getVolume() - 5));
    }

    public void channelUp() {
        device.setChannel(device.getChannel() + 1);
    }

    public void channelDown() {
        device.setChannel(Math.max(1, device.getChannel() - 1));
    }
}

final class AdvancedRemoteControl extends RemoteControl {
    private int previousVolume;
    private boolean muted;

    AdvancedRemoteControl(Device device) {
        super(device);
    }

    public void mute() {
        if (!muted) {
            previousVolume = device().getVolume();
            muted = true;
        }
        device().setVolume(0);
    }

    public void unmute() {
        if (muted) {
            device().setVolume(previousVolume);
            muted = false;
        }
    }

    public void selectChannel(int channel) {
        if (channel < 1) {
            throw new IllegalArgumentException("Channel must be positive");
        }
        device().setChannel(channel);
    }
}

final class Television implements Device {
    private boolean poweredOn;
    private int volume = 20;
    private int channel = 1;

    @Override
    public void powerOn() {
        poweredOn = true;
        System.out.println("TV: power on");
    }

    @Override
    public void powerOff() {
        poweredOn = false;
        System.out.println("TV: power off");
    }

    @Override
    public boolean isPoweredOn() {
        return poweredOn;
    }

    @Override
    public int getVolume() {
        return volume;
    }

    @Override
    public void setVolume(int level) {
        if (level < 0 || level > 100) {
            throw new IllegalArgumentException("Volume must be 0..100");
        }
        volume = level;
        System.out.println("TV: volume " + volume);
    }

    @Override
    public int getChannel() {
        return channel;
    }

    @Override
    public void setChannel(int channel) {
        if (channel < 1) {
            throw new IllegalArgumentException("Channel must be positive");
        }
        this.channel = channel;
        System.out.println("TV: channel " + this.channel);
    }
}

final class Radio implements Device {
    private boolean poweredOn;
    private int volume = 20;
    private int channel = 1;

    @Override
    public void powerOn() {
        poweredOn = true;
        System.out.println("Radio: power on");
    }

    @Override
    public void powerOff() {
        poweredOn = false;
        System.out.println("Radio: power off");
    }

    @Override
    public boolean isPoweredOn() {
        return poweredOn;
    }

    @Override
    public int getVolume() {
        return volume;
    }

    @Override
    public void setVolume(int level) {
        if (level < 0 || level > 100) {
            throw new IllegalArgumentException("Volume must be 0..100");
        }
        volume = level;
        System.out.println("Radio: volume " + volume);
    }

    @Override
    public int getChannel() {
        return channel;
    }

    @Override
    public void setChannel(int channel) {
        if (channel < 1) {
            throw new IllegalArgumentException("Channel must be positive");
        }
        this.channel = channel;
        System.out.println("Radio: channel " + this.channel);
    }
}

public class RefinedAbstractionDemo {
    public static void main(String[] args) {
        AdvancedRemoteControl tvRemote =
                new AdvancedRemoteControl(new Television());
        AdvancedRemoteControl radioRemote =
                new AdvancedRemoteControl(new Radio());

        tvRemote.togglePower();
        tvRemote.selectChannel(7);
        tvRemote.volumeUp();
        tvRemote.mute();
        tvRemote.unmute();

        radioRemote.togglePower();
        radioRemote.selectChannel(3);
        radioRemote.mute();
    }
}
```

### Reading the Example by Role

`RemoteControl` holds a `device` field of type `Device`. Its constructor receives the object as a parameter and checks for null. Because this field has an interface type, the abstraction class does not depend on `Television` or `Radio`.

`AdvancedRemoteControl` inherits from `RemoteControl`, thus reusing the `device` reference via the protected `device()` method. This class adds `mute()`, `unmute()`, and `selectChannel()`. The new methods only call operations belonging to `Device`; they do not need to know whether the actual device is a TV or a radio.

`Television` and `Radio` implement the same contract. Each class independently manages its state and how it responds to operations. The two classes can have different implementations in a real system, as long as they adhere to the semantics of the methods in `Device`.

In `main()`, the same RefinedAbstraction type is instantiated twice with two different ConcreteImplementors. `AdvancedRemoteControl` still provides the same operations for both devices. When adding a new device such as `Projector`, we only need to implement `Device` if that device supports the full contract; there is no need to create `AdvancedProjectorRemoteControl` just to pair them.

## 4. When Should You Create a RefinedAbstraction?

Create a RefinedAbstraction class when there is a group of high-level behaviors that genuinely belong to how clients use the abstraction and can be built on top of the existing Implementor contract.

Suitable indicators:

1. One group of clients needs additional features, while other clients only need the basic abstraction.
2. The new feature is a coordination or refinement of underlying operations already present in Implementor.
3. The new feature makes sense for multiple ConcreteImplementors, or the implementors supporting it can be clearly scoped.
4. Behavior can be added without introducing concrete-type checks into the abstraction.

Do not create a RefinedAbstraction just to rename a method or add a meaningless intermediate layer. If the new behavior applies to all clients, consider placing it in the base Abstraction. If the behavior only applies to a subset of implementors, explicitly model that capability in the design; avoid assuming every `Device` supports an operation that the contract does not promise.

### When New Behavior Requires a Capability Not Yet in Implementor

Suppose we want to add `recordVideo()` to `AdvancedRemoteControl`, but not every device can record video. Do not cast as follows:

```java
if (device instanceof Television) {
    ((Television) device).recordVideo();
}
```

This makes RefinedAbstraction depend on a ConcreteImplementor and destroys substitutability. Consider one of the following approaches:

- If video recording is a common capability of all valid implementations in the design domain, add the operation to the appropriate contract and update ConcreteImplementors.
- If only a subset of devices support it, extract the capability into a separate interface, such as `RecordableDevice`, and design a specialized abstraction accepting that exact contract.
- If the operation does not belong to the remote control's responsibility, place it in another abstraction or service with appropriate boundaries.

Which option to choose depends on business semantics and the set of supported implementors. The goal is to keep the contract clear so RefinedAbstraction does not have to guess the capabilities of concrete classes.

## 5. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| RefinedAbstraction calls ConcreteImplementor directly | Hard to swap implementations and hard to test | Depend only on Implementor or a defined capability interface |
| Putting every new feature into the base Abstraction | Simple clients are forced to depend on an unnecessary API | Create a RefinedAbstraction when a feature is only needed by a group of clients |
| Creating a refined class for each abstraction–implementation pair | Class combinations explode again | Separate high-level variants from underlying variants and pair via composition |
| Implementor lacks operations needed for high-level behavior | RefinedAbstraction has to bypass the contract or cast | Re-evaluate the contract or split out capability interfaces |
| RefinedAbstraction stores state duplicated with ConcreteImplementor | State easily drifts out of sync | Clarify which state belongs to abstraction and which belongs to the device |

In particular, not all state should be placed in RefinedAbstraction. In the example, `muted` and `previousVolume` describe the state of the advanced control feature, so they belong to `AdvancedRemoteControl`. The actual volume state still belongs to the device and is read or updated via `Device`. If a device can have its volume changed from another controller, the application needs to define how mute state is synchronized; this simple example assumes each remote manages its own mute state.

## 6. Process for Adding a RefinedAbstraction

When extending an existing Bridge, you can follow these steps:

1. **Identify the high-level need.** Clearly state what new behavior the client needs and why the basic abstraction does not yet meet it.
2. **Find the underlying operations.** Check whether the new behavior can be built from the current Implementor contract.
3. **Choose where state lives.** Place high-level control state in RefinedAbstraction; leave hardware or platform state in ConcreteImplementor.
4. **Inherit from Abstraction.** Create the new class and use the inherited Implementor reference. Avoid creating a separate reference to a ConcreteImplementor.
5. **Implement the new behavior through the interface.** Only call operations present in the contract; validate inputs and state rules in the appropriate abstraction.
6. **Test with multiple ConcreteImplementors.** Use the same RefinedAbstraction with different implementations to confirm there are no hidden dependencies on concrete classes.

If step 2 shows a missing underlying operation, pause to review the contract or capability interfaces before writing new behavior. Do not work around that gap by directly accessing fields or private methods of a ConcreteImplementor.

## 7. Review Checklist

- [ ] RefinedAbstraction inherits from Abstraction and expresses a meaningful high-level need.
- [ ] The Implementor reference is held in Abstraction and reused via composition.
- [ ] New behavior depends only on the published contract or capability interfaces.
- [ ] There are no type casts or `instanceof` checks to identify a ConcreteImplementor.
- [ ] High-level state and underlying state are placed under the right responsibilities.
- [ ] RefinedAbstraction can be paired with multiple compatible ConcreteImplementors.
- [ ] Tests cover the new behavior and contract boundaries.

RefinedAbstraction enables Bridge to extend behavior on the client side while keeping implementations replaceable. Its value lies in adding a meaningful level of functionality on top of the same implementation contract, so high-level variants and execution mechanisms continue to evolve independently.
