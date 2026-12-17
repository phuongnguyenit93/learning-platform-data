# Avoiding Premature Abstraction or Over-Refactoring

In Test-Driven Development (TDD), after a test turns green, the Refactor step helps improve structure while preserving observable behavior. However, refactoring does not mean creating more interfaces, internal frameworks, intermediate layers, or extension mechanisms for every possibility that might appear in the future. A design with too many abstraction layers relative to current needs also makes software hard to understand, hard to change, and hard to test.

**Premature abstraction** happens when the team creates a generalized concept before having enough evidence that multiple cases genuinely share the same rule or need the same extension point. **Over-refactoring** happens when structural changes go beyond the necessary goal, such as moving many classes around, adding architectural layers, or generalizing a piece of code merely to prepare for unconfirmed requirements.

A good design is not the design with the most abstractions. It is a design that accurately represents domain concepts, lowers the cost of current changes, and still allows evolution when real needs arise. In TDD, let tests and real changes supply evidence for an abstraction, then introduce it step by step in small refactorings.

## 1. What Problems Does Premature Abstraction Cause?

An abstraction layer is helpful when it unifies a stable concept or hides a volatile detail. However, every abstraction also carries a cost: readers must learn additional names, contracts, call flows, and how classes compose together.

Common costs:

- **Extra indirection:** Understanding a simple behavior requires tracing through an interface, factory, strategy, registry, and multiple implementations.
- **Wrong concept formation:** Two pieces of code that look syntactically similar yet carry different business meanings get forced into the same abstraction.
- **Hard-to-use APIs:** The abstraction accumulates many parameters, boolean flags, or optional configurations to support non-existent cases.
- **Higher cost of change:** A small change requires editing multiple classes, registering implementations, or updating configuration.
- **Harder to test:** Tests must set up an internal framework, mock multiple layers, or understand the execution order of a generic pipeline.
- **Locking in a flawed design:** When real requirements arrive, the initial abstraction does not fit and has to be torn down or patched with many exceptions.
- **Obscuring domain rules:** Generic names like `Processor`, `Manager`, `Handler`, or `Engine` fail to communicate which business policy is actually being executed.

A wrong abstraction can cost more than a bit of duplicated code. If two pieces of code look alike only by coincidence, keeping them separate can allow each to evolve along its own rule.

## 2. Distinguishing Acceptable Duplication from Dangerous Duplication

Not every pair of similar code snippets needs to be merged. Before extracting, ask why they look alike and whether they will change together.

| Type of Duplication | Characteristics | Usually Appropriate Handling |
|---|---|---|
| Syntactic duplication | Same few lines of code solving different rules | Can keep separate; share only the genuinely identical algorithmic part |
| Rule duplication | Same business policy implemented in multiple places | Establish a single source of truth to prevent behavioral drift |
| Fixture/boilerplate duplication | Many tests or components repeat default data setup | Can create a small factory/helper if naming and responsibility are clear |
| Duplication under unclear requirements | Two cases currently look alike, unclear if future changes align | Keep concrete until more evidence arrives |
| Buggy copy-paste duplication | A bug fix must be repeated in many places and is easy to miss | Extract the confirmed shared concept or rule |

A helpful question is: "If this rule changes, will these pieces of code need to change together for the exact same reason?" If yes, an abstraction may help. If they change for different reasons, merging them can create unnecessary coupling.

## 3. Do Not Generalize Just Because the First Two Cases Look Similar

Suppose the application has two discount policies:

- Members receive a 5% discount when an order reaches the minimum threshold.
- Valid promo codes give a 5% discount regardless of membership tier.

Both snippets may contain the same percentage multiplication, yet their application conditions differ:

```java
final class DiscountPolicy {
    long memberDiscount(long subtotal, boolean member) {
        if (!member || subtotal < 300_000) {
            return 0;
        }
        return subtotal * 5 / 100;
    }

    long couponDiscount(long subtotal, boolean couponValid) {
        if (!couponValid) {
            return 0;
        }
        return subtotal * 5 / 100;
    }
}
```

A premature design might introduce a generic engine supporting many condition types:

```java
import java.util.List;

interface DiscountRule<C> {
    boolean applies(C context);
    long calculate(C context);
}

final class DiscountEngine<C> {
    private final List<DiscountRule<C>> rules;

    DiscountEngine(List<DiscountRule<C>> rules) {
        this.rules = List.copyOf(rules);
    }

    long calculate(C context) {
        return rules.stream()
                .filter(rule -> rule.applies(context))
                .mapToLong(rule -> rule.calculate(context))
                .sum();
    }
}
```

This engine can be helpful if the product truly has a list of discount rules that are configured, combined, prioritized, and changed independently. However, with two fixed policies, it forces the team to create a context, implementations, registration lists, and combination rules that requirements do not yet ask for. Shared syntax does not prove two policies share a lifecycle or composition rule.

Early on, two concrete methods can be easier to read. Later, if multiple policies share the same percentage math, only the mathematical part can be extracted without building an engine:

```java
private static long percentageOf(long amount, int percentage) {
    return amount * percentage / 100;
}
```

That way, business conditions remain in their respective methods; the common math is shared because it genuinely carries the same meaning. If a requirement for dynamic rule management appears later, a new abstraction can be designed based on that real requirement.

## 4. Use the Rule of Three as a Signal, Not a Rigid Law

A common heuristic is the **Rule of Three**: write a behavior the first time, note a similar case the second time, and consider extracting an abstraction on the third occurrence. The idea is to wait for enough examples to spot the true commonality instead of guessing from a single case.

The Rule of Three is not a mandate to copy-paste three times. Some domain concepts are clear from the start and should be modeled with a well-named abstraction. Conversely, three similar-looking snippets can still belong to three different policies and should not be merged.

Use repetition counts as a prompt to ask questions:

- Do these cases share the same meaning or merely the same shape?
- Do they share the same reason to change?
- Which parameters represent real differences that can be clearly expressed via domain types?
- Does the abstraction make calling code easier to understand?
- Can tests for the abstraction be written without heavy setup?

## 5. Signs That an Abstraction May Be Timely

An abstraction is usually worth considering when there is concrete evidence such as:

- The same business rule is copied and must be edited in multiple places whenever requirements change.
- Multiple interchangeable implementations follow a stable contract, such as payment adapters for different providers.
- An infrastructure detail needs isolation from business logic, such as a persistence port or notification port.
- Multiple consumers need the same domain concept and an abstraction unifies usage.
- Tests struggle to check a behavior because external dependencies lack a clear boundary.
- A long block of code performs multiple responsibilities that can be named as independent concepts.

When an abstraction emerges, its name should express a domain role or policy. `ShippingEligibilityPolicy` states what decision is made; `PaymentPort` states what capability the application needs. Generic names like `BaseProcessor` or `CommonManager` rarely help readers understand the intent.

## 6. Signs of Over-Abstraction

| Sign | Why It Warrants Review | Question to Adjust |
|---|---|---|
| An interface has only one implementation and no meaningful substitution boundary | May just add a pass-through layer | Does the interface represent a consumer-needed contract or merely mirror the concrete class? |
| Many boolean or enum parameters just to select behavior | The API is bundling distinct concepts together | Should this be split into clearly named methods or domain types? |
| A factory/registry registers only one fixed class | Dynamic configuration may not be needed yet | Can the implementation be instantiated directly at the composition root? |
| A base class has many empty hooks or optional overrides | The parent concept may be unstable | Do subclasses truly share a contract and lifecycle? |
| A generic framework has many unused extension points | Paying the cost for hypothetical capabilities | Does any current requirement need that extension point? |
| A simple operation passes through many adapter/manager/facade layers | Indirection obscures the flow | Is there a layer adding no useful translation or policy? |
| Tests need many mocks just to call a small function | The abstraction may impede testability | Can dependencies be reduced or logic kept purer? |
| Every small change requires editing multiple config files | The abstraction increases cost of change | Does configuration genuinely need to be dynamic or can it be fixed at startup? |

An interface with one implementation is not automatically wrong. It can still be an important architectural port or domain-protecting boundary. Conversely, having multiple implementations does not prove a good abstraction if they do not uphold a single meaningful contract.

## 7. Distinguishing Refactoring from Overly Broad Redesign

Refactoring changes internal structure without changing observable behavior. Good refactoring usually has a small scope, a specific reason, and test protection. Redesign can be necessary, yet it typically alters boundaries, models, or behavior and should be managed as a separately scoped change.

| Targeted Refactoring | Over-Refactoring |
|---|---|
| Rename variables to clearly express intent | Bulk-rename and move packages unrelated to the goal |
| Split a long function into focused functions | Create multiple service/manager layers just so each class has a few lines |
| Extract a repeatedly used rule | Build a generic framework for a single current case |
| Replace complex conditionals with clear domain types | Build a DSL or rule engine when requirements do not yet need dynamic config |
| Put external dependencies behind a meaningful port | Create an interface for every class with no need to substitute or isolate |
| Keep tests green after each small step | Make sweeping edits and only run tests at the end |

If a change combines multiple goals—such as changing architecture, altering behavior, moving packages, and swapping technologies simultaneously—pinpointing why tests fail becomes much harder. Break work into independently reviewable and verifiable steps.

## 8. TDD Helps Defer Abstraction Safely

TDD allows starting with a concrete behavior. You do not need to know the final generalized design for all cases upfront. You can follow this process:

1. **Red:** Write a test for a concrete requirement, and observe it fail.
2. **Green:** Implement the simplest solution that satisfies the test.
3. **Local refactor:** Improve names, conditional structure, and responsibilities without adding unneeded capabilities.
4. **Add new cases:** When the next requirement arrives, write a new test and let it reveal what is genuinely similar or different.
5. **Find abstractions once evidence exists:** When multiple cases repeat the same concept and must change together, extract the shared part.
6. **Re-run relevant tests and the appropriate suite:** Confirm the abstraction preserves both old and new behaviors.

This sequence lets design grow alongside understanding of the requirements. It does not mean waiting until code is heavily duplicated before refactoring. If a domain concept is already clear or an infrastructure boundary is needed from the start, creating the abstraction early with a concrete reason is fine.

## 9. TDD Example: From Two Concrete Policies to Shared Parts

Suppose initially there is only a member discount policy. Write a test for the threshold and implement it directly:

```java
final class MemberDiscountPolicy {
    long discountFor(long subtotal) {
        if (subtotal < 300_000) {
            return 0;
        }
        return subtotal * 5 / 100;
    }
}
```

When a requirement adds promo codes, write a separate test for the new rule. Do not assume promo codes share conditions, expiration dates, or stacking behavior with member perks:

```java
final class CouponDiscountPolicy {
    long discountFor(long subtotal, boolean validCoupon) {
        if (!validCoupon) {
            return 0;
        }
        return subtotal * 5 / 100;
    }
}
```

At this stage, the two classes are short and express two distinct rules. If percentage math shares rounding rules and begins appearing in multiple places, a pure `percentageOf` function can be extracted. If the policies continue diverging on caps, stacking order, expiration dates, or customer tiers, keep the policies separate.

When a subsequent requirement states that administrators can configure and order multiple discount rules, that provides new evidence for a collection of `DiscountRule` instances or a pipeline. Design the abstraction then based on the required behavior: order of application, combination mode, exclusion conditions, and result explanation. There is no need to build these extension points before the requirement appears.

## 10. Do Not Create Interfaces Just to Mock Every Dependency

A common cause of unnecessary abstractions is the belief that every class needs an interface to be easily mocked. An interface is useful when it represents a contract or boundary that consumers need. However, for a pure, stable class with no external dependencies, the real class can be used directly in unit tests.

Consider:

- Does the class depend on external systems, I/O, or hard-to-control state?
- Are there genuinely multiple implementations that need to substitute for one another?
- Does the consumer need a stable contract or simply to invoke a concrete class?
- Can the logic be tested via inputs and outputs without mocking that class?
- Is the interface named after a domain role or architectural boundary?

For instance, `PaymentPort` can be a reasonable abstraction because the application must talk to a payment gateway and tests need to swap out the provider. A `PriceCalculator` interface wrapping a simple multiplication with a single implementation may add no value.

## 11. Weigh Costs Before Adding an Abstraction

Before creating a new abstraction, compare two kinds of cost:

**Cost of keeping things concrete:** duplicated code, multi-place edits, risk of rule drift, difficulty testing, or difficulty substituting dependencies.

**Cost of abstraction:** extra concepts, indirection, configuration, generic APIs, testing the generic mechanism, and the risk of the wrong model.

A quick decision table:

| Question | If the Answer Is "Yes" | If the Answer Is "No" |
|---|---|---|
| Do these snippets represent the same business concept? | Can group under that concept | Keep separate or find a narrower shared piece |
| Must they usually change together? | Abstraction can cut maintenance cost | Avoid coupling merely due to similar syntax |
| Are multiple implementations needed behind the contract? | A port/interface can be useful | No need for a generic registry/factory yet |
| Is there a current requirement needing dynamic extension? | Design the extension point for that requirement | Avoid guessing future possibilities |
| Does the abstraction make call sites simpler and clearer? | Proceed with consideration | Stay concrete if the abstraction harms readability |
| Can tests for the abstraction be written with minimal setup and clear assertions? | Evidence of a testable design | Re-examine responsibilities and complexity |

No mechanical scoring is needed. This table helps the team articulate its reasoning before adding a new layer.

## 12. Refactor Incrementally and Keep Reversibility

Once you decide an abstraction adds value, introduce it in small steps:

1. Run existing tests and confirm a green baseline.
2. Extract a small piece with a name reflecting its true meaning.
3. Re-run relevant tests to confirm behavior has not changed.
4. Migrate one consumer at a time.
5. If there are multiple implementations, write contract tests for the shared contract.
6. Remove old code only once all consumers have migrated and tests protect behavior.
7. Review whether the new abstraction introduces fewer concepts, or at least lowers change cost compared to before.

If the new abstraction sprouts many exceptions or optional parameters, stop and re-examine the model. Two small abstractions—or keeping part of the code concrete—may be better than one generalized abstraction.

## 13. Anti-Patterns to Avoid

| Anti-Pattern | Consequence | Fix |
|---|---|---|
| Ignoring YAGNI: adding capabilities "we might need later" | Maintaining code serving no requirement | Implement only capabilities with confirmed demand |
| Creating a generic framework for two simple cases | Many classes, config, and indirection | Keep logic concrete; wait for more evidence before generalizing |
| Merging two snippets just because they share a few lines | Distinct rules become coupled | Share narrow algorithms, keep policies separate |
| Creating an interface for every class | More files without meaningful boundaries | Create interfaces at boundaries or when substitution contracts exist |
| Base class with many optional hooks | Hard to follow lifecycle and subclass behavior | Prefer composition or concrete types with clear responsibilities |
| Broad refactoring in the same bug-fix commit | Hard to tell which change caused a failure | Split refactoring and behavior changes into separate steps where possible |
| Rewriting tests to fit a new abstraction without checking behavior | Tests may verify the new structure rather than requirements | Keep assertions anchored to observable behavior |
| Optimizing performance before measuring | Added complexity without real gain | Measure bottlenecks and set targets before optimizing |

## 14. Abstraction and Refactoring Review Checklist

Before merging a large refactoring or new abstraction, ask:

1. What is the specific current problem: rule duplication, coupling, hard-to-test code, or hard-to-swap dependencies?
2. Is the abstraction named after a clear domain concept or contract?
3. Do the grouped cases share the same reason to change?
4. Is there a current requirement proving the need for an extension point or dynamic configuration?
5. Do the new classes and indirection make call sites easier to understand?
6. Could a small amount of duplication be retained to avoid coupling two different policies?
7. Do existing tests protect behavior before and after refactoring?
8. Can the change be made in small steps, each able to run tests?
9. Does the abstraction have parameters, booleans, or optional branches showing it serves too many cases?
10. If future requirements differ from predictions, how hard is it to remove or replace this abstraction?

## 15. Connecting with Red–Green–Refactor

TDD does not require predicting the final architecture from the very first test. Tests describe concrete behavior; minimal implementation gets that behavior working; refactoring makes structure easier to understand based on what was learned.

- **Red:** write a test for the current requirement; do not add hypothetical cases merely to justify a generic framework.
- **Green:** implement the simplest solution satisfying the test and keep business rules visible.
- **Refactor:** remove emergent complexity, improve naming, extract concepts backed by evidence, and keep tests green after each step.
- **Repeat:** when a new requirement appears, add tests to reveal commonalities and differences; only then decide whether an abstraction should be expanded or changed.

Abstracting at the right time eliminates meaningful duplication and establishes stable boundaries. Premature abstraction or over-refactoring increases the number of concepts the team must understand and maintain. Start concrete, learn from real changes, and let tests protect each small refactoring step.
