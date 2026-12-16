# Implementing Television and Radio with Device-Specific State

In the **Bridge** pattern, the control side and the device side are separated into two dimensions that can vary independently. The Abstraction defines common control operations, while the Implementor describes the foundational operations the abstraction needs. Each Concrete Implementor manages the state and execution logic of its specific device.

This lesson implements two devices: `Television` and `Radio`. Both have on/off power state and volume, yet each also holds device-specific state: the TV stores the current channel being watched, and the radio stores the current frequency being tuned. We will place the shared part in the `Device` contract, separate device-specific capabilities into specialized interfaces, and connect them with remote controls via composition.

## 1. Separating shared and device-specific parts

Before writing classes, distinguish state and behavior belonging to all devices from what only makes sense for a single device type.

| Element | Television | Radio | Place in design |
|---|---|---|---|
| Power on/off state | Yes | Yes | `Device` |
| Volume | Yes | Yes | `Device` |
| TV channel | Yes | No | `TelevisionCapability` |
| Frequency MHz | No | Yes | `RadioCapability` |
| Physical power mechanism | Per TV hardware | Per radio circuitry | Concrete Implementor |

`Device` contains only the shared contract. `TelevisionCapability` and `RadioCapability` extend that contract with their specific operations. Thus, a TV abstraction can require channel-selection capability; a radio abstraction can require frequency-tuning capability. There is no need to force all devices to expose the same unsuitable set of methods.

## 2. Bridge structure for Television and Radio

```mermaid
classDiagram
    class RemoteControl~D~ {
        <<Abstraction>>
        -D device
        +power()
        +volumeUp()
        +volumeDown()
    }
    class TelevisionRemote~D~ {
        <<Refined Abstraction>>
        +nextChannel()
    }
    class RadioRemote~D~ {
        <<Refined Abstraction>>
        +nextStation()
    }
    class Device {
        <<Implementor>>
        +isEnabled() boolean
        +enable()
        +disable()
        +volume() int
        +setVolume(int)
    }
    class TelevisionCapability {
        <<Capability>>
        +channel() int
        +selectChannel(int)
    }
    class RadioCapability {
        <<Capability>>
        +frequencyMHz() double
        +tune(double)
    }
    class Television {
        <<Concrete Implementor>>
        -enabled
        -volume
        -channel
    }
    class Radio {
        <<Concrete Implementor>>
        -enabled
        -volume
        -frequencyMHz
    }
    RemoteControl <|-- TelevisionRemote
    RemoteControl <|-- RadioRemote
    RemoteControl o--> Device
    Device <|-- TelevisionCapability
    Device <|-- RadioCapability
    TelevisionCapability <|.. Television
    RadioCapability <|.. Radio
```

`RemoteControl` holds a reference to a `Device` via composition. It handles shared operations and delegates state changes to the device. `TelevisionRemote` and `RadioRemote` are two Refined Abstractions providing device-specific operations for each device type. The two device classes own their own state.

## 3. Implementing the contract and device-specific state in Java

The example below can be saved as `BridgeRemoteDevicesExample.java`. Each device keeps `private` fields, so only the class itself can mutate its internal state.

```java
public final class BridgeRemoteDevicesExample {
    public interface Device {
        boolean isEnabled();
        void enable();
        void disable();
        int volume();
        void setVolume(int percent);
    }

    public interface TelevisionCapability extends Device {
        int channel();
        void selectChannel(int channel);
    }

    public interface RadioCapability extends Device {
        double frequencyMHz();
        void tune(double frequencyMHz);
    }

    public static final class Television
            implements TelevisionCapability {
        private boolean enabled;
        private int volume = 25;
        private int channel = 5;

        @Override
        public boolean isEnabled() {
            return enabled;
        }

        @Override
        public void enable() {
            enabled = true;
        }

        @Override
        public void disable() {
            enabled = false;
        }

        @Override
        public int volume() {
            return volume;
        }

        @Override
        public void setVolume(int percent) {
            volume = Math.max(0, Math.min(100, percent));
        }

        @Override
        public int channel() {
            return channel;
        }

        @Override
        public void selectChannel(int channel) {
            if (channel < 1 || channel > 999) {
                throw new IllegalArgumentException(
                        "Channel must be between 1 and 999");
            }
            this.channel = channel;
        }
    }

    public static final class Radio implements RadioCapability {
        private boolean enabled;
        private int volume = 12;
        private double frequencyMHz = 99.5;

        @Override
        public boolean isEnabled() {
            return enabled;
        }

        @Override
        public void enable() {
            enabled = true;
        }

        @Override
        public void disable() {
            enabled = false;
        }

        @Override
        public int volume() {
            return volume;
        }

        @Override
        public void setVolume(int percent) {
            volume = Math.max(0, Math.min(100, percent));
        }

        @Override
        public double frequencyMHz() {
            return frequencyMHz;
        }

        @Override
        public void tune(double frequencyMHz) {
            if (frequencyMHz < 87.5 || frequencyMHz > 108.0) {
                throw new IllegalArgumentException(
                        "Frequency must be between 87.5 and 108.0 MHz");
            }
            this.frequencyMHz = frequencyMHz;
        }
    }

    public static abstract class RemoteControl<D extends Device> {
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

        public final void volumeUp() {
            device.setVolume(device.volume() + 5);
        }

        public final void volumeDown() {
            device.setVolume(device.volume() - 5);
        }

        protected final D device() {
            return device;
        }
    }

    public static final class TelevisionRemote<D extends TelevisionCapability>
            extends RemoteControl<D> {
        public TelevisionRemote(D device) {
            super(device);
        }

        public void nextChannel() {
            int next = device().channel() >= 999
                    ? 1 : device().channel() + 1;
            device().selectChannel(next);
        }
    }

    public static final class RadioRemote<D extends RadioCapability>
            extends RemoteControl<D> {
        public RadioRemote(D device) {
            super(device);
        }

        public void nextStation() {
            double next = Math.round(
                    (device().frequencyMHz() + 0.1) * 10.0) / 10.0;
            if (next > 108.0) {
                next = 87.5;
            }
            device().tune(next);
        }
    }

    public static final class Client {
        public static void operate(RemoteControl<? extends Device> remote) {
            remote.power();
            remote.volumeUp();
        }
    }

    public static void main(String[] args) {
        Television television = new Television();
        Radio radio = new Radio();

        TelevisionRemote<Television> televisionRemote =
                new TelevisionRemote<>(television);
        RadioRemote<Radio> radioRemote = new RadioRemote<>(radio);

        Client.operate(televisionRemote);
        televisionRemote.nextChannel();

        Client.operate(radioRemote);
        radioRemote.nextStation();

        System.out.printf(
                "TV: enabled=%s, volume=%d, channel=%d%n",
                television.isEnabled(), television.volume(),
                television.channel());
        System.out.printf(
                "Radio: enabled=%s, volume=%d, frequency=%.1f MHz%n",
                radio.isEnabled(), radio.volume(), radio.frequencyMHz());
    }
}
```

In this example, the two devices have distinct fields:

- `Television`: `enabled`, `volume`, `channel`.
- `Radio`: `enabled`, `volume`, `frequencyMHz`.

State is not stored inside `RemoteControl`. The remote only holds a reference to the device and calls contract methods. When Client operates the TV, `Television` methods update TV state; when Client operates the radio, `Radio` methods update radio state.

## 4. Tracing state across an interaction

The initial values in the example make each device's independent state clear:

| State | Television | Radio |
|---|---:|---:|
| Initial power state | `false` | `false` |
| Initial volume | 25 | 12 |
| Initial channel / frequency | Channel 5 | 99.5 MHz |

After `Client.operate(...)`, the remote powers on the device and increases volume by 5. Then `nextChannel()` affects only the TV; `nextStation()` affects only the radio.

| After operations | Television | Radio |
|---|---:|---:|
| Power state | `true` | `true` |
| Volume | 30 | 17 |
| Channel / frequency | Channel 6 | 99.6 MHz |

These illustrative values show that the same high-level call can be handled through the shared `Device` contract, while specialized state is retained and mutated by the right Concrete Implementor. Creating another `Television` instance gives it its own separate state, sharing neither channel nor volume with the previous TV.

## 5. Why not put channel and frequency into the same Device?

A simpler but less suitable design might define:

```java
interface Device {
    boolean isEnabled();
    void enable();
    void disable();
    int volume();
    void setVolume(int value);
    int channel();
    void selectChannel(int channel);
    double frequencyMHz();
    void tune(double frequencyMHz);
}
```

This interface forces TV to provide radio frequency tuning and radio to provide TV channel selection. One of the two devices would have to throw `UnsupportedOperationException`, return dummy values, or ignore calls. Then Client cannot tell from the `Device` type alone which operations are actually supported.

Separating `TelevisionCapability` and `RadioCapability` clarifies the contract. `TelevisionRemote` requires a device with channel-selection capability; `RadioRemote` requires a device with frequency-tuning capability. Generic constraints let the compiler catch pairing the wrong device type at compile time.

## 6. State belongs to the Concrete Implementor

Each Concrete Implementor should own the data reflecting the state of the device it simulates or controls. In the example:

- `Television` is responsible for storing current channel, volume, and power state.
- `Radio` is responsible for storing current frequency, volume, and power state.
- `RemoteControl` does not keep a duplicate copy of that state; it reads and updates it through the interface.

If the Abstraction holds its own `currentChannel` variable while `Television` also stores `channel`, the two can drift out of sync. For example, if the TV changes channels via a physical button or another app, the remote would still hold the stale value. Establish a single owner of state and expose query or mutation operations via an appropriate contract.

In real device-control systems, state inside a Concrete Implementor may be confirmed hardware state, desired state, or cached state. The contract should clearly state the meaning of `isEnabled()` and state-reading methods. Do not assume that sending a command successfully means the hardware has finished executing it if the protocol is asynchronous.

## 7. Extending with another device type

Suppose we need to add a networked music player. If that device supports power on/off and volume but has no channels or frequencies, we can create `NetworkSpeaker implements Device` and add an appropriate Refined Abstraction if dedicated operations like choosing an audio source are needed.

Extension steps:

1. Implement `Device` for power state and volume.
2. Create a separate capability if the device has extra operations the Abstraction needs to use.
3. Create a Refined Abstraction only when new high-level behavior has a clear responsibility.
4. Wire implementation and abstraction via constructor at the application's composition root.
5. Verify that existing Clients can continue using `RemoteControl` without knowing the new device class name.

Bridge does not require all devices to share the exact same features. It requires paired classes to satisfy the contract used by that specific abstraction.

## 8. Testing state independence

A few simple checks can verify that each Concrete Implementor manages its own state:

```java
Television firstTv = new Television();
Television secondTv = new Television();
Radio radio = new Radio();

TelevisionRemote<Television> firstRemote =
        new TelevisionRemote<>(firstTv);
TelevisionRemote<Television> secondRemote =
        new TelevisionRemote<>(secondTv);
RadioRemote<Radio> radioRemote = new RadioRemote<>(radio);

firstRemote.power();
firstRemote.nextChannel();
radioRemote.power();
radioRemote.nextStation();

assert firstTv.isEnabled();
assert firstTv.channel() == 6;
assert !secondTv.isEnabled();
assert secondTv.channel() == 5;
assert radio.isEnabled();
assert Math.abs(radio.frequencyMHz() - 99.6) < 0.0001;
```

This snippet assumes assertions are enabled (`java -ea`). It verifies that operating one remote does not alter another device's state, even when two devices are of the same type. Additional tests should cover volume limits, valid channel ranges, and supported frequency bands.

## 9. Common mistakes when implementing Television and Radio

**Putting all state inside RemoteControl.** If the remote holds `enabled`, `volume`, `channel`, and `frequency`, it knows details of multiple device types. Let the Concrete Implementor own the corresponding state.

**Using a shared state field across multiple devices.** Two TV or radio instances need independent state. Do not use `static` variables for per-device state unless it is genuinely shared domain data.

**Putting all device-specific operations into Device.** A TV does not need to tune radio frequencies; a radio does not need to select TV channels. Split capabilities so each abstraction receives only the right implementor type.

**Letting Refined Abstraction check concrete classes.** Branches like `if (device instanceof Television)` inside a remote reduce extensibility. Use capability interfaces and type constraints.

**Not defining state bounds.** Negative volume, channel 0, or out-of-band frequencies can produce invalid states. Concrete Implementors must validate or normalize inputs according to the published contract.

## 10. Review checklist

- `Device` contains only shared operations that both Television and Radio can perform.
- Specific state for TV and radio is stored in the appropriate Concrete Implementor.
- `TelevisionCapability` and `RadioCapability` describe device-specific operations.
- Remote controls hold references to the abstraction/implementor via composition.
- Client uses high-level operations without inspecting concrete device classes.
- Volume, channel, and frequency bounds are explicitly validated.
- Device instances of the same type still maintain independent state.
- Tests verify both shared behavior and device-specific behavior.

## Conclusion

Television and Radio can share a common contract for power and volume, yet each device must maintain its own state and provide its specialized capabilities. Bridge connects those devices with remote controls via composition: the abstraction handles shared operations, Refined Abstractions add appropriate behaviors, and Concrete Implementors manage state and execution details. This separation enables adding new devices without mixing state or forcing every class to support operations that do not belong to it.
