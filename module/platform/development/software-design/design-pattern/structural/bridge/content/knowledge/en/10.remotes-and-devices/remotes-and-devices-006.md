# Pairing and Using Remote-Device Combinations in Java

The remote-control and device example is a concrete, intuitive way to understand Bridge. On one side are multiple types of **remotes**, such as basic remotes and advanced remotes. On the other side are multiple types of **devices**, such as TVs and radios. Each remote type can work with multiple devices if they fulfill the required operational contract.

Bridge connects both sides using composition. `RemoteControl` holds a `Device` reference and delegates power, volume, or channel-changing operations to the device. `AdvancedRemoteControl` extends high-level features—such as muting—without needing to know whether it is controlling a TV or a radio.

## Identifying the two dimensions of variation

If inheritance were used to create a class for every combination, the system could end up with classes like `BasicRemoteForTv`, `AdvancedRemoteForTv`, `BasicRemoteForRadio`, and `AdvancedRemoteForRadio`. Whenever a new remote type or device is added, the number of combined classes keeps growing.

With Bridge, we separate two hierarchies:

- **Abstraction:** `RemoteControl` defines the shared operations that clients use.
- **Refined Abstraction:** `AdvancedRemoteControl` extends control operations, such as adding `mute()`.
- **Implementor:** the `Device` interface defines the foundational operations remotes require.
- **Concrete Implementor:** `Tv` and `Radio` implement the `Device` contract according to each device's state and behavior.

```mermaid
classDiagram
    class RemoteControl {
        -Device device
        +togglePower()
        +volumeUp()
        +volumeDown()
        +channelUp()
        +connectTo(device)
    }
    class AdvancedRemoteControl {
        +mute()
    }
    class Device {
        <<interface>>
        +powerOn()
        +powerOff()
        +isEnabled()
        +getVolume()
        +setVolume(value)
        +getChannel()
        +setChannel(value)
    }
    class Tv
    class Radio
    RemoteControl <|-- AdvancedRemoteControl
    RemoteControl --> Device : reference / delegation
    Device <|.. Tv
    Device <|.. Radio
```

`RemoteControl` does not need to know the concrete class of the device. It only holds a reference to `Device` and invokes methods on that interface. Device instances are created at the composition root and can be shared by multiple remotes; a remote does not own the device's lifecycle. Java uses dynamic dispatch to route calls to the connected `Tv` or `Radio`.

## Matrix of pairable combinations

In this example, both TV and radio support power, volume, and channel switching. Therefore, both remote types can be paired with both devices:

| Remote type | TV | Radio |
|---|:---:|:---:|
| `RemoteControl` | Valid | Valid |
| `AdvancedRemoteControl` | Valid | Valid |

This matrix is complete because both devices implement every capability the remotes require. In a real system, the matrix may be incomplete. For example, if a device does not support volume, do not pretend it implements `setVolume`. Instead, extract capabilities into separate interfaces or design an abstraction that accepts only the capabilities it truly needs.

## Building Implementor and Concrete Implementors

The `Device` interface describes foundational operations. It does not include high-level operations like `mute()` because muting is a remote control feature. A remote can implement `mute()` by setting the device's volume to 0.

```java
interface Device {
    void powerOn();
    void powerOff();
    boolean isEnabled();

    int getVolume();
    void setVolume(int volume);

    int getChannel();
    void setChannel(int channel);
}
```

`Tv` and `Radio` hold their own state and implement operations appropriately:

```java
class Tv implements Device {
    private boolean enabled;
    private int volume = 20;
    private int channel = 1;

    @Override
    public void powerOn() {
        enabled = true;
        System.out.println("TV: powered on");
    }

    @Override
    public void powerOff() {
        enabled = false;
        System.out.println("TV: powered off");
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

class Radio implements Device {
    private boolean enabled;
    private int volume = 10;
    private int channel = 1;

    @Override
    public void powerOn() {
        enabled = true;
        System.out.println("Radio: powered on");
    }

    @Override
    public void powerOff() {
        enabled = false;
        System.out.println("Radio: powered off");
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
```

Each device owns its own state. The TV has its own volume and channel; the radio also has its own volume and channel. The remote only sends commands through the interface and does not keep a duplicate copy of device state.

## Building Abstraction and Refined Abstraction

`RemoteControl` is the abstraction. It receives `Device` via its constructor, stores the reference, and delegates each operation. The `connectTo` method demonstrates swapping the implementation at runtime; if the application does not need to switch devices after creation, omit this method and declare the `device` field `final`.

```java
class RemoteControl {
    private Device device;

    public RemoteControl(Device device) {
        connectTo(device);
    }

    public void connectTo(Device device) {
        this.device = java.util.Objects.requireNonNull(device, "device");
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

    protected final Device device() {
        return device;
    }
}

// Refined Abstraction: adds high-level mute() operation.
class AdvancedRemoteControl extends RemoteControl {
    public AdvancedRemoteControl(Device device) {
        super(device);
    }

    public void mute() {
        device().setVolume(0);
    }
}
```

`AdvancedRemoteControl` does not need `muteForTv()` and `muteForRadio()`. It relies solely on the `Device` contract. If a `Projector` is added later and supports the required operations, the advanced remote can operate the projector without changes.

## Pairing and using combinations in a Java program

The composition root is where concrete classes are instantiated and wired together. Clients only need to work with `RemoteControl` or `AdvancedRemoteControl`:

```java
public class BridgeRemoteDemo {
    public static void main(String[] args) {
        Device tv = new Tv();
        Device radio = new Radio();

        // The same abstraction type can pair with multiple implementors.
        RemoteControl basicTv = new RemoteControl(tv);
        RemoteControl basicRadio = new RemoteControl(radio);

        basicTv.togglePower();
        basicTv.volumeUp();
        basicTv.channelUp();

        basicRadio.togglePower();

        // Refined Abstraction also works with both devices.
        AdvancedRemoteControl advancedTv =
                new AdvancedRemoteControl(tv);
        AdvancedRemoteControl advancedRadio =
                new AdvancedRemoteControl(radio);

        advancedTv.mute();
        advancedRadio.volumeUp();

        // Swap connected implementation at runtime.
        advancedTv.connectTo(radio);
        advancedTv.togglePower();
    }
}
```

Sample output:

```text
TV: powered on
TV: volume = 30
TV: channel = 2
Radio: powered on
TV: volume = 0
Radio: volume = 20
Radio: powered off
```

In the final call, `advancedTv` was connected to `radio`. Because the radio was already powered on from `basicRadio`'s command, `togglePower()` calls `Radio.powerOff()`. The remote object remains `AdvancedRemoteControl`; only the referenced implementor object changed.

## What extends independently?

When adding a new remote type, create a refined abstraction extending `RemoteControl`. For example, `ParentalRemoteControl` could add `lockChannel()` if business logic requires it. This class still uses `Device` for foundational operations.

When adding a new device, create a class implementing `Device`, such as `Projector`. The new class defines how power, volume, and channel or input switching work according to the chosen contract. Existing remotes continue working if the projector fulfills the full contract.

This avoids creating classes for every pair such as `ParentalRemoteForProjector`, `AdvancedRemoteForProjector`, or `BasicRemoteForProjector`. Class count primarily grows with the number of variants on each side, rather than across all combinations between them.

## When a device does not support all operations

The `Device` contract in the example fits because TV and radio both have power, volume, and channels. If a device without volume is added, do not implement `getVolume()` by returning a dummy value or `setVolume()` with an empty method.

Capabilities can be separated:

```java
interface SwitchableDevice {
    void powerOn();
    void powerOff();
    boolean isEnabled();
}

interface VolumeAdjustable extends SwitchableDevice {
    int getVolume();
    void setVolume(int volume);
}
```

A power-only remote accepts `SwitchableDevice`; a remote with volume buttons accepts `VolumeAdjustable`. The wiring site must select pairs satisfying required capabilities. If device configurations are loaded dynamically, a factory can verify compatibility before creating a remote.

Do not scatter `instanceof` checks and device casts across remote methods. Capability requirements should be expressed in dependency types or validated centrally in a factory.

## Common mistakes in practice

- **Creating a class for every combination:** `AdvancedRemoteForTv`, `AdvancedRemoteForRadio` duplicate control behavior solely to pair devices. Separate the two hierarchies and use composition.
- **Having the remote instantiate the device itself:** if `RemoteControl`'s constructor calls `new Tv()`, replacing TV with radio forces modifying the abstraction. Pass `Device` from outside.
- **Checking concrete types in the abstraction:** branches like `if (device instanceof Tv)` force modifying remote behavior whenever a new device is added.
- **Putting control features into devices:** `mute()` belongs to the remote abstraction; devices only need to provide foundational operations like `setVolume()`.
- **Duplicating device state inside the remote:** if the remote stores extra `volume` or `enabled` fields, the two state copies can diverge. Devices should own actual state and remotes should query it via the contract.
- **Overly broad contract:** do not force every device to support meaningless operations. Split capabilities when device types genuinely differ.

## Testing combinations

You can test without real devices by creating a `FakeDevice` or `RecordingDevice` implementing `Device`. The fake records the last operation and received arguments.

Scenarios to verify:

1. `RemoteControl.togglePower()` calls `powerOn()` when the device is off and `powerOff()` when the device is on.
2. `volumeUp()` and `volumeDown()` read the current level and then ask the device to change volume.
3. `AdvancedRemoteControl.mute()` sets volume to 0 across all applicable implementors.
4. The same remote type works with both `Tv` and `Radio`.
5. `connectTo()` routes subsequent calls to the new device.
6. The constructor and `connectTo()` reject `null` references.

Beyond testing the abstraction with fakes, test each concrete implementor to confirm volume bounds, channel rules, and power state. An integration test can verify that the composition root creates valid pairs according to configuration.

## Distinguishing Bridge from Adapter and Strategy

**Bridge** organizes two independent dimensions of variation: remote types and device types. `RemoteControl` holds `Device` via composition so classes on both sides can extend separately.

**Adapter** converts an existing device interface into the `Device` interface the remote expects. For instance, a legacy radio library with `startReceiver()` and `setFrequency()` can be wrapped by `LegacyRadioAdapter implements Device`.

**Strategy** encapsulates an interchangeable algorithm or policy. If a remote needs to switch channel-locking policies between `StrictParentalPolicy` and `GuestPolicy`, that is a Strategy choice. Bridge still handles connecting the remote hierarchy to the device hierarchy.

After completing the example, check three things: clients call only the remote API, the abstraction depends only on the `Device` interface, and each device implements its own contract. If you can add a new remote type or a new device without creating per-pair classes, the two dimensions of variation have been properly separated with Bridge.
