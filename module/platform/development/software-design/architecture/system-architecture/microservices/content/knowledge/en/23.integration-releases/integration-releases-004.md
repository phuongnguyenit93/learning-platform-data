# Quality, Contract, Security, and Architecture Checks in CI

> **Topic:** Software Design · System Architecture · Microservices  
> **Group:** Integration and Releases  
> **Goal:** Build a Continuous Integration (CI) system fast enough to help developers integrate code frequently, yet strong enough to block functional bugs, breaking service contract changes, security vulnerabilities, and architectural violations before changes reach the main branch or release.

## 1. CI Is More Than Running Unit Tests

In a microservices system, a small change in Order Service can cause failures elsewhere even when Order Service builds cleanly on its own:

- Renaming a field in a JSON response breaks Web Client or Billing Service deserialization.
- Renaming the **OrderConfirmed** event or changing field interpretation causes consumers to process orders incorrectly.
- Adding a library with a known vulnerability or one yanked from its upstream source.
- Referencing an internal package of Payment Service directly, creating an invalid architectural dependency.
- Modifying a query so p99 latency spikes, while unit tests remain green.
- Running a database migration incompatible with currently running Pod versions.
- Misconfiguring the pipeline to leak credentials or allow untrusted code to run with production deploy permissions.

**Effective CI must protect both the quality of the individual service and the integration integrity of the entire system.**

A pipeline can combine several categories of signals:

1. **Quality:** does the code build, run correctly, and meet quality standards?
2. **Contract:** does the change remain compatible with consumers/providers and stored data?
3. **Security:** do code, dependencies, configuration, and artifacts violate security policies?
4. **Architecture:** do dependency structures and module/service boundaries adhere to architectural decisions?
5. **Delivery readiness:** can the artifact be deployed with verified provenance, repeatability, and rollback capability?

CI does not completely replace production testing, canaries, or post-deploy monitoring. It is **a series of automated quality gates**, acting early so defects are cheaper to fix and release risks are reduced.

## 2. Concepts: Pipeline, Stage, Check, Quality Gate

- **Pipeline:** a collection of jobs triggered by events such as a pull request, push to main, or release tag creation.
- **Stage/job:** a group of steps sharing a purpose, such as build, unit tests, contract verification, or security scans.
- **Check:** a verification step with a deterministic output such as PASS/FAIL or an error report.
- **Quality gate:** a rule deciding whether to permit merging or promoting an artifact based on check results and policies.
- **Artifact:** an immutable build output such as a JAR, OCI image, SBOM, or report tied to a commit and build run.
- **Evidence:** data substantiating a decision, such as test results, API diffs, SCA reports, artifact signatures, and provenance.
- **Policy exception:** an approved exception with an owner, scope, expiration, and mitigations; not disabling checks wholesale.

A solid pipeline must be **reasonably deterministic, rerunnable, easy to diagnose, and explicit in its outcomes**. A check that flaps between green and red without cause due to shared environment interference is an impediment, not a quality guarantee.

### 2.1. PR CI Differs from Release Pipelines

The **PR pipeline** prioritizes fast feedback and blocking dangerous changes: compilation, formatting, unit tests, architecture rules, API compatibility, fast security checks, and critical component tests.

The **main branch/release pipeline** can run full integration tests, contract verification, image/IaC checks, SBOM generation, artifact signing, and provenance emission. **Nightly/scheduled pipelines** can run fuzz tests, extended DAST, soak/load tests, or deep security analyses; however, critical findings still require proper release-blocking policies rather than being ignored merely because they ran overnight.

**CD/deployment** handles promotion, smoke tests, canaries, feature flags, and rollbacks. CI should produce artifacts trustworthy enough for CD to consume, rather than each environment rebuilding a different version.

## 3. Layered Pipeline Architecture

A reference design:

~~~text
Pull Request / Commit
        |
        v
[Source integrity + permissions + change detection]
        |
        v
[Format / Lint / Compile / Static analysis] -----> Fast feedback
        |
        +-------------------+-------------------+
        |                   |                   |
        v                   v                   v
[Unit tests]      [Architecture rules]    [SAST/Secret/SCA]
        |                   |                   |
        +-------------------+-------------------+
                            |
                            v
           [Component / Integration tests]
                            |
              +-------------+--------------+
              |                            |
              v                            v
       [API contracts]            [Event contracts]
              |                            |
              +-------------+--------------+
                            |
                            v
                [Migration/compatibility]
                            |
                            v
                  [Build immutable artifact]
                            |
                            v
            [SBOM / Image & IaC scan / Sign]
                            |
                            v
                     [Policy gate]
                            |
               +------------+-------------+
               |                          |
             PASS                        FAIL
               |                          |
               v                          v
       Ready for promotion         Block + actionable
                                   feedback/evidence
~~~

This represents **logical dependencies**, not strictly sequential execution. Independent jobs can run in parallel. The optimal sequence typically **fails fast on cheap steps before executing expensive ones**. Developers should not wait 20 minutes for an environment test just to learn their code does not compile.

### 3.1. Feedback Latency Is an Architectural Property

A CI run taking 45 minutes on every PR encourages developers to batch large changes, delays feedback, and increases integration conflict risks. Conversely, an instant pipeline that fails to catch breaking contracts is equally unhelpful.

Measure:

- Time from push to **first actionable failure**.
- Median/p95 PR CI completion time.
- Ratio of code failures vs. infrastructure/flaky test failures.
- Number of pipeline retries that yield no new information.
- Rate of changes merged and subsequently rolled back due to defects catchable earlier.
- Coverage of critical risks, not just line coverage.

Target timings are set by the team and infrastructure; no single fixed number fits every project.

## 4. Building Value-Driven Test Layers

### 4.1. Unit Tests — Numerous, Fast, Isolated

Unit tests verify business rules and edge cases without requiring networks, real databases, or containers. Focus on decisions easily broken by code changes: limits, state transitions, rounding, authorization predicates, and timeout-budget calculations.

Illustrative Java/JUnit example:

~~~java
class PaymentRetryPolicyTest {

    private final PaymentRetryPolicy policy = new PaymentRetryPolicy(3);

    @Test
    void shouldStopAfterMaxAttempts() {
        assertFalse(policy.canRetry(3, true));
    }

    @Test
    void shouldNotRetryOnValidationError() {
        assertFalse(policy.canRetry(1, false));
    }

    @Test
    void shouldRetryTransientFailureWithinBudget() {
        assertTrue(policy.canRetry(2, true));
    }
}
~~~

Example contract: the second parameter indicates whether the error is retryable; the count passed represents attempts already used. Method names depend on the application. The key point is **testing rules via inputs and outputs**, rather than coupling unit tests to exact invocation counts of internal methods.

Do not treat 90% test coverage as absolute proof: 100% line coverage can still miss error branches, concurrency bugs, or business invariants. Use coverage as a **supplementary signal**, prioritizing tests for new/modified code and high-risk branches.

### 4.2. Component/Slice Tests — Framework-Adjacent Yet Fast

For example, in Spring, **@WebMvcTest** verifies HTTP mapping, validation, status codes, and serialization in the web layer. For APIs, check:

- Valid requests return expected status codes, content types, and JSON structures.
- Invalid validation requests are rejected with machine-readable errors.
- Missing credentials return 401; insufficient permissions return 403 where appropriate.
- Endpoints do not leak stack traces, tokens, or private data.
- Idempotency keys, pagination, and error semantics follow the contract.

Application services may be mocked to test the web boundary, but **never use mocks to claim that real database transactions or message brokers work properly**.

### 4.3. Integration Tests — Verifying Real Boundaries

Especially critical for microservices:

- ORM mappings, migrations, and indexes/unique constraints against production-like databases.
- Kafka/RabbitMQ serialization, acknowledgments, retries, duplicates, and DLQs.
- HTTP client timeouts, TLS, and downstream error translation.
- Transactions/outbox, atomicity, and idempotency under retries.
- Cache expiry, locking, or optimistic concurrency.

Testcontainers can spin up PostgreSQL/Kafka to minimize divergence between test and production environments:

~~~java
@Testcontainers
@SpringBootTest
class OrderRepositoryIntegrationTest {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16");

    @Autowired
    OrderRepository repository;

    @Test
    void shouldRejectDuplicateBusinessKey() {
        repository.saveAndFlush(newOrder("ORDER-42"));
        assertThrows(
            DataIntegrityViolationException.class,
            () -> repository.saveAndFlush(newOrder("ORDER-42"))
        );
    }
}
~~~

This is an **abbreviated example**: **newOrder** is project-defined; **@ServiceConnection** requires a compatible Spring Boot version and matching Testcontainers setup. Real tests must explicitly manage state/transaction cleanup and ensure schemas are migrated. Never use illustrative tests as complete production snippets.

### 4.4. End-to-End Tests — Few, Covering Critical Journeys

E2E tests add value for flows such as **login → create order → simulated payment → confirmation**. However, running thousands of E2E tests against a shared environment quickly becomes slow and flaky. Practices:

- Maintain a small set of critical smoke/happy-path and failure-path journeys.
- Use isolated test data, idempotency, and cleanup.
- Mock external third-party systems outside your control when necessary; explicitly document coverage limits.
- Run production-like E2E only in controlled environments, never using production credentials.
- Investigate root causes of flakiness instead of infinitely retrying until green.

The **testing pyramid** is an economic guideline: many fast tests at lower layers, fewer at broad cross-service integration layers. Never use the pyramid shape as an excuse to skip tests that genuinely catch critical risks.

## 5. Quality Gates for Source Code

Common steps:

1. **Build/compile:** dependencies resolve cleanly; no ignoring critical compiler warnings defined by the team.
2. **Format/lint:** coding conventions, catching unused imports, API misuse, and obvious code smells.
3. **Static analysis:** catching null dereferences, resource leaks, concurrent access hazards, dangerous regexes, and excessive complexity where relevant.
4. **Tests:** unit, component, and integration tests; results exported in CI-readable formats.
5. **Coverage:** enforced per policy on new code and critical modules; avoid mechanical gates that inflate coverage on trivial code while leaving core logic untested.
6. **Mutation testing (selective):** checks whether tests detect logic alterations; usually suited to deep jobs due to high runtime cost.
7. **Build reproducibility:** identical commits, dependency locks, and deterministic environments produce equivalent artifacts where supported.

A **quality gate should emit actionable error messages**: file/line, rule, report link, reproduction steps, and owner. A vague "low quality score" without pointing to what needs fixing will rapidly be dismissed as noise.

## 6. Contract Testing: Why Testing a Service Alone Is Insufficient

In microservices, services evolve and deploy independently. A **contract** is the agreed set of assumptions between consumer and provider, encompassing schemas, status codes, error semantics, authentication, message formats, ordering, and guaranteed behaviors.

Example Order API response:

~~~json
{
  "id": "ORD-1001",
  "status": "CONFIRMED",
  "totalAmount": 590000,
  "currency": "VND"
}
~~~

Billing Service reads **totalAmount**. Renaming it to **amount** without a compatibility period can break Billing Service even though Order Service passes all its unit tests.

**Contract testing catches discrepancies at communication boundaries.** It does not replace full integration testing, as a payload can match the schema while transactions still fail business logic.

## 7. API Contracts: OpenAPI, Schemas, and Backward Compatibility

### 7.1. Contract-First or Code-First

Two approaches exist:

- **Contract-first:** design the OpenAPI spec upfront, review diffs, then implement and test.
- **Code-first:** generate OpenAPI from controllers and annotations, then diff against the published baseline.

What matters is not picking an absolute "right" method, but **having a versioned contract artifact verified in CI** so API documentation never drifts from the code.

Abbreviated OpenAPI example:

~~~yaml
openapi: 3.0.3
info:
  title: Order API
  version: "1.0"
paths:
  /orders/{id}:
    get:
      operationId: getOrder
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Order details
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
components:
  schemas:
    Order:
      type: object
      required: [id, status, totalAmount]
      properties:
        id: { type: string }
        status: { type: string, enum: [PENDING, CONFIRMED, CANCELLED] }
        totalAmount: { type: integer, format: int64 }
        currency: { type: string }
~~~

Published specs must specify rules on currency units, nullability, pagination, error contracts, authentication, status transitions, and size/rate limits. OpenAPI describes structural details well but **does not automatically enforce all business behaviors**.

### 7.2. Changes That Can Break Clients

| Change | Risk |
|---|---|
| Removing an endpoint or changing method/path | Old consumers cannot locate the API |
| Removing/renaming a field used by consumers | Deserialization or logic fails |
| Changing type from integer to string | Breaks client parsers |
| Making a previously nullable field always non-null | May be wire-compatible, yet check consumer assumptions |
| Making an optional request field required | Old consumers omitting it will fail |
| Adding a new enum value | Can crash clients using exhaustive switch statements |
| Changing HTTP error status/semantics | Clients retry incorrectly or show wrong errors |
| Changing access permissions/scopes | Old clients may receive 401/403 |
| Changing pagination/ordering behavior | Clients may duplicate or skip records |
| Adding an optional response field | Usually tolerated, though strict parsers may fail |
| Adding an optional request field | Usually low risk; check validation and defaults |

Classifying changes as **breaking/non-breaking** must account for both the published contract and actual active consumers. API diff tools detect structural shifts, yet often miss semantic changes such as "totalAmount is now in cents instead of VND".

### 7.3. Setting Up API Gates

~~~text
New API spec
    |
    v
Validate syntax/schema
    |
    v
Compare against published baseline
    |
    +--> Breaking change? --> FAIL or explicit versioning plan
    |
    v
Contract tests / provider verification
    |
    v
Publish versioned spec + evidence
~~~

The baseline should be the **API version actively used by consumers**, not merely the file on main. If main recently accepted another undeployed breaking change, comparing only against main may miss breakages affecting live clients.

## 8. Consumer-Driven Contracts (CDC)

In consumer-driven contracts, consumers specify the exact interactions they rely on from a provider. **Pact** is a popular tool, though the contract concept applies across tools and languages.

~~~text
Billing Service (Consumer)
    |
    | writes contract: GET /orders/{id} returns
    | id, status, totalAmount with exact types
    v
Contract artifact / broker
    |
    v
Order Service (Provider)
    |
    | Verify provider satisfies interactions
    v
Result published, compatibility decision
~~~

Typical steps:

1. Consumer tests publish a contract tagged with the consumer's version.
2. Provider CI fetches relevant contracts and runs verification against the provider.
3. Verification results are recorded against the provider version and corresponding contracts.
4. Deploy/merge gates evaluate against the **set of deployed or planned consumers**, not merely an arbitrary latest version.
5. For breaking changes, the provider supports both formats if needed, waits for consumers to migrate, and then retires the old format.

A passing CDC test proves a specific interaction aligns with the mock/provider at test time, but **does not prove every business branch is tested**. Providers still need independent tests for validation, authorization, error paths, and database transactions.

### Why Not Just Stub the Provider?

Consumer tests using hand-written stubs stay green forever even after the provider diverges. CDC's value comes from **provider verification against the exact same published contract** linked to deployable versions.

## 9. Async Contracts: Kafka/RabbitMQ and Event Schemas

Event-driven microservices carry contracts just as strict as HTTP:

~~~json
{
  "eventId": "evt-123",
  "eventType": "OrderConfirmed",
  "eventVersion": 2,
  "occurredAt": "2026-11-12T08:00:00Z",
  "aggregateId": "ORD-1001",
  "payload": {
    "orderId": "ORD-1001",
    "amount": 590000,
    "currency": "VND"
  }
}
~~~

Verify:

- **Schema compatibility:** field additions/removals, defaults, nullability, enums, types.
- **Semantic compatibility:** does amount keep the same unit? Are timestamps in UTC?
- **Envelope:** eventId, eventType, schemaVersion, correlationId, and trace context per policy.
- **Delivery semantics:** can consumers tolerate **at-least-once** delivery and duplicates?
- **Ordering:** do messages for the same aggregate require strict ordering? Are partition keys stable?
- **Reprocessing:** can new consumers read older events still inside topic retention?
- **Error handling:** retries, poison messages, DLQ, idempotency, and backfills.

With Avro/Protobuf/JSON Schema, a **Schema Registry** or schema comparison tool can enforce compatibility. Modes like backward/forward/full depend on serialization format and rules; **schema compatibility does not automatically equal business semantic compatibility**.

For example, renaming **OrderConfirmed** to **PurchaseAccepted** without preserving legacy consumer routing is a breaking change even if the payload shape is identical. CI must test event type routing and consumer contracts, not just JSON parsing.

### 9.1. Expand–Migrate–Contract for Events

1. The provider releases a version supporting old consumers or supplies new fields alongside old ones.
2. Consumers support both old and new formats during the transition period.
3. Monitor consumption, DLQs, and version distribution.
4. Remove old fields/events only once telemetry proves no legitimate consumers still depend on them.

Never expect all services to deploy at the exact same second to dodge compatibility issues.

## 10. Database Contracts Must Also Be Checked

The database acts as a temporal shared boundary between old and new code during rolling deploys. A migration may execute before every instance is upgraded.

**Dangerous** example:

~~~sql
-- Old version reads column total_amount
ALTER TABLE orders DROP COLUMN total_amount;
~~~

If old Pods remain running, queries will fail. Replace with **expand–migrate–contract**:

1. **Expand:** add new columns/schemas compatible with running binaries without immediately dropping old columns.
2. **Migrate:** dual-read/dual-write or controlled backfill, verifying data and consistency.
3. **Switch:** deploy code/consumers using the new structure once data and version readiness are confirmed.
4. **Contract:** drop the old structure in a later release after no old consumers remain.

CI should run migrations against both an **empty database** and a **database populated with schema/data representative of the prior version**, test rollback/recovery strategies, and flag long table-locking DDL operations. Tools like Flyway or Liquibase manage versioned migrations, yet do not automatically guarantee backward compatibility or short lock durations.

For major changes, add a **performance/migration rehearsal** in a production-like environment before promotion.

## 11. Security Checks in CI: Defense in Depth

Security is never a single job named **security-scan**. Different risk classes require distinct signals.

| Check Type | Detects | Limitations |
|---|---|---|
| **Secret scanning** | Tokens, private keys, or credentials leaked in repo/diff | Cannot catch every secret; Git history and artifacts may still hold leaks |
| **SAST** | Dangerous code patterns: injection, deserialization, path traversal, crypto misuse | False positives/negatives; does not verify full runtime behavior |
| **SCA/dependency scan** | CVEs and issues in direct/transitive dependencies | Relies on advisory databases and package/version mapping |
| **SBOM generation** | Inventory of software components and versions | An SBOM is an inventory; it does not prove an artifact is secure |
| **License policy** | Dependencies violating licensing policies | Requires legal/organizational policy interpretation |
| **IaC scan** | Overly permissive security groups, disabled encryption, excessive IAM privileges | Does not prevent live runtime configuration drift |
| **Container image scan** | Vulnerabilities in OS packages and application dependencies | Needs image digest/layer context and actual exploitability analysis |
| **DAST/API security tests** | Runtime bugs, misconfigurations, certain injections | Does not replace threat modeling or business logic testing |
| **Policy-as-code** | Mandatory rules like denying privileged containers or enforcing registry allowlists | Flawed policies can block valid deploys or let gaps slip |
| **Provenance/signature verification** | Build origin, artifact integrity, and promotion chain | Does not prove application logic is bug-free |

A pipeline can run **fast secret scan + SAST** on PRs, **SCA and IaC/image scans** on PRs or builds, and **deep DAST/pen testing** on deployed artifacts in test environments. Never wait until post-deploy to discover leaked secrets in a commit.

### 11.1. Secret Scanning and Leak Response

If credentials are found in a commit:

1. Block merge per policy.
2. **Revoke/rotate the exposed secret**; removing it from the current branch does not guarantee nobody saw it.
3. Purge the secret from code and configuration; move it to a Secret Manager or workload identity flow.
4. Audit exposure scope across CI logs, artifacts, PR comments, and related branches.
5. Log an incident/audit record per policy; avoid copying raw secrets into scan reports.

In CI logs, tooling should **redact** sensitive values. Never dump full environment variables or enable verbose shell tracing when credentials are present.

### 11.2. SAST Does Not Replace Authorization Tests

Code free of injection patterns can still let Alice read Bob's orders. **BOLA/IDOR**, tenant isolation, or business logic flaws require dedicated tests:

~~~text
Given: Alice is authenticated
When:  GET /orders/ORDER-OF-BOB
Then: 403 or appropriate resource-hiding policy
And:  Bob's data is not returned
~~~

Test **same-scope but cross-owner** access scenarios, not merely "valid token" vs. "missing token".

## 12. SCA, SBOM, CVEs, and Risk Triage

A Java service's dependencies span direct libraries, transitive dependencies, build plugins, base image packages, and runtime components. SCA uses advisories to flag vulnerable versions.

Avoid setting a blanket rule that **every HIGH severity CVE fails every PR forever**, which eventually drives teams to disable scanners. A pragmatic policy weighs:

- **Severity** and impact type.
- Whether the dependency actually lands in the **runtime artifact** or only test/build-time scopes.
- **Exploitability/active exploitation** and trigger conditions for the specific workload.
- Whether the service is internet-facing or processes sensitive data.
- Availability of a patch or valid mitigation.
- Whether the vulnerability is newly introduced relative to an **approved baseline**.
- Remediation SLAs by risk tier and exception expiration dates.

For example, a new actively exploited vulnerability in the runtime path of an internet-facing Payment API warrants a **hard fail**. An advisory affecting a test-only library excluded from the runtime image can follow a different SLA. Claims of **reachable/not reachable** require evidence; a scanner failing to trace a call path does not guarantee absolute safety.

An **SBOM** (Software Bill of Materials) should be generated bound to the **artifact digest** and stored as build evidence. Use standard formats like CycloneDX or SPDX matching your ecosystem. SBOMs enable rapid queries like "which services use library X?" when new vulnerabilities emerge post-release.

### 12.1. Protecting the Software Supply Chain

CI is high-value infrastructure because it builds and signs artifacts:

- Pin dependency versions using lockfiles or dependency management/BOMs.
- Avoid builds depending on drifting "latest" artifacts.
- Control repositories and package provenance; reject packages from untrusted sources.
- Never grant untrusted pull requests automatic access to **deploy secrets**.
- Use **short-lived credentials / workload identity / OIDC federation** where supported.
- Scope token permissions for workflows, runners, and artifact registries.
- Produce immutable artifacts bound to commit SHAs, build runs, SBOMs, provenance, and signatures per policy.
- When promoting from staging to production, **promote the exact same digest**; never rebuild from source.
- Verify signatures and provenance at deployment time if your organization runs admission controls.

For workflows invoking third-party actions/plugins, pin versions per policy, and in sensitive environments pin **full commit SHAs** under governance to mitigate upstream tampering.

## 13. Validating IaC, Containers, and Deployment Manifests

An application passing unit tests can still be deployed insecurely with:

- Containers running as root unnecessarily.
- Privileged mode or overly broad hostPath mounts.
- Kubernetes service accounts bound to cluster-admin.
- Public LoadBalancers or security groups exposing admin ports.
- Secrets printed in environment variables/logs or committed in files.
- Missing resource requests/limits or misconfigured readiness/liveness probes.
- Missing NetworkPolicies or ingress open to all sources.
- Mutable **latest** image tags breaking artifact traceability.

Pipelines should execute:

1. **Parse/validate** manifests, Helm charts, or Terraform plans.
2. **Schema validation** against the target Kubernetes API version/components.
3. **Policy-as-code** checks enforcing non-negotiable rules.
4. **IaC security scans** covering IAM, networking, encryption, and secret exposure.
5. **Environment diff/review:** inspect exact changes before applying.
6. **Post-deploy verification:** verify live configuration rather than trusting source files alone.

Distinguish **configuration policies** (e.g., workloads must not run privileged) from **architecture policies** (e.g., Payment domain services must not directly query the Order database).

## 14. Architecture Tests: Turning Principles Into Code

Architecture drift occurs when code compiles cleanly yet incremental changes erode chosen boundaries.

Example in a layered architecture:

~~~text
com.example.order
  ├── api
  ├── application
  ├── domain
  └── infrastructure
~~~

A rule might state that **domain must not depend on api or infrastructure**, and **api only calls application**, never accessing repositories/adapters directly.

In Java, **ArchUnit** checks dependencies across packages and classes:

~~~java
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.lang.ArchRule;
import org.junit.jupiter.api.Test;

class ArchitectureRulesTest {

    @Test
    void domainMustNotDependOnInfrastructureOrApi() {
        var classes = new ClassFileImporter()
            .importPackages("com.example.order");

        ArchRule rule = noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage("..infrastructure..", "..api..");

        rule.check(classes);
    }
}
~~~

Rules verify code dependencies, not the **business intent** of every class. If a team uses a different package layout, write rules matching the real architecture instead of blindly copying package names.

Commonly valuable constraints:

- Domain does not directly depend on web/persistence frameworks if that is an architectural choice.
- Controllers do not call database repositories directly.
- The **payments** module does not access **internal** classes of the **orders** module.
- No cyclic dependencies exist between core modules.
- No importing banned libraries or calling deprecated APIs across published boundaries.
- Services do not access schemas/databases owned by other services.
- Public APIs expose only DTOs/contracts, never JPA entities.
- Shared libraries do not accumulate domain logic from multiple bounded contexts, increasing coupling.

**Note:** Cross-repository "database ownership" rules generally require combining static analysis, IaC/network policies, and integration tests; ArchUnit inside a single repository cannot observe SQL queries executed by other services.

## 15. Checking Coupling Between Microservices

Across a monorepo or multi-repo setup, service boundaries extend beyond packages. Warning signs of coupling include:

- Service A directly imports source or private internal libraries of B.
- Both share internal DTOs without a versioned contract.
- A directly queries B's database schema.
- Deploying a new version of one service forces multiple other services to deploy together.
- Growing RPC fan-out and dependency cycles: Order → Payment → Inventory → Order.
- Synchronizing business logic through a bloated shared "common" module.

CI checks can include:

1. **Dependency graph:** detect cycles or forbidden edges.
2. **Build module boundaries:** allow dependencies only on public modules/declared interfaces.
3. **Static checks:** forbid specific imports, endpoints, or cross-service DB schema references.
4. **API/event compatibility checks:** catch changes impacting consumers.
5. **Architecture Decision Record (ADR) policy:** major boundary shifts trigger ADR reviews, without mechanically forcing an ADR on every PR.

A good CI gate automates **verifiable rules**. Major tradeoffs—such as splitting bounded contexts or choosing between choreography and orchestration—still require **human architecture review** backed by evidence, never replaced by an auto-generated score.

## 16. NFR Gates: Performance and Resilience

**Non-functional requirements** can degrade even when functionality remains correct.

Valuable checks:

- **Performance smoke:** small request volume compared against latency/throughput baselines.
- **Query plan/regression:** guard against introducing N+1 queries or full table scans on hot paths.
- **Resource budget:** image size, startup time, baseline CPU/RAM, connection pool limits.
- **Resilience:** timeouts/retries/circuit breakers, idempotency, duplicate event handling, backpressure.
- **Concurrency tests:** race conditions, transaction isolation, and lock contention on key scenarios.
- **Accessibility/compatibility:** if frontend/mobile exists, product-appropriate checks.
- **Deployment safety:** startup/readiness, graceful shutdown, and backward-compatible migrations.

Performance tests on shared CI runners can be noisy; avoid hyper-sensitive gates triggered by single measurements on unstable hardware. Use **adequate error margins**, repeated runs, statistical confidence, or dedicated performance runners for strict gating. Long load/soak tests belong in scheduled/release stages with trend tracking.

## 17. Context- and Risk-Based Quality Gates

Not every finding warrants blocking merges immediately. Build a risk matrix:

| Check | Pull Request | Pre-Release | On Failure |
|---|---|---|---|
| Compile/build | **Required** | Required | Block |
| Agreed formatting/lint standards | Required | Required | Block/auto-fix |
| Unit + architecture tests | **Required** | Required | Block |
| Core component/integration tests | Required per service | Required | Block on regression |
| Breaking API contract diff | **Required** | Required | Block or require approved compatibility plan |
| Consumer/provider verification | Required if boundary changes | Required | Block deploy if incompatible |
| Event schema compatibility | Required when events change | Required | Block/upgrade strategy |
| Secret scanning | **Required** | Required | Block + revoke/rotate if exposed |
| SAST critical policy | Required | Required | Block per policy |
| SCA/runtime critical actionable | Required or SLA-tracked warning | Required | Risk-based block/exception |
| IaC security / container image | Required if deploy files change | Required | Block per severity/policy |
| SBOM + provenance + artifact integrity | Can generate at build | Required per supply-chain policy | Do not promote if mandatory evidence is missing |
| Full E2E / deep performance / DAST | Selective | Required per release risk | May run in dedicated gate |
| Manual architecture review | On major boundary changes | Per policy | Review/ADR |

Every **required check** must have an owner, documented failure behavior, false-positive handling process, and a clear place to view results. Never declare "all green" if a check did not run, was improperly skipped, or was bypassed by workflow path filters.

### 17.1. Hard Fails, Warnings, and Exceptions

- **Hard fail:** clear build breaks, core test failures, leaked secrets, breaking contracts lacking a compatibility strategy, severe policy violations.
- **Warning/advisory:** minor new code smells, unverified dependency advisories, low-confidence performance suggestions.
- **Controlled exception:** issue ID, justification, owner, component/version scope, expiration, mitigations, approver; auto-expires for re-evaluation.
- **Quarantining flaky tests:** requires tracking, remediation deadline, and compensating coverage if high risk; never "disable forever".

**Never write blanket exceptions** that skip all security scans. Granular exceptions maintain pipeline credibility and prevent silent risk acceptance.

## 18. Minimal GitHub Actions CI Example for Java/Spring

The example below illustrates **structure**; action names/versions and project plugins must be verified against your actual stack. In sensitive environments, pin actions by full commit SHA and govern runner privileges per organizational policy.

~~~yaml
name: service-ci

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - name: Checkout
        uses: actions/checkout@v4
      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
          cache: maven
      - name: Maven verify
        run: ./mvnw -B -ntp verify
      - name: Upload test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: surefire-reports
          path: |
            **/target/surefire-reports/**
            **/target/failsafe-reports/**
          if-no-files-found: ignore

  contract:
    needs: verify
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v4
      - name: Validate and compare published API contracts
        run: ./ci/check-contract-compatibility.sh

  architecture:
    needs: verify
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@v4
      - name: Architecture verification
        run: ./mvnw -B -ntp -Dtest=ArchitectureRulesTest test
~~~

**What must be implemented before running:**

- **check-contract-compatibility.sh** is a project-provided script; the example does not assume it exists.
- The **verify** job should include unit/integration rules via configured Maven profiles and plugins. **mvn verify** does not run SAST, SCA, secret scans, or contract tests out of the box unless configured.
- Integration tests using Docker/Testcontainers require runners with an appropriate Docker daemon.
- Workflow permissions remain scoped to **contents: read** on PRs. Never give untrusted PR workflows write/deploy permissions or access to production secrets.
- **Uploading test reports** aids debugging even when Maven verify fails; runners must still obey retention/PII policies.
- Add security, IaC, image scan, and SBOM/provenance/signing jobs in appropriate pipelines; the snippet above does not represent a complete production pipeline.
- Branch protection/rulesets must enforce **exact job names** and block merges if required checks are skipped or bypassed outside policy.

When using GitLab CI, Jenkins, or Azure Pipelines, gate logic and permission boundaries remain similar despite syntax differences.

## 19. Maven Structure for Test Layers

A Java project might organize as:

~~~text
service/
  pom.xml
  src/main/java/...
  src/test/java/...                 # unit + selected component tests
  src/test/resources/...
  src/it/java/...                   # integration tests if profile/build supports
  architecture-tests/
  contracts/
    openapi/order-api.yaml
    events/order-confirmed-v2.json
  ci/
    check-contract-compatibility.sh
    scan-security.sh
    validate-helm.sh
~~~

Maven Surefire can run unit tests and Failsafe integration tests, or an equivalent setup. What matters is mapping names/profiles cleanly to gates:

~~~text
./mvnw -B -ntp test
  → fast unit/component tests

./mvnw -B -ntp verify
  → tests and lifecycle-bound plugins in pom.xml

./ci/check-contract-compatibility.sh
  → OpenAPI/event diff against published baseline

./ci/scan-security.sh
  → SAST/SCA/secrets per configured tools and policies
~~~

Never pass **-DskipTests** in a release gate and still declare the build tested. If tests are skipped in a specialized step (e.g., packaging after the exact same commit passed tests), **link evidence from the exact commit/artifact** rather than omitting verification without proof.

## 20. Test Data, Environments, and Determinism

CI failures can stem from test environments rather than code, but that never justifies unlimited test retries.

Principles:

- **Isolation:** each job/test uses its own database/schema/namespace or uniquely keyed test data.
- **Reproducibility:** dependency versions, container image digests, and test fixtures are versioned.
- **Fixed time / fake clocks:** test expiration, scheduling, and timeouts without relying on wall-clock time.
- **Stable test data:** use fixtures free of sensitive production data.
- **Concurrency safety:** tests can run in parallel without stepping on shared resources.
- **Control external dependencies:** use fakes/stubs for third parties where sensible, while maintaining integration verification for real critical boundaries.
- **Network flakiness:** set explicit timeouts and bounded retries in test setup; never mask business bugs.
- **Clear failure logs:** collect only necessary logs; redact secrets and PII.

When a test fails intermittently, isolate the cause with evidence: failure history, environment, test ordering, resource usage, timing, races, and networking. **Quarantine** is a temporary measure with an owner and deadline, not an assertion that "flaky tests don't matter."

## 21. Artifact Structure and Release Evidence

A pipeline should produce a traceable record:

~~~text
commit: abc1234
service: order-service
build-run: ci-2026-11-12-418
artifact-digest: sha256:...   # placeholder, not a real digest
quality:
  compile: passed
  unit-tests: passed
  integration-tests: passed
  architecture: passed
contracts:
  openapi-diff: compatible
  provider-verification: passed
security:
  secret-scan: passed
  sca-policy: passed
  image-policy: passed
supply-chain:
  sbom: attached
  provenance: attached
  signature: verified
~~~

This is an **illustrative evidence representation**, not a formal specification. In practice, evidence must tie to the **commit, build run, and artifact digest** from a verifiable source; never trust a self-asserted JSON file claiming **passed** if an untrusted PR could modify it directly.

For containers, promote by **OCI digest**. Tags like **v1.8.0** help humans, yet do not replace byte-identical digest guarantees across environments.

## 22. Branch Protection and Merge Governance

Quality gates are worthless if anyone can bypass them without auditing.

Governance design:

1. **Required checks:** specify exact mandatory workflows/jobs on protected branches.
2. **Reviews:** number and scope of approvers match risk; reviews do not replace automated tests.
3. **CODEOWNERS:** changes to authentication, payments, deployment/IaC, and shared contracts require domain owners.
4. **No silent bypass:** restrict bypass privileges, enforce audit logs, and define explicit emergency procedures.
5. **Checks on final commit:** results must match the exact commit being merged; prevent reusing stale passes after rebases/force-pushes.
6. **External contributions:** PR workflows receive no sensitive secrets; isolate verification jobs from deployment jobs.
7. **Merge queues where appropriate:** ensure passing results across combined PRs that might otherwise conflict or regress.
8. **Dependency update bots:** must pass identical contract/security rules; never auto-merge solely by bot identity.

If workflow path filters prevent a job from running, branch protection must interpret that state per policy. Never mark a skipped step as **PASS** while unverified risk remains.

## 23. Effective Scanning Policies and Handling False Positives

Scanners can surface irrelevant findings, especially in generated code or test-only dependencies. Avoid two extremes:

- **Disabling the entire scanner** due to false positives.
- **Blocking every change** over thousands of pre-existing issues, driving developers to seek bypasses.

Approach:

1. Establish a **baseline** of known technical debt and legacy risks.
2. Strictly block **newly introduced violations** per policy.
3. Maintain a prioritized backlog to burn down the baseline by severity and SLA.
4. Every suppression must record **reason, scope, owner, and expiration**.
5. Regularly update rulesets, dependency advisory databases, and verify scan coverage.
6. Distinguish **scanner infrastructure unavailable** from **security clean**.
7. If a scanner fails to run, evaluate the gate as **UNKNOWN/FAIL** per policy—never auto-pass.

An actively exploited vulnerability or leaked secret may demand immediate remediation regardless of whether it "pre-existed," so baselines are never a blanket license to ignore legacy risk.

## 24. Contract Gates Under Concurrent Deployed Versions

Because microservices deploy independently, multiple versions coexist simultaneously:

~~~text
Order API provider:
  production: v12
  staging:    v13
  main:       v14

Consumers:
  Billing production: v7
  Reporting production: v3
  Mobile client: multiple versions still active
~~~

An API diff comparing only **v14 against v13** may fail to notice Billing v7 still relies on a field removed in v12. Likewise, provider CI passing does not account for older mobile clients still active in the wild.

Determine:

- Which provider version runs in each environment?
- Which consumers exist and which contracts do they rely on?
- Do mobile/partner APIs require a longer **compatibility horizon** than internal backends?
- How long can multiple API versions be supported concurrently?
- When can an endpoint/field be retired? What telemetry/contract evidence confirms safety?
- Are deployment gates evaluated against **currently deployed and soon-to-be-deployed versions**, not just latest code?

**Never equate merge compatibility with deploy compatibility.** A change implementing dual-read can safely merge, yet deleting the legacy field must wait until consumers finish migrating.

## 25. Architecture Governance and ADRs in CI

An **Architecture Decision Record (ADR)** documents chosen designs, scope, and evaluated alternatives. CI can check:

- Did a major boundary change update architectural documentation per policy?
- Did the dependency graph introduce any forbidden edges?
- Do API/event schemas declare versions and owners?
- Do modules violate rules encoded in ArchUnit/dependency checks?
- Do deployment manifests grant access across trust boundaries?

However, CI cannot adjudicate questions like "how should we split this service?" or "is saga orchestration better than choreography for this domain?" Those decisions demand **human review** grounded in SLOs, coupling, ownership, and operational cost.

Using CI to enforce a uniform architectural style blindly across unsuitable modules is an anti-pattern. Rules should have **clear rationale and scope**—for example, payment modules carry stricter constraints than reporting modules.

## 26. Workflow Example: Order → Payment Change

Scenario: a developer adds a **paymentMethod** field to the create-order request and introduces a new **PaymentRequested** event.

### 26.1. Potential Failure Modes

- Order API drops a required legacy field or alters JSON responses, breaking the web client.
- Payment Service does not understand the new event version.
- An unfamiliar enum value crashes Billing's switch statement lacking a default branch.
- Duplicate event delivery causes consumers to execute two payment charges.
- Request logs accidentally print card details or access tokens.
- A new migration drops a column still queried by older Pods.
- A newly added dependency carries a security advisory.
- Order directly imports a repository from the Payment module, breaking boundaries.

### 26.2. Appropriate Gates

| Risk | CI Signal |
|---|---|
| Invalid request validation | Web/controller tests |
| Flawed order creation logic | Unit tests/domain invariants |
| Inconsistent DB/outbox transactions | Integration tests with real DB/broker |
| Breaking API change | OpenAPI diff + consumer contract verification |
| Incompatible event | Schema registry compatibility + consumer tests |
| Duplicate events causing double charges | Idempotency/duplicate-delivery integration tests |
| Sensitive data leaked in logs | Secure logging tests + SAST/secret policies |
| Migration breaking rolling deploy | Migration compatibility tests |
| Invalid layer dependency | ArchUnit/dependency graph gate |
| Dependency vulnerability | SCA + risk policy |
| Hazardous image/IaC configuration | Image/IaC policy gates |

Even when all gates pass green, artifacts must still progress through **staging smoke tests, canary rollouts, and production monitoring**. CI reduces pre-merge and pre-promotion risk; it does not promise zero production failures.

## 27. When to Run in Parallel vs. Sequentially

**Parallel execution fits** independent jobs:

~~~text
Checkout
   |
   +--> Compile/Lint
   +--> SAST/Secret Scan
   +--> Architecture rules
   +--> Contract syntax/diff
~~~

Subsequent jobs depend on artifacts or environments:

~~~text
Compile → Unit/Component tests → Package
                                |
                                +--> Integration tests
                                +--> Build image → Image scan / SBOM
                                +--> Provider contract verification
                                                 |
                                                 v
                                          Promotion gate
~~~

Running everything in parallel is not always faster: Docker images must be built before scanning the exact digest, provider verification may require service fixtures, and jobs sharing a single database can induce flakiness. Map **dependency edges** to real data flows while applying controlled caching and parallelism.

Build/dependency caches must never become untrusted artifact sources or bypass scanners. Cache keys should incorporate lockfiles, toolchains, and branch/PR trust boundaries.

## 28. CI and Deployment: Safe Rollouts Beyond Gates

Even when CI passes, production introduces live traffic, real data, and dependencies impossible to fully replicate.

Release plans should cover:

1. **Promote the exact artifact digest** that cleared the gates.
2. **Deploy to staging** matching production across key dependencies.
3. **Smoke checks** covering APIs, database connectivity, event processing, and authentication.
4. **Canary/progressive delivery** across instances/traffic/regions where appropriate.
5. **Monitor RED metrics, error budgets, consumer lag, DLQs, and business invariants**—not merely CPU/RAM.
6. **Kill switches/feature flags** with scoped permissions and safe defaults.
7. **Rollback or roll-forward** paths when needed; because DB migrations complicate binary rollbacks, design expand–contract upfront.

Deployment failures may stem from runtime config, secrets, or environment drift. Feed those lessons back into CI and contract tests to prevent recurrence.

## 29. Metrics to Improve the CI System Itself

Never measure solely "how many test cases ran." Useful metrics:

| Category | Metric | Meaning |
|---|---|---|
| **Speed** | PR pipeline p50/p95, queue time, time-to-first-failure | How fast developers receive feedback |
| **Reliability** | Flaky rate, infra failures, rerun rate | Whether the pipeline is trustworthy |
| **Coverage** | Percentage of API/event boundaries with contract verification | Which integration risks are verified |
| **Security** | Scan coverage, time-to-remediate, exception age | Whether policies are enforced and resolved |
| **Architecture** | Count of forbidden dependency edges, module cycles, suppressions | Whether system boundaries are eroding |
| **Delivery** | Lead time, change failure rate, rollback causes | Whether CI actually reduces release defects |
| **Cost** | Compute minutes, container build costs, cache hit rate | Balance between speed and cost |

Never optimize speed merely by **cutting tests**. Faster pipelines only help when detection of critical risks remains strong and defects are intercepted before reaching production.

### 29.1. Handling a Frequently Failing Check

1. Classify whether it is a **product bug**, **test environment failure**, **flaky assertion**, or **tooling outage**.
2. Capture failure evidence and reproduce cleanly.
3. Fix the root cause instead of increasing retries indefinitely.
4. If temporary quarantine is needed, assign an owner/expiration and track release risk.
5. Track skip/quarantine rates via metrics and audit periodically.

A check developers do not trust gets ignored. **Gate credibility is an operational asset.**

## 30. Anti-Patterns to Avoid

**1. CI is green because it only compiles.** Lacks unit, contract, or security tests to catch integration failures.

**2. Using massive E2E suites in place of all other tests.** Pipelines become slow, hard to debug, flaky, and still fail to pinpoint broken contracts.

**3. Relying solely on coverage percentages.** Tests can execute every line without asserting behavior or error branches.

**4. Diffing OpenAPI only against main.** Misses real consumers still running older versions.

**5. Consumer-only contract tests without provider verification.** Stubs stay green after the provider breaks compatibility.

**6. Checking event schemas while ignoring semantics.** Keeping **amount** as an integer while switching from VND to cents breaks business logic.

**7. Enabling SAST/SCA then turning it off over false positives.** Use baselines, owner/expiry suppressions, and risk-based triage instead.

**8. Treating unexecuted scans as PASS.** Tool unavailability represents missing evidence, not proof of safety.

**9. Granting PR CI jobs production deploy rights.** Creates exploitation paths via untrusted pull request code.

**10. Deploying by rebuilding images from the same Git tag.** Breaks assurance that the scanned artifact is the running artifact; use digests and provenance.

**11. Printing secrets or tokens in CI logs.** Turns pipelines into credential leak vectors; use secret managers and log redaction.

**12. Skipping migration checks against old binaries.** Rolling deployments cause outages even when migrations succeed on empty DBs.

**13. Keeping all architecture rules in a wiki without enforceable checks.** Code inevitably drifts into tangled coupling.

**14. Blocking every PR on noisy benchmark tests.** Drives developers to bypass gates; use dedicated environments and sensible tolerances.

**15. Failing to monitor gate skips/bypasses.** On paper a pipeline looks thorough, while critical code paths go unverified.

## 31. Maturity-Based Implementation Roadmap

### Phase 1 — Build a Trustworthy Foundation

- Protect the main branch; require compilation, formatting, unit tests, and test reports.
- Enable secret scanning; lock workflow permissions to least privilege.
- Enforce dependency management/lockfiles and pinned artifact versions.
- Run key integration tests with real databases/brokers.
- Structure failure output so developers can act on it directly.

### Phase 2 — Lock Integration Boundaries

- Put OpenAPI/event schemas under version control and publish versioned artifacts.
- Add API diffs and provider/consumer contract verification.
- Add migration compatibility tests and negative authorization tests.
- Enforce ArchUnit/module dependency rules on high-value boundaries.
- Establish SCA baselines and time-bound policy exceptions.

### Phase 3 — Supply Chain and Promotion

- Build immutable images by digest and generate SBOMs.
- Scan images/IaC under mandatory policies.
- Record provenance/attestations and sign artifacts where required.
- Separate PR, build, and deploy permissions; adopt short-lived credentials.
- Promote identical artifact digests across staging and production.

### Phase 4 — Optimize and Deepen Risk Controls

- Tailor gates by service tier and threat model.
- Add high-value performance/resilience tests and scheduled deep scans.
- Implement canaries and release metric monitoring.
- Track false-positive/flaky rates, feedback latency, and CI costs.
- Feed post-incident reviews back into preventive tests and contract rules.

Each phase requires an **owner**, a definition of done, and measurable outcomes; avoid piling on dozens of tools before existing gates are reliable.

## 32. Microservice Pull Request Checklist

Before merging changes affecting behavior or boundaries, verify:

1. Do code compilation, lint/formatting, and unit tests pass?
2. Are there unit tests for edge cases, errors, retries, and concurrency/idempotency where applicable?
3. Are modified integration boundaries tested against production-like databases/brokers/clients?
4. Is the OpenAPI contract updated, diffed, and verified against deployed consumers?
5. Are event schemas/semantics compatible, or is there a dual-publish/migration plan?
6. Are DB migrations compatible with both old and new Pods during rolling deploys?
7. Did SAST, secret scans, SCA, IaC, and image scans **actually run** and produce evidence?
8. Are secrets and PII absent from source code, logs, test fixtures, and artifacts?
9. Does the code respect module/service boundaries and key ADRs?
10. Are dependencies, toolchains, and container base images pinned and risk-reviewed per policy?
11. Are tests free of uncontrolled data, clock, or network dependencies?
12. Do required checks match the exact merge commit and branch protection rules?
13. Does the artifact carry required build digests, SBOM/provenance/signatures?
14. Can the change be rolled out, monitored, and rolled back or rolled forward safely?
15. Do any exceptions carry clear owners, justifications, scopes, and expirations?
16. If a check failed due to a scanner/runner outage, did the system mark it **unverified** instead of passing it?

## 33. Conclusion

**CI is an automated pre-integration risk verification system, not merely a command that runs tests.**

For microservices, four layers must be protected simultaneously:

- **Quality:** code behaves correctly, has appropriate tests, and delivers fast feedback.
- **Contracts:** HTTP APIs, events, databases, and coexisting service versions interoperate safely during rollouts.
- **Security:** source code, dependencies, secrets, IaC, images, and supply chains remain controlled.
- **Architecture:** module boundaries, ownership, dependency graphs, and design decisions are enforced wherever automation permits.

Beyond the gates, **the exact same verified artifact** is promoted across environments, paired with deployment checks and live observability.

**The core question:** *If Order Service changes today, does CI produce enough evidence to confirm active consumers still understand the contract, no unacceptable new security risks were introduced, and no architectural boundaries were broken—before the change is merged or deployed?*

A strong pipeline answers with **traceable test reports, contract verifications, scan evidence, and policy decisions**, not merely a green checkmark.
