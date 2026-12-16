# Identifying Fields Meaningful Only in Certain Phases (Temporary Field)

A class is created to represent an object or perform a responsibility, yet a few properties only hold values while executing a specific operation. Before the operation begins, they are **null**; during processing, they are temporarily assigned; after completion, they are cleared again. Internal methods must implicitly assume **"call only after field A is initialized and before field B is cleared"**. This is a common sign of **Temporary Field**.

The problem is not a short-lived variable. A **local variable** created to hold data within a single call is usually good design. The code smell appears when **state that inherently belongs to a single execution is promoted to a field with the lifetime of the entire object**, leaving the class with many partial states, hidden preconditions, and call-order dependencies.

This lesson belongs to the **Temporary Field** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The goal is to diagnose responsibility and maintainability risks using context, tests, and metrics, and then weigh proportional refactorings. Temporary Field can be related to **Long Method, Large Class, Duplicate Code, Feature Envy**, and **Shotgun Surgery**, though not every optional field or lazily assigned field needs to be removed.

## 1. How Does a Temporary Field Differ from Local Variables and Valid State?

Suppose a **ReportGenerator** class has three fields: **currentReportId**, **currentRows**, and **currentFormat**. They are only assigned when **generate()** runs, and outside that time they have no meaning. A **renderRows()** method can read those fields without accepting any parameters. To understand this method, the reader must know the **historical state of the instance**, rather than just looking at its signature.

| Concept | Lifetime and Owner | When Can It Be a Code Smell? |
| --- | --- | --- |
| **Local temporary variable** | Exists only within a call or block scope | Short lifetime itself is not a smell; confusing names or reusing it for multiple meanings may be another issue |
| **Temporary Field** | Belongs to the instance but is meaningful only in some steps of an operation | Multiple methods implicitly depend on the field being set, require resetting, or easily read data from a previous call |
| **Valid optional field** | May have no value according to the business domain | Not a smell if absence has clear meaning and all operations handle it properly |
| **Intentional state machine** | State changes across specified phases | Can be reasonable if transitions and invariants are guarded; risky if relying only on null and vague call order |
| **Lazy cache or memoized field** | Value is computed when needed and reused over a defined lifetime | Need to examine invalidation, concurrency, and whether caching is truly needed |
| **Request/job context** | Data belonging only to a single request or run | Easily becomes a smell if stored in a singleton or an object outliving the request |

Two foundational questions are:

1. **Does this field represent a persistent property of the object, or merely an intermediate variable of a computation?**
2. **When are callers and methods allowed to assume the field exists? Is that expressed and protected explicitly?**

A **completedAt: Date | null** field on an order may be valid because an incomplete order does not yet have a completion timestamp. By contrast, **currentOrderForCalculation: Order | null** assigned and cleared on every price calculation is usually worth investigating: does it truly belong to the long-lived object, or should it be a parameter of the calculation?

## 2. How Temporary Fields Form

This is a common progression in legacy code:

1. Initially, a long function handles the entire report using local variables.
2. A developer extracts sections into methods to reduce **Long Method**.
3. To avoid passing many parameters, intermediate variables are converted into **class fields**.
4. The new methods read/write fields without taking the required data in their signatures.
5. Because the fields do not exist at all times, the code adds **null checks**, **isInitialized** flags, or comments reminding about call order.
6. When the class is reused, callbacks appear, or processing becomes asynchronous, shared fields become a source of hard-to-reproduce bugs.

Illustrative example:

~~~ts
class PriceCalculation {
  private currentSubtotal: number | null = null;
  private currentDiscount: number | null = null;

  prepare(subtotal: number, discount: number): void {
    this.currentSubtotal = subtotal;
    this.currentDiscount = discount;
  }

  total(): number {
    if (
      this.currentSubtotal === null ||
      this.currentDiscount === null
    ) {
      throw new Error("CALL_PREPARE_FIRST");
    }
    return this.currentSubtotal - this.currentDiscount;
  }
}
~~~

If this class was created solely to compute a total price, the two fields may just be data for **one calculation** kept in an overly broad scope. The API forces the caller to invoke **prepare()** before **total()** — a form of *temporal coupling*. When the same instance is reused, a caller might forget **prepare()** and receive the previous run's result.

However, if the specification genuinely defines a **calculation session with a prepare → calculate → finalize lifecycle**, a phased structure may be intentional. In that case, state should be expressed through explicit APIs, types, and invariants rather than treating every nullable field as an error.

## 3. Signs to Look For in a Class

| Sign | Testable Hypothesis | What to Inspect Next |
| --- | --- | --- |
| Field initialized to **null** and only assigned in one method | Value could be a local variable of the method | Do other methods need to share it during the same call? |
| Field assigned at the start of an operation and reset in **finally** | Field has a shorter lifetime than the instance | Can data be passed between helpers via parameters or a local context? |
| Multiple methods start with **if (field === null) throw ...** | Call order is an implicit precondition | Is there an intentional state machine/contract, or just a workaround? |
| Field **currentX** or **temporaryY** changes per request | Request data may be stored in a shared service | Check DI scope, callbacks, Promises, concurrent tests |
| Method uses a field without having the input data in its signature | Hidden dependency between methods | Identify who writes the field and valid call paths |
| Field retains its value after an error | Data from a previous run may leak into the next | Test failure paths and post-exception state |
| A class has multiple flags **prepared**, **loaded**, **rendered** | Multiple phases or invariants are not explicitly modeled | Draw state transitions and check for invalid states |
| Tests pass only in one specific order | Instance carries state across tests | Check reuse, cleanup, and test isolation |
| A group of fields are always assigned and read together | May need **Extract Class / Method Object** per operation session | Does that group truly have a single responsibility, or is it creating a "data bag"? |

**Names are not proof.** A field named **temp** might actually be used for a state machine; a field named **orderContext** could still be temporary data shared improperly. Cross-check read/write paths and actual lifetimes.

## 4. Mapping Lifetimes and Invariants Instead of Just Counting Null Fields

For a shipping label generator class, one might observe:

~~~text
          Instance created
                  |
                  v
       idle: orderId = null
             routeCode = null
             buffer = null
                  |
           generate(request)
                  |
                  v
       building: three fields assigned
                  |
           appendHeader()
           appendRouting()
                  |
          +-------+-------+
          |               |
       success        exception
          |               |
          +-------+-------+
                  |
             finally/reset
                  |
                  v
                idle
~~~

The implicit invariants might be:

- In the **idle** phase, all three fields must be **null**.
- In the **building** phase, all three fields must hold valid values.
- **appendHeader()** and **appendRouting()** may only run during the building phase.
- Every success **and error** path must return the instance to idle.
- No two **generate()** calls may use the same set of fields on one instance simultaneously.

If these invariants exist only in the author's head, the class can easily break when adding callbacks, overrides, asynchronous steps, or reuse mechanisms.

**Practical tool:** build a table for each field: *where initialized, where written, who reads it, when reset, whether it escapes, and how long the instance lives*. A field meaningful only within a single action is a candidate to move into that action's scope.

## 5. Running Example: Generating Shipping Labels with Temporary Fields

This example uses TypeScript. A **ShippingLabelGenerator** object is instantiated once and may have **generate(request)** called sequentially multiple times. A developer extracted formatting steps into helpers, but promoted the label-generation temporary variables to fields.

### 5.1. Existing Contract of the Example

To determine a safe refactoring, we assume:

1. **ShippingLabelGenerator** has a zero-argument constructor and a **synchronous** public **generate(request): string** method.
2. **LabelRequest** is a plain data object without side-effecting getters/Proxies; it consists of **orderId: string**, **zone: "CITY" | "REMOTE"**, and **express: boolean**.
3. **orderId** must not be an empty string. If empty, the method throws **RangeError("INVALID_ORDER_ID")** before building the label; it does not auto-trim or alter validation rules.
4. The label consists of three lines in exact order: **ORDER:** followed by orderId, **ZONE:C** or **ZONE:R**, **SERVICE:E** or **SERVICE:S**, joined by newline **\n**.
5. The method does not mutate the request, perform I/O, or retain per-generation results or state for callers to read.
6. The same instance may be invoked multiple times **sequentially**, and each call must use only its corresponding request.
7. Internal helpers and fields are not public API and are not accessed via reflection or plugins; no valid caller intentionally invokes helpers in an uninitialized phase.

This is an **illustrative contract**, not a real carrier's label format. In practice, if there are callbacks, supported subclasses, state identity, async processing, or frameworks reflecting on field names, further evaluation is needed before converting fields to local variables.

### 5.2. Before: Fields Existing Only to Serve generate()

~~~ts
export type LabelRequest = Readonly<{
  orderId: string;
  zone: "CITY" | "REMOTE";
  express: boolean;
}>;

export class ShippingLabelGenerator {
  private activeOrderId: string | null = null;
  private activeRouteCode: "C" | "R" | null = null;
  private lineBuffer: string[] | null = null;

  generate(request: LabelRequest): string {
    if (request.orderId.length === 0) {
      throw new RangeError("INVALID_ORDER_ID");
    }

    this.activeOrderId = request.orderId;
    this.activeRouteCode = request.zone === "CITY" ? "C" : "R";
    this.lineBuffer = [];

    try {
      this.appendHeader();
      this.appendRouting(request.express);
      return this.lineBuffer.join("\n");
    } finally {
      this.activeOrderId = null;
      this.activeRouteCode = null;
      this.lineBuffer = null;
    }
  }

  private appendHeader(): void {
    if (this.activeOrderId === null || this.lineBuffer === null) {
      throw new Error("LABEL_CONTEXT_MISSING");
    }
    this.lineBuffer.push("ORDER:" + this.activeOrderId);
  }

  private appendRouting(express: boolean): void {
    if (this.activeRouteCode === null || this.lineBuffer === null) {
      throw new Error("LABEL_CONTEXT_MISSING");
    }
    this.lineBuffer.push("ZONE:" + this.activeRouteCode);
    this.lineBuffer.push("SERVICE:" + (express ? "E" : "S"));
  }
}
~~~

**Diagnostic points:**

- The three fields hold values only from the start of **generate()** until **finally** completes. Outside that interval, they are all **null**.
- The private methods read fields instead of taking the exact data they need, resulting in order dependency.
- **LABEL_CONTEXT_MISSING** is an internal error for a disallowed state; it does not arise from valid public callers under the assumed contract.
- **finally** is a reasonable cleanup measure to avoid retaining stale data on exceptions, yet the very need for cleanup also signals the data may live in an overly broad scope.
- If **appendHeader()** is later changed to async, or a hook/callback is added that can invoke **generate()** nestedly, instance fields risk overlapping.

**Do not conclude this version is necessarily broken in production.** Under the stated synchronous, sequential contract, it can produce correct output. A code smell is a signal of **design risk and maintenance cost** as new features evolve.

### 5.3. After: Moving Temporary Data to Call Scope

Keep the public types and **ShippingLabelGenerator** class unchanged, altering only how the implementation is organized:

~~~ts
export type LabelRequest = Readonly<{
  orderId: string;
  zone: "CITY" | "REMOTE";
  express: boolean;
}>;

export class ShippingLabelGenerator {
  generate(request: LabelRequest): string {
    if (request.orderId.length === 0) {
      throw new RangeError("INVALID_ORDER_ID");
    }

    const orderId = request.orderId;
    const routeCode = request.zone === "CITY" ? "C" : "R";
    const express = request.express;

    const lines = [
      "ORDER:" + orderId,
      "ZONE:" + routeCode,
      "SERVICE:" + (express ? "E" : "S"),
    ];

    return lines.join("\n");
  }
}
~~~

Here, **orderId**, **routeCode**, **express**, and **lines** belong to **one call to generate()**. They are no longer state of the entire object. No **initialized** flag is needed, no **finally** block is needed to reset fields that no longer exist, and no helper has to assume an implicit initialization order.

**Public behavior is preserved per the contract in section 5.1:** class name, signature, validation, three output lines, ordering, newline delimiter, and sequential instance reusability. The private fields disappeared because no valid consumer depends on them.

For larger real-world classes, it is not necessary to merge everything into a single method. One can keep **pure** helpers and pass data via parameters, or create an object serving **a single execution**. What to avoid is pushing temporary data into a broader scope than needed.

### 5.4. Tests Protecting the Caller Contract

The following Vitest example is designed to run for **each interchangeable version**; do not put two classes with the same name in one module:

~~~ts
import { describe, expect, it } from "vitest";
import {
  ShippingLabelGenerator,
  type LabelRequest,
} from "./shipping-label";

describe("ShippingLabelGenerator public contract", () => {
  it("preserves exact three lines and order for standard CITY label", () => {
    const generator = new ShippingLabelGenerator();
    const request: LabelRequest = Object.freeze({
      orderId: "ORD-1",
      zone: "CITY",
      express: false,
    });

    expect(generator.generate(request))
      .toBe("ORDER:ORD-1\nZONE:C\nSERVICE:S");
    expect(request.orderId).toBe("ORD-1");
  });

  it("generates REMOTE express label without retaining old data", () => {
    const generator = new ShippingLabelGenerator();
    const first = generator.generate({
      orderId: "ORD-2",
      zone: "REMOTE",
      express: true,
    });
    const second = generator.generate({
      orderId: "ORD-3",
      zone: "CITY",
      express: false,
    });

    expect(first).toBe("ORDER:ORD-2\nZONE:R\nSERVICE:E");
    expect(second).toBe("ORDER:ORD-3\nZONE:C\nSERVICE:S");
    expect(generator.generate({
      orderId: "ORD-2",
      zone: "REMOTE",
      express: true,
    })).toBe(first);
  });

  it("preserves exception for empty orderId and remains reusable", () => {
    const generator = new ShippingLabelGenerator();

    expect(() => generator.generate({
      orderId: "",
      zone: "CITY",
      express: false,
    })).toThrow(new RangeError("INVALID_ORDER_ID"));

    expect(generator.generate({
      orderId: "ORD-4",
      zone: "REMOTE",
      express: false,
    })).toBe("ORDER:ORD-4\nZONE:R\nSERVICE:S");
  });

  it("does not trim or alter orderId outside the contract", () => {
    const generator = new ShippingLabelGenerator();
    expect(generator.generate({
      orderId: " ORD-5 ",
      zone: "CITY",
      express: true,
    })).toBe("ORDER: ORD-5 \nZONE:C\nSERVICE:E");
  });
});
~~~

The tests assert **concrete outputs from the contract**, rather than only comparing two implementations against each other; if both changed formatting incorrectly in the same way, comparing two outputs would still pass. The test with whitespace in **orderId** clarifies that auto-trimming is not part of this refactoring. If the business wants whitespace stripped, that requires its own specification and test as a behavior change.

**Limitation:** this test suite verifies representative cases of the synchronous, sequential API; it does not prove safety for arbitrary runtime object shapes or arbitrary reentrancy scenarios. This lesson does not claim to have executed these tests against a real project.

## 6. How Temporary Fields Cause Temporal Coupling

A method that accepts no parameters yet reads **activeOrderId** actually takes **the instance state at call time** as an input. This is a **hidden dependency**: the field-initialization requirement does not appear in the method signature.

Using the earlier example, we can list the states:

| activeOrderId | activeRouteCode | lineBuffer | Meaning |
| --- | --- | --- | --- |
| null | null | null | Idle — valid |
| string | "C" or "R" | string[] | Building — valid during processing |
| string | null | string[] | State allowed only transiently during setup, should not be observed by helpers |
| null | "C" or "R" | string[] | Inconsistent state |
| string | "C" or "R" | null | Inconsistent state |

Because there are three independent nullable fields, a naive view of presence states yields up to **2³ = 8 presence/absence combinations**; most carry no valid meaning. This count is only an illustrative model, not a complexity metric for the whole program. With **booleans**, actual domain values per field, and invariants, the number of real states can differ greatly.

When a fourth field needed in only one phase is added, the number of presence/absence combinations can grow, filling code with more checks and error paths. A **local variable** created in the active processing scope ceases to exist once that phase ends, reducing the states visible to other methods.

### 6.1. Distinguishing Valid Null Checks from Checks Masking a Problem

~~~ts
// Potentially valid: the business domain allows no completion date yet.
type Task = Readonly<{
  completedAt: Date | null;
}>;
~~~

The absence of **completedAt** is a meaningful **business domain state**. Conversely, a field **currentTaskForRender: Task | null** assigned right before **render()** and reset immediately afterward usually reflects an **algorithm's lifecycle**, not the task's state.

Do not use the count of **nulls** as the sole criterion; determine the **meaning of null** and **who owns the state transition**.

## 7. When Should Phased Fields Be Kept?

Some systems genuinely have multiple phases or state lasting longer than one call:

| Situation | Why the Field May Be Valid | Contract and Risks to Check |
| --- | --- | --- |
| **Job state machine** with queued/running/completed phases | State reflects externally observable progress | Valid transitions, retries, crash recovery, persistence |
| **Streaming parser** | Must retain buffer and position across multiple input chunks | Partial input, parse errors, reset, thread safety |
| **Intentional Builder** | Caller accumulates data across multiple calls before **build()** | Lifecycle documentation, validation, reuse, and idempotency |
| **Lazy cache** | Result is computed lazily and reused across multiple calls | Invalidation, data versioning, concurrency, and stale values |
| **UI component state** | Display state changes with interaction and is managed by a framework | Lifecycle, stale closures, source of truth |
| **Protocol session** | Handshake/negotiation state spans multiple messages | Phase transitions, timeouts, security, error handling |
| **ORM/framework transient field** | Field marked not to persist to the database, yet meaningful at runtime | Annotation meaning does not equate to the Temporary Field code smell |

In these cases, turn **phases and invariants into named concepts**. For instance, use **state: "queued" | "running" | "completed"** with validated transition methods, or separate **Unprepared/Prepared** types when the language and API suit it.

Do not convert all data to locals if consumers genuinely need to observe progress across calls or require crash recovery. **Temporary Field is a diagnostic signal, not a ban on state.**

## 8. Three Commonly Suitable Refactorings

### 8.1. Replace Field with Local Variable — When One Method Can Handle Itself

If a field serves only a single execution, does not need to be accessed by other methods, and has no identity contract, consider converting it to a local variable.

~~~ts
class InvoiceCalculator {
  private temporaryTaxVnd = 0;

  total(subtotalVnd: number): number {
    this.temporaryTaxVnd = Math.round(subtotalVnd * 0.08);
    return subtotalVnd + this.temporaryTaxVnd;
  }
}
~~~

A simple alternative within the scope of validated inputs:

~~~ts
class InvoiceCalculator {
  total(subtotalVnd: number): number {
    const taxVnd = Math.round(subtotalVnd * 0.08);
    return subtotalVnd + taxVnd;
  }
}
~~~

Here, the field existed solely to hold an intermediate result. Making it local clarifies that **taxVnd** belongs to **one calculation**, not to the instance. However, if external code accesses the field via reflection or subclassing, compatibility must be reviewed before changing it.

### 8.2. Extract Function with Explicit Inputs

If a helper uses two fields that only exist during calculation, pass the exact data rather than reading implicit state:

~~~ts
function formatRoute(
  zone: "CITY" | "REMOTE",
  express: boolean
): string {
  const route = zone === "CITY" ? "C" : "R";
  return "ZONE:" + route
    + "\nSERVICE:" + (express ? "E" : "S");
}
~~~

The **formatRoute** function can be understood, tested, and reused without calling **prepareRoute()** first. In practice, if extracting makes signatures too long, check responsibility: a domain-meaningful **Parameter Object** or a per-run **Method Object** may be better than passing dozens of values.

### 8.3. Extract Class / Method Object for a Complex Single Run

If an algorithm has multiple steps and needs to share several intermediate variables across steps, creating **a dedicated object per run** can be better than letting them live on a long-lived service:

~~~ts
type ReportInput = Readonly<{
  reportId: string;
  values: readonly number[];
}>;

class ReportBuildSession {
  private readonly lines: string[] = [];

  constructor(private readonly input: ReportInput) {}

  build(): string {
    this.appendHeader();
    this.appendValues();
    return this.lines.join("\n");
  }

  private appendHeader(): void {
    this.lines.push("REPORT:" + this.input.reportId);
  }

  private appendValues(): void {
    for (const value of this.input.values) {
      this.lines.push("VALUE:" + value);
    }
  }
}

export class ReportService {
  generate(input: ReportInput): string {
    return new ReportBuildSession(input).build();
  }
}
~~~

**ReportBuildSession** still has a mutable array, yet **its lifetime is bounded to a single generate() call** and it is not exported. This can be a good organization for multi-step logic; the goal is not to eliminate all mutation, but to place state at the **appropriate scope and owner**.

For a small problem like the shipping label in section 5, adding a session class introduces unnecessary overhead. Do not cure Temporary Field with **Premature Generalization** or an overly broad **Context Object**.

## 9. Reentrancy and Asynchronous Execution Make Risks Explicit

In an **async/await** environment, two calls on the same instance can interleave:

~~~ts
class ReportServiceUnsafe {
  private currentReportId: string | null = null;

  async generate(
    reportId: string,
    pause: () => Promise<void>
  ): Promise<string> {
    this.currentReportId = reportId;
    try {
      await pause();
      return "REPORT:" + this.currentReportId;
    } finally {
      this.currentReportId = null;
    }
  }
}
~~~

A sequence that can happen:

~~~text
Call A: currentReportId = "A"; await pause()
Call B: currentReportId = "B"; await pause()
Call A: resumes, reads "B" -> returns REPORT:B
Call A: finally, sets null
Call B: resumes, may read null -> returns REPORT:null
~~~

This is an **interleaving bug on shared state**. Two CPUs do not need to execute the exact same instruction simultaneously; interleaving across **await** points is enough to cause corruption.

Fix when reportId belongs to each call:

~~~ts
class ReportService {
  async generate(
    reportId: string,
    pause: () => Promise<void>
  ): Promise<string> {
    await pause();
    return "REPORT:" + reportId;
  }
}
~~~

The two calls now keep **separate reportIds**. However, this can be a **bug fix** for concurrent call behavior, not necessarily a pure refactoring relative to all actual legacy behavior. Write a reproduction test, determine the concurrency contract, and handle it through the appropriate change process.

### Even Without await, Check Callbacks and Reentrancy

A synchronous callback can call back into the same instance before the previous operation finishes. If the code keeps **currentRequest** in a field and the callback triggers a nested call, the state can be overwritten before the outer method finishes using it.

Pay special attention to **user-supplied hooks**, observers, event listeners, plugins, custom formatters, and callbacks that can execute arbitrary code. Never conclude "it's synchronous so there's definitely no reentrancy risk" if there is a path calling outward and back in.

## 10. Preserving Behavior When Removing Temporary Fields

A **refactoring** is considered behavior-preserving only within a defined contract. Cleaning up temporary state while altering results, errors, or execution order may constitute a business change, not mere code cleanup.

| Aspect | Question to Verify | Risk When Replacing Field with Local |
| --- | --- | --- |
| **Public API** | Are constructors, methods, parameters, and return types preserved? | Turning a multi-step flow into a different function breaks old callers |
| **Values and formatting** | Are results, units, thresholds, line order, and rounding preserved? | Changing result construction order |
| **Errors** | Are exception types, validation order, and messages part of the contract? | Dropping a fallback or shifting when an error is thrown |
| **Side effects** | Are there DB writes, events, logs, caches, or callbacks? | Extracting helpers changes execution order or invocation counts |
| **Cleanup** | Did the old field need resetting to release resources, locks, or observers? | Blindly removing finally when it still contains actions beyond resetting temporary state |
| **Lifecycle** | Was the field actually cached/reused? | Recomputing every time alters performance, identity, or policy |
| **Extensibility** | Do subclasses/plugins/reflection access fields or helpers? | Removing extension points consumers rely on |
| **Concurrency** | Are multiple calls allowed to run concurrently? | Changing state may fix a bug, requiring separate tests and description |

In the label example, **finally** only reset three private fields. If real code also calls **releaseLock()**, **closeStream()**, or **recordAudit()** inside finally, moving variables to locals **does not permit removing those effects**. Every statement and error path must be analyzed.

### Which Tests Help Verify?

- **Baseline/characterization tests:** capture existing legacy system behavior, including cases without clear specifications.
- **Contract tests:** verify inputs, outputs, errors, and formatting that callers rely on.
- **Sequence tests:** invoke multiple times on the same instance, checking that previous call data does not bleed through.
- **Failure-path tests:** intentionally inject mid-operation failures to verify cleanup, propagated errors, and post-error state.
- **Reentrancy/interleaving tests:** needed when callbacks, events, or await exist; standard tests may never hit this failure path.
- **Integration tests:** needed when fields involve databases, files, networks, framework lifecycles, or plugins outside the repository.

Do not rely solely on coverage to conclude all invalid states are eliminated: **100% line coverage does not prove every call order or all equivalent states**.

## 11. Step-by-Step Diagnosis and Refactoring Workflow

### Step 1 — Identify the Suspect Field and Reason for Suspicion

State explicitly: "Field **currentReportId** is only assigned in **generate**, while other methods read it based on order; the instance is reused across multiple requests." Do not just write "has many nulls".

### Step 2 — Diagram the Instance Lifecycle and Operation Phases

Mark the constructor, when fields are assigned, reading methods, cleanup, exceptions, callbacks, awaits, reuse mechanisms, and DI scope. Distinguish **request/job data**, **domain object data**, and stable configuration.

### Step 3 — Build a Read/Write and Invariant Table

Example:

| Field | Initialized | Assigned When | Read At | Cleaned Up When | Invariant |
| --- | --- | --- | --- | --- | --- |
| **activeOrderId** | null | Start of **generate()** | **appendHeader()** | **finally** | Has value during building |
| **activeRouteCode** | null | Start of **generate()** | **appendRouting()** | **finally** | "C" or "R" during building |
| **lineBuffer** | null | Start of **generate()** | Both helpers, end of generate | **finally** | Dedicated array for one label build |

If all fields are always used by **one** operation and have no requirement to be shared across calls, that is evidence supporting narrowing their lifetime.

### Step 4 — Form a Hypothesis and Seek Counter-Evidence

Hypothesis: the fields are intermediate variables of **generate()**, not object state. Look for what could refute this: a public method reading a field after generate, a subclass overriding a helper, a plugin reading metadata, a callback relying on buffer identity, or a cache needing previous results.

### Step 5 — Record Baseline According to Contract

Test outputs, errors, ordering, edge cases, sequential calls, and important side effects. If there is a concurrency contract, add appropriate tests; do not conflate fixing a concurrency bug with a purely structural step.

### Step 6 — Choose the Smallest Appropriate Change

- Variable used only within one method → **local variable**.
- Helper needing a few values → **pass explicit parameters**, Extract Function when suitable.
- Multiple steps sharing a group of per-run state → consider **Method Object/Extract Class** with its own lifetime.
- Phases with business meaning that must be observed → keep an explicitly modeled **state machine**.
- Field storing a valid cache → inspect **lazy initialization**, invalidation, and lifetime; do not delete by smell name.

### Step 7 — Read Back and Review Design Impact

After each change, inspect the diff to ensure it did not add meaningless parameters, create a large context, alter public methods, or delete important cleanup. Run appropriate tests in the real project. Measure whether readers still have to know field preparation order to understand methods.

### Step 8 — Evaluate Practical Benefit

The goal is **fewer possible invalid states, fewer hidden dependencies, clearer ownership, and safer changes**. If three fields are replaced by a shared **GlobalBuildContext** object, the problem may remain intact.

## 12. Tools and Metrics: Supporting Evidence, Not a Substitute for Domain Understanding

In a TypeScript project, searching for nullable fields, assignments, and parameterless helpers can generate a candidate list. **Illustrative** search commands, not execution results:

~~~bash
rg -n "current[A-Z]|temporary|isInitialized" src
rg -n "finally|= null|reset" src
rg -n "prepare|build|render" src
~~~

Depending on project syntax and conventions, these patterns can return many unrelated matches. Check **Find References**, call graphs, constructors, lifecycle methods, and framework annotations. Field names or assignment counts do not prove a code smell.

| Evidence / Metric | What It May Suggest | Limitation |
| --- | --- | --- |
| Time a field actually holds a value | Field lives only during a narrow phase of the instance | Hard to measure automatically; rare states may still be valid |
| Number of methods reading/writing a temporary field group | Coupling between steps | May be a legitimate state machine |
| Number of **field === null** guards | Many places must know the initialization phase | Necessary boundary guards are not automatically bugs |
| Order-dependent tests | Temporal coupling and leaking state | May be caused by test setup or other resources |
| Stale data bugs after exceptions | Insufficient cleanup or improper instance reuse | Need to reproduce error path and define policy |
| Number of concurrent/reentrant call paths | Potential interleaving of temporary state | Not every path is allowed to run concurrently |
| Time to understand a change | Actual maintenance cost | Affected by requirement difficulty and team experience |
| Memory/allocation after Extract Class | Per-run object allocation cost | Does not reflect gains in correctness and modifiability |

**Do not optimize for "0 nullable fields".** An application may need **not-yet-loaded**, **failed**, or **completed** states. Conversely, a class with no nulls that keeps a mutable **lastRequest** in a singleton can still suffer the same lifecycle problem.

## 13. Common Pitfalls

**Deleting fields without checking who uses them.** A field private in TypeScript can still be accessed at runtime by reflection/frameworks in certain systems. Verify library or framework contracts before removing.

**Deleting cleanup inside finally altogether.** It may also release resources, roll back, unlock, audit, or wipe sensitive data; never remove out of habit.

**Turning a two-step API into a one-step API without supporting legacy callers.** If **prepare() → execute()** is a public contract, forcing all callers onto **execute(input)** immediately can break compatibility. A facade/deprecation or migration may be needed.

**Creating a global parameter bag to hold old fields.** A **RequestContext** stored in a singleton and passed through helpers does not fix improper scope sharing.

**Creating too many session classes for small operations.** Extract Class carries comprehension and allocation costs; if a few local variables are clear enough, prefer the simpler approach.

**Testing only data after success.** Temporary Fields typically fail on exception paths, retries, callbacks, reuse, and concurrency; test cases matching the contract.

**Assuming nullable equals Temporary Field.** Optional fields or valid workflow states should not be removed because of a linter metric.

**Assuming removing mutable fields makes code concurrency-safe.** Race conditions can still exist in databases or caches; transactions or atomic updates are needed when read–modify–write spans multiple actors.

## 14. Practice Scenarios

### Scenario A — PDF Generator Holding Buffers in Service

A **PdfExporter** registered as a singleton has fields **currentDocument**, **currentPage**, and **buffer**. Every **export(input)** call assigns the three fields, calls **appendHeader()**, **appendPages()**, and then resets them.

**Question:** Which fields might belong only to a single export? What would you check before moving them to locals or a separate session?

**Hint:** Inspect read/write paths, callbacks, async processing, mid-step errors, cleanup order, and whether any consumer relies on state between calls. If all serve only a single export, using locals or a per-run **ExportSession** can reduce hidden dependencies.

### Scenario B — Fields Existing Only While a Job Is Running

A **BackgroundJob** has **startedAt: Date | null**, **finishedAt: Date | null**, and **status: queued/running/done**. A dashboard needs to read progress across multiple requests.

**Question:** Is this necessarily a Temporary Field?

**Hint:** Not necessarily. The fields can be valid business state of a job with a real lifecycle. Transitions should be modeled, defining valid states and crash/retry handling. Removing all fields in favor of locals would break the dashboard's ability to observe progress.

### Scenario C — Prepare and Execute Call Sequence

A public library lets consumers call **prepare(order)**, then **execute()**. A reviewer wants to merge into **execute(order)** and remove **prepare** immediately.

**Question:** What makes this no longer a purely internal refactoring?

**Hint:** Both methods are public API; callers may rely on the interval between them, retry mechanisms, or hook points. Changing signatures/lifecycles requires a consumer inventory, contract tests, and a compatibility plan, potentially keeping a temporary facade.

### Scenario D — Concurrent Calls on the Same Instance

A **ReportServiceUnsafe** uses **currentReportId** and **await fetchData()** before reading the field again. Two calls with different IDs run interleaved.

**Question:** Why is resetting the field in **try/finally** still insufficient? What is the root-cause fix?

**Hint:** **finally** only guarantees cleanup for each call, without preventing the other call from overwriting the field while awaiting. Per-request data must be kept in locals/per-call context, or coordinated appropriately if state is genuinely shared.

### Scenario E — Reused Computed Cache

A **TaxPolicy** keeps a **cachedRules** field initialized only on the first call. Thousands of subsequent calls reuse the result and configuration rarely changes.

**Question:** Should the field be deleted because it starts as null?

**Hint:** Insufficient evidence. This may be a valid **lazy cache**, unlike an intermediate variable of a single call. Check scope, recomputation cost, invalidation, versioning, thread safety, and the cache contract.

### Scenario F — Session Object Still Shared

A team creates **ReportBuildContext** to replace temporary fields in a service, yet keeps that context in a singleton and mutates it from every request.

**Question:** Has the refactoring resolved Temporary Field?

**Hint:** Probably not. Renaming and moving fields to another object does not change lifetime or ownership. A **fresh context per execution** is needed, or an intentionally shared state machine with proper synchronization.

## 15. Checklist Before Addressing a Temporary Field

1. **Meaning:** Does the field represent a true property of the object or only an intermediate result of an operation?
2. **Lifetime:** When is it assigned, when read, and where reset? Across how many phases does the field lack a value?
3. **Ownership:** Does the data belong to the instance, request, job, or a shorter-lived processing session?
4. **Invariants:** Are any field combinations invalid? Do any methods only work after other fields are initialized?
5. **Callers:** Do public APIs, subclasses, reflection, plugins, or frameworks use the field/helper in ways invisible to the call graph?
6. **Side effects:** Do creation and cleanup steps involve I/O, exceptions, auditing, locks, or transactions?
7. **Concurrency:** Are there **awaits**, callbacks, or reentrant calls on the same instance? What scope does the instance belong to?
8. **Contract:** Are outputs, ordering, exceptions, instance reusability, and data formats preserved?
9. **Smallest solution:** Are local variables, Extract Function, a per-run Method Object, or an explicit state machine the right choice?
10. **Testing:** Are there tests for inputs/outputs, errors, consecutive calls, resets, reentrancy, or interleaving when needed?
11. **Cost:** Does it unnecessarily increase parameter lists, forwarding layers, allocations, or coupling?
12. **Change classification:** If fixing a concurrency bug or changing an API, has that been separated from behavior-preserving refactoring?

## Key Takeaways

- **Temporary Field indicates a field is meaningful only in certain phases**, often when single-calculation data is placed in a longer-than-needed lifetime.
- **Order dependencies, null guards, and inter-call cleanup** are signals to investigate, though insufficient to conclude without understanding state machines and contracts.
- **Moving per-execution data to locals, explicit parameters, or properly scoped session objects** typically reduces hidden state; eliminating all state is not required.
- **Preserve APIs, outputs, errors, and side effects during refactoring.** Callbacks, awaits, and concurrency scenarios may require dedicated bug fixes with separate tests.
- **Decide using context, tests, and maintenance evidence**: valid nullable fields, intentional caches, or multi-phase workflows should not be deleted mechanically just because they resemble Temporary Field.
