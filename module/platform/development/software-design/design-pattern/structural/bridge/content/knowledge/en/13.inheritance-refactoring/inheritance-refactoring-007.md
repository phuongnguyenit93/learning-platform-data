# Choosing the Migration Order of Each Branch to Reduce Change Scope

## Learning Objectives

After this lesson, you will be able to:

- Identify two coupled branches of variation in an inheritance system.
- Evaluate which branch should be extracted first based on volatility, dependency scope, and contract stability.
- Refactor incrementally from combined classes to Bridge while keeping legacy callers working during the transition.
- Use compatibility facades, factories, and a composition root for gradual migration.
- Determine when it is safe to remove legacy combined classes.

## Why Refactoring Order Matters

A system may have accumulated many subclasses representing each combination between two dimensions of variation. For example, a device control application has `BasicRemoteTV`, `AdvancedRemoteTV`, `BasicRemoteRadio`, and `AdvancedRemoteRadio`. Each class both exposes remote features and contains logic for operating a device.

Converting the entire structure to Bridge in a single step often creates a large scope of change: many classes, many callers, and many instantiation sites must change simultaneously. If a bug arises, it is hard to tell whether the error came from separating the abstraction, separating the implementation, or wiring the two sides together.

Safe refactoring should extract one branch at a time in an intentional order. After each step, the code still compiles, existing behavior is preserved, and the scope of change can be verified before moving to the next step.

In this lesson, "branch" refers to the two dimensions of variation in the design:

- **Abstraction branch:** control styles and user-facing features.
- **Implementation branch:** device types and how operations are executed on each device.

There is no single fixed order suitable for every system. Choose the branch with clearer boundaries, more duplicated code, or higher rate of change to extract first, while maintaining a compatibility path for the rest.

## Surveying Before Making Changes

Before refactoring, map the current classes and callers. For each combined class, record:

- Which control features are provided.
- Which specific device is operated on.
- Which code is shared control policy.
- Which code depends on hardware, SDKs, or device protocols.
- Which callers instantiate the class and which public APIs are used.
- Which combinations are genuinely supported by the business domain.

For example, the following matrix clarifies the two dimensions and migration scope:

| Current Class | Abstraction Branch | Implementation Branch |
|---|---|---|
| `BasicRemoteTV` | Basic | Television |
| `AdvancedRemoteTV` | Advanced | Television |
| `BasicRemoteRadio` | Basic | Radio |
| `AdvancedRemoteRadio` | Advanced | Radio |

Then flag high-risk spots:

- Classes with many callers or used across multiple modules.
- Classes mixing business logic and device code.
- Classes frequently modified due to requirements specific to one device.
- Classes in the same branch copying large amounts of identical code.
- Invalid combinations that are not yet explicitly checked.

Characterization tests should be in place before migration. These tests capture observable behavior of the current system, such as power on/off, volume up, mute, and boundary values. The goal is to protect existing behavior during structural changes, even when legacy code is poorly organized.

## Which Branch First?

Base your choice on where dependencies concentrate and where the contract can stabilize first. The table below suggests how to choose:

| Current Situation | Branch to Extract First | Reason |
|---|---|---|
| Hardware control code is duplicated across many classes; devices change frequently | Implementation | Consolidates device operations into the `Device` contract, reduces hardware-dependent code, and allows testing each device independently. |
| Business API is already clear; devices are already encapsulated behind a stable interface | Abstraction | Separates control feature variants without having to relocate well-bounded device code. |
| Both branches change frequently and contracts are unclear | A small vertical slice | Pick one representative pair, extract both sides in a small scope to validate the contract before scaling out. |
| One branch has only a single variant and is unlikely to expand | Do not extract that branch yet | No need to add another hierarchy if there is no independent reason to change. |

A practical way to evaluate is to examine three factors:

1. **Fan-out:** how many classes or callers does a change in this branch affect?
2. **Change frequency:** which branch receives new requirements or bug fixes most often?
3. **Contract stability:** can a small, clear interface be defined that existing variants can all satisfy?

A branch with high fan-out and a sufficiently stable contract is usually a good candidate to extract first. If fan-out is high but classes do not yet share clear semantics, do a small vertical slice to verify the contract rather than rushing to create a generic interface.

## Default Workflow: Extract Implementation First

In the Remote Control example, TV and Radio manipulation code is often duplicated across multiple control classes. Therefore, we extract the implementation branch first. Legacy control classes continue to exist during the transition, delegating device operations through `Device`.

### Step 1: Define the device contract

Find the operations every device in this group must support with identical semantics. For example:

```java
interface Device {
    void powerOn();
    void powerOff();
    int volume();
    void setVolume(int level);
}
```

This contract is the Implementor. It should not contain operations specific to a single vendor or device. If a device does not support volume, extract `VolumeDevice` as a separate capability instead of forcing that device to implement a meaningless method.

### Step 2: Move device logic into Concrete Implementors

Create concrete classes responsible for each device:

```java
final class Television implements Device {
    private int volume = 20;

    @Override
    public void powerOn() {
        System.out.println("TV on");
    }

    @Override
    public void powerOff() {
        System.out.println("TV off");
    }

    @Override
    public int volume() {
        return volume;
    }

    @Override
    public void setVolume(int level) {
        checkVolume(level);
        volume = level;
    }

    private void checkVolume(int level) {
        if (level < 0 || level > 100) {
            throw new IllegalArgumentException("Volume must be between 0 and 100");
        }
    }
}

final class Radio implements Device {
    private int volume = 15;

    @Override
    public void powerOn() {
        System.out.println("Radio on");
    }

    @Override
    public void powerOff() {
        System.out.println("Radio off");
    }

    @Override
    public int volume() {
        return volume;
    }

    @Override
    public void setVolume(int level) {
        if (level < 0 || level > 100) {
            throw new IllegalArgumentException("Volume must be between 0 and 100");
        }
        volume = level;
    }
}
```

After this step, TV and Radio operation details have their own home. However, combined classes may still remain because legacy callers use their names and constructors.

### Step 3: Keep legacy classes as compatibility facades

To reduce change scope, legacy classes can be kept as thin forwarding layers. They create the right device and delegate to shared logic:

```java
abstract class LegacyRemoteFacade {
    private final Device device;

    protected LegacyRemoteFacade(Device device) {
        this.device = java.util.Objects.requireNonNull(device);
    }

    public void powerOn() {
        device.powerOn();
    }

    public void powerOff() {
        device.powerOff();
    }

    public void volumeUp() {
        device.setVolume(Math.min(100, device.volume() + 10));
    }

    protected void setVolume(int level) {
        device.setVolume(level);
    }
}

// Keep the old API so existing callers do not have to change immediately.
final class BasicRemoteTV extends LegacyRemoteFacade {
    BasicRemoteTV() {
        super(new Television());
    }
}

final class AdvancedRemoteTV extends LegacyRemoteFacade {
    AdvancedRemoteTV() {
        super(new Television());
    }

    public void mute() {
        setVolume(0);
    }
}
```

`BasicRemoteRadio` and `AdvancedRemoteRadio` can use the same forwarding approach with `new Radio()`. During this phase, legacy class names still work, while device logic is already centralized in Concrete Implementors. This is an intermediate step to reduce risk for callers.

### Step 4: Extract the abstraction branch

Once the `Device` contract is stable and device classes have been tested independently, create the shared Abstraction for remotes:

```java
abstract class RemoteControl {
    protected final Device device;

    protected RemoteControl(Device device) {
        this.device = java.util.Objects.requireNonNull(device);
    }

    public final void powerOn() {
        device.powerOn();
    }

    public final void powerOff() {
        device.powerOff();
    }

    public void volumeUp() {
        device.setVolume(Math.min(100, device.volume() + 10));
    }

    protected final void setVolume(int level) {
        device.setVolume(level);
    }
}

final class BasicRemote extends RemoteControl {
    BasicRemote(Device device) {
        super(device);
    }
}

final class AdvancedRemote extends RemoteControl {
    AdvancedRemote(Device device) {
        super(device);
    }

    public void mute() {
        setVolume(0);
    }
}
```

At this point, `BasicRemote` and `AdvancedRemote` represent only control feature variants. `Television` and `Radio` represent only device variants. Each dimension can be extended independently.

### Step 5: Switch the composition root to the new structure

Instead of instantiating combined classes, new callers pair the two objects via constructor:

```java
RemoteControl basicTv = new BasicRemote(new Television());
RemoteControl basicRadio = new BasicRemote(new Radio());
AdvancedRemote advancedTv = new AdvancedRemote(new Television());
AdvancedRemote advancedRadio = new AdvancedRemote(new Radio());

basicTv.powerOn();
advancedRadio.powerOn();
advancedRadio.mute();
```

A factory or application configuration can handle choosing the device and control style. Business classes accept only `RemoteControl` or an appropriate refined type, rather than instantiating combined classes themselves.

### Step 6: Remove legacy facades once callers have migrated

Delete `BasicRemoteTV`, `AdvancedRemoteTV`, and similar combined classes only after:

- No callers directly instantiate them.
- External integration points have migrated to the new API or have a clear compatibility plan.
- Tests for legacy behavior have been migrated to test the Abstraction, Implementors, and paired combinations.
- Configuration, factories, and usage documentation point to the new structure.

If legacy classes are public APIs used by other modules, deprecated facades can be retained for one release cycle. Facades must only forward to the new Bridge and must not continue holding business or device logic.

## When Should You Extract the Abstraction First?

The reverse order is suitable if devices are already encapsulated behind a stable interface, while control logic is duplicated across multiple per-device classes. In that case, you can:

1. Define the shared business API for controls.
2. Create the Abstraction and Refined Abstractions corresponding to features.
3. Keep existing device ports behind a temporarily stable contract.
4. Migrate each control class to use the new Abstraction.
5. Once callers use the shared control API, standardize the device branch into Implementor and Concrete Implementors.

For example, if the application already has `TelevisionPort` and `RadioPort` with a unified contract, we can migrate `BasicRemote` and `AdvancedRemote` to accept a shared device port first. Afterward, existing ports can be consolidated or renamed to `Device` if the semantics fit. There is no need to create a new interface just to rename; standardize only when the current contract does not yet express shared operations properly.

Do not choose the abstraction first merely because control classes have similar names. If each class still calls TV-specific or Radio-specific APIs directly, a sufficiently clear implementation boundary is needed before Refined Abstractions can share it.

## Migrating via a Vertical Slice When Both Branches Are Risky

If both dimensions have many dependencies and unclear contracts, do not migrate the entire hierarchy at once. Pick one representative pair, such as `AdvancedRemoteTV`, and take that pair through the full Bridge flow:

1. Identify the business operations callers need.
2. Define the minimal Implementor contract sufficient for those operations.
3. Create one Concrete Implementor for TV.
4. Create `AdvancedRemote` holding the implementor via composition.
5. Run characterization tests and contract tests on the new pair.
6. Assess the scope of change and extensibility before migrating the next pair.

Once the first slice proves the boundary fits, apply the same structure to Radio and the remaining control styles. If non-shared operations or different capabilities appear along the way, adjust the contract before scaling out.

## Managing Callers and Transition State

A refactoring may require multiple API versions to coexist. Classify callers:

| Caller Group | Migration Strategy |
|---|---|
| Internal callers that are easy to update | Migrate directly to the new Abstraction once new classes are ready |
| Callers in other modules within the same repository | Use facades or forwarding constructors, then migrate module by module |
| External callers or public APIs | Retain compatibility wrappers according to the product's versioning policy |
| Callers using only a subset of features | Inject the minimal abstraction/capability the caller needs |

If legacy objects store state such as volume, power on/off, or current channel, determine where that state lives after refactoring. Typically, device-owned state should live in the Concrete Implementor; control-session state or interaction rules belong in the Abstraction. When migrating a live object, explicitly define how state is copied or handed off. Do not instantiate a new `Device` and assume it retains the legacy object's state.

## Verification After Each Step

After each small step, verify the exact scope that changed:

- **After extracting the Implementor:** each device passes contract tests; legacy classes forward operations accurately.
- **After extracting the Abstraction:** control styles preserve behavior; no direct dependencies on concrete device classes remain.
- **After updating wiring:** factories construct valid pairs; invalid configurations are rejected early.
- **After migrating callers:** no instantiations of combined classes remain in migrated caller groups.
- **Before removing facades:** search all references, check public APIs, and run relevant integration tests.

Use source-code search to locate remaining references to legacy class names. Do not delete a class just because one module has finished migrating if callers remain in other modules. Each step should produce a small change that can be reviewed and reverted independently.

## Mistakes to Avoid

- **Extracting both branches simultaneously across the whole system:** changes too many classes and makes bugs hard to isolate.
- **Creating a generic interface too early:** the contract may contain methods meaningless to some implementations.
- **Maintaining two sources of logic:** legacy facades and the new Bridge both hold control or device logic, causing behavior to diverge.
- **Migrating callers before a compatibility path exists:** creates an unnecessarily large change across dependent modules.
- **Deleting legacy classes immediately after creating new ones:** can break public APIs or undiscovered callers.
- **Migrating state without rules:** creates new implementations while dropping active state.
- **Using `instanceof` to compensate for a weak contract:** makes the Abstraction depend on Concrete Implementors and defeats the benefit of Bridge.

## Takeaways

Choose the refactoring order based on fan-out, change frequency, and contract stability. In the device control example, extracting the implementation first consolidates TV and Radio operations into `Device`; legacy classes can temporarily act as facades. Then extract `RemoteControl` and Refined Abstractions, move wiring to the composition root, and remove facades once callers migrate. If the abstraction branch is already clear and devices are well encapsulated, the order can be reversed. When both branches are risky, migrate a small vertical slice first to validate the design.
