# Reading Code from Actual Usage Flows and Change Requests

A long code block, a class with many methods, or two similar blocks of code is **not enough** to conclude that a system has a design problem. In practice, the harm of a code smell usually becomes evident when users execute a business flow, when the system encounters an exception, or when the development team must fulfill a change request. Therefore, a useful diagnostic approach is to **start from the behavior that needs to be protected and the change that needs to be made**, trace the code producing that behavior, and then verify the hypothesis with tests, change history, and operational data.

This lesson belongs to the **Diagnostic Mindset** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The focus is on reading code in context to recognize signs of **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**, identifying risks around responsibilities and maintainability, and then choosing purposeful refactoring instead of modifying code based on surface appearance.

## 1. Objectives and Starting Principles

After this lesson, you will be able to:

- Start from a user action or a change request to identify the execution paths that are actually involved.
- Distinguish the happy path from error branches, side effects, and communication boundaries between components.
- Record evidence for a code smell hypothesis: code location, observed behavior, reason it is hard to change, confidence level, and verification method.
- Distinguish syntactic duplication from **business rules that genuinely must change together**.
- Design behavior-preserving tests, use metrics as supporting data, and choose the smallest refactoring scope that solves the problem.

Overarching principle:

> **Do not ask first “which snippet looks ugly?”; ask “which flow is the user going through, what does this change touch, and what could be affected?”.**

This approach does not deny the value of static code reading. It helps place static code reading findings into a verifiable business story.

## 2. Two Starting Points for Reading the Same System

### 2.1. Starting from a Usage Flow

A **usage flow** starts with a specific actor and goal, such as “a customer views the shipping fee before placing an order” or “a support agent reviews the fee of a paid order.”

For each flow, before opening any class or method, determine:

| Question | Information to look for | Why it matters |
| --- | --- | --- |
| Who triggers it? | User, scheduled job, webhook, queue | The same business operation may have multiple entry points |
| Where is the entry point? | API route, command handler, consumer, UI action | So no execution path is missed |
| What is the visible outcome? | Displayed price, created order, notification | This is the behavior that must be protected |
| Which data determines the outcome? | Customer tier, delivery type, subtotal, timestamp | These are the inputs to the business branches |
| What side effects exist? | Persisting data, charging money, publishing events, sending emails | Discrepancies may not show up in the return value |
| What happens on error or retry? | Timeout, payment failure, duplicate event delivery | These are the paths most easily forgotten |
| Does the data belong to the past? | Old orders, finalized quotes, policy versions | Today's rule may not apply to historical data |

Do not just draw “screen A calls service B.” Trace all the way to where the business decision is made and where the user-facing consequences occur.

### 2.2. Starting from a Change Request

An **actual change request** provides another analysis axis: which conditions change, which flows must change together, and which flows must stay unchanged. Express the request in terms of **condition – outcome – exception – scope of applicability**.

Hypothetical example in an e-commerce system:

> Starting from the new release, Gold-tier customers receive free **standard** shipping when the post-discount item subtotal reaches **500,000 VND** or more. **Express** delivery orders still pay the full fee. The fee on the preview screen must match the fee finalized when placing the order. Orders paid before the release must not be recalculated under the new policy.

This request contains much more information than “update the fee calculation function”:

- Condition: Gold tier, post-discount subtotal, threshold from 500,000 VND.
- Outcome: standard fee equals 0 when eligible.
- Exception: express delivery is not waived.
- Consistency: preview and order placement share the same business semantics.
- Time scope: historical orders keep their finalized price.

If it is unclear whether “item subtotal” is before or after discounts, or whether express orders get a partial discount, that is a **requirement gap**, not a reason to guess and refactor.

## 3. Tracing the Execution Path from Outside In

Suppose the system has three entry points:

- `POST /checkout/preview`: price quote before confirmation.
- `POST /orders`: creates and charges a new order.
- `POST /support/orders/{id}/reprice`: a support agent inspects or recalculates price in a separate workflow.

The flow map below is only a **hypothetical diagram for practicing code reading**; it does not assert the structure of any specific repository:

~~~mermaid
flowchart TD
    A["Customer previews order"] --> B["PreviewController"]
    B --> C["QuoteService"]
    C --> D["Calculate shipping fee for quote"]
    E["Customer confirms purchase"] --> F["OrderController"]
    F --> G["CheckoutService"]
    G --> H["Calculate shipping fee for new order"]
    H --> I["PaymentGateway"]
    I --> J["Save order / publish event"]
    K["Support agent"] --> L["SupportController"]
    L --> M["OrderAdjustmentService"]
    M --> N["Read policy and finalized price"]
~~~

When reading the code, proceed in order:

1. **Find the entry point by behavior**: which route, event, command, or UI action actually invokes which code. File names are only hints; verify via callers and routing configuration.
2. **Trace calls to the business decision**: where thresholds are compared, customer tier is read, fee rate is selected, and total is computed. Record conditional branches along with their input data.
3. **Trace results outward**: from the computed fee to the response, charged amount, order record, and events. Check whether any step recalculates or overwrites the result.
4. **Read error and retry paths as well**: when payment is declined, when saving the order fails, when the request is resent. Behavior to preserve may live outside the happy path.
5. **Check “look-alike” flows**: quoting, order confirmation, order modification, refunds. Do not assume every place using the phrase “shipping fee” shares the same policy.
6. **Verify by executing**: integration tests, logs with request IDs, traces, or breakpoints in an appropriate environment. A diagram inferred from static reading remains only a hypothesis until cross-checked against actual execution.

The output should be a **map of responsibilities and data**: where requests enter, where decisions are made, where side effects occur, who owns the rule, and who consumes the result.

### Minimal Execution Path Record

| Flow | Related execution path | Governing data | Behavior to preserve |
| --- | --- | --- | --- |
| Preview | Controller → QuoteService → fee calculation | Tier, post-discount total, delivery type | Displayed amount is accurate |
| Place order | Controller → CheckoutService → fee calculation → payment/save order | Same inputs and order snapshot | Confirmed fee matches charged fee |
| Inspect old order | SupportController → order storage/historical policy | Finalized fee, order timestamp | Do not automatically apply new policy to old orders |

This table prevents a common mistake: seeing three flows all handling “shipping fee” and immediately merging everything into one new function. The old-order inspection flow has **different temporal semantics** from the two new-order flows.

## 4. Reading a Code Snippet Through a Change Request

Suppose both the preview and new-order creation flows currently have similar logic below. To focus on business decisions, controller details, return types, and database access are omitted.

~~~typescript
// In QuoteService
const previewShippingFee =
  customer.tier === "GOLD" && subtotalAfterDiscountVnd >= 500_000
    ? 0
    : deliveryType === "EXPRESS" ? 45_000 : 25_000;

// In CheckoutService, the same rule is written again
const orderShippingFee =
  customer.tier === "GOLD" && subtotalAfterDiscountVnd >= 500_000
    ? 0
    : deliveryType === "EXPRESS" ? 45_000 : 25_000;
~~~

Under the example's old policy, eligible Gold customers received free shipping regardless of delivery type. The new policy requires **express delivery to still be charged**. Two issues are observed that need verification:

- There is **Duplicate Code** for the fee rule between quoting and order placement. The two expressions are nearly identical and must change together when the rule for new orders changes.
- There is a risk of **Shotgun Surgery**: a small business change requires editing multiple places, making it easy to miss one flow and cause customers to see one price but be charged another.

This is a **well-founded hypothesis** because there is already a change request touching both flows. However, there is not yet enough evidence to conclude that a complex pricing-rule architecture is needed, nor enough to pull the historical-order flow into the same method.

Try articulating the **impact** instead of merely counting copies:

| Hypothesis | Visible evidence | Further verification needed |
| --- | --- | --- |
| Rule is duplicated | Two places both check Gold tier and the 500,000 VND threshold | Do both places truly share the “new order creation” semantics? |
| Changes are scattered | New ticket forces updates to both quoting and checkout | Are there any other entry points that create quotes/new orders? |
| Risk of inconsistency | If only one place is edited, preview and payment diverge | Is there a test comparing both results? |
| Historical order code may intentionally differ | There is a support flow using the finalized price | Is the old policy stored or versioned? |

Searching for strings like `GOLD`, `500_000`, or `shippingFee` helps narrow the area quickly, but does not replace verifying callers, conditional branches, and data semantics.

## 5. Distinguishing Five Code Smells Using Flow-Linked Evidence

A code smell is a **signal to investigate**. Not every example needs fixing, and a single piece of code can exhibit multiple signs at once.

| Sign | Question when tracing flows and tickets | Stronger evidence than code shape | Treatment worth considering |
| --- | --- | --- | --- |
| **Long Method** | How many independent decisions does this method make in a single execution path? | Editing the fee rule forces reading through auth, payment, mailing, and error handling; hard to test the fee branch in isolation | `Extract Function` for a clearly named decision; keep orchestration easy to trace |
| **Large Class** | Does the class have multiple **independent reasons** to change? | One class changes when pricing, shipping, notification rules, and payment integration change; multiple teams touch the same class | Split responsibilities along proven business boundaries |
| **Duplicate Code** | Must the similar snippets always change together under the same rule? | A single ticket must update two places in sync and tests assert equivalent outcomes | Consolidate shared policy if semantics genuinely match |
| **Feature Envy** | Which component owns the decision while digging deeply into another component's data? | A service repeatedly queries details of an external object to decide on behalf of where the rule truly belongs | `Move Function` or create a policy object aligned with the domain |
| **Shotgun Surgery** | How many unnecessary locations does a small change spread across? | Editing one policy requires updating multiple services, mappers, handlers, or tests because the rule is scattered | Centralize the decision point; clarify contracts between flows |

### Long Method: Long Due to Process or Mixed Decisions?

A `placeOrder()` method may be long because it orchestrates steps that must be visible in sequence: validating the cart, locking the price, charging payment, persisting, and publishing events. Length alone does not prove a flawed design. A more noteworthy issue is when **the shipping fee rule is mixed into a series of operations** and testing the fee requires standing up the entire payment gateway.

The sign to prioritize is *difficulty understanding and verifying a decision when reading the exact flow*. When extracting, name it after the business concept such as `calculateShippingFeeVnd`; do not extract into `step1`, `step2` just to reduce line count.

### Large Class: Many Methods or Many Reasons to Change?

Suppose `CheckoutService` decides discount policies, calculates shipping fees, calls the payment gateway, sends emails, and handles refunds. Group recent tickets by **reason for change**. If shipping policy frequently forces edits to the class managing payments, that is evidence that responsibilities may be mixed.

Conversely, a class orchestrating multiple steps of **a single** use case, even with many lines, can still have a clear responsibility. Method count, line count, and dependency count are indicators for further investigation, not thresholds that make decisions in place of humans.

### Duplicate Code: Similar Syntax Does Not Guarantee Similar Semantics

Two fee-calculation blocks for **new order quote** and **new order placement** need to unify the current policy. These are good candidates for consolidation.

However, a fee-calculation block in a **paid-order reconciliation** process may need to reproduce the policy at the time the order was placed. If all three are merged and always use the new policy, “removing duplication” can corrupt historical data. Before merging, answer: do these blocks share the same input conditions, rules, effective time, and business goal?

### Feature Envy: Who Should Own Decision-Making?

For example, a service repeatedly reads `customer.tier`, `order.deliveryType`, `order.subtotalAfterDiscountVnd`, and several other flags, then interprets the policy itself. This **suggests** there is a decision that should be encapsulated as a distinct concept such as `ShippingPolicy`.

It is not necessarily best to move the function into `Customer` or `Order`: the relevant data spans multiple objects, and shipping policy can be an independent concept. Decide where logic lives based on **rule ownership and direction of change**, not based on which object has the most properties read.

### Shotgun Surgery: Watching How a Ticket Propagates

List the locations that **must be edited** to apply the same policy separately from the locations that **only need testing** to protect behavior. These two categories are different.

If one ticket only changes the free-shipping condition yet requires editing three expressions across three services, that is a signal of scattering. If it only edits one policy and then updates multiple tests and descriptive docs, a large number of modified files is **not by itself** Shotgun Surgery. Look at the reason for change and relationships between locations, not just the file count.

## 6. From Hypothesis to Testable Evidence

Before editing code, write a short diagnostic sheet:

| Field | Example filled in for the shipping fee request |
| --- | --- |
| Use case | Preview and place a new order |
| Change request | Eligible Gold customers only get free standard shipping |
| Current behavior | Both fee paths currently waive express shipping as well |
| Hypothesis | New-order fee policy is copied between QuoteService and CheckoutService |
| Predicted harm | The two flows can diverge in price after a change |
| Available evidence | Both expressions have the same conditions, constants, and data sources |
| Additional evidence needed | Preview/checkout comparison test, actual callers, other order-creation flows |
| Exceptions to protect | Historical orders are not recalculated using the new policy |
| Confidence | Fairly high for the two new-order flows; insufficient for the support flow |
| Smallest change | One shared policy evaluation point for both new flows |

Use three groups of evidence sources when available:

1. **Code and call structure**: call graph, dependencies, branches, data flow, locations containing the same rule.
2. **Executable behavior**: tests, logs, traces, reproduction cases, preview results compared against payment data.
3. **History and change frequency**: diffs from past tickets, files that frequently change together, related production bugs, time needed to edit and review.

Metrics can help prioritize investigation, but must be read in context:

- Rising **cyclomatic complexity / cognitive complexity** can warn of many branches that are hard to follow. It does not by itself tell which branches are risky for the use case under review.
- **Line count and dependency count** help locate places worth reading. A reasonably long orchestration can be less risky than a short expression duplicated everywhere.
- **Change coupling** (files that frequently change together) suggests scattered rules. Bulk changes from formatting, renames, or releases must be excluded.
- **Test coverage** shows whether code was executed during tests; high coverage does not guarantee tests assert the right fee semantics.
- **Bug count, fix time, and change frequency** show maintenance cost already incurred. Do not compare absolute numbers across different modules while ignoring usage volume and business complexity.

There is no threshold such as “over N lines is Long Method” or “over M files is Shotgun Surgery” that holds for every project. Metrics should help answer a concrete question, such as: *does this change force editing the same rule in multiple places?*

## 7. Choosing Refactoring Boundaries Based on Confirmed Policy

In this example, both new-order flows share the same rule. One small improvement is to consolidate the fee decision into a **pure policy function**. Use integer Vietnamese dong units to avoid unnecessary conversions in the example.

~~~typescript
type CustomerTier = "REGULAR" | "GOLD";
type DeliveryType = "STANDARD" | "EXPRESS";

interface ShippingContext {
  tier: CustomerTier;
  subtotalAfterDiscountVnd: number;
  deliveryType: DeliveryType;
}

function calculateShippingFeeVnd(context: ShippingContext): number {
  const baseFeeVnd =
    context.deliveryType === "EXPRESS" ? 45_000 : 25_000;

  const qualifiesForFreeStandardShipping =
    context.tier === "GOLD" &&
    context.subtotalAfterDiscountVnd >= 500_000 &&
    context.deliveryType === "STANDARD";

  return qualifiesForFreeStandardShipping ? 0 : baseFeeVnd;
}
~~~

Then:

- The preview flow calls `calculateShippingFeeVnd` to return the estimated fee.
- The order confirmation flow calls the **same decision** to finalize the fee; the charged amount and order data come from the finalized result, avoiding recalculating via another expression.
- The historical order reading flow uses the **finalized price snapshot** or a versioned policy, depending on the business contract; it does not automatically apply the current policy.

This function-extraction example addresses the clearest root cause: a shared rule was copied. There is no need yet to add plugins, a rule engine, multiple class layers, or dynamic strategies if current requirements have not proven their benefit.

One technical condition to consider: prices on the preview screen can expire because promotions, inventory, or base fees change between viewing and purchasing. In that case, the system must have a **quote validity contract** (snapshot lock, expiration time, or recalculation requiring confirmation). Sharing a policy function only guarantees the same calculation on the **same set of inputs**, not that two requests at two different times yield the same price.

## 8. Building a Safety Net with Tests Before and After Refactoring

Before modifying, verify the current policy and **explicitly document intentionally changed cases**. Tests for the new rule must reflect the new requirement rather than trying to preserve the old policy's free express shipping behavior.

### Testing the Policy Decision

Example with Jest:

~~~typescript
describe("calculateShippingFeeVnd", () => {
  it.each([
    ["GOLD", 499_999, "STANDARD", 25_000],
    ["GOLD", 500_000, "STANDARD", 0],
    ["GOLD", 500_001, "STANDARD", 0],
    ["GOLD", 500_000, "EXPRESS", 45_000],
    ["GOLD", 800_000, "EXPRESS", 45_000],
    ["REGULAR", 800_000, "STANDARD", 25_000],
    ["REGULAR", 800_000, "EXPRESS", 45_000],
  ] as const)(
    "tier=%s, subtotal=%i, delivery=%s => fee=%i",
    (tier, subtotalAfterDiscountVnd, deliveryType, expected) => {
      expect(
        calculateShippingFeeVnd({
          tier,
          subtotalAfterDiscountVnd,
          deliveryType,
        })
      ).toBe(expected);
    }
  );
});
~~~

This matrix intentionally tests the **lower boundary of 499,999 VND**, the **exact threshold of 500,000 VND**, delivery type, and customer tier. Logic-only tests are necessary but not sufficient.

### End-to-End Flow Behavior Tests

Integration tests should additionally verify:

| Scenario | Externally observable expectation |
| --- | --- |
| Same inputs for quote and new order | Displayed fee equals finalized fee when data and policy are unchanged |
| Eligible Gold chooses express | 45,000 VND fee is included in payment total and order record |
| Payment declined | No successfully confirmed order exists and no success event is mistakenly emitted |
| Order creation request resent after timeout | System's idempotency policy prevents duplicate order creation/charging if required by contract |
| Viewing an order paid under the old policy | Finalized fee is not overwritten with the new policy |
| Two different input sources pre/post discount | The 500,000 VND threshold is evaluated on the **post-discount subtotal** |

Not all of the tests above belong in unit tests for `calculateShippingFeeVnd`. Verifying side effects, transactions, and idempotency belongs to the application/integration layer. This avoids turning a pure policy function into something coupled to the database or payment gateway.

Safe sequence for the example change:

1. Lock down acceptance criteria and list related flows.
2. Record current behavior with appropriate tests; clearly mark the behavior that **will change** for express delivery.
3. Add desired tests for the new rule and preservation tests for out-of-scope cases.
4. Extract the shared policy, updating callers in quoting and new-order creation along the verified boundaries.
5. Run tests at both policy and integration layers; cross-check displayed price, payment, and order data.
6. Inspect the diff and execution paths once more: is any place still computing the new rule with its own formula?

If step 4 forces changes to many unrelated public contracts, reconsider the **scope** of the refactoring rather than assuming that is an unavoidable cost.

## 9. Common Diagnostic Traps

### Trap 1: Reading a Class Name and Inferring the System

Names like `ShippingManager` or `PriceUtil` do not guarantee the class is invoked on the current checkout flow. The code might be legacy or only run in one job. Trace from the entry point and verify actual execution before investing in refactoring.

### Trap 2: Looking Only at the Happy Path

Code on the successful payment path may look clean, yet retries or rollbacks can cause fee recalculation, snapshot overwrites, or duplicate event publishing. Therefore, explicitly document consequences that must be preserved, not only return values.

### Trap 3: Merging Similar Blocks Before Understanding Semantics

A calculation in old orders and new orders may look identical merely because they happen to use the same numbers today. If effective dates and refund rules differ, sharing a function without modeling the difference creates **business divergence**.

### Trap 4: Refactoring by Metrics

Reducing line count or dependencies can destroy business traceability; adding abstractions can force maintainers to jump across more files. Measure the impact on working tickets: number of decision points, clarity of boundaries, and testability.

### Trap 5: Using Green Tests to Conclude Everything Is Correct

Old tests may omit Gold customers, the 500,000 VND boundary, express delivery, or historical order cases. Only **asserting the exact requirements**, covering critical paths, and verifying side effects provide reliable evidence.

### Trap 6: Splitting Everything in a Single Ticket

If the request only adjusts shipping fees while the team simultaneously rewrites payment, order persistence, and notifications, it becomes hard to pinpoint where new bugs come from. Prefer small refactorings backed by tests, separating unneeded improvements into dedicated decisions.

## 10. A Practical Workflow for Your Next Ticket

Use the following checklist as a diagnostic workflow before making edits:

| Step | Action | Verifiable output |
| --- | --- | --- |
| **1. Frame the behavior** | Write down actor, entry point, expected outcome, exceptions, time scope | Acceptance criteria with clear conditions and outcomes |
| **2. Map the running flow** | Trace callers, branches, dependencies, I/O, side effects, retries | Execution path and data map |
| **3. Mark decision points** | Isolate conditions, calculations, policy selection | List of decision points subject to change |
| **4. Form smell hypotheses** | Evaluate Long Method, Large Class, Duplicate Code, Feature Envy, Shotgun Surgery by harm | Hypothesis sheet with evidence and open questions |
| **5. Verify** | Use tests, logs/traces, past change diffs, and relevant metrics | Reliable conclusion or explicit note of missing data |
| **6. Make minimal fix** | Choose rule owner, extract function/move responsibility when needed | A change with clear boundaries |
| **7. Protect behavior** | Test boundaries, main flow, error branches, history; review diff | Evidence new requirement is right and out-of-scope parts remain intact |

**Make conclusions specific:** “The new-order fee policy lives in two services and already has a requirement forcing both to change together; consolidating it into one pure function keeps quoting and checkout consistent.” Avoid vague conclusions like “this service has code smells, needs clean code.”

## 11. Self-Check Exercises

**Scenario A.** A `placeOrder` method is 140 lines long but only orchestrates steps calling components that each have their own tests. A ticket changing the fee threshold only touches `ShippingPolicy`. Should the method be split immediately because it exceeds 100 lines?

**Hint:** Not enough basis yet. Look for business decisions mixed into the orchestration flow, difficulty understanding error branches, and actual modification cost. Line count only helps prioritize reading.

**Scenario B.** Fee-calculation functions in two endpoints have the same expression, yet one endpoint creates new orders and the other reconstructs orders purchased a year ago. Should the duplication be removed by having both call the current policy?

**Hint:** Not automatically. Verify the temporal contract. If old orders must retain the old policy, a snapshot or policy version is needed; only reuse parts that share the same semantics.

**Scenario C.** Adding a delivery type requires editing `QuoteService`, `CheckoutService`, `OrderAdjustmentService`, and four tests. Is this definitely Shotgun Surgery?

**Hint:** Distinguish **three services independently making the same duplicated decision** from **four tests verifying four behaviors**. Also verify whether `OrderAdjustmentService` is supposed to use the current policy or only read historical prices. Counting files alone is not enough.

**Scenario D.** A `CheckoutService` accesses six properties of `Customer` to calculate shipping perks. Must the fee function be moved into `Customer`?

**Hint:** No. This is a signal to review where rule ownership belongs. If the decision depends on customer tier, delivery type, and order subtotal, a standalone `ShippingPolicy` may be clearer. Base placement on business boundaries and how the rule changes.

## 12. Checklist Before Concluding

- [ ] I have a **specific user behavior or change request**, not merely a complex-looking code snippet.
- [ ] I traced **actual entry points**, decision points, and observable outcomes.
- [ ] I considered error flows, retries, side effects, and historical data where relevant.
- [ ] I distinguished places that **must change under the same policy** from places that are only syntactically similar.
- [ ] Every code smell I cited has **evidence of comprehension difficulty, change risk, or maintenance cost**.
- [ ] I understand the limits of metrics and know what data is still missing.
- [ ] Tests clearly describe **intentionally changed behavior** and **behavior that must be preserved**.
- [ ] The proposed refactoring has a small boundary, clear business naming, and is verified against the usage flow.

A good diagnosis does not necessarily end with changing structure. If the execution path is clear, tests are trustworthy, and current code handles the change without significant risk, **keeping the design as-is** is also a well-grounded conclusion. The value of a diagnostic mindset lies in the ability to explain *why to fix, where to fix, and based on what evidence*.
