# Building BasicRemote and AdvancedRemote on the Same Device Contract

The Bridge pattern can be illustrated with a remote control and multiple devices. Users want to interact with devices through high-level functions such as powering on/off, increasing volume, or muting. Both TVs and radios support those foundational operations, though how they carry them out may differ.

If a separate class is created for every pair of remote and device, the number of classes grows with the number of combinations. For example, with two remote types `BasicRemote`, `AdvancedRemote` and two devices `Tv`, `Radio`, inheritance-based pairing can lead to `BasicRemoteForTv`, `BasicRemoteForRadio`, `AdvancedRemoteForTv`, and `AdvancedRemoteForRadio`.

Bridge separates the two dimensions of variation. The remote side provides the API the user interacts with; the device side provides the shared `Device` contract. Both `BasicRemote` and `AdvancedRemote` work with `Device`, while both `Tv` and `Radio` implement that contract. Through composition, we can pair any remote type with any compatible device.

## 1. Identifying the two dimensions of variation

Before writing classes, identify what can change independently:

| Dimension | Variants in the example | Question this dimension addresses |
|---|---|---|
| Abstraction | `BasicRemote`, `AdvancedRemote` | What control features does the user have? |
| Implementation | `Tv`, `Radio` | How does the device perform power and volume operations? |

The abstraction side can continue expanding. For instance, a `VoiceRemote` can add voice commands. The implementation side can also expand with `Projector`, `Speaker`, or another device sharing the same foundational capabilities.

The connection point is the `Device` contract. The remote relies only on the operations published by the contract; it does not need to know whether it is communicating with a TV or a radio.

## 2. Designing the Device contract

In this example, devices support foundational operations:

- Power on.
- Power off.
- Check power state.
- Read volume.
- Set volume.

We declare those operations with a Java interface:

~~~java
interface Device {
    void powerOn();
    void powerOff();
    boolean isOn();
    int getVolume();
    void setVolume(int volume);
}
~~~

`Device` plays the **Implementor** role in Bridge. It describes what a compatible device must provide. The contract must also have clear semantics:

| Method | Convention |
|---|---|
| `powerOn()` | After a successful call, `isOn()` returns `true` |
| `powerOff()` | After a successful call, `isOn()` returns `false` |
| `isOn()` | Returns the current power state |
| `getVolume()` | Returns volume in the range 0 to 100 |
| `setVolume(int)` | Accepts values from 0 to 100; out-of-range values are rejected with `IllegalArgumentException` |

These conventions matter because `RemoteControl` relies on them. If one device uses a 0–10 volume scale while another uses 0–100 without conversion, the same volume-up command will have different meanings. Different internal scales can be used, but the ConcreteImplementor must convert them to satisfy the shared contract.

## 3. Implementing ConcreteImplementor for TV and radio

`Tv` and `Radio` are two **ConcreteImplementor** classes. Both implement `Device`, yet can maintain state and invoke hardware in their own ways.

~~~java
final class Tv implements Device {
    private boolean on;
    private int volume = 20;

    @Override
    public void powerOn() {
        on = true;
        System.out.println("TV: powered on");
    }

    @Override
    public void powerOff() {
        on = false;
        System.out.println("TV: powered off");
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
        validateVolume(volume);
        this.volume = volume;
        System.out.println("TV: volume = " + this.volume);
    }

    private void validateVolume(int volume) {
        if (volume < 0 || volume > 100) {
            throw new IllegalArgumentException(
                    "volume must be between 0 and 100"
            );
        }
    }
}

final class Radio implements Device {
    private boolean on;
    private int volume = 10;

    @Override
    public void powerOn() {
        on = true;
        System.out.println("Radio: powered on");
    }

    @Override
    public void powerOff() {
        on = false;
        System.out.println("Radio: powered off");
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
        if (volume < 0 || volume > 100) {
            throw new IllegalArgumentException(
                    "volume must be between 0 and 100"
            );
        }
        this.volume = volume;
        System.out.println("Radio: volume = " + this.volume);
    }
}
~~~

Both classes hold power and volume state in the illustrative example. In a real system, `Tv.powerOn()` might call a networked TV control SDK, whereas `Radio.powerOn()` might send a command to an audio device. Those details belong to the ConcreteImplementor; the `Device` contract stays the same.

`setVolume()` follows the same value domain. Validation is repeated in both classes to illustrate that each implementation must guard its own contract. In production code, shared validation can be extracted into a helper function if doing so does not introduce unnecessary coupling between classes.

## 4. Building the RemoteControl Abstraction with composition

`RemoteControl` is the **Abstraction**. It holds a reference to `Device` and coordinates high-level operations by invoking methods of that contract.

~~~java
abstract class RemoteControl {
    private Device device;

    protected RemoteControl(Device device) {
        connect(device);
    }

    public final void connect(Device device) {
        this.device = java.util.Objects.requireNonNull(device, "device");
    }

    public final void pressPower() {
        if (device.isOn()) {
            device.powerOff();
        } else {
            device.powerOn();
        }
    }

    protected final void changeVolume(int delta) {
        int nextVolume = device.getVolume() + delta;
        setVolume(nextVolume);
    }

    protected final void setVolume(int volume) {
        int boundedVolume = Math.max(0, Math.min(100, volume));
        device.setVolume(boundedVolume);
    }
}
~~~

There are three noteworthy points:

1. The `device` field has type `Device`, not `Tv` or `Radio`.
2. `RemoteControl` uses composition: it holds a `Device` object and delegates operations to it.
3. The `connect()` method allows switching devices at runtime. If the application does not need to change backends after initialization, you can make the field `final` and omit this method to bind a single device for the remote's entire lifecycle.

`changeVolume()` adds the delta to the current volume and clamps the result within the valid range. Therefore, `BasicRemote` and `AdvancedRemote` do not need to handle the 0–100 bounds themselves. The device class still validates the range to protect its contract even if called from another client.

## 5. Building BasicRemote and AdvancedRemote

The two remote classes are **RefinedAbstraction** classes. They inherit the API and delegation mechanism from `RemoteControl`, then add their own control behaviors.

~~~java
final class BasicRemote extends RemoteControl {
    BasicRemote(Device device) {
        super(device);
    }

    public void volumeUp() {
        changeVolume(10);
    }

    public void volumeDown() {
        changeVolume(-10);
    }
}

final class AdvancedRemote extends RemoteControl {
    AdvancedRemote(Device device) {
        super(device);
    }

    public void volumeUp() {
        changeVolume(5);
    }

    public void volumeDown() {
        changeVolume(-5);
    }

    public void mute() {
        setVolume(0);
    }
}
~~~

`BasicRemote` adjusts volume in steps of 10. `AdvancedRemote` adjusts in steps of 5 and adds a mute operation. Both use the same `Device`, so no per-device versions are needed.

In this example, `RemoteControl` is the base class on the abstraction side. `BasicRemote` and `AdvancedRemote` extend it to expand control capabilities. Inheritance happens only within the abstraction side; the relationship between abstraction and implementation remains composition via the `device` field.

## 6. Combining remote types with devices

We can combine each remote with each device:

| | `Tv` | `Radio` |
|---|---|---|
| `BasicRemote` | Basic TV control | Basic radio control |
| `AdvancedRemote` | Advanced TV control | Advanced radio control |

Usage example:

~~~java
public class RemoteBridgeDemo {
    public static void main(String[] args) {
        Device tv = new Tv();
        Device radio = new Radio();

        BasicRemote basic = new BasicRemote(tv);
        basic.pressPower();
        basic.volumeUp();

        // The same BasicRemote can connect to the radio.
        basic.connect(radio);
        basic.pressPower();
        basic.volumeDown();

        AdvancedRemote advanced = new AdvancedRemote(tv);
        advanced.pressPower();
        advanced.volumeUp();
        advanced.mute();

        // AdvancedRemote also works with the radio.
        advanced.connect(radio);
        advanced.pressPower();
        advanced.volumeUp();
    }
}
~~~

When `basic.pressPower()` is called, `RemoteControl` reads the state via `Device.isOn()`. If the device is off, it calls `Device.powerOn()`; the actual object is `Tv`, so `Tv.powerOn()` executes. When `basic.connect(radio)` is called, the reference switches to `Radio`. Subsequent calls go to `Radio` without modifying `BasicRemote`.

Similarly, `AdvancedRemote.mute()` calls `setVolume(0)` in the abstraction. This method delegates to `Device.setVolume(0)`, and then the TV or radio performs the change in its own way.

## 7. Tracking the roles in Bridge

General class diagram:

~~~mermaid
classDiagram
    class RemoteControl {
        -Device device
        +connect(Device)
        +pressPower()
        #changeVolume(delta)
        #setVolume(volume)
    }
    class BasicRemote {
        +volumeUp()
        +volumeDown()
    }
    class AdvancedRemote {
        +volumeUp()
        +volumeDown()
        +mute()
    }
    class Device {
        <<interface>>
        +powerOn()
        +powerOff()
        +isOn()
        +getVolume()
        +setVolume(volume)
    }
    class Tv
    class Radio
    RemoteControl *--> Device : composition
    BasicRemote --|> RemoteControl
    AdvancedRemote --|> RemoteControl
    Tv ..|> Device
    Radio ..|> Device
~~~

| Component | Role in Bridge | Responsibility |
|---|---|---|
| `RemoteControl` | Abstraction | Holds the `Device` reference and coordinates common operations |
| `BasicRemote` | RefinedAbstraction | Provides basic control |
| `AdvancedRemote` | RefinedAbstraction | Adds features such as mute |
| `Device` | Implementor | Declares foundational operations for remotes |
| `Tv` | ConcreteImplementor | Executes operations on TV |
| `Radio` | ConcreteImplementor | Executes operations on radio |

## 8. Why not create a class for each pair?

If inheritance is used to pair each remote with each device, two remote types and two device types require four combined classes. With five remote types and six device types, the number of combined classes can grow to 30.

With Bridge, each dimension is extended separately:

- Add `VoiceRemote` by extending `RemoteControl`.
- Add `Projector` by implementing `Device`.
- Then combine `VoiceRemote` with `Projector` via the constructor without creating `VoiceRemoteForProjector`.

If there are `m` abstraction variants and `n` concrete implementations, inheritance-based pairing may require up to `m × n` classes. Bridge keeps classes across both sides on the order of `m + n` (excluding base classes and supporting types). This is beneficial when both dimensions genuinely need to scale independently.

## 9. Design rules to uphold

**Keep the Device contract at the foundational operation level.** Do not add `showChannelGuide()` to `Device` if only TV supports it while radio has no equivalent concept. If there are optional capability groups, split capability interfaces such as `ChannelSelectable` and let appropriate abstractions use them when needed.

**Do not let RemoteControl inspect concrete classes.** Branches like `if (device instanceof Tv)` or `if (device instanceof Radio)` couple the abstraction to concrete implementations. If an operation is needed for every device, put it in the shared contract. If only some devices support it, model that capability explicitly.

**Maintain consistent semantics.** The same `setVolume(50)` call must mean the same volume level per the contract across all devices. ConcreteImplementors are responsible for converting to internal scales if hardware uses a different representation.

**Be explicit about device switching.** `connect()` fits when users can re-pair a remote with another device at runtime. If the connection must stay fixed, use a `final` field and accept `Device` only through the constructor. Do not swap backends in the middle of an ongoing operation sequence if doing so breaks control-session consistency.

**Do not put control logic inside TV or radio.** `Tv` and `Radio` are responsible for powering on/off or changing volume. Deciding whether a remote steps by 5 or 10, or has a mute button, belongs to the abstraction side.

## 10. Testing the two dimensions independently

Bridge can be tested by verifying that each side extends without modifying the other side.

### Testing the implementation side

- `Tv` properly implements `powerOn`, `powerOff`, and `isOn` state.
- `Radio` follows the same state convention.
- Both return volumes within 0–100.
- Both reject negative values or values greater than 100.

### Testing the abstraction side

- `BasicRemote` increases and decreases volume in steps of 10.
- `AdvancedRemote` increases and decreases in steps of 5.
- `AdvancedRemote.mute()` sets volume to 0.
- Both remotes control a `Tv` and a `Radio`.
- After `connect()` to another device, subsequent commands go to the new device.

A helpful technique is creating a `FakeDevice` implementing `Device` to record calls. We can then test `BasicRemote` and `AdvancedRemote` without physical devices. Afterward, run separate tests for `Tv` and `Radio` to verify each ConcreteImplementor upholds the contract.

## 11. When should you use this structure?

Bridge fits when an application has multiple remote types and multiple device types, and both dimensions are likely to evolve independently. It is especially useful when inheritance combinations begin multiplying or when you want to swap devices without changing control logic.

If there is only one fixed remote and one fixed device, introducing multiple classes and interfaces may not be necessary yet. Apply Bridge when independence between the two dimensions brings practical value: adding a remote type requires no edits to devices, and adding a device requires no re-creation of every remote type.

When reading Java code, identify roles by relationships: `RemoteControl` holds a `Device`, `BasicRemote` and `AdvancedRemote` extend the abstraction, and `Tv` and `Radio` implement the `Device` contract. This composition link is what enables both sides to combine without being tied to concrete pairs.
