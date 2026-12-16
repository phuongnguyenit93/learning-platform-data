# Maintaining Source and Behavioral Compatibility When Evolving Java APIs

## Why does API evolution need control?

Bridge separates two dimensions of change: the **Abstraction** side represents high-level behavior used by clients; the **Implementor** side defines the contract for carrying out that behavior. Over time, both sides may need additional capabilities. A small change in the Implementor interface can affect every Concrete Implementor, including classes supplied by other teams or external libraries.

For example, a device control system initially needs only power on and power off:

```java
interface PowerDevice {
    void powerOn();
    void powerOff();
}
```

Later, the product wants to add volume, channel switching, and mute. If all those methods are added to `PowerDevice`, every legacy device must implement them. A projector without audio might have to write an empty `mute()` or throw `UnsupportedOperationException`; a power-only device would have to pretend to have channel controls.

A well-evolved API keeps existing clients compiling and running whenever possible while allowing new implementations to provide new capabilities. To achieve this, distinguish the three types of compatibility and determine which changes impact the Bridge contract.

## Three types of compatibility to distinguish

| Compatibility type | Question to answer | Examples of breaking changes |
|---|---|---|
| **Source compatibility** | Do existing client and Concrete Implementor sources recompile without modification? | Adding an abstract method to an interface leaves old implementing classes missing a method; adding an overload can make existing calls ambiguous. |
| **Binary compatibility** | Do already-compiled `.class` files continue to link and run with the new library? | Removing or changing the signature of a method called by old bytecode; adding an abstract method to an old interface and calling it on an old implementation can result in `AbstractMethodError`. |
| **Behavioral compatibility** | Do clients still observe the behavior promised by the prior contract? | Changing volume units, changing return value semantics, altering error-handling rules, or changing operation order. |

These three types of compatibility are not synonymous. A library can remain binary compatible yet alter behavior. Conversely, a change might prevent source code from recompiling while already-compiled clients still run if old call paths are untouched. When releasing Java libraries, examine all three perspectives separately.

## Why adding an abstract method to Implementor can break clients

Suppose the first version of the API has `PowerDevice`:

```java
public interface PowerDevice {
    void powerOn();
    void powerOff();
}

public final class Projector implements PowerDevice {
    @Override
    public void powerOn() { /* send projector power-on command */ }

    @Override
    public void powerOff() { /* send projector power-off command */ }
}
```

A third-party library may have compiled `Projector` and released a `.jar` file. If the next version modifies `PowerDevice` to:

```java
public interface PowerDevice {
    void powerOn();
    void powerOff();
    void setBrightness(int level); // New abstract method
}
```

Old `Projector` source code no longer compiles when rebuilt because it lacks `setBrightness`. An old `.class` file might still load, but when a client calls `setBrightness()` on that `Projector` instance, the JVM finds no implementation and can throw `AbstractMethodError`.

The deeper design issue is that not every `PowerDevice` has brightness. The old interface described power capability; adding brightness to it changed the contract's meaning and forced unrelated implementations to take on a new responsibility.

## Extending with a separate capability interface

If brightness is an optional capability, create a new interface for that capability. Keep `PowerDevice` unchanged so existing implementations continue fulfilling the power contract.

```java
public interface BrightnessDevice extends PowerDevice {
    // Contract: brightness level is within 0..100.
    int getBrightness();
    void setBrightness(int level);
}
```

Only devices that can adjust brightness implement `BrightnessDevice`. A projector supporting brightness can implement this interface; a smart plug with only on/off still needs only `PowerDevice`.

The new abstraction also declares the exact capability it needs:

```java
public class PowerRemote<D extends PowerDevice> {
    private final D device;

    public PowerRemote(D device) {
        this.device = java.util.Objects.requireNonNull(device);
    }

    public void powerOn() {
        device.powerOn();
    }

    public void powerOff() {
        device.powerOff();
    }
}

public final class BrightnessRemote<D extends BrightnessDevice>
        extends PowerRemote<D> {
    private final D brightnessDevice;

    public BrightnessRemote(D device) {
        super(device);
        this.brightnessDevice = device;
    }

    public void brighter() {
        long requested = (long) brightnessDevice.getBrightness() + 10;
        int bounded = (int) Math.max(0, Math.min(100, requested));
        brightnessDevice.setBrightness(bounded);
    }
}
```

`PowerRemote` still works with every existing device implementing `PowerDevice`. `BrightnessRemote` can be constructed only with a type satisfying `BrightnessDevice`; device-pairing mistakes are caught at compile time. Both hierarchies remain connected via composition and interfaces.

```mermaid
classDiagram
    class PowerDevice {
        <<interface>>
        +powerOn()
        +powerOff()
    }
    class BrightnessDevice {
        <<interface>>
        +getBrightness() int
        +setBrightness(level)
    }
    class LegacyOutlet
    class SmartProjector
    class PowerRemote~D~
    class BrightnessRemote~D~

    PowerDevice <|.. LegacyOutlet
    PowerDevice <|-- BrightnessDevice
    BrightnessDevice <|.. SmartProjector
    PowerRemote <|-- BrightnessRemote
    PowerRemote --> PowerDevice : holds Implementor
    BrightnessRemote ..> BrightnessDevice : requires extra capability
```

This is the extension approach that typically fits Bridge: add a capability branch on the Implementor side and a Refined Abstraction for clients needing that capability, instead of steadily widening the old contract.

## When can a default method be used?

Java allows interfaces to declare `default` methods. This is a useful tool when new behavior can be correctly derived from existing operations that every implementation already committed to providing.

For example, suppose `VolumeDevice` already has `getVolume()` and `setVolume(int)`. The contract specifies that volume levels fall within 0 to 100 and `setVolume()` always clamps values to that range. You can add a default adjustment operation:

```java
public interface VolumeDevice extends PowerDevice {
    int getVolume();

    // Contract: value is clamped to range 0..100.
    void setVolume(int level);

    default void adjustVolume(int delta) {
        long requested = (long) getVolume() + delta;
        int bounded = (int) Math.max(0, Math.min(100, requested));
        setVolume(bounded);
    }
}
```

`adjustVolume()` is built from two existing operations and preserves the contract's clamping rule. Existing implementations of `VolumeDevice` require no extra code to gain the new method.

A default method is appropriate only when a meaningful default behavior exists for every implementation of the interface. Do not add empty default methods or ones that always throw `UnsupportedOperationException` merely to avoid editing existing classes. For instance, you cannot provide a default `mute()` for every `PowerDevice` because some devices have no speaker or audio output.

Default methods also carry caveats to note:

- A class implementing multiple interfaces may encounter conflicts if the interfaces provide default methods with matching signatures and no clear resolution rule.
- A method with the same signature already inherited from a superclass takes precedence over an interface default method.
- A default method calling multiple separate operations does not automatically become atomic. If concurrency guarantees are required, the Implementor must provide an atomic operation or appropriate synchronization.
- Adding a default method to an interface can still trigger conflicts in client source code if the client has a method with the same signature or implements multiple related interfaces.

Therefore, use default methods to add utilities derivable from the current contract, not to disguise a new capability possessed by only some implementations.

## Keeping existing implementations with Adapter

A library may already provide many legacy Concrete Implementors. You do not necessarily have to edit their source code if the legacy API can be faithfully translated to the new capability interface.

Suppose a legacy radio control library has the API:

```java
final class LegacyRadio {
    void turnOn() { /* turn radio on */ }
    void turnOff() { /* turn radio off */ }
    boolean isOn() { return true; }
    int getLevel() { return 12; }       // Scale 0..30
    void setLevel(int level) { /* set level 0..30 */ }
}
```

This API does not implement `VolumeDevice`, yet it has equivalent behavior. An Adapter can translate method names and scales:

```java
interface PowerDevice {
    void powerOn();
    void powerOff();
    boolean isPoweredOn();
}

interface VolumeDevice extends PowerDevice {
    int getVolume();              // Standard scale 0..100
    void setVolume(int level);    // Accepts value 0..100

    default void adjustVolume(int delta) {
        long requested = (long) getVolume() + delta;
        setVolume((int) Math.max(0, Math.min(100, requested)));
    }
}

final class LegacyRadioAdapter implements VolumeDevice {
    private final LegacyRadio adaptee;

    LegacyRadioAdapter(LegacyRadio adaptee) {
        this.adaptee = java.util.Objects.requireNonNull(adaptee);
    }

    @Override
    public void powerOn() {
        adaptee.turnOn();
    }

    @Override
    public void powerOff() {
        adaptee.turnOff();
    }

    @Override
    public boolean isPoweredOn() {
        return adaptee.isOn();
    }

    @Override
    public int getVolume() {
        return (int) Math.round(adaptee.getLevel() * 100.0 / 30.0);
    }

    @Override
    public void setVolume(int level) {
        int normalized = Math.max(0, Math.min(100, level));
        int legacyLevel = (int) Math.round(normalized * 30.0 / 100.0);
        adaptee.setLevel(legacyLevel);
    }
}
```

`LegacyRadioAdapter` implements the new capability interface and delegates to the `LegacyRadio` object. Clients use the adapter as a `VolumeDevice`; the legacy class requires no modification. Scale conversion is part of the Adapter and should be tested because mapping between 31 legacy levels and 101 standard levels can introduce rounding.

An Adapter is valid only when legacy behavior genuinely maps to the new contract. If a device has no volume, there is no faithful way to adapt it into a `VolumeDevice`.

## Changes that risk breaking compatibility

| API change | Common impact | Bridge considerations |
|---|---|---|
| Adding an abstract method to an existing Implementor interface | Old implementations must recompile and add the method; old binaries may fail when calling the new method. | If it is an optional capability, create a separate capability interface. If mandatory, plan a breaking release and update all implementations. |
| Adding a default method with a meaningful implementation | Usually preserves source and binary compatibility, though method conflicts may arise. | Use only when default behavior is valid for every implementation. |
| Adding a new capability interface | Existing implementations are not forced to implement the new interface. | Create a Refined Abstraction that accepts only types having that capability. |
| Removing or renaming a public method | Old clients may fail to compile or link. | Keep the old method during a transition period; add the new API and mark the old one `@Deprecated`. |
| Changing parameter or return types | Can break source and binary compatibility because the signature changes. | Intentionally add an overload or new API; check for overload ambiguity as well. |
| Adding a checked exception to a method declaration | Caller source code may have to catch or declare the new exception. | Use already-published error types or introduce a new method if the error contract must change. |
| Changing units, default values, or result meaning | May still compile and link while breaking behavior. | Preserve old semantics or introduce a new API with a clear name and contract. |
| Adding an overload taking a broader type | Existing calls, especially passing `null` or lambdas, may become ambiguous on recompilation. | Verify overload resolution across existing client source code. |

No single rule guarantees every change is safe. Inspect bytecode signatures, Java compilation behavior, and client-observable behavior. When releasing a shared library, inspect the API with binary-compatibility analysis tools and maintain sample client codebases for recompilation checks.

## A safe API evolution workflow

When a new capability needs to be added to a Bridge system, follow these steps:

1. **Determine whether the new capability is mandatory or optional.** If only some devices support it, do not place it in the core interface.
2. **Keep the old contract unchanged.** Avoid altering signatures or changing the meaning of existing operations within the same compatible release.
3. **Create a separate capability interface.** Place related operations in a small contract with clear semantics.
4. **Create a corresponding Refined Abstraction.** The new control type accepts only Implementors having the required capability.
5. **Add new Concrete Implementors or Adapters.** New implementations implement the capability directly; legacy implementations are wrapped only if legacy behavior maps faithfully.
6. **Maintain transition APIs.** If an old method must be replaced, mark it deprecated, provide a migration path, and keep it across the announced version window.
7. **Test source, binary, and behavioral compatibility.** Use old clients, old implementations, contract tests, and integration tests with each backend.
8. **Remove old APIs only in an announced breaking release.** Document the change and upgrade path clearly.

## Compatibility testing for Bridge

A good test suite should include multiple layers:

- **Source tests:** recompile old clients and sample Concrete Implementors against the new API version. If source compatibility is required, those projects must compile without code edits.
- **Binary tests:** run a previously compiled client or implementation against the new library. Verify existing call paths still link and work.
- **Contract tests:** run the same semantic test suite on every Concrete Implementor and Adapter.
- **Capability tests:** confirm only devices with the capability can construct the Refined Abstraction requiring that capability.
- **Behavioral tests:** confirm units, bounds, operation order, errors, and post-call state still match the contract.
- **Transition tests:** verify deprecated APIs still delegate properly to the new behavior during the migration period.

For example, when adding `VolumeDevice`, verify that the old `PowerRemote` still works with a power-only `Projector`; `VolumeRemote` works with TVs and volume-capable radios; the `LegacyRadio` Adapter maps scales properly; and no call path assumes every `PowerDevice` has volume.

## Common design mistakes

- **Expanding the core interface for every new feature:** legacy implementations are forced to supply unrelated capabilities.
- **Using empty default methods to preserve compatibility:** the program compiles, yet clients receive behavior that violates the commitment.
- **Confusing binary compatibility with behavioral compatibility:** runnable bytecode does not mean units, outputs, or error rules remain valid.
- **Using an Adapter to fake nonexistent capabilities:** an adapter only converts equivalent existing behavior.
- **Removing deprecated APIs too early:** external clients and plugins have not had time to migrate.
- **Not checking new overloads:** an old call may become ambiguous upon recompilation.
- **Lacking shared contract tests:** Concrete Implementors gradually interpret the interface in diverging ways.

## Key takeaways

Evolving a Bridge API requires protecting both signatures and contract semantics. Keep the core interface stable, extend optional capabilities through capability interfaces, and create matching Refined Abstractions. Default methods should supply only behavior that can be validly derived for every implementation. Adapters help retain legacy implementations when old APIs offer equivalent behavior. Before releasing, verify source, binary, and behavioral compatibility separately so clients can upgrade without unexpected breakage.
