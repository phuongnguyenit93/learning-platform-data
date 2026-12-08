# Distinguishing Team Autonomy from Ignoring Shared Contracts

> **Topic:** Software Design / Software Architecture / System Architecture / Microservices  
> **Knowledge Area:** Team Organization  
> **Objective:** Understand the boundary between a team's technical autonomy and its obligation to uphold shared contracts; know how to structure ownership, communication standards, change governance, compatibility testing, and decision-making mechanisms so multiple teams can move fast without breaking the whole system.

## 1. Team Autonomy Does Not Mean “Every Team Can Do Whatever It Wants”

In a microservices architecture, each team typically owns one or more services and has the right to choose implementation approaches suited to its domain, team skills, and SLOs. Autonomy reduces release-schedule dependencies, cuts micro-approvals, and enables rapid local changes.

However, a service does not exist in isolation. It receives requests from an API gateway, calls other services, emits events, uses user identities, sends telemetry, runs on shared infrastructure, and processes data governed by security rules. These interaction points are **shared contracts** that many teams depend on to operate.

Example:

~~~text
             Customer-facing Application
                         |
                    API Gateway
                         |
          +--------------+--------------+
          |              |              |
          v              v              v
      Order Team     Payment Team    Inventory Team
       Order API      Payment API     Inventory API
          |              |              |
          +--------------+--------------+
                         |
               Shared Platform Contracts
             - Identity and access model
             - API/event compatibility
             - Observability and SLO language
             - Deployment and incident behavior
             - Data handling and security rules
~~~

The Order Team can choose its internal data structures, refactor code, swap algorithms, or adjust scaling; however, it cannot silently change the meaning of order statuses, emit incompatible events, or drop authorization checks just because “we own this service.”

**Principle:** Autonomy is the authority to decide **inside an assigned boundary**, paired with accountability for protecting **contracts at connecting boundaries**. Ignoring shared contracts is not autonomy; it is shifting integration costs and risks onto others.

## 2. Distinguishing Three Levels of Decisions

Not every technical decision needs company-wide approval. What matters is classifying the blast radius of impact.

| Decision level | Examples | Appropriate mechanism |
|---|---|---|
| **Local, reversible** | Class names, package layout, internal algorithms, query tuning that does not alter contracts | Team decides and reviews internally |
| **Cross-team, affecting consumers** | Changing REST APIs, event schemas, error semantics, shared domain models | Contract agreement, versioning, and compatibility tests |
| **System-wide / high risk** | Identity rules, authorization, sensitive data, disaster recovery, mandatory telemetry, deployment platform | Shared guardrails, policy owner, and clear exception process |

A decision can change categories as context evolves. Initially, a library used only inside service A is a local choice. If service A forces every other team to adopt a custom serialization format or proprietary client SDK, that choice creates cross-team constraints and requires negotiation.

### 2.1. Quick Questions to Classify

Before deciding unilaterally, a team asks:

1. Does this change an interface that other consumers use?
2. Does this change data, access permissions, semantics, or reliability that others depend on?
3. Does this create operational, security, incident, or migration costs for another team?
4. Does this widen the failure blast radius or break system-wide rollback capability?
5. Does this touch shared concerns such as audit, SLOs, compliance, or customer data?
6. Can it be completely reverted without requiring other teams to adjust?

If every answer is “no,” the team typically has high autonomy. If any answer is “yes,” identify the contract owner and matching level of coordination—do not default to asking permission for every decision.

## 3. Properly Defining “Team Autonomy”

**Team autonomy** is a team's capacity—with sufficient authority, information, and accountability—to design, deploy, operate, and improve the slice of the system it owns within published guardrails.

Autonomy typically includes:
- Deciding code organization, module structure, and internal tooling.
- Choosing algorithms and storage strategies inside the bounded context while meeting policies.
- Deciding release cadence, testing approaches, feature flags, and canary rollouts for owned services.
- Owning the technical backlog, service SLOs, runbooks, and production operations.
- Automating build, test, deploy, and rollback via supported mechanisms.
- Proposing improvements or exceptions to shared standards with rationale and evidence.

Autonomy does not mean:
- Changing public APIs without notifying consumers.
- Skipping encryption, authorization, or auditing to move faster.
- Sharing another team's database and editing its schema directly.
- Forcing all other teams to migrate on your terms with no migration plan.
- Redefining shared business concepts unilaterally without negotiation.
- Ignoring incidents because “the fault is in the calling system.”
- Unleashing unbounded retries/concurrency against a shared dependency.

**Autonomy must come with end-to-end ownership.** A team allowed to deploy independently that kicks every failure over to the platform team has decision authority without bearing operational accountability.

### 3.1. Autonomy Does Not Mean Organizational Isolation

A team can consult others, adopt shared libraries, or rely on the platform team to build tooling. None of this erodes autonomy when choices, service boundaries, and coordination mechanisms are clear. Conversely, claiming “every team is completely independent” can breed duplicated effort, incompatibility, and excessive cognitive load.

## 4. What Is a “Shared Contract”?

A shared contract is the set of commitments teams rely on when integrating or operating. Some are expressed in code/schemas; others in policies, SLOs, and processes.

| Contract category | Contents | Affected parties |
|---|---|---|
| API contract | Paths, methods, data types, auth, errors, pagination, idempotency | Clients and calling services |
| Event contract | Event names, schemas, ordering scope, delivery semantics, compatibility | Producers, brokers, consumers |
| Data contract | Owner, field meanings, classification, retention, consistency | Source and all replicas |
| Identity/security contract | Workload identity, scopes, permission checks, key rotation | All services and users |
| Reliability contract | Timeouts/deadlines, SLOs, retries, rate limits, failure behavior | Callers, callees, platform |
| Observability contract | Trace context, logs, metrics, correlation, incident severity | On-call and integrating teams |
| Deployment contract | Readiness, liveness, shutdown, rollout, rollback, migrations | Platform and service owners |
| Ownership contract | API owner, DRI, escalation, incident response, change communication | Communicating teams |
| Product/business semantics | Business states, calculation formulas, domain terminology | Product, reporting, integrations |

Not every company needs thick documents for every item. Contracts should be **minimal yet clear, enforceable, and proportional to risk**. A vague rule like “all services must be good and stable” is hard to use. A concrete rule like “never log access tokens in logs or events; every service must have an owner and escalation channel” is easy to verify.

### 4.1. Contracts Differ from Conventions

- **Mandatory policy:** non-negotiable rules, typically for security, legal, correctness, or shared risk.
- **Producer–consumer contract:** commitments on interfaces, data, behavior, and compatibility.
- **Technical standard:** chosen practices to cut integration costs, allowing managed exceptions.
- **Convention/style:** preferred practices to ease collaboration; low local impact.
- **Guideline/recommendation:** practices worth adopting when fitting, not strictly required.

If every guideline is labeled “mandatory,” exceptions and pushback soar; if every policy is treated as merely a “suggestion,” safety and compatibility go unprotected.

## 5. Relation to Bounded Contexts and Domain Ownership

In Domain-Driven Design, a **bounded context** is a boundary within which a business model has consistent meaning. A single term can carry different meanings across contexts.

For example, “Customer” in:
- Sales: a prospective buyer.
- Billing: the entity receiving invoices.
- Fulfillment: the recipient of shipments.
- Support: the contact person for resolving tickets.

Avoid forcing every service onto one shared Customer object holding every field and semantic, because that creates tight shared models and forces lockstep deployments across teams.

### 5.1. Separating Domain Autonomy from Integration Contracts

Inside Billing, the team may store BillingAccount, InvoiceRecipient, or TaxProfile using its own internal model. When communicating with Order, Billing publishes a contract such as:

~~~text
POST /billing/invoices
Request: orderRef, payerRef, invoiceItems, currency
Response: invoiceRef, invoiceStatus
~~~

Order does not need to access Billing's internal `invoice_line` table. Billing can refactor storage without forcing Order to update, **provided the agreed API contract and semantics hold**.

An internal schema must not accidentally become a public contract through:
- Sharing ORM entities.
- Directly querying another service's DB.
- Sharing an unversioned Java model library.
- Serializing entire aggregates straight into events.
- Letting consumers depend on unpublished topic/table names.

### 5.2. Conway's Law and Team Boundary Design

An organization's communication structure tends to be mirrored in its software architecture. If a feature always requires four teams to edit the same table or release simultaneously, service/team boundaries may be misaligned.

However, you cannot fix everything with “one team per microservice.” Too many tiny services raise networking, observability, on-call, and coordination costs. Weigh:
- Domain ownership.
- Rate of change and independent release needs.
- Coupling between features.
- Team operational capacity.
- Communication cost and cognitive load.
- Data consistency and transaction boundaries.

A **modular monolith** with clear ownership can provide ample autonomy at the right stage. Microservice count is not a measure of autonomy.

## 6. Internal Decision Rights vs. API-Boundary Responsibilities

### 6.1. Changes Usually Permitted Independently

If Payment Service changes:
- Java package structure.
- ORM framework or JDBC implementation.
- Internal indexes.
- Fraud scoring algorithm without changing published outcomes.
- Query batching strategies.
- Internal implementation details within agreed SLOs.

The team can decide and deploy independently, provided security, data, correctness, and operational requirements remain intact.

### 6.2. Changes That Must Not Be Made Silently

Suppose the Payment API currently returns:

~~~json
{
  "paymentId": "pay-123",
  "status": "AUTHORIZED",
  "amountMinor": 125000,
  "currency": "VND"
}
~~~

A team wants to rename status “AUTHORIZED” to “PAID” without notice. Consumer Order may interpret AUTHORIZED as **payment authorized but not yet captured**. Changing the word can collapse a distinct business decision into the same enum, producing wrong outcomes.

Similarly:
- Deleting a field clients still need.
- Changing amount meaning from minor units to decimals under the same name.
- Switching a retryable error code to a permanent error without updating the contract.
- Returning 200 “accepted” instead of “completed” without distinguishing them.
- Dropping idempotency on charge-creating POST endpoints.
- Cutting quota from 200 req/s to 20 req/s without a migration path.
- Changing auth scopes or audience before consumers are ready.

**Core idea:** a contract is not just a JSON shape; it includes **semantics, security, timeouts, and error behavior**.

### 6.3. Contract-First Does Not Mean Every Team Must Meet Every Time

Use OpenAPI/AsyncAPI/Protobuf/schema registries and pull requests so stakeholders can review asynchronously. Backward-compatible changes can be automated and deployed independently; only high-risk or breaking changes require tight coordination.

## 7. Versioning and Backward Compatibility

A team can change its service as often as needed, provided it does not unexpectedly break consumers.

### 7.1. Compatibility Is Not Only Compile-Time

For instance, adding a new field to a JSON response is usually non-breaking for clients that ignore unknown fields; however:
- Strict-parser clients may reject unknown fields.
- New fields may push payloads past size limits.
- Semantics can change even when schemas stay identical.
- Endpoints returning new sensitive fields widen data exposure.
- New enum values can throw errors in clients lacking a default switch branch.
- Altering list sorting or ordering can break client assumptions.

Therefore, “adding a field” is not **automatically** 100% safe. Understand client behavior and run real contract tests.

### 7.2. The Expand-and-Contract Pattern

When changing an API or event:

~~~text
Phase 1 — Expand
  Producer supports both old and new structures
  Old consumers keep working

Phase 2 — Migrate
  Consumers switch to the new structure
  Monitor usage of the old structure

Phase 3 — Contract
  Confirm no consumers still depend on the old one
  Remove/deprecate per policy
~~~

Example of renaming `userId` to `customerRef`:
1. Producer emits both during the transition window with clear semantics.
2. Consumers update to read `customerRef`.
3. Track consumer versions/contract tests.
4. Remove `userId` once all receivers are ready and retention/replay no longer needs the old schema.

With event streaming, consumers replaying history may still see old event schemas months later. Use versioned deserialization or migrations instead of assuming “after one day no old events remain.”

### 7.3. Avoid Forcing Lockstep Deployment

If Order v2 only works when Payment v2 deploys at the exact same second, independence has eroded. Choose compatibility windows so **old producer + new consumer** and **new producer + old consumer** work in the required rollout directions.

Major migrations may still require phased plans. Autonomy does not ban coordination; it minimizes situations where every service must change simultaneously.

### 7.4. Consumer-Driven Contract Testing

Providers can run tests representing actual consumer expectations:
- Required fields.
- Data types and enums.
- Error codes and retry semantics.
- Authorization behavior.
- Idempotency behavior.
- Version compatibility.

Consumer-driven contracts do not replace all integration/E2E tests; they lower the risk of providers making changes without knowing who depends on them. Contracts must be mutually agreed upon, not turning every consumer into a veto over internal refactoring.

## 8. Event-Driven Architecture: Autonomy Without Breaking Schemas

In an event-emitting system:

~~~text
Order Producer
    |
    v
OrderCreated topic
    |
    +--> Inventory Consumer
    +--> Analytics Consumer
    +--> Notification Consumer
~~~

The producer owns event meaning and the publishing contract; consumers are free to implement internal processing. Yet if the producer changes `eventType`, removes `orderRef`, or alters ordering scope, consumers may fail silently.

### 8.1. What Should an Event Contract Contain?

- Event name/semantics and owner.
- Schema, version, field types, and required/optional status.
- Correlation/event ID and deduplication semantics.
- Timestamp meaning and source commit boundary.
- Ordering guarantees by key/partition/aggregate.
- Delivery assumptions: at-least-once, possibility of duplicates.
- Retention/replay policy.
- Data classification and authorized consumers.
- Field-change and deprecation rules.
- Handling of incompatible schemas, retries, and DLQs.

A service must not simply emit an entire ORM entity because “consumers can take whatever they need.” That turns the storage model into a public payload and can leak sensitive data.

### 8.2. Do Not Hide Failures in a DLQ

If a producer changes a schema and old consumers dump every message into a DLQ, the producer may still report publish success. The shared contract is broken even though “each team deployed independently.” Monitor consumer deserialization failures, lag, DLQs, and business completion before calling a rollout successful.

### 8.3. Event Ownership Does Not Let Consumers Decide Every Use Case

Consumers may build derived data and read models, yet must obey data classification, retention, and permitted purposes. A consumer cannot store extra emails/phones from an event without authorization and approved purpose simply because they are technically readable.

## 9. Data: Separate Databases Still Have Shared Boundaries

“Database per service” helps preserve ownership and prevent schema coupling. Yet it does not automatically solve:
- Data residency.
- Privacy and retention.
- Cross-projection deletion/correction.
- Cross-flow consistency.
- Export and analytics permissions.
- Encryption/backup.
- Event contracts.

### 9.1. Avoid Shared Databases as a Shortcut

If Inventory can run direct SQL UPDATEs against the Order DB, Order Team loses freedom to refactor tables or change storage. This also impacts transaction invariants, auditing, and access controls.

Prefer APIs, events, or governed data-sharing contracts. If legacy temporarily requires direct access, mark it as an exception with an owner, expiration date, and removal plan; never normalize it as the default.

### 9.2. Do Not Unconditionally Replicate Sensitive Data

Order Service may only need `customerRef`, not the full customer profile. If Notification needs an email, consider commanding the contact-owning service rather than broadcasting emails across every event. Data minimization reduces the number of copies each team must govern.

Team autonomy does not allow bypassing classification, retention, access logging, or deletion workflows merely because a copy sits in a private database.

### 9.3. Shared Semantic Definitions

Metrics like “active customer,” “successful order,” or “net revenue” require clear semantics when multiple teams report them. Billing may have “invoice issued,” Payment has “funds captured,” and Order has “order confirmed.” If every team labels all of them “paid,” dashboards will contradict each other.

A semantic contract should define:
- Official domain terms and context.
- Events triggering state transitions.
- Inclusion/exclusion criteria.
- Metric owner.
- Versioning when definitions change.
- How data is reconciled across services.

Do not force every bounded context to share one class; align **at the point where meaning is exchanged**.

## 10. Security Is a Shared Guardrail, Not an Optional Choice

A service may choose its authentication/authorization framework or implementation among approved platform options, yet must comply with policies such as:
- Verifying caller identity and audience/issuer where applicable.
- Authorizing by action and resource, not merely endpoint.
- Tenant isolation.
- Least-privilege workload identity.
- Secret management and rotation.
- Never logging access tokens, passwords, or private keys.
- Encrypting sensitive data at rest and in transit as required.
- Auditing high-risk operations.
- Managing dependency vulnerabilities.
- Respecting data retention/export restrictions.

Without shared standards, each team might accidentally invent a variant of “a signed JWT grants read access to any customerId,” opening inter-service vulnerabilities even when each team thinks it did things right.

### 10.1. Autonomy in Security Implementation

A team may write domain-specific policy modules, provided they fulfill contracts for caller identity, resource authorization, auditing, and fail-safe defaults. The platform team can supply default SDKs/middleware to reduce mistakes; teams still own domain rules like “sellers may only edit products in their own shop.”

### 10.2. Security Must Have Automated Gates

For example, pipelines can block:
- Secrets appearing in repositories.
- Containers running with disallowed privileges.
- Images with vulnerabilities exceeding policy thresholds without an approved exception.
- Services missing mandatory TLS configuration.
- Sensitive endpoints lacking authorization tests.
- Events carrying RESTRICTED fields outside the contract.

Do not turn every commit into a security review meeting, nor turn mandatory controls into wiki pages nobody enforces.

## 11. Reliability and SLOs: Each Team Owns Its Service Yet Shares Failure Domains

Suppose Order calls Payment and Inventory. Payment Team can decide how to scale; however, Order Team needs to know the reliability contract:

- Sustainable service throughput.
- Request deadlines and timeouts.
- Rate/concurrency limits.
- HTTP/gRPC statuses and error semantics.
- Retryable vs. permanent failures.
- Idempotency guarantees.
- Degraded or fail-closed behaviors.
- SLOs/SLIs and measurement windows.
- Notification channels and incident ownership when dependencies fail.

### 11.1. Never Unilaterally Increase Retries Against a Shared Dependency

If every Order replica retries 5 times when Payment slows down, Payment may receive multiples of normal load, breaking the SLO for other teams using Payment too. That is cross-team interference triggered by editing a single config file in Order.

Contracts are needed for:
- Retry budgets.
- Max concurrency.
- Backoff with jitter.
- Deadline propagation.
- Rate limits and overload responses.
- Circuit breaker / half-open behavior.
- Idempotency keys for side effects.

A team has autonomy to implement these mechanisms internally, **not to push unbounded load onto another team's system**.

### 11.2. Concurrency Budget Example

Payment sustains roughly 200 calls/s cluster-wide by agreement. If 20 Order pods each configure a 200 calls/s limiter, potential load reaches 4,000 calls/s, far exceeding the contract.

Use global quotas or per-replica budget allocation, leaving headroom for other consumers. Contracts cover not just “working endpoints,” but **shared resource limits**.

### 11.3. End-to-End SLOs Differ from Local SLOs

All services may individually achieve 99.9% availability, yet a synchronous flow traversing multiple mandatory dependencies still has lower availability depending on correlation and degradation behavior. Team autonomy must tie to **business workflow SLOs** and cross-service debugging accountability, not merely green dashboards on a single pod.

## 12. Observability: Minimum Standards for Joint Operations

If every team invents different log field names and correlation IDs, cross-service incidents become hard to investigate.

A shared observability contract should define:
- Trace context propagation across HTTP/gRPC and message brokers.
- Correlation IDs or business references without leaking PII.
- Structured logs: timestamp, service, environment, error class, request/event reference.
- Metric naming/unit conventions with bounded cardinality.
- Error classification and severity.
- SLO/SLI definitions.
- Retention and redaction.
- Documentation of dashboards, alerts, and runbooks.
- On-call owner and escalation path.

This does not force every team onto the same programming language or an unchangeable logging library. They can use adapters/SDKs compliant with the telemetry contract.

### 12.1. Standard Signals Make Autonomy More Real

If service A consistently emits compatible traces and metrics, Order Team does not need to message Team A every time a request times out. Likewise, if every service exposes standard readiness, deploy metadata, and runbooks, platform/on-call can observe without needing private knowledge from the code author.

### 12.2. The Log Contract Is a Security Boundary

Debugging is not an exemption to print entire sensitive payloads. Shared contracts must govern PII, secrets, request bodies, sampling, and data retention. Teams can add domain-specific logs without injecting prohibited data into the shared observability stack.

## 13. Deployment Autonomy Requires a Stable Platform Contract

A team aiming to deploy independently needs a clear interface with the platform:
- Artifact/image format and provenance.
- Build and test gates.
- Health/readiness/liveness/startup semantics.
- Resource requests/limits.
- Secret/config injection.
- Graceful shutdown and connection draining.
- Rollout/canary/rollback.
- Database schema migrations and version compatibility.
- Observability hooks.
- Incident rollback ownership.

With Kubernetes, the platform can supply charts/templates and policies; teams simply declare appropriate service parameters. This is the **paved road / golden path**: the easiest default route, without necessarily banning every exception.

### 13.1. Do Not Grant Deploy Rights Without Operational Rights

If a team merges and deploys independently yet cannot roll back, lacks alerts, ignores quotas, and has no telemetry access, autonomy exists only on paper. Design self-service for:
- Viewing effective configuration safely.
- Self-executing canaries/rollbacks within service scope.
- Viewing latency, errors, saturation, and traces.
- Managing feature flags per policy.
- Provisioning appropriate test environments.
- Having clear docs and contacts for platform issues.

### 13.2. Time-Bounded Exception Mechanism

Not all services look alike: a streaming worker may need a different graceful shutdown than a short-lived API. Rather than forcing an ill-fitting template or letting teams ignore standards, create an **exception process**:
- Justification and differing requirement.
- Risks and compensating safeguards.
- Owner and approver.
- Service/environment scope.
- Expiration date or re-evaluation trigger.
- Operational documentation and tests.
- Plan to return to standard if applicable.

Controlled exceptions are part of autonomy; secret, ownerless, never-expiring exceptions are operational debt.

## 14. Shared Libraries: Reuse Can Help or Hinder Autonomy

A shared library for authentication, telemetry, HTTP clients, or schemas can cut costs. Yet if every service must upgrade the library simultaneously, the whole system can fall into **lockstep releases**.

### 14.1. When to Standardize into a Library

- Security or protocol logic requiring consistent execution.
- Cross-cutting concerns with stable APIs benefiting many teams.
- Shared bug fixes that can roll out independently.
- Clear management of compatibility and versioning.
- SDKs backed by docs, owners, tests, and support.

### 14.2. When to Avoid Shared Domain Models

A package containing Customer, Order, and Invoice classes holding every team's fields blurs domain boundaries. Any change to Customer can force every application to rebuild and release.

Substitute with:
- Separate contract schemas at boundaries.
- Independently versioned client DTOs/APIs.
- Internal domain models per bounded context.
- Explicit mapping between external DTOs and internal entities.

### 14.3. Do Not Turn Libraries into Stealth Enforcement

A team can supply a convenient library without having implicit permission to alter runtime behavior across all services. Library changes need changelogs, compatibility checks, tests, and rollout policies, especially when carrying retry defaults or security behavior.

## 15. Roles of the Platform Team and Enabling Team

An effective platform team builds **shared capabilities as an internal product**: build/deploy pipelines, observability, secrets, identity integration, templates, and self-service environments. It reduces cognitive load so stream-aligned teams focus on business logic.

Platform Team should not become an approval bottleneck for every line of code. Appropriate activities:
- Publishing versioned platform APIs/contracts.
- Providing golden paths with docs and examples.
- Running linters/policy tests in CI.
- Measuring developer experience and idea-to-production lead time.
- Consulting teams with exception needs.
- Operating platform SLOs and platform incidents.

An **Enabling Team** brings knowledge, training, and guidance (security, reliability, architecture) to make teams self-sufficient. Coaching must not turn into a permanent approval gate.

### 15.1. Avoiding Two Extremes

**Extreme 1: A centralized architecture board decides everything.** Most small decisions wait, releases slow down, teams lose ownership, and no one learns from reality.

**Extreme 2: No shared standards at all.** Every team invents its own identity, logging, API errors, schemas, and deployments; integration and incident costs explode.

The balanced model is **federated governance with clear guardrails, automated enforcement, and distributed accountability**.

## 16. Decision Model: Local-First, Contract-Aware

You can build a decision matrix:

| Decision | Owning team decides alone? | Coordination needed? |
|---|---|---|
| Refactor internal packages | Yes | No, if contract unchanged |
| Change query plan/index | Yes | If shared DB/resources or risky migration |
| Upgrade internal library | Yes | If changing interoperability/security policy |
| Add team-internal-only endpoint | Yes, within guardrails | If exposed to other consumers |
| Add optional response field | Usually yes | Contract validation and sensitive-data check |
| Remove/redefine active field | Not unilaterally | Migration and consumer sign-off |
| Rename event/enum semantics | Not unilaterally | Producer/consumer review |
| Disable mTLS or auditing | No | Policy owner; exception if permitted |
| Increase retries to shared dependency | Not unboundedly | Dependency owner / capacity contract |
| Use a different framework | Possible | If still meeting platform/security/ops rules |
| Split separate DB for bounded context | Possible | Data migration, retention, access, cross-context |
| Switch org-wide tracing schema | Not unilaterally | Platform/observability owners |
| Change business terms used in analytics | Not unilaterally | Domain owners and data consumers |
| Choose sprint planning process | Yes | Only when cross-team release/incident dependencies apply |

The matrix clarifies **who decides what**. Do not use it as an excuse to block every improvement because it “might affect someone” in a vague sense. For impactful changes, identify recipients, migration paths, and compatibility evidence.

## 17. Architectural Decision Records (ADRs) and RFCs

An ADR records **why** a major decision was chosen, not merely the final code. A short ADR might include:

~~~text
ADR-017: Order service adopts PostgreSQL
Status: Accepted
Context:
  Orders needs transactional writes and query patterns X/Y.
Decision:
  Use PostgreSQL for Order's internal state.
Constraints:
  Must meet backup, encryption, observability and deletion policies.
Alternatives:
  Existing shared database; document store.
Consequences:
  Team owns migrations, pool sizing and operational runbook.
Contract impact:
  No changes to public API/event schemas.
Review trigger:
  Workload or SLO changes substantially.
~~~

For cross-team decisions, use RFCs to gather feedback within a clear deadline:

~~~text
Problem and goals
Non-goals
Affected contracts and consumers
Options and trade-offs
Security/data/reliability impact
Compatibility and migration plan
Rollout, observability and rollback
Owners/DRIs
Decision deadline and escalation
~~~

**Do not write ADRs for variable names.** Create them only when a decision has significant impact, is hard to reverse, touches policy, or needs future context. Keep documents concise, owned, and close to the development workflow.

### 17.1. Resolving Disagreement Without Endless Consensus

An RFC should not stall indefinitely because people have differing preferences. Define:
- Clear decision owner.
- Technical and business criteria.
- Feedback deadline.
- Who holds final decision authority in that scope.
- Escalation path for policy conflicts or cross-team risks.
- Record dissenting views and rationale for the chosen option.

For mandatory safety policies, never simply overrule the policy owner. For local choices already honoring contracts, other teams have no veto just because they prefer another framework.

## 18. RACI/DRI to Prevent Ownership Gaps

A **DRI (Directly Responsible Individual/Owner)** is the person/team accountable for driving a decision or outcome. **RACI** describes Responsible, Accountable, Consulted, and Informed. Exact labels may vary by organization, yet clear accountability is essential.

Example for a Payment API change:

| Activity | Payment Team | Order Team | Platform | Security |
|---|---|---|---|---|
| Design API contract | Primarily accountable | Consulted as consumer | If gateway involved | If auth/sensitive data |
| Design internal implementation | Autonomous | No approval needed | Supplies runtime/tooling | Guardrails where applicable |
| Check compatibility | Runs provider tests | Provides consumer expectations | CI support | Policy tests needed |
| Deploy Payment | Drives within policy | Informed if impacted | Platform deploy system | Monitors risk if needed |
| Payment outage incident | Primary owner | Supports end-to-end workflow | Infrastructure support | Security incident support |
| Breaking migration | Leads plan | Updates client within window | Orchestration support | Reviews if policy changes |

A common failure is “everyone is consulted, nobody is accountable.” Distinguish contract owner, service owner, and decision owner whenever scopes genuinely differ.

### 18.1. Ownership Must Follow Product and Lifecycle

Every service should have:
- Maintainer/owner team.
- Public contracts and versions.
- SLO/SLI owner.
- On-call escalation.
- Data owner / processing purpose where applicable.
- Runbook and rollback.
- Dependency list and rate/concurrency budgets.
- Lifecycle: active, deprecated, retirement plan.

If the original author leaves the team, ownership must transfer. “Nobody maintains the legacy API” is a chronic source of broken contracts.

## 19. Technical Contracts Must Be Verified Automatically

Documentation helps, yet is insufficient. **Architecture fitness functions** can run continuously in CI/CD to turn guardrails into evidence.

Examples:
- OpenAPI diffs catching breaking changes.
- Consumer contract tests verifying response shapes/behaviors.
- Schema registry compatibility checks.
- Secret scanning and dependency policies.
- Checks confirming logs omit raw tokens/PII in test cases.
- Kubernetes policies validating resource limits and security contexts.
- Smoke tests for readiness and graceful shutdown.
- API authentication/authorization integration tests.
- Linters validating HTTP error envelopes against conventions.
- Telemetry checks for trace context and service metadata.
- Database migration compatibility tests across overlapping old/new versions.
- Data contract checks on allowed exported fields.

Every fitness function needs:
1. Which rule is checked?
2. Who owns the policy?
3. Where is it checked (commit, build, deploy, runtime)?
4. Failure behavior (block, warn, exception)?
5. How to request a time-boxed exception?
6. How to review false positives and evolve rules?

**Automated gates are no excuse to skip business review.** Tools detect deleted fields, yet cannot always tell that “AUTHORIZED” changed semantic meaning. Combine automated checks with human ownership.

## 20. Guardrail-Based Governance Instead of Gates

A **gate** requires asking a human approver at every step. A **guardrail** lets teams move fast inside published safety bounds, with automated feedback when stepping outside.

Example:

~~~text
Propose local service change
           |
           v
Automated checks: tests, security, API diff, data policy
           |
           +-- Within agreed guardrails
           |         |
           |         v
           |   Team can deploy independently
           |
           +-- Contract impact or policy exception
                     |
                     v
            Review affected owners
                     |
                     v
            Migration/exception decision
                     |
                     v
              Controlled rollout
~~~

This approach protects autonomy:
- The paved road must be easier than working around it.
- Local changes do not wait for an architecture board.
- Breaking changes have clear workflows and deadlines.
- Exceptions are permitted with evidence.
- Policies are versioned and changes are announced.
- Teams can self-measure whether they satisfy rules.

### 20.1. “Golden Path” Is a Product, Not an Empty Mandate

A good paved road includes:
- Suitable service templates.
- Ready-to-use CI/CD.
- Built-in identity/secrets/telemetry.
- Health checks and graceful shutdown.
- Example API/event contracts.
- Self-service workflows.
- Migration and troubleshooting docs.
- Feedback channels and versioning.

If templates are too hard or miss real use cases, teams will copy/paste, fork, and drift into custom variants. The platform team should measure adoption, developer lead time, support burden, and exception rates to improve.

## 21. Shared Contracts Have Costs Too—Keep Them Minimal

Too many standards stifle innovation. Forcing every team to use one ORM, framework, folder layout, and caching strategy despite diverse workloads creates overhead without commensurate cross-service gain.

A shared standard should exist for at least one clear reason:
- Protecting severe risks: security, privacy, correctness.
- Significantly cutting integration/on-call costs.
- Preserving interoperability or migration ability.
- Reducing cognitive load via shared platforms.
- Protecting a shared resource or quota.
- Improving quality through cheap automation.

If it is merely one team's preference, keep it as a recommendation.

### 21.1. Opportunity Cost of Uniformity

“Consistency” does not always mean “efficiency.” A batch analytics service may use a different stack from a request-serving JVM service. If it still satisfies identity, data, telemetry, deployment, and support contracts, permitting diversity may be the right choice.

The goal is not uniform technology everywhere; the goal is **compatibility at boundaries and operability at organizational scale**.

## 22. Changing a Contract with Many Consumers

A short runbook:

1. **Inventory:** locate all registered or observed consumers, including external clients, async workers, and batch jobs.
2. **Characterize:** clarify required fields, semantics, error handling, schema versions, and security/purpose.
3. **Classify impact:** additive, behavior-changing, breaking, or security-sensitive.
4. **Propose migration:** dual-format, versioned endpoint, schema evolution, feature flag, or adapter.
5. **Agree rollout window:** provider and consumers sign off on plan, owners, and deadlines.
6. **Automate compatibility:** provider/consumer tests and contract diffs.
7. **Deploy expand phase:** support both old and new behaviors; never cut off unready clients.
8. **Observe usage:** traffic by version, consumer errors, DLQs, p99, and business outcomes.
9. **Migrate consumers:** deploy team by team within deadlines, with rollbacks.
10. **Retire old contract:** only with evidence it is safe to drop, including historical events/replay.
11. **Document decision:** update ADRs, API docs, deprecation notices, and owners.

When you do not know all consumers because an event bus is too open or clients do not register, **that is contract-governance debt to fix**; never assume nobody uses the old field.

### 22.1. Example: Changing Currency and Units

Payment API v1 returns `amount=1000` in minor units. A team wants to switch to decimal `amount=10.00` for “readability.” Keeping the same field name and endpoint could cause consumers to multiply or divide by 100 incorrectly.

Migration design:
- Keep `amountMinor` in the old API.
- Add a new `amountDecimal` field with clear type/semantics if truly needed.
- Version the schema or endpoint when changing semantics breakingly.
- Test across currencies with varying decimal places.
- Maintain a compatibility window and monitor consumer adoption.
- Deprecate the old field only after clients migrate.

This illustrates semantic risk, not a mandate forcing every payment API to use one numeric representation. Contracts must clarify money representation, rounding, and source data.

## 23. When Teams Have Conflicting Goals

### 23.1. Order Wants Low Latency; Payment Needs Risk Controls

Order asks Payment to skip fraud checks to shave 150 ms. Payment refuses because checks are a security/business constraint. This is not a failure of Order's autonomy; it is a goal conflict resolved by business/risk owners.

Right approach:
- Clarify the end-to-end SLO.
- Measure cost per step.
- Optimize fraud implementation or use async architecture where appropriate.
- Preserve mandatory risk controls.
- Document latency/correctness trade-offs explicitly.

### 23.2. Analytics Wants Every Event to Carry the Full Customer Profile

Analytics wants less coupling and easier reporting, yet full profiles widen exposure of sensitive data. Product/data owners must determine permitted fields and use cases. Dedicated views/aggregates/projections can be built instead of stuffing everything into generic events.

### 23.3. Platform Wants Every Team on One Runtime

Platform cites support costs, security patching, and operational efficiency. A team has a specialized workload needing another runtime. Rather than arguing preferences, evaluate:
- Does it meet identity/security/telemetry/deployment contracts?
- How much do support and on-call costs rise?
- What are supply chain and patch management risks?
- Does the team have capacity to operate it?
- Is there a golden-path extension or adapter option?

Pick a solution based on documented trade-offs with an accountable owner.

## 24. Microservices Scenario: Autonomy or Breaking Contracts?

System includes Order, Inventory, and Notification:

~~~text
Order Service
   |
   +-- POST /inventory/reservations
   |
   +-- Event: OrderConfirmed
                |
                v
        Notification Service
~~~

Inventory Team makes changes:

1. Switches reservation storage from SQL tables to a key-value store.
2. Moves validation into a different Java module.
3. Changes API from returning `reservationId` to returning only a boolean.
4. Changes expected latency from under 300 ms to waiting 10 seconds.
5. Merges `OUT_OF_STOCK` and `TEMPORARY_FAILURE` errors into the same status.
6. Adds new tracing spans and metrics per organizational standards.

Classification:

| Change | Nature | How to handle |
|---|---|---|
| 1. Internal storage | Autonomous if semantics, durability, and policy hold | Internal team review, thorough testing |
| 2. Module refactor | Local | Decide autonomously |
| 3. Breaking response | Cross-team contract | Versioning/migration and consumer tests |
| 4. Major latency shift | Reliability contract | Coordinate caller deadlines/SLOs |
| 5. Error semantics change | Business contract | Review and migration |
| 6. Standard telemetry | Compatible and helpful | Implement autonomously, check automation |

If Inventory claims “our database, we change what we want” for 3–5, they are ignoring contracts. If Order objects to 1–2 just because they like SQL and the old Java package layout, Order is overstepping its decision boundary.

## 25. Team Autonomy Must Be Measured

Measuring deploys/day alone may encourage splitting releases without revealing whether teams are truly independent or safe.

### 25.1. Autonomy Signals

- Lead time from idea to release.
- Ratio of local changes needing no coordinated release.
- Number of teams involved in a typical feature.
- Long-running blockers waiting on API/platform reviews.
- Time to spin up a new service via self-service.
- Number of manual steps to deploy/roll back.
- Developer cognitive load and satisfaction with golden paths.
- Number of services with clear owners, runbooks, and SLOs.

### 25.2. Contract Compliance Signals

- Breaking API/event changes caught before deploy.
- Consumer contract test failures.
- Incidents caused by schema/semantic incompatibility.
- Percentage of services supporting trace context and log metadata.
- Auth/secret/data policy violations.
- Dependencies overloaded due to non-compliant retries/quotas.
- Completeness of public contract ownership/DRIs.
- Expired or ownerless exceptions.
- Rollouts rolled back due to integration errors.
- Lag in deprecating/migrating old contracts.

### 25.3. Caution When Using Metrics

Metrics must not become raw team leaderboards. A team owning Payment carries stricter legal constraints and risk than an internal UI team; deploy speeds are not one-to-one comparable.

Use metrics to pinpoint **organizational bottlenecks and contract quality**, such as “95% of API changes wait on one reviewer due to missing automation” or “event-schema incidents spiked after skipping contract tests.”

## 26. Common Anti-Patterns

**“You build it, you own it” without operational support.** Teams get paged without observability, rollback, or infrastructure rights. Ownership requires real capability and authority.

**“Every team picks any framework, no shared telemetry needed.”** Integration and incidents become expensive. Allow tech diversity while enforcing interoperability and operations contracts.

**“One shared domain library for everyone.”** Refactoring one class forces every service to bump versions; coupling shifts from APIs to build-time dependencies.

**“Whoever owns the service can edit its API without asking anyone.”** Service ownership does not erase the rights of consumers depending on published contracts.

**“Adding a field is never breaking.”** It can expose sensitive data, exceed payload limits, or break strict parsers. Test and evaluate semantics.

**“Microservices should share a DB for convenient queries.”** Breaks schema ownership and migrations can break other teams. Use time-boxed exceptions only when unavoidable.

**“Every decision must go through the architecture board.”** Teams cannot execute local changes, approval backlogs grow. Use guardrails and automation instead of manual gates.

**“No shared standards needed because smart teams know what to do.”** Each team invents conflicting assumptions on tokens, timeouts, retries, retention, and incidents; systemic risk rises.

**“Forcing every team to use one JSON error shape is enough.”** Error semantics, retryability, idempotency, and observability are also contracts.

**“OpenAPI compiles, so we are good.”** Schemas may look identical while money math, state timing, and failure behavior change. Use semantic contract tests and reviews.

**“Each team hitting its own SLO is enough.”** Multi-service business workflows can fail while local dashboards look green.

**“If others subscribed to our event, that is their problem.”** Producers owe compatibility and deprecation per contract.

**“Adding a new API version lets us delete the old one immediately.”** Consumer migrations, historical replays, and external clients may still exist. Maintain inventories, windows, and telemetry.

**“Exceptions prove governance failed.”** Owned, bounded, reviewed exceptions can be sensible; unrecorded, eternal exceptions are dangerous.

**“Golden path mandates everything, even local choices.”** Platform turns into a bottleneck and teams lose ownership. Standardize boundaries with real payoff, not personal preferences.

**“Consensus for everything.”** Without a decision owner, RFCs drag forever. Establish scope, deadlines, and escalations.

## 27. Design Scenario: 12 Teams Building a Commerce Platform

Suppose an organization has teams:
- Identity, Customer, Catalog, Inventory, Cart, Order, Payment, Fulfillment, Notification, Analytics, Platform, Security.
- Each team has authority to deploy its own services.
- Shared API Gateway.
- Kafka for publishing domain events.
- Customer data contains sensitive personal info.
- Payment has strict quotas and idempotency semantics.
- Platform provides Kubernetes, telemetry, and CI/CD.

After six months, issues emerge:
1. Two teams use the same `status` field with different meanings.
2. Inventory changes an event schema, causing Fulfillment's DLQ to spike.
3. One team bumps retries to 5x and times out the entire Payment cluster.
4. Three services emit no trace context, making incidents hard to diagnose.
5. Catalog wants a runtime stack different from the template.
6. Analytics subscribes to every topic to collect raw payloads.
7. Platform requires manual approval on every PR.
8. An external API still has clients on an old contract, yet the team wants to delete it immediately.

### 27.1. Questions

1. Which issues are local decisions, and which are contract violations?
2. Where should owners and versioning be assigned for APIs/events?
3. What policies are needed for retries, SLOs, quotas, identity, and data sharing?
4. How can Catalog choose another runtime while staying operable?
5. How can manual approvals be replaced with fitness functions without lowering standards?
6. What migration path avoids forcing all external API clients to deploy together?
7. How do you measure both team autonomy and cross-team incident prevention?

### 27.2. Direction for Solutions

- Define event/domain semantics at boundaries, separating bounded contexts rather than reusing one `status` enum everywhere.
- Producers own event compatibility; consumers maintain contract tests and observability; breaking changes require migrations.
- Enforce shared quota/retry/deadline policies and clear per-service SLOs so no single caller amplifies load onto Payment.
- Identity/data classification are shared guardrails; Analytics receives only permitted fields and purposes.
- Catalog can adopt another runtime after proving compliance with build, security, telemetry, and support contracts, via an exception if needed.
- Platform builds CI policies, contract checks, templates, and self-service; manual reviews focus on genuine exceptions.
- Old APIs go through expand → migrate → contract with usage telemetry and notices.
- Track lead time, independent deploy rate, contract-related incidents, boundary test coverage, reliability, and unresolved exceptions.

## 28. Lightweight Process for a Local Change

A purely internal change can follow:

~~~text
Developer proposes implementation change
          |
          v
Team code review + automated tests
          |
          v
Contract/security/platform checks pass
          |
          v
Canary or direct rollout per risk
          |
          v
Observe SLO and roll back if needed
~~~

No need to contact every team for a new index if contracts are unaffected. Yet **the owning team remains accountable** if a poorly optimized query causes lock contention on a shared DB. Local decisions do not exclude externalities; when shared impacts surface, adjust budgets and coordinate.

## 29. Process for a Cross-Team Change

A public contract change can follow:

~~~text
Identify affected consumers
          |
          v
Draft contract change proposal
          |
          v
Review data/security/reliability semantics
          |
          v
Agree compatibility + rollout phases
          |
          v
Add provider/consumer contract tests
          |
          v
Expand producer / deploy adapters
          |
          v
Migrate consumers, monitor usage/errors
          |
          v
Contract old version only when safe
          |
          v
Update docs/ADR/ownership
~~~

Proposals should stay concise and answer what is needed to decide: **what changes, why, who breaks, how to migrate, when to remove, how to roll back**.

### 29.1. Use Deadlines for Reviews, Not for Correctness

A response deadline keeps RFCs from hanging forever without replies. Yet an expired review timer does not automatically make a breaking change safe. When consumers are still unready, preserve compatibility or follow an approved coordination/risk process rather than deleting APIs on schedule regardless of fallout.

## 30. Checklist for Team Autonomy and Shared Contracts

Before a team changes a service or publishes a new one, confirm:

1. **Owner:** Do the service, API, event, data asset, and SLO have clear owners/DRIs?
2. **Domain:** Are bounded contexts and semantics described, avoiding arbitrary shared entities?
3. **Scope:** Is the change local or does it impact consumers, platform, or policies?
4. **API:** Are OpenAPI/protobuf/schemas, error codes, pagination, and idempotency published?
5. **Events:** Are event semantics, versions, ordering, duplicates/replay, and retention clear?
6. **Compatibility:** Are old/new producer/consumer combinations tested for rollout?
7. **Data:** Are classification, purpose, minimization, retention, deletion, and export controls protected?
8. **Identity:** Do authentication, authorization, tenant isolation, and secret management satisfy guardrails?
9. **Reliability:** Are SLOs, timeouts, deadlines, retry budgets, rate/concurrency limits, and fallbacks agreed?
10. **Observability:** Are trace propagation, structured logs, redaction, metrics, alerts, and runbooks adequate?
11. **Deployment:** Are readiness, liveness, graceful shutdown, migrations, canaries, and rollbacks ready?
12. **Ownership lifecycle:** Are consumer inventory, deprecation, escalation, and incident coordination set?
13. **Decision record:** Do major changes have an ADR/RFC with trade-offs, owner, and review date?
14. **Automation:** Do contract diffs, consumer tests, and policy checks run in CI/CD?
15. **Exceptions:** If deviating from standards, are conditions, approver, and expiration clear?
16. **Capacity:** Does the change affect quotas, shared DBs, brokers, retries, or failure domains?
17. **Cognitive load:** Does the team have capacity to operate its own decisions?
18. **Feedback loop:** After deploy, are metrics verifying contracts/SLOs and rollback readiness?
19. **Contract discoverability:** Can API/event users find docs, owners, changelogs, and support?
20. **Business outcome:** Does the decision help the product move faster without breaking system correctness and safety?

## 31. Core Takeaways

- **Team autonomy is decision authority within owned boundaries, paired with accountability for outcomes.** It is not a license to break API, event, security, data, or reliability contracts.
- **Standardize what must stay compatible and safe at boundaries; leave internal details free to evolve independently.** This lowers coupling while enabling innovation.
- **Shared contracts must cover semantics, errors, timeouts, retries, versioning, privacy, and ownership**, not merely JSON shapes.
- **Breaking changes require planned migrations**, favoring expand-and-contract, contract tests, and usage telemetry over lockstep deployments.
- **Shared guardrails should be easy to comply with via golden paths and CI/CD**, escalating only genuine exceptions/impacts to manual review.
- **Platform teams provide self-service capabilities; business teams still own domains, services, and on-call.**
- **Zero governance is chaos; excessive governance is gridlock.** Aim for minimal, clear, verifiable rules that let the entire organization change independently while keeping the system stable.
