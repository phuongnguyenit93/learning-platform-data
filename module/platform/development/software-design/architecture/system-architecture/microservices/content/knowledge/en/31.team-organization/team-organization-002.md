# Relationship Between Organizational Communication Structure and Microservices Architecture

Software architecture is shaped not only by frameworks, databases, protocols, or deployment techniques. It is also deeply influenced by **how people coordinate to design, build, test, release, and operate the system**. If a small change always has to pass through five teams with five approval queues, the code and release process typically develop boundaries and dependencies mirroring that coordination network. Conversely, if one team owns an entire value stream, they are better positioned to create fitting service boundaries and deploy independently within committed contracts.

This relationship is commonly discussed through **Conway's Law**: an organization that designs a system tends to produce a design that mirrors the organization's communication structure. This is an important observation about **sociotechnical systems**, not a rigid law claiming that changing an org chart automatically changes architecture.

In Microservices, understanding Conway's Law helps answer: should teams be split by technical layer or business capability? Who owns contracts and data? Why can we still not deploy independently after splitting into many services? Do we need to change APIs, team ownership, the platform, or all three? How do we reduce mandatory coordination while preserving security and operational quality?

This lesson belongs to the **Team Organization** section under **Software Design, Architecture, System Architecture, and Microservices**.

## 1. Learning Objectives

After this lesson, you can:

- Explain Conway's Law, its context, and the limits of its interpretation.
- Draw an organizational communication graph and a technical dependency graph for a system.
- Spot which organizational boundaries cause waiting time, coupled releases, or shared ownership.
- Distinguish domain boundaries, module boundaries, deployment boundaries, and team boundaries.
- Compare teams split by technical function against teams aligned to business value streams.
- Understand how the **Inverse Conway Maneuver** intentionally influences architecture.
- Distinguish the four team types and three interaction modes in Team Topologies.
- Use bounded contexts, contract tests, API ownership, and platform self-service to lower coordination cost.
- Avoid distributed monoliths, ownerless shared databases, and microservice sprawl.
- Plan ownership transfers and measure lead time, reliability, and cognitive load after organizational changes.

## 2. What Is Conway's Law?

Melvin Conway made the famous 1968 observation that systems designed by an organization tend to reflect the communication structures of that organization. A practical paraphrase:

> Parts of the code whose authors frequently work together tend to become tightly coupled; parts of the code across multiple team boundaries tend to require corresponding interfaces and coordination processes.

An organization with three nearly independent teams might produce three modules and interfaces between them:

~~~text
Organization:

Team A <----> Team B <----> Team C
   |             |             |
   v             v             v
Module A <--> Module B <--> Module C
~~~

This is merely an illustration of a **tendency**. Real architecture also depends on the domain, legacy systems, technology, cost, regulations, and each team's capabilities.

### 2.1. Why Does Communication Affect Architecture?

When a team works within one scope of responsibility:

1. Internal decisions are agreed upon faster because there are fewer coordination boundaries.
2. Internal abstractions and conventions emerge through frequent collaboration.
3. Cross-team changes must be negotiated via tickets, API contracts, PR reviews, or approvals.
4. Interfaces at team boundaries become system integration points.
5. Parts requiring less communication can be deployed and evolved more independently.

If team boundaries match the domain, the result can be modules/services with clear ownership. If a frequently changing business capability is sliced horizontally across many teams, the code often develops coupled changes, shared schemas, and complex release paths.

### 2.2. Common Misconceptions

Conway's Law **does not** mean:

- Every team must correspond to one Microservice.
- A service's code can only be touched by one team.
- Renaming departments will automatically fix technical debt.
- Many small teams are always better than one larger team.
- One team must own only a single bounded context.
- Cross-team communication should be forbidden.
- Microservices are always better than a modular monolith.

It is a lens for finding **unnecessary communication costs** and redesigning appropriate boundaries, not a reason for endless splitting.

## 3. Two Graphs That Must Be Viewed Together

### 3.1. Organizational Communication Graph

Each node represents a team; each edge is a coordination relationship:

~~~text
                  Product
                     |
                     v
Frontend Team <--> Backend Team <--> Database Team
                         |
                         +----> QA Team
                         |
                         +----> SRE / Platform
                         |
                         +----> Security
~~~

Edges can represent API decisions, test handoffs, waiting on migrations, permission grants, release approvals, incident handling, or domain consultations.

Not all communication is bad. **Collaboration to explore new problems** creates value; **mandatory repetitive coordination for routine work** can become a bottleneck.

### 3.2. Technical Dependency Graph

This is the graph among services, modules, databases, events, and deployments:

~~~text
Web/Mobile
    |
    v
Order Service ---------> Payment Service
    |                         |
    v                         v
Inventory Service        Payment DB
    |
    v
Inventory DB

Order Service ----> Broker ----> Notification Service
~~~

Edges are HTTP/gRPC calls, events, shared schemas, or release dependencies. The graph shows where failures can propagate and which components a contract change may impact.

### 3.3. How to Compare Them

Ask these questions:

- Changing one checkout rule requires decisions from how many teams?
- Do Service A and B have to release on the same day?
- Can a team independently run tests, deploy, and roll back what it owns?
- How many teams simultaneously modify one database?
- Are there RPC calls just to fetch one field because data was split by team rather than domain?
- How many times does an incident get handed off before finding an owner?
- Does one team have to approve all changes even when unrelated to its domain?
- Do API/event boundaries match where real collaboration between domains is needed?

You do not need to force the two graphs to match 100%. The goal is to ensure **things that must change together have sensible ownership/contracts**, while things that need to evolve separately have stable communication paths.

## 4. Example of Functional-Layer Organization

An e-commerce company organizes as:

- Frontend Team develops UI.
- Backend Team builds APIs and logic.
- DBA Team controls schemas and migrations.
- QA Team performs integration testing.
- Operations Team prepares pipelines and deploys.

A request to add promo codes to Checkout might travel through:

~~~text
Business request
    |
    v
Frontend ticket
    |
    v
Backend ticket
    |
    v
Database migration request
    |
    v
QA handoff
    |
    v
Operations release approval
~~~

If each step must wait for another team's prioritization, total completion time can be mostly **waiting time**, not coding time.

### 4.1. Traces in the Architecture

This organization style sometimes produces:

- A backend monolith because all business logic sits in one team.
- One huge database managed by a single DBA team.
- Schema changes going through the same queue even across different domains.
- APIs becoming a handoff point between frontend/backend rather than a value stream contract.
- QA arriving at the end of the process, causing integration bugs to be found late.
- Operations becoming a manual release gate.
- Incidents bounced among UI, backend, DB, and infrastructure teams.

This does not mean every functional organization is weak. For small projects, deeply specialized technology, or stable systems, functional division can work well. Measure in practice: do those boundaries increase mandatory dependencies for everyday changes?

## 5. Teams Aligned to Business Value Streams

An alternative organizational structure:

~~~text
+-------------------+  +--------------------+
| Checkout Team     |  | Catalog Team       |
| UI slice + API    |  | UI slice + API     |
| Tests + on-call   |  | Tests + on-call    |
+-------------------+  +--------------------+

+-------------------+  +--------------------+
| Payment Team      |  | Fulfillment Team   |
| Contract + data   |  | Inventory/Shipping |
| Incident/release  |  | Data + operations  |
+-------------------+  +--------------------+

                Platform Team
         CI/CD + runtime + observability
         + self-service infrastructure
~~~

Each stream-aligned team can own most of the path from user need to working software within a clearly defined scope.

**Potential benefits:** fewer handoffs, clear ownership, decisions close to the domain, faster response time, easier releases and incident handling. **Prerequisites:** the team has sufficient skills, operating authority within guardrails, clear contracts with other teams, and a sufficiently self-service platform.

Merely renaming teams while still forcing every deploy, migration, and error investigation through tickets to a central team does not improve autonomy.

## 6. Distinguishing Four Types of Boundaries

| Boundary | Key question | Example |
|---|---|---|
| Domain boundary | Where do a business model and ubiquitous language hold consistently? | Checkout, Payment, Fulfillment |
| Code/module boundary | How is code divided into parts and dependencies? | package/module, library |
| Deployment boundary | Which unit builds/ships independently? | container/service, a modular monolith |
| Team boundary | Who decides, deploys, and holds accountability? | Checkout Team, Platform Team |

They **can, but do not have to,** coincide. One bounded context can contain multiple modules and services. One team can own multiple small services. A modular monolith with multiple contexts is still one deployment. Conversely, a service can have multiple contributors yet needs one clear owner mechanism for decisions and operations.

### 6.1. Why 1 Team = 1 Service Is the Wrong Rule

If an eight-person team owns four small workers in the same domain, splitting them into four teams helps nothing when workload does not justify it. If one service performs three independent capabilities and is frequently edited by multiple teams, changing module boundaries, data ownership, or deployment strategy may be needed. Decisions must rest on **rate of change and operational capacity**, not merely service count.

## 7. DDD and Bounded Contexts

In Domain-Driven Design, a bounded context is a boundary within which a domain model and terminology remain consistent.

For example, “Customer” across contexts:

- Checkout: the person placing the order and shipping address.
- Billing: the invoicing entity and legal details.
- Support: the contact person and support tickets.
- Marketing: segmentation profile and consent to receive communications.

Forcing everyone to share a single Customer entity creates coupling. A field added for Marketing might force Checkout/Billing to update a shared library or database schema unnecessarily.

~~~text
Checkout Context ---- contract ----> Billing Context
      |                                 |
      v                                 v
Checkout Model                     Billing Model
~~~

Each side keeps its own model, exchanging via necessary interfaces and mappings. Domain boundaries are often helpful for designing ownership, though that does not mean splitting out a Microservice immediately.

### 7.1. Bounded Contexts and Change Streams

When multiple rules frequently change together—such as discount calculation and checkout total calculation—ask whether they belong to the same capability. Conversely, Payment has audit, idempotency, fraud, and distinct SLO requirements; that can be a suitable context to separate ownership and deployment.

A context map should record upstream/downstream sides, contract owners, dependency directions, and change policies. Do not let teams directly edit one another's persistence layer.

## 8. Distributed Monoliths Reflect Coordination Bottlenecks

A **distributed monolith** has multiple services yet is very hard to release, fix, or recover independently.

Signs:

1. A small change forces edits across four services.
2. When Service A changes a contract, B/C must upgrade simultaneously.
3. Multiple services read/write directly to the same database tables.
4. Using a versioned shared domain library forces every team to upgrade together.
5. One business transaction is split across many tiny synchronous RPCs.
6. There are no contract tests or schema evolution strategies.
7. Every release must ride in the same release train.
8. Incidents bounce across multiple owners because end-to-end flow accountability is unclear.

Example:

~~~text
Promotion Service --RPC--> Pricing Service
        |                       |
        v                       v
   Shared discount DB <----- Checkout Service
                                  |
                                  v
                              Order Service
~~~

If any discount change requires modifying and deploying four components, service boundaries deliver no real independence.

Remediation may involve grouping co-changing logic into an appropriate domain module, clarifying data ownership, designing right-sized APIs, evolving schemas via Expand–Migrate–Contract, and using compatibility tests. You do not immediately have to merge or split services; first understand where the coupling lies.

## 9. Inverse Conway Maneuver

The **Inverse Conway Maneuver** is deliberately organizing teams and coordination paths to support a target architecture, rather than letting the architecture merely mirror the existing organization.

For example, wanting Catalog, Checkout, and Billing contexts to have clear ownership, when currently every change must pass through central Backend, Database, and Operations teams:

~~~text
BEFORE:
Frontend ---- Backend ---- Database ---- Operations

AFTER:
Catalog Team ---- API contracts ---- Checkout Team
       |                                |
       +------------ Platform ----------+
                         |
                    Billing Team
~~~

Practical steps:

1. Assign ownership of code, data contracts, releases, and SLOs.
2. Provide self-service pipelines, test environments, and observability.
3. Design clear domain boundaries and API/event interfaces.
4. Reduce shared schemas and consolidate business logic inside the right contexts.
5. Choose appropriate team interaction modes.
6. Create security/compatibility policies and automated guardrails.
7. Measure waiting time, lead time, deployment independence, and incidents.
8. Adjust after gathering data; do not expect changing the org chart alone to suffice.

### 9.1. Boundary Conditions

If an organization has only a few engineers yet splits into dozens of teams deploying dozens of services, operational, on-call, and communication costs may surge. A modular monolith with one cross-functional team may make more sense early on.

Inverse Conway is **intentional design**, not a recipe for maximal splitting.

## 10. Team Topologies: Four Team Types

Team Topologies provides a mental framework for organizing teams and interactions to reduce cognitive load, increase flow, and clarify accountability.

| Team type | Focus | Example |
|---|---|---|
| Stream-aligned | A single value stream | Checkout, Onboarding, Fulfillment |
| Platform | Internal capabilities treated as a product | CI/CD, runtime, tracing, service templates |
| Enabling | Helps other teams learn skills and overcome obstacles | Security coaching, performance engineering |
| Complicated-subsystem | Specialized capability with high cognitive load | Fraud detection, optimizer, media processing |

Not every company must create literally four departments. When small, one person or team may wear several hats; ensure ownership and expectations stay clear.

### 10.1. Stream-Aligned Team

A team focused on an identifiable user-facing stream of value. They need sufficient capability to change code, run tests, deploy, and respond to production behavior. Autonomy must be paired with guardrails and proper access rights.

### 10.2. Platform Team

Platform provides shared capabilities through self-service interfaces. Examples:

- Service templates with liveness/readiness, logging, and health checks.
- Pipelines for building, signing artifacts, scanning, and deploying.
- Tracing, metrics, and log search.
- Secret management, access control, and policies.
- Templated database provisioning.
- Standardized runbook, alert, and rollback mechanisms.

A good platform does not become a team manually executing every deployment. If teams still have to file a ticket to turn on a standard metric, the organizational bottleneck remains.

### 10.3. Enabling Team

Helps business teams develop capabilities such as threat modeling, distributed tracing, contract testing, or load testing. The goal is **capability transfer**, not keeping knowledge locked inside a central group forever.

### 10.4. Complicated-Subsystem Team

Handles deeply specialized areas, such as fraud detection algorithms or route optimization. Provides clear contracts so other teams can consume it without understanding all the technical internals.

## 11. Three Team Interaction Modes

### 11.1. Collaboration

Two teams work closely together for a period to explore unclear contracts or designs. For example, Checkout and Payment jointly defining idempotency, refund, and error-handling rules.

Collaboration is useful during discovery; if every routine checkout change requires a long meeting between the two teams, inspect boundaries and contracts.

### 11.2. X-as-a-Service

One team provides a stable capability via APIs, documentation, SLOs, versioning, and a support model. Consumers can self-serve without constant implementation discussions.

For example, Payment provides a Payments API; Platform provides self-service deployment pipelines. Prerequisites are clear contracts and reliable operations.

### 11.3. Facilitating

An enabling team supports, coaches, and helps another team become autonomous over time. For instance, reliability specialists work briefly with Checkout to build tracing and SLOs, then step back from day-to-day operations.

### 11.4. Choosing by Phase

~~~text
Exploring a new problem:
Checkout <--- collaboration ---> Payment

Stable contract:
Checkout ------ consume API ----> Payment

Lacking observability capability:
Enabling ---- facilitating -----> Checkout

Routine deployments:
Checkout ---- self-service -----> Platform
~~~

No single interaction mode fits forever. Prolonged collaboration creates dependencies; premature X-as-a-Service can lock in an API before needs are understood; indefinite facilitating prevents a team from becoming self-sufficient.

## 12. Cognitive Load Determines Ownership Scope

**Cognitive load** is the amount of information a team must hold to develop and operate a system safely.

Sources of cognitive load:

- Too many different services/frameworks.
- Numerous APIs, events, schema versions, and dependencies.
- Each service having its own pipeline, logging, and security policy.
- Being on call for a system lacking traces/runbooks.
- Ambiguous data and domain ownership.
- Multiple approvals, tickets, and unpredictable coordination links.
- Having to understand internal systems the team does not truly own.

There is no universal optimal service count per team. One team can operate many simple services or be overwhelmed by a single extremely complex subsystem.

**Platform** reduces cognitive load through standardization and automation. **Bounded contexts** shrink the domain scope one must understand. **Contracts** spare consumers from knowing provider internals. Still, abstractions must not hide all production debugging capability.

## 13. Ownership and End-to-End Accountability

An ownership table should clarify:

- Who is accountable for business decisions?
- Who has authority to change contracts and schemas?
- Who runs deploys/rollbacks?
- Who owns SLOs and receives alerts?
- Who coordinates incidents impacting multiple services?
- Who supports consumers when APIs change?
- Who approves migrations or high-risk changes?

| Component | Primary owner | Consumers / stakeholders | Scope of responsibility |
|---|---|---|---|
| Checkout API | Checkout Team | Web, Mobile | Checkout flow, releases, SLOs |
| Payment API | Payment Team | Checkout, Refund | Payment contract, idempotency, audit |
| Inventory API | Fulfillment Team | Checkout | Reservations and consistency |
| Deployment platform | Platform Team | Stream teams | Runtime, self-service, observability |
| Security standards | Security/Enabling | All teams | Policies, training, verification |

CODEOWNERS can be used to establish responsible code review. However, not every file should need five manual approvals when repetitive checks can be automated.

### 13.1. “You Build It, You Run It” Must Be Realistic

The team developing a service should be accountable for its quality and production behavior. This does not mean they must self-manage every layer of infrastructure or run 24/7 unassisted. Platform/SRE provide runtimes and shared operational capabilities; service owners need proper runbooks, observability, and on-call/escalation paths.

## 14. API/Event Contracts as Coordination Boundaries

One team owns the Payment API, while the Checkout team is a consumer:

~~~http
POST /payments HTTP/1.1
Content-Type: application/json
Idempotency-Key: order-100

{
  "orderId": "order-100",
  "amountMinorUnits": 150000,
  "currency": "VND"
}
~~~

Payment publishes responses, status/error semantics, idempotency, and SLOs. Checkout does not need to know which database Payment uses; Payment does not need to import Checkout's internal entities.

The boundary is reinforced by:

1. OpenAPI, Protobuf, AsyncAPI, or equivalent contract specifications.
2. Consumer contract tests and provider verification.
3. Versioning, backward compatibility, and deprecation policies.
4. Timeouts/retries/idempotency/error codes.
5. Correlation IDs, logs, metrics, and distributed tracing.
6. Named owners for each API/event and clear support channels.
7. Release notes and migration strategies.

### 14.1. Shared Domain Libraries Create Coupling

If every service shares a library containing domain entities and must bump versions simultaneously, the organization can be forced into lockstep releases despite compatible network APIs. Distinguish stable shared utilities from business models belonging to individual bounded contexts.

### 14.2. Shared Databases Are Implicit Communication

When multiple teams read/write shared tables, the schema becomes an informal contract:

~~~text
Checkout Team ------+
                    +--> shared order_payment table
Payment Team -------+
Reporting Team -----+
~~~

Changing one column may require coordinating across three teams. Identify the data owner and migrate consumers to APIs/events/materialized views or appropriate pipelines; moving off a shared DB requires a compatibility roadmap.

## 15. Coordination Cost Impacts Lead Time

A change's lead time can be viewed as:

~~~text
Lead time
= time waiting to be prioritized
+ analysis/discussion
+ implementation
+ waiting for review and dependencies
+ testing
+ waiting for release
~~~

This is a conceptual breakdown, not a rigid accounting formula. You can measure timestamps from issues, PRs, and pipelines to see which segment dominates.

Hypothetical example:

| Activity | Functional silos | Stream-aligned ownership |
|---|---:|---:|
| Implement | 2 days | 2 days |
| Wait for API decision | 2 days | 0.5 days |
| Wait for DB/infra | 3 days | 0.5 days |
| Wait for QA/release | 3 days | 1 day |
| Total | 10 days | 4 days |

Numbers are illustrative only. If self-service reduces waiting time, teams can deliver features to users sooner **without writing code any faster**.

### 15.1. Adding People Does Not Always Reduce Time

If every change forces communication across multiple teams, adding headcount can increase the number of channels needing synchronization. Analyze first:

- Which boundaries are crossed most often?
- Are there repetitive approvals that can be automated?
- Can a stable capability become X-as-a-Service?
- Can ownership be consolidated by domain?
- Is an enabling team needed to transfer skills?
- Should any modules/services be merged to reduce coupled releases?

## 16. Collaboration Remains Essential

Not every cross-team interaction is bad. Cases warranting deep collaboration:

- Designing payments with financial risk and audit requirements.
- Changing event schemas used by many consumers.
- Migrating data across multiple bounded contexts.
- Consistency/saga rules for multi-service workflows.
- Authentication, authorization, and data privacy.
- Breaking API changes and backward-compatibility strategies.
- Incidents spanning multiple services or shared dependencies.

The aim is to **collaborate during discovery**, then transition to contracts and self-service workflows for repetitive tasks. If routine requests constantly require teams to hold joint meetings, it is time to re-evaluate boundaries and interaction modes.

## 17. Microservice Sprawl and the Modular Monolith

Microservice sprawl occurs when there are more small deployments than the organization can effectively operate:

- Each service has its own repo, pipeline, dashboard, and on-call.
- Requests traverse dozens of synchronous hops.
- Shared schemas or libraries must be upgraded simultaneously.
- Nobody understands the end-to-end business flow.
- Infrastructure, tracing, and release costs rise without commensurate value.
- Services cannot deploy independently despite separate repositories.

A **modular monolith** can be a better fit:

~~~text
Application (one deployment)
  |
  +-- Catalog Module
  +-- Checkout Module
  +-- Billing Module
  +-- Fulfillment Module
       |
       +-- Explicit module interfaces
~~~

It still has clear domain boundaries and ownership, differing only in deployment boundary. When a module develops distinct scale/SLO/release needs and has a capable operating team, extracting a service can be considered. Conway's Law is a reason to view organization and domain together, not a mandate that Microservices are always required.

## 18. Evolving Organization and Architecture in Stages

### Stage 1 — Small Product

One multi-skilled team, one deployment, clear business modules, simple CI/CD. Prioritize learning speed and avoid premature distributed overhead.

### Stage 2 — Multiple Value Streams

When Catalog and Checkout evolve at different cadences, clarify ownership by bounded context. A single deployment can stay if module boundaries remain effective.

### Stage 3 — Evidence-Based Deployment Split

When a context has distinct scaling, security, or SLO needs, extract a service along with data ownership and contracts. The team must be capable of deploying and investigating incidents.

### Stage 4 — Self-Service Platform

Multiple teams repeat CI/CD, secrets, tracing, and database provisioning tasks. Invest in platform and enabling capabilities to reduce cognitive load and prevent reinventing tools.

### Stage 5 — Large-Scale Governance

Multiple stream teams coexist, needing dependency graphs, API governance, contract compatibility, release waves, and automated platform standards; avoid a board approving every minor change.

This progression is not mandatory. Organizations with heavy legacy constraints or strict compliance domains will need different transition steps.

## 19. Process for Redesigning Boundaries

### Step 1. Pick a Value Stream

For instance, “customer places and pays for an order.” List the UI, price confirmation, stock reservation, payment, order creation, and notification.

### Step 2. Map Current Communication Paths

Who had to get involved in a recent checkout change? Note hidden waits like waiting for migrations, access grants, environment setup, and release approvals.

### Step 3. Draw the Dependency Graph

List modules/services, schemas, events, owners, and pipelines. Highlight services that frequently must release together.

### Step 4. Evaluate Domain Boundaries

Use DDD and business rules to determine which code/data must change together and where maintaining an API makes sense.

### Step 5. Design Target Ownership

Check whether teams have adequate skills, cognitive capacity, and on-call coverage. Do not divide ownership by equal file counts.

### Step 6. Enable Safe Autonomy

Provide self-service deployment, test data, observability, contract tests, and automated policies. Migrate off shared databases along a safe roadmap.

### Step 7. Migrate Incrementally

You can start by changing module boundaries before splitting services. Avoid big-bang rewrites and clarify owners during transitions.

### Step 8. Measure and Adjust

Track lead time, blocked time, coupled changes, change failure rate, SLOs, and team feedback. Adjust boundaries if outcomes fall short.

## 20. Change Coupling: Parts Often Edited Together

A useful signal is **co-change**: do two modules/services often appear in the same PR, issue, or deployment?

Hypothetical example:

| Module A | Module B | Co-occurrence rate in sample | Hint |
|---|---|---:|---|
| Checkout pricing | Checkout discounts | 70% | Likely same capability |
| Checkout | Payment API | 12% | Contract may be relatively stable |
| Catalog | Notification | 3% | Likely independent |
| Inventory | Fulfillment schedule | 55% | Inspect ownership and data boundaries |

Rates are illustrative only. High co-change does not automatically prove code must be merged: it might stem from a temporary migration or coupling currently being fixed. Combine change history with domain semantics, incidents, and actual communication.

### 20.1. Information Sources You Can Use

- Git/PRs: which modules frequently change together?
- Issue tracker: which tickets are blocked by other teams?
- CI/CD: which services commonly deploy in the same wave?
- Tracing: do synchronous calls have too many hops?
- Postmortems: how many teams did incidents have to involve?
- Domain workshops: which context do terms and rules belong to?
- Team interviews: what bottlenecks do not appear on dashboards?

Metrics must be placed in context; never use them to blame individuals.

## 21. Metrics for Evaluating Effectiveness

| Category | Metric | Question |
|---|---|---|
| Delivery | Lead time for change | How long does it take from code to production? |
| Delivery | Deployment frequency | Can each capability ship independently? |
| Reliability | Change failure rate | Do changes cause incidents? |
| Reliability | Time to restore | How long does it take to recover after a failure? |
| Coordination | Blocked/waiting time | Waiting on whom and why? |
| Coordination | Cross-team dependency tickets | How often must work be handed off? |
| Architecture | Co-change/release coupling | Are deployments truly independent? |
| Operations | Incident handoffs | Who takes final accountability? |
| Team experience | Cognitive load, onboarding time | Does the team understand and operate its scope? |
| Product | User outcome, SLO | Are users receiving reliable value? |

The first four delivery/reliability metrics typically correspond to DORA measurements. Never treat deployment frequency, PR count, or Microservice count alone as vanity targets. A stable service that rarely changes can be completely healthy.

### 21.1. Interpreting Results Responsibly

After reorganization, falling lead time alongside a sharp rise in change failure rate may indicate autonomy without guardrails. Conversely, fewer incidents while every change waits for a review board may reflect one-sided over-optimization. Evaluate both value delivery capability **and** reliability.

## 22. Release Coordination and API Evolution

Microservices bring value when parts can deploy independently **within compatible contracts**.

A release train forcing services A/B/C to deploy at the same hour may stem from unstable contracts, shared DBs, or organizational process:

~~~text
Before:
A v2 + B v2 + C v2 must release together

After:
A v2 compatible with B v1/v2
B v2 compatible with C v1/v2

=> Can roll out each service per matrix
~~~

To reduce mandatory coordination:

1. Publish provider/consumer owners for APIs and events.
2. Preserve backward compatibility during transition windows.
3. Use consumer-driven contract tests where appropriate.
4. Migrate databases via Expand–Migrate–Contract.
5. Use feature flags and canaries if they help limit blast radius.
6. Maintain clear rollbacks/runbooks and measure actual running versions.
7. Provide self-service CI/CD so routine releases need no tickets.

Breaking changes, critical transactions, and incidents still require intentional collaboration.

## 23. Event-Driven Communication and Organizational Coupling

Async messaging can reduce temporal coupling:

~~~text
Order Team:
OrderCreated ------> Event Broker
                        |
                        +----> Inventory consumer
                        +----> Notification consumer
                        +----> Analytics consumer
~~~

The producer does not need to synchronously call every consumer to finish a request. Consumers can process and deploy on their own cadence **provided the event contract is stable**.

However, async does not automatically erase coupling:

- Schemas still need owners and compatibility policies.
- Consumers must handle duplicates, retries, out-of-order messages, and eventual consistency.
- Business events must carry clear meaning, not be arbitrarily serialized DB objects.
- Broker outages can affect multiple teams.
- Workflows needing business consistency may require sagas/compensation.
- Lack of tracing makes dependencies hard to see.

Do not turn an event into a giant bag of fields to please every team. Contracts should reflect a business fact, not just table structure.

## 24. SLOs and Operational Accountability

If a team owns a service yet does not know its SLO, lacks dashboards, or does not know how to roll back, ownership may exist in name only.

Example:

| Team | Capability | Key SLIs/SLOs | Runbook |
|---|---|---|---|
| Checkout | Placing orders | Success rate, p95 checkout | Checkout Team |
| Payment | Transactions | Correctness, availability, latency | Payment + escalation |
| Fulfillment | Reservations | Reservation success, queue age | Fulfillment Team |
| Platform | Runtime | Deployment latency, pipeline reliability | Platform/SRE |

When failures cross services, an incident coordinator is needed; individual owners remain accountable for finding root causes and fixing their parts.

### 24.1. On-Call and Cognitive Capacity

“You build it, you run it” does not mean every team self-manages all infrastructure or works unlimited on-call shifts. Clearly separate domain behavior from platform operations, with escalation paths and docs. Avoid assigning too many services to a team without enough capacity for on-call and recovery.

## 25. Lightweight Yet Effective Governance

Autonomous teams still need shared standards for:

- Authentication, authorization, and sensitive data.
- Schema/API versioning, deprecation, and contract tests.
- Logging, metrics, tracing, and correlation IDs.
- Artifact provenance, dependency scanning, and supply chain.
- Timeouts, retries, idempotency, and circuit breakers.
- Data ownership, retention, backups, and disaster recovery.
- Risk-based security reviews.
- Paved-road service templates and runtime policies.

Implement repetitive rules through **documentation, templates, and automated guardrails**. Major architectural decisions can use ADRs and cross-team reviews, without requiring a board to approve every compliant minor change.

### 25.1. Example Architecture Decision Record

~~~markdown
# ADR-012: Checkout owns cart pricing policy

## Context
Discounts and checkout totals frequently change together.
A shared database table causes synchronized releases.

## Decision
Checkout owns the cart pricing model.
Payment receives the payable amount and currency via API.
Do not embed the Promotion domain inside Payment.

## Consequences
Checkout is accountable for pricing policies.
Payment maintains the payment contract and idempotency.
Migration is needed to eliminate the shared table.
~~~

This is an illustrative decision. The goal of an ADR is to capture context, rationale, options, and consequences for teams, not merely describe code.

## 26. Anti-Patterns During Reorganization

| Anti-pattern | Consequence | Adjustment |
|---|---|---|
| Change org chart while keeping central deploy tickets | Waiting time does not drop | Platform self-service + policies |
| Split services by current managers | Distorted domain boundaries | Design from business capabilities and change patterns |
| One team owns dozens of services across diverse stacks | Cognitive overload | Merge modules, reduce tool diversity, platform support |
| Teams rebuild their own CI/CD | Waste and security drift | Platform product with paved road |
| Ownerless shared database | Coupled migrations | Data ownership and separation roadmap |
| Every tiny change needs three-team review | High lead time | Contracts + automated guardrails |
| Every team autonomous without standards | Lack of compatibility and security | Shared policies with automation |
| Transfer ownership without a handover phase | Nobody responds to incidents | Runbooks, shadowing, and cutover date |
| Split too many Microservices with small teams | Sprawl, difficult on-call | Modular monolith where appropriate |
| Collaboration with no end point | Constant meeting waits | Stabilize contract, move to X-as-a-Service |

### 26.1. Ownership Disputes

When two teams both claim ownership or neither claims it, ask:

- Who understands and changes the business rules most frequently?
- Who owns the data and transaction boundaries?
- Who can guarantee the SLO and handle incidents?
- Whom do consumers need a stable contract from?
- Can we pick one primary owner and a contribution model for other teams?
- Does that team have the cognitive capacity to accept responsibility?

Ownership does not necessarily belong to the team that wrote the first code; it should follow decision authority and long-term lifecycle viability.

## 27. Practice Exercise A: Auditing the Checkout Flow

**Context:** Web, Backend, DBA, QA, and SRE are five independent teams. Adding a payment method typically takes two weeks, of which coding is only three days. Releases happen once a week.

**Tasks:**

1. Draw the communication graph for the feature workflow.
2. Draw the dependency graph Web → Checkout → Payment → Database.
3. Record wait times at each handoff and which approvals are genuinely necessary.
4. Propose ownership aligned to Checkout and Payment capabilities.
5. Define the API contract, error semantics, idempotency, and consumer tests.
6. Identify actions that can move into platform self-service.
7. Note changes that still need Security/DBA collaboration.
8. Establish baselines for lead time, blocked time, change failure, and SLOs.
9. Propose a small experiment before restructuring the whole organization.

**Takeaway:** If shared schemas and manual releases persist, renaming teams alone will not change release capability.

## 28. Practice Exercise B: Choosing Team Topologies

**Context:** A SaaS system has 30 services. Product teams wait on Infrastructure to deploy and view logs. A specialist team builds fraud detection models; checkout teams need risk scores without needing to understand the algorithms.

**Options to consider:**

- Onboarding, Checkout, and Fulfillment streams can be stream-aligned teams.
- Platform provides deploys, runtime, logs, and secrets via self-service.
- Fraud Detection is a complicated-subsystem team if algorithmic depth justifies it.
- Enabling helps other teams adopt tracing, security practices, and contract testing.
- Checkout and Fraud collaborate to discover the API, then shift to X-as-a-Service once the contract stabilizes.

**Questions:**

1. Which capabilities should be platform products?
2. Is a synchronous Fraud API or async event better suited to latency and risk?
3. Who is accountable when fraud scoring times out and checkout needs a response?
4. Must the Checkout Team own only a single service?
5. How do you lower cognitive load while preserving debuggability?
6. When can a collaboration phase end?

## 29. Practice Exercise C: Investigating Change Coupling

Suppose across 100 pull requests:

- 55 PRs change Checkout and Discount modules together.
- 10 PRs change Checkout and Payment contracts.
- 3 PRs change Catalog and Notification.
- 25 PRs require the release team even though only one service changed.

Tasks:

1. Analyze whether Checkout–Discount share a bounded context or owner.
2. Check whether Checkout–Payment has backward-compatible contracts.
3. Find why 25 PRs had to wait on the release team.
4. Propose small interventions such as self-service, contract tests, or merging modules.
5. Pick before/after metrics and test over a few release cycles.
6. Explain why high co-change alone does not automatically dictate merging code.

Numbers are hypothetical for the exercise, not real-world benchmarks.

## 30. Architecture and Organization Review Checklist

### Business Boundaries

- [ ] Primary value streams and bounded contexts are documented.
- [ ] Each context has a clear data model, language, and owner.
- [ ] Microservices are not split solely to match an org chart.
- [ ] Modules that change together have been analyzed.
- [ ] Shared databases/schemas have owners and migration policies.
- [ ] Inter-context contracts have versioning and compatibility tests.

### Organization and Interactions

- [ ] There is a map of teams and mandatory handoffs for a typical change.
- [ ] Teams know when collaboration, X-as-a-Service, and facilitating fit.
- [ ] Routine operations have self-service within guardrails.
- [ ] Platform has not become a manual approval gate.
- [ ] Enabling transfers skills rather than keeping permanent dependency.
- [ ] Cognitive load and on-call burden are weighed before assigning more services.
- [ ] Ownership of code, contracts, data, SLOs, and incidents is clear.
- [ ] Handover plans exist when team boundaries shift.

### Architecture and Operations

- [ ] Services can deploy independently within published contracts.
- [ ] Breaking changes have transition plans and suitable rollouts.
- [ ] Distributed tracing and runbooks exist to handle cross-service incidents.
- [ ] Shared domain libraries do not force unnecessary synchronized deploys.
- [ ] Shared standards exist for security, observability, and resilience.
- [ ] Major architectural decisions are documented via ADRs or an equivalent mechanism.

### Measuring Effectiveness

- [ ] Baselines exist for lead time and blocked time.
- [ ] Data exists on co-change, co-deploy, and dependency tickets.
- [ ] Change failure rate, restore time, and SLOs are tracked.
- [ ] Qualitative feedback is gathered from practitioners.
- [ ] Service count, PR count, or deployment frequency alone are not used as quality measures.
- [ ] After organizational changes, review checkpoints are scheduled to adjust boundaries.

## 31. Conclusion

**Organizational communication structure and software architecture influence each other.** Conway's Law reminds us that communication and decision paths among people leave footprints in modules, APIs, and dependencies. In Microservices, this is not merely theoretical: when a small change must pass through multiple teams, shared schemas, and common release windows, the architecture can hardly deliver independent deployability despite having many services.

The right approach is to **design domain boundaries, team ownership, contracts, and platform capabilities together**. The Inverse Conway Maneuver helps reorient the organization to support the desired architecture. Team Topologies offers team types and interaction modes to balance flow, specialization, and cognitive load. Do not apply it mechanically or split teams smaller than real operational capacity allows.

Start from evidence: **value stream → communication graph → dependency graph → bounded contexts → ownership and self-service platform → measure speed of change, reliability, and team experience**. When human and technical boundaries align, teams can innovate faster while preserving the accountability, contracts, and quality of the whole system.
