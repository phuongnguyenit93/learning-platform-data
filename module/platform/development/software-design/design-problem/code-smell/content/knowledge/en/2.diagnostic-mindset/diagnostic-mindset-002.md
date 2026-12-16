# Scoping Behavior, State, and Related Callers

## Learning Objectives

When encountering a long snippet of code, a class with too many responsibilities, or multiple places updating the same business rule, the first instinct is often to split the function, split the class, or move code to another object. However, a **code smell is a signal to investigate, not proof that a specific structure is definitely wrong**. Before refactoring, it is necessary to understand which behavior the code protects, which state it relies on, and which callers depend on it.

After this lesson, you will be able to:

- Outline **behavioral boundaries**: inputs, outputs, side effects, business rules, and error branches.
- Identify **state boundaries**: local data, persistent storage, shared state, and state in external systems.
- Trace **callers**—direct, indirect, synchronous, and asynchronous—along with the contracts they rely on.
- Determine the impact scope of a change and select the checks needed to lock behavior before editing.
- Use evidence from source code, revision history, tests, and metrics to decide whether to refactor and where to split.

This lesson belongs to the **Diagnostic Mindset** chapter within the topic of recognizing code smells: **Long Method**, **Large Class**, **Duplicate Code**, **Feature Envy**, and **Shotgun Surgery**. The goal is to evaluate maintainability and responsibility separation in real context, rather than mechanically applying a refactoring technique.

## 1. “Scope” Is Not Just the Line Count of a Function

Suppose a `confirmOrder()` method is 90 lines long. Looking solely at length, one might immediately suggest `Extract Method`. Yet those 90 lines may contain parts with very different relationships:

1. Calculating item total and discount.
2. Checking whether the order can transition to the paid state.
3. Calling the external payment gateway.
4. Saving the order status to the database.
5. Publishing an event for other systems to process.

A change to the discount formula has a completely different scope from a change to the duplicate-charge prevention rule. Splitting along the wrong boundary may make the code look shorter while worsening correctness and coupling between components.

Diagnostic scope can be viewed through three questions:

| Perspective | Question to answer | Evidence to look for |
| --- | --- | --- |
| **Behavior** | What does the feature guarantee in both success and failure cases? | Conditions, return values, exceptions, business outcomes, logs, events, tests |
| **State** | What data is read or modified; who owns it; how long does it live? | Variables, fields, database tables, cache, transactions, external APIs |
| **Callers** | Who triggers the feature; who receives the result; who depends on side effects? | Call sites, routes, jobs, event consumers, integrations, tests |

**The unit of analysis is a behavior or a business change**, which does not necessarily align with a single function, class, or directory.

## 2. Scoping Behavior: Observing Both Outcomes and Side Effects

Start with a verifiable statement. For example: “Confirm payment for a valid order, charge only once, and publish the result to related systems.” This statement is clearer than “process order,” because it captures conditions and invariants to preserve.

For each behavior, record:

- **Trigger point:** API, UI button, scheduled job, message, webhook, or internal call.
- **Preconditions:** order exists, valid amount, user has permission, status allows transition.
- **Observable outputs:** response, data types, error codes, and business meaning; pay attention to values callers implicitly rely on.
- **Side effects:** persisting data, deducting inventory, sending emails, charging payment, publishing events.
- **Error and recovery paths:** timeouts, duplicate data, retries, rollback or compensation, out-of-order messages.
- **Invariants:** conditions that must hold after every execution path, such as “never charge twice for the same payment request.”

A simplified TypeScript example:

```ts
// Illustrative current code to diagnose, NOT a production-safe design
async function confirmOrder(orderId: string) {
  const order = await orderRepo.get(orderId);
  if (!order) throw new Error("ORDER_NOT_FOUND");
  if (order.status === "PAID") return { status: "PAID" };

  const subtotalVnd = order.lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0
  );
  const discountVnd = Math.min(order.coupon.discountVnd, subtotalVnd);
  const payableVnd = subtotalVnd - discountVnd;

  await paymentGateway.charge(order.customerId, payableVnd);
  order.status = "PAID";
  order.paidAmountVnd = payableVnd;
  await orderRepo.save(order);
  await eventBus.publish({ type: "OrderPaid", orderId });

  return { status: order.status, paidAmountVnd: payableVnd };
}
```

Reading this code reveals a potential **Long Method** or mixed responsibilities: price calculation, state transition decision, payment orchestration, and result publishing sit together. More importantly, it raises questions beyond line count:

- Can two concurrent requests both see `status !== "PAID"` and both call `charge()`?
- If `charge()` succeeds but `save()` fails, will a retry charge the customer again?
- If `publish()` fails, will consumers ever learn the order was paid?
- If no coupon exists, what is the actual discount rule?
- Do callers depend on the string `"PAID"`, error codes, or event publishing order?

These are **hypotheses to verify**, not conclusions that bugs have definitely occurred. The sample code does not show transactions, idempotency, outbox, or mechanisms that might live in another layer. Do not alter algorithms based solely on an excerpt.

### Distinguishing Explicit and Implicit Contracts

A function signature states parameter and return types, but does not express the full actual contract. A caller may assume that:

- The `ORDER_NOT_FOUND` error maps to HTTP 404.
- Calling `confirmOrder()` again after success does not emit another event.
- Order data has already been persisted before the `OrderPaid` event appears.
- Response latency is short enough to serve an HTTP request.

These assumptions must be documented or verified via tests, documentation, or callers. A refactoring that “keeps the signature unchanged” can still break behavior if it alters any of those guarantees.

## 3. Scoping State: Where Does Data Live and Who May Change It?

Not all data appearing inside a method is owned by that method. When reading code, classify state:

| State category | Example | What to check |
| --- | --- | --- |
| **Local, derived** | `subtotalVnd`, `payableVnd` | Are inputs sufficient to recompute? Are any side effects hidden? |
| **Domain object** | `order.status`, `order.paidAmountVnd` | Who controls state transitions? Are there object-level invariants? |
| **Persistent storage** | Order record in the database | Transactions, versioning, concurrency locks, consistency across records |
| **Shared or cached** | Order status cache, retry lock | Who updates it, TTL/validity, stale-data risk |
| **External to the system** | Transaction at the payment gateway | Idempotency key, uncertain result on timeout, reconciliation mechanism |
| **Asynchronous** | `OrderPaid` message in a queue | At-least-once delivery, deduplication, ordering, eventual consistency |

Pay particular attention to **ownership handoff points**. For example, the payable amount can be computed purely from line items; however, being “paid” requires agreement between internal order status and the transaction at the payment provider. Separating price calculation is usually easier than separating the synchronization of those two states.

A state table can help reveal invariants:

| Current state | Event / condition | Next state | Guarantee required |
| --- | --- | --- | --- |
| `PENDING` | Valid confirmation and payment succeeds | `PAID` | Exact amount, transaction trace recorded, no duplicate charge |
| `PENDING` | Definitive payment failure | `PENDING` or `FAILED` per rule | Do not report as paid |
| `PAID` | Resent request | `PAID` | Do not create a second charge |
| Any | Timeout, gateway outcome unknown | Follow reconciliation workflow | Do not assume failure and automatically recharge |

Actual states and step names vary by system; the purpose of the table is to clarify **state transition rules that must be verified before modifying code**.

## 4. Identifying Callers: Tracing Both Inbound and Outbound

Reading a single function only shows the code right in front of you. Build a **dependency map** in both directions:

- **Inbound (who calls in):** controllers, other services, scheduled jobs, event consumers, operational scripts, webhook handlers, tests, libraries via callbacks.
- **Outbound (what the function calls out to):** repositories, gateways, event publishers, caches, loggers, shared helpers.
- **Indirectly affected parties:** event consumers, dashboards reading database tables, revenue systems, reconciliation jobs.

Diagram for the example scenario:

```mermaid
flowchart LR
    API["Checkout API"] --> S["confirmOrder"]
    JOB["Retry payment job"] --> S
    S --> REPO["Order repository"]
    S --> PAY["Payment gateway"]
    S --> BUS["Event bus"]
    BUS --> NOTIFY["Notification consumer"]
    BUS --> REPORT["Reporting consumer"]
```

Nodes and edges in the diagram are **illustrative assumptions only**. In a real codebase, the existence of each caller and consumer must be verified.

### Controlled Tracing Approach

1. Use your IDE's find-references feature and search for function names, interfaces, routes, event names, and message topics.
2. Read each call site to see passed arguments, how results are handled, and error expectations.
3. Look for call paths not obvious in static call graphs: dependency injection, reflection, plugins, route configs, schedulers, dynamic dispatch, and subscriptions.
4. Trace asynchronous flows by **event name, schema, consumer, and correlation ID**, not only by function name.
5. Cross-check tests, change history, logs/traces, and contract docs when doubts remain.
6. Mark a confidence status for each relationship: **confirmed**, **hypothesis to verify**, or **unknown**.

A search returning zero results **does not prove an API or event is no longer used**; there may be clients outside the repository, separate deployment jobs, or consumers in another repository.

### From Call Map to Change Scope

Suppose `calculatePayableAmount()` is only called inside `confirmOrder()` and has no side effects: extracting it usually has a small blast radius and is easy to test independently. Conversely, renaming or changing the timing of `OrderPaid` can affect many consumers outside the module. **Few callers does not mean low risk** if one of those callers is a critical integration.

## 5. Diagnostic Record for a Specific Change

Consider a concrete change question: **“A new coupon rule must never make the total negative; which code should be refactored?”**

From the example, a short table can be drafted:

| Component | Currently observed scope | Open questions | Evidence to settle |
| --- | --- | --- | --- |
| Price calculation | Line items, price, quantity, discount | Does the coupon have caps, usage conditions, or tax/fee ordering? | Business rules, unit tests, invoice examples |
| State transition | `PENDING` → `PAID` | Are there intermediate states? Who guards concurrent updates? | Model, migrations, update flow, integration tests |
| Payment | Calls `charge()` | Where does idempotency live? How are timeouts reconciled? | Gateway adapter, API contract, traces |
| Event publishing | `OrderPaid` | Does the event require exactly-once business effect? | Producer, consumers, outbox, tests |
| Callers | Checkout API and *assumed* retry job | Besides these two paths, are there other callers? | Find references, scheduler config, runtime traces |

Once it is confirmed that price calculation logic is genuinely pure and consistent across callers, a function can be extracted with explicit inputs:

```ts
type PriceLine = {
  unitPriceVnd: number;
  quantity: number;
};

function calculatePayableVnd(
  lines: readonly PriceLine[],
  discountVnd: number
): number {
  const subtotalVnd = lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0
  );
  return subtotalVnd - Math.min(discountVnd, subtotalVnd);
}
```

The function above illustrates an extraction point **only when** currency is represented as integer VND, inputs are already validated, and coupon policy allows discounts up to the subtotal. If negative prices, invalid quantities, integer limits, taxes, or shipping fees must be checked, rules must be added per the actual contract. Do not assume the example is production-ready as-is.

The benefit of this boundary is that the calculation can be tested via inputs and outputs. Calling the gateway, persisting state, and publishing events still need to be treated as one business workflow with its own consistency invariants; splitting it into multiple helpers without understanding failure paths does not automatically improve the design.

## 6. Using Scope to Interpret Code Smells

The same surface sign can lead to very different decisions once behavior, state, and callers are understood.

| Code smell | Sign to investigate | Scope to verify | *Conditional* refactoring direction |
| --- | --- | --- | --- |
| **Long Method** | One function mixes calculation, validation, persistence, orchestration | Do the steps share invariants, ordering, and error handling? | `Extract Function` for pure parts; split orchestration once transactions are clear |
| **Large Class** | One class manages pricing, payment, notification | Which groups of fields always change together; what do callers need? | `Extract Class` along responsibility and state ownership |
| **Duplicate Code** | Same formula appears in API and batch job | Do both places truly share semantics, rounding, and error branches? | Consolidate shared logic if contracts match; keep separate if semantics differ |
| **Feature Envy** | Function repeatedly reads fields and decides based on another object | Which object owns the data and invariants; is it tied to I/O? | `Move Method` or create a domain operation where the rule is owned |
| **Shotgun Surgery** | Every coupon change edits controller, job, service, consumer | Where is the rule scattered; how are data versioning and integration compatibility handled? | Centralize business decision, migrate callers gradually, preserve transitional contracts |

**Example distinguishing Duplicate Code:** An identical discount formula in checkout and refunds may have different rounding rules or tax-calculation timing. Merging solely because two code blocks look identical is dangerous if the two behaviors do not share the same contract.

**Example distinguishing Feature Envy:** A function reading many fields of `Order` might be handling a rule that `Order` should enforce. However, network operations with a payment gateway typically belong to the orchestration layer and should not be moved into the entity just to reduce field accesses.

## 7. Locking Behavior with Tests and Metrics Before Editing

First, create or supplement **characterization tests** to document existing behavior while cross-checking that behavior against business requirements. Tests recording the current state do not mean the current state is always right; if a bug is uncovered, establish the canonical expectation before changing code.

For the order confirmation example:

| Scenario | What to verify |
| --- | --- |
| Two line items with specific prices and quantities | Total follows the agreed unit and formula |
| Discount larger than subtotal | Payable amount equals 0 if that is the actual rule |
| Already `PAID` order is called again | No additional charge occurs |
| Gateway declines payment | Order is not reported as `PAID` |
| Gateway times out after possibly charging | Mechanism exists to check outcome before retrying |
| Two concurrent requests for the same order | No duplicate charge occurs from a race condition |
| Saving order or publishing event fails | Recovery behavior preserves invariants as designed |

Some cases need unit tests for calculation; concurrency, timeout, retry, database, and event cases typically require integration/contract tests or tests with fakes simulating failure. Do not infer race safety from a sequential unit test.

Metrics help **prioritize where to investigate**, not act as automatic thresholds that “force refactoring”:

- **Control-flow complexity:** number of branches and paths hard to cover with tests.
- **Fan-in and fan-out:** how many places call in and how many outgoing dependencies exist, including integrations to verify.
- **Change coupling:** files frequently edited together for a single rule change.
- **Change frequency and regression bugs:** where edits frequently happen and bugs subsequently emerge.
- **Coverage of critical behaviors:** do tests protect error paths, retries, concurrency, and integration contracts?

A short function serving many external systems can be riskier than a long pure function with deterministic inputs and outputs.

## 8. Practical Workflow When Facing a Code Smell

Apply the following workflow for **a specific change request**:

1. **Lock the behavior to preserve.** Write one sentence describing outputs/effects and invariants; distinguish new requirements from existing behavior.
2. **Outline the execution path.** Find triggers, main branches, exceptions, retries, and where results are written/published.
3. **Map the state.** Record every data store, owner, update timing, transaction boundaries, and external state.
4. **Trace callers and consumers.** Inspect both static references and configured/asynchronous flows; mark confirmed items vs. uncertainties.
5. **Estimate the impact area.** List what needs changing, what might be affected even if unedited, and public contracts to preserve.
6. **Establish evidence.** Choose tests targeting invariants, observe runtime when needed, inspect change history and risk metrics.
7. **Pick the smallest meaningful refactoring boundary.** Prefer extracting parts with clear responsibilities and inputs/outputs; proceed in small steps, running tests after each step.
8. **Re-evaluate the outcome.** Check behavior, callers, state transitions, and simplicity for the next rule change—not just lines removed.

A short note template can be used directly in a ticket or pull request:

```text
Request: Change coupon rule at checkout
Behavior to preserve: Never produce negative total; retries do not double-charge
Related state: Order.status, paidAmountVnd, gateway transaction
Confirmed callers: <list after lookup>
Indirect consumers: <list events/topics and receivers>
Impact area: <related logic, files, APIs/events>
Uncertainties: <idempotency, transactions, rollback, ...>
Evidence: <tests, traces, contracts, recent changes>
Plan: <extraction boundary, rollout steps, verification method>
```

### Common Mistakes

- **Starting with refactoring tools:** beautifying structure before knowing the business contract, accidentally altering side-effect ordering.
- **Looking only at direct callers:** missing cron jobs, callbacks, webhooks, consumers, or clients outside the repository.
- **Assuming state only lives in classes:** overlooking caches, DBs, queues, and state already recorded at external services.
- **Merging duplicate code without comparing semantics:** forcing two distinct business rules into one implementation.
- **Equating green tests with safe changes:** tests may not cover retries, partial failures, or concurrent races.
- **Treating metrics as verdicts:** many lines, many branches, or high fan-out only signal where to investigate deeper.

## 9. Check Your Understanding

Consider the scenario: The rule “VIP customers receive a shipping fee discount” appears in `CheckoutService`, `InvoiceBatchJob`, and `ShippingQuoteHandler`. Each place reads VIP information from a different source. A proposal suggests simply creating a shared `isVip()` function.

Try answering before checking the hints:

1. **Which behaviors** of the three flows need to be recorded, including fee-calculation timing and cases where VIP data changes?
2. **Where is VIP information stored**, who owns the source of truth, and could it suffer from stale cache?
3. Which **callers and consumers** depend on the calculated fee or generated invoices?
4. What conditions must hold for merging the three VIP checks into one shared function to be safe?
5. Which tests prove that shipping fees are not wrongly altered in real-time requests and reprocessing jobs?

**Reference hint:** Distinguish “current quote” from “invoice finalized at order placement.” If a job needs historical VIP data while a new request uses current VIP status, sharing the name `isVip()` does not necessarily mean sharing the same rule. State source and timestamp must be confirmed before deciding whether to extract a function, create a shared business policy, or keep two separate calculations.

---

**Takeaway:** Diagnosing code smells starts with asking **“which behavior, which state, who depends on it?”**. Mapping these three elements reveals the true impact scope, points to where tests are needed, and guides refactoring decisions grounded in responsibilities and business invariants.
