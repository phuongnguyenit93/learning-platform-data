# Connecting Symptoms to SOLID Principles Around Concrete Problems

## Lesson Objective

In the **Design Foundations** chapter, the five **SOLID** principles help explain why a design is hard to understand, hard to change, or error-prone when modified. Yet SOLID is not a rulebook for automatic labeling: seeing **Long Method** does not automatically mean an SRP violation, seeing `if` does not mean an OCP violation, and seeing `new` does not mean a DIP violation. **Code smells are investigation signals; SOLID provides lenses for asking questions about responsibility, contracts, and dependencies.**

This lesson belongs to the topic of identifying **Long Method**, **Large Class**, **Duplicate Code**, **Feature Envy**, and **Shotgun Surgery** to uncover maintainability risks. The focus is **connecting symptoms to SOLID principles around a concrete change problem**, verifying with context, tests, and metrics before selecting a refactoring.

After completing this lesson, you can:

- Explain SRP, OCP, LSP, ISP, and DIP by **the design problem each principle addresses**, not merely by their acronyms.
- Connect a code smell to **one or more design hypotheses**, and recognize when a symptom implies no SOLID violation.
- Diagnose responsibility boundaries, extensibility, substitutability, interface contracts, and dependency direction through concrete examples.
- Select conditional refactorings and establish verification checks to preserve behavior.
- Avoid "applying SOLID at all costs," which leads to unnecessary intermediate classes, interfaces, and hierarchies.

## 1. Start with the Painful Change, Then Choose Principles

Suppose a team must update discount rules in three places: the checkout API, an invoicing job, and a report-export batch. Similar blocks of code may suggest **Duplicate Code** or **Shotgun Surgery**. Even so, that is not yet enough data to conclude you need OCP, SRP, or a shared `DiscountService`.

Ask in order:

1. **What is the concrete change?** Example: GOLD customers get an extra 5% discount on new orders starting on an effective date.
2. **Which parts are forced to change together?** Pricing formula, eligibility checks, effective timing, or invoice formatting?
3. **Why must multiple places change?** Genuinely duplicated business logic, or systems intentionally using different policy versions?
4. **What behavior must be preserved?** Finalized amounts on old invoices, API error codes, rounding results, and event compatibility.
5. **Who owns the decision?** Discount policy, order entity, payment adapter, or orchestrating service?
6. **What evidence supports this?** Call sites, tests, change history, incidents, business docs, and traces.

The reasoning flow should follow this direction:

```mermaid
flowchart LR
    A["Code smell symptom"] --> B["Pain during a real change"]
    B --> C["Hypothesis on responsibility or contract"]
    C --> D["Relevant SOLID principle"]
    D --> E["Small, conditional refactoring"]
    E --> F["Test and re-observe"]
```

**There is no one-to-one mapping between code smells and SOLID.** One symptom can stem from multiple causes; conversely, a design violating a contract can sit inside a very short function with no obvious smell.

## 2. The Five SOLID Principles from a Diagnostic Perspective

| Principle | Core Question | Evidence to Look For | Do Not Infer |
| --- | --- | --- | --- |
| **S — Single Responsibility Principle (SRP)** | What **independent reasons to change** does the component have, coming from distinct needs/stakeholders? | Rule groups changing separately, invariant ownership, co-changing file history | "A class may have only one method" |
| **O — Open/Closed Principle (OCP)** | Can expected variants be added with minimal edits to the stable core? | Repeated variant branches, frequency of new policies, policy contracts | "Every `if/else` is wrong" |
| **L — Liskov Substitution Principle (LSP)** | Do subtypes/implementations uphold the contract clients expect when substituted? | Preconditions, postconditions, invariants, exceptions, side effects, contract tests | "Same interface guarantees substitutability" |
| **I — Interface Segregation Principle (ISP)** | Are clients forced to depend on methods they do not need? | Bloated interfaces, mocking unused methods, implementations throwing `UnsupportedOperation` | "Every method must be its own interface" |
| **D — Dependency Inversion Principle (DIP)** | Does high-level policy depend directly on volatile details, or do both depend on a stable contract? | Infrastructure imports inside business rules, leaked vendor details, hard-to-isolate tests | "Any class using `new` violates DIP" |

SOLID aims to **simplify change within a context**, not prove that more layers always make a better architecture.

### 2.1. SRP: "One Reason to Change" Must Carry Business Meaning

An `OrderService` that orchestrates loading orders, validating, persisting to DB, and emitting events is not automatically violating SRP: *orchestrating order confirmation* may be that service's exact responsibility. A sign worth investigating appears when one class **also owns independently changing decisions**, such as pricing policy controlled by the Pricing team and email templates changed by Marketing.

Questions to verify SRP:

- Do two rules routinely change for **two unrelated requirements**, forcing edits to the same file?
- Which group of methods needs the same data and protects the same invariant?
- When pricing policy changes, must payment or notification code be reopened despite unchanged behavior?
- Will splitting the class **reduce mixed responsibilities**, or merely relocate code and add back-and-forth calls?

A large class that genuinely protects a tightly coupled set of invariants can still be a valid boundary. SRP is about **cohesion of reasons to change**, not imposing line or method limits.

### 2.2. OCP: Choosing the Right Axis of Variation

OCP helps when a system must add many variants under a **stable contract**, such as adding regional shipping fee strategies. A `ShippingPolicy` can then allow adding policies without continually modifying checkout orchestration.

However, if the product only has two simple cases, rules rarely change, and there is no clear extension need, a readable `if/else` can beat a maze of factories, registries, interfaces, and subclasses.

**OCP does not mean never modifying existing code.** Changing business contracts or fixing bugs still requires editing existing code. The right question is: *which axis of variation has changed or will change frequently enough to warrant a controlled extension point?*

### 2.3. LSP: Behavioral Contracts Determine Substitutability

A subclass implementing every method does not automatically obey LSP. Clients rely on deeper guarantees than types: which inputs are valid, what range outputs fall in, which exceptions may occur, and whether calls mutate unexpected state.

For example, every `DiscountPolicy` commits that discount output is non-negative, never exceeds the subtotal, and accepts an order with subtotal `0`. An implementation returning a negative number or throwing on subtotal `0`, when the contract allows it, prevents clients from safely substituting implementations.

LSP applies most strongly where **inheritance, polymorphism, adapters, or multiple implementations of one contract** already exist; do not invoke LSP merely upon seeing a long function.

### 2.4. ISP: Interfaces Must Serve Real Client Needs

If an invoice export job only needs `exportInvoices()`, yet must depend on an interface containing `chargeCard()`, `sendEmail()`, and `cancelOrder()`, check for unnecessary dependency risk. A smaller client-tailored interface keeps the job unaware of unrelated capabilities.

Yet a simple API serving a single client does not necessarily need to be split into many interfaces. ISP solves **unnecessary coupling**, rather than using method count as the sole metric.

### 2.5. DIP: Contracts Must Belong to Policy Needs

A business service calling a payment provider's SDK directly lets vendor changes leak into business decisions. When vendor replacement, payment failure simulation, or retry policy changes are needed, a domain-defined port such as `PaymentPort` with clear contracts can be a suitable boundary.

Yet merely wrapping an SDK in an interface named `IPaymentGateway` does not achieve DIP if methods still expose vendor-specific types and errors. **Good abstractions express what the business needs**, such as monetary amount, idempotency key, and transaction outcome.

## 3. Connecting the Five Code Smells to SOLID Around Concrete Problems

The table below lists **hypotheses to test**, not mandatory recipes:

| Symptom | Possible Problem | SOLID Lens to Try | Evidence Before Editing | Conditional Refactoring |
| --- | --- | --- | --- | --- |
| **Long Method** | Mixing pricing, payment calls, and email in one function; hard-to-trace error paths | **SRP** if parts have independent reasons to change; **DIP** if high-level logic clings to concrete SDKs | Data flow, side effects, operation order, transactions, error-path tests | `Extract Function` for pure math; separate policy and adapters along verified boundaries |
| **Large Class** | One class owns pricing rules, invoicing, and notification formatting | **SRP** by responsibility groups; **ISP** if clients must know many unrelated methods | Who calls each method group, shared state, change history, invariants | `Extract Class` and client-focused interfaces when coupling is reduced |
| **Duplicate Code** | Discount formula repeated in API and job | Does not directly prove a SOLID violation; test **SRP**/**OCP** if one rule is scattered and variants grow | Do both truly share policy, effective dates, rounding, exceptions? | Extract shared logic if contracts match; keep separate if semantics differ |
| **Feature Envy** | Method reads many fields of another object to decide on its behalf | **SRP** on who owns the rule; **DIP** if touching unnecessary infra details | Who owns data, invariants, I/O boundaries, object lifecycle | `Move Method` or domain operation; keep I/O orchestration in appropriate service |
| **Shotgun Surgery** | One rule change forces editing many places | **SRP** if decision is scattered; **OCP** if lacking a stable extension point; **DIP** if vendor details leak everywhere | Change coupling, update paths, callers/consumers, policy versioning | Centralize business decision, introduce policy or port with contracts, migrate callers incrementally |

**LSP** typically surfaces when existing subclasses or implementations **break a shared contract**, such as a discount policy throwing unexpectedly or mutating the order. It is also a vital check **after** introducing an abstraction for Duplicate Code or OCP.

Any smell can exist without causing significant maintenance pain. The goal is finding **an actual disadvantage**, then using the principles that explain it.

## 4. End-to-End Example: Changing Pricing Policy in Checkout

### 4.1. Observing Current Code

Suppose an e-commerce system has this simplified TypeScript code:

```ts
type Order = {
  id: string;
  status: "PENDING" | "PAID";
  subtotalVnd: number;
  customer: { id: string; tier: "REGULAR" | "GOLD" };
};

class CheckoutService {
  constructor(
    private readonly orders: OrderRepository,
    private readonly paymentSdk: VendorPaymentSdk,
    private readonly emailSdk: VendorEmailSdk
  ) {}

  async checkout(orderId: string) {
    const order = await this.orders.get(orderId);
    if (!order || order.status !== "PENDING") {
      throw new Error("ORDER_NOT_PAYABLE");
    }

    const discountVnd =
      order.customer.tier === "GOLD"
        ? Math.round(order.subtotalVnd * 0.05)
        : 0;
    const payableVnd = order.subtotalVnd - discountVnd;

    await this.paymentSdk.createCharge(order.customer.id, payableVnd);
    await this.orders.markPaid(orderId, payableVnd);
    await this.emailSdk.sendReceipt(order.customer.id, orderId);

    return { orderId, payableVnd };
  }
}
```

This illustrative code **does not fully model safe payment processing**: idempotency, transactions, and recovery when the gateway times out or DB update / email sending fails are omitted. Those are questions to verify, not claims about a real production system.

Suppose two more observations come from the codebase:

- An invoice-regeneration job contains a similar 5% discount formula.
- Whenever discounts change, the team routinely edits both `CheckoutService` and that job.

We can note **Duplicate Code** and suspect **Shotgun Surgery**. `CheckoutService` also holds pricing calculation and two SDK details, suggesting **SRP** and **DIP** are worth checking. Still, we must distinguish pricing **new orders** from **regenerating historical invoice data** before merging logic.

### 4.2. Analyzing Around the Concrete Change Problem

The requirement arrives: "GOLD customers get 7% off instead of 5% starting on the new policy's effective date."

| Question to Answer | Related Principle | Impact on Solution |
| --- | --- | --- |
| Should pricing for new orders share logic with viewing past invoices? | SRP/OCP and business contract | May need **policy versioning**; do not blindly recalculate old invoices |
| Should changing discount rates require editing payment and email code? | SRP | Consider separating **pricing decision** from **checkout orchestration** |
| Does the system frequently add rules by segment/region? | OCP | Create a policy extension point only if the variation axis is real |
| Is payment SDK called in many places and hard to test retries? | DIP | Consider a port with clear idempotency and error contracts |
| If adding another policy, do all policies return valid amounts at subtotal = 0? | LSP | Define output invariants and shared contract tests |
| Must a job needing only pricing depend on the entire checkout API? | ISP | Split interfaces by client need if unnecessary coupling exists |

Decisions will rest on **verified answers**. Do not immediately create five new classes just because SOLID has five letters.

## 5. Reasonable Refactoring Step: Separating Pricing Decisions Once Contracts Are Clear

If the rule for new orders is confirmed as: "Orders with non-negative `subtotalVnd`, integer VND; GOLD gets 7% off under agreed rounding; payable total is non-negative," we can express it as a pure function.

```ts
type CustomerTier = "REGULAR" | "GOLD";

type PriceInput = {
  subtotalVnd: number;
  customerTier: CustomerTier;
};

function calculatePayableVnd(input: PriceInput): number {
  const { subtotalVnd, customerTier } = input;
  if (!Number.isSafeInteger(subtotalVnd) || subtotalVnd < 0) {
    throw new Error("INVALID_SUBTOTAL");
  }

  const rate = customerTier === "GOLD" ? 0.07 : 0;
  const discountVnd = Math.min(
    subtotalVnd,
    Math.round(subtotalVnd * rate)
  );

  return subtotalVnd - discountVnd;
}
```

The code assumes **integer VND currency**, safe JavaScript integers, and business-approved `Math.round` rounding. If taxes, shipping fees, promo codes, or fractional currencies apply, extend the contract to match real rules; do not treat this example as a default production algorithm.

**SRP benefit:** editing the pricing formula has one dedicated location, convenient for unit testing. No interface is needed for a function with one currently stable rule.

Essential tests for this example:

| Input | Expected Output |
| --- | --- |
| `subtotalVnd = 100000`, REGULAR | `100000` |
| `subtotalVnd = 100000`, GOLD | `93000` |
| `subtotalVnd = 0`, GOLD | `0` |
| `subtotalVnd = -1` | Error `INVALID_SUBTOTAL` |
| `subtotalVnd` not a safe integer | Error `INVALID_SUBTOTAL` |

If the historical invoice job must reproduce the 5% rate for old transaction dates, **do not replace it with the new-order 7% function**. Persist locked amounts or look up the applied policy version depending on data contracts. This illustrates why **Duplicate Code does not automatically mean deleting every repeated snippet**.

## 6. When OCP Truly Helps: Confirmed Variants

Suppose the product **frequently adds or swaps discount policies**, each campaign has its own conditions, and all policies share a clear contract. Instead of growing scattered `if` branches, consider an extension point:

```ts
type PricingContext = {
  subtotalVnd: number;
  tier: "REGULAR" | "GOLD";
};

interface DiscountPolicy {
  // Contract: returns integer VND in [0, subtotalVnd];
  // does not mutate context and performs no I/O.
  discountVnd(context: Readonly<PricingContext>): number;
}

class NoDiscount implements DiscountPolicy {
  discountVnd(): number {
    return 0;
  }
}

class GoldDiscount implements DiscountPolicy {
  discountVnd(context: Readonly<PricingContext>): number {
    return context.tier === "GOLD"
      ? Math.min(context.subtotalVnd, Math.round(context.subtotalVnd * 0.07))
      : 0;
  }
}

function calculatePayableWithPolicy(
  context: Readonly<PricingContext>,
  policy: DiscountPolicy
): number {
  if (!Number.isSafeInteger(context.subtotalVnd)
      || context.subtotalVnd < 0) {
    throw new Error("INVALID_SUBTOTAL");
  }

  const discount = policy.discountVnd(context);
  if (!Number.isSafeInteger(discount)
      || discount < 0
      || discount > context.subtotalVnd) {
    throw new Error("INVALID_DISCOUNT");
  }

  return context.subtotalVnd - discount;
}
```

This is **a conditional design choice**, not inherently better than the simple function earlier. The code uses `Readonly` to state non-mutation intent; in TypeScript, `Readonly` enforces checks only at compile time and does not freeze objects at runtime. For nested data, consider deep immutability if the contract requires it.

The core of **OCP** is keeping the policy-application algorithm stable when adding valid variants. However, rules for **selecting the policy** by effective date, segment, and business purpose still require design and tests. Abstracting the formula alone does not solve policy versioning or historical data.

### OCP Goes Hand in Hand with LSP: Variants Must Be Substitutable

Consider an unsuitable implementation:

```ts
class BrokenDiscount implements DiscountPolicy {
  discountVnd(context: Readonly<PricingContext>): number {
    if (context.subtotalVnd === 0) {
      throw new Error("ZERO_NOT_SUPPORTED");
    }
    return -500;
  }
}
```

The implementation matches the signature, yet breaks the contract if policies must accept every valid subtotal and return a discount between `0` and `subtotalVnd`. The application function above catches negative returns, yet cannot prevent unexpected exceptions. **LSP requires behavioral substitutability**, not merely successful compilation.

For every `DiscountPolicy` implementation, maintain a shared contract test suite:

- Accepts valid inputs including subtotal `0` and positive amounts.
- Returns a safe integer from `0` to `subtotalVnd`.
- Does not mutate input objects.
- Performs no I/O if purity is specified in the contract.
- Honors published error rules; never adds stricter preconditions arbitrarily.

Contract tests do not replace algorithm-specific unit tests, yet catch variants failing **shared commitments**.

## 7. DIP and ISP in the Same Problem: Separating Dependencies by Need

In the initial code, `CheckoutService` directly called `VendorPaymentSdk` and `VendorEmailSdk`. If real needs include swapping providers, testing payment failures, and shielding business logic from vendor details, consider DIP via application-defined ports:

```ts
interface PaymentPort {
  charge(command: {
    orderId: string;
    customerId: string;
    amountVnd: number;
    idempotencyKey: string;
  }): Promise<{ transactionId: string }>;
}

interface ReceiptPort {
  sendReceipt(command: {
    orderId: string;
    customerId: string;
  }): Promise<void>;
}

interface OrderStore {
  get(orderId: string): Promise<Order | null>;
  markPaid(
    orderId: string,
    amountVnd: number,
    transactionId: string
  ): Promise<void>;
}
```

These interfaces express **application needs**, independent of vendor request types. Infrastructure adapters translate to concrete SDKs and normalize errors per confirmed contracts.

This also offers an **ISP** perspective: a read-only order job does not need an interface combining reads, writes, payments, and emails. If real clients use only subsets, split smaller ports by need:

```ts
interface OrderReader {
  get(orderId: string): Promise<Order | null>;
}

interface PaidOrderWriter {
  markPaid(
    orderId: string,
    amountVnd: number,
    transactionId: string
  ): Promise<void>;
}
```

However, if `OrderStore` is simple and current clients use both methods, splitting immediately may bring little benefit. ISP decisions should reflect **actual affected clients**.

### Boundaries That Must Not Be Changed Arbitrarily

Introducing `PaymentPort` **does not automatically prevent double-charging**. A sequence "charge → markPaid → sendReceipt" must still address:

- Two concurrent checkout requests processing the same order.
- Payment gateway charged the card yet the call timed out, followed by a retry.
- DB update fails after payment succeeds.
- Email fails after order status is finalized.
- Events or follow-up tasks delivered twice or out of order.

Choices like durable idempotency keys, concurrency control, transactions, outbox, retries, and reconciliation must be verified **against the system's operational design**. They are behavioral constraints to preserve during refactoring, not problems automatically solved by SOLID.

## 8. Feature Envy and SRP: Deciding Who Owns the Rule

Suppose you encounter:

```ts
function canApplyLoyaltyBenefit(customer: Customer): boolean {
  return customer.membership.active
    && customer.membership.points >= 100
    && customer.membership.expiredAt >= Date.now();
}
```

Repeated accesses to `customer.membership` suggest **Feature Envy**. Eligibility might belong near `Membership`, which owns points and expiration state. Yet ask:

- Does this rule belong to **Membership** or an independent marketing campaign?
- Does it need current time, campaign config, or external service data?
- If moved, does the object have enough data to protect invariants?
- Do callers apply different policies at different times?

When the rule depends only on membership state and explicitly passed time, a domain operation can make sense:

```ts
class Membership {
  constructor(
    public readonly active: boolean,
    public readonly points: number,
    public readonly expiredAtEpochMs: number
  ) {}

  eligibleAt(nowEpochMs: number): boolean {
    return this.active
      && this.points >= 100
      && nowEpochMs <= this.expiredAtEpochMs;
  }
}
```

Passing `nowEpochMs` decouples tests from the system clock, yet this fits **only if** the rule truly belongs to membership. If the rule varies per marketing campaign, a separate `LoyaltyBenefitPolicy` may be the rightful owner. **Never apply `Move Method` solely by counting dots.**

## 9. Distinguishing SOLID Application from Overengineering

An overly layered design can make tracing a change harder. Watch for these warning signs:

| Sign | Why It May Not Help | How to Evaluate |
| --- | --- | --- |
| One interface per class, even with a single simple implementation | Increases files and navigation hops without reducing real coupling | Use interfaces where boundaries need stability or clients need isolation |
| Extracting tiny methods just to eliminate Long Method | Can break reading flow, obscuring invariants and side-effect ordering | Split by business meaning and data cohesion |
| Creating Strategy/Factory for a rarely changing `if` | Comprehension and extension cost exceeds conditional cost | Open variation points only when justified by real demand |
| Merging two similar blocks for "DRY" | Semantics, timing, or policies may differ | Verify shared contracts before extracting |
| Moving all logic into domain entities to cure Feature Envy | Entities can get pulled into I/O, infra, and awkward lifecycles | Separate pure rules from orchestration |
| Subclassing to add one variant | Easily breaks LSP if subclasses weaken/tighten contracts | Identify shared invariants and use composition where appropriate |

**Abstraction cost is itself a maintenance cost.** A structure fitting a team updating policies weekly can be unnecessary complexity in a small service with stable rules.

## 10. What Evidence Proves Improvement?

Do not judge refactoring solely by reduced line or class counts. Pick evidence tied to **the original change problem**.

| Goal | Appropriate Before/After Evidence |
| --- | --- |
| Reduce mixed responsibilities (SRP) | Changing a pricing rule no longer edits payment and notification logic; clearer data boundaries |
| Support variants smoothly (OCP) | Valid policies added via defined extension point without editing stable orchestration; contract tests pass |
| Safe substitutability (LSP) | All implementations pass shared contract tests, honoring postconditions, exceptions, and invariants |
| Reduce unnecessary dependencies (ISP) | Clients depend only on needed methods, mocking fewer unrelated components |
| Limit infrastructure leakage (DIP) | Swapping adapter/SDK leaves business policy unaware of vendor types; integration errors isolated in tests |

Metrics supporting investigation and prioritization:

- **Change coupling:** do the same files keep changing together for one policy?
- **Cyclomatic/cognitive complexity:** did complex branches decrease where real risk existed?
- **Fan-in and fan-out:** does changing an abstraction widen the blast radius across dependents?
- **Regression frequency and change history:** are hotspots genuinely easier to test now?
- **Critical scenario coverage:** are there tests for success, domain errors, retries, race conditions, and affected consumers?

One improved metric **does not prove** better architecture. If class method count drops while every policy edit requires navigating ten wrappers, maintenance goals may still be unmet.

### Priority Test Suite

For the checkout example, consider at least:

1. **Pricing unit tests:** REGULAR/GOLD tiers, subtotal `0`, rounding, invalid inputs.
2. **Policy contract tests:** all implementations honor input, output, and side-effect invariants.
3. **Gateway and storage integration tests:** charges, idempotency, timeouts, DB update failures.
4. **API/event contract tests:** error codes, responses, event schemas, and affected consumers.
5. **Historical data tests:** invoices finalized before a policy change retain their business obligations.

Do not assume an existing system has all these tests. Pick verification depth matching impact scope and note any remaining evidence gaps.

## 11. Decision Workflow from Code Smell to SOLID

```mermaid
flowchart TD
    A["Identify symptom"] --> B["State concrete painful change"]
    B --> C["Gather callers, state, contracts, and history"]
    C --> D["Form relevant SOLID hypothesis"]
    D --> E{"Does evidence support hypothesis?"}
    E -- "Not yet" --> F["Verify further or keep design"]
    E -- "Yes" --> G["Choose boundary and minimal refactoring"]
    G --> H["Protect behavior with appropriate tests"]
    H --> I["Refactor in small steps"]
    I --> J["Re-measure real changes and impact zone"]
```

Practice with these steps:

1. **Describe the smell by observation:** "Changing the GOLD rule requires updating `CheckoutService` and `InvoiceJob`." Avoid saying "violates SRP" without citing evidence.
2. **Write one sentence on the pain:** where do edits miss spots, where is testing hard, or what bugs occur?
3. **State a SOLID hypothesis:** pricing responsibility is scattered (SRP), variant axis is growing (OCP), clients have excess dependencies (ISP), or vendor details leak into domain (DIP).
4. **Verify contracts:** historical prices, rounding, errors, state, callers, and consumers; check LSP if subtypes exist.
5. **Define success criteria:** identical before/after behavior for pure refactorings, or intentional change for new requirements; specify proving tests.
6. **Pick the smallest technique solving the pain:** `Extract Function`, `Extract Class`, `Move Method`, policy, composition, port/interface, or even keeping the current structure.
7. **Run checks and review:** inspect both benefits and abstraction costs; roll back or adjust if dependencies and complexity grow pointlessly.

Document the decision in the PR using a brief template:

```text
Observed smell: ...
Affected change request: ...
Contracts/behavior to preserve: ...
SOLID hypothesis: ... because ...
Evidence: call sites, tests, change history, rules ...
Chosen refactoring: ... (boundary rationale)
Rejected options: ... (practical reasons)
Tests/metrics: ...
Unknowns / unverified scope: ...
```

## 12. Scenario Exercise: Pick the Right Principles, Avoid Mechanical Labeling

A course management application has an `EnrollmentManager` class spanning hundreds of lines. It checks enrollment eligibility, calculates promotional tuition, calls a payment gateway, sends emails, and persists records. Similar promo calculations are duplicated in a report-export job. Supporting a new student tier requires editing three files. A teammate suggests creating `IEnrollmentManager` with every method and moving all logic into a superclass because "that follows SOLID."

Answer:

1. **Which code smells have preliminary evidence?** For each symptom, cite one observation and what remains uncertain.
2. **SRP:** which groups have independent reasons to change? How might enrollment, pricing, payment, and notification hold separate responsibilities?
3. **OCP:** which tuition variants have confirmed growth demand? Is a policy object needed or is a conditional branch enough?
4. **LSP:** if multiple tuition policies exist, what is the shared contract for non-negative price, currency unit, errors, and effective timing?
5. **ISP/DIP:** does an interface with all methods let clients depend only on what they need? How would you confine payment SDK details to an adapter?
6. **Verification:** pick tests proving prices, charges, and emails do not change improperly while moving code.

### Solution Hints

- **Large Class** and **Shotgun Surgery** are observable symptoms; **Duplicate Code** requires checking shared semantics before merging.
- Apply **SRP** when evidence shows pricing, enrollment, and notification rules change independently. An orchestrator can still legitimately own the enrollment workflow.
- Consider **OCP** if tuition variants genuinely grow; do not build a factory for a single student-tier conditional.
- If multiple policies exist, use **LSP** to protect shared contracts on money, state, and exceptions.
- A huge interface does not satisfy **ISP**; it can force the report job to know payment methods. **DIP** points toward business ports separated from vendor SDKs.
- Check **current calculation vs. historical invoices**, because identical formulas do not guarantee the same effective-date policies.
- Choose refactorings around verified pain; avoid superclasses holding every kind of side effect.

## 13. Key Takeaways

When encountering a code smell, ask: **"Which change is painful, why is it painful, which SOLID principle explains the cause, what evidence confirms it, and which refactoring addresses the exact scope?"**

- **SRP** examines boundaries of reasons to change.
- **OCP** examines extension points for real variants.
- **LSP** examines behavioral substitutability under contracts.
- **ISP** examines whether clients over-depend on interfaces.
- **DIP** examines whether high-level policy is governed by infrastructure details.

The ultimate goal is **preserving correct behavior, reducing risk, and making the next change easier to understand**. SOLID is a tool for reasoning and selection, not an automatic label or an excuse for mechanical refactoring.
