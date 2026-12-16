# Handling Devices Lacking a Capability Required by a Remote Type

## The problem when pairing remotes with devices

A remote-control system may support many operations: power on/off, volume up, mute, channel switching, or brightness adjustment. Devices, however, have different sets of capabilities. A TV may support power, volume, and channels; a radio supports power and volume; a projector may support only power.

If every device had to implement a single interface containing every operation, devices lacking a capability would have to write empty methods, return dummy values, or throw `UnsupportedOperationException`. For example:

```java
interface Device {
    void powerOn();
    void powerOff();
    void volumeUp();
    void mute();
    void nextChannel();
}

final class Projector implements Device {
    public void powerOn() { /* turn on projector */ }
    public void powerOff() { /* turn off projector */ }

    public void volumeUp() {
        throw new UnsupportedOperationException("No volume control");
    }

    public void mute() {
        throw new UnsupportedOperationException("No audio output");
    }

    public void nextChannel() {
        // Projector has no channel tuner.
    }
}
```

This interface allows `Projector` to compile, yet it fails to fulfill what the `Device` type promises. A `RemoteControl` accepting `Device` can call `mute()` and only discover at runtime that the device does not support it.

Bridge separates two axes of change: remote types and how devices carry out operations. For this separation to be meaningful, the Implementor contract must accurately model capabilities. A remote requiring volume needs an Implementor with volume capability; a power-only device cannot be paired with that remote.

## Splitting Implementor by capability

Instead of one overly broad `Device` interface, divide the contract into interfaces grouped by meaningful behaviors:

```java
interface PowerDevice {
    void powerOn();
    void powerOff();
    boolean isPoweredOn();
}

interface VolumeDevice extends PowerDevice {
    // positive delta to increase, negative delta to decrease; device clamps volume level.
    void adjustVolume(int delta);
    void setMuted(boolean muted);
}

interface ChannelDevice extends PowerDevice {
    void nextChannel();
    void previousChannel();
}
```

`VolumeDevice` and `ChannelDevice` extend `PowerDevice` because in this example, volume and channel operations only make sense when the device has power control. Each capability has its own contract, so a device only needs to implement the capabilities that actually exist.

```mermaid
classDiagram
    class PowerDevice {
        <<interface>>
        +powerOn()
        +powerOff()
        +isPoweredOn() boolean
    }
    class VolumeDevice {
        <<interface>>
        +adjustVolume(delta)
        +setMuted(muted)
    }
    class ChannelDevice {
        <<interface>>
        +nextChannel()
        +previousChannel()
    }
    class Projector
    class Radio
    class Television

    PowerDevice <|.. Projector
    PowerDevice <|-- VolumeDevice
    PowerDevice <|-- ChannelDevice
    VolumeDevice <|.. Radio
    VolumeDevice <|.. Television
    ChannelDevice <|.. Television
```

In this structure:

- `Projector` implements only `PowerDevice`.
- `Radio` implements `VolumeDevice`, and therefore also has power capability.
- `Television` implements both `VolumeDevice` and `ChannelDevice`.

A device lacking volume capability does not have to pretend to support volume. Interface types express that directly when objects are wired together.

## Pairing remotes with the right capability using Bridge

The Abstraction side represents remote types. Each remote type accepts an Implementor possessing the minimum capabilities it requires.

```mermaid
classDiagram
    class PowerRemote~D~ {
        -D device
        +powerOn()
        +powerOff()
    }
    class VolumeRemote~D~ {
        +volumeUp()
        +volumeDown()
        +mute()
    }
    class ChannelRemote~D~ {
        +nextChannel()
        +previousChannel()
    }
    class TheaterRemote~D~ {
        +nextChannel()
        +volumeUp()
    }
    class PowerDevice
    class VolumeDevice
    class ChannelDevice

    PowerRemote <|-- VolumeRemote
    PowerRemote <|-- ChannelRemote
    VolumeRemote <|-- TheaterRemote
    PowerRemote --> PowerDevice : holds Implementor
    VolumeRemote ..> VolumeDevice : requires capability
    ChannelRemote ..> ChannelDevice : requires capability
    TheaterRemote ..> ChannelDevice : requires additional capability
```

In Java, generic type bounds can express this constraint. `PowerRemote` accepts any `PowerDevice`; `VolumeRemote` accepts only types implementing `VolumeDevice`; `ChannelRemote` accepts only `ChannelDevice`. A theater remote requiring both volume and channel control can use an intersection type bound.

## Complete Java example

The following example nests types inside an outer class so it can be saved as `BridgeRemotesAndDevicesDemo.java`. The code uses Java 8 or later.

```java
import java.util.Objects;
import java.util.Optional;

public class BridgeRemotesAndDevicesDemo {
    // Base Implementor and capability interfaces.
    interface PowerDevice {
        void powerOn();
        void powerOff();
        boolean isPoweredOn();
    }

    interface VolumeDevice extends PowerDevice {
        void adjustVolume(int delta);
        void setMuted(boolean muted);
    }

    interface ChannelDevice extends PowerDevice {
        void nextChannel();
        void previousChannel();
    }

    // Power-only device.
    static final class Projector implements PowerDevice {
        private boolean on;

        @Override
        public void powerOn() {
            on = true;
            System.out.println("Projector: on");
        }

        @Override
        public void powerOff() {
            on = false;
            System.out.println("Projector: off");
        }

        @Override
        public boolean isPoweredOn() {
            return on;
        }
    }

    // Radio has power and volume, but no channel switching in this example.
    static final class Radio implements VolumeDevice {
        private boolean on;
        private int volume = 10;
        private boolean muted;

        @Override
        public void powerOn() {
            on = true;
            System.out.println("Radio: on");
        }

        @Override
        public void powerOff() {
            on = false;
            System.out.println("Radio: off");
        }

        @Override
        public boolean isPoweredOn() {
            return on;
        }

        @Override
        public void adjustVolume(int delta) {
            volume = Math.max(0, Math.min(30, volume + delta));
            System.out.println("Radio volume=" + volume);
        }

        @Override
        public void setMuted(boolean muted) {
            this.muted = muted;
            System.out.println("Radio muted=" + muted);
        }
    }

    // TV has power, volume, and channel switching.
    static final class Television implements VolumeDevice, ChannelDevice {
        private boolean on;
        private int volume = 20;
        private int channel = 1;
        private boolean muted;

        @Override
        public void powerOn() {
            on = true;
            System.out.println("TV: on");
        }

        @Override
        public void powerOff() {
            on = false;
            System.out.println("TV: off");
        }

        @Override
        public boolean isPoweredOn() {
            return on;
        }

        @Override
        public void adjustVolume(int delta) {
            volume = Math.max(0, Math.min(100, volume + delta));
            System.out.println("TV volume=" + volume);
        }

        @Override
        public void setMuted(boolean muted) {
            this.muted = muted;
            System.out.println("TV muted=" + muted);
        }

        @Override
        public void nextChannel() {
            channel++;
            System.out.println("TV channel=" + channel);
        }

        @Override
        public void previousChannel() {
            channel = Math.max(1, channel - 1);
            System.out.println("TV channel=" + channel);
        }
    }

    // Base Abstraction requiring only power capability.
    static class PowerRemote<D extends PowerDevice> {
        private final D device;

        PowerRemote(D device) {
            this.device = Objects.requireNonNull(device, "device");
        }

        protected final D device() {
            return device;
        }

        public void powerOn() {
            device.powerOn();
        }

        public void powerOff() {
            device.powerOff();
        }
    }

    // Refined Abstraction accepting only devices with volume.
    static class VolumeRemote<D extends VolumeDevice> extends PowerRemote<D> {
        VolumeRemote(D device) {
            super(device);
        }

        public void volumeUp() {
            device().adjustVolume(5);
        }

        public void volumeDown() {
            device().adjustVolume(-5);
        }

        public void mute() {
            device().setMuted(true);
        }
    }

    // Refined Abstraction accepting only devices with channel switching.
    static final class ChannelRemote<D extends ChannelDevice>
            extends PowerRemote<D> {
        ChannelRemote(D device) {
            super(device);
        }

        public void nextChannel() {
            device().nextChannel();
        }

        public void previousChannel() {
            device().previousChannel();
        }
    }

    // Advanced remote requiring both volume and channel switching.
    static final class TheaterRemote<D extends VolumeDevice & ChannelDevice>
            extends VolumeRemote<D> {
        TheaterRemote(D device) {
            super(device);
        }

        public void nextChannel() {
            device().nextChannel();
        }

        public void previousChannel() {
            device().previousChannel();
        }
    }

    // Capability lookup port when device type is only known at runtime.
    interface CapabilityCatalog {
        <T> Optional<T> find(Class<T> capabilityType);
    }

    static final class SingleDeviceCatalog implements CapabilityCatalog {
        private final Object device;

        SingleDeviceCatalog(Object device) {
            this.device = Objects.requireNonNull(device, "device");
        }

        @Override
        public <T> Optional<T> find(Class<T> capabilityType) {
            Objects.requireNonNull(capabilityType, "capabilityType");
            if (capabilityType.isInstance(device)) {
                return Optional.of(capabilityType.cast(device));
            }
            return Optional.empty();
        }
    }

    static Optional<VolumeRemote<VolumeDevice>> createVolumeRemote(
            CapabilityCatalog catalog) {
        return catalog.find(VolumeDevice.class)
                .map(device -> new VolumeRemote<VolumeDevice>(device));
    }

    public static void main(String[] args) {
        Projector projector = new Projector();
        Radio radio = new Radio();
        Television tv = new Television();

        // Static wiring: compiler verifies the required capabilities.
        PowerRemote<Projector> projectorRemote = new PowerRemote<>(projector);
        VolumeRemote<Radio> radioRemote = new VolumeRemote<>(radio);
        TheaterRemote<Television> tvRemote = new TheaterRemote<>(tv);

        projectorRemote.powerOn();
        radioRemote.powerOn();
        radioRemote.volumeUp();
        radioRemote.mute();
        tvRemote.powerOn();
        tvRemote.volumeUp();
        tvRemote.nextChannel();

        // Dynamic wiring: a device without volume will not produce a VolumeRemote.
        Optional<VolumeRemote<VolumeDevice>> projectorVolume =
                createVolumeRemote(new SingleDeviceCatalog(projector));
        if (!projectorVolume.isPresent()) {
            System.out.println("Projector: volume controls unavailable");
        }

        createVolumeRemote(new SingleDeviceCatalog(radio))
                .ifPresent(VolumeRemote::volumeUp);
    }
}
```

In the static wiring example, the following line does not compile because `Projector` implements only `PowerDevice`, not `VolumeDevice`:

```java
// Invalid: Projector does not satisfy the bound D extends VolumeDevice.
// VolumeRemote<Projector> remote = new VolumeRemote<>(projector);
```

Generic bounds make configuration errors detectable at compile time. `PowerRemote<Projector>` remains valid because powering on/off is precisely the capability the projector provides.

## Choosing how to handle a device missing a capability

Not every case of a missing capability calls for the same reaction. Consider whether the capability is mandatory or optional for the remote type.

| Situation | Appropriate handling |
|---|---|
| Remote only needs power on/off; device has `PowerDevice` | Create `PowerRemote`. |
| Remote has volume buttons; device has `VolumeDevice` | Create `VolumeRemote` or a suitable extended remote type. |
| Remote requires volume, but device lacks `VolumeDevice` | Do not pair that remote type; report invalid configuration or choose a less capable remote if business rules allow. |
| UI displays features based on the connected device | Query capabilities at runtime; only display and create controls for real capabilities. |
| Device has a legacy API with equivalent semantics but different names or call shapes | Use an Adapter to translate the legacy API into the capability interface. |
| The capability belongs to another device in the same system | Pair the Abstraction with multiple Implementors, such as projector power and amplifier volume. |

If volume is a mandatory requirement, a factory should reject the configuration when no `VolumeDevice` is found, including a message stating which capability the device lacks. If volume is only optional, the application can use `PowerRemote` and hide the volume buttons. Do not keep a `VolumeRemote` with a no-op `volumeUp()` method because clients will assume the operation took effect.

## Pairing multiple devices when a capability lives elsewhere

A screening room may have a projector supporting only power and a separate amplifier supporting volume. There is no need to pretend the projector has volume. A high-level remote can coordinate two separate capability-bearing objects:

```java
final class PresentationRemote {
    private final PowerRemote<Projector> projector;
    private final VolumeRemote<Radio> audio;

    PresentationRemote(Projector projector, Radio audioDevice) {
        this.projector = new PowerRemote<>(projector);
        this.audio = new VolumeRemote<>(audioDevice);
    }

    void startPresentation() {
        projector.powerOn();
        audio.powerOn();
    }

    void volumeUp() {
        audio.volumeUp();
    }

    void stopPresentation() {
        audio.powerOff();
        projector.powerOff();
    }
}
```

In this example, `PresentationRemote` coordinates two small Bridges: one for projector power, one for audio-device volume. If powering on one device succeeds while the other fails, the system must define an error-handling policy or compensating action. Having multiple Implementors does not automatically create an atomic transaction.

## Runtime capability lookup

When an application works with hot-plugged devices, plugins, or network devices discovered at runtime, concrete types may be unknown at compile time. In that case, a port such as `CapabilityCatalog` can query capabilities from a driver or device metadata.

`find(VolumeDevice.class)` returns `Optional` to clearly represent both outcomes: the device has volume capability or it does not. A factory converts a discovered capability into the corresponding Abstraction. Clients handle `Optional.empty()` at configuration time or when updating the UI, instead of scattering `instanceof` checks and `supportsVolume` flags across business logic.

Distinguish two situations:

- **Capability not supported:** the device does not advertise `VolumeDevice`; a `VolumeRemote` cannot be created for it.
- **Temporarily unavailable:** the device has `VolumeDevice` but is disconnected, turned off, or experiencing a hardware fault. Calls can raise `DeviceUnavailableException` or an appropriate operational error.

Do not turn connectivity errors into an "unsupported" result. Capability is a property of the device; ability to execute a command at a given moment is an operational state.

## When should you use Adapter?

Adapter is useful when a device genuinely possesses the needed capability, yet its existing API does not match the contract the Abstraction expects. For example, a legacy driver with `setAudioLevel(int)` can be wrapped by an adapter implementing `VolumeDevice` that translates `adjustVolume(delta)` into the corresponding volume-level update.

Adapter only translates an existing capability. If a projector has no speaker and cannot adjust audio, an adapter cannot conjure volume by renaming a power method. In that case, use another audio device, choose a simpler remote, or reject the configuration.

## Testing pairing and behavior

Verify both type constraints and runtime behavior:

1. `PowerRemote` works with `Projector`, `Radio`, and `Television` because all three have `PowerDevice`.
2. `VolumeRemote` works with `Radio` and `Television`; it cannot be instantiated with `Projector` in statically typed Java code.
3. `ChannelRemote` accepts only devices implementing `ChannelDevice`.
4. `TheaterRemote` accepts only devices implementing both `VolumeDevice` and `ChannelDevice`.
5. Capability lookup returns `Optional.empty()` for the projector when requesting volume.
6. When a device has a capability but loses connection, operations must report a clear operational error instead of silently ignoring the call.
7. If a remote coordinates multiple devices, test the case where one operation succeeds and the next fails to verify the recovery policy.

Fake implementors can be used for each capability to check that the Abstraction invokes the right operations. This testing requires no physical hardware and also confirms that a remote type depends only on the capabilities it truly requires.

## Common design mistakes

- **One interface containing every control button:** simple devices must write empty methods or throw exceptions for unsupported operations.
- **Checking capabilities in every operation:** `if (supportsVolume)` logic gets duplicated across the Abstraction and easily missed on a call path.
- **Creating the remote before discovering the missing capability:** misconfiguration surfaces only when the user presses a button.
- **Using dummy values to fake a capability:** `volumeUp()` doing nothing or returning `0` misleads clients about the outcome.
- **Confusing a missing capability with a temporarily disconnected device:** the two cases need different handling and error messages.
- **Using Adapter to invent functionality:** Adapter converts an existing API; it does not create hardware or behavior the device lacks.
- **Creating a class for every remote-and-device combination:** connecting the two hierarchies with composition and capability contracts avoids classes like `ProjectorPowerRemote`, `RadioVolumeRemote`, or `TvTheaterRemote`.

## Key takeaways

When a remote type requires a capability that a device lacks, model that capability as a separate contract and pair Abstractions only with Implementors satisfying the contract. Generic type bounds catch invalid configurations at compile time; capability lookup handles devices known only at runtime. If the feature is optional, choose a simpler remote or hide the operation. If the feature is mandatory, reject the configuration explicitly. Adapter is appropriate only when a device has equivalent behavior behind an incompatible API.
