# Detecting Subclasses Coupled to Parent Class Implementation Details and Execution Order

A subclass might access no **private** fields of its parent class and still depend deeply on how the parent operates. For instance, a subclass overrides a **protected** method and assumes that before that method runs, the parent **has already assigned a temporary field**; after the method returns, the parent **will run another step and clear the field**. Simply reordering those two steps in the parent "to make the code easier to read" can cause the subclass to return wrong results even while all TypeScript/Java signatures stay valid.

This is a major form of **Inappropriate Inheritance** and the **Fragile Base Class Problem**: the subclass relies not merely on the parent's **contract**, but on **implementation details, intermediate state, or unguaranteed call ordering**.

This lesson belongs to the **Inappropriate Inheritance** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. We will learn to detect risks using context, call diagrams, tests, and maintenance metrics; distinguish valid inheritance from excessive coupling; and pick appropriate refactoring techniques without mechanical edits. This coupling also connects to **Long Method, Large Class, Duplicate Code, Feature Envy**, and **Shotgun Surgery** when behavior and state are spread across inheritance layers.

## 1. How Does Depending on a Parent Class Differ From Depending on Internal Details?

Inheritance lets a subclass use or alter parent behavior. When reviewing it, distinguish:

| Dependency Type | Example | How to Evaluate |
| --- | --- | --- |
| **Public contract** | Subclass is a **ShippingQuote**; any caller can call **quote(distanceKm)** | Reasonable if the subclass preserves all guarantees for callers |
| **Protected extension contract** | Parent promises to call **calculateSurcharge(context)** exactly once after validation | Can be reasonable if the extension point and constraints are designed, documented, and tested |
| **Implementation detail** | Subclass reads **currentBaseFeeVnd**, a field assigned only inside one section of **quote()** | Suspicious without a defined lifecycle and ordering contract |
| **Hidden ordering assumption** | Override assumes **prepare()** always runs before **render()**, or **super.save()** always runs after validation | Fragile whenever the parent changes control flow |
| **Accidental compatibility** | Subclass works only because the parent currently calls a getter twice | Insufficient to treat as a stable contract |
| **Documented framework dependency** | Framework promises hooks **beforeEach → execute → afterEach** | Can be suitable; check versions, errors, and teardown |

**Protected does not mean "safe to rely on everything."** The keyword grants subclasses access to certain members, without guaranteeing a field always holds a value, how many times a method is called, or whether it may run in a constructor. Those guarantees must come from an **intentional contract**.

Conversely, not all protected methods are smells. A well-designed **Template Method** with published hook ordering and compatibility tests can be a clean extension mechanism. The smell appears when **a subclass must know more than the contract states**, especially intermediate state and statement ordering inside the parent.

## 2. Why Can a Harmless Edit in the Parent Break the Subclass?

Imagine the parent class processes an order in this sequence:

~~~text
Base.process(input)
    |
    v
validate(input)
    |
    v
prepareInternalState()
    |
    v
this.beforeCommit()   <-- dynamic dispatch to subclass override
    |
    v
commit()
    |
    v
resetInternalState()
~~~

The subclass overrides **beforeCommit()** and reads a field set by **prepareInternalState()**. During a refactor, the parent moves **prepareInternalState()** after the hook because they appear "two independent steps" on the surface. The subclass now sees an uninitialized field or a stale value from a previous run. The compiler cannot deduce a contract bug when methods do not encode preconditions in signatures.

Three kinds of coupling occur together:

1. **Structural coupling:** the subclass knows specific fields or helpers of the parent.
2. **Temporal coupling:** the subclass must rely on the **order** of initialization, hook calls, cleanup, and intermediate states.
3. **Behavioral coupling:** the subclass depends on how the parent throws errors, calls **super**, emits events, or writes state, rather than only promised inputs and outputs.

A **Large Class** parent with many hooks, flags, and mutable fields easily breeds such assumptions. Editing a **Long Method** in the parent can shift side-effect ordering. When multiple subclasses must be edited along with it, **Shotgun Surgery** also appears.

## 3. Practical Signs When Reading a Hierarchy

| Sign | Hypothesis | Evidence to Look For |
| --- | --- | --- |
| Override reads **protected currentX**, **tempY** | Subclass depends on temporary parent data | Where fields are set/reset, which calls guarantee validity |
| Override must call **super.method()** at a "mandatory" spot | Before/after ordering may be an implicit contract | Order of validation, transactions, events, callbacks |
| Parent calls **this.hook()** in constructor | Subclass fields may still be uninitialized | Runtime initialization order and subclass instantiation tests |
| Subclass overrides unrelated methods to throw **UNSUPPORTED** | Possible **Refused Bequest**, substitutability violation | Public behavior base promises callers |
| Subclass overrides many methods just to disable parent logic | **is-a** relationship may be inappropriate | Real business requirements and capability composition |
| Editing base forces editing many subclasses | Coupling to parent implementation | Commit history and where subclasses depend on hooks/fields |
| Subclass uses casts/reflection to read private parent fields | Dependency bypasses type contract | Runtime behavior, frameworks/proxies, and why access was needed |
| Resulting logic sits half in base and half in override | Hard to read rules by opening one file | Call graph, hook order, per-subclass tests |
| Two subclasses duplicate logic tied to protected fields | Possible **Duplicate Code** and wrong abstraction | Do they share a policy or only temporary similarity? |

**Do not judge by inheritance depth alone.** Two classes can be deeply coupled; a multi-level framework tree managed tightly can have clear contracts. Inspect how extension points are actually used.

### A Signal Worth Investigating Immediately

~~~ts
protected currentOrder: Order | null = null;
protected phase = "IDLE";
protected initialized = false;
~~~

If subclasses read these three fields to decide what to run, they depend on **an internal state protocol**. Ask whether that protocol is a **promised extension point** or an internal detail the base author never defined as a contract.

## 4. Tracing "Who Calls Whom" to Find Ordering Dependencies

With inheritance, reading only the subclass is not enough. A seemingly simple override:

~~~ts
protected override adjustQuote(): void {
  this.currentFeeVnd += 2_000;
}
~~~

is correct only when you know:

- When is **currentFeeVnd** initialized?
- When the override is called, does the field hold the **base fee**, **tax-included fee**, or **discounted fee**?
- Is the overridden method called **once or multiple times** per operation?
- Is a **super.adjustQuote()** call mandatory?
- If the override throws, does the base reset the field, roll back, or retry?
- Can the same instance be called **concurrently or re-entrantly**?
- Does external code override the hook and rely on the current order?

A read–write and call-order table helps answer these:

| Phase | Whose Code? | Required State | Observable Change |
| --- | --- | --- | --- |
| Validation | Base | Draft not needed yet | May throw; nothing updated yet |
| Prepare | Base | Computes base fee and service code | Protected field changes from null to object |
| Adjustment hook | Child or base | Draft must already exist | May modify fee, label |
| Snapshot | Base | Adjusted draft | Returns new object to caller |
| Cleanup | Base | Draft may still exist | Sets field to null in finally |

If the subclass is correct only while this table **stays identical**, that ordering has become **a real dependency**. Decide whether to publish it as a hook contract, or reduce coupling by passing needed data via explicit parameters.

## 5. Main Example: Subclass Reads Parent's Draft

This TypeScript example models a basic shipping quote and an express service quote. Initially, the parent uses a temporary **draft** field to exchange data with an overridden method. The express subclass directly reads and mutates that field.

### 5.1. Assumed Output Contract

To establish a baseline for comparison, constrain the problem:

1. Two public classes exist: **ShippingQuote** and **ExpressShippingQuote extends ShippingQuote**.
2. Both constructors take no arguments; callers invoke synchronous **quote(distanceKm): QuoteResult**.
3. **distanceKm** must be a safe integer from **0 to 1,000**. Otherwise, throw **RangeError("INVALID_DISTANCE")** before any state change.
4. Base fee: **20,000 + 1,001 × distanceKm** VND. **ShippingQuote** returns **service: "STANDARD"** and the base fee.
5. **ExpressShippingQuote** adds **Math.ceil(10% of base fee)** and returns **service: "EXPRESS"**.
6. Each successful call returns a **fresh object** with exactly two properties **service** and **feeVnd**; never return a reference to private/protected state mutable on later calls.
7. Two **sequential** calls on the same instance must be independent. If one call is invalid, the next valid call remains correct.
8. No I/O, callbacks, caches, business logging, auditing, or transactions; purely in-memory calculation.
9. Within the example's scope, **only these two module-owned classes exist**, no external subclasses are supported, and protected hooks are **not a public extension contract**.

These fees and limits are **illustrative data only**. Rule 9 is a **crucial condition** when changing protected hooks. For libraries open to customer plugins/subclasses, do not assume this holds: see the dedicated compatibility plan in Section 9.

### 5.2. Result Types

~~~ts
export type ServiceCode = "STANDARD" | "EXPRESS";

export type QuoteResult = Readonly<{
  service: ServiceCode;
  feeVnd: number;
}>;

type MutableDraft = {
  service: ServiceCode;
  feeVnd: number;
};
~~~

**Readonly** expresses intent at the TypeScript level; in this example, a fresh result is created each time. Do not assume **Readonly** freezes objects at runtime.

### 5.3. Before: Base Calls Hook After Setting Protected Draft

Both classes below use the types above; place them in the same module for easy comparison:

~~~ts
export class ShippingQuote {
  protected draft: MutableDraft | null = null;

  quote(distanceKm: number): QuoteResult {
    if (
      !Number.isSafeInteger(distanceKm) ||
      distanceKm < 0 ||
      distanceKm > 1_000
    ) {
      throw new RangeError("INVALID_DISTANCE");
    }

    this.draft = {
      service: "STANDARD",
      feeVnd: 20_000 + 1_001 * distanceKm,
    };

    try {
      this.adjustQuote(); // May dispatch to override.
      return { ...this.requireDraft() };
    } finally {
      this.draft = null;
    }
  }

  protected adjustQuote(): void {
    // STANDARD has no surcharge.
  }

  protected requireDraft(): MutableDraft {
    if (this.draft === null) {
      throw new Error("DRAFT_NOT_INITIALIZED");
    }
    return this.draft;
  }
}

export class ExpressShippingQuote extends ShippingQuote {
  protected override adjustQuote(): void {
    const draft = this.requireDraft();
    const surchargeVnd = Math.ceil(draft.feeVnd * 0.1);

    draft.feeVnd += surchargeVnd;
    draft.service = "EXPRESS";
  }
}
~~~

**Why is this a suspicious dependency?**

The subclass does not receive **baseFeeVnd** or an object containing the data to adjust. It calls **requireDraft()** and relies on **ShippingQuote.quote() having set `draft` before calling `adjustQuote()`**. Simultaneously, it assumes `draft` holds the **fee unmodified by any other hook**, and that the hook runs exactly once.

For example, if a maintainer moves **this.adjustQuote()** before creating **draft**, the subclass hits **DRAFT_NOT_INITIALIZED**. If the parent adds rounding, discounts, or writes another fee into **draft** before the hook, Express ends up adding 10% on a different base. Those edits do not touch the override's signature, so the compiler stays silent.

**Ordering is also hidden inside `finally`:** cleanup runs whether the method succeeds or throws. That is intentional behavior in the prior version. When reorganizing, never drop cleanup for real resources/locks/audits if production code has them; this example only resets a temporary field.

### 5.4. Timeline Diagram of the Before Version

~~~text
new ExpressShippingQuote().quote(1)
        |
        v
validate distanceKm = 1
        |
        v
draft = { service: STANDARD, feeVnd: 21001 }
        |
        v
this.adjustQuote() ------> ExpressShippingQuote.adjustQuote()
                               |
                               v
                         this.requireDraft()
                               |
                               v
                         fee += ceil(21001 * 0.1)
                         service = EXPRESS
        |                      |
        <----------------------+
        |
        v
return { service: EXPRESS, feeVnd: 23102 }
        |
        v
finally: draft = null
~~~

The subclass "knows" something absent from **adjustQuote(): void**: when the hook executes, `draft` must be valid and represent **the base fee before surcharges**. That is the main diagnostic target of this lesson.

### 5.5. How Can a Small Parent Edit Break Things?

Suppose an author thinks "calling the hook first and updating draft afterward is easier to extend":

~~~ts
// Counterexample: DO NOT do this while a subclass depends on initialized draft.
this.adjustQuote();
this.draft = {
  service: "STANDARD",
  feeVnd: 20_000 + 1_001 * distanceKm,
};
~~~

The subclass will call **requireDraft()** while `draft` is **null**, triggering **DRAFT_NOT_INITIALIZED**. This condensed snippet also omits the full method's cleanup details; it illustrates why **reordering without checking subclasses is dangerous**, not a valid alternative implementation.

**Lesson:** parent class code is consumed not only by public callers; **virtual calls to overrides** are also interaction points that must be checked.

## 6. After Refactoring: Pass Data to the Hook Explicitly

For the **closed hierarchy** in Section 5.1's contract, we can replace the per-execution field with an **explicit input value** to the hook. Then the subclass does not need to know where the base stores temporary state or which property it assigned.

### 6.1. After Version, Preserving the Public Contract

~~~ts
export type ServiceCode = "STANDARD" | "EXPRESS";

export type QuoteResult = Readonly<{
  service: ServiceCode;
  feeVnd: number;
}>;

export class ShippingQuote {
  quote(distanceKm: number): QuoteResult {
    if (
      !Number.isSafeInteger(distanceKm) ||
      distanceKm < 0 ||
      distanceKm > 1_000
    ) {
      throw new RangeError("INVALID_DISTANCE");
    }

    const baseQuote: QuoteResult = {
      service: "STANDARD",
      feeVnd: 20_000 + 1_001 * distanceKm,
    };

    return this.transformQuote(baseQuote);
  }

  /**
   * Internal extension point: receives value after validation and base fee calculation.
   * Does not require reading temporary instance state.
   */
  protected transformQuote(baseQuote: QuoteResult): QuoteResult {
    return baseQuote;
  }
}

export class ExpressShippingQuote extends ShippingQuote {
  protected override transformQuote(baseQuote: QuoteResult): QuoteResult {
    const surchargeVnd = Math.ceil(baseQuote.feeVnd * 0.1);

    return {
      service: "EXPRESS",
      feeVnd: baseQuote.feeVnd + surchargeVnd,
    };
  }
}
~~~

**What changed internally:**

- No more **draft** living on the instance, **requireDraft()**, or cleanup solely to reset temporary state.
- The hook has signature **transformQuote(baseQuote)**, clarifying **input data and required return value**.
- Express does not care whether the parent initialized a field before or after the hook, and never mutates a parent-owned object directly.
- Every invocation uses its own local variables. This removes a class of re-entrancy risks caused by an instance-shared **draft**.

**What is preserved at the public API within assumptions:** callers still instantiate **ShippingQuote** or **ExpressShippingQuote**, call **quote(distanceKm)**, and receive the same data object, same service code, fees, input rules, and **RangeError("INVALID_DISTANCE")**. For 1 km, EXPRESS price remains **23,102 VND**.

**What cannot be claimed:** this is **not** a fully compatible refactor if external subclasses override **adjustQuote()** or depend on **draft/requireDraft()**. The protected hook was renamed and re-contracted. In an open library, that is an **extension API change**, addressed in Section 9.

### 6.2. Passing Parameters Does Not Automatically Protect All Invariants

**QuoteResult** is **Readonly** at type-check time, yet JavaScript callers or cast code can mutate runtime objects unless frozen. In hierarchies with untrusted extensions, explicitly contract write permissions on context, returned data, validation, and error handling. This example assumes two controlled internal implementations.

Similarly, passing data explicitly does not guarantee **absence of I/O or global state** across all subclasses. We can only conclude one form of coupling to `protected draft` was reduced, not that all inheritance risks vanished.

## 7. Contract Tests to Prevent Breaking Public Behavior

The Vitest tests below verify the **quote** API for both versions in Sections 5 and 6. Run them against **one version at a time**, not compiling two identically named class sets simultaneously.

~~~ts
import { describe, expect, it } from "vitest";
import { ShippingQuote, ExpressShippingQuote } from "./shipping-quote";

describe("shipping quote public contract", () => {
  it("preserves STANDARD fees at 0 and 1 km", () => {
    const quote = new ShippingQuote();

    expect(quote.quote(0)).toStrictEqual({
      service: "STANDARD",
      feeVnd: 20_000,
    });
    expect(quote.quote(1)).toStrictEqual({
      service: "STANDARD",
      feeVnd: 21_001,
    });
  });

  it("preserves EXPRESS surcharge and rounding", () => {
    const quote = new ExpressShippingQuote();

    expect(quote.quote(0)).toStrictEqual({
      service: "EXPRESS",
      feeVnd: 22_000,
    });
    expect(quote.quote(1)).toStrictEqual({
      service: "EXPRESS",
      feeVnd: 23_102,
    });
    expect(quote.quote(10)).toStrictEqual({
      service: "EXPRESS",
      feeVnd: 33_011,
    });
  });

  it("preserves 1,000 km upper boundary", () => {
    const standard = new ShippingQuote();
    const express = new ExpressShippingQuote();

    expect(standard.quote(1_000).feeVnd).toBe(1_021_000);
    expect(express.quote(1_000).feeVnd).toBe(1_123_100);
  });

  it("preserves error type and rejects invalid distances", () => {
    const quote = new ExpressShippingQuote();

    for (const distance of [-1, 1.5, 1_001, Number.NaN]) {
      expect(() => quote.quote(distance))
        .toThrow(new RangeError("INVALID_DISTANCE"));
    }
    expect(quote.quote(0).feeVnd).toBe(22_000);
  });

  it("sequential calls do not reuse prior call data", () => {
    const quote = new ExpressShippingQuote();
    const first = quote.quote(1);
    const second = quote.quote(10);

    expect(first.feeVnd).toBe(23_102);
    expect(second.feeVnd).toBe(33_011);
    expect(quote.quote(1)).toStrictEqual(first);
  });

  it("each call returns a new object without exposing draft", () => {
    const quote = new ExpressShippingQuote();
    const first = quote.quote(1);
    const second = quote.quote(1);

    expect(first).not.toBe(second);
    expect(Object.keys(first)).toEqual(["service", "feeVnd"]);

    const callerCopy = first as {
      service: "STANDARD" | "EXPRESS";
      feeVnd: number;
    };
    callerCopy.feeVnd = 1;

    expect(quote.quote(1).feeVnd).toBe(23_102);
  });

  it("preserves public JSON shape of results", () => {
    const quote = new ExpressShippingQuote();

    expect(JSON.stringify(quote.quote(1)))
      .toBe('{"service":"EXPRESS","feeVnd":23102}');
  });
});
~~~

**Why not test only the happy path?** When changing hooks, bugs often hide in **initialization timing, ordering, cleanup, instance reuse, and rounding**. Testing 0, 1, 10, and 1,000 km alongside validation catches subtle regressions a single mid-range test misses.

**Limits of these tests:** they guard the public API of **two internal classes** and do not prove library protected hooks remain compatible with external subclasses. They also do not test multi-process race conditions or side effects because the assumed contract excludes them. These test snippets are design illustrations, **not executed during lesson authoring**.

## 8. Evaluating Execution Order as Part of the Contract

Not all ordering is a freely changeable detail. For a genuinely published **Template Method**, steps can be part of the extension contract:

~~~text
DocumentProcessor.run()
      |
      v
  validateInput()    [always first]
      |
      v
  beforeProcess()    [plugin hook]
      |
      v
  processCore()      [core behavior]
      |
      v
  afterProcess()     [plugin hook]
      |
      v
  cleanup()          [including error path]
~~~

If plugins are told to record audits **after `processCore` succeeds**, moving `afterProcess` earlier changes the contract. The solution is not hiding the order, but:

1. **Name hooks clearly** along with their meaning.
2. **Document preconditions/postconditions** before plugins run.
3. **Publish call counts, ordering, error paths, and cleanup** when external consumers exist.
4. **Pass required data** to hooks instead of forcing plugins to read temporary fields.
5. **Test compatibility at the extension boundary** via representative subclasses.

In a framework, lifecycle callbacks with an official sequence form a **protocol**. Subclasses using hooks per that protocol are not a smell. The smell is when a subclass must know things **never promised** beneath the protocol.

### A Key Diagnostic Question

> If the parent class changes state storage from a field to a local variable while preserving all published outputs and hook calls, does the subclass still work?

If the answer is **no** because the subclass reads a protected field that "happened to exist," that is strong evidence of inappropriate coupling.

## 9. Protected Members Can Be an Extension API: Do Not Delete Them Mechanically

In TypeScript, **protected** allows subclass access even when ordinary callers cannot access members directly. In libraries released for customers to subclass, protected methods and fields can be a **real extension contract**, even if absent from the main business API.

External consumer example:

~~~ts
// Plugin code outside the ShippingQuote module.
class PartnerShippingQuote extends ShippingQuote {
  protected override adjustQuote(): void {
    const draft = this.requireDraft();
    draft.feeVnd += 7_000;
  }
}
~~~

This is **code for the before version**. It does not compile compatibly with Section 6's after version because **adjustQuote()** and **requireDraft()** were replaced. If plugins are supported, this must be treated as an API migration, not claimed to be a purely internal refactoring.

### Compatibility Options

| Real Situation | Safer Strategy |
| --- | --- |
| Only inventoried internal subclasses exist | Refactor subclasses together and test public contract |
| Protected hooks are a public API with external plugins | Keep legacy implementation for supported versions; introduce new hook in next version or build compatibility adapter |
| Need to replace hook before all plugins migrate | Maintain legacy call path with **exact old state and ordering**, alongside new API; do not pretend one simple method serves both |
| Callbacks/reflection rely on hook or field names | Check runtime docs, registries, configs, and real consumers; plan versioned changes |
| Single internal protected method with no supported extensions | Still search for subclasses in source and history; then remove/change with evidence |

**A real compatibility adapter must reproduce the old behavior.** Keeping an empty **adjustQuote()** method just to let plugins compile is not enough: plugins may expect `draft` to be initialized and mutating it to affect the result. To preserve the old contract, the execution path must still build `draft`, call at the right time, and observe edits—or else announce a new version with a breaking change.

### Warning Sign Not to Bundle in One PR

If work simultaneously **replaces a protected lifecycle**, **changes fee formulas**, and **drops plugin hooks**, split into items with separate contracts and tests: internal refactoring, bug fixes, business changes, and extension API migration are distinct change types.

## 10. Special Pitfall: Calling Virtual Methods in Constructors

In JavaScript/TypeScript, the parent constructor runs **before subclass fields are initialized**. If the parent constructor calls an overridable method, the subclass method may be dispatched while the subclass object is still incomplete.

~~~ts
class BaseSession {
  constructor() {
    this.initialize(); // Dynamic dispatch to override.
  }

  protected initialize(): void {
    // Default no-op.
  }
}

class TaggedSession extends BaseSession {
  private readonly tags: string[] = ["ready"];

  protected override initialize(): void {
    // While base constructor runs, tags is not yet initialized.
    this.tags.push("initialized");
  }
}

// new TaggedSession() may throw TypeError at tags.push(...)
~~~

**This is an initialization-order characteristic, not something TypeScript strict mode automatically prevents.** Static types may say **tags: string[]**, yet at the runtime moment the method executes, the subclass field initializer has not run.

Safer design practices:

- Parent constructors initialize only what **the parent itself** owns, without calling overridable methods that may touch subclass state.
- If an **initialize/start** step is needed, run it after the object is fully constructed, with a clear contract for idempotency, errors, and callable conditions.
- Use factories or composition when multi-step initialization needs complex validation or collaborators.
- If a framework invokes lifecycle hooks during initialization, read docs carefully on when fields are ready rather than guessing from method names.

**Do not unilaterally change a public constructor into an async factory** just upon seeing this risk. Changing instantiation breaks callers; verify compatibility tests and migration plans.

## 11. Call Order of super() and super.method() Must Be Understood

In some frameworks, subclasses override a method and must call **super.method()** to retain base processing:

~~~ts
class AuditBase {
  protected saveAudit(): void {
    // Assumed to write base audit record.
  }
}

class InvoiceAudit extends AuditBase {
  protected override saveAudit(): void {
    super.saveAudit();
    // Append invoice audit details.
  }
}
~~~

If the addition must run **after** the base record, moving it **before super.saveAudit()** can change event ordering, exception timing, or rollback behavior. Signatures do not express that. In systems with transactions, audits, or callbacks, test **call order** and **error paths**.

### Testing Ordering When It Truly Is Contracted

Suppose a pipeline has two injected collaborators; you can use spies:

~~~ts
import { expect, it, vi } from "vitest";

it("calls validate before publish", () => {
  const events: string[] = [];
  const validate = vi.fn(() => events.push("validate"));
  const publish = vi.fn(() => events.push("publish"));

  validate();
  publish();

  expect(events).toEqual(["validate", "publish"]);
});
~~~

This **illustrates the technique for recording order**, not a complete test for a specific inherited class. In real tests, call **the system's public method** and let callbacks/spies record the sequence emitted by the system; do not call two spies directly as above and claim production is proven right.

**When there is no contract on internal ordering**, tests forcing the base to call private helpers in one rigid order make tests brittle. Lock ordering only when it affects promised behavior or is a published extension protocol.

## 12. Async Processing and Re-Entrancy Make Dependencies Much More Apparent

A per-invocation protected field may appear safe sequentially, yet become dangerous if the same instance is used across concurrent async calls:

~~~ts
class BaseJob {
  protected currentJobId: string | null = null;

  async run(
    jobId: string,
    pause: () => Promise<void>
  ): Promise<string> {
    this.currentJobId = jobId;
    try {
      await pause();
      return this.renderResult();
    } finally {
      this.currentJobId = null;
    }
  }

  protected renderResult(): string {
    return String(this.currentJobId);
  }
}

class DetailJob extends BaseJob {
  protected override renderResult(): string {
    return "JOB:" + this.currentJobId;
  }
}
~~~

A possible interleaving scenario:

~~~text
Call A: currentJobId = "A"; await pause()
Call B: currentJobId = "B"; await pause()
Call A: resumes -> DetailJob.renderResult() reads "B"
Call A: finally sets currentJobId = null
Call B: resumes -> renderResult() reads null
~~~

**finally ensures per-call cleanup; it does not prevent two calls from overwriting shared state.** If `jobId` belongs to a single run, passing **jobId** into a pure method or keeping it in **a per-execution context** reduces that risk:

~~~ts
class BaseJob {
  async run(
    jobId: string,
    pause: () => Promise<void>
  ): Promise<string> {
    await pause();
    return this.renderResult(jobId);
  }

  protected renderResult(jobId: string): string {
    return jobId;
  }
}

class DetailJob extends BaseJob {
  protected override renderResult(jobId: string): string {
    return "JOB:" + jobId;
  }
}
~~~

**Compatibility limit:** just like ShippingQuote, the protected hook signature changed. This is a safe internal refactor only when the hierarchy is closed or consumers are migrated deliberately. Also, fixing overlapping async calls can be a **behavior-changing bug fix**, not something to hide inside a syntactic tweak.

### Synchronous Re-Entrancy Also Needs Checking

Even without **await**, a hook may invoke a user callback, event listener, or plugin that calls back into **run()** on the same instance. `currentJobId` can be overwritten between the two halves of the outer call. Thus you cannot claim "synchronous means definitely safe" whenever outbound calls can re-enter.

## 13. Distinguishing LSP, Refused Bequest, and Inheritance for Code Reuse

**Liskov Substitution Principle (LSP)** requires that a subclass instance can be used via the parent contract without breaking guarantees consumers rely on. It does not require all subclasses to share the same implementation, yet requires respecting **observable preconditions, postconditions, and invariants**.

Example:

~~~ts
abstract class ReportExporter {
  abstract export(data: string): string;
}

class JsonExporter extends ReportExporter {
  export(data: string): string {
    return JSON.stringify({ data });
  }
}
~~~

This relationship can be valid if **ReportExporter.export**'s contract is simply to return a serialized result according to the implementation's policy. Yet if the base promises **every exporter returns CSV**, then **JsonExporter** cannot substitute properly even though method names and **string** types match.

**Refused Bequest** often appears when a subclass inherits methods it cannot perform and overrides them to throw **UNSUPPORTED_OPERATION**. For instance, **ReadOnlyRepository extends MutableRepository** overriding **save/delete** to throw can violate the contract if callers of MutableRepository are entitled to write.

**Inheritance for code reuse** also does not prove an **is-a** relationship. If **InvoicePrinter extends Invoice** just to reuse a formatting helper, composition or a pure helper likely expresses responsibilities better.

### Three Questions Before Choosing Inheritance

1. **Is there a real substitution relationship?** Does the subclass honor the same public contract, or just want a few lines of code?
2. **Are extension points clearly designed?** Are preconditions/postconditions, ordering, state, and exception policies defined for overrides?
3. **Do variants share the same reason to change?** If independent policies must evolve along different axes, composition/Strategy can reduce coupling.

Do not replace all inheritance with Strategy without evidence. A stable hierarchy with a published contract can be clearer and cheaper than piling up pointless factories and interfaces.

## 14. Refactoring Techniques and When Each Fits

| Technique | When to Consider | Risk to Guard Against |
| --- | --- | --- |
| **Introduce Parameter / Explicit Context** | Overrides read temporary protected fields of base | Protected hook contracts and external subclass APIs |
| **Extract Function** | Base has a long method mixing phases/side effects | Order of validation, I/O, errors, and callbacks |
| **Form Template Method** | Sequence is truly a shared contract and subclasses vary a few steps | Must publish order, errors, and call counts; avoid excessive hooks |
| **Replace Inheritance with Delegation** | Weak is-a relationship; subclass only needs behavior reuse | Public identity, constructors, plugin hooks, and versioning |
| **Replace Subclass with Strategy** | Variants are runtime-selectable algorithms/policies needing no public subtype | Do not build a generic framework for a single variant |
| **Push Down Method/Field** | Only a few subclasses use a member currently on base | Impact on other subclasses and extension APIs |
| **Pull Up Method** | Multiple subclasses repeat the exact same rule under the same contract | Do not merge syntactically similar logic with distinct policies |
| **Encapsulate Field** | Subclasses mutate internal state directly | Do not replace fields with hidden getter/setter dependencies |
| **Extract Class/Move Method** | Base or child owns too many responsibilities | Avoid circular dependencies or splitting invariants |
| **Keep with tests and docs** | Lifecycle hook is a stable contract with real consumers | Protect commitments around ordering and error paths |

### Composition Example for a Confirmed Axis of Variation

~~~ts
type QuotePolicy = (
  baseFeeVnd: number
) => Readonly<{ service: ServiceCode; feeVnd: number }>;

const standardPolicy: QuotePolicy = baseFeeVnd => ({
  service: "STANDARD",
  feeVnd: baseFeeVnd,
});

const expressPolicy: QuotePolicy = baseFeeVnd => ({
  service: "EXPRESS",
  feeVnd: baseFeeVnd + Math.ceil(baseFeeVnd * 0.1),
});
~~~

A calculator can accept **QuotePolicy** when variants are genuinely independent calculations needing no subtype relationship. This illustrative example does **not** present a drop-in API replacement for **ShippingQuote**: moving a public API from inheritance to composition requires preserving adapters or a migration plan. In particular, when subclasses have public identity and extension points, changing the extension mechanism is a breaking change that must be managed.

### Do Not Turn One Problem Into Premature Generalization

If a system has only **ShippingQuote** and one stable subclass, building **PolicyRegistryFactoryPluginManager** with dynamic registration can cost more than it helps. Separating true **reasons to change** and **real complexity** matters more than design pattern count.

## 15. Diagnostic Process Before Changing a Hierarchy

### Step 1 — Describe a Concrete Symptom

For example: "ExpressShippingQuote reads protected `draft`, which ShippingQuote initializes only right before `adjustQuote`; reordering helpers in base makes Express throw." This is testable, unlike saying "inheritance is bad."

### Step 2 — List All Subclasses and Extension Consumers

Use **Find References/Go to Implementation**; inspect overrides, plugin docs, public packages, and reflection configs. Do not treat an IDE showing zero callers in one repository as proof no external subclasses exist.

### Step 3 — Diagram the Base Call Sequence

Mark constructor, validation, prepare, hooks, **super.method()**, callbacks, I/O, cleanup, and returns/throws. Distinguish promised steps from mere implementation details.

### Step 4 — Tabulate Fields Read/Written by Subclasses

| Member | Who Writes? | Who Reads? | When Valid? | Contract or Detail? |
| --- | --- | --- | --- | --- |
| **draft** | Base.quote | Express.adjustQuote | After prepare, before finally | Internal detail in closed example |
| **feeVnd** | Base, then Express | Express, Base snapshot | Only within one quote call | Fee policy and temporary state |
| **adjustQuote()** | Base calls, Express overrides | Virtual dispatch | Once after prepare | Assumed internal hook; public API if open to plugins |
| **quote(distanceKm)** | Public callers call | Callers read result | On valid input | Protected public contract |

### Step 5 — Form a Falsifiable Hypothesis

Hypothesis: **Express only needs the base fee and does not need to know `draft` lives in a field**. Look for counterevidence: another subclass needing to swap draft's object identity, a plugin overriding the hook, or a callback needing state access between two phases.

### Step 6 — Lock Baseline and Classify Change Type

Write public tests for all supported subclasses. If extension points exist, add **compatibility tests simulating external subclasses**. Specify logic, errors, side effects, ordering, and cleanup-failure behavior. Separate bug fixes/concurrency fixes from pure refactoring.

### Step 7 — Pick the Smallest Safe Step

In a closed hierarchy, passing data directly into the hook may suffice. In an open hierarchy with published protected contracts, keep the old hook across supported versions or introduce a new version. If inheritance exists solely to share a helper, consider composition without altering public APIs in the same step.

### Step 8 — Read the Diff From the Subclass Perspective

Do not read only the base diff. Check **every override**: is any method called earlier, later, more times, or in a different state? Does adding or moving **super** shift validation, events, or transactions?

### Step 9 — Test and Observe in the Real Project

Run relevant unit/contract/integration tests. For plugins/frameworks, run versioned tests with representative subclasses. For async code, construct controlled interleaving scenarios. Monitor errors when upgrading base versions, especially in rarely used subclasses.

### Step 10 — Evaluate Maintenance Outcomes

After refactoring, does changing internal state storage in the base still break multiple subclasses? Can a reader deduce an override's preconditions from its signature or docs? Did you add needless abstractions or break extension APIs?

~~~text
    Subclass depends on base
                |
                v
  Depends on promised contract?
          /                 \
        Yes                 Unclear
         |                     |
  Keep & test contract   Map state and call order
                               |
                               v
                     External plugins exist?
                         /          \
                       Yes           No
                        |             |
                Compatibility /   Change hook to
                versioned API     pass data explicitly
                        |             |
                        +------+------+
                               |
                               v
                     Contract tests + review
~~~

## 16. Metrics and Evidence to Use With Context

| Observed Data | May Indicate | Cannot Prove |
| --- | --- | --- |
| Count of protected fields used by subclasses | Coupling to base state | Every protected member is wrong |
| Count of overrides needing edits when base changes | Fragile Base Class, Shotgun Surgery risk | Every co-change is bad coupling |
| Count of virtual methods base calls in constructor | Init-order and premature dispatch risk | Every call definitely fails |
| Count of comments like "must call super first" | Temporal contract needing clarification | That contract must be deleted |
| Frequency of bugs only in specific subclasses | Evidence of hard-to-test interactions | Inheritance is always the cause |
| Inheritance depth and intermediate hook count | Cost of tracing call flow | Large depth automatically violates design |
| Async/re-entrancy bugs on the same instance | Shared per-call state | Removing fields fixes all concurrency issues |
| Count of external consumers/plugins using hooks | Risk of breaking extension API during refactoring | Missing telemetry means no consumers |
| Review time for a base change | Practical maintainability | Directly comparable across unequal requirements |
| Tests covering base + each subclass | Protection for supported variants | 100% coverage proves all sequences valid |

**Illustrative** search commands in a TypeScript codebase, not scan results from a real repository:

~~~bash
rg -n "extends |protected |override " src
rg -n "super\.|this\.initialize|this\.prepare" src
rg -n "current[A-Z]|draft|initialized|phase" src
~~~

Searches only build a candidate list. Dependencies via plugins, reflection, dynamic imports, framework annotations, or out-of-repo code may escape grep. Searching never replaces reading contracts and tests.

## 17. Connections to Other Code Smells

| Code Smell | Connection to Inappropriate Inheritance | Options to Consider |
| --- | --- | --- |
| **Long Method** | Base.quote is long, calling multiple hooks in complex order, obscuring preconditions/postconditions | Extract Function, document template contract, test side effects |
| **Large Class** | Base holds dozens of fields and responsibilities for subclasses to piggyback on | Extract Class/Policy at real boundaries; avoid God Base Class |
| **Duplicate Code** | Subclasses copy logic due to lacking proper extension points | Pull Up only when policies and contracts truly match |
| **Feature Envy** | Override reads/writes many base or collaborator fields to alter rules belonging elsewhere | Move Method/encapsulate under proper owner |
| **Shotgun Surgery** | One base change forces edits across many overrides, hooks, and tests | Narrow protected surface, pass explicit context, manage extension API |

Broken hierarchies can also accompany **Temporary Field**, **Global Data**, or **Inappropriate Intimacy**: a protected field valid only during one phase is a Temporary Field; if an instance is shared across requests, it risks state leakage; if subclasses mutate base collections directly, invariants are hard to protect.

**There is no one-to-one mapping.** A large parent class can implement a valid lifecycle protocol; a small subclass can still break contracts if it relies on implicit call order.

## 18. Common Mistakes

**Assuming `protected` guarantees initialization timing.** Visibility does not say a field already holds data when a hook runs.

**Reordering hooks to "clean up Long Method" without checking subclasses.** Moving prepare, validate, super, callbacks, or cleanup can break extension behavior.

**Calling overridable methods from constructors.** Subclasses may not have initialized fields yet, even when types declare them non-nullable.

**Deleting protected hooks because the public API looks unchanged.** For supported plugins, protected methods can be the extension API; compiling/testing two internal classes does not prove compatibility.

**Keeping an old method empty and calling it an adapter.** If plugins rely on side effects or protected state, an empty method only passes type-check without preserving behavior.

**Unconditionally replacing inheritance with composition.** Can break subtype identity, constructors, extension hooks, and existing caller contracts; gather evidence on the `is-a` relationship first.

**Testing only the parent class.** Subclasses can override rarely used branches and rely on different ordering, so test supported variants and hooks directly.

**Locking down private helper call order outside the contract.** Tests over-coupled to implementation block safe refactoring. Lock ordering only when it affects promised behavior or published protocols.

**Assuming `finally` solves all state sharing.** Cleanup does not stop two concurrent async calls or re-entrant callbacks from overwriting a protected field before cleanup runs.

**Making all fields private then adding dozens of getters.** Subclasses may still need to understand intermediate state, just through a different access path. Clarify responsibility boundaries and hook inputs instead.

**Bundling bug fixes into refactoring.** Fixing a race condition, changing a formula, or altering event order is a behavioral change requiring its own tests/spec, not just moving methods.

**Building plugin abstractions prematurely.** A two-class internal hierarchy does not automatically justify registries, factories, and generic extension frameworks.

## 19. Practice Scenarios

### Scenario A — Hook Called Before Prepare

**BaseRenderer.render()** used to call **prepareTheme()** then **this.decorate()**. A subclass reads **this.currentPalette** inside **decorate()**. A PR swaps those two steps without changing signatures.

**Question:** Why did the compiler not warn, and what tests are needed?

**Hint:** The dependency lies in field values and initialization timing, not method types. Test public `render` across subclasses with different themes, error paths, and hook ordering if contracted; consider passing palette directly to `decorate` or publishing the lifecycle.

### Scenario B — Plugin Uses a Protected Field

An SDK exposes **BasePaymentProcessor** with protected **currentRequest**. A partner plugin overrides **authorize()** and reads this field. The core team wants to remove the field and make it local.

**Question:** Is this purely an internal refactoring?

**Hint:** Not if plugins are supported. Protected state is real extension surface. Inventory consumers, run compatibility tests, version it, or build an adapter that truly recreates old state. Do not delete merely because public `process` keeps its name.

### Scenario C — Virtual Method Called From Constructor

A base constructor calls **initialize()**; a subclass overrides it and accesses **this.connectionPool** assigned via field initializer.

**Question:** Why does the constructor compile yet fail at runtime?

**Hint:** The base constructor runs before subclass fields are initialized; dynamic dispatch invokes the override too early. Avoid calling overridable methods in constructors or expose an explicit `initialize` step after construction completes.

### Scenario D — Refused Bequest

**ReadOnlyLedger extends Ledger**, while **Ledger** publishes **appendEntry** and the subclass overrides it to throw **UNSUPPORTED_OPERATION**.

**Question:** What is the LSP risk and what design options exist?

**Hint:** Callers trust Ledger supports writing, yet the subclass refuses; consider splitting read/write interfaces, composition, or a read-only view, keeping planned API compatibility if published.

### Scenario E — Async Using Protected currentJob

A subclass reads **currentJobId** after **await fetch()**. Two concurrent runs share the same instance, and one overwrites the other's ID.

**Question:** Why is `finally` reset insufficient? What should be tried?

**Hint:** Two calls interleave before `finally` runs. Test with controlled Promises, verify instance lifecycle, pass `jobId` in local/per-call context, or serialize concurrent work per contract. If changing concurrency behavior, record it as a separate bug fix.

### Scenario F — Template Method With an Official Contract

A framework promises calling **beforeSave → saveCore → afterSave**, and plugins must write audits in **afterSave**. A reviewer wants to switch to Strategy because "inheritance is always bad."

**Question:** Is a change required?

**Hint:** Not enough evidence. This may be a valid extension protocol. What matters is documenting/testing ordering, error paths, state, and version compatibility; composition may suit new requirements without being mandatory here.

### Scenario G — Moving a Method to the Wrong Owner

Subclass **Invoice** overrides a base method to call an external tax API. A reviewer wants to pull that method up into base **Document** because several subclasses use it.

**Question:** Should we definitely Pull Up Method?

**Hint:** Not necessarily. Tax policy may belong in a separate application/domain service; putting HTTP/tax logic into base `Document` increases coupling. Check policy source, responsibilities, and which subclasses truly need that rule.

### Scenario H — Tests Cover Only the Base

After renaming a private helper in the base, **new ShippingQuote().quote(0)** passes, yet **ExpressShippingQuote** returns the wrong fee.

**Question:** What layer of evidence is missing?

**Hint:** Public-contract tests for subclasses, hook-path tests, and coverage of supported variants; inspect dependencies on protected state and ordering. Passing base tests alone does not protect the hierarchy.

## 20. Checklist Before Modifying a Parent or Child Class

1. **Is-a relationship:** Can the subclass genuinely substitute for the parent under the public contract?
2. **Subclass inventory:** Are there internal subclasses, plugins, reflection, frameworks, or SDK consumers?
3. **Extension API:** Which protected fields/methods are promised, even if absent from the public business API?
4. **Ordering:** In what sequence does the base invoke validation, prepare, hooks, super, side effects, and cleanup?
5. **Hook preconditions:** What data must be ready for overrides? Can it be passed explicitly?
6. **State:** Does the subclass read/write temporary fields, phase flags, or mutable base collections?
7. **Constructors:** Are any virtual methods called before subclass fields are initialized?
8. **Re-entrancy/async:** Can the same instance receive interleaved calls or re-entrant callbacks?
9. **Public contract:** Are constructors, methods, outputs, errors, object identity, and formats preserved?
10. **Side effects:** Do audits, events, I/O, transactions, or call counts/ordering change?
11. **Minimal fix:** Is passing context, Extract Function, Template Method, delegation, or keeping as-is supported by evidence?
12. **Compatibility:** Are legacy adapters or a new version needed before changing protected hooks?
13. **Tests:** Have you tested the base and supported subclasses, edge cases, errors, reuse, and extension contracts?
14. **Evidence:** Is there bug/change-coupling history or a testable hypothesis rather than judging by inheritance depth alone?
15. **Trade-offs:** Does the solution reduce how much subclasses know about base internals, or merely rename fields and add factory layers?

## Key Takeaways

- **Inappropriate Inheritance is concerning when subclasses depend on unguaranteed details and execution ordering of the parent**, not merely whenever inheritance is used.
- **Overrides, protected fields, super, and virtual calls inside constructors** can create temporal dependencies the compiler does not detect.
- **Passing data explicitly to hooks** can reduce coupling to intermediate base state, yet **changing protected hooks can break external plugins/subclasses**.
- **Preserve both the public contract and supported extension contracts**, including values, errors, call counts/ordering, side effects, init/cleanup, and per-subclass behavior.
- **Choose refactoring from context, tests, and maintenance evidence**: sometimes Template Method is valid, sometimes composition/Strategy is better; never refactor mechanically just for a design pattern.
