# Analyzing Change Scope When the Implementor Contract Needs Extension

In Bridge, the **Implementor** contract is the connection point between the **Abstraction** side and **ConcreteImplementor** classes. When you need to add an operation or change the meaning of an existing one, the impact scope depends on how the contract is designed and how classes use it.

A small change in an interface can affect many modules: every implementing class, the abstractions calling the interface, factories creating implementations, contract test suites, and external integrations. Therefore, before modifying the Implementor, identify who depends on the contract and whether the new feature is truly a shared capability of all implementations or merely an optional capability.

This lesson guides how to assess change scope, distinguish compatible from incompatible changes in Java, choose among default methods, capability interfaces, and contract versioning, and then plan a controlled transition.

## 1. The Implementor contract is a shared dependency boundary

Suppose a control system has:

- **RemoteControl** as the Abstraction.
- **Device** as the Implementor.
- **Tv**, **Radio**, and **Projector** as ConcreteImplementors.

Remotes invoke operations declared in Device. Devices execute those operations in their own ways. If the contract changes, both sides must be examined:

| Component | How does it depend on the contract? | Impact when the contract changes |
|---|---|---|
| ConcreteImplementor | Must provide the committed methods and semantics | May require code updates and per-device testing |
| Abstraction | Calls the methods and relies on their results | May need to adjust control flow or result handling |
| Factory / composition root | Instantiates and wires implementations | May need to update how implementations are selected or initialized |
| Test doubles | Simulate the contract to test abstractions | May need additional behavior or updated expectations |
| External integration modules | Compile and run against the public interface | May be impacted in source compatibility or runtime behavior |

Not every change impacts all components. For instance, adding a dedicated interface for brightness adjustment might affect only devices supporting that capability and the new abstraction using it. The goal of scope analysis is to confine changes to the appropriate dependency group.

## 2. Classify the change before modifying the contract

Identify what kind of change is being requested:

| Change type | Example | Primary risk |
|---|---|---|
| Add shared operation | Add togglePower() derivable from existing operations | May cause default method conflicts or alter atomicity expectations |
| Add optional capability | Only some devices support brightness adjustment | Forces every implementation lacking that capability to provide dummy methods |
| Change signature | Change setVolume(int) to setVolume(Volume) | Both callers and ConcreteImplementors require changes |
| Change semantics | Change volume scale from 0–100 to 0–1 | Code may compile yet behave incorrectly |
| Change errors or lifecycle | Change exceptions, synchronicity, or resource ownership | Callers may handle errors or resources improperly |
| Remove existing operation | Remove getVolume() | Can break source compatibility and binary compatibility |

An unchanged signature does not mean the contract is unchanged. For example, if getVolume() previously returned a percentage and now returns a level from 0 to 1, old code still compiles, but the result has a different meaning. This is a semantic change and must be treated as a contract change.

## 3. Adding an abstract method to an interface can affect all implementations

Suppose the initial version of Device has only power and volume operations:

~~~java
public interface Device {
    void powerOn();
    void powerOff();
    boolean isOn();
    int getVolume();
    void setVolume(int volume);
}
~~~

Both Tv and Radio fully implement this interface. Later, a new requirement wants to add brightness adjustment:

~~~java
public interface Device {
    void powerOn();
    void powerOff();
    boolean isOn();
    int getVolume();
    void setVolume(int volume);

    void setBrightness(int percent);
}
~~~

Upon recompilation, every concrete class that implements Device must provide setBrightness(int). Radio might have no display, so it cannot meaningfully perform this operation. If it adds the method only to return or ignore the call, the class still matches the signature but violates the caller's expectations.

Regarding compatibility:

- **Source compatibility:** source code of existing implementations will not recompile until they provide the new method or change interface relationships.
- **Binary compatibility:** previously compiled classes can generally still be loaded and used by old callers. However, if a new caller invokes the abstract method that an old class has not implemented, the JVM may throw AbstractMethodError.
- **Behavioral compatibility:** even if all classes compile, an implementation pretending to support brightness or returning invalid results still breaks the contract.

Therefore, adding an abstract method to a shared interface is a wide-ranging change. Do so only when the new capability is genuinely mandatory for every implementation under that contract and there is a plan to update all implementers.

## 4. Use a default method when behavior can be safely derived

Java supports default methods in interfaces starting with Java 8. This is a suitable option when the new method has a single default implementation that is valid for every object based on existing methods.

For example, if the contract already defines isOn(), powerOn(), and powerOff(), you can provide the convenience operation togglePower():

~~~java
public interface Device {
    void powerOn();
    void powerOff();
    boolean isOn();
    int getVolume();
    void setVolume(int volume);

    default void togglePower() {
        if (isOn()) {
            powerOff();
        } else {
            powerOn();
        }
    }
}
~~~

Existing ConcreteImplementors do not need to rewrite this method. The default behavior is built from existing primitive operations.

However, state the limitation clearly: togglePower() above consists of one state read and one power-change call. It does not guarantee atomicity if multiple threads control the same device concurrently. If a backend has its own atomic toggle operation, that class can override the default method to provide better behavior.

A default method is not a way to dodge every contract change. Use it only when:

- The default behavior is semantically valid for all implementations.
- It can be built from existing operations without knowing concrete classes.
- Semantics, errors, and concurrency requirements of the new method are clearly documented.
- There are no significant default method conflicts across the interfaces implemented by classes.

If the new method only makes sense for a TV or projector, a default method should not pretend to provide that feature for a radio.

### Limitations of default methods

A class can implement multiple interfaces that declare default methods with the same signature. If neither default method has inheritance precedence over the other, the concrete class must override it to resolve the conflict. Additionally, a method already present in a class hierarchy typically takes precedence over an interface default method.

Adding a default method can also change how a call resolves in implementing classes with complex interface structures. Therefore, still inspect related interfaces and run the test suite across every implementation.

## 5. Extract a capability interface for optional capabilities

If an operation only makes sense for a subset of implementations, represent it with a separate capability interface. This keeps Device small and avoids forcing unsupported devices to provide dummy methods.

For example, brightness applies only to devices with screens:

~~~java
public interface Device {
    void powerOn();
    void powerOff();
    boolean isOn();
    int getVolume();
    void setVolume(int volume);
}

public interface BrightnessAdjustable extends Device {
    int getBrightness();
    void setBrightness(int percent);
}
~~~

Tv can implement BrightnessAdjustable; Radio only needs to implement Device. A remote that needs to adjust brightness accepts the specific capability type:

~~~java
import java.util.Objects;

final class BrightnessRemote {
    private final BrightnessAdjustable device;

    BrightnessRemote(BrightnessAdjustable device) {
        this.device = Objects.requireNonNull(device, "device");
    }

    public void brightnessUp() {
        int current = device.getBrightness();
        if (current < 0 || current > 100) {
            throw new IllegalStateException(
                    "Device returned brightness outside 0..100"
            );
        }
        device.setBrightness(Math.min(100, current + 5));
    }
}
~~~

Here, the parameter type of BrightnessRemote guarantees at compile time that the remote only receives devices capable of brightness adjustment. No instanceof check is needed inside each operation.

If the application holds a variable of type Device and wants to check whether the device supports brightness, it can check the capability at the wiring site:

~~~java
import java.util.Objects;
import java.util.Optional;

final class BrightnessRemoteFactory {
    static Optional<BrightnessRemote> forDevice(Device device) {
        Objects.requireNonNull(device, "device");
        if (device instanceof BrightnessAdjustable) {
            BrightnessAdjustable adjustable =
                    (BrightnessAdjustable) device;
            return Optional.of(new BrightnessRemote(adjustable));
        }
        return Optional.empty();
    }
}
~~~

Callers must handle the case where the capability is absent. Do not create a fake adapter that returns 0 or ignores setBrightness commands, because the caller would assume the device performed the operation.

### When is a capability interface appropriate?

- The feature only makes sense for some ConcreteImplementors.
- The group of devices supporting the feature can be identified using Java types.
- Abstractions needing the feature can accept the separate capability.
- You do not want to bloat the base interface or force unsuitable implementations to supply dummy methods.

Capability interfaces also support extension across multiple dimensions. A device can simultaneously implement BrightnessAdjustable, ChannelSelectable, and NetworkConfigurable without creating a giant interface for every combination.

## 6. Use contract versioning when old semantics must change

Capability interfaces are suitable when adding an optional capability. If you must deeply change the semantics or signatures of the shared contract, consider creating a new version rather than silently changing the meaning of the old interface.

For example, the old contract uses a generic method name getVolume(). The new version wants to make explicit that the value is a percentage:

~~~java
public interface Device {
    int getVolume();
    void setVolume(int volume);
}

public interface DeviceV2 extends Device {
    int getVolumePercent();
    void setVolumePercent(int percent);
}
~~~

DeviceV2 is the contract for implementations verified to support percentage semantics. Existing implementations can still continue implementing Device to serve existing callers. New callers needing the new semantics accept DeviceV2.

If and only if Device.getVolume() already used the same percentage unit, you may choose to define DeviceV2 with default methods to map the two names:

~~~java
public interface DeviceV2 extends Device {
    default int getVolumePercent() {
        return getVolume();
    }

    default void setVolumePercent(int percent) {
        setVolume(percent);
    }
}
~~~

The example above assumes both old and new methods share the same value range and semantics. If getVolume() previously returned a 0–10 scale, do not use this direct mapping. Perform explicit conversion in new implementations or adapters and validate data according to the new contract.

A new version does not automatically turn every old implementation into DeviceV2. That is intentional: new callers only use implementations that already satisfy the new contract.

There is no need to create DeviceV2 just to add a convenience method that can be safely implemented with a default method. Versioning is appropriate when there is an incompatible change or when a coexistence period between two contracts is needed.

## 7. Use Adapter to retain implementations with legacy APIs

Sometimes a backend or legacy library has an API with different names or structure from the current Implementor. An Adapter can translate the old interface into the contract used by Bridge.

For example, a legacy device library provides:

~~~java
interface LegacyAudioDevice {
    void switchOn();
    void switchOff();
    boolean powered();
    int volumeLevel();
    void changeVolume(int level);
}
~~~

You can write an adapter that implements Device:

~~~java
import java.util.Objects;

final class LegacyAudioDeviceAdapter implements Device {
    private final LegacyAudioDevice legacy;

    LegacyAudioDeviceAdapter(LegacyAudioDevice legacy) {
        this.legacy = Objects.requireNonNull(legacy, "legacy");
    }

    @Override
    public void powerOn() {
        legacy.switchOn();
    }

    @Override
    public void powerOff() {
        legacy.switchOff();
    }

    @Override
    public boolean isOn() {
        return legacy.powered();
    }

    @Override
    public int getVolume() {
        int volume = legacy.volumeLevel();
        if (volume < 0 || volume > 100) {
            throw new IllegalStateException(
                    "Legacy device returned volume outside 0..100"
            );
        }
        return volume;
    }

    @Override
    public void setVolume(int volume) {
        if (volume < 0 || volume > 100) {
            throw new IllegalArgumentException(
                    "volume must be between 0 and 100"
            );
        }
        legacy.changeVolume(volume);
    }
}
~~~

LegacyAudioDeviceAdapter keeps the old API inside and provides the Device API outside. RemoteControl does not need to know the device came from a legacy library.

The example assumes the legacy API also uses a 0–100 volume scale. If the legacy library uses a different scale, the adapter must convert both reads and writes and test rounding boundaries before publishing it as a Device.

An adapter can only convert what the backend genuinely supports. If the legacy library has no brightness adjustment capability, you cannot turn it into BrightnessAdjustable by returning a default value or ignoring commands. Callers need to know the device lacks that capability.

Bridge and Adapter solve two different problems but can appear together: Bridge separates two dimensions of variation in the design; Adapter helps a legacy or incompatible API participate in Bridge's contract.

## 8. Plan changes according to the impact scope

Before modifying the contract, build a list of dependencies:

1. **Find every implementation.** Locate classes that implement Device in the current module, other modules, and externally loaded plugins.
2. **Find every caller.** Identify abstractions, services, factories, and clients calling the modified method.
3. **Find test doubles.** Include fakes, mocks, stubs, and shared contract test suites.
4. **Determine the compatibility level to preserve.** Do you need to support old source code, compiled binaries, or can everything be updated together in a single release?
5. **Choose the extension approach.** Use a default method for derivable shared behavior; a capability interface for optional features; contract versioning for incompatible semantic or signature changes.
6. **Implement implementations before enabling new callers.** Ensure every selected backend satisfies the contract required by the new abstraction.
7. **Test and release in phases.** Run contract tests, integration tests, and compatibility checks against consuming modules.
8. **Remove old APIs after a transition period.** Mark them deprecated, provide replacement guidance, and remove only once confirmed no callers still require them.

An impact analysis table you can use in a pull request:

| Area | Question to answer | Evidence needed |
|---|---|---|
| Interface | Which signatures or semantics changed? | Diff and contract documentation |
| ConcreteImplementor | Which classes must be updated? | List of implementations and compilation results |
| Abstraction | Which capabilities do new callers require? | Diff of abstraction and factory |
| External integrations | Are implementations provided by other modules? | List of plugins or consumers |
| Testing | Do all implementations share the same behavior? | Contract test results |
| Release | Is a compatibility period or new version needed? | Migration and deprecation plan |

Do not start by editing the interface and waiting for the compiler to point out errors. The compiler finds Java classes compiling in the same source tree, but it cannot enumerate plugins, old binaries, runtime configurations, or semantic expectations in external systems.

## 9. Contract testing after extension

A shared contract test suite helps verify that each ConcreteImplementor still satisfies the same rules. For example, with Device, checks can verify:

- powerOn() and powerOff() update state according to convention.
- getVolume() always returns a value within the 0–100 range.
- setVolume() rejects out-of-range values.
- New methods such as togglePower() behave according to documentation.
- If an implementation overrides a default method, the outcome still conforms to the same semantics.

Tests can be organized using a factory that supplies each implementation:

~~~java
import java.util.List;
import java.util.function.Supplier;

class DeviceContractCases {
    static List<Supplier<Device>> implementations(
            Supplier<Device> tvFactory,
            Supplier<Device> radioFactory,
            Supplier<Device> legacyAudioFactory
    ) {
        return List.of(
                tvFactory,
                radioFactory,
                legacyAudioFactory
        );
    }
}
~~~

The composition root or test setup passes factories corresponding to the project's real implementations. Each test creates a fresh instance from each supplier and runs the same assertions. If an implementation does not support an operation belonging to the shared contract, re-examine the interface boundary or capability classification before marking the test skipped.

For capability interfaces, you can have a separate test suite running only for BrightnessAdjustable implementations. That cleanly distinguishes the shared contract of all devices from the contract of devices with displays.

## 10. Common mistakes when extending Implementor

**Adding every feature to the base interface.** Device gradually turns into a bloated interface, forcing radios, TVs, and projectors to provide unrelated operations. Separate capabilities into meaningful functional groups.

**Using default methods to hide lack of backend support.** A default method returning 0 or doing nothing misleads callers into thinking the feature succeeded. Default methods are appropriate only when a valid and explainable default behavior exists.

**Changing units while keeping the same method name.** Code compiles successfully, yet results are wrong. Units, value ranges, and rounding rules are part of the contract.

**Creating fake adapters for nonexistent capabilities.** An adapter can rename or translate an API, but it cannot invent hardware or backend support that does not exist.

**Updating only implementations in the currently open module.** Independently released plugins or consumers may still use old binaries. Determine the release and compatibility scope before making changes.

**Ignoring default method conflicts.** A class may inherit multiple default methods with the same signature from different interfaces. Check and override explicitly if a conflict exists.

## 11. Checklist before modifying the contract

Before extending the Implementor, verify:

1. Does the new feature genuinely apply to all current and future implementations?
2. Is the change adding shared behavior, adding an optional capability, or changing semantics/signatures?
3. If adding an abstract method, have all ConcreteImplementors and consumers needing updates been listed?
4. If using a default method, is the default behavior valid, safe, and not hiding a missing capability?
5. If using a capability interface, can callers require the exact capability type in their data types?
6. If using a new contract version, is there a clear coexistence and migration path?
7. Does the Adapter translate an actual API without faking capabilities?
8. Have changes to units, nulls, errors, concurrency, and lifecycle been documented?
9. Do all ConcreteImplementors run through contract tests and backend-specific tests?
10. Have source compatibility, binary compatibility, and behavioral compatibility scopes been evaluated?

When the Implementor contract needs extension, choose the change approach based on the nature of the feature and who depends on it. Default methods fit derivable shared behavior; capability interfaces fit optional capabilities; contract versioning fits incompatible changes; Adapter fits integrating legacy APIs. Proper classification from the start keeps Bridge extensible without forcing unrelated abstractions and ConcreteImplementors to change along with it.
