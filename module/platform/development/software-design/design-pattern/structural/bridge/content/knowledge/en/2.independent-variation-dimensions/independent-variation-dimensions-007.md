# Evaluating Independence of Two Dimensions Through Concrete Change Scenarios

A Bridge design is truly useful only when its two dimensions of variation can evolve relatively independently. Placing an interface between two classes is not enough to prove that. We must ask concrete questions: if a new abstraction type is added, must existing implementors be modified? If a new implementor is added, must existing abstractions know about it? If a new requirement forces both sides to change, is the cause a genuine business relationship or an interface contract bundling too many responsibilities?

This lesson uses a device-control system to evaluate Bridge through realistic changes. One dimension describes the type of remote control; the other describes the controlled device. We will build an impact matrix, examine scenarios that expose coupling, and verify the behavior in Java.

## 1. Correctly Identifying the Two Dimensions of Variation

Suppose an application controls multiple electronic devices. Users can use a basic remote to toggle power and raise/lower volume, or an advanced remote that adds a mute function. Current devices include TVs and radios; smart speakers or other devices may be added later.

The two dimensions of change are identified as follows:

| Dimension | Design Question | Sample Variants |
|---|---|---|
| Abstraction – remote type | What high-level operations do users have and how are they organized? | `BasicRemoteControl`, `AdvancedRemoteControl`, `VoiceRemoteControl` |
| Implementor – device | Which devices can perform the underlying operations? | `Television`, `Radio`, `SmartSpeaker` |

The client selects a remote object and supplies a compatible device. The abstraction holds a reference to the `Device` contract, then delegates underlying operations to the device object.

```mermaid
classDiagram
    class RemoteControl {
        <<Abstraction>>
        -Device device
        +togglePower()
        +volumeUp()
        +volumeDown()
    }
    class BasicRemoteControl {
        <<Refined Abstraction>>
    }
    class AdvancedRemoteControl {
        <<Refined Abstraction>>
        +mute()
        +unmute()
    }
    class Device {
        <<Implementor>>
        +isEnabled()
        +enable()
        +disable()
        +volume()
        +setVolume(level)
    }
    class Television {
        <<Concrete Implementor>>
    }
    class Radio {
        <<Concrete Implementor>>
    }
    RemoteControl <|-- BasicRemoteControl
    RemoteControl <|-- AdvancedRemoteControl
    Device <|.. Television
    Device <|.. Radio
    RemoteControl *--> Device : composition
```

The point to verify is that `BasicRemoteControl` does not depend directly on `Television` or `Radio`. Likewise, `Radio` does not need to know whether the client is using a basic or advanced remote.

## 2. Evaluating with Change Scenarios

Do not just look at a class diagram and conclude the two dimensions are independent. Simulate changes the product might encounter and note which classes need edits.

### Scenario A: Adding a New Remote Type

Suppose the product needs `VoiceRemoteControl`, supporting voice commands to toggle device power and adjust volume. If the `Device` contract already provides the required underlying operations, we can create a new remote class extending `RemoteControl`, handle command recognition in the abstraction dimension, and call existing methods on `Device`.

In this case, `Television` and `Radio` do not need to change. They do not have to add custom methods solely to serve the new remote type. That is a good sign: the abstraction dimension extends while the implementor dimension remains untouched.

### Scenario B: Adding a New Device

Suppose the application adds support for `SmartSpeaker`. This class implements `Device`, mapping `enable`, `disable`, and volume operations to the speaker's API or hardware. `BasicRemoteControl` and `AdvancedRemoteControl` still work with the new device without adding `if (device instanceof SmartSpeaker)` branches.

This is the opposite direction of change: adding a concrete implementor without modifying existing abstractions. If every remote type had to be edited to recognize `SmartSpeaker`, the abstraction knows too much about concrete classes.

### Scenario C: Changing How a Device Stores Volume

Suppose the TV switches from storing volume locally to syncing with a device service. That change belongs to `Television` or one of its internal components. The `Device` contract and remote types do not need to know the storage mechanism changed.

Similarly, if the radio changes how it communicates with hardware, the change should stay inside `Radio`. An internal implementor change should not leak into the abstraction when the behavior observed through the contract remains unchanged.

### Scenario D: Adding a Business Operation to a Remote

Suppose the advanced remote needs a `mute` function. If `mute` is simply a high-level operation built from `volume()` and `setVolume(...)`, we can implement it inside `AdvancedRemoteControl`. There is no need to add `mute()` to `Device`, because not every device needs to understand the remote's concept of a “mute button.”

Conversely, suppose the initial version of `Device` only had power on/off operations, and later the product added volume adjustment via `volume()` and `setVolume(...)`. Every concrete implementor must implement the updated contract. This change has a wider scope. It may be reasonable if volume is genuinely a shared foundational capability of all devices within product scope, but it must be recognized as an abstraction-contract change rather than a localized change.

### Scenario E: Adding a Feature Supported by Only Some Devices

Suppose the TV supports switching HDMI inputs, while radios and smart speakers have no concept of video input. If `selectHdmiInput()` is added to `Device`, every device will have to provide a method that makes no sense for it. The shared contract has then mixed in non-universal capabilities.

You can extract the specialized capability into an interface such as `InputSelectable` and have only `Television` implement it. An abstraction that needs input selection can explicitly declare that capability in its design. If a feature exists on only one device type, evaluate whether it belongs to a separate capability or a new dimension of variation; do not force all implementors to pretend they support the same operation.

## 3. Impact Matrix for Changes

The following table summarizes the expected scope of modifications. “Unchanged” means classes in the other dimension do not need edits when the contract is stable and the new requirement sits cleanly within the responsibility of the changing dimension.

| Scenario | Expected Components to Change | Components Typically Unchanged | Dependency Warning Sign to Review |
|---|---|---|---|
| Add `VoiceRemoteControl` | New abstraction class | `Device`, `Television`, `Radio` | Having to add device-detection branches inside the new remote. |
| Add `SmartSpeaker` | New concrete implementor | Remote classes | Having to edit every abstraction to call smart speaker directly. |
| Change how TV stores volume | `Television` or TV internal component | `RemoteControl`, `Radio` | Remote must know TV storage details. |
| Add `mute` composable from volume | `AdvancedRemoteControl` | `Device` and implementors | Every device is forced to define its own mute concept. |
| Add a truly universal primitive to `Device` | `Device` interface and all implementors | Abstractions can stay unchanged if not using the new operation | Bloated contract or operation meaningless for some devices. |
| Add a TV-only feature | `Television` and separate capability | `Radio`, abstractions not using that capability | Shared interface contains dummy methods or scattered concrete type checks. |

This matrix is an informed expectation, not a mechanical law. A requirement sometimes affects both dimensions because the underlying business nature genuinely changes on both sides. What to avoid is change propagation caused solely by tightly coupled classes.

## 4. Java Example to Test Combinations

The following snippet illustrates two abstractions sharing a contract with two concrete implementors. The contract specifies that volume lies between 0 and 100. Each device manages its own state and enforces that range; remotes simply issue commands via `Device`.

```java
import java.util.Objects;

public class BridgeIndependenceDemo {
    interface Device {
        boolean isEnabled();
        void enable();
        void disable();
        int volume();
        void setVolume(int level);
    }

    abstract static class RemoteControl {
        private final Device device;

        protected RemoteControl(Device device) {
            this.device = Objects.requireNonNull(device, "device");
        }

        public final void togglePower() {
            if (device.isEnabled()) {
                device.disable();
            } else {
                device.enable();
            }
        }

        public final void volumeUp() {
            device.setVolume(device.volume() + 10);
        }

        public final void volumeDown() {
            device.setVolume(device.volume() - 10);
        }

        protected final Device device() {
            return device;
        }
    }

    static final class BasicRemoteControl extends RemoteControl {
        BasicRemoteControl(Device device) {
            super(device);
        }
    }

    static final class AdvancedRemoteControl extends RemoteControl {
        private int previousVolume;
        private boolean muted;

        AdvancedRemoteControl(Device device) {
            super(device);
        }

        public void mute() {
            if (!muted) {
                previousVolume = device().volume();
                device().setVolume(0);
                muted = true;
            }
        }

        public void unmute() {
            if (muted) {
                device().setVolume(previousVolume);
                muted = false;
            }
        }
    }

    static final class Television implements Device {
        private boolean enabled;
        private int volume = 20;

        public boolean isEnabled() { return enabled; }
        public void enable() { enabled = true; }
        public void disable() { enabled = false; }
        public int volume() { return volume; }

        public void setVolume(int level) {
            volume = Math.max(0, Math.min(100, level));
        }
    }

    static final class Radio implements Device {
        private boolean enabled;
        private int volume = 35;

        public boolean isEnabled() { return enabled; }
        public void enable() { enabled = true; }
        public void disable() { enabled = false; }
        public int volume() { return volume; }

        public void setVolume(int level) {
            volume = Math.max(0, Math.min(100, level));
        }
    }

    public static void main(String[] args) {
        Device television = new Television();
        RemoteControl basic = new BasicRemoteControl(television);
        basic.togglePower();
        basic.volumeUp();

        Device radio = new Radio();
        AdvancedRemoteControl advanced =
            new AdvancedRemoteControl(radio);
        advanced.togglePower();
        advanced.mute();
        advanced.unmute();
        advanced.volumeUp();

        System.out.println("TV enabled: " + television.isEnabled());
        System.out.println("TV volume: " + television.volume());
        System.out.println("Radio enabled: " + radio.isEnabled());
        System.out.println("Radio volume: " + radio.volume());
    }
}
```

Save the code to `BridgeIndependenceDemo.java`, then run:

```bash
javac BridgeIndependenceDemo.java
java BridgeIndependenceDemo
```

The example pairs `BasicRemoteControl` with `Television` and `AdvancedRemoteControl` with `Radio`. You can also swap the two devices across the two remote types without having to create `BasicTelevisionRemote`, `BasicRadioRemote`, `AdvancedTelevisionRemote`, or `AdvancedRadioRemote`.

## 5. Testing Independence with Deliberate Changes

When reviewing a Bridge design, pick at least one change in each dimension and observe the scope of code edits. You can use this checklist:

1. **Add an abstraction:** create a new remote type using only the `Device` contract. Do concrete devices need to be edited?
2. **Add an implementor:** create a new device implementing only `Device`. Do remote classes need to be edited?
3. **Internal change:** change how a device stores state or sends commands. Is the change confined to that implementor?
4. **Contract change:** add an underlying operation. Confirm whether the operation genuinely applies to all implementors and requires updating every implementation class.
5. **Test cross-combinations:** pair each abstraction with multiple implementors. Verify there are no branches on concrete classes or per-pair combined classes.

The test matrix can be represented as follows:

| | `Television` | `Radio` | `SmartSpeaker` (new) |
|---|---|---|---|
| `BasicRemoteControl` | Test power toggle, volume | Test power toggle, volume | Test power toggle, volume |
| `AdvancedRemoteControl` | Test power toggle, volume, mute | Test power toggle, volume, mute | Test power toggle, volume, mute |
| `VoiceRemoteControl` (new) | Test voice commands | Test voice commands | Test voice commands |

Not every combination has to be valid in the product. If an abstraction is only compatible with a specific set of implementors, express that constraint through an explicit contract or configuration. Avoid hiding compatibility inside scattered `instanceof` checks.

A useful verification practice is writing contract tests for `Device`: every implementor must obey the same power-toggle rules and volume value bounds. Run that same test suite against `Television`, `Radio`, and new devices. When contract tests are stable, abstractions can rely on shared behavior without knowing concrete classes.

## 6. Signs That the Two Dimensions Are Not Yet Independent

Revisit the design if you encounter one or more of these signs:

- The abstraction directly instantiates concrete implementors with `new Television()` or `new Radio()` instead of receiving `Device` from outside.
- Each implementor must check which remote type is in use to decide how to behave.
- Adding an abstraction forces every implementor to add a method serving only that abstraction.
- Adding an implementor forces existing abstractions to add conditional branches by device type.
- A separate combined class is created for nearly every abstraction-implementor pair.
- The implementor interface contains many specialized methods that make no sense for most implementing classes.

These signs do not automatically prove Bridge is wrong. They point to where dependencies need tracing: whether the abstraction knows implementation details, the implementor knows high-level policy, or the shared interface contains too many non-universal capabilities.

## 7. Independence Does Not Mean Having No Shared Contract

The two dimensions of Bridge still depend on a shared implementor contract. The abstraction needs to know which operations the implementor provides; the implementor must adhere to the semantics the abstraction expects. The goal is not to erase all dependencies, but to confine coupling to a stable, meaningful abstraction.

If the contract changes, implementors may need updates. That is the intentional impact of a contract change. Keep that impact small by keeping interfaces focused, naming operations after genuinely shared capabilities, separating optional capabilities, and verifying compatibility with contract tests. When a change concerns only internal details of one dimension, it should be absorbed within that dimension.

Bridge fits when two dimensions have distinct reasons to change and you want to coordinate them through a clear contract. If variants always appear in fixed pairs, change together, and have no need for cross-combination, the overhead of two hierarchies may not be worthwhile. Base your decision on expected change scenarios rather than applying the pattern simply because a diagram can be drawn.

## 8. Key Takeaways

- Identify the two dimensions by their distinct reasons to change: one is the abstraction, the other is the implementor.
- Verify with concrete scenarios: adding an abstraction, adding an implementor, internal changes, and contract changes.
- When adding a variant in one dimension, classes in the other dimension generally need no edits as long as the shared contract still meets requirements.
- The implementor contract is the intentional dependency point; keep it small, stable, and representative of genuinely shared capabilities.
- Use impact matrices and contract tests to detect leaking dependencies before variant counts grow.
