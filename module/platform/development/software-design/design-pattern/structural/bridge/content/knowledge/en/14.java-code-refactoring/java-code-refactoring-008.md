# Removing Redundant Combinatorial Classes After Regression Testing and Behavioral Comparison

When refactoring an inheritance hierarchy to **Bridge**, creating the Implementor interface and new device classes does not mean you can immediately delete the old combined classes. Legacy classes may contain small behaviors undocumented in design specs: default values, state limits, operation ordering, or error-handling rules.

To remove combined classes safely, first capture existing behavior with regression tests, then run the same scenarios on the Bridge design and compare results. Only when behavior is preserved within required bounds, Clients have switched to the new abstraction, and no references to the legacy classes remain should you delete the redundant combined classes.

## 1. Identifying Which Classes Are Truly Redundant

Suppose a control system has two remote types and two device types:

- Remote types: `Basic` and `Advanced`.
- Device types: `Television` and `Radio`.

The legacy design creates four combined classes:

```text
BasicTelevisionRemote
AdvancedTelevisionRemote
BasicRadioRemote
AdvancedRadioRemote
```

These classes may duplicate power on/off and volume-adjustment behavior. The difference between `Basic` and `Advanced` belongs to the abstraction dimension; the difference between TV and radio belongs to the implementation dimension. Bridge separates those two dimensions so they can be paired via composition.

However, before deleting old classes, check whether they contain any behavior beyond combining the two choices. For example, `AdvancedRadioRemote` might cap volume in a special way, or `BasicTelevisionRemote` might have a different initial value. Those rules must be moved into the proper abstraction or Concrete Implementor before the legacy classes are removed.

## 2. Capturing Current Behavior with Characterization Tests

A characterization test records what the current system actually does. It is especially useful when refactoring legacy code without a complete specification.

Before making changes, list the key scenarios:

| Scenario | Operations | Behavior to Capture |
|---|---|---|
| Basic TV | Power on, volume up | Final power state and volume |
| Basic Radio | Power on, volume up | Final power state and volume |
| Advanced TV | Power on, volume up, mute | Power state and volume equal to 0 |
| Advanced Radio | Power on, volume up, mute | Power state and volume equal to 0 |
| Volume limits | Increase above max or decrease below min | Volume stays within valid bounds |
| Repeated power toggles | Send two consecutive power commands | Device returns to initial state |

Check both observable state and important side effects. If powering on sends a hardware command, tests must verify that the command is sent accurately and in the right order, not merely inspect an in-memory boolean.

Initial tests may reflect both desired behavior and outdated behavior that is no longer appropriate. Classify clearly: which behaviors must be kept for compatibility, and which are known bugs permitted to be fixed within the refactoring scope. Do not inadvertently turn an old bug into a new contract simply because a characterization test recorded it.

## 3. Designing Bridge After Identifying Behavior to Preserve

Once you know which behaviors to preserve, create an Implementor contract containing the primitive operations the abstraction uses:

```java
interface Device {
    boolean isEnabled();
    void enable();
    void disable();
    int volume();
    void setVolume(int value);
}
```

TV and radio implement the contract while keeping their own state:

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
        volume = Math.max(0, Math.min(100, value));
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
        volume = Math.max(0, Math.min(100, value));
    }
}
```

The Abstraction holds a reference to `Device` via composition. Remote types extend high-level behavior:

```java
abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = java.util.Objects.requireNonNull(device);
    }

    public final void power() {
        if (device.isEnabled()) {
            device.disable();
        } else {
            device.enable();
        }
    }

    public final void volumeUp() {
        device.setVolume(device.volume() + 5);
    }

    protected final void muteDevice() {
        device.setVolume(0);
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
        muteDevice();
    }
}
```

Now `BasicRemote` can pair with either TV or radio. `AdvancedRemote` can also pair with both. There is no need to create a dedicated remote class per pair.

## 4. Comparing Old and New Behavior Under Identical Scenarios

Do not check only that the new classes compile or share the same method names. Run the exact same sequence of operations on the legacy implementation and the new Bridge, then compare the observable state.

The snippet below is a standalone Java program illustrating how to perform the comparison. The `Legacy...` classes simulate the pre-refactoring inheritance design; `Device`, `Television`, `Radio`, `RemoteControl`, and the new remotes represent the Bridge design after refactoring. You can save it as `BridgeRegressionRefactor.java`.

```java
public final class BridgeRegressionRefactor {
    // ---------- Legacy design: combinatorial classes ----------
    interface LegacyRemote {
        void power();
        void volumeUp();
        boolean isEnabled();
        int volume();
    }

    interface LegacyAdvancedRemote extends LegacyRemote {
        void mute();
    }

    static abstract class LegacyTelevision {
        private boolean enabled;
        private int volume = 20;

        public void power() {
            enabled = !enabled;
        }

        public void volumeUp() {
            volume = Math.min(100, volume + 5);
        }

        public void mute() {
            volume = 0;
        }

        public boolean isEnabled() {
            return enabled;
        }

        public int volume() {
            return volume;
        }
    }

    static final class LegacyBasicTelevisionRemote
            extends LegacyTelevision implements LegacyRemote {
    }

    static final class LegacyAdvancedTelevisionRemote
            extends LegacyTelevision implements LegacyAdvancedRemote {
    }

    static abstract class LegacyRadio {
        private boolean enabled;
        private int volume = 10;

        public void power() {
            enabled = !enabled;
        }

        public void volumeUp() {
            volume = Math.min(100, volume + 5);
        }

        public void mute() {
            volume = 0;
        }

        public boolean isEnabled() {
            return enabled;
        }

        public int volume() {
            return volume;
        }
    }

    static final class LegacyBasicRadioRemote
            extends LegacyRadio implements LegacyRemote {
    }

    static final class LegacyAdvancedRadioRemote
            extends LegacyRadio implements LegacyAdvancedRemote {
    }

    // ---------- New design: Bridge ----------
    interface Device {
        boolean isEnabled();
        void enable();
        void disable();
        int volume();
        void setVolume(int value);
    }

    static final class Television implements Device {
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
            volume = Math.max(0, Math.min(100, value));
        }
    }

    static final class Radio implements Device {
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
            volume = Math.max(0, Math.min(100, value));
        }
    }

    static abstract class RemoteControl {
        private final Device device;

        protected RemoteControl(Device device) {
            this.device = java.util.Objects.requireNonNull(device);
        }

        public final void power() {
            if (device.isEnabled()) {
                device.disable();
            } else {
                device.enable();
            }
        }

        public final void volumeUp() {
            device.setVolume(device.volume() + 5);
        }

        protected final void muteDevice() {
            device.setVolume(0);
        }
    }

    static final class BasicRemote extends RemoteControl {
        BasicRemote(Device device) {
            super(device);
        }
    }

    static final class AdvancedRemote extends RemoteControl {
        AdvancedRemote(Device device) {
            super(device);
        }

        public void mute() {
            muteDevice();
        }
    }

    // ---------- Shared regression scenarios ----------
    static String state(String kind, boolean enabled, int volume) {
        return kind + "|enabled=" + enabled + "|volume=" + volume;
    }

    static String runLegacyBasic(String kind, LegacyRemote remote) {
        remote.power();
        remote.volumeUp();
        return state(kind, remote.isEnabled(), remote.volume());
    }

    static String runBridgeBasic(String kind, Device device) {
        RemoteControl remote = new BasicRemote(device);
        remote.power();
        remote.volumeUp();
        return state(kind, device.isEnabled(), device.volume());
    }

    static String runLegacyAdvanced(
            String kind, LegacyAdvancedRemote remote) {
        remote.power();
        remote.volumeUp();
        remote.mute();
        return state(kind, remote.isEnabled(), remote.volume());
    }

    static String runBridgeAdvanced(String kind, Device device) {
        AdvancedRemote remote = new AdvancedRemote(device);
        remote.power();
        remote.volumeUp();
        remote.mute();
        return state(kind, device.isEnabled(), device.volume());
    }

    static void assertSame(String scenario, String before, String after) {
        if (!before.equals(after)) {
            throw new AssertionError(
                    scenario + " differs: before=" + before
                            + ", after=" + after);
        }
        System.out.println("PASS " + scenario + ": " + after);
    }

    public static void main(String[] args) {
        assertSame("TV / Basic",
                runLegacyBasic("TV", new LegacyBasicTelevisionRemote()),
                runBridgeBasic("TV", new Television()));

        assertSame("Radio / Basic",
                runLegacyBasic("Radio", new LegacyBasicRadioRemote()),
                runBridgeBasic("Radio", new Radio()));

        assertSame("TV / Advanced",
                runLegacyAdvanced("TV", new LegacyAdvancedTelevisionRemote()),
                runBridgeAdvanced("TV", new Television()));

        assertSame("Radio / Advanced",
                runLegacyAdvanced("Radio", new LegacyAdvancedRadioRemote()),
                runBridgeAdvanced("Radio", new Radio()));

        System.out.println("All regression comparisons passed.");
    }
}
```

Run with Java 8 or later:

```bash
javac BridgeRegressionRefactor.java
java BridgeRegressionRefactor
```

Each scenario executes the exact same sequence of operations on the legacy class and the new Bridge classes, then compares power state and volume. If a mismatch occurs, the test reports the scenario and before/after values for investigation. In a real project, use your existing testing framework and also compare return values, exceptions, backend calls, and important side effects.

## 5. Expanding Tests Before Deleting Legacy Classes

The four scenarios above are only a starting point. Before removing combined classes, test additional edge cases and behaviors that matter to the system:

- Volume at 0 and 100; increasing or decreasing past limits.
- Sending multiple power commands and confirming state transitions accurately.
- Unreachable devices or rejected operations.
- Instantiating a remote with a `null` implementor or invalid configuration.
- Specific state such as TV channel or radio frequency if they fall within the refactoring scope.
- Backend call ordering if operations produce external side effects.
- Compatibility with legacy Clients, legacy configuration, and modules depending on the current API.

For real devices, you can use fake or mock implementors to test abstraction logic, then run integration tests against the adapter/backend. State-comparison tests do not replace protocol or hardware testing.

## 6. Removing Combined Classes in Controlled Steps

Once regression tests are green, remove legacy classes in this order:

1. **Create the new contract and Concrete Implementors.** Keep legacy classes intact while building and testing Bridge.
2. **Migrate one Client or usage flow.** Have that flow receive the new abstraction via constructor or dependency injection.
3. **Run behavioral comparisons.** Run the same fixtures and scenarios on the old and new flows; investigate every difference before continuing.
4. **Find all remaining references.** Check imports, constructors, factories, configuration, reflection, serialization, and plugin registries. A class may be instantiated indirectly without appearing in a direct `new` call.
5. **Migrate remaining Clients.** Change only wiring points; avoid adding Concrete Implementor checks inside business logic.
6. **Confirm no consumers of legacy classes remain.** Use source code search and build checks to confirm no references or configuration still need to be retained.
7. **Delete redundant combined classes.** Remove them in small groups after all usage flows have migrated and related tests remain green.
8. **Re-run the full regression suite.** Confirm removing legacy classes did not alter behavior or packaging.

Do not delete a class just because it shares a similar name with a new class. If the legacy class still contains required business rules, move those rules to the proper abstraction, implementor, or collaborator first. Nor should you keep an old class indefinitely as a forwarding wrapper if compatibility or migration requirements no longer exist.

## 7. Criteria for Deciding Legacy Classes Can Be Removed

| Condition | Required Evidence |
|---|---|
| Behavior captured | Characterization tests cover active usage flows. |
| New Bridge equivalent | Identical scenarios yield matching results and side effects. |
| Clients migrated | Business flows use the new abstraction via composition. |
| No legacy class dependencies remain | No source references, configuration, or class-loading hooks still need to be kept. |
| Contract stable | Concrete Implementors satisfy the same semantics and error conventions. |
| Post-removal tests pass | Build and regression suite pass after legacy classes are removed. |

If any condition lacks evidence, continue keeping the legacy classes during the migration window or define clearly the compatibility scope to preserve. Do not equate a single passing sample test with full system compatibility.

## 8. Distinguishing Acceptable Differences from Unintended Regressions

Refactoring sometimes coincides with requirement changes. For example, previously radio allowed volume above 100, whereas a new requirement specifies a limit of 100. In that case, before and after results will intentionally differ.

Document clearly which category each difference belongs to:

- **Unintended regression:** committed behavior was altered by refactoring. Fix the new implementation or adjust the migration path.
- **Intentional bug fix:** legacy behavior violated requirements; the change must have an explicit decision and new tests describing the desired behavior.
- **Contract change:** public API or semantics changed; evaluate versioning and Client impact.
- **Environmental difference:** real backends have latency, connection failures, or physical behavior differing from fakes; integration tests and proper async handling are needed.

Never make comparison tests pass by ignoring differing fields without explanation. Every exception must have a clear business or contractual justification.

## 9. Common Mistakes When Cleaning Up Classes After Refactoring

**Deleting legacy classes immediately after new code compiles.** Compilation verifies only types and signatures, not behavior. Run regression tests and compare states before deleting.

**Comparing only final outcomes.** Two flows can end in the same state while calling the backend in the wrong order or triggering different side effects. Check key interactions and observable errors.

**Overlooking indirect instantiation.** Factories, dependency injection, reflection, or configuration files may still reference legacy classes. Inspect all object-creation paths, not just `new` expressions.

**Leaving unique logic in a legacy class and deleting it.** Before deleting, identify every method and state still needed, then move them into their proper responsibilities.

**Keeping legacy wrappers indefinitely.** If a wrapper exists only for migration compatibility, document remaining consumers and removal conditions. When no one needs it anymore, delete it to avoid maintaining two paths.

**Editing tests to hide differences.** Tests must reflect the contract and desired behavior. If requirements change, update specs and tests intentionally; never lower standards just to get a refactoring merged.

## 10. Final Review Checklist

- Legacy combined classes and their responsibilities have been cataloged.
- Characterization tests were created before making changes.
- The new Bridge preserves shared behavior via the Abstraction and Implementor contract.
- Identical legacy and new scenarios were executed and compared.
- Every difference is categorized and explained.
- Clients, factories, configuration, and class-loading mechanisms have been migrated.
- No required references to legacy combined classes remain.
- The build and regression suite still succeed after removal.
- Key tests are retained to prevent regressions in future changes.

## Conclusion

Remove redundant combined classes only after capturing legacy behavior, implementing the new Bridge, and comparing identical scenarios via regression tests. Once outputs, side effects, and contracts are verified, migrate Clients to the new abstraction, locate all remaining references, and delete legacy classes incrementally. This approach reduces combinatorial class counts while preserving the behavior the system relies on.
