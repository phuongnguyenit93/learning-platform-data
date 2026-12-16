# Replacing Inheritance Calls with Delegation via an Implementation Reference

## Goal of the Refactoring

In a legacy device-control design, a remote class might inherit directly from `Television` or `Radio` to reuse methods for powering on, reading volume, and changing channels. While this makes calling inherited methods quick, it turns the remote into a kind of device. When adding remote types or device types, classes must be paired up one-for-one and control logic gets duplicated easily.

The **Bridge** pattern replaces the inheritance relationship between remote and device with composition. The remote holds a reference to a `Device` interface; methods that previously called inherited methods directly now delegate through that reference.

The goal is not merely to change syntax from `getVolume()` to `device.getVolume()`. Responsibilities must be divided cleanly:

- The Abstraction holds control commands and remote-level policies.
- The Implementor defines the primitive operations the remote needs.
- The ConcreteImplementor holds device state, hardware limits, and specific SDK or protocol calls.

After this lesson, you will be able to:

- Identify calls and state that a remote currently inherits from a device class.
- Extract a `Device` contract from the operations actually used.
- Replace inheritance calls with delegation through an interface-typed field.
- Move hardware state and implementation details into concrete implementors.
- Refactor step by step and verify that external behavior remains intact.

## Identifying the Legacy Design

Suppose the application has a base device class and two device types. To reuse methods, the development team created remotes by inheriting from the corresponding device class:

```java
public class LegacyRemoteExample {
    static abstract class LegacyDevice {
        private boolean poweredOn;
        private int volume;
        private final int maxVolume;

        protected LegacyDevice(int initialVolume, int maxVolume) {
            this.maxVolume = maxVolume;
            setVolume(initialVolume);
        }

        public void powerOn() {
            poweredOn = true;
        }

        public void powerOff() {
            poweredOn = false;
        }

        public boolean isPoweredOn() {
            return poweredOn;
        }

        public int getVolume() {
            return volume;
        }

        public void setVolume(int value) {
            volume = Math.max(0, Math.min(maxVolume, value));
        }
    }

    static class Television extends LegacyDevice {
        Television() {
            super(20, 100);
        }
    }

    static class Radio extends LegacyDevice {
        Radio() {
            super(10, 30);
        }
    }

    static final class TelevisionRemote extends Television {
        void togglePower() {
            if (isPoweredOn()) {
                powerOff();
            } else {
                powerOn();
            }
        }

        void volumeUp() {
            setVolume(getVolume() + 10);
        }
    }

    static final class RadioRemote extends Radio {
        void togglePower() {
            if (isPoweredOn()) {
                powerOff();
            } else {
                powerOn();
            }
        }

        void volumeUp() {
            setVolume(getVolume() + 10);
        }
    }
}
```

Both remotes can call `isPoweredOn()`, `powerOn()`, `powerOff()`, `getVolume()`, and `setVolume()` without holding a device field. In exchange, `TelevisionRemote` is a `Television`, and `RadioRemote` is a `Radio`. A remote cannot be switched to control another device simply by passing a different object into its constructor.

The `togglePower()` and `volumeUp()` logic is also duplicated. If `AdvancedTelevisionRemote`, `BasicRadioRemote`, or `ProjectorRemote` are added, the number of combined classes and duplicated code blocks continues to grow.

## Mapping Inherited Calls

Before modifying code, find every inherited member that the remotes use. Classify them by meaning:

| Legacy Call or Data | Responsibility After Refactoring | How to Replace |
| --- | --- | --- |
| `isPoweredOn()` | `Device` primitive | `device.isPoweredOn()` |
| `powerOn()` | `Device` primitive | `device.powerOn()` |
| `powerOff()` | `Device` primitive | `device.powerOff()` |
| `getVolume()` | `Device` primitive | `device.getVolume()` |
| `setVolume(value)` | `Device` primitive | `device.setVolume(value)` |
| `poweredOn` field | Concrete device state | Move into `Television` or `Radio`. |
| `volume`, `maxVolume` fields | Hardware state and limits | Move into concrete device. |
| `togglePower()` | Remote policy | Keep in `RemoteControl`, call primitives via `device`. |
| `volumeUp()` | High-level remote behavior | Keep in refined abstraction, coordinating volume read and write. |

Not every inherited method belongs in the interface verbatim. Include in `Device` only the operations the abstraction needs and that every valid implementation can perform with the same semantics. Unrelated utility methods, initialization details, internal fields, or vendor-specific APIs should not appear in the shared contract.

## Extracting the Implementor Interface

Create the `Device` interface from the primitive operations the remote actually uses:

```java
interface Device {
    void powerOn();
    void powerOff();
    boolean isPoweredOn();
    int getVolume();
    void setVolume(int value);
}
```

The interface does not need to know whether a device stores power state as a boolean, sends commands over Bluetooth, or calls a manufacturer SDK. It specifies only the behavior and semantics the remote needs.

The contract should also specify key invariants. In this example, `getVolume()` returns a non-negative current volume level; `setVolume(value)` enforces the limits supported by the device; `0` means muted. If TV and Radio have different volume ranges, concrete implementors keep their own limits instead of forcing the remote to check the device type.

## Replacing Inheritance Calls with Delegation

Once the interface exists, the abstraction holds a `Device` field. The constructor receives the actual instance from outside. Every call that previously relied on inheritance is replaced by a call through the field:

```java
abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = java.util.Objects.requireNonNull(device, "device");
    }

    protected final Device device() {
        return device;
    }

    public final void togglePower() {
        if (device.isPoweredOn()) {
            device.powerOff();
        } else {
            device.powerOn();
        }
    }
}

final class AdvancedRemote extends RemoteControl {
    AdvancedRemote(Device device) {
        super(device);
    }

    public void volumeUp() {
        device().setVolume(device().getVolume() + 10);
    }
}
```

`togglePower()` stays on the abstraction because it decides whether to turn on or turn off. `isPoweredOn()`, `powerOn()`, and `powerOff()` are primitive operations and are delegated. `volumeUp()` also belongs to the remote: the step size of 10 is a control policy; the device is responsible for enforcing hardware limits when it receives `setVolume()`.

Do not push a high-level method down to the backend just because it calls the backend. Nor should the abstraction access `Television` or `Radio` via casting. All necessary calls must go through the interface.

## Completing the Concrete Implementors

The device classes are no longer superclasses of remotes. They implement the `Device` interface and hold their own hardware state:

```java
final class Television implements Device {
    private boolean poweredOn;
    private int volume = 20;

    @Override
    public void powerOn() {
        poweredOn = true;
    }

    @Override
    public void powerOff() {
        poweredOn = false;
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
    public void setVolume(int value) {
        volume = Math.max(0, Math.min(100, value));
    }
}

final class Radio implements Device {
    private boolean poweredOn;
    private int volume = 10;

    @Override
    public void powerOn() {
        poweredOn = true;
    }

    @Override
    public void powerOff() {
        poweredOn = false;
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
    public void setVolume(int value) {
        volume = Math.max(0, Math.min(30, value));
    }
}
```

Both classes share a contract while keeping different limits. If real devices use different protocols or SDKs, translating `powerOn()` into concrete commands resides inside each concrete implementor.

## Java Example After Refactoring

Here is the complete version, placed in a single file `BridgeRemoteRefactoringExample.java`. Remotes are wired to devices via their constructors; the same remote type can control a TV or a Radio.

```java
import java.util.Objects;

public class BridgeRemoteRefactoringExample {
    interface Device {
        void powerOn();
        void powerOff();
        boolean isPoweredOn();
        int getVolume();
        void setVolume(int value);
    }

    static abstract class RemoteControl {
        private final Device device;

        protected RemoteControl(Device device) {
            this.device = Objects.requireNonNull(device, "device");
        }

        protected final Device device() {
            return device;
        }

        public final void togglePower() {
            if (device.isPoweredOn()) {
                device.powerOff();
            } else {
                device.powerOn();
            }
        }
    }

    static final class BasicRemote extends RemoteControl {
        BasicRemote(Device device) {
            super(device);
        }
    }

    static final class AdvancedRemote extends RemoteControl {
        private boolean muted;
        private int previousVolume;

        AdvancedRemote(Device device) {
            super(device);
        }

        public void volumeUp() {
            device().setVolume(device().getVolume() + 10);
        }

        public void mute() {
            if (muted) {
                return;
            }

            int currentVolume = device().getVolume();
            device().setVolume(0);
            previousVolume = currentVolume;
            muted = true;
        }

        public void unmute() {
            if (!muted) {
                return;
            }

            device().setVolume(previousVolume);
            muted = false;
        }
    }

    static final class Television implements Device {
        private boolean poweredOn;
        private int volume = 20;

        @Override
        public void powerOn() {
            poweredOn = true;
        }

        @Override
        public void powerOff() {
            poweredOn = false;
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
        public void setVolume(int value) {
            volume = Math.max(0, Math.min(100, value));
        }
    }

    static final class Radio implements Device {
        private boolean poweredOn;
        private int volume = 10;

        @Override
        public void powerOn() {
            poweredOn = true;
        }

        @Override
        public void powerOff() {
            poweredOn = false;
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
        public void setVolume(int value) {
            volume = Math.max(0, Math.min(30, value));
        }
    }

    public static void main(String[] args) {
        Device television = new Television();
        Device radio = new Radio();

        AdvancedRemote tvRemote = new AdvancedRemote(television);
        AdvancedRemote radioRemote = new AdvancedRemote(radio);

        tvRemote.togglePower();
        tvRemote.volumeUp();
        tvRemote.mute();
        tvRemote.unmute();

        radioRemote.togglePower();
        radioRemote.volumeUp();
    }
}
```

Both remotes have type `AdvancedRemote` while holding two different implementors. There is no need for `AdvancedRemoteForTV` and `AdvancedRemoteForRadio`. If `Projector` is added, it only needs to implement `Device` provided a projector actually supports the full contract.

## Before-and-After Comparison Table

| Before Refactoring | After Refactoring | Meaning of Change |
| --- | --- | --- |
| `class TelevisionRemote extends Television` | `class AdvancedRemote extends RemoteControl` | Remote inherits from the abstraction, not from the device. |
| Direct call to `getVolume()` | Call to `device().getVolume()` | Backend call goes through the implementor reference. |
| Direct call to `setVolume(value)` | Call to `device().setVolume(value)` | Concrete implementor decides how to apply the value. |
| Using inherited device fields | `RemoteControl` holds `private final Device device` | Connection is expressed via composition. |
| Each remote bound to one device type | A remote accepts any compatible `Device` | Both dimensions of variation can combine independently. |

## Step-by-Step Refactoring Workflow

To reduce risk, apply changes in small steps while keeping the code continuously testable:

1. **Capture current behavior.** Write tests for power on/off, volume, mute, and supported edge cases. Record hardware limits.
2. **List inheritance calls.** Find method calls, `protected` fields, overrides, and `super` calls used by the remotes.
3. **Extract the interface.** Put the required primitive operations into `Device`, keeping names and semantics stable where appropriate.
4. **Have devices implement the interface.** Move state and backend details into `Television`, `Radio`, or an adapter for the legacy API.
5. **Add the bridge reference.** Create a `private final Device device` field and accept it via constructor.
6. **Replace calls one by one.** Change inherited calls like `getVolume()` to `device.getVolume()`. Keep high-level policy in the remote.
7. **Replace the inheritance hierarchy.** Have remotes inherit from `RemoteControl` or implement an appropriate abstraction interface; remove direct inheritance from devices.
8. **Run regression tests.** Confirm before-and-after results match for all committed behaviors.
9. **Remove legacy paths.** When no clients depend on them, remove paired classes and unneeded inheritance APIs.

If many clients depend on the legacy API, you can maintain a temporary facade or adapter for gradual migration. Never maintain two independent sources of truth for the state of the same device during the transition; they can drift out of sync.

## Handling Fields, Overrides, and `super` Calls

Replacing method calls is usually easier than moving state and overridden behavior. Check these cases carefully:

- **Inherited fields:** if a remote reads `protected int volume`, move that state to the concrete implementor and expose operations via `Device`. Do not copy the field to the remote if it describes physical state.
- **Overridden backend methods:** if `TelevisionRemote` overrides `setVolume()` to apply TV-specific limits, move those limits into `Television`. The remote simply calls `device.setVolume()`.
- **Overridden remote policy:** if a subclass overrides `volumeUp()` to step by a different amount for UX reasons, keep that variant in a refined abstraction or a separate policy configuration.
- **`super` calls:** determine whether the call reuses a shared algorithm or a device operation. Algorithmic parts can live in the abstraction base class; backend operations must delegate through the implementor.
- **Constructors:** a legacy remote's `super(deviceConfiguration)` call is typically replaced by a constructor taking a `Device`. Device instantiation should happen in a composition root or appropriate factory.
- **Utility methods:** do not put every superclass method into the interface. Include only operations the abstraction genuinely needs and every implementation can support.

If a legacy concrete device cannot implement the interface directly because its API differs, create a small adapter implementing `Device` that calls the legacy API internally. The adapter then serves as a Bridge concrete implementor; the abstraction still depends on the shared contract.

## Preserving Behavior When Moving to Delegation

Structural refactoring must not accidentally change business outcomes. Compare these points:

| Behavior | What Must Be Preserved |
| --- | --- |
| `togglePower()` | If the device is on, turn it off; if off, turn it on. |
| `volumeUp()` | Increments by the remote's specified step and respects device limits. |
| `mute()` | Saves the previous volume and does not overwrite the saved value on repeated calls. |
| `unmute()` | Restores the previous volume per the defined rule. |
| Device errors | Propagated or mapped according to the contract; never ignored. |
| Initial state | Default values and power state retain their published behavior. |

In particular, do not move volume-clamping logic from the concrete device into the remote. If the remote clamps max volume at 100 itself, it will be wrong when controlling a Radio that supports at most 30. The backend is responsible for enforcing hardware invariants.

## Testing After Refactoring

Tests must prove that delegation invokes the right operations and the remote does not depend on concrete classes:

1. Use a fake `Device` to confirm `togglePower()` calls `isPoweredOn()` first, then calls either `powerOn()` or `powerOff()`.
2. Confirm `volumeUp()` reads the current level and then sends the value incremented by 10 to `setVolume()`.
3. Confirm `mute()` reads the volume before setting it to 0 and saves state only after the command succeeds.
4. Confirm `unmute()` restores the saved value and repeated calls behave consistently.
5. Run the same remote test suite against both `Television` and `Radio`.
6. Confirm volume clamping is enforced inside the respective concrete implementor.
7. Add a new fake device and confirm the remote can use it without modifying or creating a dedicated remote class.
8. Confirm no direct backend calls or casts to `Television`/`Radio` remain in the abstraction.

For example, a spy `Device` can record the sequence `isPoweredOn`, `powerOn`. When the device is off, calling `togglePower()` must produce that exact sequence. When the device is on, the expected sequence is `isPoweredOn`, `powerOff`. This verifies collaboration order, not just final state.

## Common Refactoring Pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Adding a `Device` field while still inheriting `Television` | Two connection models coexist and cause confusion over state ownership | Remove backend inheritance after migrating all calls. |
| Pushing `togglePower()` policy down into each device | High-level logic duplicated across concrete implementors | Keep the on/off decision in the abstraction. |
| Putting hardware limits inside the remote | Remote becomes coupled to device types | Let concrete implementors enforce limits. |
| Moving the entire superclass API into the interface | Overly broad contract forcing unsupported devices to stub fake methods | Extract only needed primitives; split capabilities if necessary. |
| Overlooking inherited fields or overrides | State loss or behavioral drift after refactoring | Inventory fields, overrides, and `super` calls before moving code. |
| Creating `RemoteForTV` and `RemoteForRadio` after introducing the interface | Still combining both dimensions via subclasses | Pass the concrete implementor into a shared remote constructor. |
| Letting the remote create `new Television()` itself | Abstraction still chooses its backend and is hard to swap | Instantiate devices in the composition root or factory and inject them. |

## Completion Checklist

- [ ] All calls, fields, overrides, and `super` calls depending on device classes have been listed.
- [ ] The `Device` interface contains only the required primitive operations.
- [ ] Concrete devices implement the interface and hold hardware state.
- [ ] Remotes hold the interface-typed bridge reference via composition.
- [ ] Inherited calls have been replaced by delegation through `device`.
- [ ] High-level policies remain in the abstraction or refined abstractions.
- [ ] No casts or conditional branches on concrete devices remain in remotes.
- [ ] Regression tests confirm behavior before and after refactoring is equivalent.
- [ ] A single remote can be paired with multiple compatible concrete implementors.

Replacing inheritance calls with delegation is the core transition when refactoring to Bridge. The remote continues to expose the control API clients need, while the implementation reference handles forwarding operations down to the device. Once state and backend details are placed in their proper locations, remotes and devices can scale independently without creating classes for every combination.
