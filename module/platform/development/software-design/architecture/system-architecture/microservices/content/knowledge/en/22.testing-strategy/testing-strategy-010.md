# Limitations of End-to-End Testing and Reducing Flakiness in Microservices

## Learning Objectives

After this lesson, learners can explain what end-to-end (E2E) testing verifies in a microservices system; identify why not every test scenario should be pushed up to the E2E layer; select high-value E2E scenarios; recognize root causes of flakiness (flaky tests); and design environments, data, async synchronization, observability, and CI pipelines for more reliable test outcomes.

## 1. The Nature of E2E Testing in Microservices

E2E testing begins at an entry point close to users or external systems (UI, API gateway, public API) and observes the final outcome of a business flow spanning multiple components. For instance, an order request may pass through Order Service, Payment Service, Inventory Service, message brokers, and each service's dedicated database.

A good E2E test answers: **"When services are wired together as in a real environment, does a critical business journey complete and produce the outcome users expect?"** That is a different kind of evidence from proving a Java method returns the right value, a service accesses a database, or two services conform to an API contract.

Suppose a purchasing flow looks like:

```text
Client -> API Gateway -> Order Service
                            |
                            v
                         OrderCreated event
                            |
                 +----------+----------+
                 |                     |
                 v                     v
          Payment Service        Inventory Service
                 |                     |
                 +----------+----------+
                            |
                            v
                    Order status: CONFIRMED
```

E2E can confirm that a customer creates an order, payment is recorded, stock is held properly, and the order's final status transitions to CONFIRMED. Yet one successful run does not prove all error branches, all event orderings, all race conditions, or every inter-service contract are sound.

## 2. Inherent Limitations of E2E

**Large scope makes diagnosis difficult.** When a scenario fails, the root cause could sit in the client, gateway, authentication, network, configuration, target service, message broker, data, or a third-party system. A message like "checkout failed" rarely reveals where the break occurred.

**High cost and execution time.** E2E requires spinning up multiple components, data, and environments. When hundreds of scenarios depend on one shared service cluster, the suite runs slowly, resists parallelization, and lengthens developer feedback loops.

**Lower reproducibility than local tests.** Clocks, consumer scheduling, network latency, queues, shared resource contention, retries, and eventual consistency cause observation timing to vary across runs.

**Cannot cover combinatorial state spaces.** Microservices span multiple API versions, error types, event processing orders, data partitions, and distributed states. Combinations explode rapidly; trying to test all of them via E2E is impractical.

**Environment dependency.** A test may turn red because staging lacks resources, exhausts quotas, has inconsistent config, or an external service blips—even when the code change under test introduced no bug.

**E2E does not replace non-functional testing.** A passing E2E flow does not automatically prove high-load performance, long-term fault resilience, security, per-API authorization controls, or whole-dataset correctness.

Hence, E2E should serve as **the validation layer for critical journeys and cross-service coordination**, not the place for all input validation, business rules, and edge cases.

## 3. Choosing the Right Testing Layer

| Test Layer | Primary Question | Suitable Examples |
| --- | --- | --- |
| Unit test | Are local rules right? | Pricing, discount codes, state transition rules |
| Component/service test | Does one service behave properly with controlled dependencies? | Order Service with real DB in Testcontainers and stubbed Payment API |
| Integration test | Is technical integration sound? | Repositories, Kafka producer/consumer, transactions, serialization |
| Contract test | Do both communicating sides agree on structure and semantics? | Required REST response fields, event schemas, error codes |
| E2E test | Does a cross-service business flow complete? | Place order → pay → reserve stock → confirm |

A pricing rule with 25 edge cases should be tested primarily via unit/component tests. An API contract with multiple statuses should be verified via contract tests. E2E only needs a few representative journeys proving services genuinely wire together cleanly.

There is no fixed unit/integration/E2E ratio for every project. The rule is to place verification at **the smallest layer that still proves the target risk**, then use fewer E2E tests to verify whole-system integration.

### Criteria for selecting an E2E scenario

Prioritize scenarios that simultaneously carry high business value, genuinely traverse multiple services, have clear start points and success criteria, cannot be fully proven at lower layers, and permit repeatable input setup.

Strong candidates include: login and authorization across the gateway; checkout or payment; async event-driven order processing; saga transactions with error compensation; idempotency paths ensuring retried requests avoid duplicate effects; and one key recovery path after a dependency is temporarily unavailable.

Poor candidates for E2E include: dozens of email format permutations, simple validation variants, individual tax branches, every HTTP status in one adapter, or internal database mapping details.

## 4. What Is a Flaky Test and Why Is It Dangerous?

A test is considered *flaky* when, **given the exact same code and expectations**, results alternate between PASS and FAIL across runs with no intentional change to the behavior under test. Outcomes vary due to timing, environment, execution order, or unintended shared state.

Flaky tests cause two direct harms:

1. False alarms waste team time investigating, rerunning pipelines, and conditioning engineers to ignore red builds.
2. Masking real defects: once everyone expects "just rerun to turn green," a severe regression gets dismissed as infrastructure noise.

Not every red test is flaky. If identical conditions consistently FAIL due to broken logic, that is a reproducible bug. If an external network truly dropped and the system had to handle it safely, a failing test may be a valid catch. Preserve evidence to tell them apart.

### Common sources of flakiness

| Source | Typical Symptom | Key Mitigation |
| --- | --- | --- |
| Race condition | Occasionally reads data before consumer finishes | Wait on state with timeout instead of fixed wait |
| Eventual consistency | API returns stale data right after an event | Bounded eventual consistency assertions |
| Shared data | Passes alone, fails in parallel | Dedicated namespace/ID per test, isolated data |
| Execution order | Test B passes only if A ran first | Complete setup and teardown per test |
| Clocks, timezones | Fails near midnight, month-end, or TZ shifts | Controlled clock, UTC baseline, fixed instants where possible |
| Overloaded infrastructure | Timeouts during peak CI hours | Adequate resource quotas, bounded concurrency, measure latency |
| Third-party dependencies | Random errors from sandboxes, quotas, rate limits | Stable fakes/sandboxes at lower layers; selective external E2E |
| Brittle test selectors | UI layout change breaks element lookup | Locators by role, label, or stable test-id |
| Retries and duplicate events | Record counts occasionally spike unexpectedly | Idempotency keys, assertions on business state |
| Incomplete cleanup | Next run reads leftover records | Confirmed cleanup, TTLs, and unique identifiers |

## 5. Designing Stable E2E Scenarios with Clear Structure

Every scenario should follow five parts:

1. **Arrange:** establish known preconditions, such as creating a test customer, an in-stock product, and a payment simulator with deterministic responses.
2. **Act:** submit the request through the public API/UI matching expected user entry points.
3. **Observe:** query the final business state via public APIs or defined observation points.
4. **Assert:** check key invariants, such as one order, one payment record, and stock deducted once.
5. **Cleanup:** release test-owned resources and data while ensuring late-arriving events do not pollute subsequent runs.

Example "customer places order successfully" case:

- Preconditions: authorized user; sufficient stock; payment simulator returns APPROVED; fresh order ID or request ID per run.
- Action: POST order creation through gateway with a unique idempotency key.
- Final expectations: order in CONFIRMED state, accurate total, payment recorded once, and stock reduced once.
- Timing condition: completes within a deadline aligned with system processing guarantees.
- Failure evidence: request/correlation IDs, trace logs, service states, and event emit/receive timestamps.

Assert on observable business outcomes. Never assert private method invocation counts inside E2E tests, as that locks tests to internal implementation details and breaks on valid refactoring.

## 6. Eliminating Fixed Sleeps and Handling Async Properly

This is one of the most common sources of flakiness in broker-backed systems:

```java
// Prone to flakiness: assumes consumer always finishes within 2 seconds.
api.createOrder(request);
Thread.sleep(2_000);
assertThat(api.getOrder(orderId).status()).isEqualTo("CONFIRMED");
```

If the consumer needs 2.1 seconds, the test FAILS despite valid business behavior. If it takes only 100 ms, the test wastes 1.9 seconds. Bumping sleep to 10 seconds misses the root cause and slows the suite.

Replace with bounded polling and eventual-consistency assertions, e.g., using JUnit 5, AssertJ, and Awaitility (illustrative code; project supplies API adapters):

```java
@Test
void orderIsEventuallyConfirmed() {
    String requestId = UUID.randomUUID().toString();
    OrderResponse created = api.createOrder(validRequest(requestId));

    await()
        .atMost(Duration.ofSeconds(30))
        .pollInterval(Duration.ofMillis(500))
        .untilAsserted(() -> {
            OrderResponse current = api.getOrder(created.id());
            assertThat(current.status()).isEqualTo("CONFIRMED");
        });

    assertThat(api.countPaymentsForOrder(created.id())).isEqualTo(1);
}
```

Choose deadlines from SLOs and real test environment latency; do not inflate them arbitrarily just to turn pipelines green. Polling must be read-only to avoid accidentally triggering extra side effects. With eventual consistency, assert **stable final states** and invariants; if valid intermediate states like PENDING → PROCESSING → CONFIRMED exist, tests must not fail merely by observing a valid intermediate state.

For streams or events with uncertain ordering, avoid asserting "event A must always precede B" unless the business contract genuinely mandates it. When verifying single effective execution, assert invariants such as "no duplicate payments" rather than broker delivery counts.

## 7. Controlling Data and Isolating Runs

Each E2E test should create its own sufficient data via APIs or controlled fixtures. Never rely on "default test account has balance left" or "product ID=42 always exists" if concurrent CI workers can mutate them.

Practical techniques:

- Attach unique run IDs/test IDs to resources, idempotency keys, queue consumer groups, or namespaces where suitable. Never share mutable users/carts/orders across concurrent cases.
- Keep tests order-independent: running alone, reversed, or in parallel preserves identical preconditions.
- Seed data must be versioned, semantically explicit, and scoped to authorized environments.
- Clean up in `finally` or teardown; resources still receiving post-teardown events need isolated namespaces and TTLs to prevent collisions.
- If one dependency cannot be isolated, restrict parallelism specifically for that test group and document why; never serialize the entire suite arbitrarily.
- Never query "latest record" across the whole environment to assert a test's outcome; always filter by that specific run's identifiers.

In microservices, a transaction rollback in the test runner process **cannot** roll back independent transactions inside Order, Payment, and Inventory Services. Thus, you need a cross-service cleanup strategy or ephemeral environments disposable after runs.

## 8. Making Test Environments Realistic Yet Controlled

Match the environment to the goal:

**Service/component tests:** one real service alongside real databases/brokers via Testcontainers, with external dependencies controllably simulated. This yields fast feedback and covers most failure modes without booting the whole system.

**Contract tests:** check request/response formats, event schemas, required attributes, version compatibility, and error-code interpretation between consumers/providers. Contract tests catch integration-breaking changes earlier than E2E.

**E2E in ephemeral or staging environments:** deploy the services mandatory for the business journey with explicit versions and config. Entry points should mirror production while using test data and stubbed or controllable sandbox payment/email integrations.

**Limited tests against real external systems:** reserve for critical integrations needing proof beyond organizational boundaries; run less frequently, avoid affecting real data, and clearly distinguish partner outages from internal regressions.

Pinning environment image/tags, migrations, feature-flag configs, and seed data to a test run simplifies investigation. Enforce resource limits, health/readiness probes, and dependency readiness checks before starting. An open TCP port does not guarantee database migrations, consumer subscriptions, or business readiness are complete.

## 9. Retries: Use Purposefully, Never Mask Bugs

Distinguish three kinds of retries:

1. **Application retries:** real runtime behavior on transient faults. Test behavior, timeouts, backoff, idempotency, and attempt bounds separately.
2. **Polling in assertions:** re-reading state until a condition holds or deadline expires. This is the right pattern for eventual consistency.
3. **Full test reruns on FAIL:** useful for gathering evidence on flakiness, yet automatically converting an initial FAIL into a final PASS and ignoring it masks real defects.

If pipelines permit reruns, preserve initial failure records, attempt counts, trace IDs, and causes; report such cases as "passed on retry" or "flaky suspected," never equating them with stable passes. Quarantine a test only with an owner, tracking issue, reinstatement criteria, and review deadline; never delete or skip silently.

Avoid retrying non-idempotent POSTs just to push a test forward. For order/payment creation, retries must rely on designed idempotency keys or duplicate-prevention mechanisms.

## 10. Diagnosing Failures Through Observability

A trustworthy E2E test must answer **which service failed and when**. At test start, create a test run ID or correlation ID; pass it in request headers or event metadata where supported. Services should propagate trace context across HTTP and message brokers.

On FAIL, retain at minimum:

- Test name, code/image/config versions, environment, start time, and deadline.
- Request ID, order ID, trace/correlation ID, and observed states.
- HTTP statuses, redacted error payloads, latencies, and timed-out dependency names.
- Relevant service logs/traces; event publish/consume and retry/dead-letter details if applicable.
- For UI tests: failure-point screenshots or snapshots alongside used locators.

A failure like "not CONFIRMED after 30 seconds" could be broken business logic, undelivered events, consumer retries, queue backlogs, or an infra timeout. Traces and intermediate states turn "unclear, try rerunning" into an actionable, fixable defect.

Never embed tokens, passwords, payment details, or personal data in CI artifacts. Redact sensitive fields when archiving requests/responses.

## 11. Building a Sensible Testing Pipeline

Layer the pipeline as follows:

| Stage | Test Suite | Feedback Expectation |
| --- | --- | --- |
| Developer machine & every commit | Unit, fast component/integration, contract tests | Catch logic and contract breaks early |
| Pull request | Small E2E smoke suite for critical journeys; safe to parallelize | Verify basic service coordination |
| Pre-release or scheduled | Expanded E2E, fault/recovery tests, version compatibility | Assess high-risk journeys |
| Controlled post-deploy | Synthetic checks or safe business health checks | Confirm critical paths stay operational |

Do not cram all E2E into every commit when costs are high and feedback is slow. Still, any path serving as a mandatory release condition needs a clear gate and failure-response plan.

Suggested completion criteria for an E2E smoke suite: reproducible preconditions, execution within agreed time limits, bounded timeouts, traces/IDs on failure, isolated data, controlled cleanup, and assertions grounded in business outcomes. Specific thresholds must derive from system requirements and operational metrics, never copied mechanically across teams.

## 12. Measuring and Managing Flaky Tests as Technical Debt

Track per-test and suite-wide metrics:

- **Flake rate:** conflicting outcomes on reruns under identical code/conditions divided by eligible observation run groups. Agree on the formula; do not label every FAIL as flaky.
- **Fail and pass-on-retry rates:** reflect pipeline noise and risk of masked defects.
- **p50/p95/p99 duration and timeouts:** reveal slowing tests or resource-starved environments.
- **Mean time to diagnose and fix:** reveals whether logging/tracing effectively supports investigation.
- **Top root causes:** races, test data, quotas, UI selectors, dependencies, app regressions—to prioritize fixes by team.

Process for handling a suspected flaky test:

1. Gather commit, config, run ID, and artifacts from the FAIL; never discard evidence.
2. Reproduce controllably on the same revision; run standalone and in parallel to spot data collisions.
3. Classify: genuine logic defect, eventual consistency timing, clock/time issues, environment, external dependency, or test code.
4. Fix root cause: await conditions, isolate data, stabilize dependencies, improve observability, or move the case down to a lower layer.
5. Re-run enough times to confirm stability per team policy, restore the gate, and keep measuring.

Increase timeouts only when data shows the old timeout fell below valid system bounds. Excessively large timeouts can hide real performance regressions needing resolution.

## 13. Example Test-Scope Decision for an Ordering Flow

Suppose Product Catalog, Order, Payment, and Inventory are four separate microservices communicating over REST and async events.

| Risk to Prove | Preferred Layer | Why |
| --- | --- | --- |
| Total price across combinations of taxes, fees, discounts | Unit/component | Many edge cases, fast and deterministic |
| Payment API renames a field or error code | Contract | Catches boundary communication breaks |
| Consumer reads events, updates DB, handles duplicates | Integration/component | Controls broker, DB, and duplicate events |
| Successful order from gateway to CONFIRMED | E2E smoke | Verifies cross-service path |
| Payment declined leaves order unconfirmed and stock restored | Selective E2E + component for error variants | Verifies critical coordination/compensation |
| Ten invalid customer email formats | Unit/API component | No need to boot multiple services |
| System recovers after prolonged broker outage | Dedicated resilience/integration + one controlled E2E | Needs bounded fault scenarios |

A small E2E suite proving key integration joints generally delivers a clearer release signal than a huge, slow suite coupled to shared state.

## 14. Mistakes to Avoid

- Writing hundreds of E2E tests for simple validation branches while neglecting unit/contract tests.
- Using arbitrary `Thread.sleep` durations for every async event.
- Sharing fixed accounts, orders, or data across concurrent CI workers.
- Letting tests depend on execution order or other tests seeding data.
- Auto-rerunning until green while discarding the original failure.
- Dismissing every timeout as infra error or bumping timeouts without metrics.
- Assuming test runner transaction rollbacks revert multiple services/databases.
- Asserting internal implementation details instead of business state.
- Quarantining flaky tests indefinitely with no owner.
- Reporting only "E2E failed" without request IDs, traces, and related state.

## 15. Pre-CI E2E Adoption Checklist

- [ ] Scenario protects a critical business journey genuinely needing cross-service verification.
- [ ] Simple logic and contracts are already verified at lower layers.
- [ ] Preconditions and data are isolated per run.
- [ ] Assertions target observable outcomes with bounded deadlines.
- [ ] Async steps await state rather than fixed sleeps.
- [ ] Reruns never mask initial FAILs; side-effecting operations use proper idempotency.
- [ ] Correlation IDs, logs/traces, and artifacts suffice for diagnosis.
- [ ] Tests are order-independent with sensible parallelism limits.
- [ ] Cleanup/TTLs and late-arriving event handling are defined.
- [ ] Pipeline placement, owner, and flaky-handling criteria are agreed upon.

## Conclusion

In microservices, E2E provides essential proof that services combine into a complete business journey, yet its broad scope makes it slow, hard to diagnose, and sensitive to time, data, and environment. The sustainable approach reserves E2E for high-value journeys; handles most scenarios through unit, component, integration, and contract tests; designs isolated data; awaits state with timeouts; and wires observability, failure triage, and flake metrics into CI. That way, a red result carries real meaning and teams can trust their release signals.
