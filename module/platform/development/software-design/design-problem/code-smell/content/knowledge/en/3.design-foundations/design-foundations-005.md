# Design by Contract and Caller Expectations

Code can run correctly and still show signs of poor design: long functions, classes with too many responsibilities, duplicated logic, or small changes requiring edits in many places. When addressing **code smells**, the goal is not merely making code shorter or splitting classes to look neat. You must first understand **what commitments callers rely on**, because a refactoring that alters a contract can break the whole system even while unit tests on the edited piece stay green.

This lesson belongs to the **Design Foundations** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. We will clarify *Design by Contract*, distinguish formal commitments from expectations formed in practice, analyze risks of code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**, and practice verifying with context, tests, and metrics before selecting a refactoring.

## 1. What Is a Component's Contract?

In programming, a **contract** is the set of conditions that the provider of functionality and the consumer of functionality must agree upon. At the function, method, API, or module level, a contract answers three questions:

1. **What must the caller guarantee before calling?** These are *preconditions*.
2. **What does the called component commit to after execution?** These are *postconditions* regarding outputs, errors, and side effects in defined scenarios.
3. **What must always remain true about the valid state of the object or system?** These are *invariants*.

In an idealized formulation, if preconditions hold and initial state is valid, the component must complete with the promised postconditions while preserving invariants. A contract must also state permitted failure modes. When a precondition is violated, behavior is only guaranteed if the contract **explicitly defines** how invalid inputs are handled.

For example, an inventory reservation operation might have the following contract:

| Contract Part | Illustrative Commitment |
| --- | --- |
| Preconditions | Product SKU exists; reservation quantity is a positive integer; request ID has valid format |
| Postcondition on success | Returns reservation ID; available stock decreases by the exact reserved quantity |
| Postcondition on insufficient stock | Returns a specific error; available and reserved quantities remain unchanged |
| Invariants | Reserved quantity is non-negative; sum of available and reserved obeys inventory accounting rules |
| Cross-call property | If the API specifies *idempotency*, resending the same request ID does not create a second reservation |

These items are **a hypothetical contract for illustration**; they cannot be guessed from a method name. They must be confirmed from specifications, code, tests, and domain owners. For instance, if a system does not support idempotency, a refactoring must not arbitrarily add or remove that property as though it were purely structural.

### A Contract Is Not Synonymous with a Function Signature

A signature like the one below describes only a tiny slice of the contract:

~~~ts
function reserveStock(
  sku: string,
  quantity: number,
  requestId: string
): Promise<ReservationResult>;
~~~

It does **not** by itself state whether quantity `0` is valid, whether errors are returned or thrown as exceptions, whether the Promise may reject, whether reservation is atomic, or whether repeated calls create multiple records. Similarly, returning an array type does not express element ordering, filtering rules, whether the input array is mutated, or tie-breaking rules.

Signatures, data types, and method names are a starting point. **Semantics and observable effects** determine whether callers continue working properly after refactoring.

## 2. What Do "Caller Expectations" Include?

A **caller/consumer** is any code or system using a component: a function in the same module, a class in another module, a mobile app, an external integration, a background job, an event handler, or an operations team. A single component may have multiple caller groups with different levels of dependency.

When surveying callers, distinguish:

| Expectation Type | Example | How to Handle Before Refactoring |
| --- | --- | --- |
| **Published contract** | API returns HTTP 404 for unknown ID; list sorted descending by created date | Must preserve during refactoring or treat changes intentionally with versioning |
| **Agreed internal contract** | Function does not mutate input array; repository always returns deterministic order | Check callers, tests, and team conventions; write protective tests if needed |
| **Actual undocumented behavior** | Consumers rely on a JSON field always being present; job relies on event emission order | Identify dependents and usage level; do not hastily assume it is safe to change |
| **Incidental implementation detail** | Local variable names, number of private functions, file layout | Usually safe to change, provided promised behavior stays intact |
| **Mistaken expectation or legacy bug** | Caller relies on a result violating the specification | Verify and plan an explicit bug fix or compatibility migration, rather than changing silently during refactoring |

Not every observation in an old version is a permanent promise. However, an undocumented behavior can still be a **de facto dependency** of another system. Before deleting or altering it, assess impact and plan compatibility.

Beyond return values, determine whether callers may rely on:

- **Inputs and validity rules:** value ranges, defaulting rules, whether null/empty strings are accepted, unit and timezone interpretations.
- **Outputs:** format, types, precision, rounding rules, list ordering, tie-breaking stability, JSON structure, omitted fields vs. `null` fields.
- **Errors:** exception types, error codes, HTTP status codes, retryability, when errors fire, and Promise rejection vs. failure return values.
- **Side effects:** database writes, emitted messages, sent emails, cache updates, audit logs when logging is part of the contract.
- **Transactional and concurrency constraints:** update ordering, atomicity, consistency, idempotency, and race conditions.
- **Committed non-functional properties:** security, authorization, time bounds, resource limits, availability, and compatibility.

A few milliseconds shift in latency does not necessarily violate a contract, whereas exceeding a committed timeout or reversing a meaningful event order can violate it. **Assess the actual scope of commitments**, rather than assuming every runtime detail is immutable.

## 3. How Does Design by Contract Help Uncover Design Problems?

Code smells draw attention to **how responsibilities are organized**. Contracts prompt the question "who has the right to ask what of whom?", helping evaluate refactoring directions without unintended side effects.

| Code Smell | Contract & Caller Questions | Risk of Rushing Edits | Investigation Direction |
| --- | --- | --- | --- |
| **Long Method** | Which steps are mere implementation, and which represent commitments on order, errors, and transactions? | Extracting functions changes side-effect order, returns different errors, or drops edge branches | Trace data flow, callers, behavioral tests; consider step-by-step Extract Function |
| **Large Class** | Which invariants must be held together? Which methods do outsiders actually call? | Extract Class splits state, making invariants hard to protect or changing public APIs | Group methods by responsibility and invariant; consider facades or forwarding APIs |
| **Duplicate Code** | Do two similar snippets fulfill the exact same **business commitment**? | Merging rules that only look syntactically alike couples two callers together | Compare specs, boundary data, change history; extract only what truly shares meaning |
| **Feature Envy** | Which object owns the data, policies, and invariants? | Move Method exposes internal state, increases coupling, or misplaces responsibility | Inspect method semantics, access rights, and dependency direction |
| **Shotgun Surgery** | Why is one contract change forcing edits across multiple modules? | Dumping everything into one place erases boundaries between independent contracts | Trace recurring edits, identify rule owners, evaluate inter-module contracts |

For example, a large class may be an **aggregate root** protecting a transactional invariant. Splitting it solely for line count can turn once-atomic updates into two disjoint operations. Conversely, if one class calculates promotions, sends emails, and generates reports with independent reasons to change, separating them can clarify each contract.

Crucial point: **a code smell is a hypothesis about design risk, not self-sufficient proof to refactor**. Before choosing Extract Function, Extract Class, Move Method, or deduplication, confirm which contracts must be preserved and which responsibilities genuinely need to move.

## 4. TypeScript Example: Preserving Contracts When Extracting Functions

Suppose a service lists orders whose totals meet a threshold, sorted descending by total, returning summary records. This is a pure computation example highlighting details callers often depend on.

**Agreed hypothetical contract:**

1. Input is a dense array of plain records, each with an ID and a non-negative integer total within JavaScript's safe integer range; the filter threshold is also a valid non-negative integer.
2. Include only orders with total **greater than or equal to** the threshold.
3. Results are sorted **descending** by total; if two orders tie on total, preserve their original relative order.
4. Each output element has only two fields—ID and total—without returning references to input records.
5. The function **does not mutate** the input array or objects; an empty input returns an empty array.

The example leaves negative numbers, `NaN`, non-integers, or objects with side-effecting getters undefined because they lie outside the stated input domain. Do not use refactoring as an excuse to add rejections or sanitization for those cases unless a new requirement asks for them.

### Before Refactoring

~~~ts
export type Order = Readonly<{
  id: string;
  totalVnd: number;
}>;

export type OrderSummary = Readonly<{
  id: string;
  totalVnd: number;
}>;

export function listQualifiedOrders(
  orders: readonly Order[],
  minTotalVnd: number
): OrderSummary[] {
  const qualified: Order[] = [];

  for (const order of orders) {
    if (order.totalVnd >= minTotalVnd) {
      qualified.push(order);
    }
  }

  qualified.sort((a, b) => b.totalVnd - a.totalVnd);

  const result: OrderSummary[] = [];
  for (const order of qualified) {
    result.push({ id: order.id, totalVnd: order.totalVnd });
  }
  return result;
}
~~~

This function is not necessarily a **Long Method**, yet it has three clearly nameable steps: selecting qualifying orders, sorting them, and mapping to summaries. If real-world requirements add more rules and these steps evolve independently, extracting them makes sense.

### After Refactoring

~~~ts
export type Order = Readonly<{
  id: string;
  totalVnd: number;
}>;

export type OrderSummary = Readonly<{
  id: string;
  totalVnd: number;
}>;

function selectQualified(
  orders: readonly Order[],
  minTotalVnd: number
): Order[] {
  return orders.filter((order) => order.totalVnd >= minTotalVnd);
}

function sortByTotalDescending(orders: Order[]): Order[] {
  orders.sort((a, b) => b.totalVnd - a.totalVnd);
  return orders;
}

function toSummary(order: Order): OrderSummary {
  return { id: order.id, totalVnd: order.totalVnd };
}

export function listQualifiedOrders(
  orders: readonly Order[],
  minTotalVnd: number
): OrderSummary[] {
  const qualified = selectQualified(orders, minTotalVnd);
  return sortByTotalDescending(qualified).map(toSummary);
}
~~~

The public function keeps its old name and signature. The filter still uses greater-than-or-equal, not strictly greater; sorting remains descending. `filter` creates a new array so `sort` mutates only the intermediate array without reordering the caller's input array. `map` produces fresh summary objects. Modern ECMAScript guarantees stability of `Array.prototype.sort`, so tied orders retain their relative order from the filtered array.

This is a **refactoring aimed at clarifying responsibilities** over the defined input domain. If an "improvement" ran `orders.sort(...)` before filtering, the caller's array would be mutated, breaking the contract. Using `>` instead of `>=` would drop orders matching the threshold. Adding a secondary tiebreak on `id` could reorder tied orders. All three are behavioral changes, even though the return type remains identical.

### Tests Protecting What Callers Actually Rely On

Once the contract is pinned down, tests can be written at the function's **public boundary** (illustrated with Vitest):

~~~ts
import { describe, expect, it } from "vitest";
import { listQualifiedOrders } from "./orders";

describe("listQualifiedOrders", () => {
  it("filters inclusively, sorts descending, and preserves order on ties", () => {
    const orders = [
      { id: "first", totalVnd: 500_000 },
      { id: "below", totalVnd: 499_999 },
      { id: "highest", totalVnd: 700_000 },
      { id: "second", totalVnd: 500_000 },
    ] as const;

    expect(listQualifiedOrders(orders, 500_000)).toEqual([
      { id: "highest", totalVnd: 700_000 },
      { id: "first", totalVnd: 500_000 },
      { id: "second", totalVnd: 500_000 },
    ]);
  });

  it("does not mutate input array/objects or return input references", () => {
    const order = Object.freeze({ id: "A", totalVnd: 500_000 });
    const orders = Object.freeze([order]);
    const result = listQualifiedOrders(orders, 0);

    expect(orders).toEqual([order]);
    expect(result).toEqual([{ id: "A", totalVnd: 500_000 }]);
    expect(result[0]).not.toBe(order);
  });

  it("returns empty list on empty input", () => {
    expect(listQualifiedOrders([], 0)).toEqual([]);
  });
});
~~~

These tests do not prove equivalence over all possible data, yet they check what callers rely on: threshold inclusivity, ordering, tie handling, input immutability, and output shape. For changes in real services, add **contract/integration tests** for serialization, storage state, errors, and external interactions if they belong to the contract.

## 5. Contracts Are Not Only in Functions: API and Versioning Example

Suppose a public API has this contract:

~~~http
GET /api/orders?customerId=C42

200 OK
Content-Type: application/json

{
  "orders": [
    { "id": "O100", "totalVnd": 700000 },
    { "id": "O099", "totalVnd": 500000 }
  ]
}
~~~

Looking only at controller code, one might want to "clean up" the JSON: rename `totalVnd` to `amount`, drop the wrapping `orders` field, or switch to decimal currency strings. Those changes might make sense as a **new API design**, yet they break the contract for clients consuming the endpoint. Similarly, if an error previously returned `404` and now returns `200` with an empty array, clients may stop showing the right message.

For shared APIs, evaluate compatibility across these dimensions:

- **Data and schema:** field names and requiredness, numeric/string types, date formats, `null` vs. omitted fields.
- **Query semantics:** filtering, sorting, pagination, tie-breaking, inclusive/exclusive bounds.
- **Error interactions:** HTTP status codes, business error codes, retryability semantics.
- **Side effects:** created record counts, emitted events, transactions, idempotency, cache updates.
- **Operations:** access permissions and committed latency/time limits.

When intentional changes are needed, use API versioning, transition windows, backward-compatible new fields, deprecation notices, caller migrations, or updating consumers before retiring old contracts. Those activities belong to **contract change management**, and should not be described as pure refactoring.

## 6. Design by Contract and Component Substitution

A key benefit of contracts is swapping one implementation without editing every place that uses it. For an interface, base class, or component promised to be substitutable, the practical rule is:

> A replacement component must accept at least all valid inputs promised to callers, and continue satisfying all committed results, errors, or invariants.

For instance, a `PaymentGateway` interface commits to accepting positive integers within a valid range. If a new implementation arbitrarily requires amounts above 100,000 VND, it has **strengthened preconditions** and can break callers paying smaller amounts. If it returns "success" before payment state reaches the condition promised by the interface, it may have **weakened postconditions**.

This connects to the **Liskov Substitution Principle (LSP)**: subtypes or replacement components must continue honoring the guarantees callers of the abstraction rely on. Do not apply rigid rules based solely on type names; precisely identify the abstraction's contract and supported input domain.

Particularly with **Feature Envy** or **Large Class**, moving a method to another object can shift where invariants are protected. Sometimes a *delegating method* must remain on the old API so existing callers continue working, before planning its removal if genuinely needed.

## 7. Contract Investigation Workflow Before Fixing Code Smells

### Step 1 — Identify Boundaries and Consumers

List affected public functions, APIs, events, integration classes, or data files. Find callers across the repository and external consumers if any; read specifications and existing tests. The key question is **who can observe this change?**

A simple dependency sketch:

~~~text
Web / Mobile / Batch Job
           |
       API Contract
           |
      OrderService
        /     \
  Repository  Event Publisher
       |           |
   Database    Message Consumer
~~~

A split inside `OrderService` can impact multiple boundaries: JSON structure, stored data, event emission order. Depending on the situation, no boundary can be ignored merely because edits lie inside a private function.

### Step 2 — Map Preconditions, Postconditions, and Invariants

Document success paths, failure paths, and edge cases. Check if any exist:

1. How valid and invalid inputs are defined.
2. When state mutates, and whether it rolls back on failure.
3. Whether the component mutates input objects, emits events, or calls other services.
4. Whether order, frequency, and sync/async behavior of those effects are relied upon elsewhere.
5. Whether domain invariants could break when moving logic to another class.

If documentation is lacking, **characterization tests** can capture current behavior as a baseline. Distinguish actual behavior from **intended behavior**; a test recording a bug does not make the bug a valid requirement.

### Step 3 — Form a Design Hypothesis and Seek Evidence

For example: "The order-processing Long Method combines pricing and event emission, causing shipping-fee edits to risk emitting events twice." To verify, inspect bug history, exception paths, event publisher call counts, and regression tests. Without evidence of that mechanism, revise the hypothesis before splitting.

For **Shotgun Surgery**, observing multiple files changing together is a starting point, not a conclusion. One requirement can legitimately modify an API schema, migration, and UI; verify whether **one business rule** is actually scattered in the wrong places.

### Step 4 — Choose the Smallest Refactoring That Meets the Goal

Every step should be justified in terms of the contract:

| Verified Problem | Candidate Approach | What to Protect Before/After |
| --- | --- | --- |
| Multiple independent steps bundled in a Long Method | Extract Function | Order, exceptions, return values, side effects |
| One class manages independent state groups | Extract Class, keep facade if needed | Invariants, access control, public API |
| Multiple places use the same business formula | Extract Function or centralize policy | Edge cases and legitimate consumer differences |
| Method belongs to another object's data | Move Method | Invariant owner, dependencies, old call sites |
| One change requires scattered edits due to a spread-out rule | Move policy to clear owner | Layer contracts and transition compatibility |

### Step 5 — Verify at the Boundaries and Evaluate Outcomes

Re-run behavioral, unit, integration, and appropriate contract tests; compare representative inputs before and after. Review diffs to catch changes in filter conditions, ordering, errors, nullability, transactions, or public signatures.

Metrics such as edit points per rule, duplication rate, branch complexity, coupling, regression frequency, or time to implement a change can help evaluate payoff. **Never treat reduced line counts, function counts, or higher coverage alone as proof of better design.**

When tests are missing or contracts are unclear, the priority task may be clarifying and testing the contract **before refactoring**. When bugs or business requirement changes surface, separate them into distinct changes with tests for the new behavior.

## 8. Common Pitfalls

**Keeping the signature while changing semantics.** The function still accepts and returns the same types, yet filters with a different threshold, changes sorting, or silently mutates inputs. Compilers do not catch many contract bugs of this kind.

**Assuming all internal details are arbitrary.** Rewriting a query for speed can alter result ordering if a tiebreaker is missing. Shifting when an event is emitted can make consumers read data before the transaction commits.

**Force-merging Duplicate Code despite different contracts.** Two algorithms sharing a formula today do not necessarily change together. Confirm rule ownership, change lifecycles, and valid exceptions.

**Shattering a Large Class and dropping invariants.** If inventory and reservation state must remain consistent, splitting objects and saving them separately without proper transactions/orchestration can break prior guarantees.

**Replacing errors with "safe" defaults.** Changing an explicit failure into `null`, an empty array, or `200 OK` can make callers treat failures as successes.

**Confusing green tests with complete proof.** Existing tests may miss edge cases, concurrency, external callers, or side effects. Tests produce evidence; they do not replace understanding the contract.

## 9. Scenario Exercises

### Scenario A — Query Refactoring

An API returns transaction history sorted descending by timestamp; on equal timestamps, it currently sorts ascending by transaction ID, and the mobile app relies on that ordering for pagination. The team switches to a new index and drops the transaction-ID sort criterion for speed.

**Question:** Is this a contract-preserving refactoring? What must be checked?

**Hint:** If the secondary ID sort was committed or consumers rely on it, dropping the tiebreak risks breaking pagination, causing duplicates or missing records. Check contracts, consumers, equal-timestamp data, pagination behavior, and compare before/after outputs. Performance is only one goal; ordering guarantees cannot be dropped silently.

### Scenario B — Move Method in an Inventory System

A method on `OrderService` checks sufficient stock, deducts quantity, and writes the order in one transaction. Because it accesses several `Inventory` attributes, the team proposes moving all logic into `Inventory`.

**Question:** Is the Feature Envy symptom enough to decide?

**Hint:** No. Clarify who owns inventory invariants, who orchestrates the order-level transaction, what errors return to callers, and what access rights apply. You might move invariant checks into `Inventory` while keeping transactional orchestration in the service, depending on architecture. Test success, out-of-stock, and mid-flow failures.

### Scenario C — Standardizing Errors

A service previously returned `OUT_OF_STOCK` when stock ran short. During Extract Class, the team wants to replace it with `VALIDATION_ERROR` to share one error code with other cases.

**Question:** Why can this change affect callers even though an error is still returned?

**Hint:** Callers may branch on error codes to suggest smaller quantities to users or trigger conditional retries. This is a contract change on errors. To standardize, survey consumers, update contracts, and run a separate transition plan.

## 10. Self-Check List When Reviewing Refactorings

Before accepting a change intended to address a code smell, answer:

1. **Boundaries:** Which callers can observe the change, including consumers outside the repository?
2. **Preconditions:** Is the valid input domain unchanged? Were conditions tightened or invalid-input handling altered?
3. **Postconditions:** Are outputs, ordering, exceptions, side effects, and edge cases equivalent per the contract?
4. **Invariants:** Does the new logic keep protecting state and transactions that must stay consistent?
5. **Evidence:** Are public tests, integration tests, comparison data, and change history enough to bound risk?
6. **Benefit:** Which responsibility or maintainability problem does the refactoring solve, backed by evidence rather than intuition?
7. **Scope:** If business/API behavior had to change, was it separated, documented, and tested as its own requirement?

## Key Takeaways

- **Design by Contract** clarifies preconditions, postconditions, and invariants; **caller expectations** also encompass behavioral dependencies formed in practice that must be surveyed.
- **True refactoring preserves observable behavior under the contract**, including outputs, errors, meaningful ordering, side effects, and transactions; keeping the signature alone is not enough.
- **Code smells are signals to investigate.** Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery must be evaluated by responsibilities, contracts, and how consumers co-evolve with the system.
- **Tests, specs, callers, change history, and metrics** provide evidence for selecting appropriate refactorings; do not edit code merely because it looks long, similar, or complex.
- When a change genuinely demands a **new contract**, handle it as a feature change, bug fix, or intentional compatibility migration rather than hiding it inside refactoring.
