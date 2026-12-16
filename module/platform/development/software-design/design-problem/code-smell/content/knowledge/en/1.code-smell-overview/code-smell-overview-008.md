# Distinguishing Refactoring, Bug Fixing, Optimization, and Requirement Changes

When improving software, four activities—**refactoring**, **bug fixing**, **optimization**, and **requirement changes**—can all make the same piece of code look different. However, each activity has a distinct **change target** and **success criterion**. Distinguishing them helps developers choose the right tests, bound the scope of edits, explain changes clearly to reviewers, and deploy safely.

In the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module, identifying code smells such as *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy*, and *Shotgun Surgery* is the step of detecting responsibility and maintainability risks. A code smell is usually a **signal to investigate**, not automatic proof that the program is wrong. Therefore, before deciding to refactor, inspect context, current behavior, requirements, tests, and relevant metrics.

## 1. Four Types of Changes Answer Four Questions

| Activity | Primary question | What is expected to change | Verification criteria |
| --- | --- | --- | --- |
| **Refactoring** | How can code be made easier to understand, modify, and less coupled? | Internal structure: naming, function/class division, responsibility allocation, dependencies... | Observable behavior within committed scope stays equivalent; code is more maintainable. |
| **Bug fixing** | Why is the software doing something wrong relative to requirements? | Incorrect behavior in one or more cases | Tests expressing existing requirements move from failing to passing; other valid behaviors remain intact. |
| **Optimization** | Can less time or fewer resources achieve the same result? | Algorithm, data structures, queries, memory, caching, execution strategy... | Business outputs remain equivalent per contract; performance or resource metrics improve under representative load. |
| **Requirement change** | Which new rule or need must the product satisfy? | Expected functional/business contract | New acceptance criteria are met; impacts on users, APIs, and data are handled. |

These categories **can overlap**. For example, replacing a linear search with a lookup table both restructures code and improves speed. Classify by **intent, contract, and acceptance evidence**, rather than merely looking at diff syntax.

### Understanding "No Behavior Change" in Refactoring

Refactoring preserves **observable behavior** within the defined contract. Behavior can include:

- Return values, data types, result ordering, and rounding rules.
- Thrown errors/exceptions, HTTP status codes, and boundary cases.
- Side effects: database writes, emitted events, sent emails, state mutations.
- Caller compatibility, committed operation order, public data formats.

Not every internal detail is part of the contract. For instance, renaming a local variable does not affect users. Conversely, changing an API error format can break client applications even when the core calculation returns the same value. Execution time is usually not a functional value, yet if deadlines, SLAs/SLOs, or time-dependent correctness are committed, timing changes must also be verified.

**Key point:** existing tests only prove the cases they cover. "All tests are green" is useful evidence, yet insufficient to conclude all behavior is preserved.

## 2. End-to-End Scenario: Calculating Delivery Fees

Suppose an e-commerce system has a **previously approved rule**:

- Express delivery always costs 50,000 VND.
- Standard delivery costs 30,000 VND; orders with a value **of 500,000 VND or more** get free shipping.
- Input amounts are integer Vietnamese dong, already validated in the calling layer.

Running TypeScript code:

```ts
type DeliveryMode = "standard" | "express";

function shippingFee(totalVnd: number, mode: DeliveryMode): number {
  if (mode === "express") return 50_000;
  if (totalVnd > 500_000) return 0;
  return 30_000;
}
```

The condition `totalVnd > 500_000` has a boundary bug: an order of **exactly 500,000 VND** gets charged a fee, violating the rule **500,000 VND or more**. This is a helpful example because the same code snippet can be the target of several different change types.

### 2.1. Refactoring: Clarifying Code While Keeping Current Execution

Suppose the immediate goal is only eliminating *magic numbers* and clarifying the condition's meaning. A refactoring step could be:

```ts
const FREE_SHIPPING_THRESHOLD_VND = 500_000;
const STANDARD_FEE_VND = 30_000;
const EXPRESS_FEE_VND = 50_000;

function shippingFee(totalVnd: number, mode: DeliveryMode): number {
  if (mode === "express") return EXPRESS_FEE_VND;

  const qualifiesForFreeShipping =
    totalVnd > FREE_SHIPPING_THRESHOLD_VND;

  return qualifiesForFreeShipping ? 0 : STANDARD_FEE_VND;
}
```

The function is easier to read; business numbers have names. **The comparison operator remains `>`**, because this step only changes internal structure. For input `(500_000, "standard")`, both the old version and the refactored version return **30,000 VND**.

Keeping a known bug intact may sound counterintuitive, yet it separates **two independent changes**: improving structure and fixing the pricing rule. In practice both can be done in one task sequence, though steps/commits and tests should stay separated for easier verification, especially on critical business paths. If a bug is causing severe damage, prioritize fixing the bug first rather than delaying to refactor.

Characteristic tests for the refactoring step verify equivalence of current behavior, including boundary cases:

```ts
// Test characterizing current behavior, not asserting it matches business rules.
expect(shippingFee(499_999, "standard")).toBe(30_000);
expect(shippingFee(500_000, "standard")).toBe(30_000);
expect(shippingFee(500_001, "standard")).toBe(0);
expect(shippingFee(500_000, "express")).toBe(50_000);
```

These are **characterization tests**: recording what the program *currently does* as a guardrail while restructuring. They differ from tests verifying what the program *must do* per business specs. Never treat an expectation in a characterization test as permanently valid policy.

### 2.2. Bug Fixing: Correcting Wrong Output Against Existing Requirements

Because the previously active regulation grants free shipping for orders **from 500,000 VND**, fix the condition:

```diff
- totalVnd > FREE_SHIPPING_THRESHOLD_VND
+ totalVnd >= FREE_SHIPPING_THRESHOLD_VND
```

Business tests must explicitly specify the buggy case:

```ts
expect(shippingFee(499_999, "standard")).toBe(30_000);
expect(shippingFee(500_000, "standard")).toBe(0); // Correct value per existing regulation
expect(shippingFee(500_001, "standard")).toBe(0);
expect(shippingFee(500_000, "express")).toBe(50_000);
```

Here, changing from 30,000 VND to 0 VND at the 500,000 VND mark is **intentional**. Calling this step alone "refactoring" would be inaccurate. The characterization test capturing buggy behavior in step 2.1 must be **replaced or updated** with the spec-compliant test; do not maintain two contradictory expectations simultaneously.

Without documentation or a business owner confirming the 500,000 VND mark, do not rush to label this a bug. Perhaps the code matched the old policy, while wanting free shipping starting at 500,000 VND is a **new requirement**. The boundary between bug and requirement change is decided by **the contract active at the relevant time**, not merely the programmer's opinion.

### 2.3. Requirement Change: Policy Changes per New Decision

Suppose after the bug is fixed, the business team approves a policy that **starting from a new effective date, standard delivery is free only for orders of 600,000 VND or more**. Then update:

```ts
const FREE_SHIPPING_THRESHOLD_VND = 600_000;
```

Editing this constant, though tiny in line count, is a **requirement change**: a 550,000 VND standard order previously qualified for free shipping and now must pay 30,000 VND. Confirm the effective date, handling of already-created orders, pricing shown to users, and related systems (checkout, invoicing, notifications). Diff size does not reflect the magnitude of a business change.

Comparing versions:

| Input | Original code | After refactoring | After bug fix per 500,000 VND policy | After new 600,000 VND requirement |
| --- | ---: | ---: | ---: | ---: |
| Standard, 499,999 VND | 30,000 VND | 30,000 VND | 30,000 VND | 30,000 VND |
| Standard, 500,000 VND | 30,000 VND | 30,000 VND | **0 VND** | 30,000 VND |
| Standard, 550,000 VND | 0 VND | 0 VND | 0 VND | **30,000 VND** |
| Standard, 600,000 VND | 0 VND | 0 VND | 0 VND | 0 VND |
| Express, 500,000 VND | 50,000 VND | 50,000 VND | 50,000 VND | 50,000 VND |

The table shows clearly: **refactoring** keeps observed results unchanged; **bug fixing** corrects wrong output against the old rule; **requirement change** alters the accepted rule itself. Values in the table apply solely to the assumed data of this example.

## 3. Optimization: Preserve Results, Measure Resource Consumption

Optimization usually aims to cut response time, CPU, query count, bandwidth, or memory usage. For example, when joining many orders with customers, the following code may scan the customer array repeatedly:

```ts
interface Customer {
  id: string;
  name: string;
}

interface Order {
  id: string;
  customerId: string;
}

const rows = orders.map((order: Order) => ({
  orderId: order.id,
  customer: customers.find((c: Customer) => c.id === order.customerId),
}));
```

With `n` orders and `m` customers, linear lookup has worst-case time cost roughly **O(n × m)**. If customer data stays unchanged during processing, an index can be built:

```ts
const customerById = new Map<string, Customer>();

for (const customer of customers) {
  // Keep the first entry, matching Array.find when ids collide.
  if (!customerById.has(customer.id)) {
    customerById.set(customer.id, customer);
  }
}

const rows = orders.map((order: Order) => ({
  orderId: order.id,
  customer: customerById.get(order.customerId),
}));
```

Looking up via `Map` averages near O(1); total processing averages near **O(n + m)**, trading **O(m)** extra memory. Actual improvement depends on data size and runtime environment; for tiny datasets, index setup cost can outweigh the gain.

This is **optimization** when motivated by removing a measurable bottleneck. Verify:

- Records with a missing `customerId` still receive `undefined` as before.
- If `id` values duplicate, `Array.find` picks the **first** element; thus do not build the `Map` by overwriting with the last entry if preserving exact behavior.
- Is the customer list stable throughout processing? A one-time index can yield different results if data mutates between lookups.
- Benchmark with realistic datasets, sizes, key distributions, and load; measure latency (e.g., p50/p95), CPU, memory, control warm-up runs, and repeat measurements.

Some optimizations—such as caching, parallel execution, or batching queries—can also change data freshness, execution order, error reporting, or consistency. If any of those change, document them as separate contract/risk adjustments and verify them, rather than assuming "faster" means "same behavior."

## 4. Connection to Code Smells: Signs Do Not Determine Change Intent

A code smell is an invitation to **ask design questions**, not an automatic label for a bug or a mandate to rewrite. For example:

| Observed smell | Risk to investigate | Suitable refactoring direction | When does the issue belong to another category? |
| --- | --- | --- | --- |
| **Long Method** | Function holds many steps, hard to read and test branches | *Extract Function*, split into steps with business meaning | If a condition inside returns wrong output vs. spec, a **bug fix** is needed. |
| **Large Class** | Multiple responsibilities; changing one feature affects others | *Extract Class*, *Move Method*, establish responsibility boundaries | Adding a new processing flow is a **requirement change**, even if it extends the class. |
| **Duplicate Code** | Same logic copied, risk of divergent edits across places | Extract shared logic if branches truly share the same rule | If two places intentionally follow different policies, mechanical merging introduces a **bug**. |
| **Feature Envy** | Method reads another object's data excessively; responsibility may be misplaced | *Move Method* after checking invariants and data ownership | If moving logic to a service increases remote calls, a **performance** issue may arise. |
| **Shotgun Surgery** | One small change requires editing many files/classes | Consolidate rules, use configuration points or proper abstractions | Changing shipping policy across systems remains a **requirement change**, even if refactoring shrinks future edit scope. |

Never apply a technique simply upon spotting a smell's name. For instance, two syntactically similar blocks with different business meanings may not belong together; a *Large Class* can be a sensible boundary if it genuinely carries one unified responsibility.

### How to Verify Whether a Smell Deserves Priority

Combine multiple forms of evidence:

1. **Change context:** bug-fix history, areas frequently edited together, number of people or teams responsible.
2. **Understandability and isolation:** can the function/class responsibility be explained in one sentence; is testing one rule in isolation hard?
3. **Safety:** are there tests for main flows, boundaries, side effects, and critical integrations?
4. **Supporting metrics:** branch complexity, method length, cohesion/coupling, number of files modified for one change; avoid using a mechanical threshold as a verdict.
5. **Expected benefit:** will refactoring make upcoming changes less risky and less effortful relative to current edit cost?

For example, a 90-line method with few branches handling a clear pipeline may be less harmful than a 35-line method packed with overlapping business conditions. Metrics are clues for investigation; final decisions must rest on how the system operates and evolves.

## 5. Classify Properly Before Editing: Decision Workflow

When given a request like "this part is hard to maintain, clean it up while fixing it," follow these steps:

**Step 1 — State the problem with a concrete scenario.** For instance: "On a 500,000 VND standard order, the system charges 30,000 VND whereas the active policy states free shipping." This statement is far more testable than "shipping function is wrong."

**Step 2 — Determine the contract and effective timing.** Read acceptance criteria, business docs, API contracts, performance commitments; compare against production behavior and consult domain owners on conflicts. Current behavior and contract-mandated behavior are **two separate pieces of information**.

**Step 3 — Select the primary goal of each change.**

- Wanting to improve structure while keeping system behavior unchanged: **refactoring**.
- Current behavior violates an already active rule: **bug fixing**.
- Output satisfies the contract yet resource cost exceeds targets: **optimization**.
- Expected rules or product capabilities were newly decided to change: **requirement change**.

**Step 4 — Pick the matching evidence set.**

| Change type | Tests/evidence needed before and after | Risks to watch |
| --- | --- | --- |
| Refactoring | Characterization tests, unit/integration tests, output & side-effect comparison, regression tests | Unintended behavior change from splitting functions, reordering, or moving responsibilities |
| Bug fixing | Reproduction test per spec **red first**, green after; adjacent case tests | Overly broad fix, treating symptoms without addressing root cause |
| Optimization | Performance baseline, output equivalence tests, repeatable benchmarks, memory/resource tracking | Improving synthetic cases while worsening real load; differences from caching, concurrency, or ordering |
| Requirement change | New acceptance criteria, new business tests, compatibility tests, and rollout plan | Users or integrating systems relying on the old policy |

**Step 5 — Bound changes into reviewable parts.** In the shipping scenario: add the bug-reproducing test; change `>` to `>=`; then name constants or extract methods if needed. If refactoring first, separate the behavior-preserving commit with tests from the bug-fix commit. Order depends on actual urgency and risk.

**Step 6 — Verify the right kind of outcome.** For refactoring, verify equivalence and impact on design quality; for bug fix, verify the old rule holds properly; for optimization, compare metrics to baseline; for new requirements, check acceptance criteria and staged rollout readiness.

**Step 7 — State clearly in change descriptions.** A review-friendly PR states the problem, before/after behavior, affected scope, tests, and measurements (if any). When a PR spans multiple activities, list each goal separately so reviewers do not mistake a business change for "just refactoring."

### How to Read a Diff Suspected of Multiple Goals

Ask sequentially:

1. **In which cases do outputs or side effects change?** If any, describe those cases.
2. **Did the old contract already require the new output?** If yes and it previously failed, that is a bug fix. If the contract also changed, that is a requirement change.
3. **If functionality did not change, is the goal measurable performance gain?** If yes, evaluate as optimization.
4. **Did internal structure improve while the contract stayed intact?** If yes, that portion is refactoring.

These questions aid communication and review, not mutually exclusive silos: a single diff can answer multiple questions at once.

## 6. Commonly Confused Cases

**"Rename a function and fix a condition at the same time."** Renaming is refactoring; changing a condition's output to match an existing rule is a bug fix. Living in the same commit does not turn both into refactoring.

**"Merge two Duplicate Code blocks where one uses a different threshold."** If the difference reflects two valid policies, merging onto a single threshold breaks valid behavior. Model the difference—such as a parameter or two distinct policies—before extracting what is truly shared.

**"Swap the algorithm while results stay correct."** If the goal is cutting latency/queries, it is primarily optimization. If the goal is separating responsibilities for readability and speedup is a side effect, it can be described as refactoring with measured performance impact.

**"Remove logs to go faster."** If logs are uncommitted internal details, it may be optimization. If logs serve auditing, alerting, fraud detection, or observability contracts, removing them is a behavior change requiring approval.

**"Old tests pass yet customers report wrong results."** Passing tests reflect written coverage and expectations. Re-check specs, data, environment, and edge cases; never use green tests as final proof of no bugs.

**"Small edit changing just one constant."** If the constant defines business policy, it can be a high-impact requirement change. If it fixes a misimplemented value against old policy, it can be a bug fix. If it tunes batch size to reduce load without changing contracts, it can be optimization.

**"Change database schema and migrate data."** Splitting tables or altering relations can serve refactoring, yet migrations must preserve data invariants and compatibility for running versions. Adding newly required fields also introduces a requirement change.

## 7. Practice Self-Classification

Label the primary intent and justify with **evidence**:

| Scenario | Appropriate classification | Why? |
| --- | --- | --- |
| Naming shipping fee constants and extracting calculation into a small function, results unchanged | **Refactoring** | Only improves readability/maintainability; equivalence tests apply. |
| Changing `> 500_000` to `>= 500_000` because existing documentation specifies "from 500,000 VND" | **Bug fixing** | Fixes wrong boundary output relative to the active contract. |
| Indexing customers to replace thousands of `Array.find` calls while preserving output | **Optimization** | Goal is reducing computational cost; requires benchmarks and equivalence tests. |
| Next month, free standard shipping moves from 500,000 VND to 600,000 VND | **Requirement change** | Business contract is intentionally updated. |
| Splitting payment-processing class due to *Large Class* while fixing a refund bug | **Mixed: refactoring + bug fixing** | Part reorganizes responsibilities, part alters previously buggy output. |
| Changing API response from a list to pagination to support a new requirement | **Requirement change**, possibly paired with optimization | Callers must handle a new contract even if the system gets faster. |

### Thought Exercise

A team spots *Shotgun Surgery*: changing the free-shipping threshold requires editing checkout, confirmation emails, and reports. They propose moving the policy into a single shared config source while simultaneously raising the threshold from 500,000 VND to 600,000 VND.

**Question:** Which types of changes does this work contain? Where should minimum tests focus?

**Suggested answer:** Centralizing the policy into one source is refactoring to reduce edit points; changing the threshold is a requirement change. Test 499,999 VND, 500,000 VND, 550,000 VND, 600,000 VND, delivery modes, all channels using the same policy, effective dates, and orders created before/after cutover. If email previously displayed a different fee than checkout, that is also bug fixing requiring its own reproduction test.

## 8. Takeaways When Studying Code Smells

- **Smells only signal design risks**: Long Method, Large Class, or Duplicate Code do not suffice to conclude business changes are needed or bugs exist.
- **Refactoring's key invariant is committed behavior**; behavior-preserving tests must cover boundary cases and relevant side effects.
- **Bug fixes close gaps between actual behavior and existing contracts**; **requirement changes alter the expected contract itself**. Know which requirement is active and since when.
- **Optimization requires measurement and weighing trade-offs**, especially when adding caches, indexes, or parallel execution.
- **Separating intent and evidence per change** clarifies reviews, testing, rollbacks, and incident tracing. Never refactor by formula simply because a metric or smell name shows up.

When facing smelly code, start with two questions: **"What is the system currently doing, and what does the contract require it to do?"** Only then decide whether to preserve behavior to refactor, fix a deviation, measure a bottleneck, or implement a new requirement.
