# Minimal Implementation with Behavior-Preserving Tests

## Objectives

When improving the design of a running system, making large architectural changes all at once introduces substantial risk: existing behavior changes unintentionally, review scope becomes hard to control, bugs are hard to isolate, and rollbacks become complicated. Yet changing even a few lines without protective tests can break behavior users rely on.

The safe approach is to understand current behavior, create a small seam, implement a minimal change, and use tests to prove required behavior stays intact. With loose-coupling design, we prefer changing one boundary at a time: isolating one dependency, introducing one contract in the right place, swapping one adapter, or routing one flow through a new abstraction. After each step, the system can still build, run, and be evaluated independently.

Behavior-preserving tests (characterization or regression tests) record what the system actually does today. They are especially valuable when existing code lacks documentation or has many callers. Contract tests verify both sides still communicate according to commitments. Unit and integration tests check logic and adapters at their appropriate scopes.

This lesson explains how to pick a small scope, capture behavior before refactoring, create seams to swap dependencies, test before and after, and roll out step by step with observability and rollback capability.

After this lesson, you can:

- Define a small change scope that delivers architectural value.
- Record current behavior before editing code.
- Distinguish characterization tests, regression tests, unit tests, integration tests, and contract tests.
- Create seams to replace a dependency without rewriting the use case.
- Use adapters, ports, and dependency injection in incremental refactoring.
- Preserve API, data, and semantics compatibility during transitions.
- Choose enough tests to cover risk without building redundant suites.
- Roll out, monitor, and roll back changes in a controlled manner.

## 1. Start from Existing Behavior

Before changing structure, determine what the system does from the perspective of callers and users. Do not start by moving classes or renaming packages before understanding which behaviors must stay preserved.

For example, an order placement use case might:

1. Verify the cart is not empty.
2. Calculate the total according to current rules.
3. Check inventory.
4. Request payment.
5. Persist the order.
6. Emit the `OrderPlaced` event.
7. Send a confirmation notification.

A refactor aiming to decouple the payment provider may only need to change step 4. If you simultaneously alter pricing calculation, inventory models, and notification flows, test failures become hard to diagnose.

Record:

- Valid and invalid inputs.
- Meaningful success and failure outcomes.
- Ordering of side effects.
- Data persisted or emitted externally.
- Retry and timeout scenarios.
- Undocumented business rules.
- Callers relying on current behavior.

Not every implementation detail needs preserving. The goal is identifying observable behavior and critical invariants.

## 2. Choose a Change with a Clear Scope

A good refactoring step has an easily stated goal and a verifiable boundary.

Examples of appropriate scope:

- Replace one direct payment SDK call with `PaymentPort`.
- Decouple JPA entities from API responses.
- Move email sending logic out of a use case.
- Replace a service locator with constructor injection in one service.
- Migrate one consumer from a shared entity to a small DTO.
- Enforce dependency direction between domain and adapters with an architecture test.

Examples of overly broad scope for one step:

- Migrating the whole application to microservices.
- Changing database, API, and transaction models simultaneously.
- Rewriting all use cases while swapping frameworks.
- Changing all event schemas and retry mechanisms in one release.

Use one sentence to state the expected outcome: "The checkout use case depends only on `PaymentPort`; the current adapter still returns the same outcomes and meaningful errors as before." That sentence defines both the structural change and the behavior to preserve.

## 3. Distinguish Protective Test Types

Different test types serve different roles. Choose tests based on risk and change scope.

| Test type | Purpose | Example |
|---|---|---|
| Characterization test | Record current behavior of complex or undocumented code | Given sample input, what fee and status does the system currently return |
| Regression test | Prevent known defects from returning | When payment is declined, the order is not marked paid |
| Unit test | Verify small logic in isolation | Domain forbids confirming a cancelled order |
| Integration test | Verify adapter with infrastructure or framework | Repository maps accurately to database |
| Contract test | Verify provider meets consumer expectations | API still returns published fields and semantics |
| End-to-end test | Verify a business flow across multiple components | User places an order and receives the right result |

Characterization tests do not confirm current behavior is business-correct. They only record what currently happens. If a bug is uncovered, check with the business owner before deciding whether to preserve or fix it.

Regression tests should describe confirmed behavior that needs protection. A test can start as a characterization test and be refined into a regression test once intended semantics are clear.

## 4. Create Characterization Tests Before Refactoring

Suppose existing code calls the payment SDK directly:

~~~java
final class CheckoutService {
    private final LegacyPaymentClient client;
    private final OrderRepository orders;

    CheckoutService(
        LegacyPaymentClient client,
        OrderRepository orders
    ) {
        this.client = client;
        this.orders = orders;
    }

    CheckoutResult checkout(CheckoutCommand command) {
        LegacyPaymentResponse response =
            client.charge(command.amount(), command.cardToken());

        if (response.approved()) {
            Order order = Order.from(command);
            order.markPaid(response.reference());
            orders.save(order);
            return CheckoutResult.success(order.id());
        }

        return CheckoutResult.declined(response.reasonCode());
    }
}
~~~

Before replacing the client, capture observable outcomes:

- Approved creates an order in paid status.
- Declined does not save a paid order.
- Provider reference is saved accurately.
- Decline codes translate to application outcomes.
- Timeouts or network errors are handled per current semantics.
- Same idempotency key does not create duplicate transactions if supported by provider.

Tests can use a fake `LegacyPaymentClient` or sandbox tests. There is no need to assert internal details such as private helper call counts unless they are part of a contract.

~~~java
@Test
void approvedPaymentCreatesPaidOrder() {
    LegacyPaymentClient client = approvedClient("pay-123");
    InMemoryOrderRepository orders = new InMemoryOrderRepository();
    CheckoutService service = new CheckoutService(client, orders);

    CheckoutResult result = service.checkout(sampleCommand());

    assertTrue(result.success());
    assertEquals(
        OrderStatus.PAID,
        orders.find(result.orderId()).orElseThrow().status()
    );
}
~~~

This test catches regressions if refactoring accidentally changes save ordering or drops the payment reference.

## 5. Do Not Freeze Every Legacy Behavior

A characterization test can capture bugs too. Automatically turning every observed behavior into a permanent requirement locks in defects simply because tests pass.

Classify findings:

| Observed behavior | Decision |
|---|---|
| Confirmed business rule | Protect with regression tests |
| Compatibility behavior used by consumers | Keep during migration or deprecate with a plan |
| Known bug | Write a test for correct behavior, then fix the bug |
| Unobservable implementation detail | Do not freeze |
| Behavior with unclear semantics | Consult the owner; do not guess |

For example, the system currently returns HTTP 200 with an error body when the payment provider times out. A characterization test can record that fact, but it should not automatically be treated as a good contract. Check the API contract and decide whether to fix it to an appropriate status or keep compatibility during transition.

## 6. Create a Small Seam Before Swapping Implementations

A seam is a point where part of an implementation can be replaced without callers needing to know details. A small port can create a seam between a use case and a provider:

~~~java
public interface PaymentPort {
    PaymentResult authorize(PaymentRequest request);
}
~~~

The use case receives the port via constructor:

~~~java
final class CheckoutService {
    private final PaymentPort payments;
    private final OrderRepository orders;

    CheckoutService(
        PaymentPort payments,
        OrderRepository orders
    ) {
        this.payments = payments;
        this.orders = orders;
    }
}
~~~

The current adapter wraps the legacy SDK:

~~~java
final class LegacyPaymentAdapter implements PaymentPort {
    private final LegacyPaymentClient client;

    LegacyPaymentAdapter(LegacyPaymentClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult authorize(PaymentRequest request) {
        LegacyPaymentResponse response =
            client.charge(request.amount(), request.paymentToken());

        return PaymentResult.fromLegacy(response);
    }
}
~~~

This is a small transition step: the use case uses the new contract while the provider remains the legacy system. Once the adapter is tested and wiring is stable, the implementation can be replaced in a separate step.

Do not mirror the legacy SDK's API in `PaymentPort`. If the port copies provider data types and methods, the abstraction does not shield the use case from provider changes.

## 7. Use Dependency Injection to Keep Selection in the Composition Root

Application services should not locate adapters via a service locator or instantiate SDKs directly. The composition root selects implementations and passes them into constructors.

~~~java
@Configuration
class PaymentConfiguration {
    @Bean
    PaymentPort paymentPort(LegacyPaymentClient client) {
        return new LegacyPaymentAdapter(client);
    }
}
~~~

When adding a new provider, create another adapter and swap the binding via configuration:

~~~java
@Bean
@ConditionalOnProperty(
    name = "payment.provider",
    havingValue = "new-provider"
)
PaymentPort newPaymentPort(NewProviderClient client) {
    return new NewProviderPaymentAdapter(client);
}
~~~

Ensure only one binding matches the active environment, invalid configuration is detected at startup, and there is no silent fallback to another provider.

For minimal changes, avoid adding frameworks or plugin registries if a simple binding suffices. Pick the smallest mechanism that makes dependencies and implementation selection explicit.

## 8. Keep Contracts Stable While Swapping Adapters

Ports must define semantics, not just data types. For payments, `PaymentResult` may need to distinguish:

- `AUTHORIZED`: provider confirmed authorization.
- `DECLINED`: provider explicitly declined.
- `PENDING`: request is processing.
- `UNKNOWN`: outcome cannot be determined due to timeout or connection loss.

Do not map timeouts to `DECLINED` if the transaction might already have processed at the provider. If the use case retries improperly, duplicate charges can occur.

A small contract:

~~~java
public enum PaymentOutcome {
    AUTHORIZED,
    DECLINED,
    PENDING,
    UNKNOWN
}

public record PaymentResult(
    PaymentOutcome outcome,
    String providerReference,
    String reasonCode
) {}
~~~

Adapters translate SDK-specific statuses and errors into application values. If a new provider lacks a guarantee the use case relies on, evaluate before swapping adapters; do not pretend two implementations are equivalent.

## 9. Test Adapters with a Shared Contract

When multiple adapters exist, a shared test suite can verify each adapter satisfies the port's semantics.

~~~java
abstract class PaymentPortContractTest {
    protected abstract PaymentPort paymentPort();

    @Test
    void mapsApprovedPayment() {
        PaymentResult result =
            paymentPort().authorize(samplePaymentRequest());

        assertEquals(PaymentOutcome.AUTHORIZED, result.outcome());
        assertNotNull(result.providerReference());
    }

    @Test
    void preservesDeclinedOutcome() {
        PaymentResult result =
            paymentPort().authorize(declinedPaymentRequest());

        assertEquals(PaymentOutcome.DECLINED, result.outcome());
    }
}
~~~

Each adapter provides its own fixtures or sandbox to run against the same contract. Additionally, write integration tests for adapter-specific concerns such as authentication, serialization, timeouts, idempotency, and webhooks.

Do not run shared contract tests solely on a mock adapter. Tests must exercise the adapter's mapping code; otherwise they do not prove provider-specific responses are translated accurately.

## 10. Test Data and API Boundaries

If refactoring replaces a shared entity with a DTO or event contract, protect both structure and semantics.

For example, the API previously returned the full `OrderEntity`. A minimal change creates a dedicated response:

~~~java
public record OrderSummaryResponse(
    UUID orderId,
    String orderNumber,
    String status,
    BigDecimal total,
    String currency
) {}
~~~

Tests should verify:

- Public fields have accurate names and types.
- Sensitive or internal fields are not exposed.
- Statuses have stable semantics.
- Nullability and timestamp formats are defined.
- Legacy consumers still function during migration if required.

Contract tests do not need to assert JPA annotations or table layouts. Persistence integration tests handle database mapping verification separately.

## 11. Use Tests to Protect Side-Effect Ordering

A small refactor can accidentally change operation ordering. For instance, previously an order was only persisted after payment authorization; after refactoring, code might save before calling the provider.

If ordering affects state and recovery, test it explicitly:

~~~java
@Test
void doesNotSavePaidOrderWhenPaymentIsDeclined() {
    RecordingOrderRepository orders = new RecordingOrderRepository();
    PaymentPort payments = request -> PaymentResult.declined("LIMIT");

    CheckoutService service = new CheckoutService(payments, orders);

    CheckoutResult result = service.checkout(sampleCommand());

    assertTrue(result.declined());
    assertEquals(0, orders.saveCalls());
}
~~~

This test protects critical behavior, yet do not assume all side effects can always sit inside one transaction. For remote providers, design appropriate intermediate states, idempotency, and compensation.

## 12. Split Refactoring into Verifiable Steps

A minimal implementation workflow:

1. **Record behavior:** add characterization tests for key happy paths, error paths, and edge cases.
2. **Confirm semantics:** distinguish rules to preserve from bugs to fix.
3. **Select a seam:** identify the dependency or boundary causing the largest coupling.
4. **Define a port:** create a small contract tailored to consumer needs.
5. **Wrap the old implementation:** build an adapter preserving current behavior.
6. **Inject the dependency:** switch one use case to constructor injection.
7. **Run tests:** unit, contract, integration, and relevant build checks.
8. **Migrate next callers:** in small batches rather than changing many boundaries at once.
9. **Observe:** compare business outcomes, errors, latency, and metrics.
10. **Remove old paths:** delete legacy implementations or shared dependencies only when no callers remain.
11. **Record decisions:** update contracts, ownership, and operational guides.

~~~mermaid
flowchart TD
    A[Understand current behavior] --> B[Add characterization tests]
    B --> C[Define a narrow port]
    C --> D[Wrap current implementation]
    D --> E[Inject into one use case]
    E --> F[Run regression and boundary tests]
    F --> G{Behavior preserved?}
    G -->|No| H[Investigate and correct]
    H --> F
    G -->|Yes| I[Roll out to next caller]
    I --> J[Remove obsolete path when unused]
~~~

Each step should leave the codebase buildable and reviewable. If multiple commits are needed, organize commits around meaningful milestones so reviewers can see when the contract was introduced, when callers moved, and when the old path was removed.

## 13. Preserve Compatibility with Expand-and-Contract

When changing a contract used by multiple consumers, do not delete fields or endpoints immediately. Use expand-and-contract:

1. Add the new contract while continuing to support the old contract.
2. Deploy the provider able to serve both.
3. Migrate consumers in batches.
4. Monitor usage of the old contract.
5. Confirm no supported consumers remain on the old path.
6. Remove the old contract in a separate change.

For example, an API returns `status` and newer consumers want `state`. The provider can temporarily return both fields with equivalent semantics. Consumers migrate gradually to `state`. Once evidence shows consumers have moved, `status` is deprecated and removed.

Do not keep both fields indefinitely without an end plan. Expand-and-contract is a time-bounded migration strategy, not an excuse to maintain every legacy API forever.

## 14. Feature Flags and Canaries Can Aid Rollout

If a change can affect many requests, use a feature flag to choose implementations or route a portion of traffic to the new adapter.

Example:

~~~yaml
payment:
  provider: legacy
  new-provider:
    enabled: false
~~~

When enabling gradually, define:

- Conditions for selecting implementations.
- Audience or percentage of traffic shifted.
- How an in-flight transaction stays pinned to the provider that initiated it.
- Which metrics confirm the new adapter works properly.
- Conditions for automatic or manual rollout halt.
- How pending transactions are handled on rollback.

Do not use flags to hide two conflicting semantics. If the new provider handles authorization and capture differently from the old one, clarify contracts and migration before splitting traffic.

Flags also introduce configuration state. They must have owners, safe defaults, and removal dates once migration completes.

## 15. Measure Behavior Before and After

Automated tests are one piece of evidence. For operationally risky changes, compare metrics before and after:

- Use case success rate.
- Payment decline, pending, and unknown rates.
- Adapter error counts by category.
- Latency percentiles and timeouts.
- Retry counts and idempotency conflicts.
- Remaining callers on the old path.
- Contract failures in CI.
- Frequency of synchronized deployments.
- Business outcomes such as confirmed orders or notifications generated.

Do not inspect only aggregate error counts. Segment by adapter, version, request type, and rollout stage to detect regressions.

For sensitive data, log safe correlation IDs and metadata; never write tokens, card data, or private payloads into logs.

## 16. When Existing Tests Are Hard to Write

Legacy code may lack seams, rely on static state, or instantiate heavy infrastructure in constructors. Do not try to write a giant unit test mocking the entire system at once.

Proceed in steps:

- Use an integration test at an existing boundary to record key behavior.
- Create a small wrapper around the hard-to-replace dependency.
- Inject the wrapper into one caller.
- Use fakes for application logic once a seam exists.
- Shift tests from observing full implementations to boundary contracts.
- Keep a few end-to-end tests for high-risk journeys.

If tests only pass when booting the entire context, you may need one composition test protecting wiring alongside unit tests for pure logic. You do not have to make every class unit-testable in a single step.

## 17. Stop Criteria and Rollback

A refactoring step can stop when:

- Builds and relevant tests pass.
- Critical behaviors are protected.
- New contracts are tested.
- New dependencies are wired explicitly.
- No callers accidentally use the old path within the migrated scope.
- Metrics show no meaningful regression.
- Rollback steps can be explained clearly if issues emerge.

Rollback is not always as simple as flipping configuration. If a new adapter wrote data in a different schema or produced irreversible side effects, you need a data recovery plan and handling for in-flight transactions.

Before rollout, determine:
- Which data changed?
- Can the old implementation read it?
- Is dual-read or backfill required?
- Which provider completes in-flight requests?
- Can operations retry without creating duplicate side effects?
- Who decides to halt the rollout?

## 18. Common Mistakes

**Refactoring before writing tests.** Makes regressions hard to distinguish from legacy behavior. Record critical behaviors before changing code.

**Freezing all current behavior.** Tests can preserve bugs. Confirm semantics with owners and classify what to keep.

**Changing too many boundaries at once.** When failures occur, diagnosis scope is too wide. Pick one seam and one use case first.

**Testing only happy paths.** Errors, timeouts, and boundary inputs are where semantics shift. Protect branches with business impact.

**Testing implementations instead of contracts.** Tests coupled to internal details hinder refactoring. Assert observable behavior at boundaries.

**Using mocks unrepresentative of real providers.** Contract tests pass while adapter mapping is wrong. Add appropriate integration or sandbox tests.

**Creating ports that mirror SDK APIs.** Use cases stay locked to the provider. Define contracts around business needs.

**Keeping old paths indefinitely.** Unremoved adapters and flags accumulate complexity. Track callers and set retirement criteria.

**Rolling back without checking side effects.** Can create duplicate transactions or notifications. Use idempotency and explicit recovery procedures.

**Adding too many unfocused tests.** Slows pipelines and breeds flakiness. Choose tests by risk and layer responsibility.

## 19. Pre-Merge Review Checklist

| Question | Required evidence |
|---|---|
| Is the change scope small and clear? | Description of one boundary or use case |
| Was pre-refactor behavior recorded? | Characterization/regression tests |
| Were legacy bugs classified? | Semantics decisions with owner |
| Is the port application-owned and narrow? | Signatures do not expose SDK/ORM |
| Does the legacy adapter preserve behavior? | Contract and integration tests |
| Where are dependencies injected? | Composition-root wiring |
| Are failures and side effects tested? | Tests for declines, timeouts, retries |
| Are legacy consumers still compatible? | Contract matrix or migration plan |
| Are metrics and a rollback plan in place? | Dashboards, stop thresholds, recovery steps |
| Are there retirement criteria for old paths? | Caller inventory and removal conditions |

## 20. Practice Exercise

Select a use case currently coupled directly to a concrete implementation, such as a repository, payment SDK, or notification client.

Perform:

1. Draw the current dependency graph.
2. List success, error, and side-effect behaviors to preserve.
3. Write at least one test protecting each critical behavior.
4. Define a small port suited to the use case's needs.
5. Wrap the current implementation in an adapter.
6. Switch exactly one use case to constructor injection.
7. Run before/after tests and confirm equivalent outcomes.
8. Add contract tests for the adapter.
9. Document remaining callers using the old path and a migration plan.
10. Write rollback conditions and metrics to monitor.

Deliverables:

- Before and after dependency diagrams.
- Table of protected behaviors.
- New port and adapter.
- Before/after test results.
- Relevant build and test outputs.
- List of remaining risks.
- Plan for migrating next callers and removing the old path.

**Completion criteria:** the change has a narrow scope, critical behaviors are tested, dependencies are explicit, and adapters are replaceable within the defined contract. Refactoring an entire module in one pass is not required.

## Conclusion

Minimal implementation alongside behavior-preserving tests improves coupling while controlling risk in a running system. Understand and record behavior first, select one valuable boundary, introduce a small port, wrap the current implementation, and migrate callers incrementally via dependency injection. Unit, regression, integration, and contract tests protect different properties; select them by risk. Roll out in steps, track metrics, and prepare rollback plans before removing old paths. A small change backed by strong evidence builds a safe foundation for subsequent design improvements.
