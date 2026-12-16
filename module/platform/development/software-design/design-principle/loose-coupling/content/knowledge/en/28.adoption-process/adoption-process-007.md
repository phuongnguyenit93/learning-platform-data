# Testing Change Scenarios and Observing Impact Scope

## Lesson Objectives

A design that looks loosely coupled on a class or package diagram is not guaranteed to be easy to change in practice. An interface can hide direct dependencies while contract changes still force dozens of consumers to update. A module may not import another module yet still share a schema, mutable state, or processing order. To evaluate whether a boundary truly protects the system, pose likely changes and observe the resulting impact scope.

Change scenarios turn a claim like "this module is independent" into a testable hypothesis: if we swap the database adapter, which parts need editing? If we change a pricing rule, which consumers must update? If we alter an event schema, which producers and consumers are affected? The outcome reveals which dependencies are intentional and which are spreading unexpectedly.

In Loose Coupling design, the goal is to reduce ripple effects when implementations change while keeping collaboration contracts clear. After this lesson, you can:

- Construct change scenarios grounded in real risks and common business/implementation changes.
- Predict impact scope before editing code.
- Track direct, indirect, data, state, temporal, and runtime dependencies.
- Execute controlled changes on a branch or test fixture.
- Observe affected files/classes/modules, tests, APIs, events, data, and operations.
- Distinguish necessary impacts from unexpected impacts.
- Re-evaluate boundaries and select improvements based on evidence.

## 1. Why Test Change Scenarios?

Code reviews typically examine a specific diff. Yet boundary quality shows more clearly when asking how the system reacts to different kinds of change. A small implementation tweak can produce a wide diff if many components know internal details. Conversely, a business change may legitimately touch multiple modules because they jointly enforce one invariant.

Change scenarios help answer:

- Does changing one component force unrelated consumers to edit code?
- Is the public contract stable enough to swap implementations?
- Do hidden dependencies through data, events, shared state, or configuration surface?
- Which tests detect real impact, and which tests depend too deeply on internal details?
- Can changes roll out incrementally while keeping the system running?

### 1.1. Distinguish Prediction from Observation

Before making changes, write down the expected scope. Only afterward inspect diffs, test failures, and runtime behavior. Looking only at results after editing tempts teams to rationalize whatever impact occurred.

Example:

> Hypothesis: replacing the JDBC adapter with a JPA adapter affects only the infrastructure module and composition root. Application use cases, domain models, and APIs need no edits because `OrderStore` preserves semantics.

Afterward, if controllers, domain entities, or multiple business tests require edits, that is evidence the boundary has not fully hidden persistence details or tests are coupled to implementation.

### 1.2. Impact Scope Is More Than Changed File Count

A change can touch very few files yet have broad impact—for instance, altering the meaning of an event field so consumers misinterpret it while still compiling. Conversely, a refactor can touch many files while keeping contracts and behavior unchanged.

Observe across multiple layers:

- source files, classes, packages, and modules;
- public APIs, method signatures, and dependency graphs;
- database schemas, DTOs, event schemas, and message metadata;
- unit, contract, architecture, integration, and end-to-end tests;
- runtime latency, error rates, queue lag, and business state;
- deployment, configuration, ownership, and operational procedures.

## 2. Building a Verifiable Change Scenario

A good scenario describes a specific change with a clear reason and evaluation criteria. Avoid vague scenarios like "what if the system changes?"

### 2.1. Scenario Description Template

| Element | Question to answer |
|---|---|
| Trigger | What changes? For example, changing database, provider, policy, or schema |
| Origin | Which module, contract, or external system does the change start in? |
| Expected impact | Which components are predicted to change? |
| Protected boundary | Which components should stay untouched? |
| Observable evidence | Which diffs, tests, traces, metrics, or states prove the impact? |
| Acceptance criteria | What condition shows the boundary works properly? |
| Risk | If the prediction is wrong, what could the consequences be? |

### 2.2. Complete Scenario Example

```text
Scenario: Replace payment provider
Trigger: Switch from Provider A to Provider B
Origin: Payment infrastructure adapter
Expected impact: Adapter, configuration, and adapter contract tests
Protected boundary: Checkout use case, Order domain, public API
Evidence: Git diff, architecture tests, unit tests, provider contract tests
Acceptance: CheckoutService does not import SDK and does not change when swapping providers
Risk: Differences in error/timeout semantics or unreconciled transaction states
```

This scenario does not assume the new provider behaves identically to the old one. It requires the adapter to map the new provider's semantics onto the agreed application contract while verifying meaningful differences.

### 2.3. Choose Scenarios from Real Risks

Prioritize changes that historically required heavy effort or are likely to happen:

- changing database, ORM, filesystem, or external SDK;
- changing tax, pricing, fee, expiration, or access policies;
- adding a new event consumer;
- changing DTO/API/event fields or versions;
- splitting or merging modules;
- changing processing order or switching synchronous calls to asynchronous;
- changing clock, timezone, business calendar, or scheduler;
- changing configuration, authentication, or resource lifecycle.

You do not need to test every scenario. Pick a small set covering critical boundaries and high risks.

## 3. Predict Impact Scope Before Editing

Before generating a diff, trace paths from the change origin to consumers. Distinguish direct dependencies from indirect dependencies and runtime-only dependencies.

### 3.1. Direct Dependencies

These are relationships visible in source or build graphs:

- imports or type references;
- fields, constructor parameters, method arguments, or return types;
- method calls, inheritance, or annotations;
- module dependencies in Maven/Gradle;
- packages exported or opened via module systems.

These relationships help predict compile impact. However, they do not cover runtime configuration, reflection, message subscriptions, or schema contracts.

### 3.2. Indirect Dependencies

A module may not import another module yet still be affected through:

- shared DTOs or database tables;
- event/message schemas;
- common configuration keys;
- shared mutable state or caches;
- processing order rules;
- external side effects;
- data produced by another producer version.

Map both structural relationships and collaboration relationships. A dependency graph built solely from imports can miss these links.

### 3.3. Stratify the Impact Radius

| Impact layer | Scope | Example |
|---|---|---|
| Local | One method/class | Changing a private algorithm without changing contract |
| Module | Multiple classes in one module | Swapping internal repository implementation |
| Contract | Consumers of API/port/event | Changing `PaymentPort` signature |
| Data | Producers, consumers, and stored data | Changing semantics of `expires_at` column |
| Runtime | Integrated processes/systems | Changing timeout or retry policies |
| Operational | Deployment, alerts, runbooks, ownership | Extracting a worker into a separate service |

Impact radius does not always scale linearly with module count. A contract change may touch few modules yet carry high risk if one module handles critical transactions.

## 4. Distinguish Implementation Changes from Contract Changes

This is one of the highest-value scenarios for evaluating loose coupling.

### 4.1. Change Implementation, Preserve Contract

Suppose the application depends on a port:

```java
public interface OrderStore {
    void save(Order order);
    Optional<Order> find(OrderId id);
}
```

You can replace `JdbcOrderStore` with `JpaOrderStore` provided both preserve semantics:

- saving accurate order state;
- appropriate transaction boundaries;
- consistent error mapping;
- equivalent read-back data per contract;
- concurrency and consistency unaltered unexpectedly.

If only class names change while transaction or error semantics shift, the contract has not truly been preserved.

### 4.2. Change Contract

If `save(Order)` must change to `save(Order, SaveOptions)`, that is a contract change. Consumers may need updates. What matters is identifying the right consumers, versioning, and compatibility strategy rather than expecting every consumer to stand still.

### 4.3. Prediction Table

| Scenario | Parts expected to change | Parts expected to stay unchanged |
|---|---|---|
| JDBC → JPA, port unchanged | Adapter, config, adapter tests | Use cases and domain |
| Swap payment SDK, port unchanged | Payment adapter and mapping | Checkout consumer |
| Add optional field to response | Provider, relevant schema/client mappings | Consumers not using the field |
| Change semantics of `expiresAt` | Contract, migration, affected consumers, and tests | Components not interpreting expiry |
| Change private algorithm | Class owning the algorithm and unit tests | Consumers of the public contract |

## 5. Execute Controlled Changes

Scenarios should be tested on a branch or safe environment with a recorded baseline. The goal is observing impact without losing comparability.

### 5.1. Record the Baseline

Before editing, record:

- base commit or branch;
- number of directly involved modules/files;
- which test suites are passing;
- current public APIs/contracts;
- metrics or behaviors to preserve;
- deployed configuration and versions.

A baseline separates new failures caused by the change from pre-existing failures.

### 5.2. Create One Branch per Scenario

Each branch or change set should test one primary hypothesis. If you change the database, modify DTOs, switch to events, and rewrite policies together, you cannot tell which factor drove ripple effects.

You can use an experimental branch, feature branch, or isolated test fixture. You do not need a production deployment to test a source dependency if architecture or integration tests suffice.

### 5.3. Change Only at the Origin

For instance, when swapping payment providers, change only the adapter/configuration first. Keep ports and use cases untouched. If multiple consumers require edits, log each reason instead of immediately expanding the contract.

### 5.4. Never Intentionally Corrupt Production Data

Test schema changes, migrations, timeouts, retries, or provider failures in tests, staging, or controlled sandboxes. In production, use safe rollouts and proper observability; never inject faults manually without an approved procedure.

## 6. Observe Impact Scope in Source and Dependency Graphs

After applying the change, compare the actual diff against the predicted impact map.

### 6.1. Inspect Diff by File and Module

```bash
git diff --stat BASE...HEAD
git diff --name-only BASE...HEAD
```

These commands show file counts and changed file paths. They do not tell you which changes were unexpected; compare them against the scenario.

### 6.2. Check the Dependency Graph

In Java, you can use IDE dependency analysis, Maven/Gradle dependency reports, or ArchUnit to inspect package/class relationships. In large repositories, teams can generate module graphs and check for cycles.

An illustrative architecture test:

```java
@ArchTest
static final ArchRule domainMustNotDependOnInfrastructure =
    noClasses()
        .that().resideInAPackage("..domain..")
        .should().dependOnClassesThat()
        .resideInAnyPackage("..infrastructure..", "..adapter..");
```

If an adapter-swap scenario breaks this rule, implementation details may have leaked into domain code. If the rule passes yet consumers still need edits, inspect data contracts, runtime behavior, or test coupling.

### 6.3. Distinguish Expected vs. Unexpected Changed Files

Example swapping the JDBC adapter:

| Changed file/module | Interpretation |
|---|---|
| `JpaOrderStore` | Expected |
| `PersistenceConfiguration` | Expected |
| `JpaOrderStoreContractTest` | Expected |
| `PlaceOrderService` | Needs investigation: consumer may depend on JDBC details |
| `Order` domain entity | Needs investigation: persistence annotations or lazy behavior may leak |
| `OrderController` | Needs investigation: API may depend on persistence model |
| `NotificationService` | Needs investigation: change may expose indirect coupling |

Do not automatically treat every file outside the predicted list as a bug. Some contract or semantic changes legitimately require consumer updates. Document the reason and evidence.

## 7. Observe Impact Scope Through Tests

Tests are a highly informative boundary gauge. When implementations change, which tests must be edited? Which merely re-run? Which fail even though external behavior stayed identical?

### 7.1. Choose Appropriate Test Layers

| Test type | Question verified | Impact signal |
|---|---|---|
| Consumer unit test | Does the use case preserve behavior when swapping dependencies? | Consumer edited solely due to implementation |
| Adapter contract test | Does the adapter preserve port semantics? | New adapter is incompatible |
| Architecture test | Are dependency directions/boundaries violated? | Unintended imports or cycles |
| Integration test | Do wiring, database, broker, or HTTP boundaries work? | Configuration/runtime coupling |
| End-to-end test | Do user workflows keep their outcomes? | Cross-module impact |
| Migration test | Do old and new data share semantics? | Data compatibility |

### 7.2. Distinguish Test Failures from Test Maintenance Coupling

A test may fail because behavior genuinely broke. It may also fail because the test mocks private collaborators or asserts internal call sequences outside the contract.

If replacing `JdbcOrderStore` with `JpaOrderStore` forces `PlaceOrderService` unit tests to swap concrete mock classes, those tests reflect implementation coupling. If an adapter contract test fails because transaction semantics changed, that may be a real regression.

### 7.3. Track Tests Requiring Edits

Record separately:

- tests that only needed re-running and still pass;
- tests failing due to changed behavior;
- tests needing updates due to intentional contract changes;
- tests needing updates due to unnecessary implementation coupling;
- missing tests that need adding.

Do not use total failing test count as the sole metric. Classifying root causes reveals where the boundary truly lies.

## 8. Observe Data and Contract Impacts

A change may compile cleanly yet still break data semantics.

### 8.1. DTOs and APIs

Scenario: rename `customerName` to `displayName` or change a nullable field to required.

Observe:

- which producers and consumers use the field;
- validation and default values;
- serialization/deserialization;
- API schemas or generated clients;
- legacy data in databases/caches;
- whether older consumer versions can still parse new payloads.

### 8.2. Events/Messages

Scenario: add `schemaVersion`, change an enum value, or split one event into two.

Check:

- producers and all subscribers;
- in-flight messages in queues/retention stores;
- whether consumers handle unknown fields/values;
- whether replay can read historical events;
- whether retries/DLQs hold older message versions;
- whether dashboards/alerts depend on old event names.

### 8.3. Database Schemas

Scenario: change a column type or split a table.

Check:

- application code and queries;
- off-path reports/ETL/jobs;
- migrations and rollbacks;
- existing data, nullability, and defaults;
- read replicas, caches, and data-sync consumers.

These dependencies may not appear in code graphs. Cross-check schema usage, query logs, or ownership documentation.

## 9. Observe Runtime and Operational Impacts

When a scenario alters networking, async processing, resources, or lifecycles, runtime observation is mandatory. Compilation and unit tests are insufficient.

### 9.1. Structured Logging

Log boundary events such as incoming requests, adapter provider calls, event publish/consume, retries, and final outcomes. Use correlation IDs or approved business IDs to trace a workflow end to end.

### 9.2. Metrics

Track traffic, error rates, latency, saturation, queue depth/lag, and business outcomes. Do not put high-cardinality unique IDs like `order_id` or `trace_id` into metric labels, as cardinality can grow unboundedly.

### 9.3. Distributed Tracing

If a change adds network hops or message boundaries, check that trace context propagates across HTTP/brokers. Observe span durations, retries, errors, and queue wait times.

### 9.4. Workflow State

For async flows, monitor intermediate states, retry counts, dead-letter queues, and time to terminal states. HTTP 202 or message acknowledgment does not mean the business workflow succeeded.

### 9.5. Avoid Collecting Unnecessary Data

Avoid logging secrets, tokens, or sensitive payloads. Set retention, sampling, and access controls to match diagnostic needs. Observability should aid diagnosis without creating new data risks.

## 10. Measuring Impact Radius and Changeability

No single number captures coupling. Use a scorecard to compare before and after.

### 10.1. Impact Map

| Dimension | Before change | After change | Notes |
|---|---|---|---|
| Source modules needing edits | Record count | Record count | Were unrelated consumers dragged in? |
| Public contracts changed | Record count | Record count | Was compatibility preserved? |
| Tests needing edits | Classify by cause | Classify by cause | Do tests protect contracts or implementations? |
| Data migrations | Record schema/data changes | Record schema/data changes | Is dual-read/dual-write needed? |
| Deployment units | Record units/releases | Record units/releases | Was extra coordination added? |
| Runtime hops | Record hop count | Record hop count | Did latency/failure boundaries grow or shrink? |
| Operational actions | Alert/runbook/on-call changes | Alert/runbook/on-call changes | Are owners clear? |
| Recovery complexity | Steps/compensation | Steps/compensation | Can replay/rollback run safely? |

### 10.2. Weighted Scoring When Needed

A change in a low-criticality module does not carry the same weight as one in payment authorization. When comparing options, teams may assign weights based on criticality, release coupling, effort, and risk.

Example internal scorecard:

\[
ImpactScore = \sum_i (Affected_i \times Weight_i)
\]

Here `Affected_i` can be 0/1 or impact severity; `Weight_i` reflects that dimension's importance. This is solely a contextual comparison tool, not a universal standard metric across all systems.

### 10.3. Measure Lead Time to Change

Track lead time from change request to merge/release, review duration, cross-team coordination instances, and rollback frequency. A boundary might lower edited file counts while raising coordination time if contracts/versioning become overly complex.

## 11. Sample Scenarios to Probe Boundaries

### 11.1. Swap Database Adapter

**Hypothesis:** replacing JDBC with JPA affects only the adapter, configuration, and adapter contract tests.

**Observe:** source diffs, architecture rules, use case unit tests, transaction behavior, migrations, and integration tests.

**Signs of weak boundary:** domain entities carry ORM annotations; use cases call JDBC APIs; controllers accept persistence entities; business logic tests mock concrete repository implementations.

### 11.2. Swap Payment Provider

**Hypothesis:** swapping providers affects only the adapter and wiring if `PaymentPort` preserves semantics.

**Observe:** success/decline/timeout mapping, idempotency, provider references, error translation, retries, and reconciliation.

**Signs of weak boundary:** checkout service imports SDK; domain stores vendor enums; use case tests must change with provider response types.

### 11.3. Change Pricing Rules

**Hypothesis:** changing pricing policy affects pricing policies and consumers needing price outcomes; persistence or notification implementations stay untouched if contracts stay unchanged.

**Observe:** policy tests, invoice/quote behavior, rounding, tax, currency, event payloads, and price history.

**Signs of weak boundary:** multiple modules recompute the same formula; DTOs fail to distinguish gross/net; rounding changes cause consumers to diverge.

### 11.4. Add Notification Channel

**Hypothesis:** adding SMS alongside email only adds a consumer/adapter and notification config; order use cases remain unaware of specific channels.

**Observe:** event contracts, subscriber registration, retries, template ownership, opt-outs, delivery metrics, and DLQs.

**Signs of weak boundary:** order service branches with `if email else sms`; adding a channel forces domain edits; events lack needed recipient/context fields.

### 11.5. Change Timezone or Date Rules

**Hypothesis:** changing zones or calendars affects only time policies and consumers genuinely interpreting dates; unrelated use cases remain untouched.

**Observe:** `Clock`, `ZoneId`, `Instant`/`LocalDate`, DST, expiry boundaries, database/API representations, and tests.

**Signs of weak boundary:** many classes call default `LocalDate.now()`; timestamps are parsed as local time in another service; tests depend on the execution date.

### 11.6. Move from Synchronous to Asynchronous Processing

**Hypothesis:** consumers not needing synchronous responses can move to events/outbox; publisher use cases preserve committed business outcomes.

**Observe:** transactions/outbox, delivery semantics, idempotency, ordering, workflow state, timeouts, trace propagation, and recovery.

**Signs of weak boundary:** publisher returns success before persisting events durably; duplicate delivery causes repeated side effects; no way exists to inspect pending workflows.

## 12. Distinguish Necessary Impacts from Unexpected Impacts

Not every ripple to consumers is bad coupling. Changing a domain invariant can legitimately require multiple consumers to update. What matters is distinguishing the reason behind each change.

| Observation | Potentially reasonable impact | Impact needing investigation |
|---|---|---|
| Tax policy change updates invoices and refunds | Both must follow the same legal rules | Controller must know tax vendor SDK types |
| Payment port change updates adapter and consumer | Contract semantics changed intentionally | Consumer edited solely because adapter class renamed |
| Adding optional event field | Consumers needing the new field update intentionally | Consumers not using the field fail parsing |
| Database schema change | Migrations and persistence adapters update | Domain logic changes because ORM entities leaked |
| Moving to async | Workflow state/monitoring added | Nobody knows whether messages processed or are pending |

Record the business or technical reason for every affected area. If you cannot explain why a consumer had to change, inspect the boundary.

## 13. Process for Running a Change-Impact Experiment

### Step 1: Pick a Risk or Representative Change

Prioritize changes that previously caused regressions, required multi-team coordination, or appear on the roadmap.

### Step 2: Write the Hypothesis and Acceptance Criteria

Record origin, expected impact, protected boundaries, evidence, and pass/fail criteria.

### Step 3: Capture the Baseline

Record commits, dependency graphs, test status, contract versions, runtime metrics, and relevant configuration.

### Step 4: Draw the Impact Map

List direct and indirect classes, modules, schemas, event consumers, deployment units, and owners involved.

### Step 5: Apply the Change in a Controlled Scope

Use branches, fake adapters, fixtures, contract tests, or staging. Vary one primary factor per experiment.

### Step 6: Gather Evidence

Compare Git diffs, test failures, architecture rules, schema compatibility, logs, traces, metrics, and workflow outcomes.

### Step 7: Classify Impact

Tag each change as: expected contract change, implementation leak, test coupling, data coupling, runtime coupling, or operational impact.

### Step 8: Identify Root Causes

Trace back to the dependency or invariant forcing consumers to change. Do not patch only the first failing file.

### Step 9: Choose the Smallest Improvement

This could be encapsulation, ports, adapters, role interfaces, projections, event contracts, architecture tests, or ownership updates. Add abstractions only if they protect a meaningful boundary.

### Step 10: Re-Run the Scenario

After refactoring, execute the same scenario with the same acceptance criteria. Compare before and after impact scopes.

### Step 11: Document Decisions

Record the scenario, evidence, choice, trade-offs, owner, and revisit conditions so the team can reuse findings for similar changes.

## 14. Organizing Results into a Change-Impact Report

A concise report can follow this structure:

```text
Scenario:
Baseline:
Change performed:
Expected impact:
Observed impact:
Unexpected impact:
Tests affected:
Runtime/data/contract effects:
Root cause:
Boundary decision:
Follow-up action:
Owner:
```

Example:

```text
Scenario: Replace JDBC order adapter with JPA adapter
Expected impact: persistence adapter, configuration, adapter tests
Observed impact: adapter, config, domain entity, controller tests
Unexpected impact: domain entity has ORM annotations; controller returns JPA entity
Root cause: persistence model crosses application boundary
Boundary decision: map persistence entity to domain/application model in adapter
Follow-up action: add ArchUnit rule and API contract test
```

Reports should separate facts from assumptions. If runtime was not observed, state "not tested" rather than guessing behavior stayed unchanged.

## 15. Controlling Rollouts and High-Risk Changes

A scenario may prove source boundaries are clean yet still carry risks when rolling out data changes or running mixed versions concurrently.

### 15.1. Pre-Rollout Compatibility

- API/event changes must be tested against older consumer versions.
- Database migrations require expand/contract strategies when running multiple versions simultaneously.
- New consumers must handle older payloads still sitting in queues/retention.
- Old producers may keep emitting legacy schemas during rollout.

### 15.2. Canaries and Feature Flags

For runtime changes, roll out to small percentages or enable per tenant/segment if supported by the architecture. Monitor error rates, latency, and business outcomes. Feature flags need owners, review dates, and removal plans so they do not become permanent branches.

### 15.3. Rollbacks and Side Effects

Code rollbacks do not automatically reverse database migrations, published events, or external provider transactions. Identify reversible data, actions requiring compensation, and rollout stop conditions.

### 15.4. Do Not Use Production as an Ad-Hoc Playground

Fault injection, message replay, or schema experiments need proper environments and permissions. If conducted in production, scope, monitoring, rollback, and accountable owners must be defined upfront.

## 16. Common Mistakes When Testing Impact Scope

- **Not writing hypotheses upfront:** after changes, teams rationalize any diff and cannot tell whether boundaries improved.
- **Changing multiple variables at once:** impossible to attribute impact to its cause.
- **Counting only file counts:** misses semantic, data, runtime, and operational shifts.
- **Inspecting only import graphs:** misses schemas, events, configs, reflection, and shared state.
- **Treating every test failure as a regression:** tests may be coupled to implementation details.
- **Dismissing every test failure as brittle tests:** may overlook genuinely broken contracts or behaviors.
- **Confusing contract changes with implementation changes:** expecting consumers to stand still even when semantics changed.
- **Ignoring historical data:** old payloads, events, or rows can break rollouts.
- **Not checking end-to-end workflows:** APIs return success while async work stays incomplete.
- **Omitting owners:** impacts are discovered with no one accountable for fixes.
- **Not re-running scenarios after refactoring:** lacks proof of real improvement.
- **Optimizing purely for changed file count:** can complicate contracts or add unneeded abstractions.
- **Injecting uncontrolled failures in production:** creates out-of-scope side effects and data risks.

## 17. Self-Assessment Checklist

- [ ] Does the scenario state a clear trigger, origin, and change goal?
- [ ] Were expected impact and protected boundaries written before editing?
- [ ] Is there a baseline of commits, tests, contracts, and runtime behavior?
- [ ] Were both direct and indirect dependencies examined?
- [ ] Are data schemas, events, configs, state, and lifecycles included in the impact map?
- [ ] Was the change tested in an appropriate branch/test/staging environment?
- [ ] Were source diffs classified into expected and unexpected?
- [ ] Were test failures classified into behavior, contract, and implementation coupling?
- [ ] Were runtime logs, metrics, traces, and business workflows observed when needed?
- [ ] Were version compatibility, migration, and rollback considered?
- [ ] Was the root cause identified rather than patching only the first error site?
- [ ] Does the solution address the root cause with proportionate complexity?
- [ ] Was the same scenario re-run after refactoring?
- [ ] Are reports, owners, and follow-up actions clear?

## 18. Conclusion

Testing change scenarios validates boundaries using real development behavior. Write a hypothesis stating where changes begin, which components are expected to change, and which should stay protected; then execute a controlled change and observe source diffs, dependency graphs, tests, contracts, data, and runtime. Separate necessary impacts caused by altered invariants or contracts from unexpected impacts caused by leaked implementation, state, or data details. Pick the smallest improvement addressing the root cause, then re-run the same scenario to compare. Loose-coupling design is demonstrated when changes stay within predicted scope, required coordination contracts remain explicit, and unrelated components are not dragged along.
