# Implementing the Mute Operation by Coordinating Device Operations

## Goal: adding mute without coupling remotes to individual devices

In the Bridge remote-and-device example, `RemoteControl` is the abstraction and holds a reference to the `Device` interface. `Television` and `Radio` are `ConcreteImplementor` classes: they perform power and volume operations according to hardware characteristics.

Suppose the application needs to add a **Mute** button. When the user enables mute, the current volume must be saved and set to 0. When unmuting, the previous volume is restored. One could implement this feature by adding a separate `mute()` to every device, but then each device type would have to understand the mute policy itself. An organization fitting Bridge is to let a refined abstraction coordinate the foundational operations already present on `Device`.

In this lesson:

- `Device` provides `getVolume()` and `setVolume(int)` as foundational operations.
- `MuteRemote` adds the mute and unmute policy on the abstraction side.
- `Television` and `Radio` only read and set volume within their own bounds.

Thus, `MuteRemote` can control a TV or a Radio without needing `MuteRemoteForTV` and `MuteRemoteForRadio` classes.

## Identifying the required contract in Device

For the abstraction to coordinate mute, the implementor must provide sufficient information and operations:

| Operation | Role in mute |
| --- | --- |
| `getVolume()` | Reads the current volume level to save before muting. |
| `setVolume(0)` | Sets the device volume to 0. |
| `setVolume(previousVolume)` | Restores the saved volume level when unmuting. |

The contract must clearly specify that `getVolume()` returns the current volume level within the device's valid domain and `setVolume(value)` applies the volume level according to device rules. In the example, each device clamps the input value into its allowed range. Level 0 always means silent.

`Device` does not need a separate `mute()` method. Mute is a behavior composed from foundational operations that every device supports. If `mute()` were placed into `Device`, each concrete implementor might have to manage saving and restoring volume itself, duplicating policy across multiple places or diverging between devices.

## Execution flow of MuteRemote

`MuteRemote` needs to store two pieces of information: whether it is currently muted, and the volume level prior to muting. The workflow consists of:

1. On first mute, read volume via `Device.getVolume()`.
2. Call `Device.setVolume(0)` to silence audio.
3. Only after the set-volume operation succeeds, record the old level and mark the remote as muted.
4. On unmute, call `Device.setVolume(previousVolume)` and then reset the state to unmuted.

```mermaid
sequenceDiagram
    participant U as User
    participant R as MuteRemote
    participant D as Device
    U->>R: mute()
    R->>D: getVolume()
    D-->>R: previousVolume
    R->>D: setVolume(0)
    D-->>R: completed
    R->>R: save previousVolume; muted = true
    U->>R: unmute()
    R->>D: setVolume(previousVolume)
    D-->>R: completed
    R->>R: muted = false
```

If `mute()` is called multiple times in a row, the remote must not overwrite the original volume level with 0. Therefore, when already muted, a subsequent `mute()` call is a no-op. Similarly, calling `unmute()` when not muted does not need to change the volume.

## Complete Java implementation

The example below places all classes in a single Java file. `RemoteControl` holds the `Device` reference; `BasicRemote` only controls power; `MuteRemote` extends the abstraction with mute operations. The two concrete implementors keep different volume-clamping rules.

```java
import java.util.Objects;

public class BridgeMuteExample {
    interface Device {
        void powerOn();
        void powerOff();
        boolean isEnabled();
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

    static final class MuteRemote extends RemoteControl {
        private boolean muted;
        private int previousVolume;

        MuteRemote(Device device) {
            super(device);
        }

        public void mute() {
            if (muted) {
                return;
            }

            int currentVolume = device().getVolume();
            device().setVolume(0);

            // Update state only after Device has accepted level 0.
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

        public void toggleMute() {
            if (muted) {
                unmute();
            } else {
                mute();
            }
        }

        public boolean isMuted() {
            return muted;
        }
    }

    static final class Television implements Device {
        private boolean enabled;
        private int volume;

        Television(int initialVolume) {
            setVolume(initialVolume);
        }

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
        public int getVolume() {
            return volume;
        }

        @Override
        public void setVolume(int value) {
            volume = Math.max(0, Math.min(100, value));
        }
    }

    static final class Radio implements Device {
        private boolean enabled;
        private int volume;

        Radio(int initialVolume) {
            setVolume(initialVolume);
        }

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
        public int getVolume() {
            return volume;
        }

        @Override
        public void setVolume(int value) {
            volume = Math.max(0, Math.min(30, value));
        }
    }

    public static void main(String[] args) {
        Device television = new Television(35);
        MuteRemote tvRemote = new MuteRemote(television);

        System.out.println("TV before mute: " + television.getVolume());
        tvRemote.mute();
        System.out.println("TV muted: " + television.getVolume());
        tvRemote.unmute();
        System.out.println("TV restored: " + television.getVolume());

        Device radio = new Radio(12);
        MuteRemote radioRemote = new MuteRemote(radio);

        System.out.println("Radio before mute: " + radio.getVolume());
        radioRemote.toggleMute();
        System.out.println("Radio muted: " + radio.getVolume());
        radioRemote.toggleMute();
        System.out.println("Radio restored: " + radio.getVolume());
    }
}
```

### Reading the output

For a TV starting at volume 35, `mute()` reads 35, sets volume to 0, and saves 35 inside `MuteRemote`. On `unmute()`, the remote sets volume back to 35. For Radio, the same `MuteRemote` follows the exact same workflow even though Radio permits a maximum volume of 30.

| Moment | `MuteRemote` state | Device volume |
| --- | --- | ---: |
| Before mute | `muted = false` | 35 |
| After `mute()` | `muted = true`, `previousVolume = 35` | 0 |
| Calling `mute()` again | State unchanged | 0 |
| After `unmute()` | `muted = false` | 35 |

This is a `RefinedAbstraction`: it adds mute behavior by coordinating implementor operations. `Television` and `Radio` do not need to know `MuteRemote` exists. When a new device supporting reading and setting volume is added, the remote can control it without a dedicated pairing class.

## Why does mute state belong to MuteRemote?

The `muted` and `previousVolume` state serves the remote command policy: the remote needs to remember the volume level to undo the mute action. Therefore, in a model where one remote owns one device, storing this state inside the refined abstraction is reasonable.

Concrete implementors are only responsible for reading and setting volume according to hardware capabilities. A TV may cap volume at 0–100, while a Radio caps it at 0–30. The "restore pre-mute level" policy is shared on the abstraction side, avoiding duplication across devices.

If requirements allow multiple remotes or multiple clients to control one `Device`, determine who owns the mute state. Two independent `MuteRemote` instances controlling the same device could hold two different `previousVolume` values. When one remote mutes and another changes the volume, a later unmute could restore a stale value. This can be solved by designating a single managing abstraction per device, or moving shared control state into an explicitly shared state object. Do not add a global `static` variable to mask the ownership issue.

## Edge cases to decide

Mute design must specify behavior when inputs and state are outside normal cases.

| Case | Behavior in example | Reason |
| --- | --- | --- |
| Mute when volume is greater than 0 | Save current level, set to 0 | Can restore the exact previous level. |
| Calling mute multiple times | Ignore subsequent calls | Avoid overwriting `previousVolume` with 0. |
| Unmute when not muted | Do nothing | Avoid unrequested volume changes. |
| Mute when initial volume is 0 | Save 0, set 0, and mark muted | Unmute accurately restores the prior state of 0. |
| Mute while device is powered off | Still save and set volume to 0 | The example defines mute independently of power state. |
| Device rejects setting volume | Do not update `muted` or `previousVolume` | Abstraction state changes only after the underlying operation succeeds. |

If a device allows changing volume via physical buttons or another app while muted, define precedence rules. The current example assumes `MuteRemote` is the sole volume controller during mute. If concurrent volume changes must be supported, the abstraction can be extended so volume up/down commands update `previousVolume` while keeping the device at 0.

## Comparing implementation approaches

| Approach | Characteristics | Consequence when adding a device |
| --- | --- | --- |
| Each device writes `mute()` and saves old volume | Mute policy lives in `Television`, `Radio`, and similar classes | Easy to duplicate logic and produce inconsistent behavior across devices. |
| Create `MuteRemoteForTV`, `MuteRemoteForRadio` | Pairs both dimensions via inheritance | Class count grows with remote-and-device combinations. |
| `MuteRemote` calls `getVolume()` and `setVolume()` via `Device` | Mute policy lives in abstraction, hardware operations live in implementor | Compatible devices can be added without creating separate remote classes. |

Bridge does not prohibit a concrete implementor from having a dedicated hardware mute feature. If hardware can only mute via a specialized command and does not allow setting volume to 0, the `Device` contract may need another capability or a different abstraction. However, when mute can be expressed using shared foundational operations, coordinating them in the abstraction preserves the independence of both dimensions.

## Testing the mute operation

Tests should focus on observable behavior as well as the state stored in the remote.

| Test case | Expected result |
| --- | --- |
| Mute at volume 35 | Device goes to 0; remote reports muted. |
| Unmute after mute | Device returns to 35; remote reports not muted. |
| Mute twice | Volume stays 0; saved level remains 35. |
| Unmute twice | Second call does not change volume. |
| Mute when volume is 0 | Unmute still restores 0. |
| Use the same MuteRemote class with TV and Radio in separate instances | Both follow the same contract; device-specific volume bounds are preserved. |
| Simulated device throws when calling `setVolume(0)` | Remote does not mark mute as succeeded. |

You can create a `FakeDevice` implementing `Device` to inspect call counts of `getVolume()` and `setVolume()`. For example, after two `mute()` calls, `getVolume()` needs to be called only once and `setVolume(0)` only once. This confirms the remote does not overwrite the old volume when the user presses mute repeatedly.

## Common design mistakes

- **Setting `muted` before calling `setVolume(0)`:** if the device operation fails, the abstraction claims to be muted even though volume did not change. Update state only after the operation succeeds.
- **Saving volume after setting it to 0:** unmute will restore 0 instead of the prior level. Read the volume before changing it.
- **Overwriting the old volume on every mute:** the second call saves 0 and loses the value to restore. Return early if already muted.
- **Putting mute policy into every ConcreteImplementor:** creates duplicated logic and inconsistent restore behavior across devices. Keep shared policy in the refined abstraction when foundational operations suffice.
- **Creating a class for every remote-and-device pair:** increases class count by combinations. Hold a `Device` reference in the abstraction via composition.
- **Leaving state ownership ambiguous with multiple remotes:** separate `previousVolume` copies can conflict. Define a single owner or an explicit shared state object.

## Design checklist

Before finalizing a coordinated operation in a Bridge, verify:

1. The `Device` interface provides enough foundational operations for the abstraction to perform the behavior without depending on concrete classes.
2. Mute policy and restoration data reside in the right abstraction.
3. State is updated only after the underlying operation succeeds.
4. Repeated calls such as multiple mutes or multiple unmutes have deterministic behavior.
5. State ownership scope is clear when multiple remotes can control the same device.
6. New devices can reuse the abstraction if they follow the `Device` contract.
7. Tests cover initial state, repeated calls, failures, and multiple concrete implementors.

The mute operation demonstrates that Bridge does more than connect two interfaces. The abstraction can coordinate multiple foundational operations into a user-meaningful feature, while concrete implementors focus on executing each operation according to device characteristics. When the contract and state ownership are well defined, a single `MuteRemote` can work with many device types without adding classes for each combination.
