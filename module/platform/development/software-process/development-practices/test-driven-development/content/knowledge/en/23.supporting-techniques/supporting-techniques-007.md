# Coordinating TDD with Risk-Based Exploratory, Performance, and Security Testing

In the **Supporting Techniques** chapter of the **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT** module, Test-Driven Development (TDD) builds behavior through the Red–Green–Refactor cycle. Tests first specify a concrete example or rule, code is added just enough to reach Green, and design is then improved while all relevant tests remain green.

However, TDD does not automatically uncover every unknown behavior, measure the system's load capacity, or prove an application safe against all forms of misuse. To obtain more complete evidence, teams must coordinate TDD with three complementary activities:

- **Exploratory testing:** proactively discovering unexpected behaviors, flawed assumptions, unpredictable usage flows, and unspecified edge cases.
- **Performance testing:** measuring response latency, throughput, resource utilization, and load sustainability.
- **Security testing:** checking trust boundaries, access control, input validation, configuration, and resistance to abuse.

Not every feature requires the same testing depth. Choose activities based on risk: impact if a defect occurs, likelihood of occurrence, exposure level, and difficulty of detection. TDD gives fast feedback for deterministic rules; exploratory, performance, and security testing catch classes of risk that isolated examples may not cover.

## Separating the Goals of Each Testing Activity

Each activity answers a different set of questions:

| Activity | Primary Question | Typical Evidence Collected |
|---|---|---|
| TDD and automated tests | Does the specified behavior hold for these inputs and states? | Repeatable assertions at unit, integration, or acceptance level |
| Exploratory testing | What happens when users combine actions in unforeseen ways? | New findings, session notes, reproduction steps |
| Performance testing | How does the system respond and use resources under representative load? | Latency percentiles, throughput, error rate, CPU, memory, database metrics |
| Security testing | Can untrusted users or components cross boundaries or leak data? | Authorization check results, config audits, code analysis, penetration tests, and reproduction evidence |

These activities complement each other. A unit test can verify an authorization policy for a specific role; exploratory testing can discover an action sequence causing the UI to retain the previous account's data; security testing can confirm the API denies another user from reading resources; performance testing can uncover an authorization query that increases latency at scale.

Do not treat any one test type as a total replacement for another. Increasing unit test count does not prove the system meets SLOs under load. A clean security scan report does not prove every business flow enforces authorization properly.

## Choosing Testing Depth by Risk

Before planning, identify assets to protect, critical behaviors, and consequences of failure. You can evaluate risk by examining:

- **Impact:** could a bug cause financial loss, data exposure, service outage, or wrong business outcomes?
- **Likelihood:** do new logic, complexity, recent changes, or incident history make defects probable?
- **Exposure:** is the feature publicly reachable over the Internet, accessed by many roles, or invoked by external systems?
- **Detectability:** is a bug easy to spot in unit tests or logs, or does it appear only under realistic load and data?
- **Recoverability:** can you roll back, retry, or restore data after a failure?

A simple ranking scores each factor as low, medium, or high, then prioritizes high-impact, hard-to-detect risks. Do not turn scores into artificially precise formulas; the goal is to help the team explain why a flow warrants extra testing.

| Risk | Example | Priority Activity |
|---|---|---|
| Clear business rules with many boundaries | Discount calculation, order state transitions | TDD, unit tests, property-based tests |
| Unpredictable user behavior | Shopping cart across tabs, repeated actions, browser back button | Exploratory testing and regression tests |
| High load or fast-growing data | Search, reporting, list APIs | Performance testing, profiling, and query testing |
| Sensitive data or complex permissions | Personal profiles, invoices, payment details | Security testing, authorization testing, and audits |
| External service dependencies | Payment gateway, email, identity provider | Contract/integration tests, sandbox, and timeout checks |
| Multi-layer changes | Checkout flow from API to database and message broker | Unit/integration tests plus select critical E2E tests |

A single feature can carry multiple risk types. For example, payments need TDD for pricing rules, exploratory testing for cart flows, performance testing for peak checkout times, and security testing for transaction access permissions.

## Start with TDD for Deterministic Behavior

When requirements are clear, write automated tests first for rules expressible as inputs and outputs. For instance, the system allows only the order owner or support staff with the proper role to read an order.

A small authorization policy:

~~~java
import java.util.Set;

record Actor(String id, Set<String> roles) {}
record Order(String ownerId) {}

final class OrderAccessPolicy {
    boolean canRead(Actor actor, Order order) {
        if (actor == null || order == null) {
            return false;
        }

        return actor.id().equals(order.ownerId())
            || actor.roles().contains("SUPPORT");
    }
}
~~~

JUnit 5 examples:

~~~java
import java.util.Set;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class OrderAccessPolicyTest {
    private final OrderAccessPolicy policy = new OrderAccessPolicy();
    private final Order order = new Order("customer-10");

    @Test
    void allowsOwnerToReadOrder() {
        Actor owner = new Actor("customer-10", Set.of());

        assertTrue(policy.canRead(owner, order));
    }

    @Test
    void deniesDifferentCustomer() {
        Actor anotherCustomer = new Actor("customer-20", Set.of());

        assertFalse(policy.canRead(anotherCustomer, order));
    }

    @Test
    void allowsSupportRole() {
        Actor support = new Actor("agent-3", Set.of("SUPPORT"));

        assertTrue(policy.canRead(support, order));
    }

    @Test
    void deniesMissingActor() {
        assertFalse(policy.canRead(null, order));
    }
}
~~~

These tests verify one part of the authorization contract. In a real system, you must also check that `Actor` is authenticated from a trusted identity, roles are assigned accurately, the API does not let callers spoof `ownerId`, and every resource-reading endpoint enforces the policy. A policy unit test alone does not prove the entire HTTP path applies the policy.

This is where TDD shines: every new authorization requirement can be described in a small test, run Red, implemented with minimal conditions to go Green, and refactored. Integration tests then verify that middleware, controllers, and repositories enforce that contract together.

## Using Exploratory Testing to Uncover the Unspecified

Exploratory testing is not randomly clicking around a UI. Testers learn the system while simultaneously designing and executing targeted experiments. They observe results, refine hypotheses, and uncover scenarios not covered by pre-scripted tests.

An exploratory testing session should include:

- **Goal or charter:** the question to explore, e.g., "Find ways the shopping cart could display wrong data when users switch accounts."
- **Scope:** permitted features, roles, environments, and data types.
- **Duration:** a focused period, often called a timebox.
- **Data and conditions:** test accounts, initial states, and dependencies.
- **Oracle:** how to recognize valid outcomes, including product rules, invariants, logs, or observable state.
- **Notes:** actions, data, outcomes, screenshots, or request IDs needed to reproduce.
- **Results:** findings, unclear questions, and automated tests to add.

Example charter:

~~~text
Goal:
Find data leakage bugs between two accounts when switching login sessions.

Scope:
Shopping cart, order details page, and purchase history.

Experiments:
- Log in to account A and add items to the cart.
- Open another tab, log out, then log in to account B.
- Return to the old tab and refresh the page.
- Use Back/Forward buttons and open A's order URL directly.
- Repeat after session expiration.

Oracle:
B sees only data belonging to B; the API must deny access to A's resources.

Notes:
Account, action steps, URL, response, timestamp, and correlation ID.
~~~

A charter guides exploration without forcing testers down a rigid script. When anomalies appear, they can branch out to isolate the triggering conditions.

## Turning Exploratory Findings into Repeatable Tests

A finding creates lasting value only when the team can understand and reproduce it. When exploratory testing uncovers a bug:

1. Record initial state, role, data, and concrete steps.
2. Confirm the observed outcome versus the required outcome.
3. Reduce the steps to the shortest reproducible sequence.
4. Determine the right layer to protect the behavior: unit, integration, API, or E2E.
5. Write a regression test before fixing if it reproduces reliably.
6. Run the test to observe Red, fix the bug for Green, and refactor.
7. Retain the charter or exploration notes if unautomated branches remain.

For example, an exploratory session discovers an old tab still shows account A's cart after logging in as B. You can turn that finding into:

- A unit test verifying the cart service always takes customer ID from the authenticated principal.
- An integration test verifying the API does not return another account's cart.
- An E2E test verifying the account-switching flow leaks no data between sessions.

Do not turn every exploratory action into an E2E test. Place regression tests at the lowest layer capable of reproducing the bug, and keep E2E tests for a handful of high-value end-to-end journeys.

## Coordinating Exploratory Testing with TDD on the Same Feature

A practical cycle might unfold as follows:

1. PO, developer, and tester clarify known behaviors.
2. Developer writes TDD tests for deterministic rules.
3. Tester explores unspecified flows, roles, and data combinations.
4. Team triages findings: product bug, unclear requirement, usability issue, or environment constraint.
5. For reproducible bugs, add regression tests at the appropriate layer.
6. Developer fixes via Red–Green–Refactor.
7. Tester re-explores the fixed area and adjacent flows for new regressions.

TDD and exploratory testing can run in parallel. Developers do not have to wait for a full exploratory session to finish before writing tests; testers do not need to wait for all unit tests to finish before probing usability and integration assumptions.

## Performance Testing Starts with Measurable Goals

Performance testing needs clear measurable questions. "The system must be fast" is insufficient for evaluation. Define meaningful metrics:

- **Latency:** response time; inspect percentiles such as p50, p95, and p99 instead of averages alone.
- **Throughput:** requests or transactions processed per unit of time.
- **Error rate:** rate of errors or timeouts under load.
- **Resource utilization:** CPU, memory, network, disk, and connection pools.
- **Saturation:** the point where a resource reaches capacity, causing latency or errors to spike.
- **Queue lag:** processing delay in queues or asynchronous pipelines.

Targets should derive from SLOs, product requirements, user behavior, and infrastructure capacity. Illustrative numbers in tests must be interpreted in context; never treat an arbitrary threshold as a production commitment.

For instance, a search API might need a p95 latency within an agreed threshold at expected load, with error rates below an acceptable limit. The test must specify data volume, concurrent users, request rate, warm-up period, and execution environment.

## Choosing Performance Test Types by Question

| Test Type | Purpose | Usage Example |
|---|---|---|
| Load test | Measure the system at expected load | Normal business-hours traffic |
| Stress test | Find limits and how the system degrades | Controlled load increases beyond expected levels |
| Spike test | Observe reaction to sudden load bursts | Rapid traffic surge following a campaign |
| Soak/endurance test | Detect degradation over time | Memory leaks, connection leaks, queue buildup |
| Scalability test | Assess scaling when adding resources | Increasing instance count and observing throughput |
| Benchmark | Compare a component or version under fixed conditions | Comparing algorithms or queries before/after optimization |

Do not run every performance test type for every change. A search algorithm change may warrant a benchmark; a connection pool change warrants load or soak testing; a UI tweak with minimal backend impact may need no performance suite at all.

## API Load Script Example

A k6 script can send requests to a search endpoint and assert responses against agreed thresholds:

~~~javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  stages: [
    { duration: '1m', target: 10 },
    { duration: '3m', target: 30 },
    { duration: '1m', target: 0 }
  ],
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<500']
  }
};

export default function () {
  const baseUrl = __ENV.BASE_URL;
  const response = http.get(
    baseUrl + '/api/products?query=notebook'
  );

  check(response, {
    'search returns success': (res) => res.status === 200
  });
}
~~~

In this example, p95 below 500 ms and error rate below 1% are merely illustrative syntax values. Before using, substitute appropriate SLOs, verify test data and infrastructure, and save a baseline for comparison.

A load test report must record application version, machine specs, database, dataset, virtual user count, stages, warm-up duration, and resource metrics. Without context, two runs are hard to compare and an apparent improvement might stem solely from environment differences.

## Using TDD for Deterministic Performance Decisions

TDD can protect rules affecting performance without turning unit tests into load benchmarks:

- Paginated queries must not return more than the page size.
- Filters must apply before transforming the entire dataset.
- Cache keys must distinguish tenants or users when data is private.
- Algorithms must stay within contracted item limits or service call counts.
- Batch processors must process the configured batch size.
- One request must not call the same dependency repeatedly beyond requirements.

For example, a unit test can confirm a service asks a repository for the right page and page size. It does not prove the SQL query has a good execution plan across millions of rows. That requires integration tests and profiling against a representative database.

Avoid assertions like "method must finish under 10 ms" inside ordinary unit tests. Execution time depends on CPU, JIT, machine load, and CI runners. Use dedicated benchmarks or controlled performance tests to measure speed.

## Security Testing Along Trust Boundaries

Security testing begins by understanding assets, actors, boundaries, and data flows:

- **Assets:** personal data, tokens, payment info, customer records, system secrets.
- **Actors:** authenticated users, unauthenticated users, staff, internal services, third parties.
- **Entry points:** APIs, UI, file uploads, webhooks, message consumers, batch imports.
- **Trust boundaries:** points where data or identity crosses from lower-trust zones into protected zones.
- **Abuse cases:** misuse or intentional boundary violations capable of causing harm.

Threat modeling helps list assumptions and risks before writing tests. For instance, STRIDE prompts teams to consider spoofing, tampering, repudiation, information disclosure, denial of service, and elevation of privilege. It is a guiding framework for asking questions, not a checklist replacing system analysis.

## Bringing Security Requirements into TDD

Many security requirements translate into deterministic behaviors:

- Unauthorized users cannot read another user's resources.
- Requests cannot choose their own tenant from caller-supplied fields when tenant must come from authenticated identity.
- Invalid inputs must be rejected before mutating state.
- Expired or revoked tokens must not be accepted.
- Webhooks must have signatures verified before processing.
- Secrets must never appear in responses or logs.
- Rate limits must apply per identifier or source according to policy.

Write tests for each contract before implementing. The authorization example earlier tested owner, other user, support role, and missing actor. Next, HTTP integration tests verify authentication middleware constructs a trustworthy `Actor` and controllers enforce the policy.

Never check only whether the UI hides a button. Users can call APIs directly. Permissions must be enforced server-side on every relevant access path.

## Layers of Security Testing

| Layer | What to Verify | Example |
|---|---|---|
| Unit | Authentication and authorization rules | Owner, role, token state |
| Integration | Wiring and component configuration | Middleware, sessions, ORM, serialization, security headers |
| API/contract | Caller-server boundary | Cannot read cross-tenant resources |
| SAST | Vulnerable patterns in source code | Dangerous data flows, unsafe APIs |
| Dependency scanning | Libraries with known vulnerabilities | Dependency versions and severity |
| DAST | Behavior of running application | Misconfigurations, endpoints, abnormal responses |
| Penetration testing | Attack chains and combined risks | Scoped, authorized, controlled testing |

Automated scanners find known issues, yet also produce false positives and false negatives. Findings require contextual review, impact verification, and documented remediation decisions. A clean scan does not guarantee the application is secure.

## Example: Testing Against Cross-Resource Access

An API accepts an order ID in the URL. Do not trust that a user is authorized merely because they know the ID. Policy unit tests form the first layer; integration tests must call the endpoint with another account's token and verify the server denies access.

~~~java
@Test
void customerCannotReadAnotherCustomersOrder() {
    String orderId = testData.createOrderFor("customer-A");
    String tokenForB = testData.issueTokenFor("customer-B");

    ApiResponse response = api.getOrder(orderId, tokenForB);

    assertEquals(404, response.statusCode());
}
~~~

The example uses 404 to avoid disclosing whether the resource exists; a real API might use 403 depending on its chosen contract. What matters is that the caller receives no order data and state remains unchanged.

Beyond the response, verify that an audit event or security log is recorded without logging tokens or sensitive payloads. Avoid logging full request headers when they may contain credentials.

## Security and Performance Can Conflict

A security control may add processing overhead; a performance optimization may weaken data boundaries if caching is misused.

Examples:

- Caching responses by URL while omitting tenant ID can serve another customer's data.
- Extending token lifetimes to cut authentication queries widens the exposure window if a token leaks.
- Skipping permission checks in batch jobs for speed can process out-of-scope data.
- Logging excessively to diagnose performance can expose sensitive information.
- Overly strict rate limits can disrupt legitimate users; overly loose limits fail to curb abuse.

When a change affects both areas, write tests for the security contract and measure performance in the same representative context. Never trade away an agreed security requirement solely to hit a benchmark number.

## Coordinating Activities in a Development Workflow

A risk-based workflow might look like this:

1. **Clarify requirements and risks:** identify behaviors, data, roles, expected load, and external dependencies.
2. **Write TDD tests for clear rules:** use unit or property tests for deterministic logic.
3. **Run exploratory testing:** probe unclear assumptions and unspecified behavior combinations.
4. **Convert findings into tests:** write regression tests before fixing reproducible bugs.
5. **Run appropriate security checks:** verify permissions, inputs, configs, and dependencies at relevant boundaries.
6. **Measure performance when risky:** use benchmarks, load, or soak tests with representative data and environment.
7. **Integrate and verify flows:** run select high-value integration/E2E tests.
8. **Evaluate results:** classify defects, false positives, environment limits, and remaining risks.
9. **Save evidence:** automated tests, charters, measurements, scan reports, and triage decisions.

Not every step runs on every commit. Unit test loops run continuously; exploratory sessions are scheduled by feature or risk; performance and security suites run on relevant changes, in CI, or pre-release. Checks protecting critical data and access control should be automated early rather than left to a final manual review.

## Example Applied to a Checkout Feature

A checkout change might involve these risks:

| Risk | TDD/Automated Tests | Complementary Activity |
|---|---|---|
| Incorrect total when discounts apply | Unit/property tests for pricing rules and boundaries | Exploratory tests with varied cart edits |
| User reads another account's order | Policy unit tests and API integration tests | Security review/DAST on resource endpoints |
| Slow checkout with many line items | Unit tests for batch/call limits; query integration tests | Load test across user counts and cart sizes |
| Payment timeout leaves order in bad state | State-transition unit tests and fake gateway | Exploratory testing of retries; sandbox integration tests |
| Duplicate events on retry | Property/idempotency tests | Broker integration testing and repeated-load runs |
| Logs contain sensitive payment data | Unit/integration tests for masking | Security review of logs and observability config |

From this table, the team does not need one E2E test per row. Place tests at the lowest layer sufficient to verify each rule and add E2E tests only for select key journeys like successful and declined payments.

## Interpreting Results and Triaging Findings

Outputs from these activities take different forms. Agree on a classification scheme:

- **Defect:** actual behavior violating a contract or requirement.
- **Risk/observation:** weakness or unverified assumption without enough evidence to classify as a bug yet.
- **Environment issue:** environment, data, or tooling skewing results.
- **False positive:** tool flags an issue whose analysis shows no viable impact path.
- **Performance regression:** metric degrades beyond an agreed threshold or baseline.
- **Security finding:** vulnerability or weak configuration whose severity and scope need assessment.

Each finding should include reproduction conditions, version, environment, impact severity, and evidence. For automatable bugs, add regression tests. For performance issues, save the load script and baseline. For security findings, document the asset, boundary, minimal necessary exploitation conditions, and remediation.

Do not label every tool warning a critical bug, nor ignore warnings simply because functional tests are green. Analyze by risk and record rationale for decisions.

## Organizing Feedback Loops and CI

A pipeline can be layered to balance speed and coverage:

| Stage | Suitable Checks | Goal |
|---|---|---|
| During development | Unit, property, component tests | Fast feedback on logic |
| Pre-commit | Unit suite, lint, lightweight security checks | Catch obvious issues early |
| Pull request | Unit, integration, contract, SAST, and dependency scans | Verify changes alongside boundaries |
| Scheduled or pre-release build | Critical E2E, DAST, risk-based load/performance suites | Confirm journeys, security, and load |
| Periodic or post-major-change | Soak, stress, scoped penetration testing | Uncover long-term risks and complex failure chains |

Cost-based pipeline layering does not mean deferring every critical check. If a change directly touches authentication, authorization, or sensitive data handling, run appropriate security checks inside that pull request. If an algorithm change heavily impacts queries or complexity, measure performance before merging.

## Common Coordination Mistakes

- **Relying solely on TDD:** known examples are well tested, yet unexpected behaviors and system-level risks are missed.
- **Manual exploratory testing only:** discovered bugs reappear if not converted into regression tests.
- **Measuring only average latency:** high percentiles and error rates under load get hidden.
- **Setting arbitrary performance thresholds:** tests fail or pass without reflecting real SLOs or load.
- **Running security scans only before release:** authorization or input-handling bugs persist across many changes.
- **Assuming hiding UI features suffices for security:** APIs can still be invoked directly.
- **Automating every exploratory finding as E2E:** suites become slow, hard to diagnose, and flaky.
- **Using uncontrolled production data:** risks data exposure and unintended side effects.
- **Ignoring false positives or false negatives:** tool outputs go unreviewed in context.
- **Leaving findings unowned:** discoveries are logged without leading to decisions or fixes.

## Pre-Completion Feature Checklist

- Deterministic business rules have TDD tests.
- Key invariants and edge cases are verified.
- Exploratory charters exist for unclear behaviors or flows.
- Exploratory findings have reproduction steps and triage classifications.
- Reproducible bugs are converted into regression tests at the right layer.
- SLOs and representative loads are defined where performance is a risk.
- Performance tests measure percentiles, throughput, errors, and required resources.
- Access permissions are verified at the server and API, not just the UI.
- Sensitive data, tokens, logs, and dependencies are reviewed along trust boundaries.
- Security findings are verified and have remediation decisions.
- Integration/E2E tests focus on select key cross-layer flows.
- Test data and environments are isolated and reproducible.
- CI runs checks matched to change type and risk level.
- Remaining risks and environment limits are clearly documented.

TDD establishes a rapid-feedback foundation for rules expressible via examples and properties. Exploratory testing uncovers unanticipated behaviors; performance testing shows how the system behaves under load; security testing validates trust boundaries and access controls. By selecting testing depth according to risk, turning findings into regression tests, and placing each activity at the right layer, teams keep Red–Green–Refactor fast while gathering realistic evidence of whole-system quality.
