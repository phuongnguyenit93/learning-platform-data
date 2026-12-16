# Assessing Test Scope Required When Changing a Component

When changing a component, the critical question is not just "which tests of this component need to run?" but also "which behaviors across collaborating boundaries could be affected?" A small edit in a mapper can corrupt data used by multiple use cases. A change to an interface can affect every adapter and consumer. A change in price calculation can ripple to invoicing, payments, refunds, and reporting even though those modules do not directly import the modified class.

Running the entire test suite after every change can be slow and delay feedback. Running only the nearest unit tests risks missing contract, integration, or cross-module behavioral bugs. Test scope must be selected based on the **dependency graph, change type, affected boundaries, and risk level**.

The goal is building a layered testing strategy: always run fast, directly related checks; expand to consumer, adapter, contract, and integration tests when changes cross boundaries; run broader regression when scope or risk warrants it. This scope should be explainable and repeatable rather than chosen by gut feel.

## 1. Why Can Changing One Component Affect Many Places?

In a loosely coupled system, a component still has consumers. Loose coupling does not mean zero dependencies; it means dependencies go through explicit contracts and are bounded. When a contract or its semantics change, consumers can be impacted without knowing the internal implementation.

Example order system:

~~~text
OrderPricing
    |
    +--> CheckoutUseCase
    +--> InvoiceGenerator
    +--> RefundCalculator
    +--> OrderSummaryQuery
~~~

If `OrderPricing` changes only an internal algorithm while keeping inputs, outputs, and rounding rules identical, test scope can focus on pricing unit tests and selected key consumers. If post-discount pricing semantics change, every consumer relying on the total amount may need verification.

An interface change can propagate in the opposite direction:

~~~text
PaymentPort
    ^
    +-- HttpPaymentAdapter
    +-- SandboxPaymentAdapter
    +-- FakePaymentAdapter
    |
    +--> CheckoutUseCase
    +--> RefundUseCase
~~~

Changing the `PaymentPort` signature can impact every implementation and every consumer. Running only `CheckoutUseCase` tests will not prove `RefundUseCase` or other adapters still obey the contract.

Therefore, test scope must reflect actual dependency relationships and affected contract types, not just which file was edited.

## 2. Mapping Impact Scope

Before selecting tests, determine which component changed and which components could be affected. Start from the dependency graph:

- **Direct dependencies:** classes or modules that import, call, implement, or reference types from the changed component.
- **Transitive dependencies:** components depending on direct consumers or consuming data produced by that component.
- **Runtime dependencies:** relationships established via configuration, dependency injection, reflection, event subscriptions, or plugin registration.
- **Data dependencies:** relationships via schemas, DTOs, events, database views, or file formats.
- **Operational dependencies:** relationships involving deployment order, migrations, feature flags, timeouts, or configuration.

~~~mermaid
flowchart TD
    C[Changed component]
    C --> D1[Direct consumer A]
    C --> D2[Direct consumer B]
    D1 --> T1[Downstream service X]
    D2 --> T2[Downstream service Y]
    C -. "Contract or schema" .-> K[Contract tests]
    D1 --> I1[Integration path A]
    D2 --> I2[Integration path B]
~~~

This graph is only a starting point. One module might not import another yet exchange events over a broker. One service might share no classes yet depend on a schema. Combine dependency analysis with consumer lists, contract registries, event subscriptions, runtime configuration, and module ownership.

### Building an Affected Components List

For each change, record:

| Component | Relationship to changed part | Risk to inspect |
| --- | --- | --- |
| Direct consumer | Calls API or uses types | Signatures, semantics, errors |
| Adapter | Implements port or translates data | Contract, mapping, protocol |
| Transitive consumer | Uses results from direct consumers | End-to-end behavior |
| Database/schema | Reads or writes related data | Migrations, constraints, compatibility |
| Event consumer | Receives emitted events | Schema, ordering, duplicate handling |
| Runtime configuration | Instantiates or wires dependencies | Wiring, scopes, feature flags |

Do not assume every consumer in the graph needs every test run. This list identifies where to evaluate; the next step is classifying the change and picking tests capable of catching corresponding faults.

## 3. Classify the Change Before Selecting Tests

A sound test-selection process starts by asking what the change affects.

| Change type | Example | Primary risk |
| --- | --- | --- |
| Internal refactoring | Renaming private methods, extracting helpers | Unintended behavior change |
| Algorithm | Changing fee calculation or allocation | Boundary values, rounding, invariants |
| API/interface | Changing methods, parameter types, or return types | Incompatible consumers and implementations |
| Semantics | Keeping signature yet changing meaning | Consumers misinterpret outcomes |
| Data/schema | Adding fields, changing enums, or migrations | Producer/consumer version mismatch |
| Adapter/integration | Changing HTTP client or database adapter | Protocols, mapping, transactions |
| Dependency/configuration | Changing bean wiring, scopes, timeouts | Runtime graph and lifecycle |
| Concurrency/time | Changing locks, clocks, schedulers, or retries | Races, timeouts, ordering, repeatability |
| Security | Changing authorization or sensitive data handling | Access control and data leaks |

One commit may span multiple change types. In that case, choose scope by the highest-risk category and take the union of affected components. If change semantics are unclear, clarify the contract before narrowing tests.

## 4. Test Layers and the Questions They Answer

Not every test serves the same purpose. Selecting tests by layer covers the right risks without purposeless duplication.

| Test layer | Scope | Main question |
| --- | --- | --- |
| Static checks | Compilation, type checks, lint, architecture rules | Are structure and types valid? |
| Unit tests | A class or small piece of logic | Are local rules correct? |
| Component tests | A module with substituted collaborators | Is the module contract right? |
| Contract tests | Consumer/provider or port/adapter | Do both sides share the same contract understanding? |
| Integration tests | Multiple real components | Are wiring, persistence, protocols, and transactions right? |
| End-to-end tests | Cross-system user flows | Do critical behaviors work end to end? |
| Regression suite | Risk-selected test set | Was existing behavior broken? |

Static checks and compilation usually provide the fastest feedback. Unit tests verify detailed logic. Contract tests help when APIs or schemas change. Integration tests are necessary when changes touch real databases, brokers, frameworks, or adapters. End-to-end tests should target selected critical flows because they are slower and harder to diagnose.

## 5. Baseline Rule: Run Tests Close to the Change First

For any change, begin with direct checks:

1. Compile or type-check modified modules.
2. Run unit tests for affected classes and packages.
3. Run component tests for the module owning the component.
4. Run architecture tests if packages, dependency directions, or module boundaries changed.
5. Run direct consumer tests if public APIs or semantics could affect them.

This forms the baseline set. From there, expand scope based on risk and dependency relationships. Do not stop at the nearest tests once a change crosses module boundaries.

For instance, changing a private helper in `OrderFormatter` without altering the output contract may need only formatter unit/component tests and module compilation. Changing the date format returned by a public API requires consumer, contract, or serialization tests, since callers may rely on the old format.

## 6. Selecting Tests by Change Type

### Internal Refactoring Preserving the Contract

Examples: restructuring classes, extracting methods, or swapping internal collections.

Reasonable scope:

- Compile the modified module.
- Unit tests for changed logic.
- Component tests covering the module's public behavior.
- Architecture tests if package/dependency structure changed.

If outputs, side effects, errors, and timing contracts stay unchanged, there is no need to run every end-to-end test merely because an internal file changed.

### Changing Algorithms or Business Rules

Examples: changing fee calculations, discount selection, or eligibility rules.

Reasonable scope:

- Unit tests for the rule and boundary values.
- Domain object invariant tests.
- Component/application tests for use cases applying the rule.
- Consumer tests for critical flows using the results.
- Regression tests for past business defects.

If semantics change, identify every consumer of the result, including transitive consumers such as invoicing, refunds, and reporting.

### Changing Public APIs or Interfaces

Examples: changing methods on `PaymentPort`, adding required parameters, or changing return types.

Reasonable scope:

- Compile all implementations and consumers within API scope.
- Unit/component tests of each affected consumer.
- Provider and consumer contract tests.
- Adapter integration tests if implementations translate to external protocols.
- Compatibility checks if the API is published to external modules or services.

Do not test only one implementation. A port may have multiple adapters, fakes, and test implementations.

### Changing Semantics While Keeping Signatures Identical

Example: `total()` previously returned pre-tax total, now returns tax-inclusive total.

Reasonable scope:

- Unit tests for the new semantics and boundary cases.
- Consumer tests everywhere the result is interpreted.
- Contract tests or API documentation tests if the contract is shared.
- Integration/regression tests for financially impactful flows.

This change type easily slips past compilation and API compatibility checks. An unchanged signature does not mean an unchanged contract.

### Changing Schemas, Events, or Persistence

Examples: adding required fields, changing enums, altering column types, or migrations.

Reasonable scope:

- Schema validation and compatibility checks.
- Serialization/deserialization tests.
- Producer and consumer contract tests.
- Migration tests on an appropriate database.
- Integration tests with old/new schema versions if staggered rollouts are needed.
- Tests for unknown enums/fields, nullability, duplicates, and event replay where relevant.

### Changing Adapters or External Dependencies

Examples: replacing a payment SDK, JDBC driver, HTTP client, or broker adapter.

Reasonable scope:

- Unit tests for mapping and error translation.
- Port contract tests.
- Adapter integration tests using mock servers, test containers, or sandboxes.
- Timeout, retry, authentication, serialization, and cancellation tests if those behaviors changed.
- Consumer component tests confirming the application core still works with the port.

### Changing Wiring, Scopes, or Configuration

Examples: changing Spring beans, constructor bindings, request scopes, or transaction configuration.

Reasonable scope:

- Compilation and architecture rules.
- Context/wiring tests booting affected modules.
- Integration tests for lifecycles, transactions, and request scopes.
- Concurrency tests if state can be shared across requests.
- Smoke tests for critical startup paths.

### Changing Security or Access Control

Examples: modifying authorization policies, package visibility, or filter chains.

Reasonable scope:

- Unit tests for policies and decision matrices.
- Negative tests for denied permissions.
- Integration tests across real HTTP/message boundaries.
- Regression tests for sensitive roles and resources.
- Architecture tests if package/module exposure changed.

## 7. Selecting Which Consumers to Test

It is not always necessary to run all tests of every consumer. Prioritize by dependency level:

1. **Direct consumers:** call the API, implement the interface, or consume the modified schema.
2. **Semantically sensitive consumers:** interpret financial outcomes, permissions, statuses, or critical data.
3. **Consumers with external side effects:** disburse funds, emit events, send notifications, or alter inventory.
4. **Transitive consumers on critical paths:** their outputs feed high-risk end-to-end flows.
5. **Low-risk consumers or consumers unused parts changed:** run only when dependency analysis indicates potential impact.

A simple classification:

| Consumer | Relationship | Initial priority |
| --- | --- | --- |
| Calls changed method or implements changed interface | Direct | High |
| Reads changed field/schema/event | Direct via data | High |
| Uses output whose semantics changed | Direct or transitive | High |
| Uses only other APIs, untouched by change | Unrelated per current dependencies | Low |
| On payment, security, or critical data paths | High-risk impact | High |

If the system lacks a complete dependency graph, consult owners or search code, build graphs, API registries, and event subscriptions. Never exclude a consumer solely because no direct import is visible.

## 8. Example: Changing PaymentPort

Suppose `PaymentPort` is used by `CheckoutUseCase` and `RefundUseCase`, with two adapters: `HttpPaymentAdapter` and `SandboxPaymentAdapter`.

Change: `charge()` adds an `IdempotencyKey` and returns `PaymentOutcome` instead of `boolean`.

Graph:

~~~mermaid
flowchart TB
    P[PaymentPort changed]
    P --> H[HttpPaymentAdapter]
    P --> S[SandboxPaymentAdapter]
    P --> C[CheckoutUseCase]
    P --> R[RefundUseCase]
    H --> I[Payment provider integration]
    C --> E[Checkout flow]
    R --> F[Refund flow]
~~~

Test scope should include:

| Component | Checks |
| --- | --- |
| `PaymentPort` | Contract, outcome semantics, and idempotency |
| `HttpPaymentAdapter` | Request/response mapping, errors, timeouts, and keys |
| `SandboxPaymentAdapter` | Same port behavior in sandbox mode |
| `CheckoutUseCase` | Approved, declined, unknown, and retry/idempotency |
| `RefundUseCase` | Not confusing charge outcomes with refund outcomes |
| Provider integration | Real requests and response mapping |
| Checkout/Refund E2E | Critical flows if the change carries high risk |

Running only `CheckoutUseCase` misses `RefundUseCase` and `SandboxPaymentAdapter`. Running only port unit tests also fails to verify real adapters.

## 9. Distinguishing Required, Conditional, and Broad Regression Tests

A test selection policy can be split into three tiers:

**Required (always run):**

- Compile/type-check modified modules.
- Directly relevant unit tests.
- Architecture/static checks applied to the module.
- Tests of public behavior for the changed component.

**Conditional (impact-triggered):**

- Consumer tests when APIs/semantics/schemas change.
- Contract tests when provider/consumer contracts are affected.
- Adapter integration tests when protocols, mapping, or wiring change.
- Migration tests when schemas/databases change.
- Security tests when permissions or sensitive data are affected.

**Broad regression (risk-triggered):**

- End-to-end suites for critical business flows.
- Cross-service integration tests.
- Performance/load tests when concurrency, queries, or throughput change.
- Chaos/resilience tests when retries, timeouts, circuit breakers, or failure handling change.
- Full regression suite before major releases or when impact cannot be reliably determined.

This categorization avoids both extremes: always running everything regardless of relevance, or running only fast unit tests even when contracts changed.

## 10. Using Impact Analysis for Automated Test Selection

Test selection can be modeled as a workflow:

~~~mermaid
flowchart TD
    A[Change detected] --> B[Classify change type]
    B --> C[Find direct dependencies]
    C --> D[Expand to contracts and runtime/data consumers]
    D --> E[Assign risk]
    E --> F[Run always-required checks]
    F --> G{Boundary or contract affected?}
    G -->|Yes| H[Run consumer and contract tests]
    G -->|No| I[Keep focused component scope]
    H --> J{High impact or uncertain?}
    I --> J
    J -->|Yes| K[Run integration and regression suite]
    J -->|No| L[Review results and record scope]
    K --> L
~~~

A pipeline can use path filters or build graphs to identify modified modules, then map modules to test tasks. However, path-based selection alone is insufficient: changes to schemas, annotations, generated APIs, or shared contracts can impact consumers outside the same directory.

An automated process should combine:

- Build dependency graphs.
- Test ownership and tags.
- Contract registries or schema references.
- Event producer/consumer mappings.
- Change classification from diffs or metadata.
- Risk rules for security, persistence, payments, and concurrency.

When tooling cannot determine impact, the safe fallback is expanding scope to related modules or suites rather than silently skipping tests.

## 11. Tagging Tests by Module and Contract

For test selection to work, tests need sufficient metadata indicating what they protect. You can use naming, packages, JUnit tags, or build tasks:

~~~java
@Tag("checkout")
@Tag("contract")
class CheckoutPaymentContractTest {
    // Verifies CheckoutUseCase obeys the PaymentPort contract.
}
~~~

Useful tag dimensions include:

- module: `orders`, `payments`, `shipping`.
- layer: `domain`, `application`, `adapter`.
- type: `unit`, `component`, `contract`, `integration`, `e2e`.
- risk: `security`, `money`, `persistence`, `concurrency`.
- boundary: `http`, `database`, `broker`, `filesystem`.

Avoid creating so many tags that test selection becomes confusing. Use only tags that support scope selection, timing analysis, and ownership.

In Gradle, test tasks or source sets can be separated by group, while keeping execution consistent between CI and developer machines. A tag unused by any pipeline quickly becomes stale.

## 12. Contract Tests Narrow Scope While Still Protecting Consumers

When multiple consumers depend on one port or schema, contract tests check whether sides share the same contract understanding. If the contract stays unchanged, an internal refactoring may require running only the provider's tests and relevant contract suites. If the contract changes, run tests for affected consumers.

Example repository contract test:

~~~java
abstract class OrderRepositoryContract {
    protected abstract OrderRepository repository();

    @Test
    void savedOrderCanBeRetrievedById() {
        OrderRepository repository = repository();
        Order order = anOrder();

        repository.save(order);

        assertEquals(
                order,
                repository.findById(order.id()).orElseThrow()
        );
    }
}
~~~

Implementations such as `InMemoryOrderRepository` and `JpaOrderRepository` can run the same contract suite. When the port changes, these tests run across all supported implementations.

For inter-service APIs, consumer-driven contract or schema compatibility tests identify affected consumers. Still, contract tests do not replace end-to-end tests for multi-boundary business flows.

## 13. Testing Schemas and Compatibility During Rollout

Schema changes often require multiple producer and consumer versions to coexist. Test scope must cover key compatibility combinations:

| Producer | Consumer | Expectation |
| --- | --- | --- |
| Old payload | Old consumer | Continues working |
| New payload with optional field | Old consumer | Ignores unknown fields if format supports it |
| New payload | New consumer | Reads full data |
| Old payload | New consumer | Has valid fallback/default if backward compatibility is committed |

For database migrations, tests must check both pre- and post-migration schemas, legacy data, rollback strategies if applicable, and ability for old code to run during transition phases. Do not run only unit tests on migration helpers.

For event-driven systems, test unknown fields/enums, duplicate delivery, ordering, and replay when those behaviors belong to the contract.

## 14. Risk Level Shapes Test Scope

A change in a log-formatting helper does not require the same scope as a change in authorization or billing. Evaluate risk across:

- **Impact:** number of consumers and criticality of affected behavior.
- **Likelihood:** probability of introducing bugs given complexity and history.
- **Detectability:** ability to catch failures quickly via fast tests or production monitoring.
- **Reversibility:** ability to roll back or disable features safely.

A simple matrix:

| Risk | Example | Recommended scope |
| --- | --- | --- |
| Low | Private helper refactoring, unchanged output | Unit + relevant component tests |
| Medium | Algorithm or mapping change within one module | Unit + direct consumers + relevant integration |
| High | Public contract, schema, or financial semantics change | Contracts + all affected consumers + integration + critical flow regression |
| Very high | Authorization, large data migrations, payments, or concurrency | Broad suites, security/resilience, and risk-based rollout verification |

This matrix is a guide, not a substitute for engineering judgment. A small code change can carry high impact if it sits on a shared contract or authentication boundary.

## 15. When Should the Full Regression Suite Run?

A full regression suite is expensive yet still warranted in certain situations:

- Consumers or dependency graphs cannot be fully identified.
- Cross-cutting changes such as logging, serialization, security filters, transactions, or shared runtime.
- Upgrading frameworks, JDK, ORM, messaging clients, or core libraries.
- Semantic changes impacting multiple bounded contexts.
- Hard-to-reverse data changes or migrations.
- Major releases, pre-release milestones, or following a severe incident.
- Areas of code with a history of cascading regressions.

If the suite is too large to run on every commit, split it into fast checks, affected tests, and scheduled full regressions. However, ensure the full suite runs periodically and before high-risk milestones.

## 16. Do Not Select Tests Solely from File Diffs

Some changes cannot be understood from file names alone:

- Editing annotations can alter Spring component scanning or serialization.
- Editing a shared interface can affect modules in other directories.
- Editing schema migrations can impact long-lived legacy data.
- Editing configuration can alter timeouts or retries for multiple adapters.
- Editing event names or routing keys can affect consumers subscribed via configuration.
- Editing a shared library can impact binary consumers in other repositories.

Therefore, path-based test selection must be supplemented with dependency graphs, ownership, API/schema registries, and risk rules. When information is incomplete, widen scope or ask owners to confirm impact.

## 17. Reducing Test Scope by Improving Architecture

If a small change consistently forces cross-module test runs because modules are deeply intertwined, the issue may lie in design boundaries.

Improvements include:

- Establishing stable ports so consumers do not depend on implementations.
- Using adapters to isolate frameworks and providers.
- Separating domain models from persistence entities or external DTOs.
- Using backward-compatible event contracts for asynchronous communication.
- Eliminating package cycles and enforcing dependency directions.
- Splitting modules by reason to change and ownership.
- Clarifying API error contracts and semantics.
- Creating reusable contract tests across adapters.

Do not optimize architecture merely to reduce test count. If a change genuinely impacts many behaviors, broad testing is warranted. The goal is making impact boundaries explicit and removing unnecessary coupling so unrelated tests can be excluded with sound justification.

## 18. Tracking the Quality of Your Test Selection Strategy

A test selection strategy should itself be evaluated. If scope is too narrow, bugs slip through to production. If too broad, feedback slows down and developers may ignore results.

Track:

- Feedback duration of fast checks and affected tests.
- Ratio of faults caught by selected tests versus broader runs.
- Number of faults escaping to integration or production due to missed consumers.
- Frequency of manually widening test selection due to missing dependency metadata.
- Diagnosis time when tests fail.
- Flaky test rate within selected suites.

If a bug is caught only by full regression, trace back which dependency was missed and update the mapping. If selected tests fail frequently for unrelated reasons, refine selection rules or split suites. Never optimize for speed at the expense of fault detection.

## 19. Example Test Selection Matrix for Common Changes

| Change | Unit/component | Consumer tests | Contract/schema | Integration | E2E/regression |
| --- | --- | --- | --- | --- | --- |
| Private refactor, unchanged output | Required | Usually no | No | No | No |
| Pricing algorithm change | Required | Billing consumers | If API/schema changes | Related invoice/payment flows | Critical financial flows |
| Port interface change | Required | All direct consumers | Port contract | All adapters | Critical flows |
| Event schema change | Required | Event consumers | Required | Producer/consumer integration | Critical event flows |
| JPA mapping change | Required | Use cases using repository | Repository contract | Database integration + migration | When critical data/flows affected |
| Spring wiring/scope change | Required | Affected bean consumers | Not necessarily | Context/wiring tests | Smoke tests if startup affected |
| Authorization change | Required | Protected use cases | API/security contract | HTTP/message security integration | Security regression |
| Shared framework upgrade | Required | Modules using framework | Compatibility checks | Broad integration | Risk-based full regression |

This matrix is a starting point. Each codebase must map its real tests, consumers, and build tooling. Never treat a "No" cell as a command to skip when dependency analysis reveals special risk.

## 20. Process for Deciding Test Scope for a Change

When reviewing a pull request or change item, follow these steps:

1. **Describe the change.** Identify which components, APIs, semantics, data, and runtime behaviors changed.
2. **Classify the change.** Internal, algorithm, contract, schema, adapter, configuration, security, or concurrency.
3. **Build the impact graph.** Find direct, transitive, runtime, event, and data dependencies.
4. **Identify affected contracts.** Signatures, semantics, errors, state, side effects, schemas, or lifecycles.
5. **Assess risk.** Consider impact, likelihood, detectability, and reversibility.
6. **Select required tests.** Compilation, static checks, unit, and component tests close to the change.
7. **Expand across boundaries.** Consumer, contract, adapter, integration, and migration tests as needed.
8. **Decide broad regression.** Run full or critical E2E when impact is high or uncertain.
9. **Record the scope.** State which tests ran, which were skipped, and why.
10. **Update dependency/test mappings.** If a missed consumer surfaces, add it to the graph and pipeline.

Review checklist:

- Has the change type been classified?
- Have direct and transitive consumers been identified?
- Have runtime, event, schema, and configuration dependencies been considered?
- Have direct unit/component tests run?
- Do public API or semantic changes have corresponding consumer/contract tests?
- Do adapter or database changes have suitable integration tests?
- Do security, money, concurrency, or migrations warrant broader scope?
- Is there a clear reason if a typically related suite was skipped?
- Can CI reproduce the exact same test scope?
- Are the results and limits of test selection documented?

## 21. Conclusion

The test scope needed when changing a component is governed by change type, the dependency graph, affected contracts, and risk level. Start with compilation, static checks, unit, and component tests near the change; expand to consumer, contract, adapter, and integration tests when changes cross boundaries; use end-to-end and full regression for broad impact or high risk.

Do not select tests solely from file diffs, and do not blindly run the entire suite for every change. Build an impact graph, understand direct and transitive consumers, distinguish signatures from semantics, and explicitly justify keeping or skipping each test layer. When dependencies and contracts are clearly designed, teams can run the right tests needed, catch cascading failures, and still maintain fast feedback for independent changes.
