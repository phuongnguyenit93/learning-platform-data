# Testing Variant Switching and Ensuring Old Products Are Never Combined with a New Family

**Chapter:** Testing  
**Topic:** `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` — Learning about abstract factory in design patterns.

## Learning Objectives

After this lesson, you will be able to:

- Identify **product-family mixing** bugs when an application transitions from one Abstract Factory variant to another, such as from Light to Dark.
- Distinguish **Java type correctness** from **product-family correctness at the moment of use**.
- Design tests for `Light → Dark`, `Dark → Light`, repeated transitions, invalid configurations, and factories creating wrong-family products.
- Structure switching by **building a complete new set, validating it, and then swapping the current set** rather than updating individual components piecemeal.
- Explain the limitations of snapshots in multithreaded UI applications, asynchronous callbacks, and resources with separate lifecycles.

## 1. A Bug That Appears Only During Variant Switching

Suppose a Java application has a settings screen containing two product types:

- `Button`: the "Lưu" (Save) button.
- `Checkbox`: the "Nhận thông báo" (Enable notifications) checkbox.

The application supports two UI families:

| UI Family | `Button` Product | `Checkbox` Product | Factory |
| --- | --- | --- | --- |
| Light | `LightButton` | `LightCheckbox` | `LightUiFactory` |
| Dark | `DarkButton` | `DarkCheckbox` | `DarkUiFactory` |

A concrete factory produces a **compatible product suite**. When the screen is in Light mode, both products must belong to Light. When switching to Dark, both must become Dark products.

If you test only a **freshly initialized Light screen** and a **freshly initialized Dark screen** separately, you can still miss bugs during the **transition process**:

```text
Before:             Mid-switch:             After (desired):
LightButton         DarkButton              DarkButton
LightCheckbox       LightCheckbox  <- bug   DarkCheckbox
```

For example, the following code compiles cleanly:

```java
// Anti-pattern: updating fields piecemeal; depends on declared classes.
button = new DarkButton();
// A render pass or callback might run right here.
checkbox = new DarkCheckbox();
```

In the interval between the two assignments, the screen holds **DarkButton and LightCheckbox**. There is no type error because both still implement `Button` and `Checkbox`. Yet the **same-family** rule has been broken. If the second operation throws an exception, the mixed state can persist longer than a single frame.

The testing goal of this lesson is not merely "can a factory create products?", but also:

> **A single screen usage pass must draw all products from the same variant and the same assembly generation; when variant switching fails, it must never leave behind a half-old, half-new product set.**

This is an **application invariant**, not something Java automatically infers from interfaces.

## 2. Choosing the Right Unit of Consistency

In this lesson, **a screen snapshot** is the unit of consistency. It holds:

| Attribute | Meaning | Verification Condition |
| --- | --- | --- |
| `theme` | Selected product family | Light or Dark |
| `generation` | Assembly version of the product set | Both products must carry the same generation number |
| `button` | Product of type `Button` | Non-`null`; right family and generation |
| `checkbox` | Product of type `Checkbox` | Non-`null`; right family and generation |

**Family/theme** and **generation** are two distinct concepts. When switching `Light → Dark → Light`:

- Both the first and last families are Light.
- However, the final product set is a **new generation**, and must not be confused with earlier Light objects.

Generation in this lesson is illustrative metadata for **a single assembly pass**, not a mandatory attribute of Abstract Factory. In a real application, you can use a snapshot object, render session ID, or another lifecycle-ownership structure to ensure components belong to the same update batch.

**Consistency scope must be defined clearly.** If only one screen needs theme uniformity, the entire application does not necessarily share a single factory instance. Another window may use a different theme if business rules permit. However, **within a single render pass of the same screen**, components from two families must never be accidentally mixed.

## 3. Four Complementary Testing Layers

| Testing Layer | Question to Answer | Example Bug Caught |
| --- | --- | --- |
| **Factory contract test** | Does each `UiFactory` create complete, same-family products? | `DarkUiFactory` returns `LightCheckbox` |
| **Transition test** | When switching variants, is the entire product set swapped atomically? | `Button` changes first while `Checkbox` stays old |
| **Failure/rollback test** | If creating or validating the new set fails, does the current set remain intact? | New factory returns `null` after button was created |
| **Integration/lifecycle test** | Does real UI render consistently amid async callbacks or rapid theme switching? | Callback from old Light screen paints onto new Dark screen |

These testing layers **do not replace one another**. A concrete factory returning two valid Dark products does not guarantee the screen swaps both components together. Conversely, a sound snapshot-swapping mechanism cannot fix a factory that mistakenly produces a LightCheckbox while claiming to be Dark.

## 4. Transition Design: Prepare, Validate, Publish

A testable structure creates **an immutable snapshot object** holding the complete product set. The transition flow has three steps:

1. **Prepare:** select the target family's `UiFactory` and create **all** new products.
2. **Validate:** verify non-`null`, right family, right generation, and required contract conditions.
3. **Publish/commit:** only after validation succeeds, swap **a single snapshot reference** so subsequent reads observe the complete new set.

```mermaid
flowchart TD
    A["Current snapshot: Light, gen 1"] --> B["Select DarkUiFactory"]
    B --> C["Create DarkButton + DarkCheckbox, gen 2"]
    C --> D{"Entire set valid?"}
    D -->|No| E["Keep Light, gen 1 intact; throw error"]
    D -->|Yes| F["Swap snapshot reference atomically"]
    F --> G["Current snapshot: Dark, gen 2"]
```

Key point: **updating the reference is one operation**, rather than updating individual `Button` and `Checkbox` fields. A usage pass must **read the snapshot once**, then use the products inside that snapshot.

The following snippet can still mix generations even when the system uses snapshots:

```java
// Avoid: reading from the current source twice within the same render pass.
Button oldOrNewButton = controller.snapshot().button();
// A theme switch could happen between the two reads.
Checkbox oldOrNewCheckbox = controller.snapshot().checkbox();
```

The right approach is:

```java
// One read for one processing pass.
ScreenSnapshot snapshot = controller.snapshot();
Button button = snapshot.button();
Checkbox checkbox = snapshot.checkbox();
```

That way, even if another thread swaps the snapshot right after the read, both products in the in-flight pass belong to **one already-verified snapshot**. That pass may finish using the old set; that is fundamentally different from **mixing two sets**.

## 5. Complete Java 8 Example: Testing Light ↔ Dark Switching

The example below simulates UI with strings, needing no UI library. Each product carries an **immutable** `Theme` and `generation`. `ScreenSnapshot` validates the product pair at construction time. `ScreenController` uses `AtomicReference<ScreenSnapshot>` to swap the entire snapshot once the new set is valid.

The program also includes `BrokenDarkFactory`, which intentionally creates a DarkButton and a LightCheckbox to demonstrate **testing a failed transition where the old state remains intact**.

Save **all of the code** into `ThemeTransitionTestDemo.java` (Java 8 or later):

```java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

enum Theme {
    LIGHT, DARK
}

// Immutable metadata: helps the example check same family and generation.
interface FamilyProduct {
    Theme theme();
    long generation();
}

interface Button extends FamilyProduct {
    String render(String label);
}

interface Checkbox extends FamilyProduct {
    String render(String label, boolean checked);
}

// Abstract Factory creating two product types of the same family.
interface UiFactory {
    Theme theme();
    Button createButton(long generation);
    Checkbox createCheckbox(long generation);
}

abstract class BaseFamilyProduct implements FamilyProduct {
    private final Theme theme;
    private final long generation;

    BaseFamilyProduct(Theme theme, long generation) {
        this.theme = Objects.requireNonNull(theme, "theme");
        if (generation <= 0) {
            throw new IllegalArgumentException("generation must be positive");
        }
        this.generation = generation;
    }

    @Override
    public final Theme theme() {
        return theme;
    }

    @Override
    public final long generation() {
        return generation;
    }
}

// Light family.
final class LightButton extends BaseFamilyProduct implements Button {
    LightButton(long generation) {
        super(Theme.LIGHT, generation);
    }

    @Override
    public String render(String label) {
        return "[LIGHT gen " + generation() + "] Button: " + label;
    }
}

final class LightCheckbox extends BaseFamilyProduct implements Checkbox {
    LightCheckbox(long generation) {
        super(Theme.LIGHT, generation);
    }

    @Override
    public String render(String label, boolean checked) {
        return "[LIGHT gen " + generation() + "] Checkbox: " + label
                + (checked ? " [x]" : " [ ]");
    }
}

final class LightUiFactory implements UiFactory {
    @Override
    public Theme theme() {
        return Theme.LIGHT;
    }

    @Override
    public Button createButton(long generation) {
        return new LightButton(generation);
    }

    @Override
    public Checkbox createCheckbox(long generation) {
        return new LightCheckbox(generation);
    }
}

// Dark family.
final class DarkButton extends BaseFamilyProduct implements Button {
    DarkButton(long generation) {
        super(Theme.DARK, generation);
    }

    @Override
    public String render(String label) {
        return "[DARK gen " + generation() + "] Button: " + label;
    }
}

final class DarkCheckbox extends BaseFamilyProduct implements Checkbox {
    DarkCheckbox(long generation) {
        super(Theme.DARK, generation);
    }

    @Override
    public String render(String label, boolean checked) {
        return "[DARK gen " + generation() + "] Checkbox: " + label
                + (checked ? " [x]" : " [ ]");
    }
}

final class DarkUiFactory implements UiFactory {
    @Override
    public Theme theme() {
        return Theme.DARK;
    }

    @Override
    public Button createButton(long generation) {
        return new DarkButton(generation);
    }

    @Override
    public Checkbox createCheckbox(long generation) {
        return new DarkCheckbox(generation);
    }
}

// Faulty factory: valid interface signatures yet mixes product families.
final class BrokenDarkFactory implements UiFactory {
    @Override
    public Theme theme() {
        return Theme.DARK;
    }

    @Override
    public Button createButton(long generation) {
        return new DarkButton(generation);
    }

    @Override
    public Checkbox createCheckbox(long generation) {
        return new LightCheckbox(generation); // Wrong family!
    }
}

// Fully assembled and immutable snapshot.
final class ScreenSnapshot {
    private final Theme theme;
    private final long generation;
    private final Button button;
    private final Checkbox checkbox;

    ScreenSnapshot(
            Theme theme, long generation, Button button, Checkbox checkbox) {
        this.theme = Objects.requireNonNull(theme, "theme");
        if (generation <= 0) {
            throw new IllegalArgumentException("generation must be positive");
        }
        this.button = Objects.requireNonNull(button, "button");
        this.checkbox = Objects.requireNonNull(checkbox, "checkbox");

        if (button.theme() != theme || checkbox.theme() != theme) {
            throw new IllegalArgumentException("Mixed-family products");
        }
        if (button.generation() != generation
                || checkbox.generation() != generation) {
            throw new IllegalArgumentException("Mixed-generation products");
        }
        this.generation = generation;
    }

    Theme theme() {
        return theme;
    }

    long generation() {
        return generation;
    }

    Button button() {
        return button;
    }

    Checkbox checkbox() {
        return checkbox;
    }

    String render() {
        return button.render("Lưu") + System.lineSeparator()
                + checkbox.render("Nhận thông báo", true);
    }
}

// Every read uses one snapshot. Theme switches are serialized.
final class ScreenController {
    private final AtomicReference<ScreenSnapshot> current;

    ScreenController(UiFactory initialFactory) {
        current = new AtomicReference<>(assemble(initialFactory, 1));
    }

    private static ScreenSnapshot assemble(UiFactory factory, long generation) {
        Objects.requireNonNull(factory, "factory");
        Theme theme = Objects.requireNonNull(factory.theme(), "factory.theme");
        Button button = factory.createButton(generation);
        Checkbox checkbox = factory.createCheckbox(generation);
        // Do not alter current state before validation finishes.
        return new ScreenSnapshot(theme, generation, button, checkbox);
    }

    synchronized void changeTo(UiFactory nextFactory) {
        ScreenSnapshot before = current.get();
        ScreenSnapshot candidate =
                assemble(nextFactory, before.generation() + 1);
        // Publish the whole set only once candidate is valid.
        current.set(candidate);
    }

    ScreenSnapshot snapshot() {
        return current.get();
    }

    String render() {
        ScreenSnapshot snapshot = current.get(); // Read only once!
        return snapshot.render();
    }
}

// Self-contained tests: no framework, fails with AssertionError.
public final class ThemeTransitionTestDemo {
    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static void verifySnapshot(ScreenSnapshot snapshot) {
        check(snapshot != null, "snapshot null");
        check(snapshot.button() != null, "button null");
        check(snapshot.checkbox() != null, "checkbox null");
        check(snapshot.button().theme() == snapshot.theme(),
                "button wrong family");
        check(snapshot.checkbox().theme() == snapshot.theme(),
                "checkbox wrong family");
        check(snapshot.button().generation() == snapshot.generation(),
                "button wrong generation");
        check(snapshot.checkbox().generation() == snapshot.generation(),
                "checkbox wrong generation");
    }

    public static void main(String[] args) {
        ScreenController controller = new ScreenController(new LightUiFactory());

        // 1. Initial state.
        ScreenSnapshot light1 = controller.snapshot();
        verifySnapshot(light1);
        check(light1.theme() == Theme.LIGHT && light1.generation() == 1,
                "Light initialization error");
        System.out.println("PASS: LIGHT gen 1");

        // 2. Light -> Dark: swaps whole set, old snapshot stays unmutated.
        controller.changeTo(new DarkUiFactory());
        ScreenSnapshot dark2 = controller.snapshot();
        verifySnapshot(dark2);
        verifySnapshot(light1);
        check(dark2.theme() == Theme.DARK && dark2.generation() == 2,
                "Dark switch error");
        check(light1.theme() == Theme.LIGHT && light1.generation() == 1,
                "old Light snapshot was mutated");
        check(light1 != dark2, "must create a new snapshot");
        System.out.println("PASS: DARK gen 2; old LIGHT snapshot intact");

        // 3. Faulty factory: must not publish a mixed-family set.
        boolean rejected = false;
        try {
            controller.changeTo(new BrokenDarkFactory());
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        check(rejected, "wrong-family factory must be rejected");
        check(controller.snapshot() == dark2,
                "on failure must preserve previous snapshot");
        System.out.println("PASS: rejected mixed family; still DARK gen 2");

        // 4. Dark -> Light after a failed transition.
        controller.changeTo(new LightUiFactory());
        ScreenSnapshot light3 = controller.snapshot();
        verifySnapshot(light3);
        check(light3.theme() == Theme.LIGHT && light3.generation() == 3,
                "switch back to Light error");
        System.out.println("PASS: LIGHT gen 3");

        // 5. Switch back and forth repeatedly, never yielding half-old/half-new snapshots.
        for (int i = 0; i < 100; i++) {
            UiFactory factory =
                    i % 2 == 0 ? new DarkUiFactory() : new LightUiFactory();
            controller.changeTo(factory);
            ScreenSnapshot snapshot = controller.snapshot();
            verifySnapshot(snapshot);
            check(snapshot.theme() == factory.theme(), "wrong loop theme");
        }
        System.out.println("PASS: 100 transitions remained consistent");

        // Single render pass uses both products from the same snapshot.
        System.out.println(controller.render());
    }
}
```

### Trying It Out

Save the code into `ThemeTransitionTestDemo.java`, then run:

```bash
javac -encoding UTF-8 ThemeTransitionTestDemo.java
java ThemeTransitionTestDemo
```

Expected output:

```text
PASS: LIGHT gen 1
PASS: DARK gen 2; old LIGHT snapshot intact
PASS: rejected mixed family; still DARK gen 2
PASS: LIGHT gen 3
PASS: 100 transitions remained consistent
[LIGHT gen 103] Button: Lưu
[LIGHT gen 103] Checkbox: Nhận thông báo [x]
```

Because after `LIGHT gen 3` the loop starts with Dark and runs exactly 100 times, it ends on Light, generation `103`. The purpose of the output is to check **two rendered lines sharing the same theme and generation**, not to inspect real UI colors.

### Analyzing the Example's Guarantees

1. **No family mixing:** `ScreenSnapshot`'s constructor rejects whenever `button.theme()` or `checkbox.theme()` differs from the chosen theme.
2. **No generation mixing:** a `LightButton` from generation 1 cannot coexist with a `LightCheckbox` from generation 3 even though both are Light.
3. **Failed transitions preserve old state:** `assemble()` constructs the entire new set before `current.set(candidate)`. When `BrokenDarkFactory` fails validation, `current` still points to the previous snapshot.
4. **No half-old, half-new states when reading one snapshot:** `AtomicReference.set()` publishes a complete reference; `snapshot()` or `render()` fetches that reference once and uses both components.
5. **Serializing transitions:** `synchronized changeTo(...)` prevents concurrent switch requests from generating duplicate generations in the example.

**Scope of guarantees to understand accurately:** `AtomicReference` only ensures consistent publication and reading of **a single snapshot object**. It does not automatically cause a UI framework to apply all DOM/Swing/JavaFX updates in the same frame, cancel old callbacks, or close resources tied to replaced widgets. Those behaviors require separate integration mechanisms.

## 6. Building a Variant-Switching Test Matrix

A theme-switching test suite should cover **before state → action → after state**, rather than only calling `createButton()` and `createCheckbox()` independently:

| Scenario | Post-Action Expectation | Bug Caught |
| --- | --- | --- |
| Initialize with Light | Button/Checkbox are both Light, same generation | One member created as Dark by mistake |
| Light → Dark | New set is all Dark, generation increments | Only Button replaced or only Checkbox replaced |
| Dark → Light | New set is all Light, generation increments | Misplaced Dark product caching |
| Light → Dark → Light | New Light is not confused with old Light | Reusing expired-lifecycle objects |
| Dark factory returns LightCheckbox | Faulty set is not published; old snapshot remains | Concrete factory contract violation |
| Factory returns `null` or throws exception | Current state is not updated | Publishing an incomplete set |
| Repeated transition requests | Every observed snapshot is self-consistent | Piecemeal updates or desynchronization |
| Two theme-switch requests close together | Final result follows an explicit ordering policy | Race condition / stale result overwriting newer one |
| Non-existent plugin/theme | Fails per policy; never mixes fallbacks | Drawing products from two different sources |

Tests should run a **shared contract test** for each concrete factory (`LightUiFactory`, `DarkUiFactory`, and future families), then use **transition tests** to verify the swapping process itself. In a real system, also test checked/unchecked state, focus, disabled state, and style tokens per specification.

## 7. Two Types of Bugs Related to Caching and State

### 7.1. Caching Old Products Causes New Sets to Mix

For example, a cache keyed only by product type:

```java
// Conceptual anti-pattern: cache ignores theme/lifecycle.
Map<String, Object> cache = new HashMap<>();
cache.put("checkbox", new LightCheckbox(1));
// After switching to Dark, cache lookup may still return LightCheckbox.
```

If caching is used, cache keys and object lifecycles must reflect **every dimension that affects compatibility** (such as theme, version, tenant, or generation when meaningful). Never use a shared cache for stateful products across multiple screens or users.

In the runnable example, `ScreenSnapshot` rejects `LightCheckbox(1)` when assembled into a generation-2 Dark snapshot. That acts as a **final safety gate**; proper cache design still needs to be engineered independently.

### 7.2. Screen State Differs from Product State

Suppose the user ticked "Nhận thông báo" before switching themes. There are two options depending on the application:

- **State separated from widgets:** checked state lives in a model/view-model; create the new UI suite and render it using the current state.
- **State held inside widgets:** before swapping snapshots, read the old state and transfer it to the new widget in a controlled manner.

Never reuse a `LightCheckbox` just to preserve state when the screen switches to Dark. That keeps an object of the **old family** inside the new set. Tests should verify that **required business state is preserved** while **displayed products still belong to the new family**.

In the console example, `Checkbox.render(label, checked)` takes state as a parameter; the product holds no `checked` field. This lets the lesson focus on family and generation. For real stateful widgets, verify the corresponding state-transfer behavior as well.

## 8. Variant Switching in Multithreaded Applications and Real UIs

`ScreenController` illustrates a safe transition boundary **at the object-graph level**. However, UI technologies have their own threading and lifecycle rules:

- **Swing:** component updates must obey the Event Dispatch Thread (EDT).
- **JavaFX:** UI scene-graph mutations must obey the JavaFX Application Thread.
- **Web UI:** state rendering may be scheduled and committed through a separate mechanism; async callbacks can arrive after the theme or screen has already switched.

A conceptual failure example:

```text
T0: Light screen starts an async data fetch.
T1: User switches to Dark; a new Dark screen is built.
T2: Callback from T0 finishes and attempts to mutate an old Light widget
    or overwrite the Dark screen's display state.
```

To test this, define a policy for in-flight tasks:

1. **Cancel** stale tasks/callbacks when the screen or theme changes, if appropriate.
2. **Tag with generation/request ID** so async results apply only to the matching session.
3. **Update on the UI thread** as required by the framework.
4. **Close/dispose old widgets or resources** once no active operations use them.

Pseudocode example using generation:

```java
// Illustrates callback logic, not part of the complete demo file.
long requestedGeneration = controller.snapshot().generation();
loadDataAsync(result -> {
    ScreenSnapshot now = controller.snapshot();
    if (now.generation() != requestedGeneration) {
        return; // Discard results from an older screen generation.
    }
    // Proceed to update via the appropriate UI thread / dispatcher.
});
```

Checking generation before committing may still be insufficient if state changes **right after the check**. In a multithreaded UI system, check-and-update must execute within a **controlled coordination unit** (for example, dispatching onto the UI thread and re-checking before commit, or using an appropriate compare-and-set/transaction mechanism). The snippet only illustrates guarding against stale callbacks, not a complete synchronization solution.

### Distinguishing No Family Mixing from "Zero Old Products in Memory"

When `current` switches to Dark, an in-flight pass that already fetched the Light snapshot **may still be using that complete Light snapshot**. That does not violate the "never mix old products with the new family" invariant. Distinguish:

- **Coherent read:** a single read observes a self-consistent snapshot.
- **Current snapshot:** new reads observe the newly published snapshot.
- **Retirement/disposal:** old objects are freed only once no valid active usages remain or resources require closing.

Do not dispose of resources in an old snapshot prematurely while callbacks/renders are still using it. In real UIs, lifecycle management can build on the framework's lifecycle/disposal hooks.

## 9. Additional Tests You Can Write with a Test Framework

The program in section 5 uses `AssertionError` so it runs without external libraries. In a real project, tests can be structured with JUnit 5 (the snippet below is a **guiding template**, not part of the standalone demo file):

```java
// Pseudocode illustrating the idea with JUnit 5 and the defined types.
@Test
void switchToDarkReplacesWholeFamily() {
    ScreenController controller = new ScreenController(new LightUiFactory());

    controller.changeTo(new DarkUiFactory());
    ScreenSnapshot snapshot = controller.snapshot();

    assertEquals(Theme.DARK, snapshot.button().theme());
    assertEquals(Theme.DARK, snapshot.checkbox().theme());
    assertEquals(snapshot.generation(), snapshot.button().generation());
    assertEquals(snapshot.generation(), snapshot.checkbox().generation());
}

@Test
void invalidFactoryMustNotPublishPartialSnapshot() {
    ScreenController controller = new ScreenController(new LightUiFactory());
    ScreenSnapshot before = controller.snapshot();

    assertThrows(IllegalArgumentException.class,
            () -> controller.changeTo(new BrokenDarkFactory()));
    assertSame(before, controller.snapshot());
}
```

To use this in a real project, add JUnit 5 dependencies/imports and organize test classes and package visibility per convention. Using `assertSame` emphasizes that after an error, the controller retains **the exact same snapshot object**, not merely a recreated snapshot resembling the old set.

For asynchronous theme transitions, add integration tests with a controllable scheduler or fake callbacks to deterministically force the `T0/T1/T2` event ordering. Multithreaded stress tests can help uncover bugs yet **cannot mathematically prove** the absence of race conditions; combine sound concurrency design with deterministic ordering tests.

## 10. Common Mistakes When Testing Family Switching

| Flawed Practice | Why Is It Risky? | How to Improve |
| --- | --- | --- |
| Testing only a directly created Dark screen | Skips the transition path from Light and stale state. | Test before, during, and after the switch. |
| Checking only `instanceof Button` / `Checkbox` | Matching interfaces does not prove matching families. | Verify family/invariants at a semantic level. |
| Testing two fields by reading "current" twice | The test itself can stitch together two different snapshots. | Read one snapshot once, then verify the whole set. |
| Swapping one field first and another field later | Can expose a half-old, half-new state. | Assemble the full set, validate it, then swap the snapshot reference. |
| Keeping the new Button when switching fails | Displayed set becomes mixed and hard to recover. | Never commit if any product is invalid. |
| Keying cache only by product type | Returns products with the wrong theme/generation. | Define cache keys/lifecycles according to the contract. |
| Reusing stateful widgets across theme switches | Mixes families or leaks state across screens. | Separate state from views or transfer state explicitly. |
| Assuming `AtomicReference` solves the entire UI | Fails to manage callbacks, framework threads, or disposal. | Also test lifecycle and UI commit mechanisms. |
| Inspecting only screenshot colors | Can miss generation, callback, or behavioral bugs. | Combine contract, transition, and integration tests. |

## 11. Practice Questions and Hands-On Exercises

**Question 1.** `LightButton` and `DarkCheckbox` both implement their respective interfaces properly. Why is a screen using both still considered invalid?

**Answer hint:** Valid types do not satisfy the **same-family compatibility rule**. The screen requires a consistent product suite, yet the two members belong to different families.

**Question 2.** Why is testing `Light → Dark` not enough to cover `Light → Dark → Light`?

**Answer hint:** Returning to Light could mistakenly pick up a Light product from the initial generation (due to caching or stale references). Both **family** and **generation/lifecycle** must be verified per the application contract.

**Question 3.** In `ScreenController.changeTo()`, if `factory.createCheckbox()` throws an exception, is the current snapshot replaced?

**Answer hint:** No. `assemble()` creates and validates products before `current.set(candidate)`. The exception occurs before commit, leaving the current snapshot intact. The example does not handle freeing partially created resources; a real application must have a cleanup policy when preparing a new set fails.

**Question 4.** A render pass fetched a Light snapshot, and then another thread switched the current snapshot to Dark. Is the render pass using the complete Light snapshot "mixing families"?

**Answer hint:** No, provided that pass uses only the Light products inside the snapshot it fetched. It might display stale content depending on the UI mechanism, which is distinct from pairing a Light Button with a Dark Checkbox in the same processing pass.

**Question 5.** Is checking `generation` inside a callback enough to guarantee all asynchronous updates are safe?

**Answer hint:** Not yet. Checking and committing must occur under a proper coordination mechanism to prevent state changes right after the check; task cancellation, UI threads, and old resource disposal must also be managed.

**Hands-on Exercise A.** Add `NullDarkFactory` that creates `DarkButton` yet returns `null` for `Checkbox`. Verify `changeTo(...)` is rejected, the previous snapshot stays intact, and generation does not increment after the failed attempt.

**Hands-on Exercise B.** Add `StaleDarkFactory` returning a `DarkButton` with the right generation yet a `DarkCheckbox` carrying an old generation. Verify `ScreenSnapshot`'s constructor catches "Mixed-generation products."

**Hands-on Exercise C.** Replace the 100-iteration loop with a two-threaded test: one thread continuously switches themes, while another continuously reads **one snapshot per pass** and checks invariants. Then explain why this serves only as supporting verification rather than mathematical proof that all interleavings are bug-free.

## Conclusion

With **Abstract Factory**, testing must not only verify that each factory creates valid `Button` and `Checkbox` instances, but also prove that **variant-switching flows** never accidentally retain old products alongside products from the new family. A clear strategy is to build the **complete product set**, verify **same family and same generation**, and only then publish **an immutable snapshot** to the client. Tests for `Light → Dark → Light`, faulty factories, rollbacks, repeated transitions, and stale callbacks control risks that isolated initialization tests cannot see. In real UIs, snapshot mechanisms must work alongside UI thread, state, lifecycle, and integration testing policies; ensuring a consistent object graph is the foundation, not a promise that all asynchronous interactions are automatically safe.
