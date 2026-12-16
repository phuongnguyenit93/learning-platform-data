# Choosing Techniques Based on a Hypothesis About Responsibilities or Dependencies

A team discovers that `OrderService` calculates totals, applies promotions, checks cancellation permissions, updates state, writes to the database, and sends emails. Someone proposes Extract Class because the class has too many methods; another wants to add an interface for every dependency; a third wants to move all logic into domain entities. All three are refactoring techniques that can be useful, yet there is no evidence showing which technique solves the actual problem at hand.

Effective refactoring starts with a **hypothesis about responsibilities or dependencies**. For example: "Discount rules change independently from shipping rules and are forcing the same class to change for multiple reasons"; or "OrderService reads deeply into `PaymentAttempt` data to decide refund eligibility, even though that invariant belongs to Billing." Then we gather evidence, test a small change, and check whether changes propagate as predicted under the new structure.

This lesson belongs to the **Refactoring Workflow** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** course. The course helps identify Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to spot responsibility and maintainability risks; learners verify using context, tests, and metrics, then pick an appropriate refactoring technique instead of editing mechanically. The focus of this lesson is **choosing a technique based on a testable hypothesis about responsibilities or dependencies**, rather than choosing by smell name or personal preference.

## 1. Learning Objectives

After this lesson, you can:

1. State clear hypotheses about responsibilities, data ownership, change flows, or dependency directions.
2. Distinguish code smell symptoms from the underlying design root cause to address.
3. Gather evidence from callers, data, change history, tests, and dependency graphs.
4. Select Extract Method, Move Method, Extract Class, Encapsulate Collection, Introduce Parameter Object, or other techniques based on the actual problem.
5. Distinguish separating responsibilities from merely adding extra indirection layers.
6. Choose solutions for dependencies on implementation details using interfaces/ports, dependency inversion, or module boundaries when justified.
7. Test hypotheses with before/after tests and evaluate side effects.
8. Know when not to refactor or when to revise the hypothesis if evidence does not support it.

## 2. From Code Smells to Design Hypotheses

A code smell is a signal to ask questions. It is not a complete diagnosis and certainly not a command to apply a specific refactoring.

Examples:

- A Long Method might come from multiple steps belonging to different responsibilities, or from a single cohesive but intricate algorithm.
- A Large Class might bundle multiple reasons to change, or simply be an aggregate with many related invariants.
- Duplicate Code might be a duplicated rule, or two distinct policies that happen to look syntactically similar.
- Feature Envy might be a responsibility issue where behavior lives in the wrong place, or a legitimate application service coordinating data across modules.
- Shotgun Surgery might be a fragmented rule, or a public contract that genuinely requires updating multiple consumers.

### 2.1. Writing a testable hypothesis

A good hypothesis has four parts:

1. **Observation:** What is happening in the code or change history?
2. **Suspected root cause:** Which responsibility or dependency may be misplaced?
3. **Prediction:** If the hypothesis holds, what will change after refactoring?
4. **Refuting evidence:** What would show the hypothesis is wrong?

Example:

> Observation: every time marketing updates coupon codes, `CheckoutCalculator` has to be edited alongside shipping rate updates.
>
> Hypothesis: the class owns two policies with independent reasons to change.
>
> Prediction: after separating `DiscountPolicy` and `ShippingPolicy`, discount changes will not require touching shipping policy or its tests.
>
> Refuting evidence: both rules always change together under the same contract policy, and splitting them only creates forwarding layers.

### 2.2. Avoiding untestable hypotheses

Statements like "this class is ugly," "the code needs to be cleaner," or "we should use the Strategy pattern" state neither root cause nor expected outcome. Write something observable: "Three callers compute the same fee separately; the last threshold update only updated two callers and caused inconsistent results."

## 3. Two Main Hypothesis Groups: Responsibilities and Dependencies

### 3.1. Responsibility hypotheses

This group asks **who should own behavior and which reasons to change belong to a component**:

- A method with many steps may be split into named behaviors.
- A class with multiple reasons to change may need splitting into separate classes/policies.
- A behavior may be located far from the data/invariants it operates on.
- A duplicated rule may need a single owner.
- A data class may simply expose state, or may need behavior added to guard invariants.

### 3.2. Dependency hypotheses

This group asks **which component knows about or controls details of another component**:

- Application policies depend directly on an SDK or database.
- External modules read internal entities or private tables of another module.
- A class depends on too many concrete collaborators.
- Two modules have circular references or must be deployed together.
- An overly broad abstraction forces every consumer to know unnecessary details.

### 3.3. One smell can involve both groups

Feature Envy can be a responsibility issue because behavior sits in the wrong place, and simultaneously a dependency issue because a class reads too much data from another owner. In that case you may need Move Method or an exposed domain query, depending on ownership and transaction boundaries.

## 4. Gathering Evidence Before Choosing a Technique

Do not choose a refactoring from a single glance at a file. Inspect:

| Evidence source | Questions |
| --- | --- |
| Callers and call graph | Who calls this behavior? How many places depend on it? |
| Data read/written | Whose data is the behavior operating on? |
| Commit/PR history | Do these code sections change together or for independent reasons? |
| Existing tests | What behaviors are protected? Do tests deeply mock implementation? |
| Dependency graph | Are there circular dependencies, inverted dependencies, or coupling to SDKs/schemas? |
| Domain language | Who owns the business concept and decisions? |
| Runtime/incidents | Are bugs or side effects caused by current boundaries? |
| Upcoming requirements | What upcoming work will touch this area of code? |

### 4.1. Change history distinguishes responsibility

If one class changes for multiple independent reasons, that is evidence of Divergent Change. If one business change forces edits across many classes holding the same rule, that is evidence of Shotgun Surgery. Do not confuse this with a PR intentionally updating a public API.

### 4.2. Callers reveal dependency scope

A private method with one caller can use Extract Method to name a processing step. A public method with many callers needs contract and compatibility analysis before applying Move Method or changing signatures.

### 4.3. Tests reveal behavior to preserve

Before refactoring, determine which behaviors are contracts: results, errors, side effects, ordering, transactions, or events. Tests should not lock down class locations or method names if those are implementation details.

## 5. Technique Selection Map

The table below gives an initial guide. Each technique is only appropriate when the corresponding hypothesis is confirmed.

| Hypothesis | Common evidence | Potentially suitable technique | Expected outcome |
| --- | --- | --- | --- |
| A method contains multiple independently nameable steps | Distinct processing sections, hard-to-read flow | Extract Method | Each step has a clear name and scope |
| Behavior sits far from the data/invariants it uses | A class reads many fields of another object | Move Method | Behavior moves closer to the right owner |
| A class has multiple reasons to change | Policy groups change independently | Extract Class | Responsibilities get dedicated owners |
| Multiple callers mutate the same collection directly | Invariants bypassed, callers know internal layout | Encapsulate Collection | Owner controls modifications |
| Multiple parameters always travel together | Values form a cohesive concept | Introduce Parameter Object | Cleaner, meaningful contract |
| Branches by type/variant grow continuously | Each branch contains distinct behavior | Replace Conditional with Polymorphism | Behavior lives with each variant |
| Policy depends on a concrete SDK/database | Domain logic imports adapter/SDK | Introduce Port / Dependency Inversion | Policy depends only on abstractions it needs |
| External module accesses internal entities/schemas | ORM imports, private table queries | Module Facade / Public DTO / Query Port | Consumers know only published contracts |
| Two classes have circular dependencies | Changing one drags the other | Extract Interface / Move Responsibility / Event | Dependencies have clear direction |
| An abstraction only forwards without adding value | Facade/wrapper has no policy or contract | Inline Class / Remove Middle Man | Fewer forwarding layers |

## 6. Choosing Extract Method When the Issue Is Internal Structure of One Behavior

Extract Method fits when a piece of code:

- Can be described with a clear business/technical name.
- Has relatively well-defined inputs and outputs.
- Can be extracted without altering side-effect ordering.
- Makes the original method easier to read.

### 6.1. Before: a hard-to-follow method

~~~ts
function calculateInvoiceTotal(
  lines: readonly { priceCents: number; quantity: number }[],
  discountPercent: number,
  taxBasisPoints: number
): number {
  let subtotal = 0;
  for (const line of lines) {
    subtotal += line.priceCents * line.quantity;
  }

  const discount = Math.floor(subtotal * discountPercent / 100);
  const taxable = subtotal - discount;
  const tax = Math.floor(taxable * taxBasisPoints / 10_000);
  return taxable + tax;
}
~~~

If subtotal, discount, and tax are distinct steps within the same invoice calculation, they can be named:

~~~ts
function calculateSubtotal(
  lines: readonly { priceCents: number; quantity: number }[]
): number {
  return lines.reduce(
    (sum, line) => sum + line.priceCents * line.quantity,
    0
  );
}

function calculateDiscount(subtotal: number, percent: number): number {
  return Math.floor(subtotal * percent / 100);
}

function calculateTax(taxable: number, rateBasisPoints: number): number {
  return Math.floor(taxable * rateBasisPoints / 10_000);
}
~~~

### 6.2. When not to stop at Extract Method

If each step has a separate policy owner and independent reason to change, only applying Extract Method inside the same class may shorten the method while leaving Divergent Change intact. In that case, consider Extract Class or policy objects. Conversely, if the whole method is one cohesive algorithm, over-splitting can make the flow harder to follow.

## 7. Choosing Move Method When the Hypothesis Is Misplaced Ownership

Move Method fits when behavior primarily uses the data or invariants of another class, and that class is the proper business owner.

### 7.1. Before: RefundService reads deeply into Payment

~~~ts
type Payment = {
  capturedCents: number;
  refundedCents: number;
  nonRefundableFeeCents: number;
  status: "authorized" | "captured" | "failed";
};

class RefundService {
  refundableAmount(payment: Payment): number {
    if (payment.status !== "captured") return 0;
    return Math.max(
      0,
      payment.capturedCents -
        payment.refundedCents -
        payment.nonRefundableFeeCents
    );
  }
}
~~~

If the Payment aggregate owns the captured amount, refunded amount, and refund eligibility rules, the behavior can move there:

~~~ts
class PaymentAggregate {
  constructor(private readonly state: Payment) {}

  refundableAmount(): number {
    if (this.state.status !== "captured") return 0;
    return Math.max(
      0,
      this.state.capturedCents -
        this.state.refundedCents -
        this.state.nonRefundableFeeCents
    );
  }
}
~~~

### 7.2. Check ownership before applying Move Method

Not every piece of logic reading fields from an object must be moved into that object. If `RefundService` is an application service orchestrating multiple payments and calling a provider, reading a read model can be reasonable. If `Payment` and `Refund` have different transaction boundaries or owners, moving the method can create reverse coupling.

Ask:

- Who owns the invariant?
- Who has the right to change state?
- Does the behavior require that aggregate's transaction?
- Do other callers need the same behavior?
- Will it introduce a circular module dependency?

## 8. Choosing Extract Class When a Class Has Multiple Reasons to Change

Extract Class fits when a group of data and behavior forms a named responsibility that can change independently.

### 8.1. Before: CheckoutCalculator bundles multiple policies

~~~ts
class CheckoutCalculator {
  calculateDiscount(subtotal: number, code: string | null): number {
    if (code === "WELCOME10") return Math.floor(subtotal * 0.1);
    return 0;
  }

  calculateShipping(subtotal: number, remote: boolean): number {
    if (subtotal >= 500_000) return 0;
    return remote ? 40_000 : 20_000;
  }

  calculateTax(taxable: number, basisPoints: number): number {
    return Math.floor(taxable * basisPoints / 10_000);
  }
}
~~~

If discount, shipping, and tax change under independent policies, they can be separated:

~~~ts
class DiscountPolicy {
  calculate(subtotal: number, code: string | null): number {
    if (code === "WELCOME10") return Math.floor(subtotal * 0.1);
    return 0;
  }
}

class ShippingPolicy {
  calculate(subtotal: number, remote: boolean): number {
    if (subtotal >= 500_000) return 0;
    return remote ? 40_000 : 20_000;
  }
}

class TaxPolicy {
  calculate(taxable: number, basisPoints: number): number {
    return Math.floor(taxable * basisPoints / 10_000);
  }
}
~~~

### 8.2. Extract Class is not about dividing methods evenly

Do not split a class into multiple classes just so each class has fewer than five methods. A policy can be a pure function instead of a class; an aggregate can hold many methods guarding the same invariant. Only split when there is cohesion and a distinct reason to change.

### 8.3. Check the cost of abstraction

After extracting, if `CheckoutCalculator` merely forwards every call through three empty wrappers, consider replacing it with an application service that orchestrates directly. Do not keep a facade just because the refactor produced it; an abstraction must have a real contract or role.

## 9. Choosing Encapsulate Collection When Callers Mutate Internal Data

Hypothesis: multiple callers grab an internal collection and add/remove elements directly, preventing the owner from enforcing invariants.

### 9.1. Before: exposed collection

~~~ts
class ShoppingCart {
  readonly lines: { sku: string; quantity: number }[] = [];
}

const cart = new ShoppingCart();
cart.lines.push({ sku: "SKU-1", quantity: -3 });
~~~

Callers can add negative quantities, mutate SKUs, or bypass duplicate-line checks. Encapsulate Collection with a meaningful API:

~~~ts
class ShoppingCart {
  private readonly lines: { sku: string; quantity: number }[] = [];

  add(sku: string, quantity: number): void {
    if (!sku.trim()) throw new Error("SKU_REQUIRED");
    if (!Number.isInteger(quantity) || quantity <= 0) {
      throw new Error("INVALID_QUANTITY");
    }

    const existing = this.lines.find(line => line.sku === sku);
    if (existing) existing.quantity += quantity;
    else this.lines.push({ sku, quantity });
  }

  snapshot(): readonly Readonly<{ sku: string; quantity: number }>[] {
    return this.lines.map(line => ({ ...line }));
  }
}
~~~

### 9.2. Do not wrap a collection if it is just a DTO

An immutable response DTO used to transfer data does not necessarily need add/remove methods. Encapsulation makes sense when the collection holds invariants or state the owner must control.

## 10. Choosing Introduce Parameter Object When Parameters Form a Concept

If several functions take the same group of values that always travel together, they may represent a named concept.

### 10.1. Before: loose parameters

~~~ts
function quoteShipping(
  subtotalCents: number,
  destinationZone: string,
  weightGrams: number,
  customerTier: string
): number {
  // ...
  return 0;
}
~~~

### 10.2. After: semantic input

~~~ts
type ShippingQuoteInput = Readonly<{
  subtotalCents: number;
  destinationZone: "local" | "remote";
  weightGrams: number;
  customerTier: "regular" | "premium";
}>;

function quoteShipping(input: ShippingQuoteInput): number {
  // ...
  return 0;
}
~~~

A parameter object helps group fields and validation. However, do not bundle parameters just because they share a type or happen to appear in one method. An object with 25 optional fields can make the contract fuzzier.

## 11. Choosing Replace Conditional with Polymorphism When Variants Own Distinct Behavior

A switch over payment types can grow continuously, with each branch holding its own authorize/void logic. If each type is a variant with a stable contract, polymorphism keeps behavior alongside each variant.

### 11.1. Before: growing conditional

~~~ts
type PaymentMethod = "card" | "bank_transfer";

function authorizationInstructions(method: PaymentMethod): string {
  switch (method) {
    case "card":
      return "authorize-card";
    case "bank_transfer":
      return "verify-bank-transfer";
  }
}
~~~

### 11.2. After: capability-oriented interface

~~~ts
interface PaymentMethodHandler {
  authorizationInstructions(): string;
}

class CardPaymentHandler implements PaymentMethodHandler {
  authorizationInstructions(): string {
    return "authorize-card";
  }
}

class BankTransferHandler implements PaymentMethodHandler {
  authorizationInstructions(): string {
    return "verify-bank-transfer";
  }
}
~~~

### 11.3. When a conditional is still the better choice

A small, stable, readable switch can be better than a class hierarchy. If there are only two values with no distinct behavior, polymorphism can introduce unnecessary classes. Decide based on rate of change, variant count, ownership, and practical extensibility.

## 12. Choosing Dependency Inversion When Policies Depend on Implementation Details

Hypothesis: domain/application policies depend directly on a specific SDK, ORM, or HTTP client, making adapter replacement or behavior testing difficult.

### 12.1. Before: use case imports an SDK

~~~ts
import { StripeClient } from "payment-sdk";

class CapturePaymentUseCase {
  constructor(private readonly stripe: StripeClient) {}

  async execute(paymentId: string, amountCents: number): Promise<void> {
    await this.stripe.capture(paymentId, amountCents);
  }
}
~~~

The use case knows about a specific SDK. Define a port based on the policy's needs:

~~~ts
interface PaymentCapturePort {
  capture(
    paymentId: string,
    amountCents: number,
    idempotencyKey: string
  ): Promise<void>;
}

class CapturePaymentUseCase {
  constructor(private readonly payments: PaymentCapturePort) {}

  async execute(
    paymentId: string,
    amountCents: number,
    idempotencyKey: string
  ): Promise<void> {
    await this.payments.capture(paymentId, amountCents, idempotencyKey);
  }
}
~~~

A concrete adapter implements the port using the SDK. Unit/component tests can use a fake; integration tests verify the adapter with a provider sandbox or contract tests.

### 12.2. Interfaces must belong to the caller's needs

Do not create a giant interface mirroring the entire SDK. A port should describe the capability the use case needs. If the port has 40 methods and the use case uses one, the abstraction has the wrong boundary.

### 12.3. Not every class needs an interface

A pure function or value object does not need an interface just to be mocked. Abstraction is valuable when there is a boundary, variation, side effect, or a real reason to substitute implementations.

## 13. Choosing Module Facade or Public DTO When Other Modules Know Too Many Internal Details

If Billing imports Orders' ORM entities, queries private tables, or edits state directly, the hypothesis is a leaked module boundary. You can expose semantically clear queries and commands:

~~~ts
type OrderPaymentSummary = Readonly<{
  orderId: string;
  paymentEligibility: "ready" | "not_ready" | "settled";
  amountDueCents: number;
  currency: "VND" | "USD";
}>;

interface OrderQueries {
  paymentSummary(orderId: string): Promise<OrderPaymentSummary | null>;
}

interface OrderCommands {
  recordShipment(orderId: string, trackingNumber: string): Promise<void>;
}
~~~

Consumers use the public contract instead of knowing column names, internal enums, or ORM relationships. The owner still enforces invariants when executing commands.

### 13.1. A facade must not merely rename the implementation

If `OrderFacade.getOrder()` returns the raw ORM entity with all private fields, the boundary has not improved. The contract must constrain exposed data and define semantics, permissions, errors, versioning, and freshness.

### 13.2. Do not force every interaction over HTTP

In a modular monolith, in-process interfaces or public module APIs can be enough. Add a network boundary only when independent deployment/operations or distributed contracts are required.

## 14. Choosing Extract Interface When Inverting Dependencies or Splitting Contracts

Extract Interface fits when:

- A consumer needs a smaller capability set than the current implementation provides.
- Multiple valid implementations exist.
- Consumers must be tested or deployed independently of concrete details.
- The interface has a clear owner and semantics.

Do not create interfaces just so every class has an `I` prefix or to multiply file counts. If there is only one stable implementation, no critical boundary, and no need for substitution, a concrete dependency can be simpler.

### 14.1. Interface Segregation

If an interface has many methods and consumers only need a subset, split capabilities by need. For example, `PaymentReadPort` and `PaymentCapturePort` may make sense if permissions and lifecycles differ. Do not split interfaces into single-method fragments unless they have distinct consumers or contracts.

## 15. Choosing Inline Class or Remove Middle Man When Abstractions Have No Responsibility

Refactoring does not always add abstractions. A wrapper that only forwards calls:

~~~ts
class ShippingFeeProvider {
  constructor(private readonly policy: ShippingPolicy) {}

  calculate(input: ShippingQuoteInput): number {
    return this.policy.calculate(input);
  }
}
~~~

If `ShippingFeeProvider` adds no validation, caching, authorization, mapping, or separate contract, it may just be a Middle Man. Inlining callers directly to `ShippingPolicy` can remove unnecessary layers.

Before deleting, check:

- Is the wrapper a public API used by consumers?
- Does it hold telemetry, authorization, or transaction boundaries?
- Could it become a real adapter in the near roadmap?
- Would removing it couple consumers to an undesirable implementation?

## 16. Combining Techniques Step by Step, Not All at Once

One problem may need multiple techniques, but execute them in a small sequence:

1. Characterization tests protect current behavior.
2. Extract Method to name steps.
3. Identify policy groups with distinct reasons to change.
4. Extract Class or Move Method to transfer ownership.
5. Introduce Port if the policy still depends on concrete adapters.
6. Switch callers and remove old dependency paths.
7. Re-measure change scope and test cost.

Not every problem needs all seven steps. If Extract Method solves enough of the problem, stop there.

## 17. Example Decisions from Hypothesis to Technique

| Observation | Hypothesis | Evidence to look for | Candidate technique |
| --- | --- | --- | --- |
| Method contains validation, pricing, and persistence blocks | One method combines multiple steps | Callers, side effects, tests per step | Extract Method, then consider Extract Class |
| Class edited independently by marketing and logistics | Multiple policies have different owners | PR history, owners, independent changes | Extract Class / Policy |
| Service reads many `Payment` fields to compute refund | Behavior belongs to `Payment` owner | Invariants, transactions, callers | Move Method or query contract |
| Multiple callers mutate `cart.lines` | Collection invariants unprotected | Write callers, negative-quantity bugs | Encapsulate Collection |
| Multiple functions take the same parameter group | Data group shares a concept | Co-occurring fields, shared validation | Introduce Parameter Object |
| Policy imports a concrete SDK | Policy depends on infrastructure details | Dependency graph, hard-to-swap adapters in tests | Dependency Inversion / Port |
| Module imports another module's ORM entity | Boundary leakage | Imports, private schema queries, migration history | Public DTO / Facade / Query Port |
| Wrapper only forwards | Abstraction lacks responsibility | No added policy, contract, or side effect | Inline Class / Remove Middle Man |

## 18. Validating the Hypothesis with Before and After Tests

### 18.1. Characterization tests

Before refactoring, record current results with representative inputs. These tests protect existing behavior so refactoring does not accidentally change logic. If current behavior turns out to be a bug, separate the bug fix from structural changes when possible.

### 18.2. Policy tests

After extracting `DiscountPolicy`, test directly:

- Valid coupon code.
- Nonexistent code.
- Expired code.
- Ineligible customer.
- Maximum discount cap.
- Boundary amounts and rounding.

Policy tests should not require a database or HTTP. If the policy depends on a clock, pass a clock or instant so tests remain deterministic.

### 18.3. Orchestration tests

Application services should test:

- Calling the right ports in contract order.
- Not calling payment when inventory reservation fails.
- Calling compensation if a later step fails.
- Keeping idempotency keys stable across retries.
- Not emitting events before commit.

### 18.4. Contract and integration tests

If changing a public interface, write contract tests with consumers. If moving repositories or transaction boundaries, write integration tests with a real adapter. A fake does not prove database transaction or provider semantics.

### 18.5. Tests should not lock code location

Do not assert that a method must live in `PaymentAggregate` or a class must be named `DiscountPolicy` if that is not a contract. Test behavior, invariants, side effects, and dependency direction using architecture tests when needed.

## 19. Using Dependency Graphs and Change History to Evaluate Results

After refactoring, verify whether the initial prediction held:

- Does one policy change still force edits in unrelated modules?
- Do callers still import internal entities or SDKs?
- Do dependencies point from policies to ports and from adapters to ports?
- Were any new circular dependencies introduced?
- Did duplicate rule copies decrease while semantics stayed intact?
- Do tests require less deep mocking while still verifying side effects?
- Are new classes cohesive rather than merely relocating methods?

### 19.1. Useful metrics

| Metric | Which hypothesis does it test? | Caution |
| --- | --- | --- |
| Number of change reasons/request groups editing a class | Divergent Change | Must classify business reasons |
| Modules edited per policy change | Shotgun Surgery | Exclude legitimate public contract updates |
| Fan-in/fan-out and dependency cycles | Coupling | High consumer count is not automatically bad |
| Callers reading internal fields | Feature Envy / Inappropriate Intimacy | Check semantics, not just field counts |
| Duplicate copies of the same rule | Duplicate Code | Verify identical semantics and versions |
| Test feedback duration | Testability | Separate unit and integration suites |
| Deep mocks in tests | Boundary / test coupling | Fewer mocks do not automatically mean better tests |
| Regression frequency in edited area | Risk | Investigate root causes |

There is no universal numeric threshold for a good class or good dependency. Metrics help observe trends and test predictions, not replace reading code and understanding the domain.

## 20. When Is the Hypothesis Wrong or When Must the Technique Change?

### 20.1. Extract Class results in two classes that always change together

If the new class and old class are always modified in the same commit for the same rule, the boundary may have no reason to exist. Consider inlining or redesigning the responsibility grouping.

### 20.2. Move Method creates a circular dependency

If moving a method into `Payment` forces `Payment` to call back into `RefundService` to finish the workflow, ownership may have been misunderstood. Keep orchestration in the application service and put pure invariants in the appropriate domain object/port.

### 20.3. Dependency Inversion creates an overly broad interface

If the port mirrors the entire SDK, consumers remain coupled. Narrow the port to the capabilities actually needed or keep the concrete dependency if the abstraction adds no value.

### 20.4. Replace Conditional with Polymorphism creates too many classes

If branches rarely change, hold no distinct behavior, and merely return constants, a switch may be simpler. Do not create a class hierarchy just to follow a pattern.

### 20.5. Introduce Parameter Object only bundles variables

If the new object has no semantics, validation, or cohesion, it just turns a parameter list into a field list. Name it after a domain concept and verify that the fields truly belong together.

### 20.6. Extract Method leaves the original method with multiple reasons to change

Naming code blocks improves readability but does not necessarily change ownership. If the hypothesis involves multiple independent policies, continue evaluating Extract Class or module boundaries.

## 21. Principles to Avoid Mechanical Refactoring

1. **Never choose a technique before stating a hypothesis.** Patterns do not replace diagnosis.
2. **Never move behavior just because it reads many fields.** Identify who owns the invariants and transactions.
3. **Never merge code just because syntax looks similar.** Compare semantics, versions, timing, and policy owners.
4. **Never create an interface for every class.** Only abstract valuable boundaries or capabilities.
5. **Never split classes by method count or line count.** Cohesion and reasons to change matter more than size.
6. **Never create empty facades.** An intermediate layer must have a contract or responsibility.
7. **Never alter behavior unintentionally.** Use characterization tests and separate refactoring from behavior changes when possible.
8. **Never refactor the whole system in one PR.** Slice by boundaries so changes remain rollbackable.
9. **Never keep a wrong abstraction just because of sunk cost.** New evidence may require reversing a refactor.
10. **Stop once the hypothesis is resolved.** Do not keep layering patterns if the goal is already met.

## 22. Case Exercises and Suggested Solutions

### Exercise 1. Long Method containing one unified algorithm

A 90-line method computes an installment schedule with multiple tightly coupled rounding steps. It only changes when installment calculation policy changes and already has strong boundary tests.

**Hint:** Do not automatically Extract Class. You may Extract Method to name steps if it improves readability, but keep the algorithm under the same owner if the steps change together and share invariants.

### Exercise 2. A class modified for two independent policies

`PricingService` changes whenever marketing updates coupons and whenever logistics updates shipping tables.

**Hint:** Gather change history and owners. If the two policies are independent, Extract Class/Policy to separate responsibilities. Verify coupon changes do not require editing shipping policy.

### Exercise 3. Feature Envy in RefundService

`RefundService` reads several `Payment` fields to calculate the refundable amount. The `Payment` aggregate owns capture/refund invariants.

**Hint:** Apply Move Method or expose a method/query from `Payment` if transaction and ownership align. Keep orchestration/provider calls in the application service if that is its distinct responsibility.

### Exercise 4. Duplicate Code with different semantics

Two modules share a formula subtracting fee from amount, but one uses the current fee while the other uses the fee snapshot at invoice issuance time.

**Hint:** Do not merge immediately. Field names and arithmetic match, yet temporal semantics differ. You may share a pure primitive if truly identical, but keep the two policies and contracts separate.

### Exercise 5. Controllers mutating an internal collection

Multiple controllers call `cart.lines.push()` and bugs with negative quantities appear.

**Hint:** Encapsulate Collection, move add/remove onto `ShoppingCart`, and protect invariants. Add tests for quantity, duplicate SKUs, and limits.

### Exercise 6. Use case depends on a concrete SDK

`CapturePaymentUseCase` imports the provider's SDK and tests must mock a large SDK object.

**Hint:** Define a small port around the capture capability, and have an adapter implement it with the SDK. Test the use case with a fake and the adapter with contract/integration tests.

### Exercise 7. A switch with two stable branches

`PaymentMethod` only has card and bank transfer; both branches return an instruction string and there is no plan to add new types.

**Hint:** A switch may be sufficient. Replace Conditional with Polymorphism may not justify the cost of a class hierarchy.

### Exercise 8. A forwarding-only wrapper

`ShippingService` only calls `ShippingPolicy.calculate()` and adds no validation, telemetry, or contract.

**Hint:** Consider Inline Class / Remove Middle Man. Check public APIs and consumers before deleting.

### Exercise 9. Move Method causes a circular dependency

Moving `confirmRefund()` into `Payment` forces `Payment` to call back into `RefundApplicationService` to log audit records and call the provider.

**Hint:** Domain behavior and orchestration may be mixed. Keep the workflow in the application service; move pure invariants into `Payment` and use ports/events for side effects requiring boundaries.

### Exercise 10. Tests pass without proving the hypothesis

After Extract Class, unit tests on the new class pass, yet change history still shows the new class and old class always edited together.

**Hint:** Passing behavior tests does not prove a boundary is valuable. Re-examine cohesion and change history; the new class may not be an independent responsibility and should be inlined or given a better boundary.

## 23. Technique Selection Checklist

Before refactoring, write down:

1. **Hypothesis:** Is the problem about responsibility, ownership, or dependency direction?
2. **Observation:** What do the code, callers, data, and change history show?
3. **Prediction:** After refactoring, which kinds of changes will stop rippling to which components?
4. **Refuting evidence:** What would justify keeping the current structure?
5. **Smallest technique:** Extract Method, Move Method, Extract Class, Encapsulate Collection, Parameter Object, or dependency change?
6. **Behavior to preserve:** Which outputs, errors, side effects, ordering, and transactions are contracts?
7. **Consumer scope:** Who uses the API or representation that will change?
8. **Tests:** Which unit, component, integration, contract, or architecture tests verify it?
9. **Abstraction cost:** Are we creating wrappers, interfaces, or classes that add no value?
10. **Stop criteria:** What evidence shows the hypothesis has been resolved?

## 24. Summary

Choosing the right refactoring technique starts with a **hypothesis about responsibilities or dependencies**, not from a smell name. If a method is simply hard to read, Extract Method may be enough. If behavior sits on the wrong owner, Move Method may fit. If a class has multiple reasons to change, consider Extract Class. If callers mutate internal state, Encapsulate Collection can protect invariants. If policies depend on concrete SDKs or schemas, a small port and Dependency Inversion can clarify boundaries.

Every choice should be checked against callers, data, change history, tests, and the dependency graph. The right technique produces predictable outcomes: smaller change propagation, clearer ownership, more focused tests, or cleaner dependency direction. If a refactor only adds classes, interfaces, and wrappers without improving those things, change the hypothesis or stop.

A good refactoring workflow always has **reasoning, evidence, small changes, verification, and stop criteria**. That way, refactoring improves maintainability instead of becoming pattern application by habit.
