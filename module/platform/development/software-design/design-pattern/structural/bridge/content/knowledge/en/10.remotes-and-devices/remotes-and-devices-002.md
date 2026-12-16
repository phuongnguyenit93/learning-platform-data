# Designing Device with Power, Volume, and State Contracts

In the remote-control example of the **Bridge** pattern, the abstraction side consists of remote types such as **BasicRemote** and **AdvancedRemote**. The implementor side consists of the devices a remote can operate, such as a TV and a radio. The **Device** interface defines the common capabilities that remotes need: powering on, powering off, reading power state, reading volume, and setting volume.

A good Device contract must clarify both method signatures and their semantics. If **powerOn()** turns on the TV but puts the radio into standby mode, or **setVolume(80)** is interpreted differently across devices, the abstraction cannot delegate reliably. Bridge only enables swapping implementors when concrete implementations adhere to a clear behavioral contract.

## 1. Identifying truly shared capabilities

Start from the operations that the abstraction needs to perform. For a basic remote control, typical requirements are:

- Turn the device on or off.
- Know whether the device is currently on or off.
- Read the current volume level.
- Change the volume level.

That is the right scope for the **Device** contract in this lesson. Device-specific operations, such as switching a TV's HDMI input or selecting a radio band, should not automatically be placed into the shared interface if the abstraction does not need them.

| Capability | Shared meaning | Example operations in Device |
|---|---|---|
| Power | Transition the device to on or off state | **powerOn()**, **powerOff()** |
| State | Read the current power state | **powerState()** |
| Volume | Read the current volume level | **volume()** |
| Volume adjustment | Set the volume level on a unified scale | **setVolume(level)** |

A shared contract should reflect capabilities that implementors can all provide with the same meaning. If a device has no volume, do not force it to pretend to support **setVolume()** and throw **UnsupportedOperationException**. You can split the volume capability into a separate interface, or only pair devices that have volume with a volume-controlling abstraction.

## 2. Specifying the semantics of the Device contract

A Java interface only describes method names, parameter types, and return types. The contract must also explain pre- and post-call state. To keep the example consistent, we establish these rules:

- A new device starts in the **OFF** state.
- The initial volume level is **20**, within the range **0** to **100**.
- **powerOn()** transitions the state to **ON**; **powerOff()** transitions the state to **OFF**.
- Calling **powerOn()** when already on or **powerOff()** when already off causes no state change. Both operations are idempotent.
- **powerState()** always returns the current power state.
- **volume()** returns the stored volume level, even while the device is off.
- **setVolume(level)** is valid for **0 <= level <= 100**. Out-of-range values are rejected with **IllegalArgumentException**.
- Changing the volume does not automatically power the device on or off. Powering on/off does not automatically reset the volume.

These rules allow the abstraction to use TVs and radios in the same way. A concrete implementor may send different commands to hardware, but the observable results through the contract must be consistent.

| Method | Precondition | Postcondition |
|---|---|---|
| **powerOn()** | No specific device state required | Power state is **ON** |
| **powerOff()** | No specific device state required | Power state is **OFF** |
| **powerState()** | None | Returns **ON** or **OFF** reflecting current state |
| **volume()** | None | Returns an integer in **0..100** |
| **setVolume(level)** | **level** in **0..100** | Volume equals **level**; power state unchanged |

If **setVolume()** receives an invalid value, the operation must fail and preserve the previously observable state. This contract avoids one implementor clamping values while another rejects them, which would cause identical calls to behave differently.

## 3. Distinguishing power state from volume level

Power state and volume are two independent pieces of state:

- **powerState()** indicates whether the device is active or off.
- **volume()** indicates the stored volume level used when playing audio.

For example, a TV that is off can still retain a volume level of **35**. When turned back on, the device continues using that level. If **powerOff()** reset the volume to **0**, control behavior would violate the contract's convention.

We use the **PowerState** enum instead of a boolean so the state names clearly express meaning:

~~~java
enum PowerState {
    ON,
    OFF
}
~~~

In a real system, additional states such as **STANDBY**, **STARTING**, **SHUTTING_DOWN**, or **UNAVAILABLE** might be needed. Only add those states when the abstraction and client need to distinguish them. If all implementors must support the same enum, ensure those states carry equivalent meaning across all devices.

## 4. Device as the Implementor in Bridge

**Remote** is the abstraction because it exposes control operations at the level clients need. **Device** is the implementor contract because it defines the operations to which the remote delegates. **TvDevice** and **RadioDevice** are concrete implementors.

~~~mermaid
classDiagram
    class Remote {
        <<Abstraction>>
        #Device device
        +togglePower()
        +volumeUp()
        +volumeDown()
    }
    class BasicRemote
    class AdvancedRemote {
        +mute()
    }
    class Device {
        <<Implementor>>
        +powerOn()
        +powerOff()
        +powerState() PowerState
        +volume() int
        +setVolume(level)
    }
    class TvDevice
    class RadioDevice

    Remote <|-- BasicRemote
    Remote <|-- AdvancedRemote
    Device <|.. TvDevice
    Device <|.. RadioDevice
    Remote --> Device : composition / delegation
~~~

There are two separate extension axes:

- Abstraction side: add new remote types by extending **Remote**.
- Implementor side: add new devices by implementing **Device**.

**Remote** only holds a reference of type **Device**. It does not need to know whether the concrete object is **TvDevice** or **RadioDevice**, and should not instantiate those classes inside its constructor.

## 5. Complete Java example

The example below simulates TV and radio using in-memory state. **AbstractDevice** holds the common contract rules. Two concrete device classes provide hooks to send device-specific commands. The remote classes use only the **Device** interface.

~~~java
import java.util.Objects;

public class RemoteDeviceBridgeDemo {
    enum PowerState {
        ON,
        OFF
    }

    // Implementor contract: shared behavior needed by Remote.
    interface Device {
        void powerOn();
        void powerOff();
        PowerState powerState();
        int volume();
        void setVolume(int level);
    }

    // Holds shared state semantics and validation for all devices.
    abstract static class AbstractDevice implements Device {
        private PowerState powerState = PowerState.OFF;
        private int volume = 20;

        @Override
        public final void powerOn() {
            if (powerState != PowerState.ON) {
                applyPower(true);
                powerState = PowerState.ON;
            }
        }

        @Override
        public final void powerOff() {
            if (powerState != PowerState.OFF) {
                applyPower(false);
                powerState = PowerState.OFF;
            }
        }

        @Override
        public final PowerState powerState() {
            return powerState;
        }

        @Override
        public final int volume() {
            return volume;
        }

        @Override
        public final void setVolume(int level) {
            if (level < 0 || level > 100) {
                throw new IllegalArgumentException(
                        "volume must be between 0 and 100");
            }

            if (level != volume) {
                applyVolume(level);
                volume = level;
            }
        }

        // Concrete devices translate generic requests into specific commands.
        protected abstract void applyPower(boolean enabled);

        protected abstract void applyVolume(int level);
    }

    // Concrete Implementor: commands for TV.
    static final class TvDevice extends AbstractDevice {
        @Override
        protected void applyPower(boolean enabled) {
            System.out.println("TV power command: "
                    + (enabled ? "ON" : "OFF"));
        }

        @Override
        protected void applyVolume(int level) {
            System.out.println("TV volume command: " + level);
        }
    }

    // Concrete Implementor: commands for radio.
    static final class RadioDevice extends AbstractDevice {
        @Override
        protected void applyPower(boolean enabled) {
            System.out.println("Radio power command: "
                    + (enabled ? "ON" : "OFF"));
        }

        @Override
        protected void applyVolume(int level) {
            System.out.println("Radio volume command: " + level);
        }
    }

    // Abstraction: high-level control operations.
    abstract static class Remote {
        protected final Device device;

        protected Remote(Device device) {
            this.device = Objects.requireNonNull(device, "device");
        }

        public final void togglePower() {
            if (device.powerState() == PowerState.ON) {
                device.powerOff();
            } else {
                device.powerOn();
            }
        }

        public final void volumeUp() {
            device.setVolume(Math.min(100, device.volume() + 5));
        }

        public final void volumeDown() {
            device.setVolume(Math.max(0, device.volume() - 5));
        }
    }

    // Refined Abstraction: basic remote.
    static final class BasicRemote extends Remote {
        BasicRemote(Device device) {
            super(device);
        }
    }

    // Refined Abstraction: advanced remote.
    static final class AdvancedRemote extends Remote {
        AdvancedRemote(Device device) {
            super(device);
        }

        public void mute() {
            device.setVolume(0);
        }
    }

    public static void main(String[] args) {
        Device tv = new TvDevice();
        Device radio = new RadioDevice();

        Remote tvRemote = new BasicRemote(tv);
        AdvancedRemote radioRemote = new AdvancedRemote(radio);

        tvRemote.togglePower();
        tvRemote.volumeUp();

        radioRemote.togglePower();
        radioRemote.volumeUp();
        radioRemote.mute();

        System.out.println("TV: " + tv.powerState()
                + ", volume=" + tv.volume());
        System.out.println("Radio: " + radio.powerState()
                + ", volume=" + radio.volume());
    }
}
~~~

### Reading the delegation flow

When the client calls **tvRemote.volumeUp()**:

1. **Remote.volumeUp()** reads the volume level via **Device.volume()**.
2. **Remote** computes the new level and clamps it within **0..100**.
3. **Remote** calls **Device.setVolume(level)**.
4. The runtime object is **TvDevice**; it receives the request via **AbstractDevice** and sends the corresponding TV command.

When calling the same operation on the radio, the control flow on the abstraction side remains unchanged. The final command is routed to **RadioDevice**. This is the point of an implementor contract: the abstraction relies on a stable set of behaviors, while each concrete implementor decides how to carry them out.

**AbstractDevice** centralizes shared rules such as volume bounds, initial state, and power on/off idempotency. The two concrete classes only handle device-specific commands. In a real system, the hook methods can call an SDK, driver, or device API.

## 6. Verifying the contract across multiple concrete implementors

Do not merely verify that TV and radio have enough methods to compile. Test the exact same behavior against every implementor. For example, a simple contract test suite can verify:

1. A new device is in state **OFF** with volume **20**.
2. Calling **powerOn()** twice still leaves the state **ON**.
3. Setting volume to **65** reads back as **65**.
4. Calling **powerOff()** does not alter the stored volume level.
5. Setting an out-of-range volume throws **IllegalArgumentException** and leaves the previous state unchanged.

~~~java
import java.util.function.Supplier;

final class DeviceContractChecks {
    static void assertDeviceContract(
            Supplier<RemoteDeviceBridgeDemo.Device> factory) {
        RemoteDeviceBridgeDemo.Device device = factory.get();

        if (device.powerState() != RemoteDeviceBridgeDemo.PowerState.OFF
                || device.volume() != 20) {
            throw new AssertionError("Unexpected initial device state");
        }

        device.powerOn();
        device.powerOn();
        if (device.powerState() != RemoteDeviceBridgeDemo.PowerState.ON) {
            throw new AssertionError("powerOn must result in ON");
        }

        device.setVolume(65);
        device.powerOff();
        if (device.powerState() != RemoteDeviceBridgeDemo.PowerState.OFF
                || device.volume() != 65) {
            throw new AssertionError(
                    "Power and volume must remain independent");
        }

        try {
            device.setVolume(101);
            throw new AssertionError(
                    "Out-of-range volume must be rejected");
        } catch (IllegalArgumentException expected) {
            // Error behavior is part of the contract.
        }

        if (device.volume() != 65
                || device.powerState() != RemoteDeviceBridgeDemo.PowerState.OFF) {
            throw new AssertionError("Invalid input changed device state");
        }
    }

    static void runAll() {
        assertDeviceContract(RemoteDeviceBridgeDemo.TvDevice::new);
        assertDeviceContract(RemoteDeviceBridgeDemo.RadioDevice::new);
    }
}
~~~

This is an illustrative example of a contract test; in a project, place the helper in a test class and invoke it using your test framework. If you add **ProjectorDevice**, run the same test suite against it. If the projector has no volume, do not make it pass the test by returning a dummy value; revisit the abstraction or extract an appropriate capability.

## 7. Keeping device-specific operations out of the shared contract

A TV can select HDMI inputs, change channels, or adjust brightness. A radio can select frequencies, AM/FM bands, or tune its receiver. These operations do not necessarily belong in the same contract.

If a remote abstraction needs a channel-selection operation for both TV and radio, define a sufficiently clear shared meaning—such as **selectChannel(int channel)**—and ensure both implementors share the same interpretation. If only a subset of devices supports it, use a separate capability:

~~~java
interface ChannelSelectable {
    void selectChannel(int channel);
}
~~~

A TV or radio class can additionally implement this interface. An abstraction needing channel selection can depend on **ChannelSelectable**, while an abstraction controlling only power and volume continues depending on **Device**.

Do not bloat **Device** with every operation any device might possibly offer. An overly broad interface forces implementors to provide irrelevant operations or pretend to support capabilities they lack.

## 8. Handling devices with different APIs

In practice, TV and radio APIs may differ. One SDK might use **turnOn()** and **setGain()**, while another uses **start()** and **adjustLevel()**. Bridge does not require hardware APIs to match. Concrete implementors translate those operations into the shared **Device** contract.

If a legacy library has an incompatible interface, an adapter can be placed inside the concrete implementor:

- **TvDevice** implements **Device** by calling the TV API.
- **LegacyRadioDevice** implements **Device** while translating calls to the legacy radio API.
- The adapter handles differences in naming, parameters, or sequencing of the legacy API.

Thus, the **Remote** side keeps using the exact same contract. Bridge structures the two dimensions of variation; Adapter converts the interface of an existing component. Both patterns can coexist in one design.

## 9. Common mistakes when designing Device

- **Defining signatures without defining behavior.** Two implementors may compile yet interpret **powerOff()** or **setVolume()** differently. Document pre/post-states and value bounds.
- **Letting volume operations alter power state.** If **setVolume()** on one device automatically turns power on while another does not, the abstraction cannot predict results. Keep the two pieces of state independent per the contract.
- **Using different boundary rules.** One implementor caps volume at **100**, while another allows **150**. Standardize the scale or clearly define separate capabilities.
- **Returning stale or fake state.** If **powerState()** only reflects an internal field while the device can be turned off via a physical button, the state can become stale. The implementor must synchronize or document clearly that it represents the last commanded state.
- **Throwing exceptions on shared operations unannounced.** If a device cannot adjust volume while off even though the contract permits it in any state, that implementor violates the contract.
- **Leaking hardware APIs into the abstraction.** **Remote** should not call **tvSdk.turnOn()** or **radioSdk.start()**. It only calls **Device.powerOn()**.
- **Creating an overly large interface.** Only put into the contract capabilities that the abstraction needs and every implementor can satisfy with the same meaning.

## 10. Self-check

**Scenario A:** **TvDevice.setVolume(80)** sets the volume to **80**, whereas **RadioDevice.setVolume(80)** only increases the volume by **80** units. Do both classes comply with the **Device** contract?

**Hint:** No. The same method must have the same semantics. **setVolume(level)** must set the volume level to the passed value, not perform a relative increase.

**Scenario B:** A device only supports turning power on/off and has no volume. Should **volume()** be implemented to always return **0**?

**Hint:** Not if **Device** promises every device has volume. Separate the power contract from the volume capability, or do not pair that device with an abstraction requiring volume control.

**Scenario C:** **Remote** accepts **Device** via its constructor. To add a projector, do we need to modify **Remote**?

**Hint:** No, if the projector properly implements the **Device** contract. Create **ProjectorDevice** and pass an instance of it into **Remote**. If the projector lacks a shared capability, review the contract boundary rather than adding concrete type checks inside **Remote**.

When designing **Device** for Bridge, explicitly document the semantics of power, state, and volume before implementing TV or radio classes. Then run the same contract test suite against every concrete implementor. When the abstraction can swap devices and still receive consistent behavior, the composition between **Remote** and **Device** has established a useful implementation boundary.
