# Asking Questions About Responsibilities, Contracts, and Change Direction

A pull request adds order cancellation functionality. The code passes existing tests, yet the reviewer notices `OrderService` checks cancellation permissions, reads payment state, calls the refund gateway, updates inventory, changes order status, and sends an email. The PR also makes the Orders module directly import a Billing ORM entity. If the reviewer only remarks "this class is too big" or "apply Clean Architecture," the author will not know what to change and the reviewer has not yet demonstrated the risk.

A good design review asks questions about **responsibilities, contracts, and change direction**. Who owns the cancellation decision? What does the cancellation command's contract guarantee if the payment provider times out? How much of Billing's internal data does the Orders module need to know? When the refund policy changes, which components must be edited? Which tests prove order, payment, and inventory states remain consistent?

This lesson belongs to the **Review and Maintenance** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module teaches how to identify Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to detect responsibility and maintainability risks; learners verify with context, tests, and metrics, then choose appropriate refactoring techniques. The focus of this lesson is turning code review into an evidence-based design check that helps teams sustain structure across many changes without turning reviews into personal style debates.

## 1. Learning Objectives

After this lesson, you can:

1. Ask questions to determine the owner of behaviors, data, and invariants.
2. Inspect contracts of methods, modules, and APIs across inputs, outputs, errors, side effects, and guarantees.
3. Identify dependency directions that cause one module to know too many details of another.
4. Predict change scope when a policy or schema changes.
5. Distinguish code smells with practical impact from style differences or premature abstractions.
6. Provide specific review comments with context, evidence, and resolution paths.
7. Evaluate tests, observability, migrations, and compatibility of changes.
8. Identify which documentation or architecture decisions need updating for long-term maintenance.
9. Know when to request changes, when to ask questions, and when to record intentional trade-offs.

## 2. Goals of Design Review

Code review is not just checking whether code runs. For changes affecting design, reviewers need to understand:

- Does the new behavior meet requirements and preserve invariants?
- Are responsibilities placed in components with sufficient context and ownership?
- Are contracts clear enough for callers to use properly without knowing internal details?
- Do dependencies flow in a direction that keeps changes and testing manageable?
- How far will a future policy change propagate?
- Do tests and telemetry help detect errors after merge?
- Are migration, rollout, and rollback safe?

### 2.1. Reviewing Decision Quality, Not Grading Personal Taste

Two different ways of organizing code can both be valid. One team uses pure functions for policies while another uses domain services; one module uses synchronous calls in a modular monolith while another uses events for independent deployment. Reviewers should ask about consequences and guarantees rather than imposing a pattern.

### 2.2. Separating Correctness from Maintainability

A change can pass tests yet still increase coupling. Conversely, unpolished code may pose no significant risk in the current scope. Reviews should note separately:

- **Correctness:** are results, invariants, errors, and side effects right?
- **Design:** are responsibilities, contracts, and dependencies appropriate?
- **Operations:** are observability, migrations, retries, and rollbacks suitable?
- **Maintainability:** where can the next change happen, and how many components must be understood?

## 3. First Question: Who Owns the Behavior?

An owner is the component responsible for protecting a concept or invariant. The owner is not necessarily the class named after a business noun; it is the place with sufficient context and control to keep the rule true.

### 3.1. Ownership Questions

- Which component defines valid states?
- Which component is allowed to mutate state?
- Which domain does this rule belong to?
- Who is responsible when data violates an invariant?
- Do multiple callers compute the same decision themselves?
- If the policy changes, which place should be edited?

### 3.2. Example: Order Cancellation Permissions

If Orders owns the order lifecycle, Orders can decide whether an order is in a cancellable state. However, if Billing owns refund rules and captured amounts, Orders should not directly read internal payment tables to compute refundable amounts.

A reasonable boundary might be:

- Orders checks state and cancellation eligibility per contract.
- Billing evaluates how much payment can be refunded and executes the refund.
- Inventory releases reservations.
- A workflow coordinates steps and handles pending/failed states.

Exact boundaries depend on actual transactions and ownership. You do not need microservices to have clear owners; modules in the same process can still expose distinct contracts.

### 3.3. Signs of Unclear Ownership

- Multiple modules write to the same table or mutate the same state.
- Callers compute invariants themselves by reading multiple internal fields.
- A business change requires updating multiple copies of logic.
- It is unclear which module handles recovery when an operation fails.
- Tests must access private state or mock deeply to invoke a behavior.

## 4. Questions About Responsibility and Cohesion

A component has good cohesion when its internal data and behavior serve a single explainable purpose. Do not measure cohesion solely by method count or line count.

### 4.1. Useful Questions

1. Can the responsibility of the class/module be described in one specific sentence?
2. Do the methods share the same business reason to change?
3. Does one method coordinate too many owners or side effects?
4. Are dependencies used by the same group of behaviors?
5. Does changing one policy force edits to unrelated parts?
6. Is any data held solely to serve a separate group of methods?

### 4.2. Example: A Service with Two Reasons to Change

~~~ts
class OrderService {
  calculateShipping(order: Order): number {
    return order.destinationZone === "remote" ? 40_000 : 20_000;
  }

  calculateDiscount(order: Order): number {
    return order.couponCode === "WELCOME10"
      ? Math.floor(order.subtotalCents * 0.1)
      : 0;
  }
}
~~~

This snippet alone is insufficient to conclude Extract Class is required. Reviewers should check change history and ownership:

- Is discount managed by marketing and shipping by logistics?
- Do the two policies change independently?
- Do they share an invariant or pricing version?
- Do callers need one policy without the other?

If there are two independent reasons to change, separating `DiscountPolicy` and `ShippingPolicy` can reduce coupling. If they are two steps of one quote calculation that always change together, one small class may still fit.

## 5. Questions About Method and Module Contracts

A contract specifies what callers may send, what they may receive, what errors may occur, and what guarantees implementations must keep. Good contracts keep callers from needing to know how a module works internally.

### 5.1. What a Contract Should Clarify

- Valid inputs and validation.
- Outputs and the meaning of each field.
- Not-found state, business rejections, and infrastructure failures.
- Side effects that may occur.
- Ordering or atomicity guarantees.
- Idempotency and retry semantics.
- Authorization/tenant scope.
- Consistency, freshness, and version.

### 5.2. A Contract Is More Than a Function Signature

~~~ts
interface RefundService {
  refund(paymentId: string, amountCents: number): Promise<void>;
}
~~~

The signature above does not say:

- Is amount allowed to be 0?
- Can refunds be issued multiple times?
- Does a timeout mean the provider has not processed it or the outcome is unknown?
- Which errors can the caller retry?
- Is a partial refund success recorded?
- Is there an idempotency key?

A clearer contract:

~~~ts
type RefundCommand = Readonly<{
  paymentId: string;
  amountCents: number;
  currency: "VND" | "USD";
  idempotencyKey: string;
}>;

type RefundResult =
  | Readonly<{ kind: "refunded"; refundId: string }>
  | Readonly<{ kind: "rejected"; reason: "not_refundable" | "limit_exceeded" }>
  | Readonly<{ kind: "pending"; operationId: string }>;

interface RefundPort {
  execute(command: RefundCommand): Promise<RefundResult>;
}
~~~

This example clarifies business outcomes. Infrastructure errors do not necessarily have to be a result branch; they can be represented as typed errors or exceptions per system convention, but retry and timeout semantics must be documented.

## 6. Error Contracts and Side Effects

An API may return `not_found`, `rejected`, `pending`, or fail due to a dependency. Collapsing all of them into `null` or `false` forces callers to guess.

### 6.1. Questions Reviewers Should Ask

- Can callers distinguish not found from database unavailable?
- Do validation errors have stable codes for clients to handle?
- If the provider times out after performing a side effect, is the status queried again?
- Is there an idempotency key for retryable operations?
- Which side effects occur before commit?
- Is there compensation or reconciliation when a workflow completes only partially?

### 6.2. Do Not Use Ambiguous Booleans for Multiple Outcomes

~~~ts
async function cancelOrder(orderId: string): Promise<boolean> {
  return false;
}
~~~

A named result clarifies things for callers:

~~~ts
type CancelResult =
  | { kind: "cancelled" }
  | { kind: "already_cancelled" }
  | { kind: "not_found" }
  | { kind: "rejected"; reason: "already_shipped" | "payment_pending" };
~~~

There is no need to build a massive union for every internal error. Represent the distinctions that affect caller decisions.

## 7. Questions About Dependency Direction

Dependency direction shows which component knows the contracts and details of which other component. When business policies directly depend on an SDK, ORM, or internal schema, infrastructure changes can leak into policies.

### 7.1. Questions to Check

- Do domain/application policies import a specific SDK or ORM?
- Which modules know table names, enums, or internal relationships of another module?
- Does the adapter depend on the contract needed by the caller?
- Are there dependency cycles?
- Must a consumer accept a large interface when it only needs one capability?
- Are there abstractions that merely forward without adding a contract or responsibility?

### 7.2. Example: Use Case Depending on an SDK

~~~ts
import { PaymentSdk } from "vendor-payment-sdk";

class CapturePaymentUseCase {
  constructor(private readonly sdk: PaymentSdk) {}

  async execute(paymentId: string, amountCents: number): Promise<void> {
    await this.sdk.capture(paymentId, amountCents);
  }
}
~~~

If the use case only needs the capture capability, the reviewer can ask whether a small port keeps the policy independent of the SDK:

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

  execute(
    paymentId: string,
    amountCents: number,
    key: string
  ): Promise<void> {
    return this.payments.capture(paymentId, amountCents, key);
  }
}
~~~

A port is useful if it serves as the use case's contract that adapters can implement. There is no need to create an interface solely to mock a pure function or a stable value object.

## 8. Questions About Module Boundaries and Internal Data

Modules may share data via public DTO/query/command contracts, yet should not force consumers to know internal representations owned elsewhere.

### 8.1. Signs of Leaking Boundaries

- The Orders module imports Billing ORM entities.
- The Catalog module directly queries Pricing's private tables.
- Consumers directly mutate status fields that the owner must protect.
- An internal migration forces multiple unrelated modules to deploy together.
- A public API returns a full entity with many internal fields.

### 8.2. Semantic Query/Command Contracts

~~~ts
type PaymentSummary = Readonly<{
  paymentId: string;
  status: "authorized" | "captured" | "failed";
  refundableCents: number;
  currency: "VND" | "USD";
}>;

interface BillingQueries {
  summaryForOrder(orderId: string): Promise<PaymentSummary | null>;
}

interface BillingCommands {
  requestRefund(command: RefundCommand): Promise<RefundResult>;
}
~~~

Orders only sees what it needs to coordinate. Billing continues to own refund rules and payment status updates.

### 8.3. Contracts Must Also Protect Semantics

If `refundableCents` is a snapshot at query time, the contract needs to clarify freshness or version. If the amount can change right after the query, the refund command must still re-verify invariants. Queries do not replace the owner's authority.

## 9. Questions About Change Direction and Change Coupling

Change direction indicates how far a business requirement typically spreads. Reviewers can predict maintenance costs by tracing:

- Policy owner.
- Callers and consumers.
- Data model/schema.
- Event and API contracts.
- Tests and deployment dependencies.

### 9.1. Does a Policy Change Touch Unrelated Components?

For example, changing shipping calculation forces `DiscountPolicy` to change. That may indicate the two policies are coupled or share an unclear contract.

### 9.2. Many Changed Files Are Not Automatically Shotgun Surgery

An API change may require updating DTOs, mappers, client types, contract tests, and docs. Those are legitimate contract consumers. Shotgun Surgery is suspect when a policy change forces edits across multiple copies or modules knowing each other's internal details.

### 9.3. Asking About Propagation Scope

- If the policy changes, is there a single owner to update?
- Are there logic copies that must be searched manually?
- Do consumers depend on public contracts or implementation details?
- Can a schema change roll out in phases?
- Can the new field be added first, consumers migrated, and the old field removed later?

## 10. Compatibility and Versioning

Contract changes can affect consumers outside the current pull request. Reviewers need to distinguish internal changes from public API/event/schema changes.

### 10.1. Changes Usually Compatible

Depending on the contract, some changes can typically be compatible:

- Adding an optional field with a documented default.
- Adding a new endpoint without altering old endpoints.
- Adding a new event version while old consumers still receive the current version.

Yet even adding a field can break strict-schema clients or deserializers rejecting unknown fields. Check the actual contract.

### 10.2. Potentially Breaking Changes

- Removing or renaming a field.
- Changing a field's meaning or unit.
- Changing null to absent or vice versa.
- Changing error codes/statuses.
- Changing ordering or idempotency semantics.
- Narrowing enum values.
- Changing event emission timing or transaction guarantees.

### 10.3. Expand-and-Contract for Schemas

A multi-consumer migration can proceed in steps:

1. Add the new field/column while keeping the old field.
2. Deploy writers updating both or dual-reading as planned.
3. Migrate consumers to the new field.
4. Measure to confirm no consumers still read the old field.
5. Drop the old field in a subsequent release.

Do not apply this process mechanically to every migration; with small databases and synchronized consumers, a simple migration may suffice. Reviewers need to see a rollout plan proportional to risk.

## 11. Questions About Tests and Evidence

Tests must prove meaningful behaviors and contracts, not merely increase coverage.

### 11.1. Review Questions

- Do tests check affected invariants?
- Are there tests for success, rejection, and infrastructure failure?
- Are correct/incorrect side effects asserted?
- Do tests rely on deep mocks into implementation?
- Do contract tests cover key consumers?
- Are integration tests needed to verify transactions/schemas/adapters?
- Are there migration or compatibility tests when contracts change?

### 11.2. A Passing Test Can Still Be Insufficient

A test `cancelOrder_returnsTrue()` does not prove:

- Payment was refunded the right amount.
- Inventory reservation was released.
- `OrderCancelled` event was emitted only after commit.
- Retried requests do not cancel twice.
- Shipped orders are rejected.

Reviewers should request assertions on invariants and side effects, not just return values.

### 11.3. Tests Should Not Lock Implementation Details

If a Move Method refactor preserves behavior, tests should not fail solely because the method moved to another class. Test public contracts; use architecture tests when dependency direction is a rule to enforce.

## 12. Questions About Operations and Observability

Good design should help the team notice when contracts are violated in production.

Ask:

- Are dependency errors categorized and recorded?
- Is there a correlation ID linking requests with events/workers?
- Do retries have metrics and limits?
- Can pending workflows or incomplete compensations be observed?
- Do event consumers have lag, duplicate, or poison-message metrics?
- Are there dashboards or alerts for critical invariants?
- Do logs avoid sensitive data while remaining sufficient for investigation?

### 12.1. Observability Is Part of the Operational Contract

If an API returns `pending`, there must be a way to look up the operation and final status. If a workflow has compensation, we need to know which compensating actions are incomplete. If events are delivered at least once, consumers need to measure duplicate handling and processing lag.

## 13. End-to-End Review Example: Order Cancellation

Suppose a PR adds the method:

~~~ts
class OrderService {
  async cancel(orderId: string): Promise<void> {
    const order = await this.orders.find(orderId);
    if (!order) throw new Error("NOT_FOUND");
    if (order.status === "shipped") throw new Error("CANNOT_CANCEL");

    const payment = await this.billingTable.findByOrderId(orderId);
    if (payment?.status === "captured") {
      await this.paymentSdk.refund(payment.id, payment.amountCents);
    }

    await this.inventoryTable.releaseForOrder(orderId);
    await this.orders.updateStatus(orderId, "cancelled");
    await this.email.sendCancellation(order.customerEmail);
  }
}
~~~

A reviewer does not need to start by demanding a rewrite of the entire class. Ask verifiable questions step by step.

### 13.1. Responsibilities

**Question:** Does Orders own refund rules and how the payment SDK is called, or is Billing the owner?

**Evidence to check:** where payment state is defined, refund amount invariants, other callers of refund, and transaction boundaries.

**Resolution if hypothesis holds:** Orders sends a command through Billing's contract; it does not read Billing tables directly.

### 13.2. Contract and Errors

**Question:** If the provider times out after the refund succeeds, can the caller retry without refunding twice?

**Evidence to check:** idempotency key, operation state, provider response semantics, reconciliation.

**Resolution:** the refund command carries an idempotency key and returns refunded/pending/rejected; timeouts must not default to assuming no refund occurred.

### 13.3. Atomicity and Ordering

**Question:** If inventory release succeeds yet updating order status fails, how does the system recover?

**Evidence to check:** transaction boundaries, reservation state, compensation, and event ordering.

**Resolution:** define a workflow state machine or transaction if sharing a database; use compensation/outbox if crossing boundaries.

### 13.4. Dependency Direction

**Question:** Why does Orders import `billingTable` and `PaymentSdk`? Is there a public query/command contract?

**Evidence to check:** dependency graph, module API, schema owner, and callers.

**Resolution:** scope the contract to Orders' needs, keeping adapters/SDKs in the payment-owning module.

### 13.5. Tests

**Question:** Do tests prove shipped orders cannot be cancelled, refund timeouts do not create duplicates, and events are emitted only after commit?

**Evidence to check:** unit/component/integration tests, fake provider, and database transaction tests.

**Resolution:** add tests for each key invariant; there is no need to boot the full application for every policy branch.

## 14. Writing Helpful Review Comments

A good comment includes:

1. **Location and observation:** specific lines of code or behavior.
2. **Risk:** consequences if left unchanged.
3. **Question or evidence to confirm:** what is unclear?
4. **Resolution direction:** an option to consider, without imposing patterns when context is lacking.

### 14.1. Vague Comment

> This violates SOLID. Please refactor.

This comment does not state which principle, what risk, or what change is needed.

### 14.2. Actionable Comment

> `OrderService` directly reads payment status and amount from the Billing table to decide refunds. Does Billing own refund invariants? If so, Orders should invoke a query/command contract so Billing verifies amounts and idempotency itself; that way payment schema changes won't force Orders to know internal representations.

### 14.3. Comment on Side Effects

> If the provider times out after processing the refund, a retried request can currently issue the refund again. Does this contract have a stable idempotency key or operation lookup? I'd like to see a test simulating a timeout after side effect before merging.

### 14.4. Comment on Scope

> The renaming in the reporting module is unrelated to order cancellation behavior. Could this cleanup be split into a separate PR so reviewers can focus on the cancel flow's contracts and compensation?

### 14.5. Distinguishing Blockers from Suggestions

- **Blocker:** correctness, data loss, security, contract break, or unprotected invariant risk.
- **Suggestion:** readability or maintainability improvement that need not block merge if trade-offs are accepted.
- **Question:** more context needed to assess risk.

Do not use blocker labels for formatting or variable naming preferences without practical impact.

## 15. Layered Review: Behavior, Responsibility, Contract, Dependency

A review sequence that helps avoid omissions:

1. **Behavior:** what does the PR do and which invariants does it preserve?
2. **Responsibility:** is the owner right, and are there multiple reasons to change?
3. **Contract:** are inputs/outputs/errors/side effects clear?
4. **Dependency:** do imports and data respect boundaries?
5. **Change propagation:** how far will policy/schema changes spread?
6. **Tests:** what evidence protects behaviors and boundaries?
7. **Operations:** how are rollout, migration, retries, logs, and metrics handled?
8. **Scope:** is the change focused and rollback-safe?

## 16. Common Smells Through Review Questions

| Smell | Review Questions to Ask | Evidence |
| --- | --- | --- |
| **Long Method** | Which steps have separate owners, side effects, or reasons to change? | Call flow, tests, temporary variables, edit history |
| **Large Class** | Does the class hold multiple independently changing policy groups? | Constructors, dependencies, commit history |
| **Duplicate Code** | Do similar blocks share the same semantics and owner? | Copies, differing tests, bug history |
| **Feature Envy** | Who owns the data and invariants the method reads? | Getter usage, callers, domain rules |
| **Shotgun Surgery** | Does one policy change force edits in many places due to scattered logic? | Historical diffs, call-site search |
| **Data Class** | Do consumers manipulate data directly and bypass invariants? | Direct field mutation, repeated validation |
| **Inappropriate Intimacy** | Do modules know too much of each other's state/private representation? | Internal imports, ORM relations, test setup |
| **Middle Man** | Does the wrapper add a contract, policy, or side effect? | Forward-only methods, call graph |

Not every signal needs immediate fixing. Reviewers need to connect smells to PR risk or record them as owned follow-ups.

## 17. Maintaining After Merge

Reviews do not end when the PR is merged. A new contract must continue to be maintained through:

- API/module documentation and caller examples.
- Contract/architecture tests protecting dependency direction.
- Metrics for pending workflows, retries, failures, and event lag.
- Migration plans and deadlines for removing compatibility code.
- Policy and module owners.
- Procedures for handling contract violations.

### 17.1. Avoiding Documentation Drift from Code

When changing fields, error codes, event schemas, or semantics, update documentation in the same change or create an explicitly owned task. Outdated documentation can be worse than none because consumers rely on guarantees that are no longer true.

### 17.2. Recording Decisions with Trade-Offs

Not every decision has a single optimal option. For instance, a team may accept eventual consistency to lower latency, or keep an old adapter for one extra release for a safe rollout. Briefly document:

- Context and constraints.
- Chosen option.
- Alternatives considered.
- Accepted risks.
- Signals that will trigger revisiting.

There is no need for an ADR on every small refactor; document decisions when they affect multiple consumers, operations, or the roadmap.

## 18. Using Change History and Metrics to Check Design

These signals can help the team revisit boundaries:

| Evidence | Possible Indication | Next Question |
| --- | --- | --- |
| A class changes frequently for different requesting groups | Divergent Change | Are there separate policy owners? |
| One policy change edits many modules containing similar logic | Shotgun Surgery/Duplicate Code | Is there a shared rule owner? |
| Multiple consumers import internal entities | Boundary leakage | What public contract should be published? |
| Increasing dependency cycles | Unclear dependency direction | Can a port be extracted or ownership moved? |
| Tests mock deeply and break easily on refactor | Unclear contract or implementation coupling | Can tests run through behavioral boundaries? |
| Regressions recur on the same invariant | Insufficient tests/ownership | Who must protect the invariant? |
| Rollouts require deploying multiple modules together | Compatibility coupling | Can expand-and-contract be used? |
| Rising pending workflows or retries | Poorly observed side effects/contracts | Are idempotency, reconciliation, or alerts needed? |

### 18.1. Reading Metrics in Context

Dependency count, method count, fan-out, or line count are not standalone optimization goals. A module with many consumers may be a core public capability. A class with many methods may protect a cohesive aggregate. Metrics serve to locate areas to investigate, followed by inspecting behavior and history.

### 18.2. Comparing Before/After for the Same Change Type

If the goal is to reduce how many modules change when a policy changes, track similar policy changes before and after. If the goal is improving test feedback, measure unit suites and integration suites separately. Avoid drawing conclusions from an unrepresentative PR.

## 19. Handling Disagreements in Review

When reviewer and author disagree, return to hypotheses:

1. The author explains why the behavior is placed in its current location.
2. The reviewer states the observed risk and evidence.
3. Both identify what can be checked via tests or change history.
4. If multiple valid options exist, document the trade-offs.
5. If facts are insufficient, pick the smaller change or create an owned follow-up.

### 19.1. Ask Instead of Judging

Instead of "this is Feature Envy," ask "does Payment own this invariant, and are other callers calculating it the same way?" Concrete questions give authors a chance to supply context and give reviewers something to verify.

### 19.2. Do Not Prolong Style Debates

Use formatters, linters, and automated conventions for machine-checkable rules. Spend review time on correctness, ownership, contracts, dependencies, and change risk.

## 20. Sample Checklist: Reviewing an API Change

Suppose a PR adds `POST /orders/{id}/cancel`.

| Category | Questions to Answer |
| --- | --- |
| Behavior | Which order states can be cancelled? What if already shipped? |
| Ownership | Orders decides state; Billing owns refunds; Inventory owns reservations? |
| Contract | How do responses distinguish cancelled, pending, rejected, and not found? |
| Idempotency | Does resending the same request trigger duplicate refunds or events? |
| Dependency | Does Orders import Billing schemas/SDKs? |
| Atomicity | Do order status and outbox commit together? |
| Failure | If provider times out or inventory release fails, what state is the workflow in? |
| Compatibility | How do existing clients handle the new response? |
| Tests | Are shipped orders, provider timeouts, duplicate requests, and outbox retries tested? |
| Operations | Are there metrics for pending cancellations, refund failures, and compensation lag? |
| Rollout | Are feature flags, migrations, or staged deployments needed? |

If answers are unclear, the reviewer may request contracts or tests before merge. Not all logic must sit in a single PR if it can be split into safe steps.

## 21. Practice Scenarios and Solution Hints

### Exercise 1. A Class with Many Methods

`CustomerService` has 28 methods, yet all protect the same customer profile invariant.

**Hint:** Method count does not prove Large Class. Check reasons to change, dependencies, and cohesion. If methods share one owner, it can remain one class.

### Exercise 2. A Method Reading Deeply into Another Module's Data

`OrderService` reads payment attempts, fees, and capture history to calculate refunds.

**Hint:** Ask whether Billing owns the refund invariant. Check transactions, callers, and freshness. A Billing query/command contract can replace reading internal entities or tables.

### Exercise 3. Many Files Changed in One PR

Adding a `currency` field requires editing API schema, DTOs, mappers, client types, tests, and docs.

**Hint:** This may be a legitimate contract update, not automatically Shotgun Surgery. Review compatibility and rollout.

### Exercise 4. Duplicate Code That Looks Alike

Two functions both subtract a fee from an amount, yet one uses the fee snapshot at invoice time while the other uses the current fee.

**Hint:** Semantics differ, so do not merge mechanically. Clarify the name and contract of each policy; share primitives only when the logic is genuinely identical.

### Exercise 5. API Returning Boolean

`cancelOrder()` returns `false` for not found, already shipped, and provider unavailable.

**Hint:** Callers need to distinguish outcomes to decide responses/retries. Propose a result type or typed errors with clear semantics; do not build unions for internal errors callers do not need.

### Exercise 6. Module Importing an ORM Entity

Catalog imports Pricing's `Product` ORM entity and reads all fields directly.

**Hint:** Identify which data the consumer actually needs. Expose a minimal DTO/query contract; keep schemas and invariants under Pricing's ownership.

### Exercise 7. Payment Retry Without a Key

Requests time out, clients retry, and two charges may occur.

**Hint:** Ask about provider semantics, idempotency keys, and reconciliation. Add tests for timeout after side effect and duplicate requests.

### Exercise 8. Review Comment Only Says "Violates SOLID"

The author asks what to fix, yet the reviewer gave no examples.

**Hint:** Rewrite the comment with location, behavior, risk, ownership/contract questions, and evidence to check. If lacking evidence, ask questions rather than concluding.

### Exercise 9. Test Only Asserts HTTP 200

The cancel endpoint returns 200, yet tests do not check refund, inventory, or events.

**Hint:** Add assertions for invariants and side effects: exactly-once refund, reservation release, event emitted only post-commit; add failure branches.

### Exercise 10. Eventual Consistency Decision

The team chooses to publish an event to update a read model after order commit. Consumers may lag by a few seconds.

**Hint:** Review freshness contracts, pending states, event versions/ordering, duplicate handling, retries, and lag metrics. Document trade-offs and how consumers handle stale data.

## 22. Review Checklist for Responsibilities, Contracts, and Change Direction

Before approving a design-impacting change, ask:

1. Which owner does the new behavior belong to, and does that owner control the invariants?
2. Does the class/module have one explainable purpose with related reasons to change?
3. Does the contract clarify inputs, outputs, errors, side effects, and guarantees?
4. Do callers have to know internal schema, SDK, or state details?
5. Do dependencies have a clear direction and avoid cycles?
6. Does a policy change propagate to unrelated components?
7. Are API/schema/event changes compatible with existing consumers?
8. Do tests protect key behaviors, failure paths, and side effects?
9. Are there metrics/logs for operations and troubleshooting?
10. Are migration, rollout, rollback, and compatibility windows appropriate?
11. Do review comments specify location, risk, and verification steps?
12. Should docs/ADRs/owners be updated to sustain the contract?

## 23. Summary

Good design review asks about **responsibilities, contracts, and change direction**. Reviewers need to identify who owns behaviors and invariants, what callers are promised, which way dependencies point, and how far a policy change propagates. Tests, change history, dependency graphs, and metrics provide evidence to confirm or refute code smell hypotheses.

A useful review comment describes location, risk, and what to verify; it does not just label Long Method, Large Class, or Feature Envy. When changing public contracts, examine compatibility, migrations, and consumers. When changing workflows, examine side effects, idempotency, retries, and observability. After merge, continue maintaining tests, documentation, and operational signals so contracts do not drift.

The goal is not to make every class fit one mold. The goal is for the next maintainer to understand **who is responsible, what guarantees can be relied upon, and where to make edits when business rules change**. That is the foundation of long-term maintainability.
