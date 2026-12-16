# Distinguishing Lazy Element From Middle Man and Speculative Generality

In a codebase, a class with only one method, a facade forwarding nearly every call, and an interface–factory hierarchy with no real extension cases yet can all look "redundant." However, they do not suffer from the same issue. **Lazy Element** asks whether a small component creates enough value to justify existing; **Middle Man** asks whether an intermediate layer does anything besides forwarding; and **Speculative Generality** asks whether the design is paying for extensibility that is only *guessed* to be needed.

This lesson belongs to the **Low-Value Structures** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. In this module, learners identify code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**, verify them using context, tests, and metrics, and select appropriate refactorings instead of making mechanical edits. The three smells in this lesson are especially prone to over-correction: deleting a thin class can expose storage details; removing a facade can break public contracts; removing an interface can make testing or swapping adapters harder.

After this lesson, you will be able to:

1. State the **characteristics and causes** of three smells: Lazy Element, Middle Man, and Speculative Generality.
2. Classify a suspect structure by **actual behavior, reason for existing, and change needs**, rather than relying purely on line count, class count, or method count.
3. Distinguish **redundant delegation** from a facade/adapter/application service maintaining a necessary boundary.
4. Determine when **Inline Function/Method, Inline Class, Remove Middle Man, Collapse Hierarchy, or Remove Dead Code** is appropriate.
5. Preserve API contracts, side effects, dependency direction, and testability when simplifying a design.

## 1. The Three Smells in One Comparison Table

| Smell | Primary Diagnostic Question | Typical Signs | Main Risk |
| --- | --- | --- | --- |
| **Lazy Element** | Does this component carry **enough meaning or responsibility** to justify existing separately? | Overly thin class/function, used once, encapsulates no invariant or helpful name | Increases places to open and maintain to understand something tiny |
| **Middle Man** | Is most of this object's work merely **delegating to another object**? | Many methods `a() { return delegate.a(); }` adding no policy or contract | Long forwarding chains, coupling, and unnecessary navigation |
| **Speculative Generality** | Does this abstraction serve a **proven existing need** or only predict the future? | Interfaces, hierarchies, hooks, registries, factories, flags/configs for nonexistent variants | Configuration, cognitive, and migration cost with no current value |

All three smells can appear in the same code region. For example, a `DiscountFacade` only forwards to `DiscountEngine`, while the engine is built around a registry for "dozens of future policies" yet currently has one formula. `DiscountFacade` may be **Middle Man**, a tiny wrapper may be **Lazy Element**, and the registry/hierarchy may be **Speculative Generality**. Yet **each conclusion must be verified independently**.

### 1.1. There Is No Absolute Line-Count Threshold

A 10-line `CustomerId` that rejects invalid IDs and prevents passing `InvoiceId` by mistake can be highly valuable. A `PaymentGateway` declaring only two methods yet decoupling the domain from a payment provider can also be necessary. Conversely, a hundred-line class that merely repeats call forwarding can still be a Middle Man.

**A smell is a diagnostic signal, not a verdict:** evaluate by responsibility, semantics, ownership, contracts, and cost of change. Code being "thin" or "multi-layered" does not prove bad design.

## 2. Lazy Element: Too Little Value to Pay for a Separate Layer

**Lazy Element** describes a class, function, or small element whose separate existence **does not add enough meaning**—for instance, it holds no invariant, encapsulates no policy, hides no detail, sees no meaningful reuse, and represents no real extension point.

### 2.1. Example: A Wrapper Repeating a Formatting Call

Suppose a formatter already has a pure function used within the same module:

~~~typescript
function formatAmountVnd(amountVnd: number): string {
  return amountVnd.toLocaleString("vi-VN") + " VND";
}

class AmountLabel {
  constructor(private readonly amountVnd: number) {}

  text(): string {
    return formatAmountVnd(this.amountVnd);
  }
}

const label = new AmountLabel(250_000).text();
~~~

If `AmountLabel` is instantiated in only one place to call `text()`, protects no invariant, and is neither a public API nor required by a framework, its existence can force readers to navigate an extra class for little value. One option:

~~~typescript
function formatAmountVnd(amountVnd: number): string {
  return amountVnd.toLocaleString("vi-VN") + " VND";
}

const label = formatAmountVnd(250_000);
~~~

This is an example of **Inline Class / replacing a wrapper with the underlying behavior**. Preserve the formatting policy, output, and meaning at the call site. In real systems, `toLocaleString` depends on locale and internationalization environment; if requirements demand stable contract formatting, configure and test the formatter. Refactoring the wrapper **is not a reason to alter currency presentation policy**.

### 2.2. When a Small Function Remains Worth Keeping

~~~typescript
function isEligibleForGoldDiscount(customer: Customer): boolean {
  return (
    customer.tier === "GOLD" &&
    customer.active &&
    customer.points >= 500
  );
}
~~~

This function is only a few lines, yet it can represent **a business concept** with its own owner, tests, and axis of change. The name `isEligibleForGoldDiscount` communicates intent that raw conditionals do not. Inlining it into five call sites can introduce **Duplicate Code** and **Shotgun Surgery** risk.

Likewise, small classes remain valuable when they:

- Protect an **invariant**, such as `MoneyVnd` permitting only valid integer VND amounts.
- Name a **domain concept** and prevent mix-ups with similar types.
- Provide a **stable public contract** or framework-required structure.
- Hold a **testability or dependency-substitution point** with a current need.
- Hide a detail that would couple clients inappropriately if inlined.

Do not treat every wrapper as a Lazy Element. A wrapper performing logging, permission checks, caching, metrics, or key policies must be evaluated by **actual behavior**, even when its source code is very short.

### 2.3. Criteria for Suggesting Inline Function/Class

Ask whether after removing the element, **callers become easier to understand** and **whether any rule gets duplicated**. If a class performs one thin task yet has hundreds of callers, deleting it can increase edit sites when formatting changes. Consider **fan-in**, API scope, and ownership before inlining.

An example function that may be worth inlining:

~~~typescript
function double(x: number): number {
  return x * 2;
}

const itemCount = double(selectedCount);
~~~

Do not delete a function solely because it is simple. If `double` represents a mandatory protocol transformation, keeping a specific name can help; if used only once to double a selected count and the name `double` adds no clarity, `selectedCount * 2` may read more clearly. The conclusion depends on **meaning at the call site**.

## 3. Middle Man: An Intermediate Layer That Mainly Forwards

**Middle Man** is a class or object whose behavior mostly **forwards calls to a collaborator** while adding virtually no policy, transformation, orchestration, or independent contract. The issue is not only that it is thin, but that it forces readers through **a low-value delegation layer** to reach real behavior.

### 3.1. Example: Multiple Identical Forwarding Methods

~~~typescript
type OrderSummary = {
  orderId: string;
  totalVnd: number;
};

interface OrderQuery {
  findSummary(orderId: string): Promise<OrderSummary | null>;
  listByCustomer(customerId: string): Promise<OrderSummary[]>;
}

class OrderLookupManager {
  constructor(private readonly query: OrderQuery) {}

  findSummary(orderId: string): Promise<OrderSummary | null> {
    return this.query.findSummary(orderId);
  }

  listByCustomer(customerId: string): Promise<OrderSummary[]> {
    return this.query.listByCustomer(customerId);
  }
}

async function showOrder(
  manager: OrderLookupManager,
  orderId: string
) {
  return manager.findSummary(orderId);
}
~~~

In this example, `OrderLookupManager` merely mirrors signatures and forwards directly. If it does not act as a **public API, authorization boundary, caching, tracing, audit, compatibility adapter, or dependency boundary**, keeping the class may simply lengthen the call path:

~~~text
showOrder -> OrderLookupManager -> OrderQuery -> data
~~~

Once boundaries are verified unnecessary, callers can depend directly on `OrderQuery`:

~~~typescript
async function showOrder(
  orderQuery: OrderQuery,
  orderId: string
): Promise<OrderSummary | null> {
  return orderQuery.findSummary(orderId);
}
~~~

The flow becomes `showOrder → OrderQuery`. That is the **Remove Middle Man** direction. There is no need to delete `OrderQuery`: this interface may still decouple consumers from a concrete repository/transport and have test doubles relying on it.

### 3.2. How Does Middle Man Differ From Lazy Element?

A **Lazy Element** may do a tiny bit of work on its own, yet that work does not justify a separate abstraction. **Middle Man** has a specific signature: **most methods delegate** elsewhere. For example:

| Observation | Lazy Element? | Middle Man? | Notes |
| --- | --- | --- | --- |
| `class WelcomeText { render() { return "Hello"; } }` used once | Possible | Not necessarily | Produces the string itself; does not forward |
| `class CustomerAccess { get(id) { return repo.get(id); } }` | Possible | Possible | Delegates; ask if it shields a necessary boundary |
| `class CheckoutService` calls pricing, inventory, orders, and receipts in sequence | Inconclusive | Inconclusive | This may be a use-case **orchestrator** |
| `class ApiAdapter` translates JSON keys, errors, and versions to domain | Inconclusive | Usually no | Performs **real contract translation**, even in few lines |

Do not lump labels into "many layers are bad." An adapter may look like delegation while actually **transforming data semantics or protecting substitutability**. Inspect each layer's behavior and contract.

### 3.3. When Forwarding Is Intentional and Legitimate

~~~typescript
class AuthorizedOrderQuery {
  constructor(
    private readonly query: OrderQuery,
    private readonly permissions: PermissionPolicy
  ) {}

  async findSummary(
    actorId: string,
    orderId: string
  ): Promise<OrderSummary | null> {
    await this.permissions.requireCanReadOrder(actorId, orderId);
    return this.query.findSummary(orderId);
  }
}
~~~

This snippet is illustrative; `PermissionPolicy` represents a system-defined dependency. The class forwards to `OrderQuery` **after checking permissions**. Removing the class without preserving permission checks would be a **security bug**, not a safe refactoring.

An intermediate layer can also be valuable if it does one important job such as **transactions, idempotency, schema conversion, policy-driven retries, required logging/auditing, or preventing circular dependencies**. Value must be proved from the contract, not inferred merely from names like `Facade` or `Manager`.

## 4. Speculative Generality: Building Extensibility Without Confirmed Demand

**Speculative Generality** occurs when code adds abstraction layers, hooks, hierarchies, or options to support *imagined future cases*, while those variants **lack concrete evidence or plans**. It often appears as an interface with one implementation, an empty base class, a factory building a single type, a registry with no plugins, or an unused parameter.

The crux is not "having an interface is a smell," but **paying maintenance cost for an extension point serving no real requirement**.

### 4.1. Example: One Discount Rule Wrapped Through Multiple Layers

Suppose the application currently has only a fixed GOLD policy in one use case. The code is designed as if dozens of engine types are imminent:

~~~typescript
type Customer = {
  tier: "STANDARD" | "GOLD";
};

interface DiscountRule {
  apply(subtotalVnd: number, customer: Customer): number;
}

class GoldDiscountRule implements DiscountRule {
  apply(subtotalVnd: number, customer: Customer): number {
    return customer.tier === "GOLD"
      ? Math.round(subtotalVnd * 0.9)
      : subtotalVnd;
  }
}

interface DiscountRuleFactory {
  create(): DiscountRule;
}

class DefaultDiscountRuleFactory implements DiscountRuleFactory {
  create(): DiscountRule {
    return new GoldDiscountRule();
  }
}

class DiscountEngine {
  constructor(private readonly factory: DiscountRuleFactory) {}

  calculate(subtotalVnd: number, customer: Customer): number {
    return this.factory.create().apply(subtotalVnd, customer);
  }
}
~~~

Without plugins, multiple policies, runtime configuration, test doubles, or a real dependency boundary, the `rule → factory → engine` structure forces readers to open four components to understand **a single 10% discount**. It may be **Speculative Generality**.

### 4.2. An Option Fitting Current Needs

~~~typescript
type Customer = {
  tier: "STANDARD" | "GOLD";
};

function calculateDiscountedSubtotalVnd(
  subtotalVnd: number,
  customer: Customer
): number {
  return customer.tier === "GOLD"
    ? Math.round(subtotalVnd * 0.9)
    : subtotalVnd;
}
~~~

Now readers see the rule immediately. If **two genuinely different policies** later emerge by channel, date, or customer segment, you can revisit an interface or policy abstraction with **tests and contracts grounded in real requirements**.

Do not "simplify" by stuffing the pricing function into a giant service if that worsens **Large Class**. Keep it in a dedicated pricing module, even if that module holds only a single pure function.

### 4.3. Example of Unused "Precautionary Hooks"

~~~typescript
abstract class AbstractReportGenerator {
  protected beforeGenerate(): void {
    // Reserved for future plugins.
  }

  abstract generate(data: ReportData): ReportDocument;

  protected afterGenerate(): void {
    // Reserved for future plugins.
  }
}
~~~

If the project has only one report generator, the hooks are never overridden, and no extension contract was requested, this hierarchy may not help. Consider **Collapse Hierarchy** or moving logic directly to a class/function. Yet if this is a **framework extension API** with published external plugins, seeing no overrides inside this repository **does not prove the hooks are unused**.

### 4.4. YAGNI Does Not Forbid Preparing for the Future

**YAGNI (You Aren't Gonna Need It)** advises against paying early for unrequested capabilities. It does not forbid building **swap points with a present cause**: multiple payment gateways, DB adapters needing test fakes, published plugin contracts, framework integrations, or security compliance requirements.

A capability unused today yet backed by a **public contract, rollout schedule, consumers, and architectural decision** can still be justified. The right questions are: what is the **evidence, cost of deferral, and cost of maintenance** of this abstraction?

## 5. Three Smells in One Diagram: Never Diagnose by Shape Alone

~~~mermaid
flowchart TD
  CLIENT["Client: calls promotion calculation"] --> FACADE["DiscountFacade"]
  FACADE --> ENGINE["DiscountEngine"]
  ENGINE --> FACTORY["DiscountRuleFactory"]
  FACTORY --> RULE["GoldDiscountRule"]
  RULE --> VALUE["Apply 10% when GOLD"]
~~~

This diagram could contain multiple signs:

- `DiscountFacade` **might** be a Middle Man if its methods only forward and keep no stable API or separate rule.
- `DefaultDiscountRuleFactory` **might** be a Lazy Element if it merely returns `new GoldDiscountRule()`, protecting no real variation point.
- `DiscountRuleFactory` and `DiscountEngine` **might** reflect Speculative Generality if built for nonexistent plugins.

Yet the diagram **cannot prove any smell on its own**: if the facade is a partner API, the factory builds rules per real tenant, and the engine manages versions/transactions, these components may be carrying useful duties.

### 5.1. The Three-Question Test

1. **Lazy Element:** "If we delete/inline this component, what value do we lose besides a name and a file?"
2. **Middle Man:** "Does it mainly forward calls to another object; if callers use the collaborator directly, what boundary gets exposed?"
3. **Speculative Generality:** "Which **real requirement**, verified where, do these variants, extension points, or abstractions serve?"

A component can satisfy two questions. When so, report **multiple signs with separate evidence**, rather than forcing a single label.

## 6. Distinguishing From Facades, Adapters, Domain Value Objects, and Orchestrators

The legitimate structures below can look very thin yet deliver value beyond line count:

| Structure | Potential Value | When Still Worth Investigating? |
| --- | --- | --- |
| **Facade** | Hides a complex subsystem, offers a stable API, reduces client dependencies | Merely duplicates a single collaborator's API with no separate contract |
| **Adapter** | Translates protocols, schemas, exceptions, units, or interfaces | Translates nothing; merely mirrors signatures in the same layer |
| **Application service / orchestrator** | Coordinates use cases and side-effect ordering | Absorbs too many business policies or forwards one call adding no value |
| **Repository port/interface** | Decouples domain/use cases from DB/transport, enables test substitution | Creates an interface for every class despite no boundary or swap reason |
| **Value object** | Guards invariants, semantics, and avoids primitive mix-ups | Wraps a primitive with no distinct semantics and adds needless overhead |
| **Compatibility wrapper** | Preserves contracts for legacy clients during migration | Has no consumers, no deprecation plan, and lingers indefinitely |
| **Decorator** | Adds caching, logging, tracing, authorization, retry/idempotency | Passes straight through, or adds hidden side effects callers do not expect |
| **Composition root** | Wires application dependencies together | Carries business rules instead of purely wiring |

**A class with many delegating methods is not automatically a Middle Man.** If it exposes a stable facade over multiple subsystems, shielding clients from underlying structure is real design value. Check whether removing the facade would cause clients to **depend on internal details** and break when subsystems evolve.

## 7. When Removing a Layer Makes the Design Worse

### 7.1. Exposing Technical Dependencies Into the Domain

Suppose `OrderRepository` is a port owned by the application layer, while `PostgresOrderRepository` is a technical adapter. Deleting the port just because it has two methods and one implementation can force services to depend directly on an SQL client. Changing databases, testing setups, or running offline becomes harder.

~~~typescript
interface OrderRepository {
  findById(id: string): Promise<Order | null>;
  save(order: Order): Promise<void>;
}

class CheckoutService {
  constructor(private readonly orders: OrderRepository) {}
}
~~~

This example outlines a contract; `Order` types and repository implementations belong to the real system. A short interface can be a **needed dependency boundary**, not Speculative Generality merely because its current implementation count equals one.

### 7.2. Bypassing Authentication and Permission Checks

A wrapper hiding `repository.save()` that first calls `authorizeWrite()`, checks state transitions, or records an audit entry can represent a **policy boundary**. Replacing all call sites with `repository.save()` directly could bypass permissions or invariants.

### 7.3. Breaking Public APIs

When `LegacyPricingFacade.quote()` is imported by another package or client, deleting the facade is a contract break. A safer path may be keeping a forwarding adapter during migration, accompanied by deprecation and consumer tests. In that phase, the facade **still carries compatibility value** even though its methods only forward.

### 7.4. Losing Transaction and Side-Effect Boundaries

~~~typescript
class CheckoutCoordinator {
  constructor(
    private readonly inventory: Inventory,
    private readonly orders: OrderStore
  ) {}

  async checkout(lines: OrderLine[]): Promise<string> {
    await this.inventory.reserve(lines);
    return this.orders.save(lines);
  }
}
~~~

The class is only a few lines, yet it **orchestrates meaningful operation order**. Removing it requires verifying who takes over the use case, how reserve/save failures are handled, and what transactions/compensations apply. This is not enough evidence to label Lazy Element or Middle Man.

In production code, design for failure, idempotency, and data consistency; the example only illustrates **the risk of losing an orchestration boundary**, not that a two-step sequence solves distributed transactions on its own.

## 8. An Evidence-Based Diagnostic Process

Instead of flagging every single-implementation interface or 5-line class as a smell, follow these steps:

### Step 1 — Identify Roles and Consumers

Record the component name, public methods, instantiation sites, callers, dependencies, and architectural position. Read **actual call sites**, not just the definition file.

### Step 2 — Check What Value the Component Adds

Does it enforce invariants, transform data, check permissions, pick policies, orchestrate side effects, handle errors, stabilize an API, or provide a valid swap point? Name **concrete behavior**, avoiding vague claims like "for separation of layers."

### Step 3 — Classify the Suspicion

- Primarily a very thin element contributing no concept/contract? **Lazy Element**.
- Mostly forwarding behavior to a single collaborator? **Middle Man**.
- Abstractions, factories, hooks, or hierarchies for variants that never appeared? **Speculative Generality**.

If multiple signals apply, note both or all three; if evidence about external consumers or architectural rationale is missing, mark **inconclusive**.

### Step 4 — Inspect History and Change Requests

Read related PRs: what requirement prompted creating the component, was it ever used to swap adapters or support migration, and do clients outside the repository use it? Having only one implementation inside one repo **does not prove** there are no external consumers.

### Step 5 — Simulate Near-Future Changes

Ask: if we change order storage, JSON format, pricing rules, or auth mechanisms, do we touch fewer or more places when keeping versus removing this layer? A good abstraction isolates **substantiated volatility**. A redundant abstraction forces multiple files to change for a nonexistent variation.

### Step 6 — Pick a Small Refactoring Preserving Behavior

Write appropriate tests, change one boundary at a time, and run typecheck/build and relevant tests. Never alter public contracts, I/O sequence, errors, or transactions just to have fewer classes.

### Step 7 — Evaluate the Outcome

Do readers open fewer files to understand a use case? Are intermediate classes, wiring costs, or test setup reduced without raising coupling? Are domain–infrastructure boundaries and external contracts still protected?

## 9. Use Metrics Without Turning Them Into Mechanical Thresholds

| Quantitative Signal | Diagnostic Aid | Limitation to Remember |
| --- | --- | --- |
| Lines / methods per class | Points to Lazy Element candidates | A small value object still holds high value |
| Ratio of delegating methods | Points to Middle Man candidates | Facades, decorators, and compatibility layers also delegate |
| Call-chain depth | Detects paths passing through multiple wrappers | Depth can reflect useful boundaries |
| Implementations per interface | Checks variant demand for Speculative Generality | One port with one adapter can still be the right abstraction |
| Unoverridden hooks / unused params | Flags precautionary scaffolding | May be a published plugin contract |
| Fan-in / call sites | Estimates migration cost if removing a layer | Few callers does not mean zero value |
| Code churn / change history | Finds abstractions edited without benefit | Stable components that rarely change may simply be working well |
| Mocks and setup per test | Flags excessive wiring | Integration tests intentionally require multiple dependencies |

Do not enforce rules like "one implementation ⇒ delete interface" or "over 70% delegation ⇒ definite Middle Man." These can be **candidate filters**, while conclusions depend on context.

## 10. Choosing Refactoring Techniques by Root Cause

| Conclusion After Investigation | Technique to Consider | Caution |
| --- | --- | --- |
| Function wraps one expression; name adds no info | **Inline Function/Method** | Do not duplicate business rules or hurt caller readability |
| Very thin class with no separate invariant/contract | **Inline Class** or move behavior to appropriate caller | Avoid turning the receiving class into a Large Class |
| Class methods mainly pass-through with no needed boundary | **Remove Middle Man** | Do not drop auth, validation, caching, audit, or public APIs |
| Abstract class/hierarchy exists for one unextended variant | **Collapse Hierarchy** | Check inheritance, overrides, protected APIs, and external plugins |
| Factory/registry/hooks for nonexistent cases | **Remove Dead Code**, inline wiring, or simplify structure | Verify dynamic reflection/config and external consumers |
| Wrapper serves migration / public API | **Keep temporary adapter**, deprecate or migrate callers incrementally | Rollout plan, semver, consumer contracts |
| Interface marks boundary between domain and infrastructure | **Likely keep as-is** | Value is the dependency boundary, not implementation count |

**There is no "mandatory refactoring" derived purely from a smell's name.** You may decide to keep the code and add documentation explaining the middle layer's role, especially when a valid non-obvious reason exists.

### 10.1. Incremental Improvement Pattern for Middle Man

Suppose `OrderLookupManager` is purely internal. Do not delete abruptly if many places call it:

1. Add or confirm tests for query outputs, errors, and side effects.
2. Switch one caller from `OrderLookupManager` to `OrderQuery`.
3. Check layer dependencies, dependency injection, and object construction.
4. Switch remaining callers if the boundary is truly unneeded.
5. Once sure no consumers or dynamic access remain, remove the pass-through class.

If changing import paths is a public breaking change, use a compatibility adapter or versioning. Avoid removing an interface only to force every caller to know a concrete `SqlOrderRepository`: that merely trades class count for worse coupling.

### 10.2. Simplification Pattern for Speculative Generality

For `DiscountEngine` with only one rule:

1. Confirm there is genuinely **one** policy with no plugins/configs/runtime selection.
2. Lock down expected behavior with GOLD and STANDARD tests, including rounding edge values.
3. Have callers use `calculateDiscountedSubtotalVnd` with a clear contract.
4. Remove factories/registries/hierarchies only after all internal and external references are checked.
5. Evaluate future extensibility on real requirements rather than keeping scaffolding "just in case" indefinitely.

If a committed extension API exists, step 4 may be **invalid** even when the repository contains only one implementation.

## 11. Testing Before and After: Preserve Behavior, Not Line Count

### 11.1. Testing When Inlining a Simple Wrapper

Vitest example with `formatAmountVnd` from section 2:

~~~typescript
import { describe, expect, it } from "vitest";

describe("formatAmountVnd", () => {
  it("formats the amount using the current convention", () => {
    expect(formatAmountVnd(250_000))
      .toBe(new AmountLabel(250_000).text());
  });
});
~~~

This is an **old-vs-new comparison test** during migration, not a complete specification of the formatter. Add expected formats from the contract (e.g., standard VND formatting fixtures for the app) and boundary inputs; comparing only two implementations still passes when **both are wrong identically**. Once `AmountLabel` is deleted, tests should not keep references to the removed class; switch to independent contract fixtures.

### 11.2. Testing a Middle Man Before Removal

~~~typescript
import { expect, it, vi } from "vitest";

it("looks up the order properly and preserves null results", async () => {
  const findSummary = vi.fn(async (_id: string) => null);
  const query: OrderQuery = {
    findSummary,
    listByCustomer: async () => []
  };

  const manager = new OrderLookupManager(query);
  const before = await manager.findSummary("order-missing");
  const after = await showOrder(query, "order-missing");

  expect(before).toBeNull();
  expect(after).toBeNull();
  expect(findSummary).toHaveBeenCalledTimes(2);
  expect(findSummary).toHaveBeenNthCalledWith(1, "order-missing");
  expect(findSummary).toHaveBeenNthCalledWith(2, "order-missing");
});
~~~

This is a **temporary transition test**, assuming example types and functions are imported/defined in the test module. When deciding to remove the manager, write dedicated tests for the new caller relying on `OrderQuery`, along with error/null contracts and any related side effects. Do not leave test dependencies on removed classes in the final state.

### 11.3. Testing Speculative Generality After Simplification

~~~typescript
import { expect, it } from "vitest";

it("GOLD receives the discount under current rules", () => {
  expect(calculateDiscountedSubtotalVnd(
    200_000, { tier: "GOLD" }
  )).toBe(180_000);
});

it("STANDARD receives no discount", () => {
  expect(calculateDiscountedSubtotalVnd(
    200_000, { tier: "STANDARD" }
  )).toBe(200_000);
});
~~~

When removing factories/engines, do not inadvertently alter **eligibility rules, rounding behavior, input shapes, or tenant/version rule selection**. If the system actually has runtime rule selection, the problem is no longer a single simple pure policy.

### 11.4. Contracts to Protect Beyond Return Values

| Contract Type | Why Check It? |
| --- | --- |
| **Exceptions/errors** | A wrapper may convert `NotFound` into `null` or a different HTTP code |
| **Side-effect ordering** | An orchestrator may enforce `reserve → save → notify` |
| **Access permissions** | An adapter/facade may enforce authorization |
| **Transactions/idempotency** | Removing a layer can change transaction scope or retries |
| **Caching and telemetry** | A thin layer may intentionally add caching, tracing, or auditing |
| **Public API/imports** | Legacy callers may import exact class names or package paths |
| **Concurrency/lifecycle** | Singleton, request-scoped, or tenant-scoped dependencies cannot be swapped casually |
| **Precision and timing** | Extracting/inlining monetary policies can accidentally alter rounding and snapshotting |

You do not need every test type for every refactoring. Choose tests matching the **actual contract of the modified structure**.

## 12. Traps When "Cleaning Up" Low-Value Structures

### Trap A — Counting Classes and Deleting Every Thin Class

A short value object can protect vital data. Look at **invariants, semantics, and bugs prevented** instead of line count.

### Trap B — Treating Every Delegation as Middle Man

Applications may intentionally use facades to shield clients from subsystem changes. A delegating class may still hold **public contracts, authorization, or caching**. Never remove before reading its contract.

### Trap C — Deleting an Interface Solely Because It Has One Implementation

Ports/interfaces keep the domain free of technical implementations, enable mocks/tests, and allow swapping DBs. One implementation in the current codebase does not prove **zero architectural value**.

### Trap D — Building a Framework for Every "Future Possibility"

A factory, registry, abstract class, and six hooks for one fixed policy make code hard to read and heavy to configure. Pay this cost only when backed by **concrete demand**, consumers, or extensibility constraints.

### Trap E — Inlining and Duplicating Rules

Inlining `isEligibleForGoldDiscount` into five sites may remove one file yet create **Duplicate Code** and **Shotgun Surgery** risk when point thresholds change. Keep one source of truth if it is **the same business policy**.

### Trap F — Pushing Complexity Into a Larger Class

Deleting `ReportFormatter` and stuffing all rendering into `OrderService` can turn the receiving class into a **Large Class**. Removing an abstraction is only good if **overall cost and coupling** truly decrease.

### Trap G — Skipping Checks for External Consumers

A `LegacyOrderFacade` may have zero callers inside the repository yet still be imported by external packages/plugins/clients. Verify contracts, telemetry, or consumer docs before deleting. Zero local call sites **does not equal** dead code.

## 13. Practicing Diagnosis Across Scenarios

Try answering: **(1)** what is suspected, **(2)** what extra evidence is needed, **(3)** how to simplify or why to keep.

### Scenario A — A Small Class Formatting One String

`CustomerFullNameFormatter` has one method concatenating `firstName + " " + lastName`, called in only one component, with no locale handling or invariants.

**Hint:** **Lazy Element** candidate; consider inlining at the call site or using a named function if it clarifies intent. Yet if naming rules vary by locale or multiple clients share it, the formatter may deserve to exist.

### Scenario B — A Class Forwarding Twenty Methods

`ProductAccessManager` merely calls the matching method on `ProductRepository`, performs no permission checks, translates no errors, and has no independent public contract.

**Hint:** Strong **Middle Man** candidate. Verify dependency boundaries before migrating call sites to use the repository/port directly. If the manager is a public API or stable facade, evaluate differently.

### Scenario C — Single-Implementation Interface at a Payment Gateway

`PaymentGateway` has one adapter `ProviderAPaymentGateway`; use-case services depend only on the interface. The payment provider is an external system and tests use fakes.

**Hint:** Insufficient evidence for **Speculative Generality**. The interface protects an **existing infrastructure boundary** and testability, even with one real adapter. Keep if dependency inversion is intentional.

### Scenario D — Factory for Six Nonexistent Plugins

A reporting service only exports CSV, yet has `AbstractReportFactory`, `ReportPluginRegistry`, four empty hooks, and a dozen unused config flags. No plugin API has been published.

**Hint:** **Speculative Generality** candidate. Confirm actual requirements, usages, and compatibility; then you can Collapse Hierarchy, drop unneeded hooks/registries, and keep the CSV export flow simple with tests.

### Scenario E — A Five-Line Wrapper Checking Permissions

`SecureDocumentReader` only checks permissions and then forwards to `DocumentRepository`.

**Hint:** Do not label Middle Man merely because it delegates; **authorization** behavior is a crucial difference. You may debate where that boundary belongs, yet never delete it while dropping permission checks.

### Scenario F — Monetary Amount Wrapped in a Thin Class

`MoneyVnd` has only `parse`, a `value` getter, and non-negative integer validation; boundary APIs still send JSON `amount_vnd: number`.

**Hint:** Despite few lines, the class enforces **invariants and currency units**, so it may be a value object worth keeping. If considering removal, assess whether checks would scatter across sites and whether unit mix-ups would still be prevented.

### Scenario G — A Forwarding Facade Protecting a V1 API

`LegacyBillingFacade` only forwards to `BillingService`, yet is called by two external applications and will be retired once V2 finishes.

**Hint:** Currently provides **compatibility value**. Structurally it may resemble a Middle Man, yet **should not be deleted immediately**; verify migration, deprecation, contract tests, and when no consumers remain.

### Scenario H — A Class With Both an Unused Registry and Delegating Methods

`QuoteManager` receives `QuoteEngineFactory`, calls `create().quote()`, and has no other behavior; the factory always returns `CurrentQuoteEngine`. There is only one quote policy and no plugins or alternate providers.

**Hint:** May simultaneously exhibit **Middle Man** (`QuoteManager`), **Lazy Element** (thin factory), and **Speculative Generality** (precautionary abstract engine/factory). Examine each boundary, lock down pricing tests, migrate callers step by step, and remove classes only after confirming no external contracts exist.

## 14. Short Report Template for a Suspected Structure

~~~text
Location:
- OrderLookupManager
- OrderQuery

Observations:
- Both public methods of manager only forward parameters/results verbatim
- No validation, mapping, or orchestration found in manager

Hypothesis:
- Low-value Middle Man

Needs verification:
- Does Manager have a public API / external consumers?
- Are there DI scopes, transactions, authorization, or logging at another layer?
- Does letting callers use OrderQuery break dependency direction?

Candidate refactoring:
- Migrate callers incrementally to use OrderQuery directly
- Remove manager once no boundary/contract remains to keep

Verification:
- Test query results and errors
- Typecheck/imports, consumer contracts, and dependency boundaries
- Compare coupling and navigation path length
~~~

For Lazy Element, the report should clarify the **value of the small unit**; for Speculative Generality, it should specify **which extension point lacks demand** and evidence why it need not stay. One blanket conclusion of "redundant class" does not suffice for all three.

## 15. Checklist Before Deciding to Remove a Structure

- [ ] Have I identified what **behavior, invariant, or contract** this component contributes?
- [ ] If suspecting Lazy Element, will inlining **clarify intent** or duplicate a rule?
- [ ] If suspecting Middle Man, do most methods truly **only delegate** without preserving a useful boundary?
- [ ] If suspecting Speculative Generality, is there **actual demand, consumers, or requirements** for the hierarchy/factory/hooks?
- [ ] Have legitimate facades, adapters, orchestrators, repository ports, and value objects been distinguished from redundant structures?
- [ ] Have call sites, dependency direction, public APIs, plugins, and dynamic access been inspected?
- [ ] Is there any risk of dropping authorization, validation, caching, tracing, audit, transaction, or retry policies?
- [ ] Can the change be broken into small steps with before/after tests?
- [ ] Have errors, outputs, side effects, execution order, and public API compatibility been checked?
- [ ] Does the result reduce **system-wide comprehension and change cost**, not merely class/line count?

**Key takeaway:** **Lazy Element** is an individual element providing insufficient value; **Middle Man** is a layer whose role is mostly forwarding; **Speculative Generality** is precautionary design for unproven possibilities. All three remind us to avoid unnecessary structure, yet the fix is not deleting every wrapper, interface, or facade. Verify actual roles and needs, protect essential boundaries with tests, and simplify **for the right root cause** rather than chasing minimum class count.
