# Maintaining a Temporary Compatibility Layer When Legacy Client APIs Must Be Preserved

When refactoring a system to Bridge, internal class structure can change substantially. However, existing clients may depend on legacy class names, constructors, and public methods. Changing the API abruptly forces many clients to update and release at the same time.

A safe transition technique is keeping a **temporary compatibility layer** (a compatibility facade or shim). This class preserves the old API surface and delegates work to the new Bridge abstraction. It lets legacy clients continue functioning while callers are migrated gradually.

The compatibility layer should do nothing more than forward calls. Control rules must live in the new abstraction; device operations must live in the implementor. If the legacy class retains a duplicate copy of business logic, the system ends up with two execution paths that easily drift apart in behavior.

## Situation Before Refactoring

Suppose a device-control library previously exposed a `Remote` class with this public API:

```java
Remote remote = new Remote(device);
remote.pressPowerButton();
remote.raiseVolume();
```

Many applications compiled or wrote code against the `Remote(Device)` constructor, the class name `Remote`, `pressPowerButton()`, and `raiseVolume()`. During refactoring, we want two dimensions of variation:

- **Control types:** `RemoteControl`, `AdvancedRemoteControl`.
- **Device types:** `Tv`, `Radio`, and future devices.

The new Bridge uses `Device` as the Implementor contract. `RemoteControl` holds a reference to `Device` via composition and delegates primitive operations. `AdvancedRemoteControl` extends control behavior. New clients use this API directly.

During the transition period, legacy clients still need `Remote`. We keep that class as a compatibility layer while moving execution to the new Bridge.

## Structure After Adding the Compatibility Layer

```mermaid
classDiagram
    class LegacyClient
    class Remote {
        <<deprecated compatibility facade>>
        -RemoteControl delegate
        +pressPowerButton()
        +raiseVolume()
    }
    class RemoteControl {
        -Device device
        +togglePower()
        +volumeUp()
    }
    class AdvancedRemoteControl {
        +mute()
    }
    class Device {
        <<interface>>
        +powerOn()
        +powerOff()
        +isEnabled()
        +getVolume()
        +setVolume(value)
    }
    class Tv
    class Radio
    LegacyClient --> Remote : legacy API
    Remote --> RemoteControl : delegates
    RemoteControl <|-- AdvancedRemoteControl
    RemoteControl --> Device : composition
    Device <|.. Tv
    Device <|.. Radio
```

`Remote` is a compatibility layer at the legacy API boundary. It is not a third branch of Bridge and does not participate in the new abstraction hierarchy. It simply forwards legacy calls to the corresponding methods on `RemoteControl`.

## Building the New Bridge First

Before writing the compatibility layer, create the new abstraction and implementors. The condensed example below illustrates the contract and delegation:

```java
// Implementor contract.
public interface Device {
    void powerOn();
    void powerOff();
    boolean isEnabled();
    int getVolume();
    void setVolume(int volume);
}
```

```java
import java.util.Objects;

// New Abstraction.
public class RemoteControl {
    private final Device device;

    public RemoteControl(Device device) {
        this.device = Objects.requireNonNull(device, "device");
    }

    public void togglePower() {
        if (device.isEnabled()) {
            device.powerOff();
        } else {
            device.powerOn();
        }
    }

    public void volumeUp() {
        device.setVolume(device.getVolume() + 10);
    }

    protected final Device device() {
        return device;
    }
}
```

```java
// New Refined Abstraction.
public class AdvancedRemoteControl extends RemoteControl {
    public AdvancedRemoteControl(Device device) {
        super(device);
    }

    public void mute() {
        device().setVolume(0);
    }
}
```

Concrete Implementors such as `Tv` and `Radio` implement `Device`. Each owns its own state and device-control mechanism. `RemoteControl` does not need to know which concrete class is in use.

## Preserving the Legacy API with a Thin Delegating Class

Suppose the legacy API had the exact constructor and two methods listed earlier. The compatibility layer preserves those signatures and delegates to `RemoteControl`:

```java
/**
 * Legacy API kept temporarily to support unmigrated clients.
 * @deprecated Use RemoteControl or AdvancedRemoteControl.
 */
@Deprecated
public class Remote {
    private final RemoteControl delegate;

    /** Preserves legacy constructor Remote(Device). */
    public Remote(Device device) {
        this.delegate = new RemoteControl(device);
    }

    /** Preserves legacy method name. */
    public void pressPowerButton() {
        delegate.togglePower();
    }

    /** Preserves legacy method name. */
    public void raiseVolume() {
        delegate.volumeUp();
    }
}
```

Legacy clients can still run:

```java
Device device = new Tv();
Remote remote = new Remote(device);
remote.pressPowerButton();
remote.raiseVolume();
```

New clients can use Bridge directly:

```java
Device device = new Tv();
AdvancedRemoteControl remote = new AdvancedRemoteControl(device);
remote.togglePower();
remote.volumeUp();
remote.mute();
```

Both types of clients enter through different API surfaces yet share the same execution flow in `RemoteControl`. When fixing power-toggle or volume-step rules, you edit only the new abstraction. The `Remote` class continues forwarding and holds no duplicate logic.

This example assumes the legacy constructor already accepted `Device`. If the legacy API accepted a different legacy device type, preserve that exact public parameter type and convert it internally inside the compatibility layer using a separate Adapter. Do not change the legacy constructor to the new type just to make internal code convenient.

## What Must Be Preserved for Legacy Clients to Stay Compatible

Before creating a shim, inventory the exact public contract clients use. Depending on the level of compatibility to maintain, the following factors can matter:

| Legacy API Element | What to Preserve in the Compatibility Layer |
|---|---|
| Class name and package | Keep the fully qualified class name so compiled clients continue locating the class. |
| Constructors | Keep callable with the same parameter types and parameter order. |
| Public methods | Keep name, parameter types, return type, and visibility. |
| Static methods | Keep static if legacy clients call them via the class name. |
| Public exceptions | Preserve error behavior and checked exceptions promised by the legacy API. |
| Observable behavior | Preserve return values, side effects, operation order, and input-handling rules. |
| Subclassability | If the old class allowed subclassing, do not arbitrarily add `final` or narrow extension points clients may use. |

For Java binary compatibility, keeping the exact fully qualified class name and method/constructor descriptors is especially critical. Changing parameter types or return types can prevent previously compiled bytecode from linking. `@Deprecated` by itself does not break compatibility; it only signals that the API should be replaced.

Not every project needs to preserve every detail forever. Define clearly whether you are guaranteeing source compatibility, binary compatibility, or only a time-boxed transition window. If the legacy API has unusual behavior that clients already depend on, evaluate it separately before changing; do not quietly fix behavior during a task designated as structural refactoring.

## Mapping Legacy Methods to the New API

Before writing the shim, create a mapping table for each method. This exposes cases where legacy names do not correspond one-to-one with the new API.

| Legacy API | New Bridge API | What the Compatibility Layer Must Do |
|---|---|---|
| `pressPowerButton()` | `togglePower()` | Forward directly. |
| `raiseVolume()` | `volumeUp()` | Forward directly. |
| `lowerVolume()` | `volumeDown()` | Forward directly if the new API supports the same semantics. |
| `muteDevice()` | `mute()` on `AdvancedRemoteControl` | Use a new abstraction with the right capability; do not reimplement volume-setting logic itself. |

If a legacy method accepts parameters in a different format, returns a different type, or declares different checked exceptions, the shim can translate data and exceptions at the boundary. Any translation must be explicit and tested. Never let the shim silently drop arguments, swallow errors, or return dummy values.

If a legacy method no longer makes sense in the new model, make an explicit decision: preserve behavior via an equivalent policy, mark it unsupported with a documented error, or plan a breaking API change in the next major release. Never keep a method that appears to succeed while actually doing nothing.

## Testing the Compatibility Layer

Even though the shim is thin, it is still part of the public contract and must be tested. A fake device verifies that legacy calls forward properly to Bridge:

```java
class RecordingDevice implements Device {
    boolean enabled;
    int volume = 20;
    int powerOnCalls;
    int powerOffCalls;

    @Override
    public void powerOn() {
        enabled = true;
        powerOnCalls++;
    }

    @Override
    public void powerOff() {
        enabled = false;
        powerOffCalls++;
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
    public void setVolume(int volume) {
        this.volume = volume;
    }
}
```

JUnit 5 test example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class RemoteCompatibilityTest {
    @Test
    void oldPowerMethodDelegatesToNewAbstraction() {
        RecordingDevice device = new RecordingDevice();
        Remote oldApi = new Remote(device);

        oldApi.pressPowerButton();

        assertEquals(1, device.powerOnCalls);
        assertEquals(0, device.powerOffCalls);
    }

    @Test
    void oldVolumeMethodUsesNewVolumeBehavior() {
        RecordingDevice device = new RecordingDevice();
        Remote oldApi = new Remote(device);

        oldApi.raiseVolume();

        assertEquals(30, device.volume);
    }
}
```

In addition to delegation tests, keep a legacy client fixture using the exact pre-refactoring package, constructors, and methods. You can compile that fixture against the old API version and run the compiled bytecode against the new version to verify binary compatibility. Test source compatibility separately by recompiling the legacy client source against the new library.

Tests should also confirm error behavior: `null` inputs, failing devices, whether exceptions propagate or convert per the legacy contract, and that the shim does not invoke operations twice.

## Phased Caller Migration Plan

A compatibility layer is useful only when paired with a plan to use and retire it:

1. **Inventory callers.** Find where the legacy class is instantiated and each method is called. Record internal clients, external clients, and library versions in use.
2. **Freeze the legacy contract.** Document constructors, methods, exceptions, results, and observable behaviors to preserve.
3. **Build the new Bridge.** Create the `Implementor`, concrete implementors, `Abstraction`, and `Refined Abstraction`; test them independently.
4. **Add the compatibility layer.** Keep old signatures and delegate to the new abstraction. Do not duplicate business rules inside the shim.
5. **Mark deprecated and provide migration guidance.** Document the replacement API, migration examples, and planned removal version. If using Javadoc `@deprecated`, describe the concrete replacement action.
6. **Migrate callers gradually.** Move clients one by one to `RemoteControl` or `AdvancedRemoteControl`, running tests after every change.
7. **Track remaining usage.** Use source search, compiler warnings, or appropriate telemetry to see which clients still call the legacy API. Never collect sensitive data solely to measure API usage.
8. **Remove at the announced milestone.** Once supported callers have migrated and versioning policy permits, delete the compatibility layer in a clearly announced breaking release.

If a library has many independent client versions, you may need to keep the shim longer than anticipated. The removal timeline should be driven by support policy and real usage, not merely by when the new code is finished.

## Mistakes to Avoid

- **Keeping two sets of logic:** the shim turns the device on/off itself instead of calling `RemoteControl.togglePower()`. This allows results between the old and new APIs to diverge.
- **Changing old signatures:** replacing constructor `Remote(Device)` with `RemoteControl(Device)` prevents legacy clients from linking.
- **Marking deprecated then dropping the implementation:** deprecation warnings do not replace the requirement to preserve behavior during the compatibility window.
- **Creating one shim per combination:** do not create `OldRemoteForTv` and `OldRemoteForRadio` if the legacy API represented only one remote type. A single compatibility layer should forward to the Bridge abstraction and let the implementor be selected via composition.
- **Hardcoding concrete implementations in the shim:** the compatibility layer should not instantiate `Tv` or `Radio` itself if clients previously passed the device in. Preserve the ownership and dependency-injection model of the legacy API.
- **Deleting old classes without checking callers:** external clients may still run old bytecode even if code in the repository has completely migrated.
- **Treating the shim as the Bridge:** the compatibility layer only protects the legacy API. The real Bridge lies in the relationship between the new abstraction and the implementor contract.

## Distinguishing from Adapter and Strategy

The compatibility layer in this lesson keeps the old API and forwards calls to the new abstraction; it is typically closer to a Facade or compatibility wrapper. If a legacy object's API does not match `Device`, an Adapter can be placed at the boundary to translate that interface. Adapter resolves incompatibility between two contracts.

Bridge remains the primary structure separating control types from device types. Strategy can be used inside a remote to swap a policy, such as volume-adjustment rules or channel locking. These patterns can appear together, yet each solves a distinct responsibility.

When the legacy API must be preserved, keep the compatibility layer thin, retain published signatures and behavior, and delegate all processing to the new Bridge. This gives clients time to migrate while leaving the system with a single place executing business rules and a clean structure for scaling both dimensions of variation.
