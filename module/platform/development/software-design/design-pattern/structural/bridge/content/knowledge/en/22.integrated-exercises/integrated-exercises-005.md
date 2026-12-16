# Exercise on Refactoring a Combinatorial Inheritance Tree to Bridge While Preserving Regression Tests

This hands-on exercise requires refactoring a device-control design that uses combinatorial inheritance to **Bridge**. In the initial design, remote type and device type are fused into the same class. When new remotes or devices are added, the number of combined classes grows and shared behaviors are duplicated.

The goal is not merely to make the inheritance tree smaller. After refactoring, the client must continue to observe the old behavior: correct power toggling, volume increases within bounds, proper muting, and preserving initial values per device type. We will capture behavior using regression tests, separate the Abstraction from the Implementor, migrate clients to composition, and compare results before and after.

## 1. Exercise context and requirements

An application has two device types:

- `Television`: initial state off, initial volume 20.
- `Radio`: initial state off, initial volume 10.

The application has two remote types:

- `Basic`: toggles device power and increases volume by 5.
- `Advanced`: includes Basic operations plus `mute()` to set volume to 0.

The legacy design has four combined classes:

```text
LegacyBasicTelevisionRemote
LegacyAdvancedTelevisionRemote
LegacyBasicRadioRemote
LegacyAdvancedRadioRemote
```

Two dimensions of variation are merged into the same inheritance tree:

1. **Abstraction:** remote type, Basic or Advanced.
2. **Implementation:** device type, Television or Radio.

When a remote type or device type is added, the number of combined classes can grow by the product of the two dimensions. The exercise separates them so one remote can control multiple device types through the same `Device` contract.

## 2. Expected outcomes

Upon completion, the design must satisfy the following conditions:

- `RemoteControl` is the Abstraction and holds `Device` via composition.
- `BasicRemote` and `AdvancedRemote` are the Refined Abstractions.
- `Television` and `Radio` are the Concrete Implementors.
- The Abstraction neither imports nor checks concrete device classes.
- Clients receive the abstraction via constructor or factory rather than instantiating backends at each call site.
- Regression scenarios before and after refactoring produce equivalent results.
- Legacy classes are not deleted before behavior-comparison tests pass and all clients have migrated to Bridge.

## 3. Step 1 — Reading the legacy design and finding the two dimensions of variation

In the legacy design, control logic and device state live together in the inheritance hierarchy. Both Basic and Advanced TV classes inherit from TV logic; both Basic and Advanced radio classes inherit from radio logic.

```mermaid
classDiagram
    class LegacyTelevisionBase {
        -enabled
        -volume
        +power()
        +volumeUp()
    }
    class LegacyRadioBase {
        -enabled
        -volume
        +power()
        +volumeUp()
    }
    class LegacyBasicTelevisionRemote
    class LegacyAdvancedTelevisionRemote {
        +mute()
    }
    class LegacyBasicRadioRemote
    class LegacyAdvancedRadioRemote {
        +mute()
    }
    LegacyTelevisionBase <|-- LegacyBasicTelevisionRemote
    LegacyTelevisionBase <|-- LegacyAdvancedTelevisionRemote
    LegacyRadioBase <|-- LegacyBasicRadioRemote
    LegacyRadioBase <|-- LegacyAdvancedRadioRemote
```

The simplified legacy model below shows how subclasses hard-couple remote type with device type. `LegacyDeviceBase` holds hardware state and operations; each combined class extends a device branch and exposes the Basic or Advanced API.

```java
interface BasicOperations {
    void power();
    void volumeUp();
    boolean isEnabled();
    int volume();
}

interface AdvancedOperations extends BasicOperations {
    void mute();
}

abstract class LegacyDeviceBase {
    private boolean enabled;
    private int volume;

    protected LegacyDeviceBase(int initialVolume) {
        volume = initialVolume;
    }

    public void power() {
        enabled = !enabled;
    }

    public void volumeUp() {
        volume = Math.min(100, volume + 5);
    }

    public boolean isEnabled() {
        return enabled;
    }

    public int volume() {
        return volume;
    }

    protected void setVolume(int value) {
        if (value < 0 || value > 100) {
            throw new IllegalArgumentException("Volume must be 0..100");
        }
        volume = value;
    }
}

abstract class LegacyTelevisionBase extends LegacyDeviceBase {
    protected LegacyTelevisionBase() {
        super(20);
    }
}

abstract class LegacyRadioBase extends LegacyDeviceBase {
    protected LegacyRadioBase() {
        super(10);
    }
}

final class LegacyBasicTelevisionRemote extends LegacyTelevisionBase
        implements BasicOperations { }

final class LegacyAdvancedTelevisionRemote extends LegacyTelevisionBase
        implements AdvancedOperations {
    public void mute() {
        setVolume(0);
    }
}

final class LegacyBasicRadioRemote extends LegacyRadioBase
        implements BasicOperations { }

final class LegacyAdvancedRadioRemote extends LegacyRadioBase
        implements AdvancedOperations {
    public void mute() {
        setVolume(0);
    }
}
```

Answer these questions before editing code:

1. Which methods belong to remote behavior and which modify device state?
2. Why do `power()` and `volumeUp()` appear in both the TV and radio branches?
3. If `VoiceRemote` is added, how many new classes must be created in the legacy design?
4. If `Projector` is added, should we create `BasicProjectorRemote` and `AdvancedProjectorRemote`?
5. What is the minimal foundational contract that remotes need?

**Hint:** `power()` and `volumeUp()` are high-level remote operations executed on a device. The remote does not need to know whether the device is a TV or a radio; it needs a contract that can read power state, enable/disable power, and read/update volume.

## 4. Step 2 — Capturing legacy behavior with characterization tests

Before refactoring, record the observable behavior of the four legacy classes. The table below shows the outcomes to preserve per the exercise requirements:

| Scenario | Initial state | Operations | Expected result |
|---|---|---|---|
| Basic + TV | Off, volume 20 | `power()`, `volumeUp()` | On, volume 25 |
| Advanced + TV | Off, volume 20 | `power()`, `volumeUp()`, `mute()` | On, volume 0 |
| Basic + Radio | Off, volume 10 | `power()`, `volumeUp()` | On, volume 15 |
| Advanced + Radio | Off, volume 10 | `power()`, `volumeUp()`, `mute()` | On, volume 0 |

These are the behaviors to compare, not an assumption that every legacy behavior is inherently right. If a real system has different rules, record the approved rules and adjust tests before refactoring.

Regression tests should observe at least:

- Power state after each command.
- Volume value after increasing or muting.
- Volume ceiling not exceeding 100.
- Distinct initial values between TV and radio.
- Backend invocation order if commands have external side effects.

Do not merely verify that the code compiles. A refactor can keep method signatures intact while altering final state or command ordering.

## 5. Step 3 — Creating a small, stable Implementor contract

From the remote's needs, extract the `Device` interface:

```java
interface Device {
    boolean isEnabled();
    void enable();
    void disable();
    int volume();
    void setVolume(int value);
}
```

The contract includes only the operations supported by both TV and radio in this exercise. It does not include `selectChannel()` or `tune()` because those behaviors are unnecessary for the two remote types under consideration.

Contract rules:

- Newly created devices start powered off.
- `enable()` sets power state to on; `disable()` sets it to off.
- `setVolume()` accepts only values from 0 to 100.
- `volume()` returns the current value.
- If the volume value is invalid, throw `IllegalArgumentException` and preserve the previous volume.

If a device in a real system has no volume, do not force it to implement this `Device` using dummy methods. Instead, split `PowerDevice` and `VolumeDevice`, and bind `AdvancedRemote` to the volume capability. Within the scope of this exercise, both TV and radio support volume.

## 6. Step 4 — Creating Concrete Implementors

`Television` and `Radio` implement the same contract while managing their own state:

```java
final class Television implements Device {
    private boolean enabled;
    private int volume = 20;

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

    public void setVolume(int value) {
        if (value < 0 || value > 100) {
            throw new IllegalArgumentException("Volume must be 0..100");
        }
        volume = value;
    }
}

final class Radio implements Device {
    private boolean enabled;
    private int volume = 10;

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

    public void setVolume(int value) {
        if (value < 0 || value > 100) {
            throw new IllegalArgumentException("Volume must be 0..100");
        }
        volume = value;
    }
}
```

Both Concrete Implementors share the same semantics for the contract methods, yet have different initial states. Data stays inside each device rather than moving onto the remote. Consequently, two separate TV instances also maintain independent state.

## 7. Step 5 — Separating Abstraction from device via composition

The Abstraction holds a `Device` and delegates primitive operations:

```java
import java.util.Objects;

interface BasicOperations {
    void power();
    void volumeUp();
    boolean isEnabled();
    int volume();
}

interface AdvancedOperations extends BasicOperations {
    void mute();
}

abstract class RemoteControl implements BasicOperations {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = Objects.requireNonNull(device, "device");
    }

    @Override
    public final void power() {
        if (device.isEnabled()) {
            device.disable();
        } else {
            device.enable();
        }
    }

    @Override
    public final void volumeUp() {
        device.setVolume(Math.min(100, device.volume() + 5));
    }

    protected final void muteDevice() {
        device.setVolume(0);
    }

    @Override
    public final boolean isEnabled() {
        return device.isEnabled();
    }

    @Override
    public final int volume() {
        return device.volume();
    }
}

final class BasicRemote extends RemoteControl {
    BasicRemote(Device device) {
        super(device);
    }
}

final class AdvancedRemote extends RemoteControl implements AdvancedOperations {
    AdvancedRemote(Device device) {
        super(device);
    }

    @Override
    public void mute() {
        muteDevice();
    }
}
```

`RemoteControl` does not inherit from TV or radio. It knows only `Device`. `BasicRemote` and `AdvancedRemote` represent the abstraction dimension; `Television` and `Radio` represent the implementation dimension.

## 8. Step 6 — Wiring both dimensions at the composition root

The startup point creates concrete devices and passes them into remotes:

```java
Television tv = new Television();
Radio radio = new Radio();

BasicRemote basicTv = new BasicRemote(tv);
AdvancedRemote advancedTv = new AdvancedRemote(new Television());
BasicRemote basicRadio = new BasicRemote(radio);
AdvancedRemote advancedRadio = new AdvancedRemote(new Radio());
```

Clients use the abstraction:

```java
basicTv.power();
basicTv.volumeUp();

advancedTv.power();
advancedTv.volumeUp();
advancedTv.mute();

basicRadio.power();
basicRadio.volumeUp();

advancedRadio.power();
advancedRadio.volumeUp();
advancedRadio.mute();
```

Four classes—`BasicTelevisionRemote`, `AdvancedTelevisionRemote`, `BasicRadioRemote`, and `AdvancedRadioRemote`—are no longer needed. Two remote types can be combined with two device types through constructors.

## 9. Step 7 — Comparing behavior before and after refactoring

Run the exact same sequence of operations on the legacy classes and the new classes. The test example below can be placed in the same file as the classes above or in a separate test source root. The legacy side below mirrors the old behavior; the Bridge side is the new design.

```java
final class BridgeRegressionChecks {
    private BridgeRegressionChecks() { }

    static String snapshot(BasicOperations remote) {
        return "enabled=" + remote.isEnabled()
                + ",volume=" + remote.volume();
    }

    static String runBasic(BasicOperations remote) {
        remote.power();
        remote.volumeUp();
        return snapshot(remote);
    }

    static String runAdvanced(AdvancedOperations remote) {
        remote.power();
        remote.volumeUp();
        remote.mute();
        return snapshot(remote);
    }

    static void assertSame(String scenario, String before, String after) {
        if (!before.equals(after)) {
            throw new AssertionError(scenario + " differs: before=" + before
                    + ", after=" + after);
        }
        System.out.println("PASS " + scenario + ": " + after);
    }

    public static void main(String[] args) {
        assertSame("Basic + TV",
                runBasic(new LegacyBasicTelevisionRemote()),
                runBasic(new BasicRemote(new Television())));
        assertSame("Advanced + TV",
                runAdvanced(new LegacyAdvancedTelevisionRemote()),
                runAdvanced(new AdvancedRemote(new Television())));
        assertSame("Basic + Radio",
                runBasic(new LegacyBasicRadioRemote()),
                runBasic(new BasicRemote(new Radio())));
        assertSame("Advanced + Radio",
                runAdvanced(new LegacyAdvancedRadioRemote()),
                runAdvanced(new AdvancedRemote(new Radio())));
    }
}
```

The `BasicOperations` and `AdvancedOperations` interfaces are declared alongside the Abstraction. Both legacy and Bridge classes expose the same observable API, so tests can run the same scenarios across both designs. If production APIs should not implement test interfaces, use a thin test adapter in test sources to normalize calls instead of introducing test dependencies into business code.

Comparison results should match the initial table:

| Scenario | Legacy | Bridge | Result |
|---|---|---|---|
| Basic + TV | `enabled=true, volume=25` | `enabled=true, volume=25` | PASS |
| Advanced + TV | `enabled=true, volume=0` | `enabled=true, volume=0` | PASS |
| Basic + Radio | `enabled=true, volume=15` | `enabled=true, volume=15` | PASS |
| Advanced + Radio | `enabled=true, volume=0` | `enabled=true, volume=0` | PASS |

Mark a scenario PASS only after running both sides on equivalent fixtures. Do not compare previously used objects or share state between Legacy and Bridge; each run must construct fresh fixtures with identical initial values.

## 10. Step 8 — Checking edge cases

In addition to the four main flows, add the following tests:

| Case | Expected behavior |
|---|---|
| Increasing volume from 98 | Value does not exceed 100. |
| Increasing volume from 100 | Remains 100. |
| Setting volume to -1 | Throws `IllegalArgumentException`, preserves previous value. |
| Setting volume to 101 | Throws `IllegalArgumentException`, preserves previous value. |
| Calling `power()` twice | Power state returns to its initial state. |
| Constructor receives `null` | Rejected explicitly. |
| Creating two separate TVs | Changing the volume of the first TV does not affect the second TV. |

Tests should observe both the exception and the post-exception state. For example, if `setVolume(101)` throws an error yet already wrote 101 before validating, the contract is still violated.

## 11. Step 9 — Migrating clients and removing legacy combinatorial classes

After behavior-comparison tests pass, migrate clients from combined classes to the abstraction API. Proceed in order:

1. Create the new Concrete Implementors and Refined Abstractions.
2. Update the factory or composition root to wire devices with remotes.
3. Migrate each client to accept `RemoteControl` or the appropriate Refined Abstraction type.
4. Search for remaining references to legacy classes in constructors, factories, configuration, reflection, and dependency injection.
5. Re-run regression and integration tests after each migration batch.
6. Delete legacy combinatorial classes only when no client or configuration uses them anymore.

Do not delete legacy classes immediately after the new example compiles. Legacy classes may still be instantiated indirectly or contain a business rule not yet migrated. If the old API must be maintained for a transition period, keep a time-bounded forwarding adapter with explicit removal criteria.

## 12. Exercise completion criteria

| Criterion | Evidence |
|---|---|
| Identifying two dimensions of variation | Points out remote type and device type in the legacy tree. |
| Reasonable Implementor contract | `Device` contains only the shared operations needed in exercise scope. |
| Bridge established | `RemoteControl` holds `Device` via composition. |
| Clear Refined Abstractions | Basic and Advanced represent distinct control behaviors. |
| Independent Concrete Implementors | TV and radio own their own separate state. |
| Behavior preserved | Four Legacy/Bridge scenarios produce equivalent results. |
| Edge cases tested | Volume bounds, power toggling, null handling, and independent state have tests. |
| Clients migrated | Clients do not depend on concrete device classes. |
| Legacy classes safely removed | Zero remaining references after regression tests and build pass. |

## 13. Self-assessment questions

1. Why are `BasicTelevisionRemote` and `BasicRadioRemote` signs that two dimensions of variation are coupled?
2. If `VoiceRemote` is added, which class needs to be added in the Bridge design?
3. If `Projector` is added, does `RemoteControl` need to change? Why?
4. Why must volume state reside in the Concrete Implementor rather than in the remote?
5. Why must fresh fixtures with identical initial state be created when comparing Legacy and Bridge?
6. What can happen if legacy classes are deleted before finding all references from factories or reflection?

## Conclusion

Refactor a combinatorial inheritance tree to Bridge by separating remote type from device type, creating an Implementor contract for foundational operations, and wiring both sides via composition. Regression tests must capture legacy behavior before editing, then run the same scenarios on the new design and compare state, errors, and critical side effects. Only migrate all clients and delete combinatorial classes once there is evidence that behavior is preserved and no old dependencies remain. This approach reduces the number of combined classes while keeping the system stable.
