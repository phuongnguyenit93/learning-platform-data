# Ownership When One Team Manages Multiple Services

> **Context:** Software Design Architecture → System Architecture → Microservices → Team Organization. This guide explains how to design and operate **service ownership** when **one engineering team is accountable for multiple microservices**. Topics span organizational models, technical and business responsibilities, decision authority, internal task allocation, on-call, SLOs, service catalogs, data, security, cost, service lifecycles, reducing cognitive load, and safe ownership handovers.

## 1. The Problem: Multiple Services, One Accountable Team

Microservices are divided by business capability and deployment boundary, yet team structure does not have to map one-to-one with service count. For example, a six-engineer Checkout team might manage:

- `cart-service`: shopping cart management.
- `order-service`: order creation and tracking.
- `pricing-service`: pricing and promotions calculation.
- `checkout-orchestrator`: checkout workflow coordination.
- `order-events-worker`: event emission, consumption, and reconciliation.
- `checkout-admin-api`: operational tooling and exception handling.

Meanwhile, other teams own Inventory Service, Payment Service, the Gateway, the Kafka platform, and shared Kubernetes infrastructure. Checkout still needs to understand dependencies and user journeys even without owning every service in the chain.

Without a clear ownership model, typical problems emerge:

1. Services have code yet nobody gets paged when production breaks.
2. Each service has a nominal tech lead, yet nobody owns **end-to-end outcomes**.
3. One person becomes the “permanent owner” of a service they created, even after switching teams or leaving.
4. The team prioritizes new features while dependency updates, tests, alerts, and backups on older services rot.
5. Many small services multiply pipelines, dashboards, secrets, databases, and rotations beyond the team's operational capacity.
6. Code ownership, runtime ownership, and data ownership diverge.
7. When cross-service checkout fails, teams argue over blame instead of coordinating to mitigate user impact.
8. Schema/API/event changes lack a team accountable for compatibility with active consumers.
9. Shared infrastructure or libraries are treated as “the platform's problem,” so product teams neglect app-side handling.
10. During team splits or merges, transferring a repository omits runbooks, on-call, credentials, and SLOs.

**Goal:** Every service must have **a single designated accountable team**, while that team uses sustainable practices to own multiple services without over-relying on any single individual.

## 2. “Ownership” Is More Than Permission to Edit Code

In a microservices system, ownership combines **accountability, decision authority, and execution capability**.

| Ownership facet | Scope | Example |
| --- | --- | --- |
| Product/business ownership | Which business capability the service supports, value, and priorities | Checkout Product Owner prioritizes order confirmation |
| Technical ownership | API design, code, tests, dependencies, deployment | Checkout Team owns Order Service |
| Runtime/operational ownership | SLOs, monitoring, alerts, on-call, incidents, rollback | Checkout on-call gets paged on Order 5xx |
| Data stewardship | Schemas, retention, quality, migrations, data permissions | Order Team owns Order DB and order data |
| Security responsibility | Authentication/authorization, secrets, threat models, patching | Checkout Team implements auth; Security sets policies |
| Cost/capacity responsibility | Quotas, cloud spend, traffic growth, resource efficiency | Checkout Team analyzes DB and replica costs |
| Dependency contract ownership | API/event versions, compatibility, consumer communication | Order Team publishes `OrderCreated` contract |
| Lifecycle responsibility | Creating, evolving, upgrading, retiring services | Checkout Team safely decommissions legacy service |
| Incident/journey accountability | Who coordinates when users cannot complete a task | Checkout journey owner coordinates; Payment owner handles payment |

**Ownership does not mean one team works entirely alone.** Platform Team may run clusters, DB platforms, and messaging infrastructure. Security Team may define IAM. Yet Checkout Team must ensure the application uses these platforms properly, controls user impact, and coordinates when dependencies fail.

A concise definition: **a service-owning team has the authority and obligation to take a service from idea to production, maintain agreed quality, and safely hand it over or retire it.**

## 3. Principle: One Primary Accountable Owner per Service

A service may receive contributions from multiple teams, yet needs **one primary accountable team**.

~~~text
Service: order-service
  Primary accountable team: Checkout Team
  Secondary support: Platform, Database, Security
  Product capability owner: Checkout Product
  On-call: checkout-primary -> checkout-secondary
  Lifecycle: production
~~~

This does not forbid two teams from reviewing code or deploying; it prevents “two co-owning teams” where neither actually answers the page.

**Authority conventions:**

- The primary owner holds priority rights on the backlog, schedules technical roadmap changes, coordinates production incidents, and owns service quality.
- Changes touching shared infrastructure still obey platform/security policies.
- Contributors from other teams participate through interfaces and code reviews without automatically owning SLOs.
- If ownership genuinely must split for legal or domain reasons, split service/data boundaries or establish explicit decision authority; never leave “shared ownership” as a vague label.

**Do not confuse individuals with teams.** You can designate an individual **service steward/DRI** to watch health for a term, while the team stays the continuous owner. When a steward goes on leave or changes roles, accountability does not vanish.

## 4. When Does One Team Managing Multiple Services Make Sense?

The one-team–many-services model works when:

- Services belong to **one bounded context** or related business capability—e.g., cart, order, and checkout orchestration.
- The team has skills to understand, deploy, monitor, and troubleshoot those services.
- Total operational load, dependencies, and change volume fit within team capacity.
- On-call and backups work without needing one specific person per service.
- Build/test/deploy paths are automated enough to avoid manual toil per release.
- Service roadmaps and priorities align without constant conflict.
- Data permissions and security are consistent enough for safe operation.
- Separate deployables deliver real value: distinct scaling, isolation, release cadence, or runtime traits.

The model grows risky when a team accumulates unrelated services: e.g., owning Checkout, Search, Internal Billing, Fraud, Notifications, and Data Ingestion merely because they built them once. Cognitive load rises without domain synergy.

**There is no fixed golden ratio like “a team may own at most five microservices.”** One service integrating many payment providers under heavy compliance can be harder to run than ten small workers. Measure real complexity and operational load.

## 5. Separating Three Questions: Who Owns the Service, Platform, and Journey?

~~~text
Customer Checkout Journey
       |
       +-- API Gateway ------------- Platform Team
       |
       +-- Cart Service ------------ Checkout Team
       +-- Order Service ----------- Checkout Team
       +-- Checkout Orchestrator --- Checkout Team
       |
       +-- Inventory Service ------- Inventory Team
       +-- Payment Service --------- Payment Team
       |
       +-- Kafka Cluster ----------- Platform/Messaging Team
       +-- Order DB Infrastructure - Data Platform
       +-- Order Data Schema ------- Checkout Team
~~~

Three concepts to separate:

1. **Service ownership:** the team accountable for code, APIs, deployment, operations, and service data.
2. **Platform ownership:** teams building and operating shared capabilities such as clusters, ingress, brokers, database platforms, and observability.
3. **User journey ownership:** the team or role tracking end-to-end completion of a user journey and coordinating across participating services.

When the Payment API fails, Payment Team still owns fixing Payment Service. Yet the Checkout journey owner must track checkout impact, communicate with Product, choose degraded behavior, and watch the journey SLO. Never punt a user-journey outage onto a dependency team and stop following up.

## 6. Bounded Contexts and Business Boundaries Matter More Than Repositories

One team managing multiple services should have **business cohesion**. Grounded in Domain-Driven Design:

- **Bounded context:** where business terms and rules hold consistent meaning.
- **Aggregate:** transactional consistency and invariant boundary.
- **Service boundary:** where deployment, scaling, release, and fault isolation may differ.
- **Team boundary:** where a team can deliver changes within a scope without consulting many other teams.

Not every aggregate needs its own microservice. A bounded context can run as a **modular monolith** or multiple services depending on trade-offs. If a team must release three services simultaneously for every change and edit all three schemas together, service boundaries may be over-split.

Signs of healthy boundaries:

| Signal | Interpretation |
| --- | --- |
| Each service has clear contracts and owned data | Good for autonomy |
| Most business changes stay inside one team | Good for coordination |
| Services have distinct release cadences for valid reasons | Justifies separate deploys |
| Five services change for one minor field | Likely over-split or flawed contracts |
| Other teams must know a service's internal DB tables | Data boundaries broken |
| Every incident invites many teams just to trace the call graph | Dependencies/ownership unclear |
| A service is just a 1:1 proxy with no distinct rules | Question the service's value |

**Service design and team organization shape each other.** When team structures shift, review interfaces and deployment boundaries; never split data or services solely to make an org chart look symmetrical.

## 7. Relationship with Team Topologies and Cognitive Load

A product team often operates as a **stream-aligned team**: focused on the checkout value stream and owning the services needed to ship changes. A **platform team** provides self-service capabilities, an **enabling team** temporarily boosts skills, and a **complicated-subsystem team** may own specialized domains.

What matters is not the labels, but lowering **cognitive load**:

- Can responders understand primary flows and what happens when dependencies fail?
- How long does a newcomer take to deploy a service safely?
- How many distinct runtimes, databases, brokers, and frameworks exist?
- How many alerts demand custom remediation steps?
- How many owners must coordinate per change?
- Which services does only one individual understand?
- Does the team have time for maintenance, security, and reliability, or does feature work crowd them out?
- How often must the team file platform tickets instead of using self-service?

If a team owns 12 services sharing one runtime, deploy template, logging setup, and contract conventions, load can be lower than owning three services across three complex ecosystems. Measure **ability to change and recover**, not just service count.

## 8. Ownership Spans the Entire Service Lifecycle

| Phase | Owning team responsibilities | Required evidence |
| --- | --- | --- |
| Proposal | Justify service split, domain, SLOs, cost | ADR and service charter |
| Design | API/event contracts, data boundaries, failure modes | Design review, threat model |
| Development | Code, tests, migrations, CI, compatibility | Test reports, contract verification |
| Launch | Deploy, dashboards, runbooks, on-call, rollbacks | Production readiness review |
| Operations | SLOs, alerts, incidents, capacity, cost, patching | Dashboards, incident logs |
| Evolution | Deprecation, API versioning, DB schema migrations | Migration/compatibility plan |
| Handover | Transfer code, data, credentials, knowledge | Ownership transfer checklist |
| Retirement | Drain traffic, archive/handle data, delete resources | Decommission record |

**Never launch a service to production without an owner, on-call, minimum SLOs, and proper rollback/runbooks.** “We'll add it later” quickly becomes chronic operational debt.

Prototype services receiving no production traffic may follow lighter rules; record their lifecycle explicitly so experiments do not page like tier-0 customer services.

## 9. Service Catalog as the Source of Truth for Ownership

Use a service catalog (e.g., a controlled metadata store) to find owners within seconds instead of asking in chat “who owns this service?”

Illustrative YAML example:

~~~yaml
service:
  name: order-service
  system: checkout
  domain: commerce
  lifecycle: production
  tier: critical
  primary_owner_team: checkout-team
  product_owner_group: checkout-product
  technical_steward_role: order-steward
  oncall:
    primary_rotation: "<checkout-oncall-link>"
    secondary_rotation: "<checkout-secondary-link>"
  repository: "<git-repository-link>"
  deployment: "<deployment-dashboard-link>"
  runbook: "<order-runbook-link>"
  slo: "<checkout-slo-dashboard-link>"
  api_contract: "<openapi-contract-link>"
  event_contracts:
    - "<order-created-schema-link>"
    - "<order-paid-schema-link>"
  dependencies:
    - inventory-service
    - payment-service
    - order-database
    - messaging-platform
  data_classification: restricted-business
  environment: production
  last_ownership_review: "YYYY-MM-DD"
~~~

This is an illustrative schema, not a mandatory format for any specific tool. `<...>` values are placeholders only; never copy them verbatim into a production catalog.

Essential attributes:

1. Unique name, domain/system, and lifecycle.
2. Primary owner team and how to reach whoever is currently on call.
3. Product/journey owner if distinct from the service owner.
4. Repositories, pipelines, and associated artifacts/deployments.
5. API/event contracts and dependency graph.
6. SLIs/SLOs, runbooks, dashboards, and pager routing.
7. Data stores, sensitivity tier, and backup/DR objectives.
8. Criticality tier, expected load, and incident policies.
9. Cost/resource allocation if chargeback is used.
10. Ownership review date and approver.

Automate catalog updates from repos/CI/IaC wherever feasible. Never hardcode a single person as permanent owner; you may list a steward alongside a **rotation source of truth** for on-call.

## 10. CODEOWNERS Is Not a Complete Ownership Contract

A `CODEOWNERS` file can require Checkout review on code:

~~~text
/services/cart-service/           @org/checkout-team
/services/order-service/          @org/checkout-team
/services/pricing-service/        @org/checkout-team
/services/checkout-orchestrator/  @org/checkout-team
~~~

Yet `CODEOWNERS` does not guarantee:

- The team has production deploy/rollback permissions.
- SLOs and alerts route properly.
- API/event contracts are published and versioned.
- Databases, topics, and cloud resources have owners.
- On-call responders know the service and its failure modes.
- Outsiders cannot alter behavior via config/IaC in other repositories.
- A transferred service was updated everywhere.

**Use `CODEOWNERS` to guard code reviews** and combine service catalog + IAM + CI/CD + on-call routing to enforce real ownership. Audit these sources for consistency instead of letting each system list a different team name.

## 11. Internal Role Allocation When One Team Owns Multiple Services

A team can define internal roles:

- **Team accountable owner:** oversees overall portfolio quality and priorities, typically the engineering manager or technical lead.
- **Service steward:** person or pair tracking a service's health, tech-debt roadmap, migrations, and documentation for a term.
- **Feature lead:** person driving a change spanning multiple services.
- **Incident commander:** coordinator for a specific incident, not necessarily the steward.
- **Primary/secondary on-call:** responders receiving pages with shift triage authority.
- **Data/security delegate:** liaison with specialist teams on data/security topics.

Example assignment table:

| Service | Accountable team | Current steward | Backup steward | On-call |
| --- | --- | --- | --- | --- |
| cart-service | Checkout | Engineer A | Engineer B | Checkout rotation |
| order-service | Checkout | Engineer B | Engineer C | Checkout rotation |
| pricing-service | Checkout | Engineer C | Engineer D | Checkout rotation |
| order-events-worker | Checkout | Engineer D | Engineer A | Checkout rotation |

Names A/B/C/D are illustrative. A steward does not “privately own” code or become the sole editor. Every service needs docs, tests, and reviewers sufficient for **the team** to hold long-term accountability.

Stewards can rotate quarterly or per technical cycle. When rotating stewards, hand over metrics, incidents, dependencies, and backlog—do not merely swap names in a table.

## 12. Decision Rights Matrix: Who Can Do What?

For a team managing multiple services, distinguish:

| Decision | Primary owner | Teams to involve | Controls |
| --- | --- | --- | --- |
| Change Order business rule | Checkout | Product, QA | Tests / ADR for major behavior changes |
| Change Order public API | Checkout | Consumer teams | Contract compatibility/versioning |
| Change `OrderPaid` event schema | Checkout | Consumers, Messaging | Schema compatibility gate |
| Run Order DB migration | Checkout | Data Platform/DBA if high-risk | Backward-compatible rollout/backup |
| Change cluster/network policy | Platform | Checkout/Security | Change policy, blast-radius review |
| Update authorization scopes | Checkout + Security policy | Identity/Consumers | Security review, audit |
| Change shared Kafka cluster | Messaging Platform | Topic/consumer owners | Platform SLO and migration plan |
| Roll back Order Service | Checkout on-call | Platform if needed | Runbook, compatibility check |
| Handle payment reconciliation | Payment owner | Checkout/Finance | Financial controls, audit |
| Change Checkout tier/SLO | Business/journey owner | Checkout/SRE | Product impact / SLO approval |
| Retire legacy Cart API | Checkout | Active consumers | Deprecation window and verification |

**Decision authority must match responsibility.** A team paged for Order failures without log access or rollback rights holds nominal ownership only. Conversely, letting every team alter database schemas without review/audit can break service isolation.

Sensitive operations require least privilege, two-person approval, or policy-compliant emergency workflows; ownership never licenses bypassing safety controls.

## 13. RACI for a Cross-Service Change

Suppose Checkout wants to add a new discount type requiring updates across Order, Pricing, and Cart, and potentially touching Payment:

- **R (Responsible):** directly executes the work.
- **A (Accountable):** owns final outcome and sign-off.
- **C (Consulted):** provides input.
- **I (Informed):** kept updated.

| Task | Checkout | Payment | Platform | Product |
| --- | --- | --- | --- | --- |
| Design discount logic | R | C | I | A |
| Update Pricing API/contract | A/R | C | I | C |
| Update Cart/Order clients | A/R | C | I | C |
| Update Payment fee rules | C | A/R | I | C |
| Verify performance/SLO | A/R | C | C | I |
| Feature-flag / canary rollout | A/R | C | C | I |
| Protect shared cluster/quotas | C | C | A/R | I |

RACI is illustrative only; every organization must map real authority, especially for payment or critical data changes. Avoid having multiple As on a decision with no tie-breaker.

RACI helps cross-team planning, whereas urgent incidents require knowing **who is currently on call and which actions they can execute immediately**, not just boxes on paper.

## 14. On-Call: How Can One Rotation Cover Multiple Services?

A common pattern is a **team-level rotation**, where the primary handles alerts across all services owned by the team.

~~~text
Service alerts
  cart-service ---------+
  order-service --------+
  pricing-service ------+--> Checkout primary on-call
  order-events-worker --+          |
  admin-api ------------+          +--> Secondary
                                    |
                                    +--> Service steward / domain SME
                                    |
                                    +--> Platform/DB/Messaging/Payment
~~~

Pros: one intake point for alerts, aligned with the checkout journey; responders never guess service ownership. Cons: if the portfolio grows too broad or spans diverse stacks, one responder struggles to handle every alert.

Rotation design needs:

1. Real primary and secondary coverage across time zones and holidays.
2. Runbooks and dashboards in place for all critical services.
3. Responders trained in at least triage, mitigation, and escalation for every service.
4. Clear permissions/approvals for high-risk production actions.
5. Pager routing driven by service catalog and impact, not code authorship.
6. Alert deduplication per incident so one root cause does not fire 30 pages.
7. Shift handoffs covering recent deploys, backlogs, degraded dependencies, and open incidents.
8. Measured on-call load with triggers to adjust portfolio or staffing.
9. Never force untrained responders to perform DB failovers or consumer-offset resets.
10. Rehearse/verify before adding any new service to the rotation.

**Do not create a separate on-call schedule per service if the same six people staff all of them** unless clearly warranted. Five overlapping rotations cause opaque paging across every service.

## 15. Team Responsibilities Once Services Reach Production

A team owning multiple services typically carries responsibilities across dimensions:

**Reliability:** SLIs/SLOs, error budgets, incident response, capacity, autoscaling, retries/circuit breakers, graceful degradation.

**Maintainability:** tests, CI, code reviews, dependency upgrades, Java/JDK framework updates, schema evolution, technical debt.

**Operability:** dashboards, structured logging, tracing, alert routing, runbooks, backup verification, DR drills, on-call.

**Security:** threat models, authN/authZ, secrets, vulnerability remediation, audits, PII classification, least privilege.

**Product correctness:** business invariants, validation, payment/idempotency, eventual consistency, user experience, and support escalations.

**Data integrity:** migrations, schema ownership, retention, export/delete, outbox, CDC, reconciliation.

**Cost and performance:** cache effectiveness, p95/p99 latency, resource consumption, cloud spend, and dependency budgets.

**Lifecycle:** deprecation, ownership transfer, decommissioning, and compliant data archiving.

These responsibilities must count as **real work** on the roadmap. You cannot expect a team to shoulder full ownership while scheduling 100% of sprint capacity for new features.

## 16. SLOs and Tiering a Multi-Service Portfolio

Not every service needs identical SLOs or 24/7 paging.

| Illustrative tier | Service class | Typical operational target | Process |
| --- | --- | --- | --- |
| Tier 0 – mission critical | Payment/Order write path, core identity | Strict SLO, immediate impact alerts, tight DR/backups | Continuous on-call if business requires |
| Tier 1 – important | Core Cart/Pricing/Search | Concrete SLO, clear incident escalation | Impact-based on-call |
| Tier 2 – supporting | Recommendations, analytics enrichment | Graceful degradation or slower recovery allowed | Alerts/tickets by risk |
| Tier 3 – internal/experimental | Admin tools, pre-customer prototypes | Lifecycle and business-hours support | No off-hours paging unless needed |

Tier and SLO targets follow Business Impact Analysis, not the service's tech stack. A small headless worker can be Tier 0 if it drives ledgers, reconciliation, or legal obligations.

When a team owns many services, tiers focus attention: do not let an experimental email bot compete equally with a payment failure. Yet **a lower tier never means a service lacks an owner, data retention, or security**.

## 17. Per-Service SLOs Differ from User Journey SLOs

A Checkout flow may call Cart, Pricing, Inventory, Payment, and Order.

~~~text
User Journey: Checkout succeeded
        |
        +-- Cart API success
        +-- Pricing result valid
        +-- Inventory reservation succeeds
        +-- Payment state confirmed/pending safely
        +-- Order durable commit
        +-- UI communicates final state
~~~

A service returning HTTP 200 does not guarantee the journey succeeded. Maintain:

- Service-level SLIs: latency, error rate, queue lag, durable state, availability.
- Journey-level SLIs: defined checkout completion rate, time from action to meaningful state.
- Business invariants: no double charges, no duplicate order effects, no lost inventory reservations.
- Reliability ownership: Checkout coordinates end-to-end even when Payment/Inventory belong to other teams.
- On-call collaboration: when a Journey burn-rate alert fires, page the journey primary and route to service owners based on root-cause evidence.

A service supporting multiple journeys may involve several product owners in SLO design. Still, one primary technical owner takes overall responsibility for the service so alerts never fall between teams.

## 18. Controlling Alert Fatigue When Owning Multiple Services

A team with six services could get woken up for every pod restart, slight broker lag, cache miss spike, or test deploy failure. Unfiltered, on-call burns out.

Categorize signals:

| Signal type | Example | Response |
| --- | --- | --- |
| User-impact page | Checkout success drops fast, unknown Payment states | Page primary and escalate |
| Imminent risk page | Order backlog/oldest age nearing business limit | Page if human action is needed now |
| Ticket | Dependency nearing EOL, disk growing over weeks | Owner backlog |
| Dashboard | 1 pod restarts while redundancy and SLO stay normal | Observe, do not page |
| Security | Credential leak, anomalous access | Dedicated security incident workflow |
| Deployment gate | Contract incompatibility in CI | Block deploy, route to change owner |

**Every page should demand useful action.** Alerts should carry service, environment, tier, SLI impact, owner, dashboard, runbook, and escalation. Deduplicate correlated failures: if a DB outage triggers errors across 4 services, fire one primary incident with secondary signals rather than 40 flat pages.

Metrics to track: pages/person/week, actionability ratio, false-positive rate, sleep interruptions, MTTA, escalations from missing runbooks, and repeat incidents. Never cut pages by turning off monitoring blindly; tune routing and alerts to user impact.

## 19. Service Stewards and Reducing “Bus Factor” Risk

Multi-service teams often accumulate uneven history:

- Engineer A wrote `cart-service`, so everyone asks A.
- Engineer B knows Kafka consumers.
- Engineer C handles secret rotation.
- Engineer D maintains database migrations.

Risk: if A or B is away, on-call cannot resolve failures even though Checkout Team is owner on paper.

Mitigations:

1. **Primary + backup steward** for critical services.
2. Two-person reviews on risky changes; rotate pairing to spread knowledge.
3. Runbooks focused on failure modes, not a named individual.
4. Onboarding drills: newcomers run services, deploy to test, and handle synthetic incidents.
5. Service ownership health reviews: who can roll back? Who knows the schema? Who takes pages?
6. Code conventions / golden paths to avoid needless one-offs.
7. Short ADRs for key choices and trade-offs.
8. Ban services that only run on the author's laptop.
9. Structured handoffs when rotating stewards or changing teams.
10. Ensure managers reserve time for tech-debt fixes and training.

**Bus factor** is more than “how many people ever committed.” Real resilience covers permissions, dependency understanding, production operations, and decision-making under pressure.

## 20. Assessing Cognitive Load and Thresholds for Team Restructuring

Service count is only one indicator. Track alongside:

| Indicator | High-load signal |
| --- | --- |
| Distinct runtimes/languages | Each service has unique toolchains and on-call semantics |
| Data stores and migrations | Fragmented data, complex restores |
| External integrations | Many failure modes, shifting contracts |
| Deployments/config changes | Too many daily releases to track |
| Page volume and alert noise | Responders lack bandwidth to act |
| Time to understand/restore service | Newcomers take long to recover incidents |
| Cross-team dependencies per feature | Frequent waits on other teams |
| Services lacking tests/runbooks | Operational debt accumulating |
| Critical-person dependencies | Losing one person cripples operations |
| Flow time of simple changes | Changing one API takes weeks |
| SLO violations and repeat incidents | Portfolio exceeds team capacity |

A **portfolio review** classifies each service: criticality, usage, cost, incident burden, roadmap, dependencies, steward coverage, and opportunities to merge/split/retire.

Options when overloaded:
- Reduce non-value-adding deployables by folding them into modules inside one runtime.
- Standardize stacks and golden paths.
- Use platform self-service for CI/CD, telemetry, secrets, and DB provisioning.
- Transfer services to a better-fitting domain team with capacity and authority.
- Add capacity or spin up a new team once the domain warrants it.
- Retire unused services.
- Lower feature WIP and dedicate time to pay off operational debt.

Do not automatically “split the team because they own more than 10 services”; base decisions on domain boundaries and organizational evidence.

## 21. Portfolio Ownership: Treating Multiple Services as One Operational Product

When a team manages Cart, Pricing, and Order, maintain a **portfolio backlog** covering:

- Product feature commitments.
- SLO/reliability improvements.
- Security patches and dependency upgrades.
- DB migrations and schema compatibility.
- API/event deprecations.
- Capacity and cost optimization.
- Observability/runbook/DR tests.
- Tech debt and domain simplification.
- Incident action items.

A prioritization model:

| Work type | Priority condition | Scheduling |
| --- | --- | --- |
| SLO violation or data loss | Restore service and mitigate top risk | Immediately, by severity |
| Critical security vulnerability | Per risk remediation policy | Assigned owner/deadline |
| Breaking API/event contract | Blocks consumers or deploys | Prior to release |
| High-user-impact feature | Per product value and capacity | Planned in roadmap |
| CI/observability improvements | Cuts lead time and incident toil | Steadily allocated |
| Dead services / deprecations | Cuts cost and cognitive load | Scheduled on roadmap |
| Non-user-facing optimizations | Based on real measurements | Never crowds out mandatory obligations |

A team cannot endlessly absorb more services just because “the codebase is small.” Every production service carries **recurring ownership cost** even in weeks with zero commits.

## 22. Ownership and Repository Topology: Monorepo or Multirepo

Both monorepos and multirepos support a team owning multiple services.

**Monorepo:**

~~~text
commerce/
  cart-service/
  order-service/
  pricing-service/
  order-events-worker/
  shared-contracts/
  infra/
~~~

Pros: easy visibility of related changes, shared tooling, and unified reviews. Risks: build coupling, unintended mass deploys, blurred code boundaries, or a “shared” library creating deep coupling.

**Multirepo:**

~~~text
org/cart-service
org/order-service
org/pricing-service
org/order-events-worker
org/checkout-contracts
~~~

Pros: independent releases and access policies. Risks: harder cross-repo contract audits, multi-place dependency updates, and stale service catalogs without automation.

**Never decide ownership by where the repo lives.** One repo can hold multiple services for one team; one service may span code, IaC, schemas, and assets across multiple repos. Catalog/CI must link artifacts to actual owners.

In either model, protect independent deployability via scoped builds/tests, artifact versioning, and contract compatibility gates. Do not blindly deploy every service simply because they share a commit in a monorepo.

## 23. Communication Rules Between Services Owned by the Same Team

“Same team” is no license to bypass API contracts:

- Service A does not touch Service B's private tables when data boundaries forbid it.
- Public APIs/events are versioned and follow compatibility workflows.
- Internal calls still require timeouts, retry budgets, idempotency, auth, and observability.
- Consumer/provider tests cover critical interactions.
- Do not hardcode response assumptions just because developers sit together.
- Across separate deployables, rolling deployments create windows where old and new versions coexist.
- Ownership catalogs should reflect service dependencies to speed incident triage.
- Coordinated releases can use feature flags and expand/contract schemas.
- Do not merge business logic of two bounded contexts into a shared library out of convenience.
- Schema evolution must account for messages sitting in brokers, not just live API requests.

One team can still deploy its services at different times. If Order v2 requires Pricing v2 while Pricing v1 remains running in one region, maintain a compatibility matrix or explicit rollout sequence.

## 24. API Contract Ownership When Other Teams Are Consumers

Suppose Checkout Team owns `order-service` and `OrderCreated` events, consumed by Fulfillment Team.

**Checkout Team is responsible for:**

1. Publishing event schemas, semantics, required/optional fields, and versions.
2. Announcing deprecation timelines.
3. Verifying compatibility with active consumers.
4. Monitoring producer publish success and outbox delivery guarantees.
5. Updating documentation when behavior changes.

**Fulfillment Team is responsible for:**

1. Consuming in compliance with published contracts.
2. Idempotency for duplicate or replayed events.
3. Handling old/new events within support windows.
4. Monitoring consumer lag, retries, and DLQs.
5. Joining migration plans when the producer changes.

Both teams coordinate on contract changes, without blurring who owns failures. When the producer emits payloads violating promised schemas, Checkout is primary owner to fix the producer; when the consumer fails on valid events, Fulfillment is primary owner to fix the consumer.

**Contract verification does not replace production monitoring**: a version pair can pass schema tests yet fail due to network, IAM, quotas, timeouts, or real data.

## 25. Event and Data Ownership: Avoiding “Shared Database = Shared Responsibility”

One of the most severe mistakes is letting multiple services/teams write to one database schema without clear decision rights.

~~~text
Order Service --> Order DB (Checkout-owned schema)
Payment Service --> Payment DB (Payment-owned schema)
Inventory Service --> Inventory DB (Inventory-owned schema)

OrderCreated / PaymentAuthorized / StockReserved
       -> event contracts and integration workflows
~~~

A team managing multiple services may share DB infrastructure to save cost, yet should still record **schema/table ownership** and migration rights. Having two services on the same team write the same table couples deployables; acceptable only as a documented temporary measure with full awareness of transaction and migration impacts.

For personal or transactional data:
- Designate the authoritative source of truth.
- Enforce retention, encryption, deletion/export, and audits per policy.
- Define data classification/PII and access boundaries.
- Require change approvals for destructive migrations.
- Set backup/RPO/RTO and test restores.
- Govern CDC/outbox, event schemas, consumer offsets, and reconciliation.
- Define consistency rules and retry side effects.

A service “with an owner” whose critical data lacks integrity accountability still has incomplete ownership.

## 26. Shared Libraries, SDKs, and Internal Platform Responsibilities

A team with multiple services easily creates `common-utils` or `shared-domain` to reuse code. Distinguish:

**Shared technical library:** logging, tracing, HTTP clients, resilience policies, validation helpers. Can belong to Platform Team or named maintainers with clear versioning and deprecation.

**Shared business library:** pricing logic, order state machines, tax rules. If multiple services depend on the same code and require synchronized deploys, this can erode boundaries. Consider a domain service/API or modules inside one deployment.

**Contract-generated clients:** improve consistency, yet the contract owner stays accountable for backward compatibility; never treat generated code as proof that two runtimes are compatible.

For shared libraries owned by Checkout:
- Maintain a maintainer and release policy.
- Run compatibility tests.
- Never force every service to upgrade simultaneously.
- Scan dependencies for vulnerabilities.
- Publish versioning and migration guides.
- Do not use libraries to bypass API/service boundaries.

If a library sees multi-team adoption, ownership can shift from the product team to platform/inner-source maintainers once shared need is proven.

## 27. Platform Team Provides Golden Paths Instead of Carrying Every Service

For one team to manage multiple services sustainably, the platform should provide self-service:

| Platform capability | Service-owning team expectation |
| --- | --- |
| Java/Spring Boot or supported runtime templates | Use standard setup rather than writing boilerplate from scratch |
| CI build/test/scanning | Team owns code and test outcomes |
| GitOps/Helm deployment | Team controls releases within policy |
| Secrets/identity | Team configures proper permissions; Platform/Security supplies mechanism |
| Observability | Team defines SLIs, alerts, runbooks, and uses instrumentation |
| Database provisioning/backups | Team manages schemas, migrations, and business recovery tests |
| Messaging provisioning | Team owns topic contracts and consumer behavior |
| Service catalog | Team maintains metadata, ownership, and dependencies |
| Runtime upgrades | Platform supports toolchain; Team upgrades and tests services |
| Cost visibility | Team owns footprint; Platform supplies measurement |

**“Platform owns Kubernetes” does not mean “Platform owns Order availability.”** Platform supplies infrastructure SLOs; Checkout Team owns application SLOs and coordinates when dependencies fail.

Writing bespoke deploy pipelines for every service multiplies toil. Golden paths significantly lower cognitive load as service counts grow.

## 28. Avoiding Ticket Dependencies and Designing Team Interactions

When Checkout needs a new database, topic, or policy, multi-week ticket queues throttle autonomy. Structure interactions intentionally:

- **X-as-a-Service:** Platform supplies self-service templates, APIs, and docs.
- **Collaboration:** Two teams work closely for a bounded time when changing architecture or data contracts.
- **Facilitating:** Specialists coach a team to build capability over a period without creating permanent dependency.

For each interaction, document:
- Purpose and scope.
- Interface/contract owner.
- Expected support and response levels.
- Debugging and escalation paths.
- Actions the team can execute independently.
- Triggers requiring approval.
- When the interaction concludes.

If every Order Service change requires Platform to manually edit YAML, Checkout lacks full service ownership. Platform should improve tooling or grant guarded permissions.

## 29. Cross-Service Incidents: Accountability Does Not Vanish at API Boundaries

Scenario: Checkout success rate drops; Order Service p99 spikes because Payment API times out.

~~~text
Checkout SLO alert
     |
     v
Checkout on-call receives page
     |
     +-- Inspect Order traces, deadlines, retry attempts
     +-- Identify Payment downstream timeouts
     +-- Page/invite Payment on-call into incident
     +-- Decide degraded mode / pending state
     +-- Protect idempotency, prevent double charges
     +-- Monitor user-journey recovery
~~~

**Checkout Team** does not own fixing Payment's code, yet is responsible for:
- Receiving and triaging journey impact.
- Preventing Order from infinite retries or duplicate business side effects.
- Communicating reliable state to the frontend.
- Coordinating mitigations and tracking effectiveness.
- Sharing trace IDs and reproduction cases with Payment Team.
- Verifying the entire user journey recovers.

**Payment Team** owns Payment service/provider behavior and payment reconciliation within its scope.

An **Incident Commander** can be appointed per impact and policy—not always the Checkout lead. Every incident action gets a named owner and update deadline.

Never declare “we found the bug is in another service, job done” while customers still cannot complete checkout.

## 30. On-Call Runbooks for a Multi-Service Portfolio

A runbook index should let responders locate guidance immediately:

~~~text
Checkout Team / On-call Index
  1. Checkout journey burn-rate alert
  2. order-service 5xx / stuck PENDING
  3. pricing-service timeout / cache miss storm
  4. cart-service high latency
  5. order-events-worker consumer lag / DLQ
  6. DB pool saturation / migration lock
  7. External Payment failure / reconciliation
  8. Kubernetes rollout / Not Ready
  9. Security incident / credential compromise
 10. DR restore / regional failover
~~~

Each runbook needs:
- Alert trigger and user impact.
- Owner, secondary, and dependency contacts.
- Accessible dashboard/log/trace queries.
- Read-only triage steps.
- Decision tree by failure mode.
- Mitigations matching actual granted permissions.
- Stop conditions and escalation triggers for high risk.
- Verification against SLOs and domain data invariants.
- Rollback/failback procedures, not merely “restart pods.”
- Last reviewed date and how to update.

Production commands must specify exact context/namespace, scope, permissions, and expected outcome; never use unguarded destructive wildcards in examples. Responders must be empowered to stop whenever evidence is insufficient.

## 31. Sample Runbook: Order API Error Spike

**Trigger:** Checkout SLO reports falling order creation success rate and Order API shows elevated 5xx.

**Step 1: Assess impact**
- Which regions, tenants, or user journeys are affected?
- Did traffic or latency spike/drop? Were code or configs deployed shortly before errors began?
- Breakdown by error code: 500/502/503/504, 4xx validation, timeouts?
- Is there risk of duplicate orders or unknown payment states?

**Step 2: Isolate root cause**
- API gateway and ingress routing.
- Order JVM/thread pools, DB connection waits, GC, Pod readiness.
- Inventory/Payment downstream latency and circuit-breaker state.
- Outbox backlog, broker lag, consumer failures.
- DB migration/schema mismatch.

**Step 3: Controlled mitigation**
- If a recent release regressed and rollback is compatible, roll back per change policy.
- If a provider fails, throttle retries and apply PENDING/compensation states per contract.
- If DB saturates, apply rate limits/admission control and engage DBA/Platform per permissions.
- If queues back up, do not purge messages or reset offsets blindly.

**Step 4: Verification**
- Journey SLIs/SLOs recover and error rate/latency drop across the observation window.
- Zero double charges, duplicate orders, or lost outbox events.
- Backlogs and pending reconciliations are monitored until safe.
- Record timeline, action owners, change revisions, and follow-ups.

A runbook must serve an on-call responder **who did not author the service**. If every step says “call X,” the runbook has not solved bus factor.

## 32. Data Migrations and Multi-Service Releases Owned by the Same Team

Owning Order, Pricing, and Cart together may tempt simultaneous deploys, yet version overlap still needs control:

1. Release the provider/API accepting both old and new contracts.
2. Deploy new consumers after the provider supports them.
3. Monitor live consumers running across regions.
4. Migrate data via expand/contract: add new schema, backfill, dual-read/write if needed, drop old schema later.
5. Use feature flags and canaries to limit blast radius.
6. Test migration/rollback compatibility.
7. Ensure legacy events sitting in brokers remain processable post-deploy.
8. Remove legacy compatibility paths only once evidence confirms no consumers remain.

**Same team does not eliminate distributed systems issues.** Whenever services deploy independently, partial failures, network partitions, retries, and version skew still happen.

Cross-service changes should name an overall **change owner** plus per-service reviewers; avoid secret release scripts understood only by their author.

## 33. Data/Contract Reviews When One Team Manages Multiple Small Domains

One team may manage multiple services, each with distinct data types and retention rules. Ownership reviews should answer:

- Which service is the authoritative source for each data field?
- Do external systems access data via API/events or DB copies?
- When a data subject requests deletion or export, which service executes it?
- When schemas change, who verifies consumer compatibility?
- Do any events expose PII beyond consumer need?
- Which team owns TTLs, retention, and object storage lifecycles?
- Have backups/DR measured RPO/RTO?
- Are idempotency/deduplication records backed up alongside business data?
- Do audit logs enforce policy-compliant access and retention?
- Can any manual customer-support tools mutate production state?

Checkout Team must not treat the full customer profile as its own merely because it displays shipping addresses; Profile/Identity may be the source of truth while Checkout keeps only a contract-permitted snapshot.

## 34. Security When One Team Owns Multiple Services

A single IAM misconfiguration can expose the entire portfolio if services share overly broad service accounts and secrets.

Principles:

- Each service gets a least-privilege workload identity and secrets; never let one key access every DB owned by the team.
- Scope runtime permissions per service and environment; never use production credentials in tests.
- Apply code reviews and security checks to all services, including rarely touched workers.
- Inventory secrets, certificates, APIs, ingress routes, and external callbacks with owners.
- Maintain threat models for sensitive data and flows.
- Run dependency scanning and regular patching even on low-churn services.
- Enforce rate limiting, authN/authZ, and tenant isolation at every boundary.
- Keep runbooks and low-downtime plans for secret rotation and credential revocation.
- Route security incidents differently from availability incidents to preserve evidence.
- Never place tokens/PII into logs, dashboards, runbooks, or incident channels.

If one service carries far stricter legal/audit mandates than its peers, consider dedicated stewardship or deeper review controls rather than applying one light policy team-wide.

## 35. Operational Cost: More Services Raise Fixed Costs

Every deployable carries fixed overhead:

- CI pipelines, builds, and caches.
- Container images, registries, SBOMs, and vulnerability scanning.
- Configs, secrets, and IAM roles.
- Deployment manifests and rollouts.
- Dashboards, tracing, and log retention.
- SLOs, alerts, runbooks, and on-call mental overhead.
- Data stores, migrations, or network dependencies.
- Backup/DR coverage.
- Library/runtime upgrades.
- Periodic consumer/provider compatibility testing.
- Quotas, capacity planning, and billing metadata.

Thus, microservices offer **independent scaling and failure isolation** alongside higher fixed costs. A multi-service team should weigh cost-to-operate against how often independent deployment is actually needed.

**Total cost is not just CPU and RAM.** Engineering triage time, observability licensing, egress, backups, CI minutes, and on-call interruptions are all real costs.

Track spend per service/team using labels/tags, without deleting a service purely on raw cost if it delivers vital isolation or availability.

## 36. Documentation Structure for a Team Owning Multiple Services

A clean workspace layout:

~~~text
checkout-team/
  README.md                  # mission, owners, on-call
  SERVICE_CATALOG.md         # services and lifecycle
  OPERATIONS.md              # team SLO and incident playbook
  DEPENDENCIES.md            # upstream/downstream contracts
  RUNBOOK_INDEX.md           # navigation to per-service runbooks
  ONBOARDING.md              # local setup / permissions / reviews
  CHANGE_POLICY.md           # release/rollback and migration
  DR_PLAYBOOK.md             # recovery drills and evidence
  services/
    cart-service/
      README.md
      runbook.md
      slo.md
    order-service/
      README.md
      runbook.md
      slo.md
    pricing-service/
      README.md
      runbook.md
      slo.md
~~~

Content can live across service repos, the service catalog, and incident platforms; this example shows **the types of information that must be findable**. Avoid duplicating the same rule across five docs where they drift out of sync; link to one source of truth.

A team homepage should include:
- Mission and domain scope.
- Production services list, owners, and priority tiers.
- Links to SLO/journey metrics and alert routing.
- Current on-call schedule.
- Dependency and platform support contacts.
- Deploy, rollback, DR, and escalation guides.
- Rules for change reviews, data contracts, and incident follow-ups.
- Deprecated items or items with ambiguous ownership.

## 37. Onboarding New Members into a Multi-Service Portfolio

Good onboarding does not force a newcomer to read code in every service during week one. Follow an **end-to-end journey**:

1. Understand the Checkout user journey and bounded contexts.
2. Open the service catalog to find each service's owner, deployments, and dependencies.
3. Run one service locally with mocked dependencies or containers.
4. Trace one request by trace ID across Order, Pricing, and Inventory.
5. Fix a small bug or add a contract test.
6. Deploy to a test environment and practice a safe rollback.
7. Read on-call runbooks and drill a harmless alert.
8. Open an SLO dashboard and explain user impact.
9. Learn production access rules and secret rotation.
10. Triage a simulated incident with a buddy and practice escalation.

Expand the number of services understood gradually. Never put a newcomer solo on call for the whole portfolio before permissions and skills are ready. Use an “on-call ready” checklist rather than merely “finished onboarding.”

## 38. Transferring Ownership from Team A to Team B

Transferring a repository is not enough. An ownership transfer requires **a real transfer of accountability**.

### 38.1. Before Handover

- Define scope: services, DBs/schemas, topics, API contracts, secrets, cloud resources.
- Agree on transfer rationale: domain alignment, load reduction, reorg, or project sunset.
- Verify the receiving team has skills, capacity, and operational rights.
- Document code/dependency status, tech debt, open incidents, SLOs, and backlog.
- Lock handover date and acceptance criteria.
- Plan transitional support rather than cutting off overnight.

### 38.2. During Handover

1. Receiving team builds locally/CI and deploys to test.
2. Receiving team views logs/traces/dashboards and knows service dependencies.
3. Receiving team practices rollback, an outage drill, and data restore if critical.
4. Transfer CODEOWNERS, catalog, pager routing, IAM/deploy rights, and runbooks.
5. Transfer issue backlogs, SLA/SLO reviews, and consumer contracts.
6. Transfer cost allocation and data/backup ownership.
7. Fire a test page verifying routing to the new on-call rotation.
8. Record handover sign-off: approvers, date, and open follow-ups.

### 38.3. After Handover

- Receiving team becomes primary accountable owner as of the effective date.
- Previous team may serve as time-boxed secondary support during transition.
- Monitor incident load, flow time, and knowledge gaps.
- Conclude secondary support only once the receiving team demonstrates readiness.

**Never leave “code belongs to B, incidents belong to A” indefinitely** unless governed by a formal operational support agreement with explicit authority and SLAs.

## 39. When Should a Service or New Team Be Split Out?

Consider splitting when:

- A domain genuinely needs an independent roadmap or release cadence.
- Deep specialist expertise diverges sharply—e.g., Fraud Risk or Payment Ledger.
- Portfolio on-call load exceeds sustainable bounds.
- Compliance/security requirements differ significantly.
- A team constantly queues on reviews/deploys due to excessive WIP.
- Product boundaries have stabilized and contracts are mature.
- Data, ownership, and operability can transfer without leaving gaps.
- The new team has enough headcount, backups, pager coverage, and platform support.

**Never split solely to create more boxes on an org chart.** Splitting a service without sufficient on-call staffing creates an unowned service. When dividing teams, redesign API contracts, escalations, budgets, and journey owners; a new org structure does not make distributed systems simpler by itself.

Another valid option is **merging over-fragmented services into a modular monolith** when they share one team, release cadence, and data transactions with no need for independent scaling.

## 40. When Should Services Be Merged or Retired?

Signs a service no longer warrants being a separate deployable:

- Serves a single caller with no independent business logic.
- Always releases in lockstep with another service.
- Shares tightly coupled DB tables requiring synchronized schema changes.
- Needs no separate scaling, security, or isolation.
- Carries minimal traffic while incurring alert, patching, CI, and DR costs.
- Capabilities were superseded by another service or platform feature.
- Zero real consumers remain, yet DNS/credentials/topics linger uncleaned.
- Service ownership is hard to trace because the originating project ended.

Safe decommissioning covers consumer inventory, redirects/deprecation timeline, data retention/export, message/topic cleanup, alert/pager removal, resource and secret revocation, billing cleanup, and lifecycle recording. Never drop a DB or topic before verifying data obligations.

**Reducing deployable count** can be an organizational lever helping a team manage its portfolio better without sacrificing logical modularity.

## 41. Multi-Team Contributions and Inner-Source

A service has one primary owner yet still accepts contributions from other teams:

- Publish contribution guides, API contracts, and test commands.
- CODEOWNERS enforces owner review on sensitive files.
- Consumer teams can open PRs updating clients/tests or proposing API changes.
- The owner retains control over releases, compatibility, and rollbacks.
- Define who fixes regressions introduced by another team's PR.
- Restrict unapproved direct production changes outside policy.
- Avoid indefinite review delays; set review SLAs / internal support expectations.
- Major changes use ADRs and migration plans.
- Service stewardship may rotate while team ownership stays clear.

If a platform library serves every team, budget maintenance capacity and change policies like an internal product—never label it “shared” with no one given time to upgrade it.

## 42. Multi-Tenant Ownership and Regional Data

One team may manage the same service across multiple regions/tenants, raising questions:

- Which regions require separate SLOs/DR?
- Are there data residency or legal requirements?
- Is on-call time-zone / follow-the-sun coverage supported?
- Can large tenants starve small tenants via shared queues or DB pools?
- Does traffic routing/failover have a single owner?
- Are rollouts/canaries segmented by tenant?
- Have DB backups/recoveries and secret replication been tested?
- Do external providers allow callbacks from each region?

A single owning team can still own a multi-region service, provided observability and runbooks are granular enough. In follow-the-sun setups, regional teams may rotate **on-call execution** while **accountable engineering ownership** stays clearly assigned; define escalation paths when service SMEs sit in another time zone.

## 43. Capacity, Cost, and Error Budget per Team

A portfolio review can use a summary table:

| Service | Tier | Journey impact | p95 / success SLI | On-call pages | Cost trend | Next action |
| --- | --- | --- | --- | --- | --- | --- |
| order-service | Critical | Checkout write | Per defined SLO | High on DB issues | Rising | Fix pool waits |
| cart-service | Important | Add-to-cart | Per defined SLO | Low | Stable | Maintenance |
| pricing-service | Critical | Checkout pricing | Per defined SLO | Moderate | Cache rising | Audit miss storm |
| order-events-worker | Critical | Confirmation/reconciliation | Message age & DLQ | High during broker outage | Stable | Replay drill |
| checkout-admin-api | Internal | Operations workflow | Business hours | Low | Low | Review auth |

Figures above are a structural template, not a live system state. Measure p95/success over clear populations and windows; never estimate user-journey p95 by summing service p95s.

Teams should inspect both **error budget burn and cost/engineering time**. If one service generates most pages and triage hours, prioritize fixing root causes over assigning more features to that service's steward.

## 44. Periodic Review Cadence to Prevent Ownership Drift

A short monthly/quarterly review depending on change velocity:

**Service portfolio health**
- New, deprecated, or zero-traffic services.
- Do tiers/SLOs still match user impact?
- Missing on-call routing, runbooks, backups, or DR checks.
- Critical vulnerabilities and runtime EOLs.
- Incident/alert volume and recurring root causes.
- Cost growth, capacity, and unknown owners.

**Team cognitive load**
- Did new services add stack diversity?
- Do critical services have trained backups?
- Can responders execute rollbacks and drills?
- Share of time spent on toil vs. technical debt?
- Dependencies waiting too long on the platform?
- Can tooling standardize further or deployables merge?

**Cross-team contracts**
- Active consumers and live API/event versions.
- Deprecation windows and compatibility matrices.
- Data stewardship ownership and provider integrations.
- Open change requests lacking an accountable decision-maker.

Review output must be **action items with owners, due dates, and acceptance criteria**, not merely a slide listing services.

## 45. Example Assignment Matrix for a Six-Person Team

Suppose Checkout Team has six engineers E1–E6, managing four Tier 0/1 services and two internal services.

**Proposed model:**

- One team-level primary/secondary on-call rotation per policy.
- Each Tier 0/1 service has a steward + backup, avoiding single-person silos.
- Cross-service projects assign one feature/change lead and reviewers per impacted service.
- One person oversees portfolio reliability improvements per cycle, rotating to avoid permanent toil roles.
- Seniors/managers resolve capacity and priority conflicts rather than bottlenecking every PR.
- Platform/Data/Security act as supporting teams with clear contracts/escalations.
- Service catalog updates automatically or via periodic ownership reviews.

Example:

~~~text
Team Checkout
  ├─ Mission: safely complete the checkout journey
  ├─ On-call: E1 primary / E2 secondary (example shift)
  ├─ Order: E3 steward / E4 backup
  ├─ Pricing: E4 steward / E5 backup
  ├─ Cart: E5 steward / E6 backup
  ├─ Events: E6 steward / E3 backup
  ├─ Admin API / Orchestrator: assigned per sprint
  └─ SLO owner: team, technical lead reviews
~~~

Labels E1–E6 illustrate roles, not real individuals. Schedules must follow labor policies, time zones, criticality, and real coverage—never assume six engineers suffice for every global 24/7 tier.

**What to avoid:** routing every Order incident straight to E3 as steward even when not on call. Primary still takes and triages pages; escalate to E3 only when deep expertise is needed per policy, with backup coverage to avoid single-person dependency.

## 46. Minimum Set of Ownership Principles

A multi-service team can adopt these rules:

1. Every production service has exactly one primary accountable team and at least one clear escalation path.
2. Team-level on-call receives pages by SLO/risk, not code authorship.
3. Every service has a catalog entry, runbook, dashboards, contracts, and lifecycle state.
4. Data, events, APIs, and secrets have concrete owners, not just “shared.”
5. Journey SLOs and service SLOs are distinct, with clear coordinators for cross-team failures.
6. Breaking changes require compatibility plans and consumer communication.
7. Production releases, rollbacks, and high-risk actions have clear permissions/approvals.
8. Stewardship has backups and rotates; knowledge is documented.
9. Alerts and operational toil live inside the team's backlog.
10. Platform delivers golden paths to lower cognitive load without swallowing application ownership.
11. Ownership transfers include pager, IAM, data, CI, docs, and cost—not just repositories.
12. Portfolios are reviewed periodically to merge, split, standardize, or retire services based on evidence.

## 47. Checklist When Adding a New Service to a Portfolio

- [ ] Service has a bounded context/capability and clear justification for separate deployment.
- [ ] Primary accountable team is named in the catalog.
- [ ] Product owner/journey impact and stakeholders are recorded.
- [ ] Repository, CODEOWNERS, CI/CD, and artifact versioning work.
- [ ] API/event contracts have versioning and compatibility tests.
- [ ] Database/schema/topic/queue, data classification, and retention have owners.
- [ ] Service identity/secrets/IAM follow least privilege.
- [ ] SLIs/SLOs/tier fit business criticality, with alerts routed to the rotation.
- [ ] Dashboards, logs/traces, incident runbooks, and escalation paths are accessible.
- [ ] Rollback strategy, migrations, and DR objectives exist where needed.
- [ ] Local/integration/contract tests and test-environment deploys work.
- [ ] Steward + backup know how to build, deploy, triage, and roll back.
- [ ] On-call load, cost, and capacity are estimated and budgeted for maintenance.
- [ ] Dependency graph with upstream/downstream owners is updated.
- [ ] Security/performance/capacity concerns are reviewed before production.
- [ ] Do not create a service the team lacks long-term capacity to maintain.

## 48. Periodic Operational Checklist for a Multi-Service Team

- [ ] Catalog owners are neither empty nor stale.
- [ ] All critical services route pages to valid primary/secondary rotations.
- [ ] Every alert links a runbook and requires useful action.
- [ ] Alerts measure user impact, not merely CPU or Pod count.
- [ ] Deploys/migrations have change records and rollback paths.
- [ ] Dependency upgrades and security patches are tracked.
- [ ] SLOs and error budgets are reviewed per service and journey.
- [ ] Data backups/restores/DR drills have evidence and owners.
- [ ] API/event schema evolution does not break active consumers.
- [ ] Backups exist for both knowledge and production rights on every critical service.
- [ ] Toil/on-call overload is measured and addressed rather than merely endured.
- [ ] Unused legacy services have lifecycle/decommission plans.
- [ ] Cross-team provider/support contracts are up to date.
- [ ] Cloud spend/capacity has owners and accurate tags.
- [ ] Incident action items have due dates and verification.
- [ ] Portfolio reviews drive decisions to reduce complexity when needed.

## 49. Common Anti-Patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| “Whoever wrote the service is on call forever” | Low bus factor, individual burnout | Team-level ownership, rotations, cross-training |
| Every service belongs to “multiple teams” with no primary | Lost alerts, slow decisions | Single accountable owner, clear support contracts |
| Hand code to new team while keeping pager on old team | Long-term split ownership | Transfer checklist covering IAM/CI/SLO/on-call |
| New service has a repo yet no runbook/SLO | Hard to operate, prolonged incidents | Production readiness gate |
| Team manages too many unrelated stacks | High cognitive load | Standardize/golden paths, split or retire |
| SLOs measure APIs only, ignoring user journeys | Failing journeys go undetected | Journey owner and end-to-end SLIs |
| Platform asked to fix business-semantics bugs | Misplaced accountability, slow incidents | Domain owner owns business correctness |
| Product team self-manages Kafka without expertise | Unstable shared infrastructure | Platform capability, clear topic ownership |
| Shared DB with no schema owner | Migrations corrupt data across boundaries | Data contracts, schema ownership |
| Deploy every service together “just to be safe” | Coupling, hard rollbacks | Independent releases + compatibility |
| Alert on every pod restart | Pager fatigue | SLO-driven alerts, correlation/dedup |
| No backup steward | Leave removes recovery capability | Pairing, drills, docs, and rotations |
| Zero time budgeted for maintenance | Vulnerabilities, outages, framework EOL | Portfolio roadmap with reliability capacity |
| One shared secret for the whole team | Large security blast radius | Per-service workload identities |
| Release versions floating on `latest` | Impossible to reproduce incidents | Pin image/config/contract revisions |
| Every change opens a ticket for Platform | Teams lack autonomy | Self-service platform + guardrails |
| Split services per table/entity unnecessarily | Deployable explosion | Bounded contexts, modular monolith where fitting |
| “Owner = a name on a wiki” | Fails to route pages or grant real permissions | Synchronize catalog, IAM, on-call sources |
| Delete dead service without checking consumers | Data loss, broken integrations | Decommission checklist and deprecation |
| “Found Payment failed, closed Checkout incident” | Users remain impacted | Journey accountability through recovery |

## 50. Frequently Asked Questions

**Can one team own multiple microservices?**

Yes. That is common and sensible when services share a business capability and total operational load fits team capacity. Ensure clear primary accountable team, service metadata, on-call, SLOs, data contracts, and knowledge sharing.

**Can one microservice have multiple owners?**

Multiple teams can contribute or support, yet there should be one primary point of accountability for decisions and operations. If formal co-ownership is required, document authority, support agreements, and escalations to avoid gaps.

**Should every developer get their own separate service?**

Not by default. An individual can serve as steward for a period, while the team retains ability to step in. If only one person understands each service, leave or attrition creates major risk.

**Should the Platform team take pages for every service?**

No. Platform takes pages for shared infrastructure they own. Service owners take pages for business/service SLOs and coordinate with Platform if infrastructure is the root cause.

**When a workflow fails in another team's dependency, who is accountable?**

The dependency's technical owner is accountable for fixing their part. The journey/incident owner must monitor overall journey impact, coordinate, and verify users recover. One incident can have multiple action owners alongside one clear IC and primary contact.

**What is the maximum number of services per team?**

There is no universal number. It depends on complexity, stack diversity, criticality, incident rate, external dependencies, autonomy, and on-call capacity. Watch cognitive load, lead time, page volume, and quality to decide when to trim or split portfolios.

**Should we split into more teams as service count rises?**

Only when domain/team boundaries and workload justify it, and the new team has capacity and on-call coverage. Before splitting, standardize tooling, cut alert noise, merge tiny services, or retire low-value ones.

**When our team owns both Order and Pricing, can Order query Pricing DB directly?**

Prefer preserving clear data ownership and interfaces even within one team. If sharing a database has a sound technical rationale, explicitly document schema ownership, migration coordination, and coupling; never assume cross-service DB access is safe by default.

**Can CODEOWNERS replace a service catalog?**

No. CODEOWNERS handles code review. A catalog tracks owners, SLOs, pagers, deploys, runbooks, data, dependencies, and lifecycles; IAM/CI must enforce actual permissions.

**How do you keep one on-call responder from drowning across 10 services?**

Cut noisy alerts, standardize runbooks, alert on SLOs, deduplicate incidents, use golden paths, share knowledge, add secondary rotations, and split out specialist services. If still overloaded, reduce service count or adjust staffing.

**When transferring a service to another team, when is handover complete?**

When the receiving team holds rights and ability to build/deploy/roll back, takes the pager, understands SLOs/runbooks, manages data/secrets/backups, and is updated in the catalog. Transferring a repo while the old team holds the pager is incomplete.

**If a service gets few new features, can we drop its owner?**

No, not while it runs in production or stores data requiring stewardship. Security patching, schemas, backups, costs, on-call, and decommissioning still need an owner. If it holds no value left, plan safe retirement.

**Does every service need its own separate on-call rotation?**

Not necessarily. A team-level rotation works well when services share a domain. If a subset carries distinct obligations (e.g., a 24/7 payment ledger), align tiers and expertise by policy rather than copying identical rotas blindly.

**Are a service's SLO and the product's SLO the same?**

No. A user journey can span multiple services, UIs, and dependencies. Service owners optimize their scope while journey owners measure and coordinate end outcomes. Link both levels so green APIs never mask failing checkout.

**How should ownership be evaluated in an organization?**

Do not check only team name tables. Run drills: does the right responder get paged, can they open dashboards/runbooks, deploy/roll back, explain data and dependencies, have backup knowledge, and back data/contracts/SLOs with evidence?

---

**Core Principle:** *One team can own multiple microservices when decision authority, user and data accountability, on-call, contracts, and lifecycles are explicitly defined, and the team has sufficient capacity and cognitive-load controls to fulfill that responsibility. Ownership does not reside in who first wrote the service or where the repository sits, but in the continuous, accountable ability to evolve, protect, and recover the service.*
