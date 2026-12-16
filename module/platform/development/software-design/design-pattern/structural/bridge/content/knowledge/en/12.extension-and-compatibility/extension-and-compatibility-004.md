# Designing Capability Contracts to Express Supported Combinations

## Learning objectives

After this lesson, you will be able to:

- Explain why a shared Implementor interface should not force every device to support every operation.
- Separate the core contract from optional capabilities such as volume, channel switching, or focus adjustment.
- Design Abstractions that depend on the exact capability they need.
- Express and verify permissible Abstraction–Implementor pairs.
- Extend capabilities while keeping contracts clear and implementations substitutable.

## Problem: not every device supports every operation

In the remote control example, a `Device` interface might declare power on, power off, volume adjustment, channel switching, and focus adjustment. This can look convenient because every remote only needs to depend on a single type. However, a Projector typically has no volume or TV channels; a Speaker has no focus; a TV may support volume and channel switching but lack focus adjustment.

If every device is forced to implement one large interface, classes may have to provide meaningless methods. A method might throw `UnsupportedOperationException`, return a dummy value, or silently do nothing. At that point, interface signatures look identical while actual capabilities differ. The Abstraction must probe the device type or handle errors at runtime, making substitutability unpredictable.

Capability contracts solve this by splitting operations according to meaningful capabilities. `Device` retains only the core operations supported by every device. Specialized interfaces describe additional capabilities:

- `VolumeDevice`: can read and set volume.
- `ChannelDevice`: can read and switch channels.
- `FocusDevice`: can adjust focus.
- `VolumeChannelDevice`: combines both volume and channel-switching capabilities.

A device implements the exact interfaces corresponding to its real capabilities. A RemoteControl needing volume accepts `VolumeDevice`; it does not need to know whether the device is a TV or a Speaker.

## Separating the core contract and capability contracts

The design can be organized as follows:

| Contract | Operations | Example implementations |
|---|---|---|
| `Device` | Power on and power off | TV, Radio, Speaker, Projector |
| `VolumeDevice` | Read and set volume | TV, Speaker; Radio if equipped with audio output |
| `ChannelDevice` | Read and switch channels | TV; Radio if equipped with a tuner |
| `FocusDevice` | Read and adjust focus | Projector |
| `VolumeChannelDevice` | Combines volume and channel switching | TV having both capabilities |

Radio appears in the table as a device variant that can implement the corresponding capabilities when its hardware supports them. The Java example and factory below focus on TV, Speaker, and Projector to illustrate three distinct configurations.

Specialized interfaces extend `Device` to keep type relationships clear. A class can implement multiple capabilities. For instance, `Television` can implement `VolumeChannelDevice`; `Speaker` implements only `VolumeDevice`; `Projector` implements `FocusDevice`.

```mermaid
classDiagram
    class Device {
        <<interface>>
        +powerOn()
        +powerOff()
    }
    class VolumeDevice {
        <<interface>>
        +volume() int
        +setVolume(level)
    }
    class ChannelDevice {
        <<interface>>
        +channel() int
        +setChannel(number)
    }
    class FocusDevice {
        <<interface>>
        +focus() int
        +setFocus(level)
    }
    class VolumeChannelDevice {
        <<interface>>
    }
    class Television
    class Speaker
    class Projector
    Device <|-- VolumeDevice
    Device <|-- ChannelDevice
    Device <|-- FocusDevice
    VolumeDevice <|-- VolumeChannelDevice
    ChannelDevice <|-- VolumeChannelDevice
    VolumeChannelDevice <|.. Television
    VolumeDevice <|.. Speaker
    FocusDevice <|.. Projector
```

The diagram shows the type relationships. Bridge still has two dimensions: RemoteControls are variants on the Abstraction side; devices are variants on the Implementor side. Capabilities make explicit which contracts each combination requires.

## Designing the Abstraction around the required capability

A basic RemoteControl needs only `Device`, since it only turns power on and off. A volume remote needs `VolumeDevice`; a channel remote needs `ChannelDevice`. If a type of remote needs both operations, it can depend on `VolumeChannelDevice`.

| Abstraction | Required Implementor contract | Example compatible devices |
|---|---|---|
| `BasicRemoteControl` | `Device` | TV, Speaker, Projector |
| `VolumeRemoteControl` | `VolumeDevice` | TV, Speaker; Radio with volume |
| `ChannelRemoteControl` | `ChannelDevice` | TV; Radio with tuner |
| `FocusRemoteControl` | `FocusDevice` | Projector |
| `MediaRemoteControl` | `VolumeChannelDevice` | TV with volume and channels |

A remote should not accept `Device` and then ask whether the device supports volume if the design already knows it needs volume. Express the requirement in the parameter type or constructor contract. That way, an incompatible pair can be rejected at compile time or when the composition root validates configuration.

## Java example: capabilities and Bridge

The code below illustrates the core and capability contracts. `Television` supports volume and channel switching; `Speaker` supports volume; `Projector` supports focus adjustment.

```java
import java.util.Objects;

// Core contract supported by every device.
interface Device {
    void powerOn();
    void powerOff();
}

// Capability: device can adjust volume.
interface VolumeDevice extends Device {
    int volume();
    void setVolume(int level);
}

// Capability: device can switch channels.
interface ChannelDevice extends Device {
    int channel();
    void setChannel(int number);
}

// Capability: device can adjust focus.
interface FocusDevice extends Device {
    int focus();
    void setFocus(int level);
}

// A group of devices with both volume and channel switching.
interface VolumeChannelDevice extends VolumeDevice, ChannelDevice {
}

final class Television implements VolumeChannelDevice {
    private boolean poweredOn;
    private int volume = 20;
    private int channel = 1;

    @Override
    public void powerOn() {
        poweredOn = true;
        System.out.println("TV on");
    }

    @Override
    public void powerOff() {
        poweredOn = false;
        System.out.println("TV off");
    }

    @Override
    public int volume() {
        return volume;
    }

    @Override
    public void setVolume(int level) {
        if (level < 0 || level > 100) {
            throw new IllegalArgumentException("Volume must be between 0 and 100");
        }
        volume = level;
    }

    @Override
    public int channel() {
        return channel;
    }

    @Override
    public void setChannel(int number) {
        if (number < 1 || number > 999) {
            throw new IllegalArgumentException("Channel must be between 1 and 999");
        }
        channel = number;
    }
}

final class Speaker implements VolumeDevice {
    private boolean poweredOn;
    private int volume = 15;

    @Override
    public void powerOn() {
        poweredOn = true;
        System.out.println("Speaker on");
    }

    @Override
    public void powerOff() {
        poweredOn = false;
        System.out.println("Speaker off");
    }

    @Override
    public int volume() {
        return volume;
    }

    @Override
    public void setVolume(int level) {
        if (level < 0 || level > 100) {
            throw new IllegalArgumentException("Volume must be between 0 and 100");
        }
        volume = level;
    }
}

final class Projector implements FocusDevice {
    private boolean poweredOn;
    private int focus = 50;

    @Override
    public void powerOn() {
        poweredOn = true;
        System.out.println("Projector on");
    }

    @Override
    public void powerOff() {
        poweredOn = false;
        System.out.println("Projector off");
    }

    @Override
    public int focus() {
        return focus;
    }

    @Override
    public void setFocus(int level) {
        if (level < 0 || level > 100) {
            throw new IllegalArgumentException("Focus must be between 0 and 100");
        }
        focus = level;
    }
}

// Base Abstraction depending only on the core device contract.
abstract class RemoteControl<D extends Device> {
    protected final D device;

    protected RemoteControl(D device) {
        this.device = Objects.requireNonNull(device);
    }

    public final void powerOn() {
        device.powerOn();
    }

    public final void powerOff() {
        device.powerOff();
    }
}

final class BasicRemoteControl extends RemoteControl<Device> {
    BasicRemoteControl(Device device) {
        super(device);
    }
}

// Refined Abstraction accepting only devices with the volume capability.
final class VolumeRemoteControl extends RemoteControl<VolumeDevice> {
    VolumeRemoteControl(VolumeDevice device) {
        super(device);
    }

    public void volumeUp() {
        device.setVolume(Math.min(100, device.volume() + 5));
    }
}

final class ChannelRemoteControl extends RemoteControl<ChannelDevice> {
    ChannelRemoteControl(ChannelDevice device) {
        super(device);
    }

    public void nextChannel() {
        int next = device.channel() == 999 ? 1 : device.channel() + 1;
        device.setChannel(next);
    }
}

final class FocusRemoteControl extends RemoteControl<FocusDevice> {
    FocusRemoteControl(FocusDevice device) {
        super(device);
    }

    public void focusUp() {
        device.setFocus(Math.min(100, device.focus() + 5));
    }
}

final class MediaRemoteControl extends RemoteControl<VolumeChannelDevice> {
    MediaRemoteControl(VolumeChannelDevice device) {
        super(device);
    }

    public void volumeUp() {
        device.setVolume(Math.min(100, device.volume() + 5));
    }

    public void nextChannel() {
        int next = device.channel() == 999 ? 1 : device.channel() + 1;
        device.setChannel(next);
    }
}

public class CapabilityBridgeDemo {
    public static void main(String[] args) {
        VolumeRemoteControl speakerRemote =
                new VolumeRemoteControl(new Speaker());
        speakerRemote.powerOn();
        speakerRemote.volumeUp();

        MediaRemoteControl televisionRemote =
                new MediaRemoteControl(new Television());
        televisionRemote.powerOn();
        televisionRemote.volumeUp();
        televisionRemote.nextChannel();

        FocusRemoteControl projectorRemote =
                new FocusRemoteControl(new Projector());
        projectorRemote.powerOn();
        projectorRemote.focusUp();
    }
}
```

The constructors express the required capabilities directly. `VolumeRemoteControl` cannot accept `Projector` because `Projector` does not implement `VolumeDevice`. `FocusRemoteControl` cannot accept `Speaker`. `MediaRemoteControl` accepts only `VolumeChannelDevice`, so TV fits while Speaker does not.

This is compile-time type checking when concrete types are known. In the example, the generic parameter `D` helps `RemoteControl` preserve the device's exact capability type. Application code can still use the supertype `RemoteControl<?>` when it only needs the core operations `powerOn()` and `powerOff()`.

## The compatibility matrix is part of the design

Capabilities express what a device can do. The application still needs to define which remote types are permitted to pair with which capability sets. That rule can be expressed as a matrix:

| Remote type | TV | Speaker | Projector |
|---|---|---|---|
| Basic | Yes | Yes | Yes |
| Volume | Yes | Yes | No |
| Channel | Yes | No | No |
| Focus | No | No | Yes |
| Media (volume + channel) | Yes | No | No |

This matrix avoids the misconception that every object sharing the `Device` type supports every feature. It also becomes the basis for the factory to validate configuration and for integration tests to verify supported combinations.

## Selecting combinations at the composition root

When the device type is selected from configuration or a plugin at runtime, the compiler may not know the concrete type ahead of time. The composition root needs to validate the selected pair once and then create the appropriate Refined Abstraction. Capability probes should not be placed inside every business method.

The following factory example expresses permitted combinations clearly:

```java
final class RemoteFactory {
    private RemoteFactory() {}

    static RemoteControl<?> create(String remoteType, String deviceType) {
        if (remoteType == null || deviceType == null) {
            throw new IllegalArgumentException("Missing remote or device type");
        }

        switch (remoteType.trim().toLowerCase(java.util.Locale.ROOT)) {
            case "basic":
                return new BasicRemoteControl(createBasicDevice(deviceType));
            case "volume":
                return new VolumeRemoteControl(createVolumeDevice(deviceType));
            case "channel":
                return new ChannelRemoteControl(createChannelDevice(deviceType));
            case "focus":
                return new FocusRemoteControl(createFocusDevice(deviceType));
            case "media":
                return new MediaRemoteControl(createMediaDevice(deviceType));
            default:
                throw new IllegalArgumentException(
                        "Unsupported remote type: " + remoteType);
        }
    }

    private static Device createBasicDevice(String type) {
        switch (normalize(type)) {
            case "tv": return new Television();
            case "speaker": return new Speaker();
            case "projector": return new Projector();
            default: throw unsupported("device", type);
        }
    }

    private static VolumeDevice createVolumeDevice(String type) {
        switch (normalize(type)) {
            case "tv": return new Television();
            case "speaker": return new Speaker();
            default: throw incompatible("volume", type);
        }
    }

    private static ChannelDevice createChannelDevice(String type) {
        switch (normalize(type)) {
            case "tv": return new Television();
            default: throw incompatible("channel", type);
        }
    }

    private static FocusDevice createFocusDevice(String type) {
        switch (normalize(type)) {
            case "projector": return new Projector();
            default: throw incompatible("focus", type);
        }
    }

    private static VolumeChannelDevice createMediaDevice(String type) {
        switch (normalize(type)) {
            case "tv": return new Television();
            default: throw incompatible("media", type);
        }
    }

    private static String normalize(String value) {
        if (value == null || value.trim().isEmpty()) {
            throw new IllegalArgumentException("Missing device.type");
        }
        return value.trim().toLowerCase(java.util.Locale.ROOT);
    }

    private static IllegalArgumentException incompatible(
            String capability, String device) {
        return new IllegalArgumentException(
                "Device '" + device + "' does not support capability '"
                        + capability + "'");
    }

    private static IllegalArgumentException unsupported(
            String key, String value) {
        return new IllegalArgumentException(
                "Unsupported " + key + " value: " + value);
    }
}
```

In this example, the factory does not return a generic `Device` and let `RemoteControl` run `instanceof` checks on its own. Each branch returns the capability type required by the Refined Abstraction. If configuration specifies `remote.type=focus` with `device.type=speaker`, the factory rejects it immediately at the composition root with a clear compatibility error.

In larger systems, the switch branches can be replaced with a registry of registered factories. Each registration must declare the remote type, required capability, device instantiation method, and error reporting. The registry must still check compatibility in one centralized place.

## Rules for designing capability contracts

A good capability has a small scope and semantics clear enough for multiple implementations to satisfy:

1. **Name after the capability:** `VolumeDevice` describes adjusting volume, rather than being tied to TVs or a device vendor.
2. **Include only related operations:** a volume capability should not contain operations for changing channels or adjusting focus.
3. **Define input domains:** for example, volume from 0 to 100, channels from 1 to 999.
4. **Specify postconditions:** after `setVolume(40)` succeeds, `volume()` must return 40 under the same semantics.
5. **Specify errors and state:** invalid input must be handled consistently; hardware failures must not pretend to succeed.
6. **Combine capabilities when meaningful:** a device can implement multiple interfaces; create a combined interface only when an Abstraction genuinely needs those capabilities simultaneously.

Do not create an interface for every tiny method if it does not represent a meaningful concept or is unlikely to be used independently. Too many fragmented capabilities can also make the API hard to navigate. Split by responsibility and real variation needs.

## Extending without breaking existing implementations

When adding a new capability, such as `RecordingDevice`, consider creating a new interface instead of adding `startRecording()` to `Device`. Only devices with recording functionality implement that capability. The recording abstraction accepts `RecordingDevice`; other RemoteControls remain unaffected.

When adding an operation to an existing capability, every Concrete Implementor currently implementing that capability must be reviewed. Determine:

- Does the new operation genuinely belong to the same capability concept?
- Can a separate capability be added to avoid expanding the existing interface?
- Do the new postconditions and preconditions change how existing Abstractions use the contract?
- Do external implementations or plugins have enough time to update?

Java `default` methods can be helpful when there is a semantically valid default behavior for all implementations. However, do not use default methods that return dummy values or throw `UnsupportedOperationException` merely to avoid editing existing classes. That hides incompatibility instead of designing the right contract.

If the contract is shared across independent modules or plugins, API versioning or an adapter translating from an older version may be needed. Changing a capability's signature or semantics must be treated as a contract change, with its impact checked across all Concrete Implementors.

## Testing capabilities and supported combinations

Test across three layers:

1. **Contract tests for each capability:** every `VolumeDevice` must conform to the same volume range, postconditions, and error rules; every `ChannelDevice` must conform to the same channel range.
2. **Compatibility tests at the composition root:** permitted pairs must be created successfully; unsupported pairs must be rejected with clear messages.
3. **Bridge behavior tests:** each Refined Abstraction must delegate to the proper capability and never call operations outside the contract.

For example, `Television` must pass both volume and channel contract tests; `Speaker` only needs to pass the volume contract test; `Projector` only needs to pass the focus contract test. Then test `VolumeRemoteControl` with TV and Speaker, `ChannelRemoteControl` with TV, and verify that pairs like Focus Remote with Speaker are rejected by the factory.

There is no need to run every permutation between all devices and all RemoteControls if the compatibility matrix already excludes them. Test all supported pairs and the critical boundaries of forbidden pairs.

## Key takeaways

The `Device` contract should contain the core operations supported by every device. Capabilities such as volume, channel switching, and focus are separated into specialized interfaces. Each Refined Abstraction depends on the exact capability it needs, while Concrete Implementors implement only the capabilities they truly possess. The composition root or factory checks the compatibility matrix and wires permitted pairs. This organization keeps contracts small, avoids dummy methods, and allows Bridge to extend in both dimensions while preserving substitutability.
