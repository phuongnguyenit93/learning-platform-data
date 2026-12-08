# Making Context-Driven Architectural Decisions Instead of Following Trends

## 1. Why Is This a Core Architectural Skill?

An architectural decision is a choice that significantly impacts **system structure, quality attributes, cost of change, or how teams develop and operate software**. Examples include choosing a modular monolith versus microservices; synchronous versus asynchronous communication; relational versus document data storage; deploying on virtual machines, containers, or managed platforms; and drawing module boundaries by business domain versus technical layer.

These decisions typically have multiple options that **all work**, yet each trades certain benefits for certain costs. Therefore, the designer's goal is not finding the "most modern" or "universally best" technology, but choosing the option **best aligned with the problem, constraints, risk profile, and execution capacity at the time of decision**.

For example, a six-person team building an experimental product to launch in three months can benefit greatly from a **modular monolith** with clear business boundaries. An organization with dozens of teams, multiple geographic regions, and independent deployment needs has stronger motivation for separate services. Both can be right in their respective contexts.

**Core principle:** Start from *what the system must achieve* and *what the team can genuinely operate*, then select the architectural shape. Technology trends are a source of ideas and hypotheses to test, not proof in themselves.

### How Do Architectural Decisions Differ from Routine Library Choices?

A minor change like swapping a string-processing library can be isolated and reverted easily. By contrast, moving from a unified database to per-service databases impacts transactions, data synchronization, query capabilities, security, and release processes. A practical distinction is to ask:

- Does the decision alter **responsibility boundaries, data ownership, or inter-part contracts**?
- Does it affect attributes like **reliability, latency, scalability, security, or maintainability**?
- If wrong, does reversing it cost substantial time, data, money, or cross-team coordination?
- Does it create long-term lock-in to a vendor, protocol, platform, or data model?

Not every decision warrants a heavy review board. The depth of analysis should be **proportional to the cost of being wrong**.

## 2. What Does "Context-Driven" Information Gathering Mean?

Context is more than requests per second. It encompasses business goals, domain characteristics, constraints, team organization, and actual operational capability.

| Perspective | Questions to answer | Impact on decision |
| --- | --- | --- |
| Business goals | Need fast launch, lower cost, meeting SLAs, market expansion, or faster releases? | Defines priority criteria |
| Business domain | Which parts change frequently? Which data must be immediately consistent? | Suggests module/service boundaries |
| Load and usage behavior | Average/peak traffic, user count, data size, read/write patterns? | Guides scaling, caching, storage |
| Quality of service | Acceptable latency, error rates, recovery time, data loss tolerance? | Guides redundancy, timeouts, recovery |
| Security and compliance | Sensitive data, data residency, auditing, authorization, regulatory mandates? | Sets mandatory constraints |
| Organization | How many teams, who owns what, what is on-call experience? | Determines coordination cost and autonomy |
| Existing technology | Codebase, data, APIs, deployment, observability, and available skills? | Determines transition cost |
| Timeline and budget | When is go-live? How much staffing, budget, and time exist for migration? | Eliminates unfeasible options |

A sound solution satisfies **current requirements** while remaining adaptable to evidence-backed future change. Avoid turning every "someday we might need this" forecast into a present-day constraint.

### 2.1. Distinguishing Facts, Assumptions, and Wishes

During discussions, record the source and confidence level of information:

- **Measured facts:** over the past 30 days, order-creation p95 latency was 180 ms; measured error rate was 0.2%. (Figures are illustrative examples.)
- **Confirmed requirements:** the payment flow must prevent duplicate charges for the same business transaction.
- **Assumptions:** order volume may increase 5x during promotions; requires load tests or campaign metrics to verify.
- **Wishes:** "we want event sourcing to make the system more modern" cannot stand on its own as a quality requirement.

Explicitly noting unknowns keeps the team from building complex architecture just to defend an unproven assumption.

### 2.2. Separating Functional Requirements from Quality Attributes

Functional requirements describe **what the system does**: create orders, reserve stock, process payments, send notifications. Quality attributes describe **how well or under what conditions the system must do it**: speed, availability, security, recoverability, scalability, modifiability, testability.

Two systems with identical order-creation features may require vastly different architectures if one handles a few hundred orders/day while the other serves flash sales with massive traffic spikes. Yet high traffic alone still does not prove microservices are necessary: query optimization, caching, read-workload separation, or scaling a single application may suffice.

## 3. Turning Vague Goals into Verifiable Scenarios

Statements like "the system must be fast, stable, and easy to scale" are difficult to use when comparing options. Express them as **quality attribute scenarios**: stimulus/actor, situation, affected component, expected response, and measurement.

Example:

| Attribute | Concrete scenario | Verification method |
|---|---|---|
| Performance | When 2,000 users place orders concurrently during a campaign, the order-creation API must return an acknowledgment within 500 ms at p95 | Load testing with realistic data and request mixes |
| Reliability | When the payment provider times out, the system must not double-charge and order state must be reconciled | Fault-injection tests, idempotency and reconciliation checks |
| Availability | If the product recommendation service fails, browsing products and placing orders continue working | Dependency disconnection tests and behavior observation |
| Modifiability | Adding a new shipping-fee calculation rule requires no edits to payment code | Track code-change touchpoints and contract tests |
| Recoverability | After an infrastructure outage, services return within approved RTO with data loss within RPO | Restore/failover drills on test data |
| Security | Customer support staff view only permitted order fields, never payment tokens | Authorization tests and audit-log inspection |

Numbers in this table are **learning-scenario assumptions**, not universal defaults. In real projects, stakeholders must agree on targets, measurement methods, and the cost of achieving them.

**RTO (Recovery Time Objective)** is the target recovery duration after an outage; **RPO (Recovery Point Objective)** is the maximum acceptable data loss measured in time. **p95 latency** is the threshold at or below which 95% of measurements fall, though the measurement window and test load must be specified.

Once requirements are measurable, the team can ask: does a modular monolith meet them? Is the current DBMS sufficient? Where are queues, caches, replication, background jobs, or a dedicated service actually needed?

## 4. Classifying Constraints: Non-Negotiables vs. Trade-Offs

Hard constraints are rules **every candidate option must satisfy**. Examples: customer data must stay within permitted regions; encrypted connections and audit trails are mandatory; integration with an existing core system must use an approved protocol; regulatory deadlines cannot slip.

Soft constraints can be optimized or traded off: monthly cloud spend, engineer onboarding speed, maintainability, release speed, or acceptable vendor lock-in.

Never use weighted scoring to "compensate" for a hard constraint violation. An option with great performance that violates legal compliance must be disqualified or redesigned **before** comparing total scores.

### Classification Examples

| Requirement | Type | Handling |
|---|---|---|
| Sensitive payment data must meet approved compliance and access standards | Hard | Design and verify compliance upfront |
| Operational budget should stay under 40 million VND/month | Soft or hard depending on commitment | Confirm with budget owner; calculate total cost |
| Want Kubernetes to make hiring easier | Assumption needing evidence | Check team skills, operational cost, and deployment needs |
| Product must launch on a contractually fixed date | Hard schedule constraint | Reject options that cannot be prepared and safely run on time |
| Desire independent team deployments | Quality goal | Measure release frequency, coupling, and coordination needs |

Lock this classification with authorities across product, operations, security, and finance; architects must not unilaterally turn personal tech preferences into non-negotiable rules.

## 5. Evidence-Based Architectural Decision Process

A lightweight yet structured process can follow nine steps:

1. **Frame the decision:** define scope and a concrete question, e.g., "for the next 12 months, should the ordering flow stay in a modular monolith or be split into independent services?".
2. **Confirm goals and stakeholders:** prioritize customer experience, release speed, data safety, cost, and operational accountability.
3. **Gather context:** measured load, transaction characteristics, business boundaries, team topology, existing platform, deadlines.
4. **Lock mandatory constraints and measurable criteria:** eliminate options violating hard constraints; write quality attribute scenarios.
5. **Generate genuinely distinct options:** include a simple option deployable immediately; do not merely list trending tech stacks.
6. **Compare trade-offs and TCO:** include build, operations, training, incidents, data migration, and reversibility.
7. **Validate riskiest assumptions:** prototypes, load tests, failure tests, contract tests, cost models, or timeboxed technical spikes.
8. **Record the decision via an ADR:** context, options, rationale, consequences, status, decision makers, and review triggers.
9. **Monitor reality and adjust:** establish verifiable indicators; revisit when context shifts or assumptions are disproven.

~~~mermaid
flowchart TD
    A["Business Needs and Goals"] --> B["Context, Facts, Constraints"]
    B --> C["Measurable Quality Scenarios"]
    C --> D["Feasible Options"]
    D --> E{"Meets Hard Constraints?"}
    E -- "No" --> F["Reject or Redesign"]
    E -- "Yes" --> G["Compare Trade-offs, Risks, Costs"]
    G --> H["Validate Key Assumptions"]
    H --> I["Record ADR and Implement"]
    I --> J["Measure Outcomes and Revisit on Signals"]
~~~

Not every project needs multi-tiered review boards. For small decisions, a brief ADR and one test suffice. For hard-to-reverse decisions affecting multiple teams or critical data, require stronger evidence, clear owners, and formal review.

## 6. Evaluating Trade-Offs: What Each Choice Solves and What It Introduces

A **trade-off** is accepting the loss of some qualities to achieve higher-priority ones. No model delivers every attribute simultaneously at zero cost.

| Option | Benefits when fitting | Costs or risks to factor in |
| --- | --- | --- |
| Monolith | Simple deployment, fast internal calls, convenient single-DB transactions | Without boundaries, couples easily; app-wide changes affect one another |
| Modular monolith | Clear business boundaries, single-app operations, easier refactoring than tangled code | Typically deploys/scales as one app; requires module discipline |
| Microservices | Independent service releases and scaling, suits multiple teams with clear ownership | Network failures, distributed consistency, complex observability, CI/CD, security, on-call |
| Synchronous REST/gRPC | Straightforward request-response; fits operations needing immediate answers | Runtime dependency on downstream latency and availability |
| Asynchronous events/messages | Decouples processing timing, absorbs traffic spikes, supports long flows | Retries, duplicates, ordering, eventual consistency, dead-letter handling, debugging |
| Relational SQL | Strong transactions, data constraints, flexible querying | Requires schema/index design, migrations; scaling depends on workload shape |
| Document NoSQL | Flexible for evolving aggregates/documents, suits specific access patterns | Does not auto-solve all scaling problems; joins, transactions, queries depend on engine |
| Managed service | Reduces infrastructure toil and speeds up deployment | Usage-based pricing, vendor limits, data residency, lock-in, platform control |
| Self-hosted | Full configuration and lifecycle control, suits specialized requirements | Requires expertise, on-call, backups, security patching, recovery drills |

An option can be very effective in a **narrow scope**. For instance, using a queue to send post-order emails helps even while the rest of the product remains a modular monolith. There is no need to convert the entire system to an event-driven architecture to solve a single async need.

### 6.1. How to Read a Trade-Off Properly

If someone proposes "microservices enable independent scaling," keep asking:

- Which exact component actually needs to scale along a different load curve?
- Is the current bottleneck application CPU, database queries, transaction locks, or external APIs?
- Will splitting processes relieve that bottleneck, or simply add network hops?
- Can teams actually release independently, or must releases coordinate due to data and API coupling?
- How much will costs rise for tracing, deployments, on-call, security, and disaster recovery?

If "independent scaling" does not solve the identified bottleneck, that argument alone cannot justify a major architectural shift.

### 6.2. Do Not Optimize Every Attribute Simultaneously

Teams usually have to prioritize. For example, 90 days before launch: **transaction reliability and time-to-market** may outweigh independently deploying 20 services. On a mature platform with many teams releasing dozens of times daily, coordination overhead may become the top risk.

Making priorities explicit explains why two projects using the same Java/Spring Boot stack and similar load can legitimately choose different architectures.

## 7. Comparison Tool: Weighted Decision Matrix

A weighted matrix clarifies discussions. It is **not a mathematical proof of the right option**, since weights and scores still reflect subjective judgment. However, it forces teams to surface criteria, priorities, and debatable assumptions.

Suppose a team of a few engineers builds an e-commerce platform aiming for an early stable release without a dedicated distributed-systems ops team. Illustrative priorities:

| Criterion | Weight | Monolith | Modular monolith | Microservices |
| --- | ---: | ---: | ---: | ---: |
| Time to launch | 25% | 5 | 4 | 2 |
| Operational simplicity | 20% | 5 | 5 | 2 |
| Code isolation of business changes | 25% | 2 | 5 | 5 |
| Independent deployment | 15% | 1 | 2 | 5 |
| Per-component scaling | 10% | 2 | 3 | 5 |
| Cross-function consistent transactions | 5% | 5 | 4 | 2 |
| **Weighted total score** | **100%** | **3.35/5** | **4.05/5** | **3.50/5** |

Each score is a hypothetical rating from **1 = poor fit** to **5 = strong fit** in the stated context. Formula:

~~~text
Option score = Σ(criterion weight × option rating)
Modular monolith example:
0.25×4 + 0.20×5 + 0.25×5 + 0.15×2 + 0.10×3 + 0.05×4
= 4.05 / 5
~~~

In this example, modular monolith leads by keeping operations simple while enforcing solid code boundaries. That **does not mean modular monolith always wins**. Shifting weights to prioritize independent deployment and per-capability scaling changes the ranking. If an option violates a hard constraint, never allow a high total score to make it win.

### 7.1. Caveats to Remember When Scoring

- **Do not score unmeasurable criteria:** "modern" and "popular" do not express business value.
- **Avoid double-counting the same benefit:** "team autonomy" and "independent deployment" can overlap heavily; define distinctions clearly.
- **Do not treat a 0.1-point margin as definitive proof:** scores structure conversation, not high-precision statistics.
- **Run sensitivity checks:** when varying weights within reasonable ranges, does the winning decision hold?
- **Disqualify hard-constraint violations before scoring:** never trade regulatory compliance for performance points.
- **Record scorers and supporting evidence:** prevent seemingly objective numbers that lack backing.

Good choices also retain an **exit path**: for example, organizing modules by bounded context early so services can be extracted later if a concrete independence need emerges.

## 8. End-to-End Example: Selecting Architecture for an Ordering Platform

### 8.1. Assumed Context

A business is building a retail platform with catalog, cart, orders, inventory, payments, and notifications. The team has six backend engineers and no dedicated SRE. Launch is in 12 weeks. Current load is low, though promotions may bring spikes. Payment and stock-reservation transactions must handle retries safely. The team plans weekly feature additions.

These details are **illustrative lesson assumptions**. Before a real project, measure load, confirm deadlines, and clarify operational ownership.

### 8.2. Three Options

**A — Loosely bounded monolith:** one Spring Boot application with `controller/service/repository` packages, one database, one pipeline. Fast initial setup, but prone to tangled dependencies as business rules grow.

**B — Business-aligned modular monolith:** one Spring Boot application with `catalog`, `order`, `inventory`, and `payment` modules; each keeps its own rules, internal APIs, and data as far as possible. Modules share a deployment, yet enforce dependency rules and contract tests. Cross-module transactions are used only where genuinely needed with clear ownership. Notifications can use background jobs/outbox.

**C — Microservices from day one:** multiple Spring Boot apps, dedicated databases/APIs, broker/gateway, per-service pipelines, distributed tracing, retries, idempotency, and incident processes. Offers independent release potential, but adds substantial work to a tight deadline.

### 8.3. Reasoned Decision

In this context, the team **can choose B: modular monolith** for the initial stage. Rationale: lowers infrastructure and coordination costs, supports local transactions, and builds domain boundaries to prevent hidden coupling. Key notes:

- Do not treat "monolith is lighter" as dogma; measure actual latency, throughput, and stability.
- Naming packages by domain alone does not guarantee module independence; restrict cross-table access, define public interfaces, and enforce dependency checks.
- Payment must still handle duplicate requests; business consistency requires careful design even within one process.
- If emails or search index updates are background tasks, internal queues/outbox may suffice without splitting every task into a service.
- When a module needs independent releases/scaling, the team has a clean seam to consider extracting it behind a stable contract.

### 8.4. When to Revisit?

Signals that could alter the decision:

- Catalog or Search requires scaling very differently from Order, with bottlenecks confirmed by profiling and metrics.
- Multiple teams hold distinct ownership, release frequently, and are blocked by a shared deployment.
- Build, test, and release times exceed team tolerances despite pipeline and module improvements.
- A module's data boundaries and contracts have stabilized, and extraction risks are quantified.
- Operations capacity is sufficient for observability, incident response, and independent deployment.

**Triggers must tie to real problems**, not arbitrary milestones like "must move to microservices at 10,000 users." Two systems with identical user counts can have drastically different load shapes, complexity, and reliability needs.

## 9. Contrasting Scenario: When Extracting Services Adds Clear Value

Consider a larger platform: multiple independent teams develop payments, search, media processing, and reconciliation; each team has distinct release schedules and operational demands. Search receives far more queries than order updates. Media processing demands heavy CPU or GPU. Payments carry strict security standards and dedicated audit logs.

In this scenario, **microservices can be a strong choice** along boundaries proven to be independent. Search can scale and index on its own schedule; Media Service processes batches asynchronously; Payment Service shrinks its access surface and enforces strict policies.

However, do not conclude that **every** domain must become a service. Areas that co-evolve, share tight transactions, and belong to one team can remain inside a modular monolith. Hybrid architectures are valid when boundaries and operational costs are clearly managed.

### Why Does Team Topology Shape Architecture?

Every service is a long-term commitment: builds, deploys, migrations, logs, alerts, security, and on-call. Without genuine team ownership, a central team ends up maintaining everything, erasing much of microservices' "autonomy" benefit.

Conversely, if teams modify the same monolith regularly with strong module governance, they can stay productive without distributing the runtime. Evaluate **actual coordination costs** alongside technical topology.

## 10. Choose Boundaries Before Choosing Technology

Good boundaries group rules that change together and minimize unnecessary dependencies. When analyzing domains, ask:

- Which capabilities deliver independent business value?
- Which terms and invariants stay consistent only within a **bounded context**?
- Who owns the data? Who has write authority? Who only reads projections/replicas?
- Do components historically change together or independently across feature requests?
- If split, how many network calls and compensating steps would a single use case require?
- Is there a contract stable enough that consumers are not forced to upgrade simultaneously?

A bounded context is a helpful guide for module/service boundaries, **not a mandate that every context equals one microservice**. Boundary sizing also depends on transactions, operability, and organizational ownership.

For example, splitting `Product`, `ProductPrice`, and `ProductImage` tables into three separate services usually turns displaying a product into a chained call sequence. If all three co-evolve and share invariants, a larger boundary is more appropriate.

## 11. Evaluate Data and Consistency Before Distributing

Moving from one app and one database to multiple services/databases can turn one business transaction into a sequence of local transactions. Before deciding, map the **data flow** and ask what happens when a step fails.

Example:

~~~text
Create Order -> Reserve Stock -> Send Payment Request -> Confirm Order
                                    |
                                    +-- timeout / duplicate callback / slow processing
~~~

In a monolith, several steps can sit inside a local transaction; however, external actions like provider payments still cannot roll back via SQL. In microservices, teams must also handle network failures and intermediate cross-service states.

Relevant techniques include:

- **Idempotency key:** prevents the same business request from creating duplicate side effects on retries.
- **Transactional outbox:** writes outgoing events and data changes in the same local transaction.
- **Saga:** coordinates multiple local transactions and compensating actions.
- **Reconciliation:** periodically compares states across sources to detect and repair drift.
- **Read model or cache:** serves aggregated queries without touching another service's internal database.
- **Schema versioning:** protects consumers when message and API structures evolve.

These are **real design costs**, not just "adding a library." Nor should distributed techniques be used where a simple local transaction already satisfies the requirement cleanly.

## 12. Validate via Small Targeted Experiments

Theoretical debates rarely settle questions like "can this database handle the load?" or "can the team deploy each service independently?". Pick the **highest-risk assumption** and run a clearly scoped spike/prototype.

Example experiment:

**Hypothesis:** "A single application with our current relational database can meet 500 ms p95 under projected campaign load; extracting Order into a separate service is not yet required."

**Scope:** build a representative dataset; simulate read/write mixes, concurrent users, and key transactional flows; configure connections and metrics like production; timebox the test.

**Outputs to collect:** p50/p95/p99 latency, throughput, error rate, lock waits, database CPU/I/O, connection counts, and resource saturation. Record results across load tiers, not just one comfortable level.

**Decision criteria:** if targets are met with healthy headroom and viable optimization/scaling paths, prefer keeping the simpler architecture. If missed, pinpoint the bottleneck and compare fixes: indexing, query design, caching, background work, read replicas, or sensible boundary extraction.

**Caveat:** a prototype does not fully replicate production. Results depend on data shape, network latency, configuration, request mixes, and background load. Document experimental limitations before deciding.

### 12.1. Matching Tests to Unresolved Risks

| Unresolved risk | Appropriate test |
| --- | --- |
| System fails to meet load targets | Load/stress testing with representative data, profiling |
| Dependency outages cause cascading failures | Fault injection: timeouts, disconnects, retries, queue lag |
| Inter-service contracts break easily | Consumer-driven contract tests, backward-compatibility tests |
| Difficult data migrations | Rehearsal on anonymized snapshots and rollback timing |
| Cloud costs exceed budget | Usage modeling under projected traffic and growth scenarios |
| Team lacks operational readiness | Rehearsals for deploys, rollbacks, alert handling, and restores |
| Solution causes lock-in | Estimate data-export costs, API replacement, alternative runs |
| Data loss during outages | Backup/restore and failover drills verifying RPO/RTO |

A good experiment answers **one question that shifts the decision**; avoid building massive proofs of concept without explicit success criteria.

## 13. Recording Decisions with Architecture Decision Records (ADRs)

An **ADR** is a concise record explaining **what was chosen, why, in what context, and what consequences were accepted**. ADRs help newcomers understand architectural rationale, anchor debates in evidence, and avoid re-litigating settled decisions when context has not changed.

Minimal template:

~~~markdown
# ADR-00X: <Decision Title>

Status: Proposed | Accepted | Superseded | Deprecated
Date: <YYYY-MM-DD>
Participants / Decision Makers: <roles or team names>

## Context
Business needs, facts, assumptions, constraints,
quality goals, and unknowns.

## Options
- A: Benefits, costs, risks
- B: Benefits, costs, risks
- C: Benefits, costs, risks

## Decision
Chosen option, scope of applicability, rationale.

## Consequences
Gains, trade-offs, operational costs,
new dependencies, and follow-up work.

## Evidence
Metrics, prototypes, load tests, security reviews,
and unverified assumptions.

## Review Conditions
Signals, thresholds, or context shifts triggering a review.
~~~

### 13.1. Usable Short ADR Example

~~~markdown
# ADR-007: Use a modular monolith for the initial ordering flow

Status: Accepted (illustrative example)
Context: 6 backend engineers; launch in 12 weeks;
no dedicated SRE; load has not proven a need for separate scaling.
Transaction reliability and release speed are top priorities.

Options:
1. Monolith without clear module boundaries.
2. Modular monolith across Catalog/Order/Inventory/Payment.
3. Extract microservices from day one.

Decision: Choose (2).
- Each module's public interfaces are explicitly defined.
- No direct access to tables owned by another module
  once data boundaries are agreed.
- Enforce inter-module dependencies and contracts in CI.
- Payments use idempotency; background jobs include
  retries and status tracking.

Positive consequences: Fewer operational components; straightforward
local transaction testing; clean boundaries for long-term evolution.

Accepted consequences: Shared application deployment;
no independent per-module scaling in the initial stage.

Revisit when: data proves a module needs dedicated scaling,
shared releases create a quantified bottleneck, or multiple
teams gain capacity to operate independent services.
~~~

In real systems, link to metrics, tickets, or test reports. An ADR does not need to document every class or replace detailed design specs. When a decision changes, write a new ADR and mark the old one superseded to preserve historical reasoning.

## 14. Do Not Turn ADRs into Rubber-Stamp Paperwork

A good ADR lets readers answer:

- What **specific problem** does this decision solve?
- Why were alternatives **unsuitable for the current context**, despite their merits?
- Which assumptions, if proven false, require revisiting the decision?
- Who is accountable for measuring outcomes and transition costs?
- What constitutes sufficient evidence to consider changing, avoiding both inertia and constant tech churn?

Avoid ADRs that simply say "Choose Kafka because it scales" or "Choose microservices because cloud native" without discussing event volume, latency, durability needs, operational skills, simpler options, and network risks.

Likewise, avoid writing ADRs after everything is already built merely to rationalize a preference. Write a **Proposed** ADR before running a proof of concept and update its status once evidence arrives.

## 15. Countering Technology Biases in Discussions

Teams are easily swayed by recent experiences, popular blog posts, shiny new tools, or resume optimization. These biases do not mean a proposed technology is bad; they simply mean **it must be verified against criteria independent of the technology's reputation**.

| Bias | Symptom | Mitigation |
| --- | --- | --- |
| Popularity bias | "Big tech companies use it, so we should too" | Compare actual load, org scale, and constraints |
| Recency bias | Just read an article on event sourcing and propose it for every domain | Require concrete use cases and cost models |
| Confirmation bias | Seeking only benchmarks supporting a favorite choice | Seek disconfirming evidence and invite structured critique |
| Sunk cost | Keeping an old architecture solely due to years of prior investment | Compare future costs; do not treat past spend as future value |
| Premature optimization | Distributing upfront for millions of users that do not exist yet | Separate immediate needs from signal-driven extensibility |
| Resume-driven development | Choosing a stack to add buzzwords to resumes | Tie technology choices to SLOs, costs, and team capability |
| One-size-fits-all | "Every system must follow Clean Architecture/CQRS" | Scope patterns strictly to where they solve problems |

Useful critical-thinking questions:

1. If we strip away technology names, what is the **core problem** to solve?
2. Is there a simpler option that achieves the same goal at this stage?
3. What metrics would make us **change our minds**?
4. If we had to undo this in six months, what would the cost and risk be?
5. Which team will answer pages at night for this, and do they have the capability?

Architects have a duty to state the costs of their proposed option clearly, even when it is technically appealing.

## 16. Reversible vs. Hard-to-Reverse Decisions

Not all decisions demand equal upfront analysis. They divide roughly into two groups:

**Easy to reverse:** swapping a library behind a clean module interface; tuning autoscaling settings; adding a cache with clear invalidation; optimizing a single endpoint. You can run small trials, measure, and roll back.

**Hard to reverse:** choosing data partitioning and primary keys, splitting databases per service, adopting cloud platforms with proprietary managed APIs, publishing public APIs with many consumers, migrating large datasets, altering core transaction architectures.

For hard-to-reverse decisions, invest more heavily in option analysis, migration planning, compatibility, test data, and failure paths. For easily reversible decisions, **fast measured experimentation** often beats prolonged debate.

### 16.1. Designing to Defer Unnecessary Commitments

Deferring a decision that lacks sufficient data does not mean neglecting architecture. You can:

- Keep interfaces stable around volatile dependencies.
- Separate modules, restrict data access, and enforce dependency checks.
- Use safe schema migrations and backward-compatible contracts.
- Instrument load and costs early to know when change is warranted.
- Avoid building generic abstractions purely to hide imagined differences across platforms.

For example, before picking a message broker for a low-volume email flow, design an enqueue port and start with an appropriate worker/job queue. When throughput, durability, or multi-consumer needs truly appear, the team will have real data to select the next infrastructure tier.

## 17. Architectural Decision-Making Is a Loop, Not a One-Time Choice

Systems evolve alongside products and teams. An ADR accepted today can become ill-suited once its assumptions no longer hold. Avoid both **changing tech just because something new appeared** and **clinging to a design despite metrics proving it hinders the product**.

Monitor signals tied directly to decisions:

| Decision | Signals to monitor | Rationale |
| --- | --- | --- |
| Modular monolith | Lead time, build/test duration, co-change rate across modules | Detect coupling and shared-release overhead |
| Extract Search Service | Query latency, index freshness, CPU/I/O, dependency incidents | Verify dedicated scaling/ownership payoffs |
| Async communication | Queue depth, lag, duplicate handling, workflow completion time | Spot congestion and excessive eventual consistency lag |
| Caching | Cache hit rate, stale reads, memory usage, invalidation bugs | Evaluate effectiveness and stale-data risk |
| Managed database | Usage spend, restore duration, connection limits, failover | Verify fit as load scales |
| Multi-region | Failover duration, RPO/RTO, cross-region latency, cost | Confirm recovery targets are met |

Use **fitness functions**: automated checks ensuring the architecture preserves chosen attributes. For instance, failing builds if the Order module directly imports Inventory implementation classes; contract tests catching breaking API changes; or latency tests alerting when p95 exceeds agreed bounds. Fitness functions embed decisions into engineering workflows rather than leaving them in documents.

Not every fitness function can be automated: service ownership, incident readiness, and training costs also require qualitative assessment.

## 18. Relationship Between Architecture and Organization

Systems are built and operated by people. A sound technical diagram can fail if misaligned with team structure and release practices.

Check four dimensions:

**Ownership:** does every critical area have a person/team responsible for code, data, deployments, alerts, and incidents?

**Cognitive load:** how many services, brokers, gateways, dashboards, and tools must a new engineer understand to modify one use case?

**Coordination cost:** how many teams must approve, deploy, or edit contracts simultaneously for a typical change?

**Operational readiness:** do teams have sufficient CI/CD, rollbacks, logs, tracing, backups/restores, secret management, and incident runbooks?

Without distributed operational capability, microservices can slow velocity rather than accelerate it. Where ownership and business boundaries are clear and teams have strong engineering practices, a handful of independent services can deliver substantial value.

## 19. Evaluating Total Cost of Ownership Instead of Coding Cost Alone

The **Total Cost of Ownership (TCO)** of an option covers far more than initial feature development time. It includes:

- **Development costs:** builds, testing, code reviews, data migrations, and integration.
- **Operational costs:** compute, storage, networking, brokers, observability, backups, security, and on-call.
- **Cost of change:** updating contracts, coordinated deploys, refactoring, training, and paying down technical debt.
- **Incident costs:** downtime, data loss, investigation hours, business compensation, and customer impact.
- **Exit costs:** migrating data, replacing managed services, removing dependencies, or merging services back together.

A managed solution with higher usage fees than self-hosted software can still have lower TCO if it sharply cuts operational toil. Conversely, buying an oversized platform for small traffic creates fixed costs exceeding value. **Estimate by usage scenarios**, not list prices alone.

### 19.1. Scenario-Based Comparison

Examine at least three scenarios:

1. **Current:** known load, team size, and budget.
2. **Reasonable growth:** variations based on grounded forecasts, including peak spikes.
3. **Major incident or shift:** external dependency outages, sudden data surges, migrations, or regulatory changes.

If a solution is optimal only when aggressive growth assumptions come true, weigh probabilities, waiting costs, and incremental scalability paths.

## 20. Common Fallacies and How to Correct the Reasoning

**Fallacy 1: "Microservices are always more scalable than a monolith."**  
Systems are not bottlenecked solely by process count. Database locks, queries, cache misses, networking, or external APIs may be the primary constraint. Profile first, then fix the actual bottleneck.

**Fallacy 2: "Using event-driven architecture makes everything automatically consistent."**  
Messages can be duplicated, delayed, reordered, and stuck. You need idempotency, consistency models, retry policies, monitoring, and business reconciliation.

**Fallacy 3: "SQL is old, NoSQL is new."**  
Choose based on queries, transactions, data constraints, scaling patterns, operations, and skills. A well-designed relational database handles massive loads; a document database does not magically eliminate consistency problems.

**Fallacy 4: "Adding Kubernetes equals cloud native."**  
Orchestrators manage containers while adding operational and configuration overhead. For simple requirements, a managed deployment platform can be far more economical.

**Fallacy 5: "Clean Architecture solves every problem."**  
Principles isolating dependencies and business logic are valuable, yet layer/interface counts should match actual complexity. Unused abstractions make code harder to follow.

**Fallacy 6: "We must design completely for the next 10 years."**  
Most long-term forecasts carry high uncertainty. Protect hard-to-change boundaries and invariants, keep reversible choices flexible, and set signals for review.

**Fallacy 7: "One senior architect deciding alone is enough."**  
Architecture affects product, security, data, finance, and operations. Decisions require input from those bearing the consequences alongside clear decision authority—avoiding both autocracy and diffusion of responsibility.

**Fallacy 8: "Pick one architectural template for the entire company."**  
Shared templates promote consistency in security and observability, yet forcing every product into identical granularity, storage, and runtimes ignores differing needs.

## 21. Design Review Question Checklist

Teams can use these questions before approving a proposal:

1. **Problem:** What problem are users or the business facing? What metrics prove it?
2. **Goals:** Which quality attributes matter most and how are they measured?
3. **Constraints:** What is non-negotiable? Who confirmed it?
4. **Options:** Are there at least one simple option, one intermediate option, and the proposed option?
5. **Trade-offs:** What benefits are measurable, and what are the costs and operational impacts?
6. **Data:** Who owns the data, which invariants need transactions, and what states exist on failure?
7. **Failures:** What happens on dependency timeouts, duplicate requests, disconnects, or bad deploys?
8. **Teams:** Who builds, deploys, monitors, rolls back, and handles on-call?
9. **Evidence:** Which assumptions remain unverified, and what small experiment tests them?
10. **Adaptation:** When do we revisit, and what signals trigger changing the decision?
11. **Trail:** Where is the ADR stored, who approved it, and are consequences and alternatives clearly recorded?

If participants only debate technology names without answering these questions, the meeting is not yet a real architectural decision review.

## 22. Practice Exercises

### Exercise A — Choosing a Deployment Shape

A team of four developers is building an appointment-booking app for a few clinics, handling private data with a modest user base. The system needs strict authorization, change audit logs, guaranteed prevention of double-booked time slots, and an early launch.

Tasks:

1. List at least five facts to verify before deciding.
2. Write three concrete quality attribute scenarios covering security, schedule consistency, and response time.
3. Compare monolith, modular monolith, and microservices across at least five weighted criteria.
4. Propose an initial-stage option and explain conditions for changing direction.
5. Write a brief ADR including negative consequences to accept.

Key thought point: **preventing double-booked appointments** is a critical business invariant; splitting across multiple services can make enforcing it harder if poorly designed.

### Exercise B — Critiquing a Technology Proposal

An engineer says: "We should use event sourcing for all orders because it is modern, easy to audit, and scales well."

Ask about: actual audit requirements, access controls over event history, projection models, sensitive-data redaction needs, idempotency, migrations, retention, replay, operational skills, and simpler alternatives like an immutable audit log in a transactional database.

State **one scenario where event sourcing delivers clear value** and **one scenario where its costs exceed the need**, grounded in context.

### Exercise C — Changing Assumptions

In the e-commerce platform example, one year later:

- Five independent teams develop distinct capabilities.
- Search frequently requires independent scaling and has a complex indexing lifecycle.
- Shared releases cause substantial delays.
- The team now has CI/CD, observability, and on-call capabilities.

Update the weights, record the new facts, and decide whether to extract Search, Payment, or the entire system. Do not conclude "split everything" solely because several conditions changed.

## 23. Self-Check Questions

1. What is a context-driven architectural decision? Why is "big company X uses it" insufficient evidence?
2. Distinguish hard constraints, weighted criteria, and unverified assumptions with examples.
3. Turn the statement "the service must be reliable" into a scenario with stimulus, situation, response, and measurement.
4. Why must team ownership and on-call capacity be evaluated when choosing microservices?
5. When two options score closely in a matrix, what should be checked before finalizing?
6. Why does a payment transaction spanning multiple services typically require idempotency and reconciliation?
7. What must an ADR record so a newcomer understands the decision without asking the original designer?
8. Give one automated fitness function for module boundaries and one operational signal monitored manually.
9. Why must an option violating legal mandates never win via a high total score?
10. When should a technology decision be deferred, and when does deferral itself become a risk?

## 24. Conclusion

Context-driven architectural decision-making is the process of **turning real needs into verifiable criteria, comparing options using trade-offs and evidence, documenting choices alongside their consequences, and adjusting as facts evolve**.

A good design does not require many services, many patterns, many abstraction layers, or the newest tools. It must solve **the right problem, within current constraints, at an acceptable cost, and with a sensible path for change**. Choosing an architecture means choosing which difficulties the team is prepared to own; a model that fits today may need re-evaluation when product, load, and organization genuinely change.