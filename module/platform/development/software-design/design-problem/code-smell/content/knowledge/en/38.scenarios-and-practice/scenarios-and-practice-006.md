# Moving Behavior That Deeply Accesses Another Class's Data

An order management system has a discount calculation method inside `OrderService`. This method accepts `Customer`, reads membership level, membership start date, purchase history, lifetime spend, and return count, and then applies customer-specific rules. Whenever membership policy changes, the team has to edit `OrderService` even though most of the data and rules belong to `Customer`.

This scenario commonly suggests **Feature Envy**: a method appears more interested in another object's data and behavior than in the object containing it. One possible refactoring is **Move Method** to place behavior close to the data and invariants it depends on.

However, reading multiple fields of another object does not automatically mean a method should move. An application service may need to coordinate multiple aggregates; a domain policy may intentionally live in its own service; a DTO formatter may read many fields because its job is presenting data. You must determine who owns the rule, who protects the invariants, and what shares reasons to change with the behavior.

This lesson belongs to the **Scenarios and Practice** chapter of the Code Smell module. We will practice identifying Feature Envy, tracing data ownership, comparing candidate locations for behavior, moving methods step by step, and verifying with tests. The goal is placing behavior near the data and rules it actually serves, while preserving contracts and avoiding new coupling.

## Learning Objectives

After this lesson, you will be able to:

1. Recognize signals of a method accessing excessive data from another object.
2. Distinguish Feature Envy from legitimate orchestration, mapping, and domain services.
3. Determine ownership of data, invariants, and business rules.
4. Choose between Move Method, Extract Class, or keeping behavior in the current service.
5. Refactor step by step without unintentionally altering public behavior.
6. Write tests for outputs, boundary cases, and side effects before and after moving.
7. Evaluate dependencies, encapsulation, and changeability after refactoring.

## 1. Initial Scenario

Suppose an application has `Customer` and `Order`:

~~~typescript
type MembershipLevel = "BASIC" | "SILVER" | "GOLD";

type Customer = {
  id: string;
  membership: MembershipLevel;
  memberSince: Date;
  lifetimeSpend: number;
  returnCount: number;
};

type Order = {
  id: string;
  customerId: string;
  subtotal: number;
};

class OrderService {
  calculateDiscount(order: Order, customer: Customer): number {
    let rate = 0;

    if (customer.membership === "SILVER") {
      rate = 0.05;
    }

    if (customer.membership === "GOLD") {
      rate = 0.1;
    }

    const memberYears =
      new Date().getFullYear() - customer.memberSince.getFullYear();

    if (memberYears >= 5) {
      rate += 0.02;
    }

    if (customer.lifetimeSpend >= 50_000) {
      rate += 0.03;
    }

    if (customer.returnCount > 10) {
      rate -= 0.02;
    }

    return Math.max(0, Math.min(rate, 0.2)) * order.subtotal;
  }
}
~~~

The method takes `Order` and `Customer`, yet almost all decisions rely on `Customer` data. `Order` mainly supplies `subtotal` to compute the discount amount.

This is a signal to question ownership, not yet enough to conclude.

### 1.1. Observation

We can observe:

- The method resides in `OrderService`.
- Multiple conditions read fields from `Customer`.
- Those conditions describe membership, tenure, spending, and returns.
- `Order` is only used to fetch `subtotal`.
- Membership policies can change independently of `Order` lifecycle.

### 1.2. Hypothesis

> The rules determining the discount rate belong to `Customer` or a membership policy, yet currently reside in `OrderService`. When membership policies change, `OrderService` has to change too.

This hypothesis can be tested by reading domain rules, callers, commit history, and other methods using the same `Customer` data.

## 2. What Is Feature Envy?

Feature Envy is a code smell where a method seems more interested in another object's data or behavior than in the object containing it.

Signals can include:

- Reading many fields from the same external object.
- Calling a chain of getters on that object.
- Calculating primarily from external data.
- Needing to know the internal structure of another object.
- Changing for the same reasons as the accessed class.
- A policy change forcing edits to a method in a class that does not own the policy.

Some metrics or tools detect field accesses or dependencies, yet fail to grasp full business semantics. You must read behavior and change history.

### 2.1. Counting Getters Is Not Enough

A method calling five getters is not necessarily Feature Envy. For example, a presenter building a response from `Customer` may need to read many fields because its job is converting domain data into a DTO.

Conversely, a method calling only two getters while enforcing a core `Customer` business rule can still be misplaced.

The key question is: **who owns this behavior according to domain ownership and reasons to change?**

## 3. Tracing Ownership Before Move Method

Before moving code, determine:

| Question | Evidence to Inspect |
| --- | --- |
| Who owns the data? | Entities/value objects and persistence mapping |
| Who protects the invariants? | Constructors, factories, domain methods |
| Which domain owns the rule? | Business specifications and policy owner |
| Who calls the behavior? | Call graph and use cases |
| What changes alongside this behavior? | Commit/PR history |
| Are there side effects? | Repositories, events, payments, clock, external APIs |
| Are multiple objects involved? | Domain relationships and use-case boundaries |

### 3.1. Three Options for Placing Behavior

**Place in `Customer`:** suitable if the rule is intrinsic behavior of a `Customer`, depends primarily on `Customer` state, and does not coordinate multiple aggregates.

**Place in `MembershipPolicy` / Domain Service:** suitable if the policy is managed independently, coordinates multiple sources of data, or applies across multiple customer/account types.

**Keep in `OrderService` / Application Service:** suitable if the method mainly orchestrates a workflow across `Order`, `Customer`, `Pricing`, and external ports rather than owning a single entity's policy.

Do not pick a location based purely on getter count.

## 4. Option A: Move Method into `Customer`

If the discount policy is intrinsic `Customer` behavior, we can move the method:

~~~typescript
class Customer {
  constructor(
    readonly id: string,
    private readonly membership: MembershipLevel,
    private readonly memberSince: Date,
    private readonly lifetimeSpend: number,
    private readonly returnCount: number
  ) {}

  discountRate(asOf: Date): number {
    let rate = 0;

    if (this.membership === "SILVER") {
      rate = 0.05;
    }

    if (this.membership === "GOLD") {
      rate = 0.1;
    }

    const memberYears =
      asOf.getFullYear() - this.memberSince.getFullYear();

    if (memberYears >= 5) {
      rate += 0.02;
    }

    if (this.lifetimeSpend >= 50_000) {
      rate += 0.03;
    }

    if (this.returnCount > 10) {
      rate -= 0.02;
    }

    return Math.max(0, Math.min(rate, 0.2));
  }
}

class OrderService {
  calculateDiscount(
    order: Order,
    customer: Customer,
    asOf: Date
  ): number {
    return customer.discountRate(asOf) * order.subtotal;
  }
}
~~~

The rate-determination behavior now lives next to the state it uses. `OrderService` merely combines the rate with `subtotal`.

### 4.1. Why Pass `asOf` Instead of Calling the Clock Internally?

The original example called `new Date()` directly. That made results depend on execution time and made tests unstable. Passing the timestamp lets callers or a `Clock` boundary control time.

This is a change in how a dependency is supplied; check the API and caller tests. Do not silently alter how membership tenure years are computed if the domain uses anniversary dates or a specific timezone.

### 4.2. Preserving the Public Contract

If existing callers rely on `OrderService.calculateDiscount`, keep the method as a wrapper during transition:

~~~typescript
class OrderService {
  calculateDiscount(
    order: Order,
    customer: Customer,
    asOf: Date
  ): number {
    return customer.discountRate(asOf) * order.subtotal;
  }
}
~~~

Once callers migrate and the wrapper is no longer needed, remove it in a separate step. Do not leave discount logic duplicated in two places.

## 5. Option B: Extract `MembershipPolicy`

If the policy has an independent owner or applies across multiple customer types, move the logic into a policy object:

~~~typescript
interface MembershipPolicy {
  discountRate(customer: Customer, asOf: Date): number;
}

class DefaultMembershipPolicy implements MembershipPolicy {
  discountRate(customer: Customer, asOf: Date): number {
    let rate = 0;

    if (customer.membership === "SILVER") rate = 0.05;
    if (customer.membership === "GOLD") rate = 0.1;

    const years =
      asOf.getFullYear() - customer.memberSince.getFullYear();

    if (years >= 5) rate += 0.02;
    if (customer.lifetimeSpend >= 50_000) rate += 0.03;
    if (customer.returnCount > 10) rate -= 0.02;

    return Math.max(0, Math.min(rate, 0.2));
  }
}
~~~

This can be a good choice when:

- The policy is changed by a separate owner.
- There are multiple customer types or channels.
- The policy depends on campaigns or configuration.
- Policies need versioning or rule experimentation.
- The `Customer` entity should not know promotional program details.

Yet if the policy is simply natural `Customer` behavior, a separate policy class can add unnecessary indirection.

## 6. Option C: Keep Orchestration in the Application Service

Suppose pricing rules combine `Customer`, `Order`, `Campaign`, and `ShippingQuote`. Then an application service can coordinate:

~~~typescript
class PlaceOrder {
  constructor(
    private readonly membershipPolicy: MembershipPolicy,
    private readonly campaignPolicy: CampaignPolicy,
    private readonly shippingPolicy: ShippingPolicy
  ) {}

  calculateTotal(
    order: Order,
    customer: Customer,
    campaign: Campaign,
    shipping: ShippingQuote,
    asOf: Date
  ): number {
    const memberRate =
      this.membershipPolicy.discountRate(customer, asOf);

    const campaignDiscount =
      this.campaignPolicy.discount(order, campaign);

    const shippingFee =
      this.shippingPolicy.fee(order, shipping);

    return order.subtotal
      - order.subtotal * memberRate
      - campaignDiscount
      + shippingFee;
  }
}
~~~

Here the service coordinates multiple policies. Accessing `Customer` is not automatically Feature Envy when its responsibility is orchestrating a use case. Still, individual policies should own the rules they protect.

## 7. Verifying Behavior Before Moving

Before refactoring, establish the contract:

- `BASIC` has no base membership discount.
- `SILVER` and `GOLD` have their respective base rates.
- Membership tenure is calculated per the agreed calendar/anniversary rule.
- Lifetime spend meeting the threshold adds a bonus.
- Return count exceeding the threshold reduces the bonus.
- Rate is non-negative and capped at the ceiling.
- Total discount applies accurately to `subtotal`.

Example rate test:

~~~typescript
describe("Customer.discountRate", () => {
  const asOf = new Date("2026-06-01T00:00:00Z");

  it("applies the gold membership rate", () => {
    const customer = new Customer(
      "C-1",
      "GOLD",
      new Date("2024-01-01T00:00:00Z"),
      10_000,
      0
    );

    expect(customer.discountRate(asOf)).toBe(0.1);
  });

  it("caps the combined rate", () => {
    const customer = new Customer(
      "C-2",
      "GOLD",
      new Date("2010-01-01T00:00:00Z"),
      100_000,
      0
    );

    expect(customer.discountRate(asOf)).toBeLessThanOrEqual(0.2);
  });
});
~~~

Expected values must be checked against the business policy. If tenure is measured by anniversary rather than calendar year difference, tests must express the exact boundary.

### 7.1. Same-Contract Before/After Tests

Keep tests at the public behavior level so logic can move from `OrderService` to `Customer` or `MembershipPolicy` without changing the meaning of expectations.

### 7.2. Error and Boundary Tests

Add tests for:

- `memberSince` in the future or invalid dates;
- negative `lifetimeSpend` if disallowed by domain rules;
- negative or out-of-bounds `returnCount`;
- dates right around the anniversary;
- monetary rounding;
- failing policy dependencies if using a service.

Do not invent arbitrary validation rules that the domain has not specified as invariants.

## 8. Step-by-Step Move Method Workflow

~~~mermaid
flowchart TD
  A["Read method and contract"] --> B["Identify data owner and policy owner"]
  B --> C["Write/verify behavior tests"]
  C --> D["Choose Customer, Policy, or Application Service"]
  D --> E["Move logic, keep wrapper if needed"]
  E --> F["Run tests and inspect callers"]
  F --> G{"Behavior and dependencies right?"}
  G -->|Yes| H["Migrate callers and remove wrapper safely"]
  G -->|No| I["Fix, narrow, or roll back"]
  H --> J["Review cohesion and coupling after change"]
~~~

### Step 1 — Read the Full Behavior

Read the method, helpers, callers, field accesses, side effects, and tests. Note outputs, errors, and invariants.

### Step 2 — Identify Ownership

Determine which class owns the data and rules. Inspect the domain model, team ownership, and change history.

### Step 3 — Choose the Destination

- `Customer` if the behavior belongs to intrinsic state/invariants.
- `MembershipPolicy` if the policy is independent or spans multiple entities.
- Application Service if it primarily orchestrates multiple steps or aggregates.

### Step 4 — Write Tests Protecting Behavior

Test outputs, edge cases, errors, and side effects. Use fixed time or an injected clock whenever time affects results.

### Step 5 — Move One Behavior

Use IDE refactoring or controlled manual edits. Avoid renaming APIs, changing schemas, and altering business rules simultaneously.

### Step 6 — Migrate Callers

Update callers in batches. Keep a compatibility wrapper if some consumers cannot migrate at the same time.

### Step 7 — Run Tests and Review the Diff

Check behavior, dependency direction, public APIs, and serialization. Confirm the old method no longer holds duplicated logic.

### Step 8 — Remove Wrappers/Legacy Paths

Remove only after finding and migrating all supported consumers. For public APIs, follow appropriate deprecation/versioning.

### Step 9 — Re-Evaluate

Verify whether cohesion improved at the destination, coupling decreased, the destination genuinely owns the behavior, and tests are easier to understand.

## 9. When Should You Not Move Method?

### 9.1. Application Orchestration

A use case reads `Customer`, `Order`, `Inventory`, and `Payment` to coordinate a workflow. The method accesses many objects, yet its responsibility is orchestration. Moving it all into `Customer` would force `Customer` to know too many collaborators.

### 9.2. DTO Mapping and Presentation

A presenter may read many fields to build a response or view model. That is transformation/presentation responsibility, not necessarily owned by the source entity.

### 9.3. Cross-Aggregate Policy

A rule spanning multiple aggregates may belong in a domain service/policy rather than a single entity. Forcing it onto one aggregate can introduce unwanted dependencies or distort ownership.

### 9.4. Simple Query Behavior

A method reading a couple of properties for display may not be important enough to move. The abstraction cost can outweigh the benefit.

### 9.5. Destination Lacks Required Data

If moving the method forces `Customer` to take many parameters from `Order`, `Campaign`, and `Shipping`, you likely picked the wrong owner. Consider a policy object or keep orchestration.

## 10. Risks and Trade-Offs

| Risk | Why It Happens | Mitigation |
| --- | --- | --- |
| `Customer` becomes a God Object | Moving every customer-related rule onto the entity | Move only behavior tied to the entity's invariants/ownership |
| Policy depends on multiple aggregates | Moving into one entity introduces new coupling | Use a domain policy/service with a clear contract |
| Public API breaks | Deleting the old method immediately | Wrappers/deprecation and consumer inventory |
| Behavior changes silently | Tweaking formulas while moving | Separate bug fixes from refactors; test expectations |
| Time-dependent results | Calling the clock directly | Inject a clock or pass an instant |
| Persistence mapping changes | Serializing entities directly | Keep DTOs/mappers and contract tests |
| Logic gets duplicated | Copying method to destination without deleting the old one | Migrate callers and remove legacy paths carefully |
| Tests lock implementation | Spying on private helpers | Test public behavior and meaningful side effects |

### 10.1. Cohesion Can Rise While Coupling Also Rises

After Move Method, `Customer` may be more cohesive because behavior sits with state. Yet if `Customer` now has to call `CampaignService`, `Repository`, and `PaymentGateway`, the entity has been dragged into infrastructure.

Evaluate both directions: is behavior closer to the data owner, and did the destination acquire inappropriate dependencies?

### 10.2. Encapsulation Does Not Mean Hiding Every Getter

Not every getter is a smell. Getters can be necessary parts of a public contract. The goal is preventing callers from reconstructing a complex rule out of raw fields and scattering invariants.

## 11. Evaluating Before and After Refactoring

| Criterion | Before | What to Observe After |
| --- | --- | --- |
| Data access | Method reads many `Customer` fields | Rule sits near the right owner |
| Reasons to change | Membership changes edit `OrderService` | Policy changes affect the right owner |
| Caller knowledge | Caller knows how rate is computed | Caller requests behavior via contract |
| Tests | Tests depend on `OrderService` internals | Tests cover policies and use cases via behavior |
| Cohesion | Customer rules live outside `Customer` | Destination has a clear responsibility |
| Coupling | `OrderService` knows membership details | Dependencies have appropriate direction and scope |
| Compatibility | Legacy public method | Wrapper/migration if needed |
| Metrics | Field access/complexity at source | Evaluate the whole module; avoid merely shifting metrics |

Not every metric needs to drop. Success means clearer ownership, more easily verifiable behavior, and policy changes affecting fewer unrelated components.

## 12. Move Method Review Checklist

- Which object's data does the method read most heavily?
- Does that data belong to a single invariant or policy?
- Does the destination truly own the behavior?
- Is the method actually orchestration or presentation mapping?
- Does the rule span multiple aggregates and belong in a domain service?
- Would the destination need to accept too many new parameters or dependencies?
- Are public contracts and consumers preserved?
- Are tests independent of expectations and covering boundaries?
- Are clocks, randomness, and side effects controlled?
- Are serialization/ORM mappings affected?
- Was legacy logic duplicated after moving?
- Did cohesion improve without introducing new coupling problems?
- Is there a plan for removing wrappers and reviewing compatibility?

## 13. Scenario Exercises

### Exercise A — Clear Feature Envy

`OrderService` reads `membership`, `memberSince`, `lifetimeSpend`, and `returnCount` to compute a discount.

**Analysis direction:** If this is a `Customer` invariant/policy, moving the method to `Customer` makes sense. If the policy has an independent owner or varies by customer type, choose `MembershipPolicy`.

### Exercise B — Presenter Reading Many Fields

`CustomerPresenter` reads `name`, `address`, `tier`, and `status` to build a response.

**Analysis direction:** This can be legitimate presentation mapping. Do not move the presenter into `Customer` just because it calls many getters.

### Exercise C — Use Case Orchestrating Multiple Aggregates

`PlaceOrder` reads `Customer`, `Inventory`, `Order`, and `Payment` to coordinate a flow.

**Analysis direction:** Keep orchestration in the application service; move intrinsic policies back to their respective owners.

### Exercise D — Method Needs Many Parameters After Moving

After moving the discount method to `Customer`, it needs `Campaign`, `Coupon`, `Region`, and `ShippingQuote`.

**Analysis direction:** The policy probably does not belong solely to `Customer`. Consider a domain service/policy or splitting intrinsic parts from cross-aggregate parts.

### Exercise E — Moving Behavior Makes `Customer` Depend on a Repository

The moved method calls `CustomerRepository` to load transaction history.

**Analysis direction:** Entities should not directly access persistence when the architecture forbids it. Load data in the use case or domain service and pass required inputs.

### Exercise F — Method Moved While Keeping Old Version

The team copies the method into `Customer`, yet `OrderService` retains the old formula.

**Analysis direction:** That introduces new duplication. Migrate callers, keep a wrapper if needed, and delete old logic after verifying consumers.

### Exercise G — Rounding Changed

During Move Method, a developer changes the discount rounding order.

**Analysis direction:** That is a behavior change. Separate it into a bug fix/feature change or confirm the contract explicitly; add boundary tests for rounding.

### Exercise H — `Customer` Accumulates Many Independent Policies

`Customer` starts holding loyalty, credit risk, communication preference, and fraud score methods.

**Analysis direction:** Do not dump every behavior touching `Customer` data into the entity. Examine ownership, lifecycles, and policy boundaries; separate domain services may fit better.

### Exercise I — Many Getters, Simple Rule

A method reads `Customer.name` and `Customer.email` to build a greeting.

**Analysis direction:** Getter count alone does not prove Feature Envy. This may be formatting/presentation responsibility; keep it in the presenter if that is the right owner.

### Exercise J — No Existing Tests

The discount logic has no tests and the business rule lives only in code.

**Analysis direction:** Confirm the rule with the domain owner, write characterization/contract tests, and clarify boundaries before moving.

## Conclusion

Feature Envy signals that a method may be living far from the data and rules it serves. Move Method helps when ownership is clear: the behavior relies mostly on another object's state/invariants and changes with that object's lifecycle.

Do not move methods solely by counting getters. Distinguish entity behavior from application orchestration, DTO mapping, and cross-aggregate policies. Protect contracts with tests, migrate callers in small steps, keep compatibility where needed, and evaluate both cohesion and coupling after the change.

**Placing behavior in the right spot clarifies who owns rules and data, so a change in one policy ripples through fewer unrelated components.**
