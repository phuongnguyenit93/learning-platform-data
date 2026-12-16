# Clarify the Change, Testing, or Replacement Goal to Achieve

When a component directly depends on an SDK, database, framework, or external service, development teams often want to add interfaces, adapters, or dependency injection mechanisms. However, without clarifying the reason and the desired outcome, the team can easily add layers without solving the actual problem. They might replace a library while the business flow still depends on the old data types; write mocks for tests while critical behavior remains untested; or extract an adapter whose operational cost increases without improving changeability.

In **loose-coupling component design**, the goal is to reduce ripple effects when implementations change while keeping collaboration contracts clear. The first step of the adoption process is to express the desired outcome concretely: what needs to change, which part needs independent testing, or which component needs replacement. That outcome guides the boundaries to create and helps the team know when the work is complete.

## Why Define the Goal Before Designing

A request like "make the code more flexible" is not enough to choose a solution. It does not indicate which dependency is causing friction, which scenario needs support, or what level of independence is required. A team might respond by creating many interfaces and factories, yet developers still have to modify multiple modules when changing a provider.

Turn general wishes into observable outcomes:

| General wish | More concrete goal |
| --- | --- |
| Code is easy to change | Can replace the notification SDK without modifying order processing rules |
| Easy to test | Can test the refund policy without making network calls or creating provider accounts |
| Easy to replace the database | Can run the same contract test suite against two storage adapters while preserving committed read/write behavior |
| Reduce dependencies | Business modules do not import vendor packages or ORM entity types |
| Independent deployment | Internal implementation changes do not force compatible consumers to release at the same time |

The clearer the goal, the easier it is for the team to identify which boundaries have value. An adapter should only exist when it protects a contract or isolates a decision that is likely to change.

## Three Common Types of Goals

### 1. Implementation Change Goal

The team needs to replace a technology or provider without propagating changes into business logic. For example, an application currently uses `LegacyMailSdk` to send emails and wants to switch to a new provider due to regional limits, cost, or reliability.

Describe clearly:

- Which implementation component may change: SDK, protocol, database, framework, or remote service.
- Which parts must remain stable: business rules, input data, and results used by callers.
- Permitted scope of changes: adapter, configuration, mapping, migration, or also public contracts.
- Whether old and new versions need to run concurrently during the transition period.

Example of a sufficiently concrete goal: "Replace the email provider by implementing a new adapter for the `NotificationPort` contract; the order creation flow and notification sending policy must not be modified; the system still records delivery results and errors according to the defined internal statuses."

### 2. Independent Testing Goal

The team needs to verify logic without spinning up real infrastructure or relying on external state. For example, shipping fee calculation rules currently call a carrier API, requiring network access and account data for every test run.

Identify:

- Which rules or use cases need independent testing.
- Which inputs and results prove the rules work correctly.
- Which dependencies need fakes or stubs to control scenarios.
- Which integration behaviors still need testing against the real adapter or a test environment.

Example goal: "Can test free-shipping rules by order value and region using a fake `ShippingRatePort`; tests do not need to call the carrier API; the adapter still has its own tests to verify request and response mapping."

This goal does not mean every test must mock. Queries, transactions, serialization, and protocol behavior still need appropriate integration tests. What needs to be achieved is separating business policy testing from starting external dependencies.

### 3. Component Replacement Goal

The team needs to replace a specific component while preserving the behavior that collaborators rely on. For example, migrating from an ORM to direct SQL access or from a relational database to a document database.

State clearly:

- The current component and the target component.
- The behavior, data, and contracts that must be preserved.
- How data, state, and errors are transformed.
- How to run in parallel, shift traffic, verify results, and roll back.
- Conditions for decommissioning the old component.

Example goal: "Replace the current ORM with a new SQL adapter; domain entities do not inherit ORM classes; use cases only depend on the repository port; order data, identifiers, statuses, and concurrent update controls are preserved after migration."

## Writing Goals in a Verifiable Structure

A practical goal should describe the context, the change to achieve, what must remain stable, and acceptance evidence. You can use the following structure in design notes or tickets:

```text
Context:
What obstacle is the current dependency causing, and in what scenario?

Goal:
Which component needs to be changed, tested independently, or replaced?

What must stay stable:
Which business rules, contracts, data, or behaviors must not change?

Scope:
Which modules, processing flows, adapters, and consumers are affected?

Acceptance criteria:
What observable evidence shows the goal has been met?

Constraints and out of scope:
Which technical, operational, timeline, or compatibility conditions must be kept?
Which tasks are not part of this change?
```

You do not have to use this exact template for every small change. For a narrow adjustment, one descriptive paragraph and a few verification criteria may suffice. For high-risk storage or provider changes, data plans, rollback, and owners must be clearly documented.

## Running Example: Replacing a Shipping Fee Provider

An e-commerce application is calling a carrier's SDK directly inside `CheckoutService`:

```ts
class CheckoutService {
  async calculateDelivery(order: Order) {
    const client = new FastShipSdk(process.env.FASTSHIP_KEY!);
    const quote = await client.rates.get({
      postalCode: order.deliveryPostalCode,
      weightGrams: order.weightGrams,
    });

    return quote.totalPrice;
  }
}
```

The team wants to add a second carrier and test free-shipping rules without making network calls. If they only write "add an adapter for extensibility," the team does not yet know which contract to preserve or what to prove.

The goal is clarified as follows:

| Element | Description |
| --- | --- |
| Context | `CheckoutService` instantiates the SDK and depends on FastShip's response types |
| Goal | Allow selecting one of two carriers via their corresponding adapters |
| What must stay stable | Service selection rules, free-shipping rules, and the price output used by checkout |
| Independent testing | Test free-shipping and carrier selection rules with a fake `ShippingRatePort` |
| Scope | `CheckoutService`, shipping rate contract, two adapters, and startup configuration |
| Acceptance criteria | Checkout does not import any SDK; both adapters implement the same port; business test suite runs without network |
| Out of scope | Changing the address selection UI or rewriting the entire checkout flow |

From this goal, the team can design a small contract:

```ts
type ShippingQuoteRequest = {
  postalCode: string;
  weightGrams: number;
};

type ShippingQuote = {
  amountMinor: number;
  currency: string;
  estimatedDays: number;
};

interface ShippingRatePort {
  quote(request: ShippingQuoteRequest): Promise<ShippingQuote>;
}
```

Two adapters translate this contract to each carrier's SDK. `CheckoutService` depends on `ShippingRatePort` and receives the implementation via constructor. A fake can return deterministic prices to test free-shipping policies. The acceptance criteria can now be verified via source code, tests, and application configuration.

```mermaid
flowchart TD
    C[CheckoutService] --> P[ShippingRatePort]
    P -.-> A[FastShip Adapter]
    P -.-> B[OtherCarrier Adapter]
    A --> S[FastShip SDK]
    B --> O[Other Carrier SDK]
    T[Composition Root] -. "selects implementation" .-> P
```

What matters is that the goal determined which part needs to remain stable. If the provider later changes its response structure, the adapter transforms that structure. If the fee calculation policy changes, the business logic is updated to meet the new requirement without modifying how the SDK is called.

## Turning Goals into Acceptance Criteria

Acceptance criteria should be observable or verifiable. Avoid statements like "cleaner code" or "more maintainable" without accompanying evidence. You can use the following criterion categories:

| Category | Verification question | Example evidence |
| --- | --- | --- |
| Dependencies | Do business modules still import the SDK or ORM? | Import check, dependency graph, or module boundary check |
| Contract | Do implementations satisfy the same operations and semantics? | Contract test suite run against each adapter |
| Behavior | Do business rules remain intact across the change? | Unit tests or before/after characterization tests |
| Testability | Can dependency outcomes be controlled in tests? | Fake port allowing simulation of success, rejection, and errors |
| Compatibility | Do existing consumers continue working during transition? | Compatibility tests or phased rollout |
| Operations | Can failures be observed and recovered when the new adapter fails? | Logs, metrics, traces, rollback, or runbook |
| Data | Does migrated data preserve identifiers and invariants? | Count reconciliation, keys, checksums, and business queries |

Criteria must fit the type of goal. A change aimed solely at independent testing may not need a data migration plan. A database replacement needs data integrity checks and rollback capability. Do not apply the same heavyweight checklist to every task.

## Recording the Baseline Before Changing

To know whether the goal has been achieved, a starting point is needed. Record key evidence before making changes:

- Modules that import or instantiate external libraries.
- Use cases that directly call APIs, queries, or dependency data types.
- Main business flows and their expected outcomes.
- Existing tests, execution times, and required infrastructure dependencies.
- Error rates, latency, or operational costs if the goal relates to reliability or performance.
- How deployment, rollback, and data storage currently work.

Not every goal needs performance numbers. If the reason for change is reducing SDK coupling, evidence can be the dependency graph and business tests running without the SDK. If the reason is reducing downtime, measure deployment, traffic shift, and recovery times. Choose measurements that match the stated problem.

## Distinguishing Goals from Solutions

A common mistake is writing the solution into the goal too early, such as "create three interfaces, two factories, and one abstract base class." Those details describe an expected structure, but they do not prove what outcome users or operations teams will get.

Distinguish them:

| Statement | Type | How to evaluate |
| --- | --- | --- |
| Can replace the email SDK without modifying notification policy | Goal | Verify with a new adapter and business tests |
| Create `EmailServiceInterface` with ten methods matching the SDK | Proposed solution | Evaluate whether the contract reflects business needs |
| Can test fee calculation rules without calling an API | Goal | Run tests with a fake port and confirm zero network calls |
| Put all queries into a `BaseRepository` | Proposed solution | Check whether it creates a useful contract or just groups code |
| Preserve order identifiers and history after storage migration | Goal | Reconcile data and run behavioral tests |

An initial solution may be proposed, but treat it as a hypothesis. Only after understanding dependencies, risks, and acceptance criteria does the team decide whether a port, adapter, event, facade, or smaller change is needed.

## Defining Scope and Boundaries

A good goal also states clearly what is out of scope. Otherwise, an SDK swap can expand into rewriting modules, changing UIs, changing data models, and changing the release process. That increases risk and makes it hard to know which change produced success.

Define:

1. **Start and end points:** which flows or modules are impacted?
2. **Collaborators:** which consumers use the contract and might be affected?
3. **Compatibility:** do old versions need support during the transition period?
4. **Constraints:** which security, access, performance, latency, cost, or operational requirements must be kept?
5. **Out of scope:** which parts do not need changing this time?

Stating what is out of scope helps the team protect the primary goal and provides a basis for evaluating emerging requests. If an out-of-scope dependency is found to block acceptance criteria, update the scope and re-evaluate risk before expanding the work.

## Making Decisions Once the Goal Is Clear

Once the goal is described, the team can pick the right level of change:

| Situation | Potentially suitable approach | What to verify |
| --- | --- | --- |
| Only need to test one rule | Inject a small port or pass a dependency function | Can the fake control the outcomes needed for testing? |
| Have a volatile SDK | Adapter around the SDK and internal contract | Is the contract independent of SDK data types? |
| Entities tightly coupled to ORM | Domain entities, repository port, and mapper | Are invariants, relationships, and transactions preserved? |
| Multiple consumers need changes | Versioned API or events with compatibility rules | How do old consumers handle new data? |
| Only one stable implementation, no separate testing need | Keep current structure or create a simple boundary | Does abstraction cost exceed expected benefit? |

There is no mandatory design pattern for every case. Choose the smallest solution that satisfies acceptance criteria and allows evolution when real needs arise. If an adapter does not help achieve the defined goal, revisit the design rather than continuing to add layers.

## Checklist Before Starting Implementation

Before splitting tasks or modifying source code, check:

1. Can the team describe the current problem using a concrete scenario?
2. Does the goal belong to implementation change, independent testing, component replacement, or a combination of these?
3. What must stay unchanged: business rules, contracts, data, or behavior?
4. Are there observable acceptance criteria and a way to collect evidence?
5. Are scope, collaborators, constraints, and out-of-scope items clear?
6. Does the baseline have enough information for comparison after the change?
7. Have data, compatibility, operational, and rollback risks been identified?
8. Does the proposed solution genuinely need an abstraction, adapter, or dependency injection?

## Outcome of the Goal-Clarification Step

At the end of this step, the team should have a concise description of context and goal, what must stay stable, scope, and acceptance criteria. The document can be content in a ticket, an architecture decision note, or a change plan depending on the scale of work.

When the goal is expressed as observable outcomes, the team can design collaboration boundaries suited to actual needs, choose appropriate tests, and evaluate whether a new component truly reduces coupling. This is the foundation for applying encapsulation, Dependency Inversion, dependency injection, and boundary testing intentionally while keeping collaboration contracts clear when implementing changes.
