# Evaluating Whether Reducing Coupling Scatters a Unified Responsibility

## Learning Objectives

After this lesson, you will be able to:

- Distinguish coupling (the degree of interdependence between components) from cohesion (how tightly responsibilities inside a component belong together).
- Recognize when decoupling splits a single business rule across too many classes or modules.
- Evaluate boundaries using a concrete change scenario by tracing related data, decisions, and invariants.
- Choose an appropriate level of separation to keep responsibilities unified while still containing cascading impact.

## 1. Reducing Coupling Alone Does Not Create Good Design

When improving a design, we often want to reduce coupling so one component can change with minimal impact on others. However, focusing solely on reducing direct references between classes can lead to creating many small classes, interfaces, adapters, or intermediary services. A rule with unified business meaning then gets split into fragments, and readers must trace through many places to understand the complete behavior.

To evaluate a boundary, look at two dimensions simultaneously:

- **Coupling:** how much one component depends on another. High coupling often causes a change in one place to trigger changes elsewhere.
- **Cohesion:** whether data, decisions, and behavior inside a component work together to serve a single purpose. High cohesion makes a component's responsibility easy to explain and gives it one clear owner.

The design goal is usually to reduce unnecessary coupling while maintaining high cohesion. These two goals are related but are not automatically achieved together. You can eliminate direct references by splitting one rule into multiple services, yet if those services always have to change together, the responsibility has been scattered.

For example, "calculating the amount a customer must pay for an order" is a business responsibility that may include product prices, promotions, discount caps, taxes, and rounding rules. If each decision sits in a module without clear business boundaries, developers must coordinate across multiple places to change a single pricing rule.

Conversely, not every calculation step belongs in one massive class. Tax may be a separate policy because it has an independent rule source, owner, and rate of change. What matters is that the system still has a component orchestrating and taking responsibility for the final outcome, while contracts between parts accurately represent business invariants.

## 2. Signs That a Responsibility Is Being Scattered

A responsibility may be over-fragmented when multiple signs appear together:

1. **No single place explains the final result:** each class only knows one small step, while the meaning of the whole flow only emerges across a long call chain.
2. **One business change requires editing multiple modules simultaneously:** changing a discount cap requires updating an eligibility checker, a price calculator, an order validator, and tests across different locations.
3. **Components always change together:** they are structurally separated but share the same reason to change and release cadence.
4. **Intermediate data is passed through many layers:** classes create DTOs just to forward values, rename fields, or re-wrap data without protecting any decision.
5. **Invariants are checked in multiple places:** discount caps, order status checks, or rounding rules are duplicated across modules, risking inconsistent interpretations.
6. **Callers must know too much about ordering:** the caller must invoke `checkEligibility()`, then `calculateDiscount()`, then `applyCap()`, and finally `roundTotal()` in the exact right order to produce a valid result.
7. **Testing complete behavior requires mocking too many collaborators:** a simple rule requires mocking numerous internal classes because logic has been spread across many collaborators.

No single sign by itself proves a design is wrong. A multi-step workflow may reflect real business complexity. You need to see whether those steps hold independent responsibilities, have stable contracts, and can change separately.

## 3. Example: Reducing Coupling While Scattering Pricing Rules

Suppose a sales application has a rule: eligible orders receive a 10% discount, capped at 500,000 VND. The post-discount amount serves as the taxable base under current policy.

### 3.1. Initial Implementation

An `OrderPricingPolicy` class keeps the decisions belonging to the pricing responsibility together:

```ts
type OrderLine = {
  unitPrice: number;
  quantity: number;
};

type PriceQuote = {
  subtotal: number;
  discount: number;
  taxableAmount: number;
  total: number;
};

class OrderPricingPolicy {
  quote(lines: OrderLine[], taxRate: number): PriceQuote {
    const subtotal = lines.reduce(
      (sum, line) => sum + line.unitPrice * line.quantity,
      0,
    );

    const eligible = subtotal >= 2_000_000;
    const discount = eligible
      ? Math.min(subtotal * 0.10, 500_000)
      : 0;

    const taxableAmount = subtotal - discount;
    const tax = Math.round(taxableAmount * taxRate);

    return {
      subtotal,
      discount,
      taxableAmount,
      total: taxableAmount + tax,
    };
  }
}
```

This example keeps pricing decisions in one place. In a real system, the class would use an exact money type, specify currency, and clarify rounding rules. The purpose here is to illustrate responsibility ownership: one component can explain how the final quote is produced.

### 3.2. Over-Splitting Approach

To reduce coupling, a team might split each calculation into a separate interface and class:

```ts
interface SubtotalCalculator {
  calculate(lines: OrderLine[]): number;
}

interface DiscountEligibilityChecker {
  isEligible(subtotal: number): boolean;
}

interface DiscountCalculator {
  calculate(subtotal: number): number;
}

interface DiscountCapApplier {
  apply(discount: number): number;
}

interface TaxableAmountCalculator {
  calculate(subtotal: number, discount: number): number;
}

interface TaxCalculator {
  calculate(amount: number, rate: number): number;
}
```

A `CheckoutService` must then know the coordination order:

```ts
const subtotal = subtotalCalculator.calculate(lines);
const eligible = eligibilityChecker.isEligible(subtotal);
const rawDiscount = eligible ? discountCalculator.calculate(subtotal) : 0;
const discount = discountCapApplier.apply(rawDiscount);
const taxableAmount = taxableAmountCalculator.calculate(subtotal, discount);
const tax = taxCalculator.calculate(taxableAmount, taxRate);
const total = taxableAmount + tax;
```

The interfaces reduce direct dependencies on concrete classes, but the caller must know the entire pricing flow and take responsibility for coordinating the steps. If a new rule requires applying the discount cap before checking eligibility, or changes the taxable base, `CheckoutService` and multiple collaborators must be updated together.

This is a case of reducing coupling at the reference level while weakening cohesion at the business level. The small classes do not represent independent capabilities; they are merely fragments of one shared decision.

### 3.3. A More Balanced Boundary

We can keep a single pricing contract on the application side and let the pricing component own the overall process:

```ts
interface OrderPricing {
  quote(request: QuoteRequest): Promise<PriceQuote>;
}

type QuoteRequest = {
  lines: OrderLine[];
  customerId: string;
  destination: string;
};

class OrderPricingService implements OrderPricing {
  constructor(
    private readonly promotions: PromotionPolicy,
    private readonly taxPolicy: TaxPolicy,
  ) {}

  async quote(request: QuoteRequest): Promise<PriceQuote> {
    const subtotal = calculateSubtotal(request.lines);
    const discount = await this.promotions.discountFor({
      customerId: request.customerId,
      subtotal,
    });
    const taxableAmount = subtotal - discount;
    const tax = this.taxPolicy.calculate(taxableAmount, request.destination);

    return buildQuote({ subtotal, discount, taxableAmount, tax });
  }
}
```

`OrderPricingService` still owns the responsibility of creating a price quote and ensuring the steps are coordinated properly. `PromotionPolicy` and `TaxPolicy` are collaborators with distinct business meaning: they can be managed or changed according to promotion policies and tax regulations. Callers only need to call `quote()`.

A good boundary does not have to be a single class. It is a place that centralizes a unified decision or invariant, while parts with independent reasons to change sit behind stable contracts.

## 4. Evaluating with a Concrete Change Scenario

You cannot conclude a design has good cohesion just by looking at the number of classes or interfaces. Pick a realistic change and trace its impact.

For the pricing example, suppose the new requirement is: "The 10% discount rate still applies, but the discount cap changes from 500,000 to 300,000 VND; tax continues to be calculated on the post-discount amount."

Apply this same scenario to both designs:

| Question | Over-split design | Unified pricing boundary |
| --- | --- | --- |
| Locating where the discount cap is owned | May need to check `DiscountCalculator`, `DiscountCapApplier`, and their configurations. | Look at the promotion policy used by `OrderPricingService`. |
| Changes required | May require editing multiple classes or scattered configurations. | Update the policy or config value where the cap is owned. |
| Verifying the taxable base | Caller must ensure intermediate values are passed properly. | The pricing flow preserves ordering and produces `taxableAmount`. |
| Test scope | Many small unit tests plus a complex caller coordination test. | Promotion policy tests and end-to-end quote tests through the contract. |
| Risk | Caller may coordinate steps incorrectly or skip a step. | Need to manage changes in collaborators and the pricing service contract. |

An evaluation should record evidence, not just "less coupling" or "more classes". For example:

1. Identify the new requirement and the affected business rule.
2. Locate where the discount cap is defined and where it is applied.
3. Trace data from subtotal to discount, taxable amount, and total.
4. Check whether multiple places duplicate the same rule or invariant.
5. Identify which classes must change, why they change, and whether they share the same reason to change.
6. Run or design tests for the complete price quote to verify ordering and results.
7. Evaluate whether the policy can change without forcing callers to know internal details.

If changing one business number requires editing multiple classes just to pass values across steps, that is a sign the responsibility may have been scattered. If a tax policy changes independently and only requires swapping the `TaxPolicy` implementation while the quote contract stays unchanged, that separation may be well-justified.

## 5. Criteria for Determining Whether a Responsibility Is Unified

Evaluate using the following criteria instead of relying on class size:

### 5.1. Same Reason to Change

Parts usually belong inside the same boundary if they change due to the same business rule. If changing the discount cap always requires reviewing eligibility conditions and discount calculation, these decisions may belong to the same promotion policy.

Conversely, if regional tax rate changes are managed by the legal/compliance team on an independent update schedule, the tax policy can be a separate collaborator.

### 5.2. Protecting the Same Invariant

An invariant is a condition that must always remain true. For example:

- Total discount does not exceed the allowed cap.
- Taxable amount is derived from the value after applying policy discounts.
- Total payment equals the taxable amount plus the validly computed tax.

If these invariants are split across multiple callers that coordinate steps themselves, it is easy for a call path to omit a step or apply steps in the wrong order. Enforcement of invariants should reside in a component that holds sufficient information to uphold them.

### 5.3. Shared Data and Lifecycle Ownership

Data that is always read, updated, and validated together may belong within one boundary. If a rule only makes sense alongside a group of data, separating it can force callers to pass numerous parameters or intermediate states.

However, sharing data does not automatically mean living in the same class. An object can be passed across a clear contract between two independent components if each side has its own distinct responsibility.

### 5.4. Can the Responsibility Be Explained in One Sentence?

A good component can usually be described in one concrete sentence, such as: "`OrderPricingService` produces the final price quote according to promotion and tax policies." If a component's description is "receives data and calls five small services in the right order," it may only be forwarding work without owning a clear responsibility.

### 5.5. Does the Caller Have to Know the Internal Workflow?

Callers should know the capability a component provides and the inputs required. Callers should not have to know internal steps, coordination sequence, or how the other component protects its invariants. If callers must understand those details, the abstraction may not yet be complete.

## 6. When Should Part of a Responsibility Be Split Out?

Splitting is sensible when the extracted part has one or more of the following traits:

- Has an independent and relatively stable reason to change.
- Has its own policy or algorithm that can be expressed by a meaningful contract.
- Has a separate business owner or operational team.
- Can be tested independently without recreating the caller's entire workflow.
- Can swap implementations without forcing callers to change how they coordinate.
- Has sufficiently different security, performance, scalability, or deployment requirements to warrant its own boundary.

For example, country-specific tax rules can be separated into `TaxPolicy` if they have their own data sources and update cadence. The pricing aggregator remains responsible for ensuring the final result adheres to the pricing process. This boundary reduces coupling between pricing logic and tax policy details without forcing every caller to compute taxes on their own.

Cases that typically do not need splitting yet:

- A function that only forwards a parameter without making any decision or protecting any invariant.
- An interface with only one implementation, no need for substitution, and no clear testing boundary.
- A class created just to hold a single line of logic that forces readers to jump across many files.
- Parts that are always edited, released, and tested together with no independent ownership rationale.

These are signals to re-examine the design, not absolute bans against splitting. A small class can still be useful if it names a domain concept or protects an important rule.

## 7. Distinguishing Responsibility Separation from Deployment Distribution

Splitting a class within the same process differs from extracting part of the domain into an independent networked service. When splitting into services or microservices, beyond source-code coupling, you also introduce communication and operational coupling:

- **Network latency and failures:** a flow that used to be a function call can become multiple remote requests.
- **Data consistency:** a rule that needs to update multiple pieces of data may no longer sit within the same transaction.
- **Contract versioning:** services may deploy at different times, requiring backward compatibility and transition periods.
- **Observability and error handling:** requires correlation IDs, tracing, timeouts, retries, and mechanisms to handle partial failures.
- **Ownership:** teams must clearly define which service is responsible for business decisions and which data is the source of truth.

You should not distribute a unified responsibility across multiple services just to make an architecture diagram look loosely coupled. If a process requires multiple synchronous steps and jointly protects an invariant, distributing it can increase coordination costs and reduce reliability.

Conversely, a separate deployment boundary can be sensible when a capability has an independent lifecycle, load profile, security posture, ownership, or release need. In that case, you need appropriate contracts and consistency workflows—such as explicit orchestration, domain events, and compensating actions when a shared transaction cannot be used.

## 8. How to Redesign When a Responsibility Is Scattered

When you notice a rule is spread across multiple modules, you can improve it step by step:

1. **Name the responsibility:** describe it in one sentence with an action and an object, e.g., "generate an order price quote."
2. **Find shared invariants:** list conditions that must always hold true and the data needed to protect them.
3. **Trace change scenarios:** identify places that must be edited when a rule changes and distinguish parts changing for the same reason from parts merely affected by technical dependencies.
4. **Choose the decision owner:** consolidate the workflow and invariants into a component with a clear name, contract, and responsibility.
5. **Keep collaborators with independent reasons separate:** place them behind small, stable interfaces; avoid classes that only forward calls.
6. **Reduce caller knowledge:** provide a business-level operation so callers do not have to coordinate internal steps.
7. **Test complete behavior:** verify outputs, rule application order, and edge cases through the public contract.
8. **Re-evaluate cost:** check the number of edit points, coordination complexity, substitutability, and clarity of ownership.

In the pricing example, `CheckoutService` can call `OrderPricing.quote()` once. Internally, the pricing service coordinates `PromotionPolicy` and `TaxPolicy`. Callers do not need to know how discounts, discount caps, or taxable bases are computed. If the promotion policy changes, the team edits where that policy is owned and re-verifies the pricing quote contract.

## 9. A Short Evaluation Template for Practical Changes

When reviewing a proposed class or module split, record answers to the following:

| Question | Evidence to look for |
| --- | --- |
| What responsibility is being separated? | Business description before and after the split. |
| Does the separated part have its own reason to change? | Change scenarios and rule owner. |
| Which invariants must be preserved? | Conditions, data, and operation ordering. |
| Does the caller have to coordinate multiple steps? | Call chains and intermediate data. |
| Does it reduce the number of places to edit on change? | List of files/modules needing updates in a concrete scenario. |
| Does it introduce new coupling? | Contracts, network, transactions, configuration, or versioning. |
| Which tests prove the boundary works? | Unit tests, contract tests, integration tests, or workflow tests. |

A change may increase the number of classes yet still improve the design if it consolidates the right decisions in one place and isolates parts with a separate rate of change. Conversely, a change may reduce direct imports yet force callers to orchestrate more components; in that case, the coupling reduction may not offset the loss of cohesion.

## 10. Checklist for Balancing Coupling and Cohesion

- Does each component have a responsibility that can be explained in one clear sentence?
- Do internal data and decisions work together toward one purpose?
- Do separated parts genuinely have independent reasons to change or independent ownership?
- How many places does a concrete change scenario touch, and why?
- Is any invariant being checked or implemented repeatedly across multiple modules?
- Must callers know the internal step sequence to produce a valid outcome?
- Do interfaces express business capabilities or merely mirror concrete class method names?
- Does the split add network failures, distributed transactions, contract versioning, or operational overhead?
- Are there complete behavioral tests at the boundary proving the responsibility remains unified?

Reducing coupling is valuable when it helps components change independently while keeping responsibilities and invariants in an understandable place. Use concrete change scenarios to validate boundaries: if a unified rule is split across multiple places and callers must coordinate them manually, consider consolidating ownership. If an extracted part has an independent reason to change and a clear contract, it can lower coupling while keeping cohesion intact.
