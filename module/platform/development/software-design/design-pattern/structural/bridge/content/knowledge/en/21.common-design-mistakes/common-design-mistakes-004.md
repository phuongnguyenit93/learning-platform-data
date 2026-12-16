# Creating an Overly Broad Implementor With Many Unsupported Operations

In the **Bridge** pattern, the Abstraction delegates primitive operations through the Implementor contract. This contract is the boundary between high-level control and concrete backends. If the Implementor contains too many methods that not every backend supports, each Concrete Implementor will end up providing stub methods, ignoring commands, or throwing `UnsupportedOperationException`.

This is a sign that the contract bundles multiple capabilities that do not belong to every device. A wide interface may make code look uniform, yet in practice it leaves the Client unsure which operations are usable, weakens implementation substitutability, and forces classes to depend on APIs they do not need. The fix is to identify the truly shared operations, split independent capabilities into small interfaces, and let each Refined Abstraction require the exact capability it uses.

## 1. Recognizing an Overly Broad Implementor

Suppose an application controls TVs, radios, and projectors. All three devices can power on and off. A TV can select channels and adjust volume; a radio can tune frequencies and adjust volume; a projector supports only power and displaying content.

An interface is designed by listing every possible feature:

```java
interface Device {
    boolean isEnabled();
    void enable();
    void disable();
    int volume();
    void setVolume(int value);
    int channel();
    void selectChannel(int value);
    double frequencyMHz();
    void tune(double value);
    void display(String content);
    void record();
    void updateFirmware();
}
```

This interface no longer describes a coherent capability. It lumps together multiple groups of behavior: power, volume, channels, frequencies, display, recording, and firmware updates. TVs, radios, and projectors do not share the same capabilities, so implementing classes usually end up doing one of the following:

- Throwing `UnsupportedOperationException` for unsupported methods.
- Returning sentinel values such as `0`, `-1`, or `null` to indicate absence of capability.
- Writing empty methods that silently ignore commands.
- Adding a flag like `supportsRecording()` and requiring the Client to check it before every call.

These workarounds strip meaning from the contract. A call to `device.record()` type-checks yet fails at runtime—or worse, does nothing and misleads the Client into thinking the operation succeeded.

## 2. Concrete Signs in Code and Design

| Sign | Why It Is Concerning | Direction to Fix |
|---|---|---|
| Multiple implementors throw `UnsupportedOperationException` | The interface forces classes to implement behavior they lack. | Extract capabilities into separate interfaces. |
| Empty methods or dummy return values | Calls appear to succeed without any clear effect. | Do not expose methods when the capability does not exist. |
| Client checks `instanceof` before many calls | Client knows device-specific details instead of relying on the contract. | Constrain types via capability interfaces or a factory. |
| Interface has method groups changing for different reasons | Low cohesion and cascading edits. | Group by capability and responsibility. |
| Some implementors only support part of the contract | They cannot be substituted wherever the shared type is accepted. | Separate the shared contract from optional capabilities. |

A large interface is not automatically wrong if every implementor genuinely shares the same semantics and responsibilities. The problem arises when unrelated methods are grouped together and classes have to pretend to support them. Evaluate based on actual capabilities and reasons to change, not just method count.

## 3. Consequence for Bridge: Loss of Implementation Substitutability

Bridge relies on the Abstraction working with a contract that Concrete Implementors can fulfill consistently. If the contract is too broad, a `RemoteControl` might receive any `Device` without knowing which methods are actually safe to call.

For instance, `AdvancedRemote` needs to adjust volume. If it receives a `Device` that only has power controls, calling `setVolume()` may throw an exception. The abstraction then relies on assumptions not expressed in the type system.

Common consequences:

- Adding a new backend forces implementing unrelated methods.
- Clients must probe the backend type to learn which features are available.
- Testing requires many mock cases because the interface does not clarify which operations are meaningful.
- A change in a feature group such as recording can affect implementors that only need power on/off.
- Concrete Implementors are no longer interchangeable across all APIs accepting `Device`.

This violates the spirit of the **Interface Segregation Principle**: consumers should not be forced to depend on methods they do not need. It also weakens the **Liskov Substitution Principle** when implementors cannot fulfill the shared contract with consistent semantics.

## 4. Identify the Shared Contract and Individual Capabilities

Start by categorizing operations according to the capabilities they represent:

| Capability | Operations | Devices Likely to Support |
|---|---|---|
| Power | `isEnabled`, `enable`, `disable` | TV, radio, projector |
| Volume | `volume`, `setVolume` | TV, radio |
| Channel selection | `channel`, `selectChannel` | TV |
| Frequency tuning | `frequencyMHz`, `tune` | Radio |
| Content display | `display` | Projector, monitor |
| Recording | `record` | Some TVs or recording devices |

The shared contract should contain what every device in that abstraction can commit to:

```java
interface PowerDevice {
    boolean isEnabled();
    void enable();
    void disable();
}
```

Optional capabilities are separated:

```java
interface VolumeControl extends PowerDevice {
    int volume();
    void setVolume(int percent);
}

interface ChannelControl extends PowerDevice {
    int channel();
    void selectChannel(int channel);
}

interface FrequencyControl extends PowerDevice {
    double frequencyMHz();
    void tune(double frequencyMHz);
}

interface ContentDisplay extends PowerDevice {
    void display(String content);
}
```

Each interface represents a meaningful capability. `VolumeControl` does not contain frequency tuning; `ChannelControl` does not contain projection. Device classes implement only the capabilities they genuinely support.

There is no need to split an interface for every single method if methods serve one capability and tend to change together. For example, `volume()` and `setVolume()` belong together because together they represent reading and adjusting volume.

## 5. Java Example: Refactoring an Overly Broad Implementor

The example below can be saved as `BridgeNarrowImplementorExample.java`. All types are nested inside one outer class so it can run as a standalone Java file.

```java
import java.util.Objects;

public final class BridgeNarrowImplementorExample {
    interface PowerDevice {
        boolean isEnabled();
        void enable();
        void disable();
    }

    interface VolumeControl extends PowerDevice {
        int volume();
        void setVolume(int percent);
    }

    interface ChannelControl extends PowerDevice {
        int channel();
        void selectChannel(int channel);
    }

    interface FrequencyControl extends PowerDevice {
        double frequencyMHz();
        void tune(double frequencyMHz);
    }

    static final class Television implements VolumeControl, ChannelControl {
        private boolean enabled;
        private int volume = 20;
        private int channel = 1;

        public boolean isEnabled() {
            return enabled;
        }

        public void enable() {
            enabled = true;
        }

        public void disable() {
            enabled = false;
        }

        public int volume() {
            return volume;
        }

        public void setVolume(int percent) {
            if (percent < 0 || percent > 100) {
                throw new IllegalArgumentException("Volume must be 0..100");
            }
            volume = percent;
        }

        public int channel() {
            return channel;
        }

        public void selectChannel(int value) {
            if (value < 1 || value > 999) {
                throw new IllegalArgumentException("Invalid TV channel");
            }
            channel = value;
        }
    }

    static final class Radio implements VolumeControl, FrequencyControl {
        private boolean enabled;
        private int volume = 12;
        private double frequencyMHz = 99.5;

        public boolean isEnabled() {
            return enabled;
        }

        public void enable() {
            enabled = true;
        }

        public void disable() {
            enabled = false;
        }

        public int volume() {
            return volume;
        }

        public void setVolume(int percent) {
            if (percent < 0 || percent > 100) {
                throw new IllegalArgumentException("Volume must be 0..100");
            }
            volume = percent;
        }

        public double frequencyMHz() {
            return frequencyMHz;
        }

        public void tune(double value) {
            if (!Double.isFinite(value) || value < 87.5 || value > 108.0) {
                throw new IllegalArgumentException("Frequency must be 87.5..108.0");
            }
            frequencyMHz = value;
        }
    }

    static final class Projector implements PowerDevice {
        private boolean enabled;

        public boolean isEnabled() {
            return enabled;
        }

        public void enable() {
            enabled = true;
        }

        public void disable() {
            enabled = false;
        }
    }

    // Shared Abstraction requiring only power capability.
    static abstract class RemoteControl<D extends PowerDevice> {
        private final D device;

        protected RemoteControl(D device) {
            this.device = Objects.requireNonNull(device);
        }

        public final void power() {
            if (device.isEnabled()) {
                device.disable();
            } else {
                device.enable();
            }
        }

        protected final D device() {
            return device;
        }
    }

    static final class BasicRemote<D extends PowerDevice>
            extends RemoteControl<D> {
        BasicRemote(D device) {
            super(device);
        }
    }

    // Refined Abstraction requiring a device with VolumeControl.
    static final class VolumeRemote<D extends VolumeControl>
            extends RemoteControl<D> {
        VolumeRemote(D device) {
            super(device);
        }

        public void volumeUp() {
            device().setVolume(Math.min(100, device().volume() + 5));
        }

        public void mute() {
            device().setVolume(0);
        }
    }

    static final class ChannelRemote<D extends ChannelControl>
            extends RemoteControl<D> {
        ChannelRemote(D device) {
            super(device);
        }

        public void nextChannel() {
            int next = device().channel() >= 999
                    ? 1 : device().channel() + 1;
            device().selectChannel(next);
        }
    }

    public static void main(String[] args) {
        Television tv = new Television();
        Radio radio = new Radio();
        Projector projector = new Projector();

        BasicRemote<Projector> projectorRemote = new BasicRemote<>(projector);
        VolumeRemote<Television> tvVolumeRemote = new VolumeRemote<>(tv);
        ChannelRemote<Television> tvChannelRemote = new ChannelRemote<>(tv);
        VolumeRemote<Radio> radioVolumeRemote = new VolumeRemote<>(radio);

        projectorRemote.power();
        tvVolumeRemote.volumeUp();
        tvChannelRemote.nextChannel();
        radioVolumeRemote.mute();

        System.out.println("Projector enabled: " + projector.isEnabled());
        System.out.println("TV volume/channel: " + tv.volume() + "/" + tv.channel());
        System.out.println("Radio volume: " + radio.volume());
    }
}
```

Compile and run with Java 8 or later:

```bash
javac BridgeNarrowImplementorExample.java
java BridgeNarrowImplementorExample
```

`Projector` implements only `PowerDevice`, so it works with `BasicRemote`. `VolumeRemote` requires `VolumeControl`; `ChannelRemote` requires `ChannelControl`. Attempting `new VolumeRemote<>(projector)` produces a compile error because `Projector` lacks volume capability. Invalid combinations are prevented at the type boundary rather than failing at method invocation with `UnsupportedOperationException`.

## 6. Place Capabilities on the Right Side of the Bridge

Not every capability has to be a shared Implementor interface. Look at who uses the capability and which dimension of change it belongs to.

- If the operation is a primitive detail that multiple Abstractions need to delegate, place it in the appropriate Implementor contract.
- If the operation serves only one kind of high-level Abstraction, define a separate Implementor capability and a Refined Abstraction requiring that capability.
- If the operation is a business rule or high-level policy, keep it on the Abstraction side or in a business collaborator; do not push it down to the backend just because the backend can execute part of it.
- If the operation is optional and not supported by every backend, do not add it to a base contract every backend must implement.

For example, `VolumeRemote` needs `VolumeControl` because volume control is a high-level control function executed by the device. `BasicRemote` only needs `PowerDevice`, so it can control a projector. Both abstractions have distinct type requirements that clearly express the capabilities they need.

## 7. Do Not Use Empty Methods or Default Methods to Hide a Broad Interface

A seemingly quick fix is turning optional methods into `default` methods:

```java
interface Device {
    default void record() {
        throw new UnsupportedOperationException("Recording unsupported");
    }
}
```

Adding `default` does not solve the problem if the default behavior merely throws an exception. It only shifts the error from compile time to runtime and makes the contract look as though every device supports recording.

An empty method is even more dangerous:

```java
default void record() {
    // Do nothing.
}
```

A Client calling `record()` might assume the device has started recording. There is no signal indicating the capability does not exist.

Extract `RecordingCapability` and provide `RecordingRemote` only for implementors satisfying that capability. A default method is only appropriate when there is default behavior valid for **every** implementing class with identical semantics, such as a convenience operation safely derived from existing methods.

## 8. Avoid Replacing a Broad Interface with Too Many Fragmented Interfaces

Splitting capabilities does not mean every method must get its own interface. An overly fragmented design can force abstractions to hold many references, factories to wire many objects, and Clients to struggle to see what constitutes a complete capability.

For example, `volume()` and `setVolume()` together represent the capability to adjust volume. They belong together in `VolumeControl` and do not need splitting into `VolumeReader` and `VolumeWriter` without a genuine independent need.

Group methods when they:

- Together represent a capability the Client can invoke as a unit.
- Share the same semantics, data domain, and error rules.
- Are typically used together.
- Share the same reason to change.

Split when a group of operations can appear or disappear independently, has different supporting implementors, or has a distinct lifecycle and semantics.

## 9. Contract Testing for Each Capability

After splitting interfaces, each capability needs a contract test suite describing the semantics every implementor of that capability must obey.

Example for `PowerDevice`:

```java
static void verifyPowerContract(
        java.util.function.Supplier<? extends PowerDevice> factory) {
    PowerDevice device = factory.get();
    if (device.isEnabled()) {
        throw new AssertionError("New device must start disabled");
    }
    device.enable();
    if (!device.isEnabled()) {
        throw new AssertionError("enable() must turn device on");
    }
    device.disable();
    if (device.isEnabled()) {
        throw new AssertionError("disable() must turn device off");
    }
}
```

Example for `VolumeControl`:

```java
static void verifyVolumeContract(
        java.util.function.Supplier<? extends VolumeControl> factory) {
    VolumeControl device = factory.get();
    device.setVolume(35);
    if (device.volume() != 35) {
        throw new AssertionError("Volume must be readable after update");
    }
    try {
        device.setVolume(101);
        throw new AssertionError("Out-of-range volume must be rejected");
    } catch (IllegalArgumentException expected) {
        if (device.volume() != 35) {
            throw new AssertionError("Invalid update changed volume");
        }
    }
}
```

Run `verifyPowerContract` against TV, radio, and projector. Run `verifyVolumeContract` only against TV and radio because the projector does not declare that capability. This distinction is intentional: the test suite reflects the real capability matrix rather than forcing every implementor through every test.

In projects using JUnit, these functions can become parameterized tests with a provider list per capability. When a new backend is added, register its provider in the appropriate contract test suites.

## 10. Verifying Abstraction and Implementor Combinations

After contract tests, test the combinations the application actually supports:

| Abstraction | Required Capability | Implementor | Expectation |
|---|---|---|---|
| `BasicRemote` | `PowerDevice` | `Television` | Valid |
| `BasicRemote` | `PowerDevice` | `Radio` | Valid |
| `BasicRemote` | `PowerDevice` | `Projector` | Valid |
| `VolumeRemote` | `VolumeControl` | `Television` | Valid |
| `VolumeRemote` | `VolumeControl` | `Radio` | Valid |
| `VolumeRemote` | `VolumeControl` | `Projector` | Fails to compile / rejected in dynamic configuration |
| `ChannelRemote` | `ChannelControl` | `Television` | Valid |
| `ChannelRemote` | `ChannelControl` | `Radio` | Fails to compile / rejected in dynamic configuration |

If the system loads backends from configuration or runtime plugins, generic types alone may not always check ahead of time. Let the factory or composition root verify required capabilities before creating the Refined Abstraction. Do not let individual business methods probe concrete classes.

## 11. Refactoring Process for an Overly Broad Implementor

When an interface is already implemented by multiple backends, refactor in small steps:

1. **Build a method-by-implementor matrix.** Mark which classes genuinely support each method and which use stubs, exceptions, or no-ops.
2. **Identify the shared contract.** Keep the methods every implementor can execute with consistent semantics.
3. **Group capabilities.** Cluster methods with high cohesion and the same reason to change.
4. **Create new capability interfaces.** Name them after the capability the Client needs, not after a specific device.
5. **Migrate suitable implementors.** Have TV, radio, or other backends implement the capabilities they support.
6. **Create corresponding Refined Abstractions.** Constrain implementor types to the required capabilities.
7. **Migrate Clients and factories.** Use the proper abstractions and check capabilities at wiring points.
8. **Remove stubs and obsolete methods.** Delete them only after finding all references and running regression tests.

If the contract has been published to external modules or plugins, evaluate source and binary compatibility before removing methods. You can keep the old interface as an adapter or deprecated facade during transition, but stop using it as the new contract for all backends.

## 12. Common Mistakes When Splitting the Implementor

**Creating capabilities per concrete class.** Interfaces such as `SamsungVolume` or `SonyChannel` leak manufacturers to the abstraction. Name them by shared capability, such as `VolumeControl`.

**Keeping unsupported methods on the base contract.** Move optional methods out of the shared interface; do not let implementors keep throwing exceptions for out-of-scope behavior.

**Scattering `instanceof` inside the Abstraction.** Check capabilities in the constructor or composition root, then work with the constrained type.

**Splitting interfaces solely to reduce line count.** Interfaces must be meaningful in terms of capability and reason to change; lower line count is not the sole goal.

**Pushing high-level policy down to Concrete Implementors.** Backends should execute primitive operations. Decisions like when to mute or how to coordinate multiple operations belong in the Abstraction or a business collaborator.

**Using sentinel values instead of capabilities.** Returning `-1` from `channel()` or `null` from `frequencyMHz()` to indicate lack of support signals an API that does not express capabilities through types.

## 13. Review Checklist

- Does the base Implementor contract contain only the required shared operations?
- Does every Concrete Implementor fulfill the shared methods with consistent semantics?
- Are there any methods supported by only a few backends still sitting on the base interface?
- Does any class have to throw `UnsupportedOperationException`, return dummy values, or no-op?
- Are capabilities named after behaviors and grouped by cohesion?
- Do Refined Abstractions require the right capability through types?
- Does the factory/composition root reject invalid combinations before Clients use them?
- Do contract tests run against the exact group of implementors supporting each capability?
- Does interface splitting preserve necessary compatibility for existing modules?

## Conclusion

An overly broad Implementor forces Concrete Implementors to pretend they support operations they do not have. That weakens contract cohesion, forces Clients to check types, and undermines Bridge's substitutability. Keep the base contract focused on shared behavior, split optional capabilities into meaningful interfaces, constrain Refined Abstractions by required capability, and test each contract separately. When each backend commits only to what it genuinely supports, Bridge preserves a clear boundary between Abstraction and Implementation while making it easy to add new devices without implementing stub methods.
