# Recognizing Mechanical Function Splitting That Fragments Processing Flow

When encountering a **Long Method**, common advice is to break the function into many small functions. That can help, yet shortening a function body does not guarantee clearer code. A 70-line method might tell a coherent story end-to-end; after being sliced into 15 one- or two-line functions, readers may have to jump across definitions constantly, trace shared state variables, and memorize call order just to understand that same workflow.

This phenomenon is called **fragmented processing flow caused by mechanical function splitting**: extracting code blocks because of line count or syntax shape when the new boundaries do not express a useful responsibility, rule, or concept. This lesson under **Long Method** focuses on recognizing fragmentation, verifying with context, tests, and metrics, and choosing appropriate refactoring techniques. It also connects to **Large Class, Duplicate Code, Feature Envy**, and **Shotgun Surgery**, because how functions are split can clarify or obscure behavior ownership.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish splitting functions by **responsibility boundaries** from splitting purely to satisfy a line-count threshold.
2. Recognize signs of fragmentation: meaningless function names, excessive context switching, roundabout parameter passing, shared intermediate state, and call-order dependencies.
3. Analyze how a business change ripples across a chain of functions and affects readability, testing, and bug fixing.
4. Compare the same workflow before splitting, after mechanical splitting, and after extracting by business concept.
5. Use tests, change history, and supporting metrics to decide whether to keep as is, inline, rename, extract, or move responsibilities.

## 2. Why Splitting into Many Functions Can Still Be Hard to Maintain

### 2.1. Long Method Is Only an Initial Signal

**Long Method** is a code smell that appears when a function grows long enough that readers struggle to grasp its purpose, branches, intermediate variables, or side effects. Length can hint at mixed responsibilities, yet **does not by itself prove** bad design. A clear 50-line sequential algorithm can present less friction than 10 functions scattered across 5 files.

**Extract Method / Extract Function** is the technique of moving a code block into a separate function, naming it, and defining inputs and outputs. Success is not measured merely by shrinking line count in the original function; it must clarify **intent**, **data boundaries**, **responsibilities**, or **testability**.

### 2.2. What Is Fragmentation?

A processing flow is fragmented when, to understand basic behavior, readers must:

- Jump from an orchestrating function into multiple tiny functions just to understand trivial assignments or expressions.
- Trace a value through repeated reads/writes in helpers that neither take nor return data clearly.
- Memorize secret call order: function B is valid only if function A already populated certain fields.
- Open multiple files or classes even though all steps belong to one decision and always change together.
- Stitch together an entire call chain to locate error handling, rounding, transactions, or branching conditions.

This increases **comprehension and context-switching cost**. Readers cannot see data transitioning from one state to another in place and must rebuild a mental diagram instead. When modifying a rule, they may have to touch multiple helpers or check implicit constraints between them.

### 2.3. Good Boundaries vs. Mechanical Boundaries

| Splitting Basis | Characteristics | Effect When Reading or Editing |
| --- | --- | --- |
| By responsibility / intent | Function name describes a meaningful decision; clear inputs and outputs; explicit contract | Readers grasp high-level flow and open only the part needing edits |
| By meaningful algorithmic unit | Extracts a step with distinct conditions, invariants, or complexity needing verification | Can be tested or reasoned about independently, even if called in one place |
| By line count or per assignment | Helpers like **setA**, **updateB**, **step1** merely wrap one expression; create no new concept | Understanding requires jumping back and forth, sometimes costing more than reading original code |
| By parameters repeated across places | Creates a **Context** object that sequential functions mutate in place | Data relationships and ordering preconditions are hidden; intermediate states may be invalid |
| By arbitrary file / class boundaries | A simple calculation is routed through multiple services/helpers | Easily introduces needless coupling and obscures rule ownership |

These rows are **evaluation signals**, not rigid laws. A very short function can still be valuable when it names an important rule, adapts another protocol, or protects an invariant.

## 3. Signs of Mechanical Function Splitting

### 3.1. An Orchestrator Looks Short Yet Fails to Explain the Flow

~~~ts
function calculate(input: Input): Output {
  const context = init(input);
  step1(context);
  step2(context);
  step3(context);
  finish(context);
  return context.result!;
}
~~~

This is a **structural example**; **Input**, **Output**, and helpers are intentionally omitted. Here, the original body is short, yet names like **step1**, **step2**, and **finish** fail to express what is being decided. Readers must open every helper before understanding even the main path.

Contrast with a purposeful flow:

~~~ts
function calculateQuote(input: QuoteInput): Quote {
  const subtotalCents = calculateSubtotalCents(input.items);
  const discountCents = calculateDiscountCents(
    subtotalCents,
    input.customerTier
  );
  const shippingFeeCents = calculateShippingFeeCents(subtotalCents);
  return buildQuote(subtotalCents, discountCents, shippingFeeCents);
}
~~~

Names in the second example let readers see **the decisions** in the flow right at the call site. Still, **buildQuote** is worth extracting only if it enforces constraints or behavior worth naming; if it merely returns a plain object, constructing the object directly inside **calculateQuote** can be easier to read.

### 3.2. Helpers Sharing Mutable State

**prepareDiscount(context)** might read **context.subtotalCents** set by **sumItems(context)**, and then **finalize(context)** reads **context.discountCents**. None of this appears in the signatures, forcing readers to memorize the whole action sequence.

This is **temporal coupling**. If someone calls a helper out of order or reuses one helper standalone, the program may read uninitialized values. Such extraction can introduce many invalid intermediate states even when the original function had none.

### 3.3. Roundabout Parameters or Temporary Variables Turned into Fields

Another sign is extracting a block requiring six or seven local variables, then adding all of them to the function signature or promoting them to class fields just to avoid passing parameters. A large parameter count is **not automatically** the root issue; the question is whether that data group expresses a real concept or merely **temporary variables that lived only inside one flow**.

If a helper lacks clear outputs and only mutates several fields on a shared object, tracing data flow becomes harder. Conversely, grouping values **that genuinely form a domain object** into a dedicated type can be very sensible.

### 3.4. Helper Names Describing Syntax Instead of Intent

Names like **assignTotal**, **increaseValue**, **doCheck**, **handleResult**, and **moveData** may simply translate the inner code line literally. If a name tells only **implementation syntax** without expressing **reason or rule**, separating it rarely adds information.

For instance, **calculateGoldDiscountCents** explains a policy; **multiplySubtotalByPointOne** describes a multiplication, while the 10% rate can still change. Rule-based names help locate edits and write tests.

### 3.5. Responsibilities Scattered Across Multiple Classes or Files

When helpers must all be edited together to change one rule, yet live across different services or utilities, fragmentation can lead to **Shotgun Surgery**. A class collecting dozens of unrelated helpers can lead to **Large Class**. When multiple modules rewrite similar small steps to avoid going through a helper chain, **Duplicate Code** appears.

What to look for is **whether reasons to change are scattered**, not whether function or file counts are large or small.

## 4. End-to-End Scenario: Calculating Shopping Cart Total

Suppose a retail system has the following requirements:

1. The cart must have at least one item; each item's quantity is a positive integer and unit price is a non-negative integer.
2. Calculate subtotal in **cents**; if the calculation exceeds safe integer limits, throw an error.
3. **Gold** customers get **10% off the item subtotal**; **Regular** customers get no discount. Discount is rounded to the nearest cent.
4. Orders get free shipping when **pre-discount item subtotal** is **10,000 cents** or more; below that, shipping is **500 cents**.
5. Grand total equals subtotal minus discount plus shipping fee; this example excludes taxes and vouchers.

This problem is small enough to observe the impact of function splitting without databases or network calls. These figures and conditions are **assumptions for the example**, not rules for every system.

### 4.1. Original Version: Multiple Steps Yet Smoothly Readable

~~~ts
type CartItem = {
  unitPriceCents: number;
  quantity: number;
};

type CustomerTier = "regular" | "gold";

type QuoteInput = {
  items: CartItem[];
  customerTier: CustomerTier;
};

type Quote = {
  subtotalCents: number;
  discountCents: number;
  shippingFeeCents: number;
  totalCents: number;
};

function quoteCart(input: QuoteInput): Quote {
  if (input.items.length === 0) throw new Error("EMPTY_CART");

  let subtotalCents = 0;
  for (const item of input.items) {
    if (
      !Number.isSafeInteger(item.unitPriceCents) ||
      item.unitPriceCents < 0 ||
      !Number.isSafeInteger(item.quantity) ||
      item.quantity <= 0
    ) {
      throw new Error("INVALID_ITEM");
    }

    subtotalCents += item.unitPriceCents * item.quantity;
    if (!Number.isSafeInteger(subtotalCents)) {
      throw new Error("AMOUNT_OVERFLOW");
    }
  }

  const discountCents = input.customerTier === "gold"
    ? Math.round(subtotalCents * 0.1)
    : 0;
  const shippingFeeCents = subtotalCents >= 10_000 ? 0 : 500;
  const totalCents = subtotalCents - discountCents + shippingFeeCents;

  return { subtotalCents, discountCents, shippingFeeCents, totalCents };
}
~~~

This code has **recognizable phases**: validate data and sum subtotal, compute discount, compute shipping fee, combine results. Everything sits in one function so readers can trace data flow top to bottom.

Do not conclude it needs splitting just by counting lines. If the team frequently changes discount or shipping policies independently, extracting those rules into functions with distinct names and contracts can help. If the flow is short, stable, and readable, keeping it as is can also be a good choice.

### 4.2. Mechanical Splitting: Shorter Function Body, Harder-to-Trace State

Suppose a maintainer's sole goal is "no function over a few lines." They create a context and split every operation into a helper:

~~~ts
type QuoteContext = {
  input: QuoteInput;
  subtotalCents: number;
  discountCents?: number;
  shippingFeeCents?: number;
  totalCents?: number;
};

function initContext(input: QuoteInput): QuoteContext {
  return { input, subtotalCents: 0 };
}

function checkItems(ctx: QuoteContext): void {
  if (ctx.input.items.length === 0) throw new Error("EMPTY_CART");
}

function addLine(ctx: QuoteContext, item: CartItem): void {
  if (
    !Number.isSafeInteger(item.unitPriceCents) ||
    item.unitPriceCents < 0 ||
    !Number.isSafeInteger(item.quantity) ||
    item.quantity <= 0
  ) {
    throw new Error("INVALID_ITEM");
  }
  ctx.subtotalCents += item.unitPriceCents * item.quantity;
  if (!Number.isSafeInteger(ctx.subtotalCents)) {
    throw new Error("AMOUNT_OVERFLOW");
  }
}

function setDiscount(ctx: QuoteContext): void {
  ctx.discountCents = ctx.input.customerTier === "gold"
    ? Math.round(ctx.subtotalCents * 0.1)
    : 0;
}

function setShipping(ctx: QuoteContext): void {
  ctx.shippingFeeCents = ctx.subtotalCents >= 10_000 ? 0 : 500;
}

function setTotal(ctx: QuoteContext): void {
  ctx.totalCents =
    ctx.subtotalCents - ctx.discountCents! + ctx.shippingFeeCents!;
}

function toQuote(ctx: QuoteContext): Quote {
  return {
    subtotalCents: ctx.subtotalCents,
    discountCents: ctx.discountCents!,
    shippingFeeCents: ctx.shippingFeeCents!,
    totalCents: ctx.totalCents!
  };
}

function quoteCartFragmented(input: QuoteInput): Quote {
  const ctx = initContext(input);
  checkItems(ctx);
  for (const item of input.items) addLine(ctx, item);
  setDiscount(ctx);
  setShipping(ctx);
  setTotal(ctx);
  return toQuote(ctx);
}
~~~

This version **can produce the same result** if always called in exact order. Yet the "neatness" of **quoteCartFragmented** hides substantial costs:

| Observation | Why Does It Cause Fragmentation? |
| --- | --- |
| **setTotal** takes no amounts or discount parameters | Must know which helpers already wrote to **ctx** |
| Fields **discountCents**, **shippingFeeCents**, **totalCents** may not exist yet | Context has multiple invalid intermediate states |
| **!** suppresses TypeScript's `undefined` check | Order-dependent contract is enforced only manually by the author |
| Helpers **setDiscount**, **setShipping**, **setTotal** only mutate one shared object | Outputs are invisible in signatures; hard to reuse independently |
| **toQuote** merely copies fields into an object | Adds another file/place to open without adding a business concept |
| Calling **setTotal** before **setShipping** | Can produce **NaN** at runtime due to arithmetic with `undefined` |

The **!** operator is TypeScript's *non-null assertion*: it only tells TypeScript to accept that the value is not `undefined`/`null`, **adding no runtime check**. Hence this usage masks a fragile contract. The example intentionally illustrates **problematic design**, not a recommended pattern.

A change to "free shipping from 12,000 cents" forces the editor to locate **setShipping**; yet to confirm the rule applies to pre-discount subtotal, they must also read **addLine**, **setDiscount**, **setTotal**, and execution order. Splitting increased reading effort even though the math barely changed.

### 4.3. Illustrating Hidden Dependencies

~~~mermaid
flowchart TD
    A["quoteCartFragmented"] --> B["initContext"]
    B --> C["checkItems"]
    C --> D["addLine: writes subtotal"]
    D --> E["setDiscount: reads subtotal, writes discount"]
    E --> F["setShipping: reads subtotal, writes shipping"]
    F --> G["setTotal: reads multiple fields, writes total"]
    G --> H["toQuote: reads all fields"]
~~~

The diagram looks linear, yet data dependencies (who writes which field and which step needs it later) **do not appear in helper signatures**. If helpers are split across multiple files, navigation cost grows further. This is a sign of refactoring-induced **temporal coupling**.

## 5. Splitting by Intent: Keeping Flow Clear and Encapsulating Policies

Another direction keeps the orchestrator short enough to show the overall formula while extracting **decisions that can change separately**. The code below reuses **CartItem**, **CustomerTier**, **QuoteInput**, and **Quote** from the previous section.

~~~ts
function calculateSubtotalCents(items: readonly CartItem[]): number {
  if (items.length === 0) throw new Error("EMPTY_CART");

  let subtotalCents = 0;
  for (const item of items) {
    if (
      !Number.isSafeInteger(item.unitPriceCents) ||
      item.unitPriceCents < 0 ||
      !Number.isSafeInteger(item.quantity) ||
      item.quantity <= 0
    ) {
      throw new Error("INVALID_ITEM");
    }
    subtotalCents += item.unitPriceCents * item.quantity;
    if (!Number.isSafeInteger(subtotalCents)) {
      throw new Error("AMOUNT_OVERFLOW");
    }
  }
  return subtotalCents;
}

function calculateDiscountCents(
  subtotalCents: number,
  tier: CustomerTier
): number {
  return tier === "gold" ? Math.round(subtotalCents * 0.1) : 0;
}

function calculateShippingFeeCents(subtotalCents: number): number {
  return subtotalCents >= 10_000 ? 0 : 500;
}

function quoteCart(input: QuoteInput): Quote {
  const subtotalCents = calculateSubtotalCents(input.items);
  const discountCents = calculateDiscountCents(
    subtotalCents, input.customerTier
  );
  const shippingFeeCents = calculateShippingFeeCents(subtotalCents);

  return {
    subtotalCents,
    discountCents,
    shippingFeeCents,
    totalCents: subtotalCents - discountCents + shippingFeeCents
  };
}
~~~

Here:

- **calculateSubtotalCents** validates item data and computes the sum, returning an explicit value rather than silently mutating a context.
- **calculateDiscountCents** expresses the **discount policy** with clear inputs and output; customer tiers can be tested independently.
- **calculateShippingFeeCents** owns the **free-shipping condition**, which has a different reason to change from discounts.
- **quoteCart** displays the overall flow and how decisions combine, without offloading simple object construction into another helper.

**calculateDiscountCents** is just one expression yet **still meaningful** if the discount rule is a policy worth naming or likely to change independently. If the policy is very simple, stable, and used in one context only, the team could also keep the expression inline inside **quoteCart**. A meaningful name is a reason to consider extracting; **extraction is not mandatory**.

### 5.1. Explicit Data Flow

~~~mermaid
flowchart LR
    A["Cart items"] --> B["calculateSubtotalCents"]
    B --> C["subtotalCents"]
    C --> D["calculateDiscountCents"]
    C --> E["calculateShippingFeeCents"]
    D --> F["discountCents"]
    E --> G["shippingFeeCents"]
    C --> H["quoteCart: builds Quote"]
    F --> H
    G --> H
~~~

Pricing functions take values and **return results**. They do not require a context prepared by prior calls. Readers understand the business flow right inside **quoteCart**, and open helpers only when needing specific formulas.

### 5.2. Evaluating the Three Versions Against Change Goals

| Aspect | One Cohesive Function | Mechanical Splitting | Purposeful Splitting |
| --- | --- | --- | --- |
| Reading main path | All steps visible in place | Must trace through many helpers | Sequence visible via policy names |
| Data flow | Mainly local variables | Shared mutable context | Data passed via explicit inputs/outputs |
| Changing discount policy | Open one multi-part function | Must know helpers and call order | Open the exact policy function |
| Testing policy alone | May require calling entire function | Helper requires setting up context in right state | Can test policy function independently |
| Design risk | May gradually grow long with features | Temporal coupling, intermediate states, navigation overhead | Extra functions yet with clear names and contracts |
| Needs immediate change? | Depends on real friction | Should review boundaries when real cost appears | Fits when policies have separate reasons to change |

You cannot conclude the third version is always superior for every system size. The comparison focuses on **clarity of responsibilities and data flow**, not line count.

## 6. When Does Splitting Actually Improve Readability?

There are cases where short helpers are great expressive tools, even when called only once:

### 6.1. Helper Name Names a Business Decision

A condition can be very short yet hard to interpret when written inline:

~~~ts
if (order.paid && !order.cancelled && order.totalCents >= 10_000) {
  releaseShipment(order);
}
~~~

If the business has the concept of **eligible for shipment**, a named function clarifies it:

~~~ts
function canReleaseShipment(order: Order): boolean {
  return order.paid &&
    !order.cancelled &&
    order.totalCents >= 10_000;
}

if (canReleaseShipment(order)) {
  releaseShipment(order);
}
~~~

**Order** here is an illustrative type with the three properties shown in the condition. Extracting helps if **canReleaseShipment** genuinely represents a policy and the name accurately reflects the condition. If the 10,000-cent threshold is merely test data or the condition does not belong to shipping rules, such naming can mislead.

### 6.2. A Block Has Distinct Invariants or Algorithms

For example, digital signature handling, parsing, or risk scoring may merit a separate function even while logic is currently small. The benefit is protecting contracts and testing independently: which inputs are valid, what error types occur, and how the algorithm can be swapped or upgraded.

### 6.3. A Block Contains Side Effects Needing Isolation

Saving data, sending notifications, updating caches, and calling APIs have distinct failure boundaries. Extracting into appropriate components can reduce coupling and aid testing. However, **shifting call sites or transactions** during extraction can alter observable behavior.

### 6.4. A Block Is Truly Shared by Multiple Places Under the Same Rule

If checkout and invoicing use the same discount policy, extracting the policy to one place prevents **Duplicate Code**. Yet two places multiplying by 10% are not guaranteed to be the same business knowledge; if reasons to change differ, sharing one helper creates wrong coupling.

## 7. When Should Steps Stay Close Together?

Not every chain of operations needs its own function per step. Some steps readers **need to see side by side** to understand properly:

- **Check-then-update pairs** jointly protecting an invariant.
- **A sequence of algorithmic transforms** whose meaning is clear only when ordering and intermediate values are visible.
- **Steps inside one transaction** that must be reasoned about as an atomic unit.
- **Error-handling and resource-cleanup branches** placed next to error-raising operations so guarantee limits are clear.
- **Simple result-construction expressions** right after required values have been computed.

### 7.1. Transaction Example: Never Split Past the Atomicity Boundary

Suppose the application requires **deducting inventory and saving the order in the same transaction**. The following illustrative snippet keeps the business boundary visible:

~~~ts
async function placeOrder(
  request: PlaceOrderRequest,
  transaction: TransactionRunner
): Promise<SavedOrder> {
  return transaction.run(async tx => {
    await reserveInventory(tx, request.items);
    return saveOrder(tx, request);
  });
}
~~~

**PlaceOrderRequest**, **TransactionRunner**, **SavedOrder**, and inventory/save operations are illustrative system contracts. Key point: **reserveInventory** and **saveOrder** run in **the same `tx`**, and order is part of behavior.

Splitting into **prepareOrder()**, **doStock()**, **finishOrder()** where each helper opens its own transaction can break atomicity. Putting **send email** inside the transaction or moving it outside without revisiting failure and retry strategy can also change behavior. Splitting functions is refactoring only when **contracts, errors, side-effect order, and transaction boundaries remain preserved**.

### 7.2. A Reasonable Orchestrator Still Has Multiple Calls

A use case may call **validateRequest**, **quoteOrder**, **persistOrder**, and **scheduleReceipt** because it owns **the workflow**, while other components own **policies** or **integrations**. This is not inherently fragmentation. Check whether helpers have clear interfaces and stable responsibilities, rather than being a chain of steps unreadable without opening every function.

## 8. Signals to Inline Back or Extract Further

Evaluate against a concrete requirement rather than standalone length:

| Question | Signal to Revisit Boundaries | Candidate Action |
| --- | --- | --- |
| Can intent be read right at the call site? | Names like **doA**, **setValue**, **executeStep**; must open every helper | Rename by domain meaning or inline meaningless helpers |
| How does data cross boundaries? | Consecutive helpers only mutate fields in a context | Convert to parameters and return values, or keep transforms local |
| Can a helper be used independently? | Only works after two or three other specific calls | Merge step group; design API protecting valid states |
| Which steps change for the same reason? | Editing rule A requires editing helpers across multiple files | Consolidate ownership of A |
| How many file/definition switches to read one requirement? | Many switches just to understand one short calculation | Keep related steps together; remove zero-value delegation layers |
| Do tests describe behavior? | Tests require constructing obscure context state or calling helpers in sequence | Test via business contract; eliminate invalid intermediate states |
| Do helpers have distinct error/side-effect boundaries? | Merging would hinder error management or alter transactions | Keep needed boundaries and clarify contracts |

**Inline Method / Inline Function** can be the right technique if a helper merely hides an obvious expression and its name adds no meaning. **Extract Function** fits when a block has an independent responsibility or nameable policy. **Move Method** fits when behavior requires data/invariants of another object. **Extract Class** should be chosen only for genuinely distinct responsibility groups, not merely to "hold helpers."

## 9. Verifying with Tests, Change History, and Metrics

### 9.1. Tests Before Restructuring

For the pricing example, tests should protect **outputs, edge conditions, and errors**, without coupling to helper counts:

~~~ts
import assert from "node:assert/strict";

const goldCart: QuoteInput = {
  customerTier: "gold",
  items: [{ unitPriceCents: 3_000, quantity: 3 }]
};

assert.deepEqual(quoteCart(goldCart), {
  subtotalCents: 9_000,
  discountCents: 900,
  shippingFeeCents: 500,
  totalCents: 8_600
});

assert.deepEqual(quoteCart({
  customerTier: "regular",
  items: [{ unitPriceCents: 10_000, quantity: 1 }]
}), {
  subtotalCents: 10_000,
  discountCents: 0,
  shippingFeeCents: 0,
  totalCents: 10_000
});

assert.throws(
  () => quoteCart({ items: [], customerTier: "gold" }),
  /EMPTY_CART/
);
~~~

These assertions illustrate outputs of **the original version or the intent-split version** (each used separately, since both declare **quoteCart**). Before refactoring, also verify Gold cases right around the 10,000-cent threshold, rounding, negative numbers, non-integer quantities, and overflow. Protect **the meaning that free shipping is based on pre-discount subtotal**, because extracting functions can accidentally switch the input to post-discount total.

Behavior tests should not couple tightly to internal details like **setDiscount** or **toQuote**. If tests know too many internal helpers, structural changes break tests even when end-to-end behavior remains right.

### 9.2. Choose Measurements by Question, Not Arbitrary Thresholds

| Observed Data | Helps Answer | Limitations |
| --- | --- | --- |
| Function line count | Which code regions are long enough to inspect? | Reducing lines may merely move code elsewhere |
| Branch complexity, nesting depth | Are decision paths hard to verify? | Extracting functions can lower local numbers while whole-flow difficulty stays unchanged |
| Helper count and call-chain depth | How many layers must readers traverse for one requirement? | Deep call chains can be valid if each layer hides a real responsibility |
| File switches while reading a requirement | Is the flow spread across too many places? | IDE tooling and reader familiarity affect results |
| Intermediate states, context assignments | Are order-dependent data links hidden? | Context can be valid if it is a genuine business entity |
| Files commonly edited together in PRs | Is one reason to change spreading across many places? | Large commits bundle reasons; inspect requirement details |
| Handling time, review time, regression bugs | Did refactoring reduce real cost? | Influenced by requirement difficulty, team, process, and test level |

You can measure **before and after** a comparable change, such as "change free shipping threshold." Have a teammate unfamiliar with the code answer: "Where is this rule, what are its inputs, and does it affect discounts?" Observe how many places they open and any misunderstandings, treating results as **qualitative evidence**, not an exact measurement.

### 9.3. Hypothetical Cost Comparison Example

Suppose changing a fee rule requires:

| Activity | After Mechanical Splitting | After Clarifying Boundaries |
| --- | ---: | ---: |
| Locating where policy is owned | 50 min | 15 min |
| Understanding data and dependency order | 45 min | 15 min |
| Editing and reviewing code | 40 min | 30 min |
| Testing affected behavior | 45 min | 40 min |
| **Total** | **180 min** | **100 min** |

These are **illustrative figures**, not actual measurements. They show cost is not only in writing code. Before refactoring, weigh expected benefits for future changes against upfront cost, regression risk, and test confidence. If a code area rarely changes or is hard to verify, keeping it and adding tests may be better.

## 10. Workflow for Fixing an Already Fragmented Flow

### Step 1: Rewrite the Flow's Intent in Business Language

For example: "Validate cart → calculate subtotal → apply discount policy → calculate shipping fee → return quote." If you cannot write the sequence at this level of meaning, understand the contract before editing code.

### Step 2: Map Data Flow and Side Effects

Note what each helper **reads, writes, and returns**, and which helper runs validly only after another. Mark API calls, database writes, transactions, retries, and error conditions. This exposes hidden temporal coupling in contexts.

### Step 3: Find Boundaries with Real Reasons to Change

Separate **discount rules** from **shipping rules**, and both from **constructing a result object**. Two policies can change independently so extracting them makes sense. An assignment serving only the very next line may belong in the same function.

### Step 4: Pick the Smallest Clarifying Action

- **Inline Function** when a helper adds no meaning or only creates indirection.
- **Rename Method / Variable** when boundaries make sense yet names fail to express intent.
- **Extract Function** when there is a distinct policy, invariant, algorithm, or test point.
- **Move Method / Extract Class** when behavior sits away from the owner of its data or responsibility.
- **Eliminate temporary-passing context** if replaceable with immutable values and explicit returns; keep context if it is a domain model with a real lifecycle.

### Step 5: Refactor Piece by Piece, Preserving Behavior

Lock expectations with tests first; change one small group; run tests. Check errors, side effects, rounding, timing, and operation order. **Refactoring does not automatically include changing business conditions**, such as changing the Gold discount rate or free shipping threshold.

### Step 6: Re-Read as a Newcomer

Read from the entry call and ask: "Do I know what the flow does without opening every helper?", "To edit policy A, which parts must I understand?", "Which parts still depend on implicit ordering?" If clarity has not improved, rethink boundaries instead of splitting further.

## 11. Relationship to Other Code Smells

| Code Smell | Relationship to Mechanical Splitting | Question to Avoid Mechanical Fixes |
| --- | --- | --- |
| **Long Method** | Trigger making teams want to extract; wrong extraction worsens the flow | Which parts genuinely carry distinct intent or responsibility? |
| **Large Class** | Local variables turned into fields and helpers piled into one big class | Is the class holding temporary steps of one workflow instead of guarding a clear invariant? |
| **Duplicate Code** | When helpers are awkward or semantically off, teams copy logic elsewhere | Do those copies represent the exact same business rule? |
| **Feature Envy** | Helpers moved to utilities still read deeply into another object's data | Does the behavior belong on the object owning the data? |
| **Shotgun Surgery** | One decision shattered into helpers across files, forcing mass edits per rule change | Can the decision source be brought to one boundary without wrongly merging other responsibilities? |

These smells do not form an inevitable causal chain. Mechanical splitting **can** expose or create new issues, yet concluding requires checking the impact of **concrete requirements** on real code.

## 12. Recognition Exercises and Suggested Solutions

### Exercise 1: One Long Function or Meaningless Chain?

~~~ts
function printInvoice(invoice: Invoice): string {
  const text = initText();
  addHeader(text, invoice);
  addLines(text, invoice);
  addFooter(text, invoice);
  return text.value;
}
~~~

**Question:** Is this definitely mechanical splitting?

**Hint:** Not enough to conclude. If **addHeader**, **addLines**, and **addFooter** encapsulate document sections with separate formatting rules, they are meaningful boundaries. If each function appends one tiny string, all share a mutable context, and all always change together, keeping content closer or using clear string-returning functions can be easier to read. Check output construction, tests, and change history.

### Exercise 2: Spotting Temporal Coupling

~~~ts
type SummaryContext = {
  amount?: number;
  tax?: number;
  total?: number;
};

function setTax(ctx: SummaryContext): void {
  ctx.tax = ctx.amount! * 0.1;
}

function setTotal(ctx: SummaryContext): void {
  ctx.total = ctx.amount! + ctx.tax!;
}
~~~

**Question:** What happens when calling **setTotal** before **setTax**? How can the contract change?

**Hint:** Unassigned **ctx.tax** can turn **total** into **NaN**. The **!** does no runtime check. If these are purely calculations, a number-returning **calculateTax(amount)** and **calculateTotal(amount, tax)** with explicit inputs reduce order coupling. You can also combine both expressions in one function when there is no independent reason to change.

### Exercise 3: Should a One-Line Expression Be Extracted?

~~~ts
function hasFreeShipping(subtotalCents: number): boolean {
  return subtotalCents >= 10_000;
}
~~~

**Question:** Is this one-line function "too small"?

**Hint:** Not automatically. It names a policy likely to change and possibly used in multiple places. If free shipping eligibility is governed here and callers share the exact same policy, this is a reasonable boundary. If it merely hides a local comparison against a value already clear in context, inlining can also work. Verify **policy ownership** first.

### Exercise 4: Which Test Protects Extraction?

Someone refactors a quote function by passing **post-discount total** into the shipping fee function instead of pre-discount subtotal.

**Hint:** Testing a Gold order with an item subtotal of exactly **10,000 cents** catches the bug: per requirements, shipping fee must be **0**, even though post-discount subtotal is only **9,000 cents**. Output tests at business boundaries are more useful than coupling tests to helper counts or how helpers are called.

### Exercise 5: When Should Helpers Be Re-Merged?

In a data processing method, four helpers **readValue**, **setTemp**, **setResult**, and **copyResult** live in four files, are called only in one chain, and have no other callers.

**Hint:** Measure how many places must be read to understand one change, list inputs/outputs, and determine whether each helper owns a separate rule. If they are merely expression steps of one decision and merging preserves side-effect boundaries and invariants, **Inline Function** followed by renaming the main variable/function can be the smallest fix.

## 13. Key Takeaways

**A short function is not automatically easy to understand; many small functions do not automatically yield good design.** Mechanical function splitting becomes a problem when extraction merely hides syntax, obscures data flow and execution order, or scatters one responsibility across many places.

When diagnosing Long Method, examine **intent, responsibility boundaries, data, error conditions, tests, and change history**. Keep steps that belong together close together; extract policies, algorithms, or side effects that have genuinely clear contracts. Apply **Inline Function, Rename, Extract Function, Move Method**, or other techniques according to verified problems. The goal after refactoring is **readers grasping the main path faster and modifying rules more safely**, not hitting a line-count target.
