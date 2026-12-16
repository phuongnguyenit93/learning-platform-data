# Detecting Same-Type Parameters Prone to Positional Swaps

A function call can **compile successfully** yet still be wrong in the domain because two arguments of the same type were passed in swapped positions. For example, two account IDs are both strings; two monetary amounts are both numbers; two timestamps are both represented in milliseconds. The compiler usually cannot tell which parameter is the **source** and which is the **destination**, or which number is the **principal amount** and which is the **service fee**.

This is a common hazard when diagnosing a **Long Parameter List**. Long lists make it hard for readers to remember argument order, yet a more severe issue can occur with as few as **two same-typed parameters**. The crux is **how clearly the parameters' meanings can be distinguished** at the call site, not merely the parameter count.

Within the **Long Parameter List** chapter, this lesson focuses on spotting pairs or groups of swappable parameters, verifying real harm using context, tests, and change history, and considering **Introduce Parameter Object**, clear parameter naming, or dedicated types when warranted. The same mindset helps identify responsibilities and maintenance risks in other code smells without mechanical refactoring.

## Learning Objectives

After this lesson, you can:

1. Recognize parameters that share the **same technical type** but serve **different domain roles**.
2. Explain why a type system may fail to catch positional swaps.
3. Inspect function signatures and call sites to assess risk, even when there are only two parameters.
4. Distinguish among **clear naming**, **parameter objects**, **value objects**, and **dedicated identifier types**.
5. Design tests that protect each parameter's semantic role and migrate APIs safely.

## 1. Type-Valid Calls Are Not Necessarily Semantically Valid

Consider a feature that creates a **transfer request draft**. In this example, the function only constructs data; it **does not execute a real money transfer**.

~~~typescript
type TransferDraft = {
  sourceAccountId: string;
  destinationAccountId: string;
  amountVnd: number;
  serviceFeeVnd: number;
  note: string;
};

function createTransferDraft(
  sourceAccountId: string,
  destinationAccountId: string,
  amountVnd: number,
  serviceFeeVnd: number,
  note: string
): TransferDraft {
  return {
    sourceAccountId,
    destinationAccountId,
    amountVnd,
    serviceFeeVnd,
    note
  };
}
~~~

A correct call:

~~~typescript
const payerAccountId = "account-payer";
const payeeAccountId = "account-payee";

const draft = createTransferDraft(
  payerAccountId,
  payeeAccountId,
  200_000,
  2_000,
  "Order payment"
);
~~~

If a developer accidentally swaps the first two arguments, TypeScript still accepts it:

~~~typescript
const wrongDraft = createTransferDraft(
  payeeAccountId,   // Wrong: this is the recipient account.
  payerAccountId,   // Wrong: this is the sender account.
  200_000,
  2_000,
  "Order payment"
);
~~~

**Why is there no type error?** Both leading parameters are **string**, and the next two are **number**. TypeScript checks type compatibility; it does not infer **source/destination roles** or **principal/fee roles** from variable names. Swapping **amountVnd** and **serviceFeeVnd** also passes type checking, despite potential business impact.

This illustrative function performs no validation. Even if you added checks for positive amounts and distinct accounts, swapping the two account IDs would still pass: both IDs are valid and distinct. **Validating individual values does not equal validating that each value occupies the right role in the call.**

### 1.1. Distinguish three concepts

| Concept | Question | Example |
| --- | --- | --- |
| **Technical type** | Is the value a string, number, Date, UUID, or specific object? | Both account IDs are strings. |
| **Domain role** | What does this value represent in this operation? | Source account vs. destination account. |
| **Parameter contract** | Which value is expected at which position, in what unit, and under what constraints? | First parameter is source; second is destination. |

Sharing a type does not imply sharing a role. Conversely, sharing a role with different representations (such as a Date vs. epoch milliseconds) can still introduce conversion errors. This lesson focuses on the first group: **values of the same kind passed in the wrong position**.

## 2. Why Does a Long Parameter List Increase Risk?

When calling a function with many positional arguments, readers often have to look back at the signature to interpret each value. If adjacent arguments also share the same type, visual verification becomes much harder.

~~~typescript
function planDelivery(
  pickupPostalCode: string,
  dropoffPostalCode: string,
  windowStartMs: number,
  windowEndMs: number,
  baseFeeVnd: number,
  insuranceFeeVnd: number,
  customerNote: string
): void {
  // Signature example; body is outside the scope of this lesson.
}
~~~

A call with many "similar-looking" literals:

~~~typescript
planDelivery(
  "700000",
  "100000",
  1_800_000_000_000,
  1_800_003_600_000,
  35_000,
  5_000,
  "Deliver at reception desk"
);
~~~

During review, looking only at literals makes it very hard to tell **pickup vs. dropoff**, **window start vs. window end**, and **base fee vs. insurance fee**. Swapping the first pair, the time pair, or the fee pair would not necessarily trigger a type error.

The issue grows more notable when the signature has many callers, parameters are frequently added, or role errors cause major consequences such as delivering to the wrong location or charging wrong fees.

Still, **there is no universal parameter-count threshold** for declaring a design broken. A function taking two string parameters for source and destination can be riskier than one taking five parameters with distinct types, clear names, and a narrow scope.

### 2.1. Common swappable parameter patterns

| Pattern | Example | Risk |
| --- | --- | --- |
| **Same string type** | sourceAccountId and destinationAccountId | Reverses business direction while remaining type-valid. |
| **Same numeric type, same unit** | amountVnd and serviceFeeVnd | Turns principal into fee or vice versa. |
| **Same numeric type, different units** | timeoutMs and timeoutSeconds | Large discrepancy because the number looks plausible in either slot. |
| **Same timestamp type** | windowStartAt and windowEndAt | Reversed interval, caught late or misprocessed. |
| **Same identifier type** | customerId and orderId when both are strings | Queries or mutates the wrong entity if IDs are indistinguishable. |
| **Multiple boolean flags** | notify, dryRun, includeArchived | Pairs of true/false are hard to interpret at the call site. |
| **Same-typed optional parameters** | region?, locale?, channel? | Easy to shift positions when omitting one or adding a new argument. |

**Same-kind parameters** here means parameters that a caller can exchange without hitting a type-check or syntax barrier. This includes identical primitives, aliases over the same representation, and sometimes structurally compatible object types.

## 3. Detection Workflow in Existing Code

### Step 1 — Read the signature position by position

Do not just count arguments. List each parameter's **name, type, unit, role**, and **validity conditions**. For the transfer-draft example:

| Position | Name | Type | Role |
| --- | --- | --- | --- |
| 1 | sourceAccountId | string | Account to be debited if the transfer is executed. |
| 2 | destinationAccountId | string | Beneficiary account. |
| 3 | amountVnd | number | Transfer amount, in VND. |
| 4 | serviceFeeVnd | number | Service fee, in VND. |
| 5 | note | string | Transfer memo. |

Positions 1–2 share a type yet have **different, order-sensitive roles**. Positions 3–4 share a type and unit yet have **different meanings**. Those are the two pairs worth investigating.

### Step 2 — Inspect call sites, especially those using literals

~~~typescript
createTransferDraft("A", "B", 200_000, 2_000, "Order 123");
~~~

This call is harder to visually verify than one using well-named variables. Even with good variable names, check whether the signature is prone to misuse as the API grows.

Inspect callers across different flows, calls with empty or default values, pass-through calls across layers, generated code, and recently modified call sites. A method with many critical callers deserves higher priority than a short, private, stable helper.

### Step 3 — Mentally swap a pair of arguments

Ask: **If these two arguments were swapped, would the code still compile? Would any test catch it? What data or behavior would break?**

This is a **thought experiment** or an isolated test check—never swap real values in production flows to test it. A parameter pair is suspect when a swap is accepted by the type system and significantly alters the business contract.

### Step 4 — Cross-check history and requirements

Look at related feature commits, past bugs, code review comments, tests, and specs. If signature changes repeatedly caused callers to pass the wrong argument, that is direct evidence of harm. If the API is stable, documented, and rarely changes at callers, the risk may be lower.

Some operations are **symmetric**: adding two numbers usually gives the same sum when swapped. Never generalize expression-level symmetry to the whole domain. **Distance from A to B** may equal distance from B to A in a simple model, whereas **transferring money from A to B** is fundamentally different from B to A.

### Step 5 — Assess severity and choose risk mitigation

Prioritize by **swappability**, **impact of mistakes**, **change frequency**, **caller count**, and **existing safety nets**. Use counts of same-typed pairs or arguments to narrow the search, not as an automatic refactoring mandate.

## 4. Risk Might Not Come from List Length

Compare two signatures:

~~~typescript
function subtract(a: number, b: number): number {
  return a - b;
}

function renderReport(
  report: Report,
  formatter: Formatter,
  timezone: Timezone,
  locale: Locale,
  permission: PermissionPolicy
): RenderedReport {
  // Type names are illustrative only.
  throw new Error("Not implemented in this example");
}
~~~

**subtract** has only two parameters of the same type, yet it is **non-commutative**: subtract(10, 3) differs from subtract(3, 10). If the inputs represent business quantities like revenue and cost, swapping them matters significantly.

**renderReport** has five parameters, yet each is a distinct domain concept. It could still suffer from a Long Parameter List or too many dependencies; however, the specific risk of **swapping same-typed values** cannot be concluded from parameter count alone.

Distinguish three signals:

- **Count signal:** many parameters make signatures and calls hard to follow.
- **Type-compatibility signal:** multiple parameters can be exchanged without complaint from the type checker.
- **Responsibility signal:** the function takes too much information because it performs multiple independent tasks.

These three signals can overlap, yet each requires **different evidence** before choosing a refactoring technique.

## 5. First Line of Defense: Naming and Call-Site Clarity

Sometimes the signature does not need to change yet. Improving variable names and call formatting already helps readers distinguish roles.

~~~typescript
const debitAccountId = "account-payer";
const creditAccountId = "account-payee";
const transferAmountVnd = 200_000;
const transferServiceFeeVnd = 2_000;

createTransferDraft(
  debitAccountId,
  creditAccountId,
  transferAmountVnd,
  transferServiceFeeVnd,
  "Order payment"
);
~~~

This helps at the call site, yet **does not change the type system**: someone can still place creditAccountId in the debitAccountId position. Renaming does not address the root cause if the API has many callers and positions are frequently mixed up.

Keep naming terminology consistent. **Source/destination**, **debit/credit**, and **sender/recipient** reflect different perspectives; do not pick a pair just because it sounds familiar. In complex domains, confirm the definitions and perspective against product documentation.

## 6. Using a Parameter Object to Bind Values to Role Names

In TypeScript/JavaScript, you can pass **an object with clearly named properties** instead of positional arguments:

~~~typescript
type CreateTransferDraftArgs = Readonly<{
  sourceAccountId: string;
  destinationAccountId: string;
  amountVnd: number;
  serviceFeeVnd: number;
  note: string;
}>;

function createTransferDraftNamed(
  args: CreateTransferDraftArgs
): TransferDraft {
  return {
    sourceAccountId: args.sourceAccountId,
    destinationAccountId: args.destinationAccountId,
    amountVnd: args.amountVnd,
    serviceFeeVnd: args.serviceFeeVnd,
    note: args.note
  };
}

const namedDraft = createTransferDraftNamed({
  sourceAccountId: payerAccountId,
  destinationAccountId: payeeAccountId,
  amountVnd: 200_000,
  serviceFeeVnd: 2_000,
  note: "Order payment"
});
~~~

At the call site, reviewers see **property names right next to their values** without memorizing which index is source or destination. With a fresh object literal, TypeScript catches missing required properties or misspelled keys, provided type checking is enabled and not bypassed with types like **any**.

### 6.1. What a parameter object helps with, and what it does not

| Problem | How a parameter object helps | Limitation |
| --- | --- | --- |
| Memorizing order of many arguments | Properties are named; declaration order at caller does not dictate meaning. | Authors can still assign the **wrong value** to the right property name. |
| Adding a new parameter | New property meaning is clear without relying on old positional slots. | Adding a required property still requires updating callers; compatibility is not automatic. |
| Two same-typed parameters | Eliminates **positional** swaps in positional calls. | Does not distinguish two strings if the author binds the wrong variable. |
| Multiple places passing the same group | Allows sharing a meaningful domain structure. | Must not turn into a giant parameter bag holding unrelated data. |

A parameter object is genuinely useful only when its fields serve a **coherent operation or concept**. Stuffing dozens of unrelated fields into **CommonOptions** merely turns a Long Parameter List into a confusing object.

### 6.2. Parameter object vs. value object

A **parameter object** mainly improves the call interface and groups values that travel together. A **value object** additionally models a domain concept with **invariants** and may provide appropriate behavior.

For example, a delivery window has a start and an end:

~~~typescript
type DeliveryWindow = Readonly<{
  startsAtMs: number;
  endsAtMs: number;
}>;

function createDeliveryWindow(
  startsAtMs: number,
  endsAtMs: number
): DeliveryWindow {
  if (
    !Number.isSafeInteger(startsAtMs) ||
    !Number.isSafeInteger(endsAtMs) ||
    endsAtMs <= startsAtMs
  ) {
    throw new Error("Invalid delivery time window");
  }

  return { startsAtMs, endsAtMs };
}
~~~

A named object prevents positional swaps when **using** the delivery window, while the factory enforces the invariant that **end must follow start**. Note that the two numbers passed to the factory itself could still be swapped; the invariant check catches many reversed intervals, though it does not turn two numbers into distinct types. You can use a named object right in the factory if callers frequently mix them up.

## 7. Using Dedicated Types to Distinguish Semantically Different Values

When **customerId** and **orderId** are both strings, a plain TypeScript type alias **creates no barrier between the two IDs**:

~~~typescript
type CustomerId = string;
type OrderId = string;

function findOrderForCustomer(
  orderId: OrderId,
  customerId: CustomerId
): void {
  // ...
}

const customerId: CustomerId = "customer-1";
const orderId: OrderId = "order-1";

// Both aliases are compatible with string, so swaps are not blocked:
findOrderForCustomer(customerId, orderId);
~~~

One option is a **branded type** to enforce distinction during type checking:

~~~typescript
declare const customerIdBrand: unique symbol;
declare const orderIdBrand: unique symbol;

type BrandedCustomerId = string & {
  readonly [customerIdBrand]: true;
};

type BrandedOrderId = string & {
  readonly [orderIdBrand]: true;
};

function linkOrderToCustomer(
  orderId: BrandedOrderId,
  customerId: BrandedCustomerId
): void {
  // ...
}

declare const validCustomerId: BrandedCustomerId;
declare const validOrderId: BrandedOrderId;

linkOrderToCustomer(validOrderId, validCustomerId); // Type-valid.
// linkOrderToCustomer(validCustomerId, validOrderId); // TypeScript error.
~~~

**Important limitation:** branded types in TypeScript protect mainly **at compile time**. Unsafe type assertions can bypass the barrier; data coming from HTTP, JSON, or a database must still be validated and parsed at boundaries. Never treat "adding a brand" as automatic runtime validation.

Also, source and destination accounts are both **AccountId**, even if AccountId is a branded type. Branding distinguishes **entity kinds**; it does not automatically distinguish **source vs. destination roles of the same entity kind**. For two roles of one kind, a named object is usually clearer; introduce dedicated role types only when the role is a genuine concept worth protecting without adding needless complexity.

### 7.1. Numeric types and units of measure

Parameters **amountVnd**, **serviceFeeVnd**, **durationMs**, and **durationSeconds** may all be numbers while having different meanings. Including units in names improves reviews; a **Money** or **Duration** value object can improve safety when arithmetic rules are complex.

Still, using Money for both **principal** and **fee** does not prevent swapping them if both are Money. Strong typing solves **different kinds** better than **different roles of the same kind**. Choose type and object boundaries based on the actual bugs you need to prevent.

## 8. When Should Positional Parameters Be Kept?

Not every function with multiple same-typed arguments needs a parameter object.

- **Small, stable, internal functions** whose calls sit right next to their declarations and whose order is obvious can stay positional.
- Standard mathematical or library APIs with well-established parameter orderings may prefer preserving their conventions to avoid surprising users.
- Functions inside performance-critical loops may require evaluating allocation costs and compiler optimizations before changing call structure; do not guess that objects are automatically faster or slower.
- Public APIs, external integrations, or generated code may be hard to change immediately; you can introduce a **named wrapper** inside the code you control.

What matters is **assessing mistake likelihood and impact**, not applying a rigid rule that three or four parameters must always be wrapped.

### 8.1. Signs that call for prioritizing improvement

Conversely, prioritize fixing when several factors coincide: multiple adjacent same-typed parameters, non-self-explanatory order, frequent parameter additions/removals, hard-to-read literal calls, hard-to-spot domain errors, or actual past bugs from swaps.

In high-consequence systems, a single **source/destination** pair alone can justify clearer safeguards despite a small parameter count.

## 9. Testing to Catch Positional Mistakes

### 9.1. Tests must verify roles, not just output shape

Checking only that a function returns an object will not catch a source/destination swap. Assert the exact **value assigned to each field**, using fixtures that clearly distinguish both roles.

~~~typescript
it("preserves source account, destination account, and individual amounts", () => {
  const draft = createTransferDraft(
    "account-source",
    "account-destination",
    200_000,
    2_000,
    "Order payment"
  );

  expect(draft).toEqual({
    sourceAccountId: "account-source",
    destinationAccountId: "account-destination",
    amountVnd: 200_000,
    serviceFeeVnd: 2_000,
    note: "Order payment"
  });
});
~~~

If both fixtures use the same ID, or if amount and fee have the same number, tests will miss swaps. Pick **deliberately distinct values** and name them by role. Avoid constructing expected results using the same function or mapper under test, as that can repeat the bug.

Testing the **pure draft-creation function** is only the first step. If the system has a real transfer flow, integration tests must ensure correct sender/receiver, limits, authorization, transaction handling, and idempotency; this lesson does not replace those safeguards.

### 9.2. Caller-level tests can matter even more in some cases

If a bug occurs because the **caller** passed arguments backwards, isolated tests of the callee will still pass: the callee processed whatever it received properly. Tests at the call-construction site or use-case level catch **the mapping from source data to target parameters**.

For example:

- The form reads the **debited account** from the sender; test that it maps to **sourceAccountId**.
- The form reads the **beneficiary account** from the recipient; test that it maps to **destinationAccountId**.
- The fee from the fee schedule maps to **serviceFeeVnd**; the transfer principal maps to **amountVnd**.

Separate verification into two levels: **callee contract** and **caller context mapping**.

### 9.3. Using counterexamples to test barriers

After switching to a parameter object, try writing a call with properties in a **different declaration order**:

~~~typescript
const stillCorrect = createTransferDraftNamed({
  note: "Order payment",
  serviceFeeVnd: 2_000,
  destinationAccountId: payeeAccountId,
  amountVnd: 200_000,
  sourceAccountId: payerAccountId
});
~~~

The property order changed, yet the meaning stays intact. That is a major advantage of **named arguments**. However, the following call can still be wrong without the compiler catching it:

~~~typescript
const stillWrong = createTransferDraftNamed({
  sourceAccountId: payeeAccountId,        // Wrong value assigned.
  destinationAccountId: payerAccountId,   // Wrong value assigned.
  amountVnd: 200_000,
  serviceFeeVnd: 2_000,
  note: "Order payment"
});
~~~

Therefore, a **parameter object reduces positional-swap risk** and improves reviewability, but does not prove the business mapping from source variables is right. Caller tests and contract checks remain necessary.

## 10. Choosing Refactoring Techniques Based on the Real Cause

| Confirmed problem | Suitable technique | Caveats |
| --- | --- | --- |
| Callers forget roles due to many same-typed parameters. | **Introduce Parameter Object**, or named arguments where supported. | Named properties do not automatically prevent assigning the wrong value. |
| Two IDs for **different entity kinds** are both strings. | **Replace Primitive with Object**, branded types, or dedicated ID types. | Validate data at runtime; plain type aliases rarely distinguish them. |
| Two parameters always appear as a concept with invariants. | **Introduce Parameter Object**, then evolve into an appropriate value object. | Define invariants accurately, e.g., start before end. |
| Function receives multiple properties already belonging to **one valid object**. | Consider **Preserve Whole Object** if it respects dependency boundaries. | Avoid passing a full entity just to read one field and coupling layers improperly. |
| Parameters are multiple flags selecting different behaviors. | Consider **Remove Flag Argument**, split intent-revealing methods, or named options. | Verify all branches and compatibility. |
| Function takes too many parameters because it performs multiple independent tasks. | **Extract Function**, **Extract Class**, or adjust responsibilities. | A parameter object will not fix a function doing too many things. |
| External API cannot change its signature immediately. | Add a named wrapper/adapter and migrate callers incrementally. | Maintain the old contract while needed and verify compatibility. |

Never turn every function into one receiving a giant **RequestData**. If an object is just a grab bag of IDs, config, logger, callbacks, pricing policy, UI state, and dozens of unrelated fields, the Long Parameter List has been **hidden**, not solved.

### 10.1. Relation to other code smells

- **Long Method:** many parameters often accompany many branches to track at once. Changing the signature alone is insufficient if control flow stays tangled.
- **Large Class:** a class passing parameter groups across many methods may hold too many responsibilities; examine its reasons to change.
- **Duplicate Code:** if the same group of parameters is assembled and validated identically in many places, a shared policy or data type may help—provided the business meaning is truly identical.
- **Feature Envy:** a function taking many fields of another object to enforce that object's invariants may have behavior placed in the wrong spot. Still, a formatter or adapter reading several fields for display can be completely valid.
- **Shotgun Surgery:** adding a parameter across many signatures and callers causes wide edits. If many places update the same rule, locate the proper owner instead of just bundling arguments.

Code smell names only frame hypotheses; refactoring decisions must rest on **impact and maintenance evidence**.

## 11. Migrating to a Safer API Without Changing Behavior

Suppose positional createTransferDraft has many callers. A careful migration path:

1. **Document the current contract:** roles, units, defaults, error handling, compatibility requirements.
2. **Add tests:** especially swappable pairs and data flowing through key callers.
3. **Introduce the new named API:** e.g., createTransferDraftNamed accepting CreateTransferDraftArgs.
4. **Migrate callers incrementally:** map each value to its named property, verify business mapping, and test.
5. **Keep a compatibility wrapper when needed:** old API delegates to the new API with explicit mapping.
6. **Remove the legacy path when ready:** only after zero callers remain or a versioned migration window completes, respecting API ownership.

Example forwarding wrapper:

~~~typescript
/** @deprecated Prefer createTransferDraftNamed for clear roles. */
function createTransferDraftLegacy(
  sourceAccountId: string,
  destinationAccountId: string,
  amountVnd: number,
  serviceFeeVnd: number,
  note: string
): TransferDraft {
  return createTransferDraftNamed({
    sourceAccountId,
    destinationAccountId,
    amountVnd,
    serviceFeeVnd,
    note
  });
}
~~~

The wrapper preserves the original data output in this example, yet the legacy signature **still carries positional-swap risk** for un-migrated callers. Do not claim the smell is fully eliminated while the wrapper remains the primary surface. For public APIs, account for compatibility commitments and deprecation notices.

**Preserve responsibilities and behavior:** if the legacy API performs validation, normalization, exception throwing, or side effects, the forwarding path must preserve them. Changing a signature is a structural refactoring when behavior stays unchanged; changing business ordering or parameter semantics is a contract change requiring separate review.

## 12. Practical Signals and Metrics for Diagnosis

Useful ways to narrow down candidates:

| Signal | How to use | Limitation |
| --- | --- | --- |
| **Parameter count** | Spot hard-to-read signatures, especially where new parameters keep getting added. | No universal threshold applies to every API. |
| **Adjacent same-typed pairs** | Prioritize areas prone to positional swaps. | Non-adjacent pairs can still be confused; same type does not guarantee a bug. |
| **Clusters of IDs, numbers, booleans** | Find groups indistinguishable by the type system. | Some groups are symmetric or have stable contracts. |
| **Caller count and churn** | Prioritize high-impact APIs with frequently edited signatures. | Many callers alone does not prove poor design. |
| **Parameter-related bugs/PR feedback** | Direct evidence of harm. | No recorded bugs does not mean zero risk. |
| **Caller mapping tests** | Check whether tests truly distinguish source/destination and principal/fee. | Passing tests do not protect untested invariants. |

When static analysis flags a Long Parameter List, read both the signature and callers before deciding. A method with eight distinct parameters may pose less swap risk than one with three numbers all representing money in different roles.

For critical subsystems, weigh the **severity of a mistake**, not just how many swaps are possible. Mixing up date ordering might corrupt a report; swapping source and destination in a money transfer or sensitive data route can be far worse.

## 13. Counterexamples to Avoid Mechanical Refactoring

### Counterexample A — Two numbers where swapping does not change behavior

~~~typescript
function sum(a: number, b: number): number {
  return a + b;
}
~~~

For pure addition over suitable numeric values, swapping a and b does not change the sum arithmetically. There is likely no need for a parameter object simply because both parameters have the same type. Still, with JavaScript floating-point numbers, keep special values and representation nuances in mind; do not extrapolate pure addition to assume every numeric operation is commutative in all system effects.

### Counterexample B — Two IDs of the same kind but different roles

~~~typescript
function connectAccounts(
  sourceAccountId: string,
  destinationAccountId: string
): void {
  // ...
}
~~~

The function has only two parameters. Yet getting the direction wrong can have serious consequences. An object with two named properties or an action-explicit API can be worth far more than positional arguments. **A length of two does not exempt a signature from diagnosis.**

### Counterexample C — Dumping unrelated parameters into one object

~~~typescript
type EverythingOptions = {
  customerId: string;
  logger: Logger;
  retryCount: number;
  discountRate: number;
  windowStartMs: number;
  windowEndMs: number;
  uiTheme: string;
};
~~~

If a function needs all of these fields because it performs unrelated tasks, replacing a long signature with EverythingOptions fails to clarify responsibility boundaries. Look for what changes together and why; group only data with **genuine domain cohesion**.

### Counterexample D — Different types can still carry the wrong meaning

A field might be computed incorrectly before entering the function. For example, a percentage rate might be converted into a wrong fraction at the caller; distinct types alone cannot catch every semantic error. Diagnosing a long parameter list is one part of contract verification; also verify data and units at boundaries.

## 14. Self-Assessment Exercises

### Scenario 1 — Read the call, spot the bug

~~~typescript
function bookRoom(
  checkInMs: number,
  checkOutMs: number,
  nightlyRateVnd: number,
  cleaningFeeVnd: number
): void {
  // ...
}
~~~

A caller passes cleaningFeeVnd in the nightlyRateVnd position and vice versa.

**Question:** Why does the compiler allow it? What measures help catch it?

**Analysis guide:** Both are numbers—technically valid types with different roles. Tests must use distinct numbers and assert each cost field individually; a named object clarifies calls. For check-in/check-out, validate time ordering invariants, though do not assume that catches every mapping error.

### Scenario 2 — Is a type alias enough?

~~~typescript
type StartAtMs = number;
type EndAtMs = number;

function reserveWindow(start: StartAtMs, end: EndAtMs): void {
  // ...
}
~~~

**Question:** Does TypeScript forbid reserveWindow(endAtMs, startAtMs)?

**Analysis guide:** No, if both aliases are just plain numbers. Use an object with clearly named properties, or branded/value objects encoding invariants where appropriate. Descriptive aliases help human readers but create no type barrier between two numbers.

### Scenario 3 — Does a parameter object prevent all swaps?

A call to createTransferDraftNamed passes payeeAccountId to sourceAccountId and payerAccountId to destinationAccountId.

**Question / Analysis guide:** Does it prevent all swaps? No. An object removes dependence on **argument order**, yet cannot catch mistyped variable assignments of the same type to named properties. Caller tests and source-to-destination mapping checks remain essential.

### Scenario 4 — Should an internal helper be refactored?

A helper takes three numeric arguments, is called once right below its definition, and has not changed in years. Parameter names clearly express the three formula terms, and outputs are thoroughly tested.

**Analysis guide:** Likely fine to leave as is. Weigh practical impact before introducing new objects or types. Refactor only if evidence shows swaps or parameter additions are hurting readability, maintenance, or correctness.

### Scenario 5 — Adding a parameter forces edits in dozens of places

A free-shipping policy takes several loose parameters and is called from an API, a job, and a UI screen. Every time a new threshold is added, the team updates all signatures and already hit a bug where one caller kept the old rule.

**Analysis guide:** Beyond positional-swap risk, this may indicate **Shotgun Surgery** or scattered policy logic. Identify the rule owner, group cohesive data, preserve contracts across layers, and add integration tests. Merely bundling parameters into a shared object while duplicating decisions everywhere does not address the root cause.

## 15. Checklist for Reviewing Signatures with Multiple Same-Typed Parameters

Before approving or refactoring a signature, check:

- **Meaning:** what value, unit, and role does each parameter represent?
- **Swappability:** can two values be swapped while still passing type checks?
- **Impact:** if swapped, how do data, money, permissions, or behavior break?
- **Callers:** can calls be read clearly without constantly checking the signature?
- **Cohesive groups:** do parameters belong to a shared concept with clear invariants?
- **Types:** do aliases genuinely enforce semantic types, or merely rename string/number?
- **Testing:** are there test cases with distinct values verifying each role mapping?
- **Compatibility:** if changing the API, are there external callers or public contracts needing a migration adapter?
- **Responsibility:** is the list long due to data packaging, or because the function handles multiple unrelated jobs?

Pull request descriptions should state **the identified risk and the protective outcome**. For example: "Converted createTransferDraft to a named parameter object so callers no longer depend on positional ordering for source/destination or principal/fee; added tests verifying each field mapping; preserved returned data and kept a forwarding wrapper for legacy callers." That is far more concrete than "function had too many parameters."

## Conclusion

The main danger of a long parameter list is not just poor readability, but **same-typed values being swapped while still passing compilation**. Evaluate names, types, units, roles, callers, and swap consequences; write tests with distinct values for source/destination or principal/fee to protect behavior. **Introduce Parameter Object** clarifies property names and removes positional dependence; **value objects** and **dedicated types** can further enforce concepts and invariants, though each has limits. Never apply parameter-count thresholds or refactor mechanically: sound decisions rest on evidence of defects, maintenance cost, and real responsibility boundaries.
