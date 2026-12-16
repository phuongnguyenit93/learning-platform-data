# Distinguishing Valid Optional Data from Operation-Only State

## Lesson Objectives

In the **Temporary Field** chapter, a code smell occurs when an object holds fields **that are meaningful only during a brief stretch of processing**, such as intermediate variables of a calculation, yet lets them persist in the object's state. Most of the time those fields are empty, uninitialized, or hold results from a previous call. Readers must also figure out "when is this field used?" and "who assigned it?" before trusting a method's output.

However, **not every field that can be `null` or `undefined` is a Temporary Field**. Some data appears only after a business process enters a particular state: a tracking number after handing off to a carrier, a confirmation timestamp after successful enrollment, or a cancellation reason only when an order is cancelled. Those fields can be valid parts of a **lifecycle state model**.

This lesson focuses on the ability to **distinguish valid optional data from state serving only one operation**, within the context of learning to identify code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery. The goal is to detect risks around state ownership, verify using call flows, tests, and metrics, and select an appropriate refactoring instead of mechanically removing every nullable field.

After this lesson, you will be able to:

- Distinguish **optional business state**, **intermediate computation state**, **intentional caches**, and **in-progress workflow state**.
- Spot fields written/read only within one operation, left behind after the operation ends, or dependent on method call order.
- Explain why Temporary Field can create **ambiguous invariants, invalid states, instance-reuse bugs, and async interleaving errors**.
- Choose among **local variables**, **Extract Function**, **Introduce Parameter Object**, **Extract Class/Method Object**, state machines, or keeping the field for business reasons.
- Write tests for pre/post-operation states, repeated calls, mid-way failures, concurrency, and persistence/serialization compatibility.
- Make decisions grounded in **evidence of lifecycle and ownership**, rather than just field counts or `null` ratios.

## 1. What Is a Temporary Field?

Imagine a quote-calculation class with three fields:

```ts
class QuoteCalculator {
  private workingBaseFeeVnd: number | null = null;
  private workingDiscountVnd: number | null = null;
  private workingTotalVnd: number | null = null;

  // Calculation methods assign these three fields as needed.
}
```

The `working...` prefix suggests three values existing only during **one quote calculation**. If the instance remains alive after that calculation, they retain old values unless reset. If another calculation begins, the fields are overwritten. If a method is called before calculation, values may be `null`.

This is a **Temporary Field candidate** when the following conditions hold together:

1. The field is **not long-term business state** that the object needs to own.
2. The value is needed only during **a single operation or short workflow**.
3. Outside that operation, the field typically has no meaning or should not be read.
4. Methods must implicitly rely on **the order of initialization, calculation, and cleanup**.
5. Keeping it on the object increases coupling and the chance of invalid states.

Not all signs must appear together. For example, a field set only in the constructor and used across multiple methods can be quite reasonable if the instance **represents that calculation itself**, rather than a long-lived service.

### Distinguishing from Similar Kinds of Data

| Data Kind | Example | Role | Preliminary Conclusion |
| --- | --- | --- | --- |
| **Suspect Temporary Field** | `workingDiscountVnd` used only while `calculateQuote()` runs | Intermediate variable of one operation | Consider local variable or per-call context |
| **Optional business field** | `trackingNumber` absent before shipping | Data belonging to delivery lifecycle | Potentially valid |
| **Conditional domain state** | `confirmedAtUtcMs` appears only after confirmation | Invariant tied to business state | Potentially valid, guard transitions |
| **Managed cache** | `cachedRates` with version/TTL | Optimize computation or I/O | Potentially valid if ownership/invalidation exists |
| **Single-use processor state** | `Tokenizer.position` during one parse | State of the parsing session itself | Potentially valid if lifecycle is clear |
| **On-demand derived value** | `totalVnd` from existing items | Derived data | Can use getter/pure function if appropriate |

**Key criterion:** Is the value **part of the object's meaning and lifecycle**, or simply **a method's scratchpad** placed on the object for implementation convenience?

## 2. Why Nullable Fields Are Not Code Smells by Default

A delivery order can exist before receiving a tracking number:

```ts
type Delivery = Readonly<{
  id: string;
  status: "CREATED" | "SHIPPED";
  trackingNumber: string | null;
}>;
```

In the `CREATED` state, `trackingNumber = null` is completely normal. Once the order is handed over, a tracking number can appear and needs to be persisted, displayed, queried, or used for lookup.

**This field is not an intermediate variable of a function**, but a meaningful fact in the delivery lifecycle. The real issue to analyze is the **invariant between `status` and `trackingNumber`**.

For example, if business rules require:

- `CREATED`: no tracking number yet.
- `SHIPPED`: must have a non-empty tracking number.

This can be expressed via a **discriminated union**:

```ts
type DeliveryState =
  | Readonly<{
      status: "CREATED";
      trackingNumber: null;
    }>
  | Readonly<{
      status: "SHIPPED";
      trackingNumber: string;
      shippedAtUtcMs: number;
    }>;
```

This helps TypeScript represent the two valid states. However, **static types do not replace runtime validation** for data arriving from databases, JSON, or other systems; moreover, `string` still permits empty strings without an appropriate check.

### Three Questions to Evaluate Optional Fields

1. **Does missingness carry business meaning?** E.g., an unshipped order does not yet have tracking.
2. **Is the value used outside a single operation?** E.g., stored in DB, returned in APIs, and used for tracing.
3. **Is there a state boundary defining when the value must exist?** E.g., transitioning to `SHIPPED` requires valid tracking.

If the answers show the field belongs to the **business lifecycle**, there is no reason to call it a Temporary Field merely because it is nullable.

## 3. Diagnostic Matrix: "Temporary" in What Sense?

In code reviews, the word "temporary" can refer to **at least three kinds of duration**:

| Kind | Example | Validity Depends On |
| --- | --- | --- |
| **Temporary within a calculation** | Subtotal, discount, fee computed in `previewQuote()` | Does it genuinely need to exist after the method? |
| **Temporary within a multi-step workflow** | Incomplete upload, in-flight transaction | Is the workflow modeled as its own entity/operation with valid states? |
| **Optional within a business lifecycle** | `approvedAt`, `cancelledReason` | Are current state and transition rules explicit? |

Do not conflate these three kinds. A long-running workflow may need to persist progress to recover from failures or restarts. Removing a field because "it is only used during processing" can strip the system of resume, retry, or audit capabilities.

A better signal is to ask: **"How long does the value exist, who uses it, and if the object is called again or loses its original data source, does it still mean anything?"**

## 4. Running Example: Course Fee Quote Keeping Temporary State on Service

Suppose an online learning platform has a service generating fee previews:

- A course has a base tuition fee in integer VND.
- `PREMIUM` learners receive a **10%** discount in the example.
- `STANDARD` learners receive no discount.
- The discount is rounded via `Math.round` per the illustrative policy.
- The service must record that the user requested a quote preview via an asynchronous operation.

These rules exist solely to illustrate the code smell; they are **not a standard tuition policy**. Inputs are assumed to be validated at the boundary.

### 4.1. Design with Temporary Fields

```ts
type MembershipTier = "STANDARD" | "PREMIUM";

type QuoteInput = Readonly<{
  courseFeeVnd: number;
  membershipTier: MembershipTier;
}>;

type Quote = Readonly<{
  baseFeeVnd: number;
  discountVnd: number;
  totalVnd: number;
}>;

interface QuoteAudit {
  recordRequest(courseFeeVnd: number): Promise<void>;
}

class CourseQuoteService {
  private workingBaseFeeVnd: number | null = null;
  private workingDiscountVnd: number | null = null;

  constructor(private readonly audit: QuoteAudit) {}

  async preview(input: QuoteInput): Promise<Quote> {
    this.workingBaseFeeVnd = input.courseFeeVnd;
    this.workingDiscountVnd =
      input.membershipTier === "PREMIUM"
        ? Math.round(input.courseFeeVnd * 0.10)
        : 0;

    await this.audit.recordRequest(input.courseFeeVnd);

    if (
      this.workingBaseFeeVnd === null
      || this.workingDiscountVnd === null
    ) {
      throw new Error("QUOTE_NOT_READY");
    }

    return {
      baseFeeVnd: this.workingBaseFeeVnd,
      discountVnd: this.workingDiscountVnd,
      totalVnd:
        this.workingBaseFeeVnd - this.workingDiscountVnd
    };
  }
}
```

Suppose `CourseQuoteService` is registered as a **singleton** or an instance reused across multiple calls. Then:

- Both `working...` fields are **instance-wide state**, no longer private to `preview()`.
- After a successful preview, they retain the last run's values.
- If `recordRequest()` fails, the object still holds the partially written state.
- When two requests call `preview()` concurrently and interleave at `await`, the later call can overwrite the earlier call's data.
- The `null` checks are handling state produced by **code organization**, rather than a named business state.

Worth noting: if a **new service instance** is created per preview, the chance of requests corrupting each other drops, yet the two fields can still be unnecessary intermediate state. **Scope and lifecycle determine the level of risk.**

### 4.2. Interleaving Schedule Causing Bugs

Suppose A requests a quote for 100,000 VND, tier PREMIUM; B requests 200,000 VND, tier STANDARD.

| Time | Request A | Request B | Service Fields |
| --- | --- | --- | --- |
| t1 | Write base = 100,000, discount = 10,000 | — | A |
| t2 | Await `audit.recordRequest` | — | A |
| t3 | — | Write base = 200,000, discount = 0 | B |
| t4 | — | Await audit | B |
| t5 | Audit A completes, read shared fields | Still waiting | **B** |
| t6 | A receives wrong quote: 200,000 VND | — | B |

Because JavaScript async execution can **interleave across `await`**, two CPU threads mutating the same variable simultaneously are not required for bugs to appear. Values on the object are altered while a call is suspended.

```mermaid
sequenceDiagram
    participant A as Preview A (PREMIUM)
    participant S as Shared CourseQuoteService
    participant B as Preview B (STANDARD)
    A->>S: Write 100,000 / 10,000
    A-->>A: await audit(A)
    B->>S: Write 200,000 / 0
    B-->>B: await audit(B)
    A->>S: Read working fields
    S-->>A: 200,000 / 0 (wrong)
```

**The core bug is not nullable fields.** The bug is **per-calculation scratch memory sitting on a shared object**.

## 5. Smallest Fix: Use Per-Call Local Variables

If values exist only to produce a quote during a single `preview` call, there is no need to store them on the instance:

```ts
class CourseQuoteService {
  constructor(private readonly audit: QuoteAudit) {}

  async preview(input: QuoteInput): Promise<Quote> {
    const baseFeeVnd = input.courseFeeVnd;
    const discountVnd =
      input.membershipTier === "PREMIUM"
        ? Math.round(baseFeeVnd * 0.10)
        : 0;

    await this.audit.recordRequest(baseFeeVnd);

    return {
      baseFeeVnd,
      discountVnd,
      totalVnd: baseFeeVnd - discountVnd
    };
  }
}
```

Here, `baseFeeVnd` and `discountVnd` are **local variables per call**. When request B starts, it cannot overwrite request A's two local variables. They remain alive across `await` within the active call's scope without being shared via singleton fields.

### Before/After Comparison

| Criterion | Temporary Fields on Service | Local Variables |
| --- | --- | --- |
| Data scope | Lives with instance | Lives with call |
| Overwritten by another call | Can happen | Not via these variables |
| "Uncalculated" state on object | Yes | No |
| Needs `null` reset between calls | Possibly | No |
| Intermediate calc data exposed to other methods | Possibly | No |
| Isolated calculation testability | Needs service unless extracted | Can extract pure function |
| Remaining caveats | Concurrency, stale state, partial errors | Still must consider mutable inputs and actual side effects |

The fix preserves the order **calculate fee first → record audit → return quote** from the example. However, if the existing system has another method reading `workingDiscountVnd` as part of a contract, deleting the field will affect that method. **Before deleting, find all readers/writers and confirm actual responsibilities.**

## 6. Pure Functions Can Be Extracted Further If Logic Grows

As calculation complexity increases, **Extract Function** helps name rules without needing temporary fields.

```ts
function calculateCourseQuote(input: QuoteInput): Quote {
  const baseFeeVnd = input.courseFeeVnd;
  const discountVnd =
    input.membershipTier === "PREMIUM"
      ? Math.round(baseFeeVnd * 0.10)
      : 0;

  return {
    baseFeeVnd,
    discountVnd,
    totalVnd: baseFeeVnd - discountVnd
  };
}

class CourseQuoteService {
  constructor(private readonly audit: QuoteAudit) {}

  async preview(input: QuoteInput): Promise<Quote> {
    const quote = calculateCourseQuote(input);
    await this.audit.recordRequest(input.courseFeeVnd);
    return quote;
  }
}
```

The `calculateCourseQuote` function knows nothing about audits, DBs, or instances; it accepts exact data and returns a result. If currency units, rounding, effective dates, or policy versions are more complex, represent them in the appropriate input/policy contract.

**Extracting a function just because there are two local variables is unnecessary.** When logic is very small, `preview` using locals directly can be clearer. `Extract Function` helps when a part has its own responsibility, is legitimately reused, or needs dedicated tests.

### Boundary Between Refactoring and Business Changes

If legacy code accepted `courseFeeVnd = -1`, adding validation to reject negative numbers is a **behavior change**, even if the new validation is business-correct. Lock down current behavior, confirm requirements, and separate fixing validation from moving where data is stored.

## 7. Testing Interleaving Conditions and Repeated Calls

A test running a single request will struggle to detect temporary field bugs. Create **two calls sharing one service** and actively control when the audit completes.

### 7.1. Test Simulating Interleaving

```ts
// Jest/Vitest-style pseudocode.
function deferred() {
  let resolve!: () => void;
  const promise = new Promise<void>(r => {
    resolve = r;
  });
  return { promise, resolve };
}

test("two previews do not overwrite each other's data", async () => {
  const auditA = deferred();
  const auditB = deferred();
  let calls = 0;

  const audit: QuoteAudit = {
    recordRequest() {
      calls++;
      return calls === 1 ? auditA.promise : auditB.promise;
    }
  };
  const service = new CourseQuoteService(audit);

  const resultA = service.preview({
    courseFeeVnd: 100_000,
    membershipTier: "PREMIUM"
  });
  const resultB = service.preview({
    courseFeeVnd: 200_000,
    membershipTier: "STANDARD"
  });

  auditA.resolve();
  const quoteA = await resultA;
  auditB.resolve();
  const quoteB = await resultB;

  expect(quoteA).toEqual({
    baseFeeVnd: 100_000,
    discountVnd: 10_000,
    totalVnd: 90_000
  });
  expect(quoteB).toEqual({
    baseFeeVnd: 200_000,
    discountVnd: 0,
    totalVnd: 200_000
  });
});
```

This test is written for the **local-state service version** in section 5. If run against the temporary-field version in section 4, request A can return B's quote and fail the test. Neither real audit nor real payment services are called in this unit test; they have been replaced with controllable fakes.

Tests should cover additional scenarios if the contract requires them:

- Two **sequential** previews with different inputs, ensuring no stale values remain.
- B completing its audit **before** A, then reversing the order.
- Audit A **rejecting its Promise**; preview B still calculates properly without leftover state from A.
- Inputs at rounding boundaries and valid large values.
- If the service is registered as a singleton, test that exact scope rather than instantiating a fresh one per call.
- If other components depend on the quote, verify the **result return contract** and integration path.

### 7.2. Do Not Judge by Passing Tests Alone

If pre-refactoring tests always construct a new instance per request, they can **mask risks** encountered in real runtime. When writing tests, simulate the object's true lifecycle in the system: singleton, per-request, per-session, or per-operation.

## 8. Inspect Both Field Read/Write Sites and Existence Timing

A simple matrix helps analyze Temporary Field candidates:

| Candidate Field | Where Written? | Where Read? | Meaningful After Operation? | Hypothesis |
| --- | --- | --- | --- | --- |
| `workingBaseFeeVnd` | `preview()` | `preview()` after `await` | No | Local variable |
| `workingDiscountVnd` | `preview()` | `preview()` after `await` | No | Local variable |
| `quoteStatus` | Multiple steps of a resumable job | Progress-tracking API | Yes | Valid workflow state |
| `confirmedAtUtcMs` | When enrollment is confirmed | Reports, API, audit | Yes | Lifecycle data |
| `cachedPolicyVersion` | When loading policy | Multiple versioned calculations | Possibly | Intentional cache if rules are clear |
| `lastErrorMessage` | During error handling | Status UI or logging only? | Unclear | Needs verification |

Use **Find References** to check assignments, getters, serialization, ORM mappings, mutually calling methods, and event handlers. Distinguish:

- Field read **within the exact same method**.
- Field read **after another method has run**, having an implicit precondition.
- Field read **in another request or over a long duration**, meaning it has become shared state.
- Whether the field enters **JSON, DB, or events**. If so, it is not necessarily just an internal temporary variable.

A field can be read across multiple methods and still be a Temporary Field if those methods are merely **implementation steps of a single operation**. Conversely, a field read in only one method can still be valid business data if that value needs to be persisted and queried later.

## 9. Sign: "Must Call Method A Before Method B"

A code smell related to Temporary Field is **temporal coupling**: method B runs properly only if method A has set up a group of intermediate fields.

```ts
class EnrollmentFeeBuilder {
  private currentSubtotalVnd: number | null = null;

  prepare(subtotalVnd: number): void {
    this.currentSubtotalVnd = subtotalVnd;
  }

  result(): number {
    if (this.currentSubtotalVnd === null) {
      throw new Error("MUST_PREPARE_FIRST");
    }
    return this.currentSubtotalVnd;
  }
}
```

The `prepare()` → `result()` API forces callers to remember an order. If this is simply a calculation, a `calculate(subtotalVnd)` function returning the result directly is easier to understand and harder to misuse.

However, do not automatically dismiss every **stateful builder** as wrong. A builder for constructing complex documents, a parser tracking read positions, or a long-lived upload session can have real distinct phases. The question is whether **the lifecycle is designed as an intentional concept** and tested.

### Business State with Explicit Phases

```ts
type UploadState =
  | Readonly<{ kind: "CREATED"; uploadedBytes: 0 }>
  | Readonly<{ kind: "UPLOADING"; uploadedBytes: number }>
  | Readonly<{
      kind: "COMPLETED";
      uploadedBytes: number;
      completedAtUtcMs: number;
    }>;
```

This models the state of an **upload process**, not a meaningless scratchpad. Still, union types do not enforce runtime invariants like `uploadedBytes >= 0`; validation and appropriate state-transition mechanisms are needed.

**Do not equate "value exists only during one phase" with "temporary field that must be deleted".** If that phase is part of the object's contract, the state can be completely valid.

## 10. When to Use Extract Class or Method Object

In a long algorithm with many intermediate variables, passing ten variables through helpers can make code hard to read:

```ts
function calculateQuote(input: QuoteInput): Quote {
  const baseFeeVnd = input.courseFeeVnd;
  const discountVnd = /* ... */;
  const totalVnd = /* ... */;
  // Possibly many more steps.
  return { baseFeeVnd, discountVnd, totalVnd };
}
```

If splitting into meaningful steps is necessary, one can create an **object existing solely within the scope of one calculation**:

```ts
class QuoteCalculation {
  constructor(private readonly input: QuoteInput) {}

  calculate(): Quote {
    const baseFeeVnd = this.input.courseFeeVnd;
    const discountVnd =
      this.input.membershipTier === "PREMIUM"
        ? Math.round(baseFeeVnd * 0.10)
        : 0;

    return {
      baseFeeVnd,
      discountVnd,
      totalVnd: baseFeeVnd - discountVnd
    };
  }
}

function calculateQuote(input: QuoteInput): Quote {
  return new QuoteCalculation(input).calculate();
}
```

`QuoteCalculation` is created **fresh per call** and is not a singleton. In this simple example, it brings no clear benefit over a pure function; consider it only when there are multiple steps, meaningful intermediate data, or a need to break an algorithm into internal methods.

### Choosing the Right Form

| Situation | Usually Reasonable Approach | What to Consider |
| --- | --- | --- |
| 2–3 values used only in one method | **Local variables** | Do not create a class just for temporary storage |
| Multiple shared calculation methods for a single call | **Pure functions + parameter object** | Meaningful parameters, avoid God Context |
| Multi-step algorithm with intermediate data having single-calculation lifecycle | **Method Object / Extract Class per operation** | Do not reuse instances across requests unless safe |
| Data derived from other fields cheaply | **Replace Temp with Query** or pure getter | Do not repeat unnecessary I/O or heavy calculations |
| Value is a finalized result needing persistence | **Persisted domain state/snapshot** | Do not recompute using current policy if historical data must stay intact |
| Value is an expensive cache needing reuse | **Cache with owner/invalidation** | TTL, version, scope, concurrency |
| Value exists only in one business state | **Valid optional/union state** | Validation, transitions, persistence |

There is no single mandatory technique for every Temporary Field. **Find the data's proper lifecycle before choosing the code structure.**

## 11. Avoid "Fixing" Temporary Field by Creating Global Data

A misguided reaction is converting temporary fields into module-level variables so every method can access them:

```ts
let currentQuoteDiscountVnd = 0;

function setDiscount(value: number): void {
  currentQuoteDiscountVnd = value;
}

function readDiscount(): number {
  return currentQuoteDiscountVnd;
}
```

This **widens the sharing scope**, making the risk even greater: state can be written from many places and belongs to no specific request. It relates directly to the **Global Data** smell.

Similarly, replacing fields with a singleton `QuoteContextService` having `setCurrentQuote(...)` does not solve the problem if all requests still update the same "current" state.

Principle: **narrow lifetime and ownership down to the right operation**, rather than merely moving where data is stored.

## 12. Be Careful with Caches, Memoization, and Lazy Initialization

A field assigned only when a method is called for the first time may be a **legitimately designed cache**, not a pointless Temporary Field:

```ts
class CourseCatalog {
  private cachedCourseIds: readonly string[] | null = null;

  constructor(private readonly sourceIds: readonly string[]) {}

  getCourseIds(): readonly string[] {
    if (this.cachedCourseIds === null) {
      this.cachedCourseIds = [...this.sourceIds].sort();
    }
    return this.cachedCourseIds;
  }
}
```

Here `cachedCourseIds` aims to **avoid re-running sorting**, lives with the object, and is used across multiple calls. One cannot conclude it is a Temporary Field solely because it starts as `null`.

However, check:

- Can `sourceIds` be mutated externally after construction? `readonly string[]` is a type constraint and does not guarantee runtime immutability.
- If the data source changes, is the cache invalidated or versioned?
- Can callers receive the cached array and mutate it through an unsafe reference?
- Is the cost of caching worth it compared to recomputing?
- Do multiple requests/tenants with differing permissions share the same instance?

**A cache with clear intent and an invalidation policy differs from a forgotten intermediate variable.** Still, a cache lacking ownership or stale-data handling can introduce other bugs.

## 13. Impact on Constructors, Setters, and Valid States

A suspicious design has a constructor routinely creating objects with unused fields:

```ts
class EnrollmentAnalyzer {
  private currentDiscountVnd: number | null = null;
  private currentTaxVnd: number | null = null;
  private currentTotalVnd: number | null = null;

  constructor(readonly enrollmentId: string) {}
}
```

To understand the object, readers must know:

- Before running the calculation, must all three fields be `null`?
- Afterward, are all three always assigned?
- Can a mid-way failure leave **some fields assigned and others unassigned**?
- Must they be reset on a second call?
- Which setters cause them to diverge?
- Could any serializer/ORM accidentally persist those temporary states?

If `EnrollmentAnalyzer` is actually just a **calculation service**, most of that state does not belong on the object; it can move to locals or a per-operation context. Yet if the object is an **analysis draft persisted for the user to resume**, verify whether those values are real data of a stateful workflow.

### Documenting Invariants Clearly

| Design | Invariant to Protect |
| --- | --- |
| Stateless service | Retains no state from previous calls |
| Enrollment entity | Status and confirmed timestamp/amount stay consistent |
| Long-running workflow | Transitions only between valid phases; resumable |
| Cache | Cache matches version and invalidates on time |
| Per-operation Method Object | Each instance binds to one calculation and is not unexpectedly shared |

Not every nullable state needs to be replaced by multiple subclasses. A **discriminated union** or clearly named operation sometimes suffices; sometimes a nullable object with explicit validation and tests fits the existing ORM better.

## 14. Distinguishing "Used Only Sometimes" from "Serving Only One Operation"

Two fields can both be `null` 90% of the time yet differ fundamentally:

| Field | When Value Is Absent | When Value Is Present | Subsequent Role |
| --- | --- | --- | --- |
| `confirmedAtUtcMs` | Enrollment unconfirmed | When confirmed | Persisted and queried long-term |
| `cancellationReason` | Not cancelled | When cancelled | Audit fact and dispute resolution |
| `workingDiscountVnd` | Before preview | During calculation | Unneeded once result is returned |
| `currentCsvRow` | Between exports | While building a row | Unneeded outside export operation |
| `uploadProgress` | Before upload starts | While job is running | Needed to track/resume until done |
| `cachedQuote` | Before first calculation | When cached | Reusable if not stale |

**Null ratio does not indicate purpose.** Even a field that rarely holds a value can be a vital business-domain fact. The question to ask is **who needs it, when, and whether it is preserved as a record**.

## 15. Verifying with Change History and Metrics

Useful measurements that help prioritize close reading:

| Metric / Signal | May Suggest | Limitation |
| --- | --- | --- |
| Field read/written in only one method | Intermediate value could become local | Field might be exposed via API or ORM |
| Field frequently `null` | Has lifecycle or conditional init | Optional business fields can still be valid |
| Many methods check `field !== null` | Implicit preconditions or phase coupling | Sometimes valid business checks |
| Bugs occur when calling methods in different order | Temporal coupling | Might be an intentionally stateful workflow |
| One instance reused across requests | Risk of interleaved state | Per-operation instances differ from singletons |
| Tests need field resets between test cases | Old state might leak | Caches with separate lifecycles may also need resetting |
| Features touch many places to add an intermediate field | Responsibilities may be scattered | Could be a valid large contract change |
| Bug history of wrong data between two requests | Strong evidence of wrong-scope state | Need root-cause confirmation, not guesses |

There is no threshold like "delete if null over 80% of the time". **A field holding crucial data in 1% of transactions differs from a temporary variable used only inside one function.**

### Small Review Evidence Log

```text
Field: workingDiscountVnd
Observed role: intermediate result during preview calculation
Written at: CourseQuoteService.preview
Read at: CourseQuoteService.preview after await
Instance scope: singleton (needs registration check)
Persistence/API: must not be exposed per contract
Observed bug: request A receives data written by request B
Invariants to preserve: each preview uses its own input; audit still called
Plan: convert to local variable or pure function
Tests: interleave 2 requests, repeated calls, audit failure, rounding
Unknowns: any other callers reading the field / policy version
```

This is a **recording template**, not the output of inspecting a specific repository.

## 16. Relationships with Other Code Smells

| Code Smell | Relationship with Temporary Field | What to Verify |
| --- | --- | --- |
| **Long Method** | Many temporary variables may be promoted to fields to split an overly long method | Can functions be extracted with clearer parameters/outputs? |
| **Large Class** | Class holds multiple groups of temporary state from unrelated operations | Does each group have its own lifecycle and owner? |
| **Long Parameter List / Data Clumps** | Passing a group of intermediate variables across helpers can create long parameter lists | Would a per-operation parameter object fit better? |
| **Feature Envy** | A helper reads many temporary fields of another object | Who owns the calculation; should it become a pure function? |
| **Duplicate Code** | Temporary-field init/reset logic duplicated across branches | Do they share a contract or have different semantics? |
| **Shotgun Surgery** | Adding a calculation step forces updating constructor, reset, getters, serializer | Can intermediate data stay more local? |
| **Global Data** | Moving temporary fields to a singleton or module state | Was sharing scope wrongly widened? |
| **Data Class** | A class only holds temporary fields for external methods to manipulate | Is the real owner missing, or is a meaningless "bag of data" created? |

Do not move every temporary field into an entity method just to "have behavior". If a calculation belongs to a separate application/policy layer, forcing it onto an entity can create new **Feature Envy or Large Class**. Draw boundaries by responsibility, not by where variables currently sit.

## 17. Common Pitfalls in Handling Temporary Fields

### 17.1. Resetting Fields in `finally` and Calling It Fixed

```ts
async preview(input: QuoteInput): Promise<Quote> {
  this.workingBaseFeeVnd = input.courseFeeVnd;

  try {
    await this.audit.recordRequest(input.courseFeeVnd);
    // ... read state on this ...
  } finally {
    this.workingBaseFeeVnd = null;
  }
}
```

`finally` reduces leftover state after a call completes, yet **does not stop two interleaved async calls from overwriting the field before it is read**. Call A could even reset the field while B still needs it. If state belongs to each request, **passing/localizing state** is the more suitable direction.

### 17.2. Replacing Fields with Global Variables

A module variable `let currentQuote` still shares data, even widening the blast radius. This is not a way to eliminate coupling.

### 17.3. Stuffing All Local Variables into a Giant `Context`

A `CalculationContext` holding input, database, logger, user, tenant, temporary results, and feature flags can hide dependencies. If creating a per-operation object, restrict it to the exact data and invariants it owns.

### 17.4. Deleting Valid Optional Fields

Deleting `confirmedAtUtcMs` simply because it is `null` during `PENDING` loses facts needed for reporting and tracing after confirmation. Improve state modeling; do not delete business obligations.

### 17.5. Recomputing All Derived Data on Demand

`Replace Temp with Query` can simplify state, yet if the query hits a DB, network, or expensive calculation, calling it repeatedly can alter performance, read timing, or results. Distinguish **useless temporary data** from **intentional caches/snapshots**.

### 17.6. Deleting Workflow State Just Because "Used Only While Running"

An upload process, payment workflow, or migration must be able to **recover after errors**. Progress or checkpoint fields are part of the lifecycle, not Temporary Fields in the bad sense.

## 18. Practical Workflow for Diagnosing Temporary Fields

```mermaid
flowchart TD
    A["Spot field used only at certain times"] --> B["List write sites, read sites, persistence, and lifecycle"]
    B --> C{"Does field have business meaning beyond one operation?"}
    C -- "Yes" --> D["Protect state, transitions, or cache contract"]
    C -- "Unclear" --> E["Check callers, ORM, jobs, owner, change history"]
    E --> B
    C -- "No" --> F["Identify operation scope/lifetime"]
    F --> G{"Do multiple calls share one instance?"}
    G -- "Yes" --> H["Prefer local state / per-operation context"]
    G -- "No" --> I["Consider locals, Extract Function, or Method Object"]
    H --> J["Test cross-call behavior, errors, concurrency, and contract"]
    I --> J
    D --> J
    J --> K["Make small refactor and re-measure maintainability"]
```

A workflow suitable for pull requests:

1. **State the observed problem.** E.g., "preview A can receive B's discount", not just "field has many nulls".
2. **Identify read/write sites.** Find all direct and indirect references, getters, setters, serialization, mappings, and helpers.
3. **Identify the lifecycle.** Does the field belong to an operation, request, instance, long-running workflow, or post-confirmation business fact?
4. **Check ownership.** Do other components rely on the field to fulfill a contract?
5. **Define validity conditions.** When can the field be null? Which states require a value?
6. **Evaluate reentrancy/concurrency.** Is the object a singleton, used with callbacks, async, or shared across tenants?
7. **Pick the smallest fix.** Local variables, pure functions, parameter objects, method objects, or keeping optional state.
8. **Lock down behavior with tests.** Test state transitions, interleaved requests, repeated calls, partial failures, and integration contracts as scoped.
9. **Change one responsibility first.** Do not alter tuition policy, persistence schemas, and service lifecycles at the same time.
10. **Verify afterward.** Is hidden state gone? Do callers no longer need to remember meaningless order? Are important caches/optional data still protected?

### Checklist Before Deciding to Remove a Field

- [ ] Proven the field **does not hold business data needing persistence**.
- [ ] Checked all readers/writers, including reflection/ORM/serializers where relevant.
- [ ] Checked singleton/per-request/per-operation lifecycles.
- [ ] Considered mid-way failures, repeated calls, and concurrent calls.
- [ ] Distinguished caches from intermediate results serving only one calculation.
- [ ] Confirmed tests and contracts protect behavior that must be preserved.
- [ ] Documented unknowns rather than assuming no other consumers exist.

## 19. Exercise: Optional Field or Temporary Field?

Given three types in an online learning platform:

```ts
type Enrollment = {
  id: string;
  status: "PENDING" | "CONFIRMED";
  confirmedAtUtcMs: number | null;
  paidAmountVnd: number | null;
};

class CertificateExporter {
  private currentRow: string[] | null = null;

  async export(studentIds: readonly string[]): Promise<string> {
    this.currentRow = ["studentId", "certificate"];
    await Promise.resolve();

    for (const id of studentIds) {
      this.currentRow.push(id);
    }
    return this.currentRow.join(",");
  }
}

class CourseCatalog {
  private cachedCourseCount: number | null = null;

  constructor(private readonly courses: readonly string[]) {}

  getCourseCount(): number {
    if (this.cachedCourseCount === null) {
      this.cachedCourseCount = this.courses.length;
    }
    return this.cachedCourseCount;
  }
}
```

The code is intentionally simplified for design analysis and does not represent a valid CSV format for certificates. Specifically, `CertificateExporter` will fail if two exports on the same instance interleave because they share one `currentRow`; the simplified data lacks escaping and is not a production implementation.

### Questions

1. Are `confirmedAtUtcMs` and `paidAmountVnd` Temporary Fields just because they are null when `PENDING`? State the invariants to protect.
2. Does `currentRow` have meaning after `export()` finishes? What state remains if an export fails?
3. If `CertificateExporter` is a singleton, how can two concurrent calls affect each other?
4. Write a version of `export()` using a local variable. Output must preserve the confirmed behavior.
5. Is `cachedCourseCount` a smell? If the `courses` source can change, what must the cache handle?
6. Does `ReadonlyArray` in TypeScript guarantee the array cannot be mutated at runtime?
7. If exporting a large file requires multiple steps and resuming after failure, where should progress data live?
8. Design three tests distinguishing Temporary Field bugs from valid optional data.
9. Name a scenario where you would keep a dedicated object per export instead of just a local function.
10. Pick one action **not to take** and explain its risk.

### Reference Hints

- `confirmedAtUtcMs` and `paidAmountVnd` are meaningful **per business state**. If `CONFIRMED` requires both to be present, protect transitions via methods or discriminated unions alongside runtime validation. Do not delete them simply because they hold `null` in the `PENDING` state.
- `currentRow` serves only **one export** and need not live on a singleton. In the example case, create `const row = [...]` inside `export()`. The old field could retain previously exported data or partial data when a Promise rejects.
- Two `export` calls can write to the same array or overwrite each other's `currentRow` reference, producing corrupted output. Tests should force interleaving at the `await` point or use a fake that slows down the actual processing step.
- `cachedCourseCount` can be a valid cache if the course list is stable. Yet if `courses` is mutated externally or changes by version, invalidation is needed—or drop the cache since `.length` is too cheap to require optimization.
- `readonly string[]` is a type constraint, not a runtime freeze of the object.
- Exporting a large file needing resume is a **workflow with a real lifecycle**; an `ExportJob` with checkpoints or durable persisted state can be used, rather than a `currentRow` variable on a shared service.
- Tests should include: valid `PENDING/CONFIRMED` states; two interleaved exports not mixing data; cache invalidation when source changes (if that is the confirmed contract).
- Do not "fix" with a `globalCurrentRow` or `finally` field reset without addressing sharing during execution.

## 20. Key Takeaways

**Temporary Field is a problem when an object holds data needed only during one operation, making meaningful values depend on timing, method order, or other calls.** Risk grows when objects are reused, involve `await`, have multiple callers, or fail mid-way.

Conversely, a field **optional per business lifecycle**, a **governed cache**, or a **checkpoint of a genuine workflow** is not a Temporary Field merely because it is occasionally empty.

Before fixing, ask yourself:

1. **Does the value belong to the object's ownership, or is it just an intermediate variable of a single operation?**
2. **When is the value created, read, overwritten, and is it still needed after the call?**
3. **What happens when the object is called again, two calls interleave, or a step fails?**
4. **Does the data need persistence to protect invariants/history, or can it be computed locally without losing behavior?**

Good handling usually means **moving intermediate variables to the smallest proper scope**, guarding business state with invariants/transitions, and keeping cache/workflow state when clearly required. Judge success by tests, coupling, and maintainability—**not by the number of nullable fields removed**.
