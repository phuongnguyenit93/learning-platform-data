# Evaluating the Cost of Navigating Too Many Files and Objects

When modifying a small rule, a developer sometimes has to open six files, follow five objects, and jump across multiple methods just to find **the single line that actually determines the result**. That design may have split classes very "formally," yet maintainers still spend significant time tracing the execution flow. This is a sign worth examining in the **low-value structures** category: intermediate components that increase reading, editing, and testing costs without demonstrating an independent responsibility.

This lesson belongs to the **Low-Value Structures** chapter in the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module aims at identifying code smells such as **Long Method**, **Large Class**, **Duplicate Code**, **Feature Envy**, and **Shotgun Surgery**, verifying them with context, tests, and metrics, and choosing appropriate refactorings. This lesson explores an important design question:

> **What value does each file, class, and object along a request execution path provide, and is the navigation cost to understand or modify behavior proportional to that value?**

There is no rule stating "more than three layers is wrong" or "fewer files is always better." An adapter class protecting an external service contract can be worthwhile even at a few lines. Conversely, four classes merely calling one another without adding meaning can make work harder.

## 1. What Is Navigation Cost?

**Navigation cost** is the effort required to trace execution paths and decisions when reading, debugging, reviewing, or modifying a feature. It includes switching across files, methods, classes, interfaces, configurations, and dependency registration sites.

Imagine receiving a request:

> "Change the current VIP discount rate from 10% to 12%, without affecting shipping fees or already-issued invoices."

To do it properly, you must locate where the rate is decided, identify where the result is used, understand current behavior, update the rule, and run tests. A sound structure lets you do that without reading the entire system.

Navigation cost often shows up as:

- **Context switches:** stepping from controller through facade, service, manager, executor, and strategy before seeing the calculation.
- **Difficulty identifying ownership:** multiple classes carry names like `OrderService`, `OrderManager`, `OrderProcessor`, yet it is unclear which class makes the business decision.
- **Cost of reconstructing control flow:** having to inspect factories, registries, dependency injection, or runtime configuration just to know which implementation is actually invoked.
- **Change propagation cost:** changing a small contract requires editing constructors, interfaces, adapters, mocks, and multiple files with no independent behavior.
- **Testing cost:** a pure calculation requires assembling unrelated mocks, containers, or fixtures.
- **Review and debugging cost:** reviewers must open many files to understand one change; stack traces contain pointless forwarding frames.

**Do not confuse navigation cost with runtime execution cost.** Opening six files does not mean the application runs slowly; adding an extra function call in many runtimes can also be optimized away. By contrast, splitting across network services introduces real operational cost. Both types of cost require separate evidence.

### 1.1. File Count Is Only an Initial Signal

| Structure | Can Provide Value | Can Increase Cost |
| --- | --- | --- |
| One large file holding many tasks | Easy to see the whole workflow in one place | Mixes multiple reasons to change; risks **Large Class/Long Method** |
| Multiple files split by clear responsibility | Easy to locate edit sites; isolates I/O and business rules | Adds file switching when viewing end-to-end flow |
| Multiple files that only forward calls | Little benefit if no contract or boundary is added | Hard to trace and creates unnecessary config/fixtures |
| Interface at an I/O boundary | Isolates external dependencies, supports testing and swapping implementations | Requires tracing implementations and injection config |
| Adapter for a legacy API | Preserves compatibility, supports consumer migration | Needs lifecycle docs; without consumers, can become a **Middle Man** |

The goal is not **minimizing file count**, but **optimizing the ability to locate the right owner, preserve contracts, and make safe changes**.

## 2. Code Smells That Commonly Lengthen Paths With Little Value

### 2.1. Middle Man — A Class Acting Only as a Forwarder

**Middle Man** is the sign of a class spending most of its effort forwarding calls to another object while rarely making decisions or protecting a contract.

~~~ts
class CustomerNameFacade {
  constructor(private readonly service: CustomerNameService) {}

  getDisplayName(customerId: string): Promise<string> {
    return this.service.getDisplayName(customerId);
  }
}
~~~

If this facade is only used inside one internal module, performs no protocol translation, access control, version protection, or dependency boundary isolation, its value should be questioned.

Yet the same delegation snippet can **be valuable** if the facade is a public API keeping signatures stable for dozens of consumers, an authorization checkpoint, or a shield against an external SDK. Do not judge from method line count.

### 2.2. Lazy Class — A Class Without Enough Responsibility to Justify Its Cost

A `DateTitleFormatter` class with a single method calling `date.toISOString()`, no invariants, and no special contract may be a **Lazy Class**. It adds a name and a file to look up without expressing new meaning.

However, an `OrderId` type with few lines that enforces formatting and prevents mix-ups with `CustomerId` can be very useful. A class's value lies in **invariants and semantics**, not method count.

### 2.3. Speculative Generality — Generalizing for Unseen Needs

For example, a system has only one pricing rule yet already defines:

- `IPriceStrategy`;
- `DefaultPriceStrategy`;
- `PriceStrategyFactory`;
- `PriceStrategyRegistry`;
- `PriceStrategyResolver`.

Without real needs for plugins, multiple strategies, or runtime configuration, readers must understand more machinery than the problem being solved. That can be **Speculative Generality**: paying upfront for unproven extensibility.

An interface with only one implementation **is not wrong by default**. It can be a necessary boundary between core logic and databases, brokers, payment gateways, or external systems. Check the specific purpose.

### 2.4. Message Chains — Traversing Many Objects to Reach One Piece of Data

~~~ts
const currency =
  order.customer.profile.preferences.billing.currency;
~~~

Long access chains expose callers to the internal structure of many objects. When `profile` or `preferences` changes shape, multiple callers may break. That is a form of **Message Chains**, which can drag along **Feature Envy** and Shotgun Surgery.

A purposeful API like `order.billingCurrency()` can sometimes hide internal structure. Yet do not apply it mechanically: for read-only DTOs, or when `currency` is intentionally public in a data contract, direct access may fit.

### 2.5. Intermediate Layers That Both Add Indirection and Obscure Ownership

An `OrderHelper` passing data to `OrderManager`, which calls `OrderExecutor`, can complicate the flow while obscuring where invariants are enforced. If maintainers must search past generic names to find business conditions, the problem is **a path through vague responsibilities**, not merely physical distance between files.

## 3. Running Example: Five Files to Perform One Calculation

Suppose an application supports only one rule for calculating the **current payable merchandise amount**: VIP customers receive a 10% discount, while standard customers receive none. Unit prices are in cents and quantities are non-negative integers; totals fit within JavaScript's safe integer range. There is no I/O; this rule does not call a database or API.

The feature was originally split across five files. The middle classes exist due to a speculative design anticipating "we might need extra layers later," yet currently hold no independent behavior.

### 3.1. Before: A Path With Too Many Intermediate Layers

**File 1 — `domain/pricing.ts`:** the only place actually performing the calculation.

~~~ts
// domain/pricing.ts
export type Quote = Readonly<{
  tier: "standard" | "vip";
  lines: readonly Readonly<{
    unitPriceCents: number;
    quantity: number;
  }>[];
}>;

export function calculatePayableCents(quote: Quote): number {
  const subtotal = quote.lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity,
    0
  );
  const payableBps = quote.tier === "vip" ? 9_000 : 10_000;
  return Math.round(subtotal * payableBps / 10_000);
}
~~~

**File 2 — `application/quote-executor.ts`:** merely calls the calculation function.

~~~ts
// application/quote-executor.ts
import {
  calculatePayableCents,
  type Quote,
} from "../domain/pricing";

export class QuoteExecutor {
  execute(quote: Quote): number {
    return calculatePayableCents(quote);
  }
}
~~~

**File 3 — `application/quote-service.ts`:** merely calls the executor.

~~~ts
// application/quote-service.ts
import type { Quote } from "../domain/pricing";
import { QuoteExecutor } from "./quote-executor";

export class QuoteService {
  constructor(private readonly executor: QuoteExecutor) {}

  getPayableCents(quote: Quote): number {
    return this.executor.execute(quote);
  }
}
~~~

**File 4 — `application/quote-facade.ts`:** forwards the call again.

~~~ts
// application/quote-facade.ts
import type { Quote } from "../domain/pricing";
import { QuoteService } from "./quote-service";

export class QuoteFacade {
  constructor(private readonly service: QuoteService) {}

  getPayableCents(quote: Quote): number {
    return this.service.getPayableCents(quote);
  }
}
~~~

**File 5 — `entry/get-quote.ts`:** public API called by the application.

~~~ts
// entry/get-quote.ts
import type { Quote } from "../domain/pricing";
import { QuoteExecutor } from "../application/quote-executor";
import { QuoteService } from "../application/quote-service";
import { QuoteFacade } from "../application/quote-facade";

const facade = new QuoteFacade(
  new QuoteService(new QuoteExecutor())
);

export function getQuotePayableCents(quote: Quote): number {
  return facade.getPayableCents(quote);
}
~~~

Path of a single call:

~~~mermaid
flowchart LR
    A["getQuotePayableCents"] --> B["QuoteFacade"]
    B --> C["QuoteService"]
    C --> D["QuoteExecutor"]
    D --> E["calculatePayableCents"]
    E --> F["Return value"]
~~~

To change the VIP policy, a maintainer must step through the entire chain to find `payableBps`. The three middle classes perform no validation, no data transformation, no I/O, hold no versioned contract, and coordinate no additional steps.

**Diagnosis:** this is a classic candidate for Middle Man and Speculative Generality. We have concrete evidence of **three forwarding layers without independent responsibilities**. There is no need to claim every multi-file design is wrong.

### 3.2. Viewing Each Layer Through a Value Matrix

| Component | Makes a Business Decision? | Shields an Unstable Dependency? | Holds a Separate Contract? | Preliminary Assessment |
| --- | :---: | :---: | :---: | --- |
| `domain/pricing.ts` | Yes | Not needed | Yes: current pricing rule | **Should keep** |
| `QuoteExecutor` | No | No | No | Removal candidate |
| `QuoteService` | No | No | No | Removal candidate |
| `QuoteFacade` | No in example | No | No separate consumer yet | Removal candidate |
| `entry/get-quote.ts` | No | Can serve as application API boundary | Yes: public function name in use | **Consider keeping** |

This assessment depends on the given information. If `QuoteFacade` were actually an API consumed by external systems, the conclusion about it would have to be revisited. **A layer's value lies not only in its method body, but also in its architectural contract and responsibility.**

## 4. After Refactoring: Shorten the Path While Preserving Behavior

Because the intermediate classes in the example have no independent responsibility, we can keep `domain/pricing.ts` and the entry function used by callers. Refactored version:

~~~ts
// entry/get-quote.ts
import {
  calculatePayableCents,
  type Quote,
} from "../domain/pricing";

export function getQuotePayableCents(quote: Quote): number {
  return calculatePayableCents(quote);
}
~~~

Path after the change:

~~~mermaid
flowchart LR
    A["getQuotePayableCents"] --> B["calculatePayableCents"]
    B --> C["Return value"]
~~~

We still preserve **two purposeful boundaries**:

- **`entry/get-quote.ts`:** the API name already used by application callers.
- **`domain/pricing.ts`:** the owner of the pricing rule and input invariants.

The three forwarding-only classes can be removed **if no consumers or other contracts depend on them**. If they are public APIs imported by other packages, removing them is a **compatibility change** requiring a migration plan, not a pure internal refactoring.

### 4.1. What Must Stay Unchanged?

- The signature of `getQuotePayableCents(quote)` and its return type.
- The rule that VIP customers pay 90% of the subtotal and standard customers pay 100%.
- Rounding via `Math.round` **after summing**.
- Not mutating the input `quote` object.
- Errors and input preconditions established by the prior contract.
- Adding no I/O, and not changing how policy versions are resolved.

When refactoring a real system, also inspect call ordering, logs, tracing, security, transactions, errors, and dependency injection if old layers handled them. **You cannot delete a layer with real behavior just because its name looks generic.**

### 4.2. Tests Protecting Behavior From the Caller's Perspective

Vitest example for the public API in `entry/get-quote.ts`:

~~~ts
// entry/get-quote.test.ts
import { describe, expect, it } from "vitest";
import { getQuotePayableCents } from "./get-quote";

describe("getQuotePayableCents", () => {
  it("charges standard customers the full subtotal", () => {
    expect(
      getQuotePayableCents({
        tier: "standard",
        lines: [{ unitPriceCents: 5_000, quantity: 2 }],
      })
    ).toBe(10_000);
  });

  it("gives VIP customers a 10% discount", () => {
    expect(
      getQuotePayableCents({
        tier: "vip",
        lines: [
          { unitPriceCents: 2_000, quantity: 2 },
          { unitPriceCents: 1_000, quantity: 1 },
        ],
      })
    ).toBe(4_500);
  });

  it("rounds the payable amount", () => {
    expect(
      getQuotePayableCents({
        tier: "vip",
        lines: [{ unitPriceCents: 105, quantity: 1 }],
      })
    ).toBe(95);
  });

  it("returns 0 for an empty cart", () => {
    expect(getQuotePayableCents({ tier: "vip", lines: [] }))
      .toBe(0);
  });
});
~~~

Tests at the public API level are kept before and after refactoring, helping catch any wrong results caused by removing intermediate layers. In this example, tests need not mock facade, service, or executor because they perform no I/O and hold no independent behavior.

**Limitation:** unit tests do not prove every consumer imports properly or that deleting a class does not break a package's public API. For published libraries, add compatibility tests and search for imports still depending on old classes before removing them.

### 4.3. Evaluating Before and After With Proper Focus

| Criterion | Before | After | Meaning |
| --- | --- | --- | --- |
| Call path from entry to calculation | Goes through three forwarding objects | Calls the domain function directly | Reduces indirection |
| Where VIP rate is decided | `domain/pricing.ts` | Still in `domain/pricing.ts` | Single source of truth preserved |
| Instantiating dependencies | Must construct three objects | No intermediate objects needed | Fewer configs and fixtures |
| `getQuotePayableCents` API | Preserved | Preserved | Boundary callers stay stable |
| Pricing rule tests | Testable via entry | Still testable via entry | Observable behavior preserved |
| Coupling risk | Serial classes depending on the same `Quote` type | Fewer sites to maintain | Easier to locate change paths |

These are **structural outcomes of the example**, not measurements from a real project. To conclude that system maintainability improved, observe review time, change history, regressions, and code comprehension after the edit.

## 5. When Are Multiple Layers **Necessary**?

An intermediate layer can be short yet very valuable if it creates a **responsibility boundary**, protects **invariants**, or isolates something prone to change.

### 5.1. Adapter Shielding Core Logic From SDKs or External Systems

Suppose the application submits payments via a provider SDK. Domain services should not directly import complex SDK request/response types. An adapter can translate data, normalize errors, and hold integration decisions.

~~~ts
// Contract the application needs; does not expose SDK types.
interface PaymentPort {
  charge(input: {
    orderId: string;
    amountCents: number;
  }): Promise<{ paymentId: string }>;
}

class CheckoutService {
  constructor(private readonly payments: PaymentPort) {}

  async pay(orderId: string, amountCents: number): Promise<string> {
    const result = await this.payments.charge({
      orderId,
      amountCents,
    });
    return result.paymentId;
  }
}
~~~

In this example, `PaymentPort` is a meaningful boundary despite being a short interface. The outer implementation can use the provider SDK, handle timeouts, and map errors according to contract. **Do not assume `charge` automatically guarantees idempotency, transactions, or payment safety**; those requirements must be designed, implemented, and tested separately.

### 5.2. Orchestration Layer Coordinating a Real Use Case

An application service may coordinate pricing, saving a transaction, and emitting events. It owns **ordering**, **error-handling policy**, and **the business workflow**. It is not a Middle Man just because it performs few calculations itself.

Example:

~~~ts
async function completeCheckout(
  order: Order,
  pricing: PricingPort,
  receipts: ReceiptRepository,
  events: OrderEventPublisher
): Promise<Receipt> {
  const receipt = pricing.calculate(order);
  await receipts.save(receipt);
  await events.publishPaid(receipt.orderId);
  return receipt;
}
~~~

The types here are illustrative. In real transactions, "save then publish event" can partially fail; appropriate outbox, retry, and idempotency mechanisms must be designed. What matters is that the use case **owns an independent orchestration responsibility**, so keeping this layer helps readers understand the workflow rather than scattering it.

### 5.3. Compatibility Layers, Security Policies, and Team Ownership

A facade may exist to:

- Keep legacy API signatures while consumers migrate.
- Enforce access control at a trusted boundary.
- Convert data formats between v1 and v2.
- Provide a stable interface for a component owned by another team.
- Hide frequently changing details of an external service.
- Support deployment/rollback strategies or ownership separation for operational reasons.

These purposes must be **verified via code, contracts, and actual processes**. A comment reading "for easier future extension" does not justify adding two layers; by contrast, a contract used by dozens of clients is strong evidence to keep it.

### 5.4. Generated Code and Framework-Mandated Structure

Some frameworks or generators produce controller, service, binding, DTO, or proxy files from predefined templates. Multiple forwarding classes may appear, yet the source of truth lies in a schema or configuration. If outputs are regenerated, editing or deleting them directly can be overwritten; check supported extension mechanisms.

The file count of generated code does not equate to the number of places humans must maintain independently. Find the **durable place of change** and assess real operational cost.

## 6. Diagnosing via Dependency Graphs and Change Flows

Instead of counting files across a project, pick **one concrete requirement** and trace the path to execute and change it.

### 6.1. Mapping the Path From Observed Behavior

Consider a request to change the free-shipping threshold:

1. Start where users observe the behavior (API/UI/job).
2. Find the entry point and identify direct calls.
3. Follow the branches that can actually run in this case.
4. Note where each node **decides**, **transforms**, **validates**, **orchestrates**, or merely **delegates**.
5. Find where the rule's source of truth lives and which tests protect it.
6. Check which classes/files must be edited when the rule changes, versus which only need to be read.

**Do not treat every edge in the graph as equal.** A database call, an interface hiding an external dependency, and a logic-free forwarding call carry very different values.

### 6.2. Classifying Nodes by Value

| Node Type in Path | Example | Question to Decide Keeping |
| --- | --- | --- |
| **Rule owner** | `ShippingPolicy.calculateFee` | Is this the true source of truth for the rule? |
| **I/O boundary** | `PaymentAdapter`, `ReceiptRepository` | Does it isolate external dependencies, data, and errors? |
| **Orchestrator** | `CheckoutService` | Does it enforce step ordering, transaction boundaries, or error policies? |
| **Versioned contract** | `LegacyOrderFacade` | Are consumers/compatibility conditions confirmed? |
| **Data mapper** | `ExternalCustomerMapper` | Does it translate between two semantically different models? |
| **Pure forwarder** | `XManager.process` calling `YService.process` | If removed, is any boundary or behavior lost? |
| **Registry/factory** | `HandlerRegistry` | Are there multiple implementations or real runtime selection? |

### 6.3. An Illustrative Calculation to Prioritize Review

Suppose a flow consists of:

~~~text
HTTP handler
  -> RequestAdapter
  -> QuoteFacade
  -> QuoteService
  -> QuoteExecutor
  -> PricingPolicy
  -> result
~~~

While reading, the team notes `RequestAdapter` validates the schema; `PricingPolicy` decides pricing; the three middle classes only pass calls along. Instead of declaring "6 layers must be a bug," try:

- Counting **pure delegation hops** along the path (e.g., 3).
- Checking **comprehension path length to edit a rule** (e.g., entry → 4 files to the owner).
- Checking **actual edit sites** in a pricing-change PR (e.g., 1 policy file and 1 test file; not the same as files read).
- Noting the **lifecycle of forwarding layers**: are there external consumers or new responsibilities?

These are illustrative numbers for asking questions, **not standard thresholds**. A longer path with clear business boundaries can still be easier to maintain than one giant 300-line function.

## 7. Using History, Tests, and Metrics to Find Real Cost

The metrics below help pinpoint areas needing improvement. Never use a single number in isolation to automatically delete classes.

| Metric / Evidence | What Can It Indicate? | Limitation |
| --- | --- | --- |
| **Forwarding call steps** | Does the path contain layers without independent behavior? | Contract-protecting layers remain worth keeping even if only forwarding |
| **Call path depth / files opened** | How many locations must a maintainer read to find a rule? | IDEs, docs, and team familiarity strongly influence effort |
| **Objects/classes instantiated** | Is there unnecessary config or test fixture overhead? | DI can wire automatically; some I/O boundaries are essential |
| **Co-change and code churn** | Does a small change frequently touch multiple wrappers/contracts? | Broad protocol changes can be legitimate |
| **Regression frequency** | Do layers cause wiring mistakes, mapping bugs, or dropped error handling? | Bugs must be tied to specific root causes |
| **Review and debugging time** | Do maintainers struggle to trace behavior and find owners? | Affected by requirement complexity and codebase familiarity |
| **Testing and mocks** | Do pure calculation tests need full containers or network fakes? | Integration tests are still necessary for real boundaries |
| **Coupling and dependency direction** | Does the domain layer depend on external frameworks/SDKs? | Low dependency count alone does not guarantee right direction |
| **Profiler/tracing** | Is there real runtime cost such as network hops, serialization, allocations? | CPU time cannot measure cognitive cost |

**Before/after evaluation example:** if a policy-change PR previously edited 7 config and mock files because an intermediate constructor changed, and after refactoring edits only policy and tests, that is a valuable signal. Conversely, if removing an adapter causes core code to import an SDK and forces edits in 12 files on SDK upgrade, the refactoring may worsen design despite a shorter call path.

### 7.1. Inspecting Tests to Learn Which Layer Owns Responsibility

A class with independent tests verifying **error translation**, **invariants**, **authorization**, **retries**, **data mapping**, or **contracts** usually has a clear reason to exist. A class whose only test asserts "calls `service.run` once" may exist more for structure than behavior.

This does not mean deleting every wrapper that only has forwarding tests. The wrapper may be an **API stability point** whose important tests live at the contract level. Always check consumers and ownership.

### 7.2. Measuring Maintenance Cost via Change Scenarios

Pick a realistic scenario:

> "Add customer type `partner` with its own discount policy, while preserving existing quotes."

Evaluate each option by asking: where do rules change? Where is mapping needed? Where are tests added? Who reviews? Which consumers are impacted? If a multi-file structure confines edits to policy and contract tests, it may be sound. If every layer just passes along a generic type and breeds wiring bugs, consider merging redundant layers.

## 8. Safe Refactoring: Reduce Intermediaries Without Blurring Boundaries

~~~mermaid
flowchart TD
    A["Suspected excessive files/objects"] --> B["Pick a use case and trace actual path"]
    B --> C["Assign responsibility to each layer"]
    C --> D{"Does layer protect a contract or independent behavior?"}
    D -- "Yes" --> E["Keep, clarify name and boundary"]
    D -- "Unclear" --> F["Inspect consumers, PRs, tests, and runtime config"]
    F --> G{"Pure unnecessary delegation?"}
    G -- "No" --> E
    G -- "Yes" --> H["Add tests preserving behavior and API"]
    H --> I["Apply Inline Method / Remove Middle Man / Collapse Hierarchy as appropriate"]
    I --> J["Verify compile, tests, contracts, and dependencies"]
    J --> K{"Clearer without losing boundaries?"}
    K -- "Yes" --> L["Accept and document remaining responsibilities"]
    K -- "No" --> M["Adjust or revert"]
~~~

### Step 1 — State the Cost With a Concrete Example

Instead of "the project has too many classes," state: "Changing the VIP rate requires opening five files; `QuoteFacade`, `QuoteService`, and `QuoteExecutor` do nothing except forward calls." That creates a testable hypothesis.

### Step 2 — Mark Boundaries That **Must Not Be Removed Arbitrarily**

Identify security checks, transaction boundaries, validations, retries, data mappings, adapters, public APIs, generated code, and policy owners. If you do not understand a boundary due to missing docs, check with its owner and inspect its creation history rather than deleting it for looking "lazy."

### Step 3 — Build a Contract Safety Net

Before merging, add tests for **outputs**, **exceptions**, **side effects**, **call ordering**, and **boundary conditions** at the entry point. For public APIs, check consumers; for I/O, keep integration/contract tests. Never test only the new implementation and assume old behavior was preserved.

### Step 4 — Choose the Smallest Technique

| Confirmed Problem | Technique to Consider | Risk Check |
| --- | --- | --- |
| Method only calls another object | **Remove Middle Man / Inline Method** | Do consumers depend on the old class or method? |
| Class has no independent responsibility | **Inline Class** or replace with a small function/module | Are there undiscovered invariants or implicit contracts? |
| Multiple inheritance layers merely forwarding calls | **Collapse Hierarchy** when inheritance adds no value | Overrides, dynamic dispatch, and runtime compatibility |
| Interface/factory for unverified future needs | Simplify to direct implementation | Are there really no plugins or runtime configs? |
| Chain accessing multiple internal objects | **Hide Delegate** or move behavior to the owner | Avoid creating a new pointless delegating class |
| Parts holding genuinely distinct responsibilities | **Keep boundary**, rename/clarify contract | Do not dump everything into a God Class |

**Note:** refactoring names describe direction of change, not substitutes for conditional analysis. For example, `Hide Delegate` can reduce caller dependence on structural chains, yet also adds another forwarding method. Apply it only when **the benefit of hiding structure outweighs the cost of the delegation layer**.

### Step 5 — Migrate Callers Group by Group and Keep Compatibility When Needed

If a wrapper is exported and usage is uncertain, do not delete it in one hasty commit. You can:

1. Keep the old facade and point it to the new implementation;
2. Gradually migrate internal callers;
3. Monitor consumers, issue deprecation warnings, and apply versioning if applicable;
4. Remove the wrapper once contracts allow.

For internal code confirmed to have no remaining consumers, you can remove it directly and verify compilation/tests. Never automatically treat reducing class count as a safe public API change.

### Step 6 — Re-Read the Path After Refactoring

Readers should quickly answer: "Where is the VIP rate decided? Which logic enforces currency? Which step calls external services? If an error occurs, who handles it?" If the call path is shorter yet responsibilities are now mixed inside a `CommonManager`, **Large Class** may have replaced Middle Man. Evaluate both directions.

## 9. Misconceptions to Avoid

**"Fewer classes are always easier to maintain."** False in many contexts. An adapter isolating the domain from an SDK can lower total change cost even though it adds a file.

**"A class with few lines is definitely a Lazy Class."** Insufficient. An invariant type, an I/O boundary port, or a legacy-API facade can be very valuable in just a few lines of code.

**"Every class must contain business logic."** Not necessarily. An error-mapping adapter or repository plays a clear architectural role even without deciding discounts.

**"Because the project uses Clean Architecture, it must have controller, service, facade, manager, executor, and strategy."** Layered architecture emphasizes boundaries and dependency direction, not forcing every class stereotype into every use case. Layer count is a consequence of real needs, not an independent target.

**"Removing a middle man is just structural, so it can't break anything."** It can expose SDKs, break public APIs, alter error handling, transactions, access control, or runtime dispatch. Tests and consumer checks are required.

**"A long stack trace proves bad design."** Long stack traces can come from necessary frameworks, middleware, or async processing. Check what responsibilities those frames hold and the real cost of change.

**"A shorter call path is always faster."** No guarantee. Performance needs profilers/benchmarks; operational cost across networks is completely different from a few internal function calls.

## 10. Case Exercises

### Scenario A — Four Forwarding-Only Classes

A feature retrieving loyalty points passes through `PointFacade`, `PointService`, `PointManager`, `PointExecutor`, finally calling a pure function `calculatePoints`. Intermediate classes do no validation, transformation, logging, or API versioning, and have only one internal consumer.

**Question:** what should be measured and fixed?

**Hint:** document the call path and each class's role; verify compile/tests and check consumers; keep the entry function and clearly named calculation; consider removing the Middle Man via `Inline Method`/`Inline Class`. Then verify behavioral tests and evaluate whether newcomers find the points calculation faster.

### Scenario B — A Seven-Line Adapter

`PaymentGatewayAdapter` has one method forwarding `charge(amountCents)` to an external SDK, translating provider errors into domain errors behind a `PaymentPort` boundary. One developer wants to delete it because "the class is too small."

**Hint:** keep it if it genuinely isolates the SDK, translates errors, and protects the domain. This is an example of **few lines yet clear value**. Check contracts and adapter error tests; do not equate a short class with Lazy Class.

### Scenario C — An Object Chain Fetching an Address

Multiple quoting functions access `order.customer.account.profile.defaultAddress.region`. When account design changes, 18 files must update their access path.

**Hint:** this signals Message Chains and coupling to internal structure. Determine who owns the address used for **current orders** versus the address snapshotted for **historical transactions**. Consider an `order.shippingRegion()` API or a value object at the right boundary, without creating pointless wrappers just to hide every dot.

### Scenario D — A Factory With One Implementation That Is Still Needed

An application uses a `StoragePort` with a single production implementation backed by a relational database. Core logic must not depend on the ORM; tests use a fake, and switching storage providers is planned though unscheduled.

**Hint:** distinguish an architecturally meaningful `StoragePort` from multi-layer factories/registries built just to instantiate one object. You can keep the port for dependency inversion and testing, while simplifying instantiation if the factory does nothing special. Do not conclude "one implementation is redundant."

### Scenario E — A Class Was Deleted and Caused Shotgun Surgery

A team deleted `ExternalCustomerMapper` to reduce file count. Later the SDK schema renamed fields; 12 services using the SDK directly had to be edited together.

**Hint:** the mapper was likely a valuable **anti-corruption boundary**. Removing it shortened paths yet raised coupling and change cost. Consider restoring a shared translation layer at the integration boundary, keeping the domain model stable, and adding contract tests.

### Scenario F — A Multi-Step Workflow Someone Wants to Merge Into One Layer

A `CheckoutApplicationService` orchestrates order placement, inventory deduction, receipt recording, and event publishing. Some methods just invoke repositories/ports in a fixed order. A reviewer suggests calling repositories straight from the UI to "reduce navigation."

**Hint:** inspect the workflow and consistency needs. If the service owns ordering and error handling, removing it can scatter policies and cause bugs on retries or event publishing. Clarify the flow and method names first rather than pushing orchestration into the UI.

## 11. Low-Value Structure Review Checklist

- [ ] Picked **a concrete use case or change requirement**, not just counting project-wide files.
- [ ] Mapped the path from entry point to where behavior is actually decided.
- [ ] Documented **each layer's responsibility**: policy, validation, I/O, orchestration, versioning, adapter, or forwarding.
- [ ] Checked whether intermediate classes hold their own **consumers, contracts, owners, or invariants**.
- [ ] Reviewed PR/bug history to gauge search, wiring, testing, and cascading edit costs.
- [ ] Distinguished **code-reading steps** from **runtime execution cost** and benchmarked separately if needed.
- [ ] Put tests in place protecting outputs, exceptions, side effects, and contracts before merging.
- [ ] Chose the smallest change: Inline, Remove Middle Man, Collapse Hierarchy, or keep valuable boundaries.
- [ ] Avoided piling responsibilities into a God Class, creating Message Chains, or leaking SDKs into the domain.
- [ ] Checked impacts on public APIs, generated code, runtime configs, and deployment/rollback safety.
- [ ] Evaluated after refactoring: is finding edit sites easier, are tests clearer, and did real change cost actually drop?

### Remember

**Too many files and objects are only a signal; the real problem is traversing non-value-adding layers to understand and modify behavior.** When evaluating low-value structures, determine whether each class owns a rule, protects a contract, isolates dependencies, or merely forwards. Trim redundant middle layers once tests and evidence are in place, while keeping necessary architectural boundaries. The goal of refactoring is **lowering the effort of understanding and safe change**, not setting a record for fewest files or classes.
