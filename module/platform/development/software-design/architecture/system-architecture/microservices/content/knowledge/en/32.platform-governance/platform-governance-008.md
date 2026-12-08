# Architecture Decision Records and Exception Management in Microservices

## 1. Why Record Decisions Instead of Only Source Code?

In a microservices system, many crucial choices cannot be understood just by reading source code: why Order Service owns the orders table, why communication with Payment uses events instead of synchronous HTTP, why transactional outbox is required, why public APIs enforce mTLS, or why a legacy system is temporarily permitted to use an older TLS version below internal standards.

When those reasons live only in meetings, private chats, or an architect's memory, the organization faces risk when:
- Team members rotate, leave, or are unavailable during an incident.
- A service is refactored and a new team accidentally repeats a previously rejected choice.
- Multiple teams solve the same need with inconsistent approaches.
- Security/resilience standards sit on a wiki with no way to tell which services comply.
- A temporary exception quietly becomes an indefinite default design.
- The system suffers an outage and nobody can find the original assumptions behind routing, retry, cache, or data-ownership decisions.
- Auditors or compliance ask who accepted a risk, based on what evidence, and when it must be reviewed again.

An **Architecture Decision Record (ADR)** documents a significant architectural decision, its context, considered options, rationale, and consequences. An **exception/waiver** documents a scoped noncompliance against an active rule or standard, alongside risk analysis, compensating controls, an accountable owner, and an expiration date.

The two records relate closely yet **do not replace each other**. An ADR may choose one valid approach among several permitted designs; an exception marks a deviation from a mandatory requirement that needs dedicated risk governance.

### Learning Objectives

After this lesson, you will be able to:
1. Distinguish ADRs, RFCs, detailed designs, standards, policies, and exception records.
2. Write a concise ADR capturing context, tradeoffs, and consequences.
3. Manage decision lifecycles: Proposed → Accepted → Superseded/Deprecated.
4. Design an exception workflow grounded in risk, expiration, evidence, and accountability.
5. Avoid turning the Architecture Review Board into a bottleneck for every change.
6. Link ADRs and exceptions with service catalogs, code, pull requests, pipelines, and incidents.
7. Use policy-as-code and automated checks to enforce standards without manual approval every time.
8. Separate local service-team decisions from choices affecting multiple bounded contexts.
9. Measure governance quality by risk, ownership clarity, and safe adaptability.
10. Apply this governance model in multi-team microservices organizations.

## 2. Five Frequently Confused Document Types

| Type | Core question | When needed | What not to do |
| --- | --- | --- | --- |
| **ADR** | Why choose this design and accept these tradeoffs? | Decisions with long-term impact, high reversal cost, or multi-party effect | Write it like an active implementation task list |
| **RFC / design proposal** | How do we propose, compare, and gather feedback before deciding? | Unsettled direction needing critique or detailed design | Treat a draft proposal as approved policy |
| **Architecture standard** | What should or must be implemented consistently? | Shared rules across multiple teams/services | Blur the line between "MUST" and "RECOMMENDED" |
| **Exception / waiver** | Why may one target temporarily deviate from a standard, under what risks and bounds? | Active mandate exists that a service cannot meet yet | Approve permanently or without an owner |
| **Runbook / operational procedure** | What steps run in order during operations or failures? | Deploys, rollbacks, incidents, DR, migrations | Substitute a command list for design rationale |

Complementary artifacts:
- **Architecture diagram:** visualizes structure, data flows, and boundaries.
- **API contract:** specifies exact behavior between provider and consumer.
- **Threat model:** identifies assets, trust boundaries, threat scenarios, and controls.
- **Service catalog:** maps owners, repositories, dependencies, SLOs, and docs.
- **Risk register:** tracks organizational risks and portfolio-level treatments.
- **Change request:** executes a concrete change with timing and rollback.
- **Postmortem:** captures incidents and lessons, potentially triggering a new ADR.

A good ADR links to RFCs, threat models, and PRs without copying their full contents. Every exception record must cite the **exact violated standard** and any related ADR.

## 3. An ADR Records a Significant Decision

A typical ADR answers:

1. **Context:** what problem and real constraints exist?
2. **Drivers:** which goals, non-functional requirements, and assumptions matter most?
3. **Options:** what viable alternatives exist?
4. **Decision:** which option is chosen, and within what scope?
5. **Rationale:** why does that option fit the current context best?
6. **Consequences:** benefits, costs, risks, technical debt, and operational obligations?
7. **Status:** proposed, accepted, or superseded?
8. **Ownership and evidence:** who decides, who must be consulted, which docs/tests support it?
9. **Review triggers:** which changed assumptions or thresholds invalidate the decision?

ADRs do not need to be long. A crisp 1–3 page ADR with clear reasoning beats a 40-page technology overview. For complex designs, put deep specs or benchmarks in linked docs so the ADR stays readable.

### What Deserves an ADR?

Likely candidates:
- Data ownership boundaries between Orders and Payments.
- Choosing asynchronous events over synchronous calls for a workflow.
- Partition key/ordering rules and event schema compatibility.
- Adopting Saga over distributed transactions.
- Workload identity verification and user context propagation.
- Consistency models and SLOs for derived read models.
- Regional failover topology and RPO/RTO tradeoffs.
- Extracting a bounded context into a standalone service.
- Versioning/deprecation standards for public APIs.

You do not need an ADR for variable names, boundary-preserving refactors, class naming, or routine minor package bumps that carry no meaningful architectural impact.

**Pragmatic test:** if a newcomer six months from now might ask "why did the system do it this way instead of the alternative?", it likely merits an ADR.

## 4. Accepted Does Not Mean Immutable

A decision is usually optimal **for a specific context**, not an eternal truth.

For example, in year one, the system uses PostgreSQL as a search read model due to modest traffic, simple queries, and team SQL expertise. Two years later, catalog growth, full-text ranking, and fuzzy search demand switching to OpenSearch.

The old ADR remains valuable:
- Explains why a dedicated search engine wasn't adopted initially.
- Documents the assumptions and operational costs weighed at the time.
- Clarifies what changed to render the prior decision obsolete.
- Aids historical incident/audit reviews covering the earlier era.

The proper workflow is creating a **new superseding ADR** with bidirectional links. Never quietly rewrite an accepted ADR to make history look as if the earlier choice never happened.

### Typical Lifecycle

```text
Draft / Proposed
      |
      | discussion, evidence, owners
      v
   Accepted
      |
      +------> Implemented / In force
      |
      +------> Superseded by new ADR
      |
      +------> Deprecated / Retired
      |
      +------> Rejected (only for unaccepted proposals)
```

No single status set fits every org; what matters is unambiguous status meanings and a clear way to locate **currently active decisions**.

## 5. Markdown ADR Template

A concise template stored alongside the repo or in a central architecture registry:

```markdown
# ADR-0042 — Transactional outbox for Order events

Status: Accepted
Date: 2026-11-12
Owners: Order Lifecycle Team
Decision makers: Order Tech Lead, Platform Reliability
Scope: Orders DB -> orders.events
Related: RFC-018, EVENT-CONTRACT-007, runbook/order-outbox
Supersedes: None
Review trigger: DB engine change or event delivery RPO/SLO shift

## Context

Order Service currently writes to its database and publishes to Kafka
in two separate steps. When the DB commit succeeds and publishing fails,
consumers may never receive the event.

## Decision drivers

- Never lose event emission intent after a business commit.
- Avoid distributed transactions spanning DB and broker.
- Consumers tolerate at-least-once delivery and handle idempotency.
- Backlog, replay, and DR recovery must be observable.

## Options considered

1. Dual write DB then Kafka — simple, but creates an event-loss window.
2. Transactional outbox + CDC/relay — adds tables and backlog ops.
3. Distributed transaction — complexity/operability unsuitable.

## Decision

Write business rows and outbox rows in the same DB transaction.
A relay publishes outbox events to Kafka; every event carries eventId
and aggregateVersion. Consumers must be idempotent.

## Consequences

Positive:
- Business commits and event intent never diverge.
- Controlled event retries and replays become possible.

Negative:
- Adds outbox tables, relay, metrics, and cleanup jobs.
- Duplicate publishes can occur if relay crashes between publish and checkpoint.

## Validation

- Crash test after DB commit, prior to publish.
- Relay duplicate-publish and consumer idempotency tests.
- Metrics: outbox oldest age, publish failures, DLQ.

## Review

Revisit if changing brokers, altering transaction boundaries,
or if outbox backlog exceeds SLO targets.
```

Dates, IDs, team names, and reference codes are **illustrative examples**, not claims about any real organization. Real deployments require real owners, approval evidence, and accessible links.

## 6. Recording "Why Not" Matters as Much as "What Was Chosen"

A useful technical record states **options considered** and tradeoffs. Writing "we picked Kafka because Kafka is great" tells future readers nothing about constraints or rejected alternatives.

Example: choosing integration style between Orders and Payments:

| Option | Benefits | Costs/risks |
| --- | --- | --- |
| Synchronous HTTP in checkout request | Immediate result, simpler flow | Increases availability/latency coupling, timeout unknowns |
| Event-driven with saga | Reduces temporal coupling, persists pending states | Eventual consistency, complex dedup and reconciliation |
| Direct shared database | Fewer APIs short-term | Breaks data ownership, schema coupling, blocks independent deploys |
| Distributed transaction | Promises atomicity within supported scope | Coordination, latency, failure modes, and support overhead |

Context dictates the winner:
- If users need immediate authorization feedback, synchronous HTTP may fit.
- If workflows can take minutes and must survive provider outages, sagas/events fit better.
- If data shares a strict transactional invariant, reconsider service boundaries instead of forcing cross-service distributed transactions.

ADRs must state selection criteria rather than turning architectural slogans into absolute laws.

## 7. Separating Facts, Assumptions, and Preferences

Many ADRs fall short because they blend three distinct inputs:

**Measured fact:** "Peak p99 latency across the payment gateway measured 900 ms during load testing."

**Unproven assumption:** "Traffic may triple within two years."

**Preference:** "The team prefers Spring Boot due to existing familiarity."

All three can inform a decision, provided each is labeled honestly.

A drivers table:

| Driver | Evidence type | Verification method |
| --- | --- | --- |
| Event intent RPO under 1 minute | SLO/requirement | DR drill, outbox age |
| Peak traffic ~2,000 messages/sec | Historical observation | Broker metrics, load tests |
| 3x growth in 18 months | Assumption | Quarterly product forecast review |
| Independent Orders deployments | Architectural requirement | Mixed-version contract tests |
| Avoid operating another DB | Cost/preference | Platform capacity review |

**Review triggers** should attach to critical assumptions. When growth forecasts or operational costs shift, revisit the ADR instead of clinging to an outdated fit.

## 8. Decision Scope and Team Autonomy

Not every ADR needs approval from an enterprise architecture board.

Tier by scope:

| Tier | Examples | Decision owner | Consulted parties |
| --- | --- | --- | --- |
| **Local/team** | Internal module layout, service-local caching, internal retries within policy | Service owner team | Internal reviewers |
| **Domain/context** | API/event contracts, database models, transaction invariants | Bounded-context owner | Affected consumers/producers |
| **Cross-team/platform** | Telemetry standards, workload identity, API gateway, schema registry | Platform/domain architecture owners | Impacted stream teams |
| **Organization-wide/high risk** | Data residency, encryption baselines, public trust boundaries, regional DR | Authorized architecture/security/risk decision makers | Security, compliance, SRE, business owners |

This is a reference delegation model; organizations must define concrete authorities. Route decisions by **blast radius, regulatory scope, and number of affected teams**, not the author's job title.

An internal refactor preserving contracts passes via normal PR review. A one-line change weakening customer data protection requires review by the accountable risk authority.

## 9. Architecture Governance Does Not Mean Centralized Approval of Everything

Avoid two extremes:

**Zero governance:**
- Every team invents authentication, event versioning, and secret storage.
- API compatibility goes unchecked.
- Nobody owns shared failure domains.
- Audits find only untraceable chat threads.

**Heavyweight governance:**
- Every PR waits on an architecture board.
- Small changes stall for weeks waiting for slots.
- Vague rules force repeated clarification cycles.
- The board becomes the de facto owner of every incident without operating services.

Balanced model:
1. Establish a clear set of **principles and standards**.
2. Delegate local decisions to team owners.
3. Encode automatable guardrails into CI/CD and service templates.
4. Reserve deep review for cross-boundary or high-risk changes.
5. Record ADRs for long-lived, consequential decisions.
6. Provide a transparent, expiring exception workflow.
7. Measure decision lead time, overdue exceptions, and control effectiveness.
8. Update standards as risks and org needs evolve.

Ask **"how do we control risk while helping teams deliver value to production?"**—not merely "who holds sign-off power?".

## 10. Distinguishing Principles, Standards, Guidelines, and Controls

A shared taxonomy reduces friction:

| Category | Example | Mandatory nature |
| --- | --- | --- |
| **Principle** | Services own their own data | Guides design; deviations need explanation |
| **Standard** | Public APIs must follow baseline versioning and auth | Mandatory within defined scope/effective dates |
| **Guideline** | Prefer async for tasks not needing immediate responses | Recommended; justified alternatives are valid |
| **Control** | CI blocks images with hardcoded secrets or excess privileges | Mechanism enforcing or measuring compliance |
| **Reference architecture** | Spring Boot template with tracing, health, and pipelines | Helpful pattern, not blindly suited to every case |
| **Exception** | Service temporarily exempt from control X until date Y with mitigations | Bounded, approved, and tracked |

Before requesting an exception, know **what rule** is actually being violated. If a doc only says "prefer event-driven" without a mandatory mandate, choosing HTTP may merit an ADR rather than an exception.

**Never turn a guideline into a surprise CI blocker.** Every mandatory requirement needs a version, scope, effective date, owner, and clear rationale.

## 11. Decision and Standards Registry

A repository can be structured as:

```text
architecture/
  README.md
  principles/
    data-ownership.md
    failure-isolation.md
  standards/
    SEC-001-workload-identity.md
    API-004-versioning.md
    OBS-003-trace-context.md
    REL-006-timeouts-and-retries.md
  decisions/
    ADR-0001-database-per-context.md
    ADR-0042-order-transactional-outbox.md
    ADR-0043-payment-state-machine.md
  exceptions/
    EXC-0031-legacy-order-auth-migration.md
  templates/
    adr-template.md
    exception-template.md
  catalog/
    service-ownership.md
```

ADRs can live inside service repositories close to code, or in a central registry for org-wide search. If decentralized, maintain a **searchable index** tracking ID, status, owner, linked standards, and services. If centralized, keep contribution friction low.

Minimum registry requirements:
- Stable, never-reused IDs.
- Title, status, owner, scope, and dates.
- Links to related docs, PRs, and service catalog entries.
- Search by service, domain, team, standard ID, and decision type.
- Version-controlled edit history.
- Read access controls protecting sensitive details.
- Clear distinction between "in force" and "superseded".
- Tracking for review triggers and exception expirations.

Never delete superseded ADRs to "clean up"; historical decisions remain vital for audits, rollbacks, and post-incident learning.

## 12. Where Do ADRs Fit in the Git Workflow?

A **Docs-as-Code** workflow:
- Author Markdown files in the team repo or shared architecture registry.
- Open pull requests to collect stakeholder feedback.
- Focus reviews on logic and tradeoffs, not typos alone.
- Merge once proper decision authority approves and acceptance criteria are recorded.
- Link the ADR in implementation PRs and the service catalog.
- Use version control for decision history instead of silently editing accepted ADRs.

An implementation PR can carry:
- `docs/adr/0042-transactional-outbox.md`.
- Related benchmarks or threat models.
- RFC links and impacted consumer lists.
- CI checks on ADR metadata (ID, status, owner, links).
- Follow-up issues and deployment plans.

**Merging an ADR does not prove the decision is live in production.** Track "accepted" separately from implementation/adoption status, linking concrete PRs, tests, and dashboards.

In regulated domains requiring formal sign-off, Git reviews can provide supporting evidence without automatically replacing dedicated cryptographic/delegated approval workflows.

## 13. Full ADR Example: Checkout-to-Payment Communication

Real-world problem:
- Checkout needs payment authorization, yet the payment provider occasionally times out.
- Synchronous calls give low latency on the happy path.
- Payment records must avoid double captures.
- Unknown outcomes require reconciliation.
- Teams want independent service deployments.

Three options:
1. Synchronous HTTP with idempotency and pending states on timeout.
2. Asynchronous orchestration via queues and workflow state.
3. Shared DB transaction spanning Checkout and Payments.

Suppose the teams select Option 1 on the request path, routing uncertain outcomes into a state machine and asynchronous reconciliation.

Example ADR:

```markdown
# ADR-0073 — Payment authorization from Checkout

Status: Accepted
Date: 2026-11-12
Scope: Checkout -> Payment Authorization API
Owners: Checkout Team, Payments Team
Approvers: Domain owners on each side
Review trigger: p99 authorization > 2s or rising provider outages

## Context
Checkout must return fast feedback on successful authorizations,
yet network timeouts leave ambiguity over whether the provider committed.

## Drivers
- Never double-charge on retries.
- Clear contract states: AUTHORIZED/DECLINED/PENDING.
- Bounded user wait time.
- Independent service deployments.

## Options
1. Sync HTTP + stable operationId + reconciliation.
2. Event-driven async authorization.
3. Shared DB transaction.

## Decision
Use HTTP within the request budget, passing an immutable operationId.
On timeout/unknown, Checkout records PENDING and reconciles via
provider operation identity; never blindly re-charge.

## Consequences
- Fast happy-path response.
- Requires idempotency, pending UX, and reconciliation workers.
- Authorization availability tracks provider health.
- Prohibits infinite retries or minting new operationIds.

## Evidence
Contract tests for AUTHORIZED/DECLINED/PENDING;
fault-injection test for timeout-after-provider-success;
reconciliation runbook and traceId correlation.

## Rollout
Provider contract first; consumer handles new states;
canary; watch unknown-operation counts; retire legacy path.

## Review
Re-evaluate if p99, traffic, or product requirements change.
```

This ADR captures **choices and constraints** without turning into a full API spec or detailed runbook. Execution details and schema examples link out to separately owned docs.

## 14. When Must You File an Exception Instead of an ADR?

Suppose company standard `SEC-001` mandates:
> All internal/public service APIs must enforce mTLS or equivalent workload identity by the effective date.

A partner-managed legacy system supports only server-side TLS and cannot enable client certs for 60 days. The team has a valid technical constraint, yet still **fails the standard**.

In this case:
- An ADR can document the partner integration architecture and long-term target.
- An exception record logs the `SEC-001` gap, risk assessment, compensating controls, expiration date, and risk approver.
- Release pipelines and the service catalog know which endpoint holds the exemption and until when.
- A migration plan, verification evidence, and pre-expiry alerts are active.

**Never write an ADR saying "we decided not to use mTLS" to dodge the exception workflow.** Deviations from mandatory standards require explicit approval from the accountable risk owner.

Conversely, picking HTTP vs. gRPC when standards allow both needs only an ADR; demanding exceptions for every permitted choice turns governance into red tape.

## 15. Defining Exceptions Precisely

An exception should be understood as:

> A **time- and scope-bounded approval** allowing a specific target and behavior to deviate from an active requirement, backed by documented risk analysis, compensating controls, and a remediation/review plan.

Recommended mandatory fields:
- **Exception ID:** e.g., `EXC-0031`.
- **Standard/control ID and version:** which requirement is waived.
- **Object scope:** exact service, repository, environment, endpoint, region, tenant, data.
- **Current noncompliance:** present behavior and root cause.
- **Business justification:** why immediate compliance is blocked.
- **Risk analysis:** likelihood/impact, exposed assets, threat scenarios.
- **Compensating controls:** verifiable risk-reducing safeguards.
- **Owner/accountable person:** who drives remediation.
- **Risk approver:** authorized party accepting residual risk.
- **Start date, expiry date, review date:** explicit validity window.
- **Remediation plan:** milestones, owners, tracking tickets, completion proof.
- **Monitoring/kill switch:** how to detect rising risk and revoke early.
- **Evidence links:** tests, scans, diagrams, threat models, approval records.
- **Status:** Requested/Approved/Expired/Closed/Revoked or equivalent state machine.

An exception stating "Service A is exempt from security checks" is **far too broad**. Exceptions must name exact controls and the narrowest viable scope.

## 16. Exception Record Template

```yaml
exception_id: EXC-0031
title: "Legacy partner endpoint lacks mTLS support"
status: approved
standard:
  id: SEC-001
  version: "2.3"
  requirement: "Mutual workload authentication"
scope:
  service: shipping-adapter
  environment: production
  endpoint: "partner-shipping.example/internal/callback"
  data_classification: restricted
  region: "ap-southeast-example"
requested_by: shipping-platform-owner
accountable_owner: shipping-team-lead
risk_approver: delegated-security-risk-owner
start_date: "2026-11-12"
review_date: "2026-12-01"
expires_at: "2027-01-12"
justification: >
  Partner needs migration runway to upgrade endpoint and issue client certs;
  forcing an immediate cutover breaks delivery confirmation flows.
risk:
  scenarios:
    - "Endpoint impersonation under compromised network path"
  inherent_level: high
  residual_level: medium
compensating_controls:
  - "IP allowlist + private egress route per infrastructure constraints"
  - "OAuth audience-bound credentials with short lifetime"
  - "Strict request signing and replay protection"
  - "Dedicated audit and anomaly alerting"
remediation:
  target: "Migrate to mTLS per SEC-001"
  milestones:
    - "Sandbox certificate onboarding"
    - "Staging integration test"
    - "Canary production switch"
    - "Remove exception policy"
  tracking_issue: "SEC-MIGRATION-EXAMPLE"
evidence:
  threat_model: "link-to-approved-model"
  control_test: "link-to-control-verification"
  approval: "link-to-approval-record"
```

This is **illustrative data**, not a universal schema mandate. Hostnames, dates, IDs, and approvals are fictional. Compensating controls must be evaluated by Security against a threat model; IP allowlists or request signing **do not automatically match** mTLS across every threat scenario.

An exception counts as **active** only when status, validity window, scope, and independent approval satisfy policy. Never let the mere presence of a YAML file bypass all CI controls.

## 17. Exceptions vs. Permanent Risk Acceptance

Businesses may consciously accept certain long-term risks, yet calling every risk acceptance a "temporary exception" muddies governance.

Distinguish:
- **Temporary exception:** active standard not yet met, carrying remediation milestones and expiry.
- **Risk acceptance:** authorized leadership accepts residual risk per enterprise risk process, typically with periodic reviews.
- **Policy change:** org updates the standard because the old rule no longer makes sense, via formal assessment and versioning.
- **Waiver for legacy end-of-life:** tightly scoped to a retiring system with a real shutdown timeline.
- **Emergency exception:** short-lived approval during an incident or security patch, followed by post-review.
- **False positive suppression:** scanner misreported a non-issue; requires proof of non-violation rather than a true exception.

When many services repeatedly request the same exception, two causes stand out:
1. Teams face a shared technical barrier needing platform enablement.
2. The standard is miscalibrated or lacks a viable execution path.

In both cases, **redesign the policy or platform**, rather than endlessly renewing waivers.

## 18. Exception Request and Approval Workflow

Illustrative lifecycle:

```text
Identify deviation
        |
        v
Create scoped exception request
        |
        v
Security/architecture risk assessment
        |
        +----> Missing evidence -> Request changes
        |
        v
Choose compensating controls + remediation
        |
        v
Authorized risk decision
        |
        +----> Rejected -> comply or change design
        |
        v
Approved with scope and expiration
        |
        v
Implement and verify compensating controls
        |
        v
Continuous monitoring and milestone reviews
        |
        +----> Remediated -> Close
        +----> Conditions violated -> Revoke/escalate
        +----> Expiration approaching -> Reassess
        +----> Expired -> No automatic continuation
```

Submissions must give reviewers enough context to judge **concrete risk**. Never approve solely on "urgent business deadline" without blast radius, data classification, and controls. Conversely, workflows should not take weeks for low-risk deviations with well-understood mitigations.

### Risk-Based Routing

| Risk level | Example | Appropriate review |
| --- | --- | --- |
| Low | Deviating from a recommendation unrelated to sensitive data | Team owner or automation |
| Medium | Temporary observability gap on an internal service | Platform/architecture owner, with deadline |
| High | Altering auth, encryption, tenant isolation, or DR for sensitive data | Security/risk authority and affected business owner |
| Critical/unacceptable | Missing mandatory legal control, severe data exposure risk | Exceptions prohibited outright |

This table illustrates routing logic; real approval criteria depend on law, policy, and organizational delegation. Some mandates **cannot be waived** even if someone offers to accept responsibility.

## 19. Approval Authority and Separation of Duties

Exception requesters naturally want to ship fast. Risk reviewers must remain sufficiently independent to evaluate impact, especially for security and compliance.

Reference RACI matrix:

| Activity | Service team | Platform/Architect | Security/Risk | Product owner | Audit/Compliance |
| --- | --- | --- | --- | --- | --- |
| Author local ADR | R/A | C | C if relevant | I/C | I when needed |
| Decide cross-service standard | C | R/A | C/A per control | C | C |
| Request exception | R | C | C | C | I |
| Analyze residual risk | R provides evidence | C | R/A per policy | C | C |
| Approve high-risk exception | C | C | A per delegation | C/A if required | C |
| Execute remediation | R/A | C | V verifies controls | I | I |
| Track expiry/evidence | R | R supports automation | A for risk review | I | I/C |

R = Responsible, A = Accountable, C = Consulted, I = Informed (V = Verifies). This is not a mandatory RACI. Where multiple parties review by risk type, clarify **one ultimate accountable owner** per flow to avoid ambiguity.

A service owner **must never self-create, self-assess, and self-approve severe security exceptions** without independent review when policy requires separation of duties.

## 20. Exception Expiration and Lifecycle

Exceptions must never be "indefinite," or systems slowly forget why they exist.

Minimum mechanisms:
- `requested_at`, `approved_at`, `starts_at`, `expires_at`.
- `review_at` sufficiently ahead of expiry to act.
- `last_verified_at` and proof compensating controls remain active.
- `remediation_owner` and milestones.
- Alerts when approaching expiry, overdue, or when conditions shift.
- Revocation capability if risk escalates, without waiting for expiry.
- Closure only after compliance verification, never solely on PR merge.
- Renewals recorded as **fresh audited assessments**, never overwriting old expiration dates in-place.

Illustrative rule:
- Warn 30 days ahead.
- Escalate 7 days ahead if remediation evidence is missing.
- Upon expiry, release gates block new deployments in that scope per policy, with an authorized emergency override path.
- For live production services, expiry does not necessarily mean auto-killing running Pods (which could trigger a major outage); follow a pre-defined incident/escalation plan.

An expired exception represents **active noncompliance** needing management—never confuse "we haven't deployed a new build" with "the risk is gone".

## 21. Scopes Must Be Narrow

Constrain exceptions along four dimensions:

1. **Target:** exact service, endpoint, repository, or workload identity.
2. **Environment:** production/staging/region/cluster.
3. **Rule/behavior:** exact control ID and permitted deviation.
4. **Time:** start, expiration, and early-revocation conditions.

Good example:

```text
EXC-0031:
  service = shipping-adapter
  endpoint = /partner/callback
  environment = production
  policy = SEC-001.require-client-mtls
  expires = 2027-01-12
```

Bad example:

```text
All shipping projects may bypass transport security
until migration is complete.
```

The bad example lacks dates, boundaries, and verification. When enforced via policy-as-code, overly broad scopes let unrelated endpoints slip past controls unnoticed.

## 22. Policy-as-Code and Automated Guardrails

Explicit standards can become automated checks:

- Block images with high-risk secret-scanning findings.
- Require Pod resource requests/limits per policy.
- Require dedicated ServiceAccounts for workload identity.
- Require artifact provenance/signatures per active standard.
- Require schemas/owners/SLOs on public APIs.
- Require compatibility tests on database migrations.
- Block wildcard network access without proper approval.
- Require health probes and standard logging/tracing configs.

Illustrative pipeline:

```text
Pull Request
    |
    +--> Lint + unit tests
    +--> Contract verification
    +--> Security scans
    +--> Architecture policy checks
                    |
                    v
          Any policy violation?
                /         \
              No           Yes
              |             |
              v             v
          Continue     Valid scoped exception?
                            /     \
                          Yes      No
                          |         |
                          v         v
                  Verify controls   Block and guide remediation
                  + expiry + risk
                          |
                          v
                   Continue with evidence
```

Never check merely whether "an exception ID exists". Gates must verify the ID matches the exact service/control/version/scope, holds approved status, is unexpired, and has verified compensating controls.

In Kubernetes, use admission policies, OPA/Gatekeeper, or Kyverno as appropriate; in Git, linters/custom checks; in artifact pipelines, security scanners. Match tools to reality rather than treating a tool brand as proof of compliance.

## 23. Illustrative Policy Evaluation Logic

Pseudocode independent of any specific policy engine:

```text
function allowDeployment(service, target, control):
    if meetsStandard(service, target, control):
        return ALLOW

    exception = approvedExceptions.find(
        serviceId = service.id
        and environment = target.environment
        and controlId = control.id
        and controlVersion = control.version
    )

    if exception is absent:
        return DENY("Missing control and no scoped exception")

    if exception.status != APPROVED:
        return DENY("Exception not approved")

    if now < exception.validFrom or now >= exception.expiresAt:
        return DENY("Exception outside validity window")

    if not exception.scope.matches(target):
        return DENY("Exception does not cover this deployment")

    if not verifyCompensatingControls(exception):
        return DENY("Compensating controls not verified")

    emitAudit(service, control, exception.id, decision = ALLOW)
    return ALLOW
```

This is conceptual logic. Production engines must handle timezones, clock skew, signed approval evidence, cache invalidation, service identity, registry availability, and fail-safe modes. "Allow everything when the registry is unreachable" creates a bypass; "block everything when the registry blips" causes pipeline outages. Choose behavior from your risk model and operational resilience targets.

**Never let PR contents self-declare `approved=true` to bypass controls.** Approval evidence must originate from an independent, authoritative source.

## 24. Security Exceptions: Don't Turn Waivers Into Vulnerabilities

Common scenarios:
- Legacy service cannot support mTLS yet.
- Third-party library has a vulnerability with no patch yet, or upgrading breaks compatibility.
- Service needs wider egress during a migration.
- Encryption/backup mechanism hasn't met the latest baseline.
- Workload cannot auto-rotate secrets due to a legacy provider.

Evaluate:
1. Which threat scenarios remain open?
2. What data or privileges could be exposed or abused?
3. Which trust boundary encloses the affected system?
4. Are compensating controls tested?
5. Will monitoring detect exploitation or violations?
6. What is the exposure window and emergency revocation plan?
7. Do compliance/legal obligations permit an exception?
8. If unmitigable, can the architecture change or the feature be disabled?

Never treat exceptions as a license to turn off logging, drop authentication, or share static credentials indefinitely. For critical controls, certain risks **cannot be accepted at the team level**.

## 25. Reliability and SLO Exceptions

Not every exception is security-related.

Operational standards might require:
- Critical services expose readiness/liveness health probes.
- SLOs and burn-rate alerts configured.
- Graceful shutdown, retry budgets, and circuit breakers for mandatory downstreams.
- RPO/RTO targets and DR drills for critical data.
- Immutable artifacts and rollback paths.

A legacy service unable to automate DR tests within one quarter might seek an exception if:
- Exposed business operations and data at risk are explicitly listed.
- A manual restore runbook has been tested in a sandbox.
- Extra backup verification and replication-lag alerts are enabled.
- An accountable owner, automation milestones, and expiry are set.
- The risk approver accepts the residual RPO/RTO impact.

When an error budget is exhausted, waiving a deploy gate must be judged on user impact and release policy—never granted casually for "being in a hurry".

A **reliability exception** still requires scope, evidence, and expiration just like a security exception, differing only in reviewers and owners per policy.

## 26. Data and API Contract Exceptions

Common cases:
- Old consumers haven't upgraded schemas yet, forcing the provider to keep a deprecated endpoint past standard timelines.
- Legacy integration uses read-only shared database access during decomposition.
- An event topic lacks schema registry compatibility checks temporarily.
- A data warehouse must read legacy schemas despite a newer model existing.
- Batch exports run manually because connectors aren't ready.

Risks:
- Breaking API changes and lockstep deployment failures.
- Violated data ownership.
- Overly broad database permissions.
- Event replays failing on older schemas.
- Sensitive data duplicated outside policy bounds.
- Drift between sources of truth and read projections.

Exceptions need a migration path such as:
```text
Temporary shared DB read
   → add read API/CDC contract
   → migrate consumer
   → verify parity and access
   → revoke direct database grants
   → close exception
```

Never close the exception just because new code deployed while old DB grants remain active. **Verified removal evidence** is the closure condition.

## 27. Architectural Decisions During Incidents and Emergency Changes

During severe outages, operators must act rapidly:
- Disable a failing feature.
- Fail traffic over to another region.
- Adjust retry limits, circuit breakers, or load shedding.
- Temporarily enable a degraded fallback to protect users.
- Block an abusive or unstable integration.

Convening a 3-day board during an active outage makes no sense. Equally, high-risk emergency moves must not vanish from institutional memory.

Workflow:
1. Incident commander and authorized responders make the emergency call.
2. Record action, timestamp, owner, and impact in the incident log.
3. Apply mitigations with rollback or expiration hooks where possible.
4. Post-incident, file a retrospective ADR or exception record if the change leaves lasting architectural or risk impact.
5. Assess residual risk, controls, and remediation.
6. Close out temporarily or formalize the design through normal channels.

**Emergency exceptions need short expiration windows and post-incident reviews.** Incident resolution does not justify keeping an indefinite bypass.

## 28. Linking ADRs and Exceptions to the Service Catalog

The service catalog provides quick lookup for:
- Service owner and on-call.
- Repository, runtime, cluster/region.
- Public APIs/events and data classification.
- Dependencies and downstream consumers.
- SLOs, dashboards, and runbooks.
- Active ADRs impacting the service.
- Active exceptions and expiration dates.
- Standards/control coverage and evidence.
- Active PRs/migrations modifying boundaries.

Example record:

```yaml
service: orders
owner: order-lifecycle-team
tier: critical
data_classification: restricted
repository: "git.example/org/orders"
adrs:
  - ADR-0042
  - ADR-0073
exceptions:
  - id: EXC-0031
    note: "example only; verify scope before attaching"
standards:
  - API-004@2.1
  - OBS-003@1.4
  - SEC-001@2.3
links:
  dashboard: "service-observability-link"
  runbook: "service-incident-runbook-link"
```

Fields and paths are illustrative, not real corporate data. What matters is that developers can locate decisions without knowing an architect's name. Sync metadata via CI/catalog automation where possible rather than editing out-of-sync wikis by hand.

## 29. Traceability: Connecting Requirements, ADRs, Code, Controls, and Evidence

A traceability chain:

```text
Business requirement / Risk
             |
             v
         RFC / ADR
             |
             +--> Standard/control IDs
             +--> Alternatives and tradeoffs
             +--> Threat model / capacity evidence
             |
             v
       Implementation PRs
             |
             +--> Tests / CI policy evidence
             +--> API/event contract versions
             |
             v
      Deployment / Release record
             |
             +--> Image digest + config version
             +--> Canary/SLO results
             |
             v
       Operational feedback
             |
             +--> Incident / postmortem
             +--> Review trigger / new ADR
```

For exceptions, add:
```text
Failed control
     |
     v
Exception request → Risk decision → Compensating control
     |
     v
CI/deployment policy records exception ID
     |
     v
Remediation PRs → Verification → Exception closure
```

Not every change needs exhaustive documentation. Match traceability depth to **risk and impact**. An internal sandbox without sensitive data needs lighter records than a regulated payment service.

## 30. Managing IDs, Versions, and Supersession

Pragmatic rules:
- Every ADR carries a unique, stable ID, e.g., `ADR-0042`.
- Every exception carries its own ID, e.g., `EXC-0031`.
- Never reuse IDs, even for rejected or retired records.
- Titles may evolve, while IDs stay fixed.
- When reversing or updating a decision, author a new ADR specifying `Supersedes: ADR-0042`.
- Update the old ADR's metadata (`Superseded by: ADR-0079`) if workflows allow, without rewriting historical reasoning.
- Standards carry versions and effective dates; exceptions reference exact control versions.
- When a standard bumps a major version, review existing exceptions for continued validity or re-approval.
- Preserve indices or redirects when services split or merge away from old repos.
- Protect ADRs containing sensitive context with proper read permissions and sanitized public summaries instead of leaking secrets.

Useful rule: **separate historical rationale from current status**. Current standards evolve, yet the reasoning behind yesterday's decision must remain legible.

## 31. Sizing ADRs: Concise Yet Evidenced

An effective ADR layout:
- 1 paragraph of context with concrete numbers/constraints.
- 3–5 decision drivers.
- 2–4 realistic options with tradeoffs.
- 1 clear decision with explicit scope.
- Honest positive and negative consequences.
- Reviewers and validation plan.
- Links to supporting detail.

Phrases to avoid:
- "We chose X because it is best practice."
- "Chose Kafka because it is scalable."
- "Will make things faster."
- "Security approved it."
- "Compatible with all systems."

Replace with:
- "Chose event-driven because callers don't need immediate responses, up to 2 minutes of latency is acceptable, and consumers are idempotent."
- "Load tests at 4,000 events/sec peak showed stable consumer processing within current quotas; re-measure if volume exceeds threshold."
- "Security approver recorded in approval log; residual risk and expiry tracked in EXC-..."
- "Applies solely to Orders read projections; Payment Capture continues using synchronous APIs."

Documents should be concrete enough to verify, yet concise enough that people actually read them.

## 32. Review Triggers: When Should a Decision Be Revisited?

You do not need quarterly meetings to review every ADR, yet critical assumptions need triggers.

Example triggers:
- Traffic outgrows benchmarked capacity.
- p99 latency breaches SLO across multiple windows.
- Team ownership or domain boundaries shift.
- Security/compliance regulations change.
- A vendor deprecates an API or runtime version.
- An incident exposes an unconsidered failure mode.
- Shared database coupling blocks independent deployments.
- Stricter RPO/RTO as business criticality rises.
- Data residency shifts due to market expansion.
- Operating costs exceed acceptable budgets.
- Major growth in consumer counts or schema compatibility conflicts.

Each trigger needs:
1. Measurable condition or triggering event.
2. Owner notified on trigger.
3. Deadline to reach a decision.
4. Process to re-evaluate options.
5. Outputting a new ADR or re-confirming the current one.
6. Links to relevant PRs, incidents, or risk reviews.

**A triggered review does not mean the original decision was a mistake**—it simply prompts re-testing assumptions against fresh evidence.

## 33. Decision Logs and Meeting Minutes vs. ADRs

Meeting minutes can be sprawling: who spoke, who objected, pending follow-ups. An ADR distills **the final decision and verifiable reasoning**.

Comparison:
- Meeting minutes: 12 comments, timestamps, attendee list.
- RFC: design exploration and alternatives prior to deciding.
- ADR: chose outbox over dual-write because event-loss risk is unacceptable, with stated consequences.
- Implementation plan: exact code changes and deploy order.
- Runbook: how to inspect backlogs, retries, and rollbacks in production.
- Postmortem: what failed and systemic remediations.

Link meeting notes from the ADR if helpful, without turning the ADR into a chat transcript. When teams disagree, document **notable dissent and unresolved risks** honestly rather than pretending false consensus.

## 34. Anti-Pattern: Architecture Review Board as a Gate for Every Change

Warning signs:
- Every team waits on a weekly meeting slot even for minor refactors.
- Reviewers unfamiliar with the code or domain hold broad veto power.
- The board reviews slide decks without test or production evidence.
- Unwritten rules bounce PRs back through endless revision loops.
- Decisions get approved with nobody accountable for operating them.
- Exceptions get re-reviewed manually in meetings with zero automation.

Remedies:
1. Publish decision rights by risk tier.
2. Review local ADRs within the team; escalate only cross-context impacts.
3. Turn clear standards into CI checklists and automated tests.
4. Hold "office hours" or architecture coaching for ambiguous designs.
5. Gather feedback to fix overly rigid guardrails.
6. Set internal review SLAs with backup approvers.
7. Never force teams to re-pitch an accepted ADR unless scope or assumptions changed.
8. Evaluate exceptions on risk, never team popularity or politics.

Good governance **shortens decision time** by removing ambiguity—not by producing thicker binders of meeting minutes.

## 35. Microservice Boundary Decision: A Governance Example

Suppose Checkout Team wants to split Pricing out of Orders:
- Pricing has distinct business rules and changes rapidly.
- Orders currently shares pricing tables in the same DB transaction.
- Several consumers fetch prices directly from the Orders API.
- Splitting could impact checkout latency and data consistency.

Workflow:
1. Team drafts an RFC detailing data ownership, bounded contexts, and decision drivers.
2. Domain experts, Orders, and Checkout review pricing semantics and invariants.
3. Benchmark latency, assess threat/PII impact, and plan migration.
4. ADR records the boundary choice, ownership, contracts, and consequences.
5. File an exception only if migration temporarily violates a mandatory standard, e.g., temporary shared DB read.
6. Assign owner and expiry to any exception.
7. Execute expand–migrate–contract, run mixed-version deployments, and measure journey SLOs.
8. Once migrated, revoke direct table grants and close the exception with evidence.
9. If assumptions change later, write a superseding ADR rather than overwriting history.

Here governance safeguards **domain boundary integrity and independent deployability**, rather than merely rubber-stamping tech choices.

## 36. API and Event Compatibility: Standards + ADRs + Exceptions

An org might standardize:
- APIs are versioned and deprecated with notice windows.
- Event schemas pass policy-defined backward compatibility checks.
- Consumers tolerate unknown fields and duplicate events.
- Producers do not emit new enum values before affected consumer versions are ready.
- Public contracts carry owners, changelogs, and test evidence.

A team wanting to change `OrderStatus` from string to object inside the same API version must:
- Evaluate non-breaking options in an RFC.
- Author an ADR if the change is architectural or cross-team.
- Request an exception if breaking compatibility standards—**only if the standard permits exemptions**.
- Inventory consumers and build a rollout plan.
- Test mixed old/new versions.
- Enforce SLO/canary gates and data-compatible rollbacks.
- Obtain approval from the proper risk authority.

Never use an exception to justify breaking consumers unmitigated. If the risk is unacceptable, change the technical approach.

## 37. Governing Data Ownership and Multi-Tenant Security

A standard might mandate:
- Each bounded context owns its data.
- Direct reads/writes to another service's database are banned outside controlled migrations.
- Tenant isolation is enforced in APIs and data stores.
- Sensitive data is encrypted and audited per policy.
- Cross-border data transfers require review.
- Secrets/credentials follow rotation lifecycles.

An ADR for a new service can document:
- Why it uses a dedicated database vs. a shared physical cluster with schema isolation.
- Cross-service transaction/consistency rules.
- Data classification, retention, and backups.
- Tenant scoping and authorization model.
- Legacy data migration plan.
- Operating costs and responsibilities.

Temporary migration exceptions may occur, yet non-waivable legal mandates must be met with **compliant designs** rather than unauthorized risk acceptance.

Never paste credentials, tokens, customer records, or secret material into ADRs or exceptions. Audit records must still respect data minimization and access controls.

## 38. Observability and SLO Standards

Suppose Platform requires critical services to implement:
- Trace propagation across HTTP and messaging.
- Structured logs with correlation IDs and no secrets.
- Operation-level golden signals: traffic, errors, latency, saturation.
- Service catalog owner and entry.
- SLOs/alerts grounded in user-facing SLIs.
- Runbooks and escalation paths.

An ADR can document choosing OpenTelemetry + a specific vendor backend and storage/cost tradeoffs. Teams do not need a fresh ADR every time they add a minor span.

A service unable to propagate traces through a legacy partner SDK can receive an exception—if allowed by standard—backed by:
- Manual correlation mapping.
- Protected error metrics and request IDs.
- Alternative log correlation evidence.
- Owner and milestone to upgrade the SDK.
- Expiration date and verification.

When the platform bakes instrumentation into templates and SDKs, exception counts drop naturally. Governance succeeds by building **enabling capabilities**, not just blocking builds.

## 39. Scaling Exception Governance Across Hundreds of Services

If every team scatters waivers in unindexed local files:
- Exceptions expire unnoticed.
- Risk owners cannot see aggregate exposure.
- CI cannot verify exact controls or scopes.
- When a standard bumps version, nobody knows which waivers need re-review.
- Service ownership transfers leave waivers pointing at former owners.

Build an exception registry tracking:
- ID, owner, service ID, standard/control version.
- Status and timezone-aware timestamps.
- Risk level, residual risk, and data classification.
- Verified compensating controls.
- Protected approval evidence.
- Remediation issue, milestones, and last review date.
- Service/region/environment scope.
- Links to active ADRs and related PRs.
- APIs/queries serving dashboards and CI as an authoritative source.

Key dashboards:
- Active exceptions by risk level, standard, and owner.
- Expired waivers and waivers expiring within 7/30 days.
- Repeated exceptions sharing the same root cause.
- Lead time from request to approval/rejection.
- % of overdue remediation milestones.
- Actual policy bypasses occurring in deployments.
- Shifts in residual risk or data classification.

**Never suppress exception logging to make compliance metrics look prettier.** Governance needs visibility into risk in order to reduce it—not erase traces of it.

## 40. Debt, Risk, and Deadlines: Distinguishing What Needs Immediate Action

An ADR may consciously accept technical debt: keeping a current library temporarily, deferring service extraction, or choosing a simpler datastore despite future scaling limits. This is **not necessarily an exception** if all active policies remain satisfied.

Categorize cleanly:
- **Intentional technical debt:** conscious tradeoff of speed vs. maintenance; attach review triggers or backlog plans.
- **Architecture risk:** potential harm to correctness, reliability, or security.
- **Compliance gap:** violation of an active standard or legal mandate.
- **Operational toil:** manual work wasting effort or inviting human error.
- **Capability gap:** missing tooling or skills needed to meet standards.

Route each appropriately:
- ADR + backlog item for accepted debt.
- Risk register for portfolio-tracked risks.
- Exception for waivable standard violations.
- Incident action item for observed failure modes.
- Platform roadmap for shared tooling gaps.

If a service lacks an owner or an exception lacks remediation capacity, that is an organizational problem to fix—never push back expiration dates and pretend the issue is resolved.

## 41. Metrics to Measure Governance Effectiveness

Measure **ability to make safe decisions quickly**, not raw document counts.

| Metric | Question |
| --- | --- |
| Decision lead time | How long from proposal to a clear decision? |
| ADR discoverability | Can newcomers locate active decisions? |
| Decision reversals from lost context | How often is work redone because prior tradeoffs were forgotten? |
| Contract-related incidents | Are interface/boundary decisions cutting integration failures? |
| Exception age and time-to-remediation | Are deviations actually fixed or endlessly renewed? |
| Expired exceptions count | Are unapproved risks still running? |
| Repeated exception patterns | Is a standard or platform creating a systemic bottleneck? |
| Policy false-positive rate | Are gates mis-blocking valid changes and eroding trust? |
| Emergency override count | Are break-glass actions controlled or becoming routine shortcuts? |
| Service ownership coverage | Does every service and control have a clear owner? |
| Deployment lead time | Do guardrails speed safe delivery or add pointless waits? |
| Change failure/incident recurrence | Is governance reducing real operational risk? |

Many ADRs do not guarantee sound architecture. Few exceptions do not prove compliance if detection is missing. Read governance metrics alongside operational performance and concrete evidence.

Never punish teams for requesting exceptions; high counts may reflect honest teams surfacing risks that were previously hidden.

## 42. Quarterly or Periodic Governance Reviews

Keep reviews focused on decisions and risks needing action:

1. ADRs whose review triggers fired.
2. Standards with upcoming versions or effective dates.
3. Exceptions expiring next period or carrying high residual risk.
4. Clusters of repeat exceptions caused by a platform gap.
5. Incidents exposing flawed architectural assumptions.
6. Ownership changes, deleted/merged/split services.
7. Automated controls generating false positives or overly broad bypasses.
8. Delayed remediations requiring escalation or redesign.

Clear outputs:
- New or superseding ADRs.
- Standard change proposals or version updates.
- Exceptions closed, re-approved with evidence, or escalated.
- Platform engineering tasks making compliance easier across teams.
- Owners and milestones for unresolvable short-term risks.
- Updates to dashboards, registries, and CI checks.

Do not hold giant meetings for every ADR. Handle routine reviews asynchronously with clear owners; reserve live meetings for high-risk escalations or cross-org tradeoffs.

## 43. Rolling Out Governance from Scratch

### Phase A — Minimum Viable Governance

- Define a minimal ADR template and ID convention.
- Pick a version-controlled, searchable store.
- Establish the principle/standard/guideline/control taxonomy.
- Define decision authorities for local, cross-team, and high-risk choices.
- Document 5–10 major existing architectural decisions instead of trying to document every line of code.
- Create an exception template with expiry, owner, and approval.
- Publish links inside the service catalog.

### Phase B — Integrate Into Developer Workflows

- Add a PR template question: "Does this change service boundaries or policies?"
- If yes, require links to the relevant ADR, RFC, or exception.
- Set `CODEOWNERS` for docs and standards.
- Add metadata linting and link validation.
- Automate objective controls (secrets, image provenance, health/SLO metadata).
- Document clearly when an ADR is *not* needed to curb bureaucracy.

### Phase C — Risk-Based Exception Management

- Launch the exception registry and risk-tiered approval workflow.
- Enable expiration reminders and alerts.
- Link CI policy failures directly to exception IDs.
- Verify scope, approval, and compensating controls at appropriate gates.
- Track remediation milestones and closure evidence.
- Establish an audited emergency exception workflow.

### Phase D — Learn from Data

- Measure review lead time, false positives, and expired exceptions.
- Inspect standards causing excessive waivers due to friction.
- Turn recurring manual controls into self-service platform capabilities.
- Re-examine ADR assumptions invalidated by incidents.
- Improve documentation discoverability and onboarding training.

Avoid building heavy bureaucracy upfront; **start with critical decisions and real risks**, expanding controls only where justified.

## 44. Example Workflow for a Multi-Service Architectural Change

Scenario: a team wants to change how user identity propagates across Gateway → Orders → Payments. Currently intermediaries forward raw user bearer tokens, creating confused-deputy and over-scoped privilege risks.

Workflow:
1. Threat model evaluates identity propagation and trust boundaries.
2. RFC proposes token exchange, audience-bound tokens, or an appropriate workload/user context pattern.
3. Security, Gateway, Orders, and Payments review and weigh in.
4. ADR records the chosen mechanism, trust model, token claims, and backward compatibility.
5. Services implement audience/scope checks and resource-owner authorization.
6. Contract tests and security integration tests verify enforcement.
7. If a legacy Payments adapter lags, issue a scoped exception with compensating controls and expiry (if policy permits).
8. Roll out in layers, ensuring legacy tokens cannot become an indefinite bypass.
9. Monitor access-denied anomalies and user journey SLOs.
10. Retire old paths, revoke legacy credentials, and close the exception with proof.

The ADR captures **why that identity pattern was chosen**; the exception captures **the bounded temporary gap**; the runbook captures **failure handling and rollback**. All three reinforce one another.

## 45. Capstone Scenario: Choosing ADRs for a Platform Golden Path

A platform team builds a Java/Spring Boot service golden path including:
- Docker image build and signing.
- OpenTelemetry tracing and logging.
- SLO/health endpoints.
- Workload identity and secret injection.
- Canary/rollback pipelines.
- API contracts, dependency scans, and schema migration checks.

They need:
- ADRs for long-lived platform tech choices (e.g., identity/telemetry mechanisms).
- Standards for security, contracts, and release controls.
- Versioned reference templates with migration notes.
- An exception workflow for legacy services unable to adopt immediately.
- A service catalog tracking adoption and ownership.
- Runbooks for platform failures and incidents.
- Upgrade mechanisms that avoid forcing lockstep fleet deployments.

If Platform forces every team onto the template without migration support, the exception registry will overflow. Treat exception trends as **internal product feedback**, not merely compliance failures by app teams.

## 46. Checklist Before Accepting an ADR

- [ ] Is the decision consequential enough to record?
- [ ] Are context and service/domain/environment scope clear?
- [ ] Are constraints, facts, assumptions, and decision drivers explicit?
- [ ] Were viable alternatives genuinely considered?
- [ ] Is the rationale for picking this option and rejecting others clear?
- [ ] Are positive and negative consequences stated honestly?
- [ ] Were data ownership, security, reliability, cost, and operations considered where relevant?
- [ ] Does it name an owner and appropriate decision authority?
- [ ] Were affected teams/consumers consulted on contract changes?
- [ ] Are evidence and CI/production validation paths defined?
- [ ] Are migration, deprecation, and rollback implications covered if needed?
- [ ] Are review triggers and related document links included?
- [ ] Are status, date, ID, and supersedes/superseded-by valid?
- [ ] Is there an implementation/operational owner beyond just the document author?

## 47. Checklist Before Approving an Exception

- [ ] Control/standard ID and version are exact and currently active.
- [ ] Service/endpoint/env/region/time scope is minimized.
- [ ] Business justification explains why immediate compliance isn't possible.
- [ ] Risk scenarios and data classification are assessed.
- [ ] Confirmed the rule is not non-waivable per policy.
- [ ] Residual risk and compensating controls have verification evidence.
- [ ] Risk approver holds independent authority per policy.
- [ ] Start, review, and expiration dates plus status are clear.
- [ ] Remediation plan lists owner, milestones, and tracking issue.
- [ ] Monitoring, escalation, and early-revocation triggers exist.
- [ ] Pipelines enforce exact exception scope without opening broad bypasses.
- [ ] Pre-expiry alerts are configured.
- [ ] Closure requires verified remediation, not just "merged PR".
- [ ] Audit trail tracks approvals, renewals, and risk shifts.
- [ ] Record reveals no secrets or sensitive customer data.

## 48. Common Mistakes

**"Writing an ADR after deployment purely to justify a choice."** Retrospective records are fine when needed, provided they are clearly labeled as retrospective rather than pretending prior review occurred.

**"Accepted means permanent."** Decisions need review triggers and supersession so systems adapt as assumptions change.

**"Long ADRs prove architectural rigor."** Value lies in context, tradeoffs, consequences, and ownership—not page counts.

**"Every PR needs an ADR."** Creates overload and devalues records. Filter by impact and risk.

**"An ADR can replace risk approval."** False when violating a mandatory standard requiring risk-owner sign-off.

**"Exceptions don't need expiry because we don't know when we'll fix it."** Unbounded waivers become permanent bypasses; escalate unresolved risks and limit operational scope instead.

**"Having an exception eliminates the need for compensating controls."** Exceptions exist precisely because risk persists; safeguards must stay active.

**"Teams self-approve their own exceptions."** Violates separation of duties, especially for security and compliance.

**"CI just checks if an exception ID exists in YAML."** Must verify authority, scope, expiry, control, environment, and evidence.

**"Renewing by editing the old expiration date."** Erases assessment history; renewals require transparent records and fresh reviews.

**"Lots of exceptions mean weak teams."** Standards may be impractical, tooling missing, or migrations unsupported; diagnose root causes.

**"Board approval guarantees production safety."** Approvals never replace tests, canaries, monitoring, rollbacks, or incident readiness.

**"Zero incidents mean controls work."** Could indicate telemetry or detection blind spots; test controls proactively.

**"Closing an exception when the PR merges."** Verify behavior, permissions, and configs in the live target environment, not just a branch.

**"Deleting obsolete ADRs."** Destroys historical logic vital for incidents and audits; mark them superseded instead.

**"More centralized governance brings more consistency."** Central bottlenecks never substitute for clear standards and automated guardrails.

## 49. Practice Exercises

### Exercise 1 — Distinguishing ADRs and Exceptions

One team decides to use gRPC instead of HTTP between two services; no mandatory protocol standard exists. Another team must drop mTLS to a partner for 45 days due to technical limits. Identify which needs an ADR, which needs an exception, and why.

### Exercise 2 — Writing a Messaging Pattern ADR

Orders must emit `OrderCreated` after DB commits. Compare dual-write, outbox, and distributed transactions; write a full ADR covering context, drivers, decision, consequences, owner, and validation.

### Exercise 3 — Risk-Based Approval

A service handling sensitive data asks to use a temporary shared credential in production. Identify threat scenarios, scope, residual risk, compensating controls, and the required approval authority. Discuss when an exception should be refused outright.

### Exercise 4 — Expiry and Renewal

An exception for legacy TLS expires in 12 days, yet the vendor hasn't upgraded. Design the workflow: gathering fresh evidence, risk reassessment, review authority, monitoring, extension, and sunsetting the feature if risk becomes unacceptable.

### Exercise 5 — Policy-as-Code

Write pseudocode checking a deployment missing workload identity that declares `EXC-0031`. Verify status, standard version, scope, dates, approval, and compensating controls; explain why declaring `approved=true` inside the repo is unsafe.

### Exercise 6 — ADR Supersession

An older ADR picked PostgreSQL for search projections; traffic and full-text ranking now favor OpenSearch. Write the new ADR, link supersession, highlight shifted assumptions, and outline the rebuild/cutover path.

### Exercise 7 — Governance Bottleneck

An architecture board reviews every PR, adding five days of wait time per decision. Propose tiered decision rights and automated standards to cut lead time while protecting cross-service security and data boundaries.

### Exercise 8 — Exception-Related Incident

A legacy adapter lacked tracing under an approved exception, blinding responders during an outage. Design a plan: compensating logs/correlation, owner, expiry, and platform enablement; distinguish resolving the incident from closing the exception.

### Exercise 9 — Database Migration

Two services read the same shared table, violating data ownership standards. Create a scoped exception, migration ADR, API/CDC contract, milestones, cutover plan, revocation verification, and closure criteria.

### Exercise 10 — Measuring Governance

A registry holds 120 exceptions: 30 expired, 50 tied to a CI template that doesn't support legacy apps. Design dashboards, root-cause grouping, platform fixes, and risk-based remediation without simply demanding "close more exceptions".

### Exercise 11 — Audit Trail

Describe the data needed so an auditor can trace from policy control → exception approval → pipeline decision → deployment → remediation evidence. Which details should remain restricted rather than placed in public Git repos?

### Exercise 12 — Team APIs and Decision Authority

A stream-aligned team wants to add API caching while a platform team objects due to cost. Determine the decision tier, evidence to measure, and how to resolve the tradeoff without escalating every internal tuning change to a board.

## 50. Takeaways

- **ADRs capture context and rationale for consequential architectural choices**, not code descriptions or task lists.
- **Decisions can be replaced when assumptions shift**; use supersession rather than erasing history.
- **RFCs propose, ADRs decide, standards mandate, exceptions govern bounded deviations, and runbooks guide operations.**
- **Deviating from a recommendation is not automatically an exception**; distinguish mandatory rules from guidelines.
- **Exceptions need narrow scope, owners, risk analysis, compensating controls, approvers, and expiration dates**—never indefinite silent bypasses.
- **Risk-based delegation** preserves team autonomy on local choices while keeping high-impact changes rigorously reviewed.
- **Policy-as-code boosts speed and consistency**, provided exception checks verify authoritative approvals, controls, scope, and expiry.
- **Governance earns its keep by enabling discovery, traceability, risk protection, and shorter waits**—not thicker forms.
- **ADRs, exceptions, and the service catalog connect to PRs, deployments, SLOs, and incidents** for verifiable outcomes.
- **Recurring exceptions signal gaps in the platform or standards**, not necessarily team negligence.
- **Learn from incidents and test assumptions**, updating ADRs, standards, or remediations instead of hiding past tradeoffs.

A microservices architecture built to last requires both **autonomy within clear boundaries** and **accountability, explainability, and verification for system-wide choices**. ADRs preserve institutional memory; exception governance keeps deviations controlled so flexibility never decays into unowned risk.

### References and Further Reading

- Michael Nygard — Documenting Architecture Decisions: https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions
- ADR GitHub Organization: https://adr.github.io/
- Martin Fowler — Architecture Decision Record: https://martinfowler.com/articles/architecture-decision-records.html
- Team Topologies — Key Concepts: https://teamtopologies.com/key-concepts
- Open Policy Agent (OPA): https://www.openpolicyagent.org/docs/
- Kyverno Policies: https://kyverno.io/docs/
- Kubernetes — Admission Controllers: https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/
- Google SRE Workbook — Implementing SLOs: https://sre.google/workbook/implementing-slos/
- NIST Risk Management Framework: https://csrc.nist.gov/projects/risk-management/about-rmf
- OWASP — Threat Modeling: https://owasp.org/www-community/Threat_Modeling
- CNCF — Cloud Native Security Whitepaper: https://github.com/cncf/tag-security

All IDs, dates, policy names, hostnames, risk levels, and approval records in this lesson are illustrative examples. Real adoption must align with organizational authority, active standards, sensitive data obligations, regulations, and operating environments. This lesson does not replace formal sign-off from security, compliance, or risk authorities where mandatory.
