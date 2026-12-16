# Detecting Classes Left With Only an Old Role After Multiple Refactorings

After multiple rounds of refactoring, a class that once played an important role can become a **leftover class from an older design**: business decisions have moved to newer components, while the old class only keeps its name, forwards calls, or persists because "it has always been there." Code readers easily assume it still owns the business logic. Maintainers must pass through an extra layer to find the real logic; sometimes both layers must be modified for a small requirement.

However, **a class with few lines or forwarding-only methods is not automatically redundant**. A facade protecting a stable API, an adapter translating an external contract, or an orchestrator managing transaction boundaries can be very thin while still carrying a clear design responsibility. To handle it properly, you must answer: *is this class still protecting any contract, invariant, or axis of change; if removed, which behaviors and consumers would be affected?*

This lesson belongs to the **Low-Value Structures** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. We will analyze signs of a class retaining an old role after repeated refactorings, verify with usage context, tests, and metrics, and weigh techniques such as **Remove Middle Man, Inline Class, Collapse Hierarchy**, or keeping a time-bounded compatibility class. This is also a chance to connect with code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery** to avoid mechanical fixes.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Distinguish a class's **original role**, **actual current behavior**, and **contracts it must still protect**.
- Recognize signs that a class only acts as an intermediary, retains an old name, or maintains forwarding methods after multiple refactoring cycles.
- Distinguish a low-value class from an intentional **facade, adapter, decorator, orchestration layer**, or security/transaction boundary.
- Inspect **callers, dependency injection, routes, events, jobs, reflection, and persisted data** before concluding a class is no longer used.
- Use tests, change history, and metrics—such as forwarding method ratio, fan-in, churn, and coverage—as **supporting evidence**, not verdicts.
- Choose to keep, rename, move methods, remove the class, or phase out an API according to risk level.
- Propose a plan with testing, compatibility, and rollback mechanisms for classes still serving legacy consumers.

## 2. What Does "Old Role" Mean?

A class has an **old role** when its name, architectural placement, or the responsibilities readers implicitly attribute to it **no longer reflect where decisions actually live**. This commonly emerges through a sequence:

1. Initially, the class concentrates many features because the system is small.
2. Over time, it grows into a **Large Class** with multiple reasons to change.
3. The team progressively extracts policies, gateways, repositories, and dedicated use cases to improve the design.
4. Callers continue going through the original class to reduce churn or because no migration plan exists yet.
5. Eventually, the class may retain only delegation statements and documentation describing its former responsibility.

Why does this matter?

- Someone modifying a policy looks in the **old class**, whereas the real logic lives elsewhere.
- A call passes through pointless forwarding hops, increasing reading and debugging cost.
- Unnecessary dependencies remain wired, complicating configuration and testing.
- Every API change may force updates to both the middle class and the real implementation.
- Outdated class names and documentation distort understanding of **business ownership**.

Yet there is a boundary to keep in mind:

> **Responsibility is not measured by line count.** If the class protects a public contract, isolates an external system, or coordinates critical invariants, having only a few delegating methods can still be legitimate.

## 3. Distinguishing Redundant Structures From Valuable Thin Structures

| Observed Structure | What Might It Be Doing? | How to Verify Value |
| --- | --- | --- |
| **Low-value Middle Man** | Mostly calls same-named methods on another component | Is there any decision, transformation, or contract at this layer? |
| **Lazy Class** | Has very little behavior and almost no remaining independent reason to exist | Does keeping the class make responsibilities easier to understand? |
| **Facade** | Provides a stable entry point to an underlying subsystem | Do real consumers rely on a stable API or reduced complexity? |
| **Adapter** | Translates contracts, data types, errors, or semantics between two systems | If removed, would external details leak into business logic? |
| **Decorator** | Adds caching, access control, metrics, retries, or transaction control | Are those properties tested and still required? |
| **Orchestrator** | Maintains step ordering, success conditions, rollback, idempotency | Are there invariants or failure flows protected here? |
| **Compatibility shim** | Keeps an old API so consumers can migrate in stages | Who uses it, what is the support window, and what is the removal plan? |
| **Generated class** | Output of a generator or schema | The generator/schema is the source of truth; should generated code be edited manually? |

A class can belong to multiple categories at once. For instance, a facade that was once essential may now have all consumers migrated to a new API; that class can **lose value over time**. The right conclusion must rest on current state, not the original design label.

## 4. Running Example: OrderManager Once Did Many Things

Suppose an e-commerce platform originally had an `OrderManager` class:

~~~typescript
// Illustrating the early stage; dependencies and types are simplified.
class OrderManager {
  async previewOrder(input: PreviewOrderInput): Promise<OrderQuote> {
    // Check cart, compute discounts, taxes, and shipping fees.
    throw new Error("Illustrative old implementation");
  }

  async placeOrder(input: PlaceOrderInput): Promise<OrderReceipt> {
    // Reserve inventory, charge payment, save order, and send notifications.
    throw new Error("Illustrative old implementation");
  }

  async cancelOrder(orderId: string): Promise<void> {
    // Check cancellation conditions and update status.
    throw new Error("Illustrative old implementation");
  }
}
~~~

The `throw` statements here simply mark omitted implementation code; they are not production code. With so many duties, `OrderManager` likely exhibited **Large Class**, **Long Method**, and too many reasons to change.

After several rounds of refactoring, the team extracted:

- `OrderQuoteService`: calculates quotes.
- `PlaceOrderUseCase`: orchestrates placing orders.
- `CancelOrderUseCase`: validates and handles cancellations.
- `PaymentPort`, `InventoryPort`, and specialized policies: business or integration details.

However, `OrderManager` was not deleted. Suppose it now looks like this:

~~~typescript
interface OrderQuoteService {
  preview(input: PreviewOrderInput): Promise<OrderQuote>;
}

interface PlaceOrderUseCase {
  execute(input: PlaceOrderInput): Promise<OrderReceipt>;
}

interface CancelOrderUseCase {
  execute(orderId: string): Promise<void>;
}

class OrderManager {
  constructor(
    private readonly quoteService: OrderQuoteService,
    private readonly placeOrderUseCase: PlaceOrderUseCase,
    private readonly cancelOrderUseCase: CancelOrderUseCase
  ) {}

  previewOrder(input: PreviewOrderInput): Promise<OrderQuote> {
    return this.quoteService.preview(input);
  }

  placeOrder(input: PlaceOrderInput): Promise<OrderReceipt> {
    return this.placeOrderUseCase.execute(input);
  }

  cancelOrder(orderId: string): Promise<void> {
    return this.cancelOrderUseCase.execute(orderId);
  }
}
~~~

**Observation:** Every method simply calls another component with the same input data and return value. No policy, validation, mapping, or orchestration appears inside the class itself.

**Hypothesis to verify:** `OrderManager` may have become a *Middle Man*, retaining only a historical role. Still, it cannot be deleted immediately, because the following facts are not yet confirmed:

- Do consumers outside the repository use `OrderManager` as a **public API**?
- Is the class instantiated via a **dependency injection token**, factory, or reflection?
- Are transaction, logging, or security steps registered around the class that the snippet does not show?
- Do any controllers or jobs still depend on the old name?
- Is the class serving as an **intentional public facade** to avoid exposing implementation details?

### Responsibility Evolution Diagram

~~~mermaid
flowchart TB
    A["Original OrderManager<br/>Pricing + placing + cancelling"]
    A --> B["Refactor pricing policy"]
    B --> C["Refactor place-order use case"]
    C --> D["Refactor cancellation flow"]
    D --> E["Current OrderManager<br/>3 forwarding methods"]
    E --> F["OrderQuoteService"]
    E --> G["PlaceOrderUseCase"]
    E --> H["CancelOrderUseCase"]
~~~

The point to investigate is the **remaining role of E**, not to conclude that three classes F, G, H are always better than one class A.

## 5. Why Can a Thin Shell Create Real Costs?

### 5.1. The Class Name Points to the Wrong Decision Owner

A newcomer picking up a "change shipping fee" ticket sees `OrderManager.previewOrder` and opens this class. They discover it merely forwards to `OrderQuoteService`, and must take another hop to find the fee policy.

If there is a chain like `LegacyManager → Coordinator → Facade → UseCase → Policy` where intermediate layers make no decisions and protect no contracts, reading and debugging costs rise.

### 5.2. API Change Scope Gets Amplified

If both `OrderManager.placeOrder` and `PlaceOrderUseCase.execute` need signature updates when adding an input field, the team must edit two places. Editing multiple places **is not automatically Shotgun Surgery**: a legitimate facade also has its own contract. However, if the forwarding layer adds no value and repeated changes only sync signatures, that is maintenance cost worth weighing.

### 5.3. Tests Must Assemble Unrelated Dependencies

A test wanting to verify `previewOrder` has to construct `OrderManager` with quote, place, and cancel dependencies. When the real logic only needs the quote service, the intermediate class can make tests unnecessarily complex.

However, if the test checks a **compatibility facade** for an SDK, mocking or faking multiple services can be reasonable. Check *which contract* the test protects, rather than merely counting mocks.

### 5.4. DI Configuration Preserves Outdated Structure

A container may still register `OrderManager` as a central component even though every use case has its own interface. Extra imports, factories, and DI tokens create additional maintenance points; sometimes removing the class brings the dependency graph closer to the actual architecture.

### 5.5. Intermediate Layers Become Dumping Grounds for New Features

While `OrderManager` still exists, developers may add a new method there simply because "everything order-related passes through here," gradually pushing the class back toward a **Large Class**. Removing it or clearly redefining its role avoids regenerating unnecessary responsibilities.

## 6. Five Questions to Diagnose a Leftover Class

### Question 1 — Does the Class Still Make Decisions?

Check whether the class still:

- Enforces business invariants.
- Selects policies based on conditions.
- Converts data types or error codes across boundaries.
- Coordinates step order and failure handling.
- Provides a stable contract to external callers.

If the class only calls `return other.doSameThing(arg)` in every method, that is a signal, not yet a conclusion.

### Question 2 — Who Actually Uses This Class?

Callers may reside in:

- Direct source imports.
- Routed controllers or endpoints.
- Dependency injection, factories, service locators.
- Plugins, reflection, class-name strings in configuration.
- Message consumers, scheduled jobs, CLI commands.
- SDKs or applications **outside the repository**.
- Tests and generated code based on interfaces/metadata.

**Finding no static imports does not prove the class is unused at runtime.**

### Question 3 — Does the Class Protect an Independent Contract?

For example, `OrderManager` might be an API called by mobile app versions via a stable endpoint, or an interface shipped by a published SDK. In that case, the class can be very thin yet still require a migration window and compatibility tests.

### Question 4 — If Deleted, What Changes?

Describe separately:

- **Business behavior**: do results and side effects stay the same?
- **Software contract**: do methods, types, routes, or DI tokens change?
- **Operations**: do metrics/logs/tracing, transactions, permissions, or retries change?
- **Deployment**: must legacy consumers be upgraded simultaneously?

### Question 5 — Does Keeping the Class Help or Hinder Change?

Inspect recent tickets: is the class modified mainly to sync signatures and forward calls? Does it turn a single API update into two or three edit points? Do its tests protect a dedicated contract or merely assert that mocks were called?

Answers require evidence, not a gut feeling that "this class looks useless."

## 7. Gathering Evidence From Code, Callers, and Change History

A diagnostic sheet can be structured like this:

| Item | Example With `OrderManager` |
| --- | --- |
| Historical role | Central hub for placing, quoting, and cancelling orders |
| Observed current role | Forwards to three independent components |
| Unique behavior found | None found yet; need to verify decorators/DI |
| Active callers | Two controllers, one internal CLI (assumed for analysis practice) |
| Out-of-repo consumers | Unknown |
| Historical evidence | Policies/use cases extracted across multiple PRs |
| Hypothesis | Middle Man retained only for compatibility |
| Risk if deleted | May affect DI tokens, legacy callers, telemetry |
| Verification steps | Check dynamic callers, inspect contracts, test use cases and contracts |
| Interim decision | Do not delete until consumers and side effects are confirmed |

### 7.1. Tracing Callers by Usage Flow

Start from concrete use cases:

1. "Customer previews fee" → entry point → call to `OrderManager.previewOrder` → decision point in `OrderQuoteService`.
2. "Customer places order" → entry point → `OrderManager.placeOrder` → `PlaceOrderUseCase` → payment/inventory/transaction.
3. "Staff cancels order" → entry point → `OrderManager.cancelOrder` → `CancelOrderUseCase` → cancellation rules.

If the old class merely adds an intermediate call in all three flows, that is evidence **of the execution path**. You still must verify off-code responsibilities such as registrations, hooks, or compatibility.

### 7.2. Reading PR History by Reason for Change

Across recent PRs touching the class:

| Change Type | Signal |
| --- | --- |
| Extract fee policy | Logic moved from `OrderManager` to `OrderQuoteService` |
| Extract order placement | Old signature forwards to `PlaceOrderUseCase` |
| Extract cancellation | Old signature forwards to `CancelOrderUseCase` |
| Add request field | Edited both old class and new use case just to pass the field |
| Change business rule | Only the new policy/use case changed; old class stayed untouched |

This history **suggests** the class's responsibilities have shrunk over time. However, an intent to preserve a public API may appear in design docs/ADRs or client contracts. Never assume a "leftover" class is wrong without checking its users.

### 7.3. Inspecting Runtime Data

If logs, traces, and metrics are collected, check which classes are used in which flows. Runtime data is a useful supplement, yet has limits:

- Rarely used admin flows may not appear during the observation window.
- Month-end jobs may not have run yet.
- Disabled feature flags could be turned back on.
- Legacy clients may be absent from test suites yet active in production.

Seeing no traces for a week does not mean there are no legitimate users.

## 8. Metrics Prioritize Investigation—They Do Not Decide Alone

| Metric | Can Suggest | Limitation |
| --- | --- | --- |
| **Forwarding method ratio** | Class has little independent behavior | Facades/adapters sometimes forward intentionally |
| **Low LOC or method count** | Small class, little code | Small classes can protect critical boundaries |
| **Fan-in** | How many components call the class | High fan-in can indicate a useful facade |
| **Fan-out** | How many components the class depends on | An orchestrator may legitimately need many dependencies |
| **Churn** | Whether the class is often edited just to maintain compatibility | Low churn can also reflect a well-stabilized API |
| **Change coupling** | Same ticket modifies old and new classes | Distinguish valid contract updates from pointless duplication |
| **Coverage / test count** | How tested it is | Low coverage does not prove dead code |
| **Static and runtime callers** | Observed usage | Does not cover reflection, plugins, or out-of-repo clients |

Hypothetical example: a class has 9 methods, 8 of which only call elsewhere; the forwarding ratio is **8/9 ≈ 89%**. That number is enough to **prioritize reading the class**, not enough to delete it. A public facade with 100% forwarding can still be an intentional stable boundary.

### Key Point: Fewer Classes Is Not the Goal

If deleting `OrderManager` removes a layer with no responsibility, eliminates unrelated mocks, and connects callers directly to use cases, that can be an improvement. But if deleting it forces controllers to understand complex internals and shifting subsystem contracts, maintenance cost can rise.

## 9. Three Situations Requiring Different Handling

### 9.1. Truly Redundant Class: No Callers and Protects No Contract

If you have checked static code paths, configs, DI registrations, runtime telemetry, jobs, and external consumers; no legitimate users remain; and the class holds no unique side effects or data, it is a candidate for **full removal**.

This can be code-simple yet requires evidence due to hidden call-path risks. Removing a class usually entails removing the file, imports, and related registrations; in this practice lesson we only describe techniques, without operating outside the assigned Markdown files.

### 9.2. Class Still Has Internal Callers Yet Only Forwards

This is a candidate for **Remove Middle Man** or **Inline Class**: point callers to the appropriate interface, remove the delegation layer, and update wiring/tests.

If caller contract changes are large, migrate flow by flow. There is no need to keep an intermediary forever once all consumers have moved and no independent responsibility remains.

### 9.3. Class Protects Compatibility or a Stable Boundary

You can keep a **compatibility shim** or facade, with a name and documentation reflecting its current role. Clarify:

- Target audience: SDKs, mobile apps, integration partners, plugins, or other modules.
- Committed API surface and remaining supported versions.
- Deprecation/migration plan and removal conditions.
- Contract tests preserving behavior during the transition period.

**Intentionally keeping a class** does not mean keeping it out of habit. Its value must be documented and have an owner.

## 10. When Is a Thin Class Still Very Valuable?

### 10.1. Facade Protecting a Public API

For instance, a `PaymentFacade` class with a few forwarding methods maintains a stable contract across multiple payment gateways. Consumers want a small API and should not know which partner is used underneath. Even with minimal code, it has an **independent reason to exist**: shielding the public surface from implementation changes.

### 10.2. Adapter Translating Contracts

~~~typescript
type DomainDeliveryStatus = "CREATED" | "IN_TRANSIT" | "DELIVERED";

class PartnerStatusAdapter {
  toDomain(rawStatus: string): DomainDeliveryStatus {
    switch (rawStatus) {
      case "N": return "CREATED";
      case "T": return "IN_TRANSIT";
      case "D": return "DELIVERED";
      default: throw new Error("Unknown partner delivery status");
    }
  }
}
~~~

Despite having few lines, the class owns **status code translation**, shielding business logic from partner schemas. Deleting it and putting the switch across multiple callers can create **Duplicate Code** and **Shotgun Surgery** when the partner changes its API.

### 10.3. Decorator Attaching Access Control or Telemetry

~~~typescript
class AuthorizedOrderReader {
  constructor(
    private readonly orders: OrderReader,
    private readonly access: AccessPolicy
  ) {}

  async findById(
    orderId: string,
    actorId: string
  ): Promise<OrderView> {
    await this.access.assertCanReadOrder(actorId, orderId);
    return this.orders.findById(orderId);
  }
}
~~~

The class is very thin yet has a clear function: checking permissions before reading an order. If you remove the class and call `orders.findById` directly, unauthorized data reads can occur. Never conclude "only one method" means the class is unneeded.

### 10.4. Orchestrator Preserving Workflow Invariants

A `PlaceOrderUseCase` class may simply call a few services yet be responsible for ordering, failures, idempotency, and transaction consistency. Moving individual calls straight down into controllers can scatter the workflow across entry points.

An orchestrator has value when **step order and coordination decisions form a business contract**. If it is merely an alias for a single call adding nothing, investigate further.

### 10.5. Dependency Injection Boundaries

Sometimes a class or interface acts as a stable DI token for swappable implementations. Before removing it, check tokens, scopes, and bindings. A wrapper with no business logic may still carry a **configuration or lifecycle reason**; in that case, adjust DI rather than simply deleting the source file.

## 11. Refactoring Approach A: Remove Middle Man

When `OrderManager` purely forwards and needs no separate contract, callers can use the corresponding use case directly.

**Before:**

~~~typescript
class CheckoutController {
  constructor(private readonly orders: OrderManager) {}

  async create(input: PlaceOrderInput): Promise<OrderReceipt> {
    return this.orders.placeOrder(input);
  }
}
~~~

**After (candidate model):**

~~~typescript
class CheckoutController {
  constructor(private readonly placeOrder: PlaceOrderUseCase) {}

  async create(input: PlaceOrderInput): Promise<OrderReceipt> {
    return this.placeOrder.execute(input);
  }
}
~~~

Conditions for this to be behavior-preserving refactoring:

- `OrderManager.placeOrder` truly **only forwards** and holds no transformations, checks, transactions, or dedicated telemetry.
- `PlaceOrderUseCase.execute` shares the same contract for inputs, outputs, errors, and side effects.
- DI scopes do not alter request or transaction lifecycles.
- Other callers are migrated or remain supported under a separate compatibility plan.
- The external API of `CheckoutController.create` does not change unexpectedly.

Changing a dependency can affect tests and wiring. That is legitimate verification work, not proof that the refactoring is wrong.

## 12. Refactoring Approach B: Inline Class

**Inline Class** fits when a class is too small and its remaining responsibility genuinely merges into another component. It is not a command to merge every small class.

For example, suppose `LegacyOrderFormatter` after several refactorings is reduced to:

~~~typescript
class LegacyOrderFormatter {
  constructor(private readonly receipts: ReceiptFormatter) {}

  format(receipt: OrderReceipt): string {
    return this.receipts.format(receipt);
  }
}
~~~

If no valid consumer depends on the name `LegacyOrderFormatter`, callers can use `ReceiptFormatter` directly. Then remove the wrapper and DI bindings if no dependencies remain. The result must preserve formatting, locale, error handling, and audit info if present.

### Signs You Should Not Inline

- The class represents a **different business perspective** even though current implementations match.
- The class is used in a public contract or serialization.
- The class converts data/exceptions or applies its own policy.
- Inlining couples two modules with **independent reasons to change** more tightly.

If two classes happen to use the same algorithm today yet belong to different responsibilities, merging them can create the **wrong abstraction** much like mishandling Duplicate Code.

## 13. Refactoring Approach C: Collapse Hierarchy or Delete Empty Subclass

After several rounds of moving responsibilities, a system might contain:

~~~typescript
class BaseOrderProcessor {
  process(input: PlaceOrderInput): Promise<OrderReceipt> {
    throw new Error("Illustrative base implementation");
  }
}

class StandardOrderProcessor extends BaseOrderProcessor {
  // Previously had overrides; now retains no independent behavior.
}
~~~

If the subclass adds no contract and is not distinguished by DI, metadata, type discrimination, or external consumers, it may be a candidate for removal or **Collapse Hierarchy**. Yet do not infer from "empty subclass" that deletion is safe:

- The subclass name may be a token used in configuration.
- A distinct type may act as a **business discriminator** for callers.
- Reflection/serialization may rely on the class name.
- A runtime registry may select subclasses by feature flag.

Similarly, an interface with only one implementation is not automatically redundant: it may protect an architectural boundary, test contracts, or a substantiated integration plan.

## 14. Refactoring Approach D: Keep a Time-Bounded Compatibility Facade

Some systems cannot update all callers simultaneously. In that case, the old class can continue existing with the **sole responsibility of compatibility forwarding** for a defined period.

The forwarding class should keep the old method name for consumers while using a different property name to reference the new use case:

~~~typescript
/** @deprecated Migrate to PlaceOrderUseCase for placing orders. */
class LegacyOrderManager {
  constructor(private readonly placeOrderUseCase: PlaceOrderUseCase) {}

  placeOrder(input: PlaceOrderInput): Promise<OrderReceipt> {
    return this.placeOrderUseCase.execute(input);
  }
}
~~~

When keeping a compatibility wrapper, clarify:

1. **Who needs compatibility:** which callers or versions still use the old class.
2. **Contract to protect:** types, results, errors, side effects, and access permissions.
3. **Deadline or removal condition:** remaining usage threshold, release, or version.
4. **Tests and monitoring:** prove the wrapper delegates properly and keeps working for legacy consumers.
5. **Migration roadmap:** update callers and remove old registrations once conditions are met.

A time-bounded forwarding wrapper is not "bad design" if it solves a real compatibility constraint. The problem is leaving it forever without documenting why it exists.

## 15. Decision Problem: Keep, Rename, or Remove?

~~~mermaid
flowchart TD
    A["Suspected class left with only old role"] --> B{"Has independent behavior/contract?"}
    B -->|Yes| C["Keep or rename to match current responsibility"]
    B -->|Unsure| D["Verify callers, runtime, DI, side effects"]
    D --> B
    B -->|No| E{"Consumers need compatibility?"}
    E -->|Yes| F["Keep compatibility shim with migration plan"]
    E -->|No| G{"Has internal callers?"}
    G -->|Yes| H["Remove Middle Man / Inline Class flow by flow"]
    G -->|No| I["Consider deleting class and related bindings"]
    C --> J["Test contracts and behavior"]
    F --> J
    H --> J
    I --> J
~~~

The diagram only illustrates technical decisions. Every branch requires verifying call paths and contracts before changing code. A class with independent behavior yet an **outdated name** may need renaming rather than deletion.

## 16. Testing and Verification Before/After Removing an Intermediate Layer

### 16.1. Testing Real Use-Case Behavior

Suppose `PlaceOrderUseCase` must create exactly one order and return a receipt. A business test should protect outputs and critical side effects, not just assert how many times a mock was called.

Minimal illustrative example:

~~~typescript
describe("CheckoutController", () => {
  it("passes the command to the order use case", async () => {
    const receipt = { orderId: "ord-1" } as OrderReceipt;

    const useCase: PlaceOrderUseCase = {
      execute: jest.fn().mockResolvedValue(receipt),
    };

    const controller = new CheckoutController(useCase);
    const command = { cartId: "cart-1" } as PlaceOrderInput;

    await expect(controller.create(command)).resolves.toBe(receipt);
    expect(useCase.execute).toHaveBeenCalledWith(command);
  });
});
~~~

This test verifies **controller wiring** after removing the intermediary. Such a test alone is not enough to prove payment, inventory reservation, or order persistence work properly. Rely on `PlaceOrderUseCase` tests and integration tests for critical side effects.

### 16.2. Testing the Wrapper Contract While Legacy Consumers Remain

If the old class is kept temporarily, you can test:

~~~typescript
describe("LegacyOrderManager compatibility", () => {
  it("keeps the legacy placeOrder contract", async () => {
    const receipt = { orderId: "ord-1" } as OrderReceipt;
    const command = { cartId: "cart-1" } as PlaceOrderInput;

    const useCase: PlaceOrderUseCase = {
      execute: jest.fn().mockResolvedValue(receipt),
    };

    const legacy = new LegacyOrderManager(useCase);

    await expect(legacy.placeOrder(command)).resolves.toBe(receipt);
    expect(useCase.execute).toHaveBeenCalledWith(command);
  });
});
~~~

This test is useful when **compatibility is the remaining responsibility**. Once consumers have migrated and the wrapper is removed as planned, removing the corresponding compatibility test makes sense; there is no need to keep tests for an unsupported contract.

### 16.3. Checking Commonly Overlooked Behaviors

| Risk Area | What to Verify |
| --- | --- |
| Transaction | Did the old class open/close a transaction before delegating? |
| Authorization | Were permissions checked or actor details attached at the old layer? |
| Idempotency | Did an idempotency key or lock exist only in the wrapper? |
| Error mapping | Did the old class convert exceptions into API error codes? |
| Serialization | Did it alter data types, JSON fields, or date/time formats? |
| Metrics/tracing | Would routing directly lose monitored spans or tags? |
| Dependency scope | Does the DI container instantiate per-request or use special config? |
| Retry/circuit breaker | Was middleware attached to the old class via decorators/annotations? |
| External compatibility | Do SDKs, plugins, jobs, or legacy apps invoke the old class/API name? |

**Behavior-preserving refactoring** must retain meaningful side effects, error contracts, and operational controls—not only happy-path return values.

## 17. A Small-Scope Migration Plan

For `OrderManager` in the example, you can proceed step by step:

1. **Document current role:** list forwarding-only methods and any remaining behavior, if any.
2. **Audit consumers:** static imports, DI tokens, controllers, jobs, reflection, and external contracts.
3. **Pick one internal flow:** for example preview order, where `OrderQuoteService` is already stable.
4. **Write or keep tests:** verify quote output, errors, and data mapping.
5. **Switch one caller:** call `OrderQuoteService` directly and update required wiring.
6. **Run relevant checks:** typecheck and use-case/integration tests for that flow.
7. **Inspect the remainder:** see how many callers still use the old class and which contracts remain unmigrated.
8. **Migrate other flows:** only when contract differences are clearly understood.
9. **Remove the old class/bindings or keep a clearly documented compatibility facade** according to the verified decision.

If you lack authority to change external APIs or cannot verify clients outside the repository, **do not force wrapper deletion**. Completing the task may mean migrating internal callers, keeping a thin wrapper with compatibility tests, and recording removal criteria for the future.

## 18. Connections to Other Code Smells

| Code Smell | Process Leading to an Old-Role Class | Distinguishing to Fix Properly |
| --- | --- | --- |
| **Long Method** | Long methods extracted into separate functions/use cases, leaving the old class name | Shortness after refactoring does not prove the class is redundant |
| **Large Class** | A large class split into responsibilities while keeping delegators | Check if the old class still plays an orchestration/facade role |
| **Duplicate Code** | Logic moved while the old copy keeps running in parallel | If both share the same knowledge, keep one source of truth; do not delete historical policies blindly |
| **Feature Envy** | Logic in the old class deeply read another object's data and was moved away | If the old class only delegates, evaluate whether it is still needed |
| **Shotgun Surgery** | Signature changes require editing both old and new classes | Only a smell when spread comes from unnecessary indirection |
| **Middle Man / Lazy Class** | After repeated extractions, the class has minimal behavior or only forwards | Verify consumers, contracts, and boundaries before removal |

### 18.1. Why "Deleting a Redundant Class" Is Not the Same as "Removing Duplicate Code"

If a policy has an old version for historical orders and a new version for current orders, both may need to live separately by **effective date**. Even if the logic looks identical today, deleting one version to always use the new policy can corrupt historical data.

Conversely, if the old class still contains a copy of a fee formula while the new class holds the current formula, yet both flows **must use the same policy**, that is Duplicate Code that can cause fee discrepancies. Before deleting or merging, verify each consumer's semantics.

### 18.2. Why a Thin Class Is Not Automatically a Lazy Class

A class with one method that checks permissions or transforms a vendor response still has a clear **reason to change**. Few methods say nothing about responsibility value. Find out what breaks if the class is removed.

### 18.3. Why an Old Class Can Cause Shotgun Surgery

If every time a field is added to an order command you must edit `OrderManager.placeOrder`, `PlaceOrderUseCase.execute`, a mapper, and three callers just to pass the value through, an unnecessary forwarding layer may exist. Yet if `OrderManager` is a public API that must maintain versioning, updating two contracts is an **intentional compatibility cost**. Counting files is not enough to conclude.

## 19. Common Traps

### Trap 1 — Deleting Just Because No Imports Were Found

Reflection, DI, route metadata, plugins, and external clients can use a class by name. Absence of static imports does not prove no consumers remain.

### Trap 2 — Deleting a Facade Because It "Only Delegates"

A facade shields a public contract from internal changes. Removing it can pull implementation dependencies into callers and increase coupling.

### Trap 3 — Renaming the Old Class and Calling It Done

If `OrderManager` is renamed `OrderCoordinator` while still only forwarding pointlessly, responsibility is no clearer. Renaming helps when it reflects a verified actual role, such as `LegacyOrderApiFacade` during a compatibility period.

### Trap 4 — Dumping All Methods Into One New Class

If the old class caused Large Class, moving all behavior into a `NewOrderManager` merely relocates the design smell. Separate along real use cases, policies, and boundaries.

### Trap 5 — Assuming Low Coverage Proves Dead Code

A month-end job or rare error path may have low test coverage. Low coverage is a reason to add tests or investigate, not sufficient evidence for deletion.

### Trap 6 — Merging Transaction-Invariant Classes Into Controllers

An order-placement use case may own idempotency, rollback, and operation order. Pushing individual calls into controllers just to reduce class count can make the system less safe.

### Trap 7 — Mixing Refactoring and Behavior Changes in an Unclear Diff

If the old class had a mapping bug, removing the class while fixing the bug is valid when requested, yet the **behavior change** needs separate tests and documentation. Never claim all outputs stayed identical when they actually changed.

### Trap 8 — Keeping a Compatibility Shim With No End Point

A wrapper marked deprecated where no one knows which consumers remain or when it can be removed can become new legacy debt. Assign an owner, removal conditions, and usage tracking.

## 20. Self-Check Exercises

### Exercise A — All Three Methods Only Forward

`OrderManager` has `previewOrder`, `placeOrder`, and `cancelOrder`. Each method calls exactly one other use case. All known callers live in the same repository.

**Question:** Can it be deleted immediately?

**Hint:** Not yet. Check DI, routes, reflection, jobs, external consumers, and hidden side effects; confirm the new use cases keep the same contracts. If there is no separate boundary and consumers can migrate, `Remove Middle Man` is a strong candidate.

### Exercise B — A Single-Method Facade

`PaymentFacade.pay` only calls `SelectedPaymentGateway.capture`, yet the external SDK has committed to the `pay` API across multiple versions.

**Hint:** The class provides compatibility value and isolates the gateway. It can be kept as an intentional facade with contract tests and versioning. Few lines do not prove a class is redundant.

### Exercise C — A Minimal-Code Class Checking Permissions

`AuthorizedOrderReader` takes `orderId` and `actorId`, checks permissions, and delegates to the repository.

**Hint:** Do not delete just because it has one method. Access control is the responsibility. If you move that responsibility elsewhere, you must prove all call paths remain protected.

### Exercise D — A Subclass With No Remaining Overrides

`StandardOrderProcessor` inherits `BaseOrderProcessor` and has no unique methods left after refactoring.

**Hint:** A candidate for `Collapse Hierarchy`. First check DI, runtime registries, metadata, type discrimination, and external contracts relying on the subclass name.

### Exercise E — A Shell Class Used Only for Compatibility

An old mobile app still calls routes/SDKs via `LegacyOrderManager`, while the new app calls the use case directly.

**Hint:** Keep the wrapper for a bounded support window or specific condition; write compatibility tests and monitor consumers. Do not force simultaneous deployment if unnecessary.

### Exercise F — Changing One Field Forces Edits Across Multiple Classes

Adding `deliveryPreference` to `PlaceOrderInput` forces edits in `LegacyOrderManager` and `PlaceOrderUseCase` just to forward the new field. No other logic exists.

**Hint:** This signals cost from an intermediate layer. Check whether the old class has a separate contract. If not, migrate callers to the use case and remove the old layer. If it is a public API, manage version compatibility.

### Exercise G — An Old Class Holding Historical Policy

`LegacyTaxCalculator` looks identical to `CurrentTaxCalculator`, yet is used to reproduce invoices under old regulations.

**Hint:** Do not delete just because its name says "Legacy" or the formulas currently match. Check policies, snapshots, effective dates, and archival obligations. The two policies may need to stay separate.

## 21. Pre-Decision Checklist

- [ ] I can describe both the **original role** and the **current role** of the class.
- [ ] I have identified forwarding-only methods and any remaining independent behavior.
- [ ] I have traced **actual callers**, not just searched for static imports.
- [ ] I checked DI, reflection, routes, jobs, events, plugins, or external consumers where relevant.
- [ ] I know whether the class maintains a facade, adapter, decorator, transaction, security, or compatibility role.
- [ ] I understand the inputs/outputs, errors, side effects, and invariants that must be preserved when migrating callers.
- [ ] I use metrics and change history as support, never concluding from LOC or method count alone.
- [ ] I distinguish code that must remain supported by version from code truly unused.
- [ ] I choose `Remove Middle Man`, `Inline Class`, `Collapse Hierarchy`, or keeping the class based on verified responsibility.
- [ ] I have tests protecting use cases, compatibility, and relevant error paths.
- [ ] I know which steps are behavior-preserving refactoring and which actually change contracts.
- [ ] I have a migration path and removal criteria for the old class if it must be kept temporarily.
- [ ] I will not delete a valuable boundary just because the code there is short.

## 22. Conclusion

After multiple rounds of refactoring, a class can be **left with only the name of an old role** while real responsibilities have moved elsewhere. What merits investigation is whether that class still protects a **separate contract or invariant**, or merely adds forwarding layers, dependencies, and unnecessary edit sites.

A class with no remaining consumers and no independent responsibility can be a candidate for removal. A class still serving a public API or isolating an integration may be worth keeping and renaming to match its current role. Every decision must rest on **usage flows, runtime evidence, change history, tests, and compatibility risks**. Good diagnosis aims for clearer responsibility boundaries and lower maintenance cost, not merely reducing class counts.
