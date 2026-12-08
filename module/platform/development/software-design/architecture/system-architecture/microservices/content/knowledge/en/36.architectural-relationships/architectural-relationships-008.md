# Distinguishing Architectural Decisions from Framework and Platform Choices

> **Field:** Software Design / Software Architecture / System Architecture / Microservices  
> **Knowledge Group:** Architecture Relationships  
> **Goal:** Distinguish architectural decisions that have long-term impact on structure, boundaries, data, control flows, and quality attributes from choices of frameworks, libraries, runtimes, and deployment platforms; evaluate technology based on established architecture, document trade-offs, manage reversibility, and avoid letting tools dictate product problems.

## 1. Why Distinguish Between These Two Types of Decisions?

When starting a new system, teams often debate questions such as:
- Microservices or modular monolith?
- Which service owns which data?
- How consistent must transactions be?
- Synchronous requests or event-driven?
- Do we need fault isolation and independent scaling?
- Spring Boot or Quarkus?
- PostgreSQL or MongoDB?
- Run on Kubernetes or a PaaS?
- Kafka or RabbitMQ?

These questions are related, yet they operate at different levels. Some decisions shape **the system's structure and constraints**; others select **concrete tools to implement that structure**. Mixing them into a single debate over "which framework is best" often pushes teams toward adopting trendy or preferred technologies before understanding actual needs.

**Architectural decisions** define what components, boundaries, responsibilities, interaction flows, and quality attributes the system requires. **Framework/platform choices** determine which tools and environments best implement and operate those decisions.

For example, "Order owns order state and only Order Service writes to the order database" is an ownership and data-boundary decision. "Use Spring Data JPA to access PostgreSQL" is an implementation technology choice. You can swap JPA for JDBC while preserving ownership; allowing Inventory to write directly to the Order table alters the architecture, even while still using Spring Boot and PostgreSQL.

~~~text
Product problem and goals
          |
          v
Functional requirements, NFRs, constraints
          |
          v
Architectural decisions
- Domain boundaries
- Data ownership
- Interaction / consistency
- Security / reliability
- Deployment independence
          |
          v
Appropriate technology choices
- Frameworks / libraries
- Databases / brokers
- Runtimes / platforms
- Build / deploy tools
          |
          v
Implementation and operation
          |
          v
Evidence: outcomes, SLOs, cost, changeability
          |
          +---- feedback to architecture decisions
~~~

Frameworks can influence architecture by encouraging particular code or runtime structures. However, a framework supporting a pattern does not prove that pattern fits your product. Conversely, sound architectural decisions must account for practical technological feasibility and operational capabilities.

## 2. Defining the Concepts

| Concept | Core Question | Example |
|---|---|---|
| Business/product decision | What must the product achieve? | Checkout must confirm outcomes within committed time |
| Architecture decision | How is the system structured and coordinated to achieve it? | Payment owns payment state; Order orchestrates workflow |
| Design decision | How is a specific component designed? | Use Strategy pattern to select payment providers |
| Technology choice | Which tools/libraries are used? | Spring Boot, Hibernate, PostgreSQL |
| Platform choice | Where and how is it run, provisioned, and operated? | Kubernetes, managed container platform |
| Configuration choice | How are tools tuned? | HikariCP pool size, JVM heap, retry timeouts |
| Implementation detail | How is internal code written? | Class names, packages, helper methods |

Boundaries are not absolute. A database choice may be a routine technology selection in a small system yet become an architectural decision if it dictates partitioning, consistency, data residency, backups, failover, and scalability. A framework might be an implementation detail in one module yet act as an architectural constraint if every service must share its lifecycle, serialization, or programming model.

What matters is stating **the impact and scope of a decision**, rather than arguing over rigid labels.

### 2.1. Architecture Is the Set of Significant Decisions and Constraints

A decision is generally considered architectural when it:
- Affects multiple components or multiple teams.
- Shapes dependency direction and boundaries.
- Impacts one or more quality attributes.
- Incurs significant cost to change once code/data depends on it.
- Establishes long-term contracts with consumers, platforms, or vendors.
- Constrains future options.
- Heavily affects security, data correctness, reliability, or economics.

Not every significant decision requires an "architect's" sign-off. Those closest to the domain can decide; what matters is that the decision is recognized, has an owner, is validated, and its rationale remains traceable.

### 2.2. Frameworks Are Not Architecture

Spring Boot provides dependency injection, web stacks, transaction integration, auto-configuration, and many utilities. Yet Spring Boot does not decide:
- Where service boundaries sit.
- Who owns which data.
- When to use synchronous calls vs. events.
- How cross-service transactions coordinate.
- Which data is allowed to be stale.
- Blast radius and failure policies.
- Which SLOs the system must satisfy.

Two applications built with Spring Boot can have vastly different architectures: a modular monolith, a microservices system, a batch processing platform, or a distributed monolith.

### 2.3. Platforms Are Not Target Architectures

Kubernetes provides scheduling, service discovery, rollouts, resource management, and operational primitives. It does not automatically create:
- Domain ownership.
- Backward-compatible APIs.
- Idempotent consumers.
- Data consistency.
- Meaningful SLOs.
- Incident ownership.
- Safe data migration procedures.

Running a monolith on Kubernetes does not turn it into microservices. Adding a service mesh does not make services independent if they still share schemas, releases, and business transactions.

## 3. Identifying Architectural Decisions by Impact

Ask these questions whenever a technology proposal arises:

1. Which problem or quality attribute does it solve?
2. Does it alter boundaries, ownership, dependencies, or communication?
3. Does it establish new contracts with services, clients, datastores, or platforms?
4. Does it affect multiple teams or only one module?
5. Does it impact security, privacy, availability, consistency, or recovery?
6. If swapped out in a year, what data, APIs, users, or processes must migrate?
7. Can it be piloted and rolled back quickly?
8. Does the technology force changes to organizational operating models or skills?
9. Are benefits measurable as outcomes or merely tool features?
10. If you strip the framework/platform name from the proposal, does the architectural decision still stand?

Examples:
- "Choose Kafka because we need event retention for independent consumers, replay within retention windows, and high throughput" states a clear architectural hypothesis, though it still needs comparison and operational sizing.
- "Choose Kafka because big companies use it" states no requirement.
- "Use Kubernetes to autoscale every service" must clarify load profiles, scale-out times, resource behavior, and operational costs.
- "Extract Payment into a service for secret isolation, release ownership, and failure containment" is a testable architectural hypothesis.
- "Extract Payment because Spring Boot scaffolds services fast" is merely a tooling convenience, failing to justify a process boundary.

## 4. Distinguishing Decision Layers in an Example

Suppose an e-commerce system processes orders:

| Layer | Decision | Rationale |
|---|---|---|
| Business | Users must know if an order awaits payment or is confirmed | Avoid false success displays |
| Architecture | Order owns order state; Payment owns payment state | Preserve invariants and ownership |
| Architecture | Multi-service workflows use sagas and events | Each service commits local transactions |
| Architecture | Command APIs require idempotency keys | Retries do not create duplicate charges/orders |
| Design | Order state machine restricts valid transitions | Prevent arbitrary state flips |
| Technology | Spring Boot for API/application layer | Fits Java skills and ecosystem |
| Technology | PostgreSQL for transactional state | Constraints, transactions, and queries fit |
| Technology | Kafka for event distribution if retention/replay needed | Multiple consumers and throughput |
| Platform | Managed Kubernetes/container platform | Rollouts, scaling, and isolation |
| Configuration | Timeouts, pool sizes, JVM heap, partition counts | Tuned to load and SLOs |
| Implementation | Packages, classes, naming, helper methods | Internal realization |

Swapping Spring Boot for another Java framework while keeping contracts and semantics leaves most architectural decisions intact. Switching from sagas to distributed transactions or letting Order write directly to Payment DB alters the architecture even if the framework stays identical.

## 5. Quality Attributes Must Drive Architecture and Technology

A technology proposal only makes sense when tied to concrete quality requirements. Common quality attributes to weigh:

- **Availability:** does the system remain usable when components fail?
- **Performance:** do latency, throughput, and tail latency handle load?
- **Scalability:** can capacity grow with workloads and bottlenecks?
- **Reliability:** does the system operate accurately over time and through faults?
- **Security:** how are identity, authorization, isolation, and secrets protected?
- **Privacy/data governance:** how is data collected, transmitted, stored, and deleted?
- **Modifiability:** do changes stay localized to few components?
- **Deployability:** can units release, canary, and roll back independently?
- **Interoperability:** do services/clients communicate stably?
- **Observability:** can operators understand state and diagnose failures?
- **Recoverability:** do backup/restore, replay, and reconciliation meet targets?
- **Cost efficiency:** is cost per unit of useful work acceptable?
- **Operability:** can the team run and support it reliably?

You cannot maximize every attribute simultaneously. Raising consistency can raise latency; raising isolation can raise operational load; adding replication raises costs; adding abstractions reduces coupling while raising cognitive load.

### 5.1. Writing Quality Attribute Scenarios

A vague requirement like "the system must be fast" lacks precision. Frame it as a scenario:

~~~text
Source: 10,000 concurrent shoppers
Stimulus: flash-sale traffic increases 5x
Environment: normal production, one cache node unavailable
Response: catalog browse continues with bounded degradation
Measure: 99% of browse requests complete within agreed latency target
        and checkout correctness is preserved
~~~

Scenarios let you evaluate technologies on equal terms. Never treat illustrative numbers as real SLOs unless approved by product/business owners.

### 5.2. Separating Requirements from Solutions

"Must use Kafka" is a solution constraint, not an outcome requirement. The requirement might be:
- Multiple consumers process events independently.
- Consumers can replay over a defined window.
- Events are never lost after source transaction commits.
- Throughput and lag meet SLOs.
- Consumers scale across partitions.
- Appropriate access control and retention exist.

Only then evaluate Kafka, Pulsar, RabbitMQ, managed queues, or DB outbox + workers. If the organization already mandates a platform standard, record it as a constraint while still assessing fit and exceptions.

## 6. Context and Constraints: What Is Truly Mandatory?

Constraints may stem from:
- Business models and customer journeys.
- Legal regulations, contracts, and data residency.
- Legacy systems and existing data.
- Team capability and operational skillsets.
- Cloud/vendor contracts and budgets.
- Security baselines.
- SLOs/RTOs/RPOs.
- Migration timelines and budgets.
- Client or partner integration limits.

Distinguish:
- **Hard constraints:** non-negotiable rules, such as approved data-residency regions or partner APIs supporting only one protocol.
- **Soft constraints:** negotiable priorities, such as team familiarity with Java or wanting to reuse an existing database.
- **Assumptions:** hypotheses needing verification, such as traffic growing 10x next year.
- **Preferences:** tastes, such as preferring concise framework annotations.
- **Non-goals:** items explicitly out of current scope, such as active-active multi-region optimization right now.

Without classification, personal preferences get presented as hard mandates, narrowing choices prematurely.

### 6.1. Constraints Do Not Exempt Evaluation

"The company standardized on Kubernetes" is important context. Still, a simple batch workload might fit a managed job platform better if policy permits. Clarify whether the standard is strict, allows exceptions, or serves as a paved road.

### 6.2. Do Not Architect for Unproven Assumptions

Forecasts like "one day we'll have billions of users" do not justify adopting complex distributed databases today. Document:
- Current evidence.
- Projected growth milestones.
- Thresholds triggering change.
- Metrics signaling those thresholds.
- Costs of preparing too early vs. too late.

Designing for evolvability usually beats paying upfront for every hypothetical scenario.

## 7. Selecting Implementation Frameworks After Architectural Decisions

Once architecture clarifies needs, evaluate frameworks by fit.

Suppose a Java service needs:
- REST APIs and validation.
- Dependency injection.
- Transactions with PostgreSQL.
- Metrics/tracing.
- Security integration.
- Standard build/deployment.
- A team already proficient in operating Java.

Spring Boot may be a sensible fit. Yet choosing Spring Boot does not answer:
- Should this service exist separately?
- Where do transaction boundaries sit?
- Is reactive programming needed?
- Should APIs be synchronous or async?
- Which data does it own?
- Does the service need independent scaling?

### 7.1. Framework Evaluation Criteria

| Criterion | Question |
|---|---|
| Functional fit | Does the framework support needed use cases and programming models? |
| Performance | How do latency/throughput/memory behave on representative workloads? |
| Security | Are controls solid and actively patched? |
| Ecosystem | Are drivers, observability, testing, and integrations mature? |
| Operability | How are debugging, profiling, health checks, metrics, and tracing? |
| Team capability | Can the team build and operate it safely? |
| Upgrade path | How smooth are version upgrades, CVE fixes, and breaking changes? |
| Compatibility | Compatible with current JDK, runtime, platform, and libraries? |
| Lifecycle | Active maintainers, clear release cadence, and support policies? |
| Total cost | Licensing, training, runtime, migration, and support costs? |
| Reversibility | Can you swap the framework while keeping domain models/contracts? |

Never benchmark only a "hello world" endpoint. Measure a representative workload including databases, serialization, authentication, observability, concurrency, and failures.

### 7.2. When Does a Framework Become an Architectural Constraint?

A framework can shape:
- Threading and execution models.
- Dependency injection/lifecycles.
- Transaction contexts.
- Persistence mappings.
- Serialization contracts.
- Error handling.
- Plugin/module systems.
- Startup/shutdown behavior.
- Testing and deployment models.

For instance, migrating from Spring MVC/JPA to WebFlux/R2DBC is not merely swapping annotations. Threading, transaction contexts, repository APIs, blocking calls, and backpressure all change. That is a migration impacting design and operations, requiring scoped experimentation.

## 8. Platform Choices Must Follow the Operating Model

The platform is where and how workloads run, supplying networking, identity, storage, deployment, scaling, and observability.

Common options:
- VMs or bare metal.
- Managed application platforms / PaaS.
- Container runtimes and orchestration.
- Kubernetes.
- Serverless functions.
- Managed databases, queues, and object storage.
- Edge/region-specific infrastructure.

### 8.1. Kubernetes Is Not the Default for Every Workload

Kubernetes helps when an organization needs:
- Orchestration across many workloads/containers.
- Scheduling and resource management.
- Service discovery and rollouts.
- Scaling and workload isolation.
- A shared platform ecosystem.
- Reusable operational configurations.

Yet it requires:
- Cluster lifecycles and upgrades.
- Networking, ingress, DNS, and policies.
- Security, RBAC, and secrets.
- Resource requests/limits.
- Observability and incident response.
- Storage, backups, and recovery.
- Platform engineering capability.

If a team runs one small API, a PaaS can deliver faster with far less operational burden. Choose based on requirements and operational capacity, not microservice count.

### 8.2. Platforms Shape Part of the Runtime Architecture

Some platform traits become architectural:
- Can services run statelessly or do they need sticky sessions?
- Can workloads be terminated at any moment?
- How do persistent volumes and state recovery behave?
- Can workloads run multi-zone or multi-region?
- How are network policies and service identities enforced?
- Can rollouts run old and new versions side by side?
- Are autoscaling signals driven by CPU, queue lag, or custom metrics?
- Do backup/restore and DR satisfy RTO/RPO?

You cannot select a platform purely from feature checklists; verify behavior in realistic operating environments.

## 9. Database Choice: Technology or Architectural Decision?

Choosing a database typically carries long-term impact because data models, transactions, consistency, query patterns, migrations, backups, and team skills bind tightly to it.

Even so, "PostgreSQL or MongoDB?" must start with:
- How structured and relational is the data?
- Which invariants require transactions/constraints?
- What are the read/write patterns?
- Which queries/filters/sorts/aggregations matter?
- What are volume, growth, and partitioning needs?
- What consistency and replication guarantees are required?
- How will schemas evolve and migrate?
- What are backup, restore, retention, and data residency needs?
- What can the team operate?
- What is the cost under realistic workloads?

### 9.1. When PostgreSQL Fits

Often suitable when:
- Relationships and joins matter.
- Transactions and constraints are core requirements.
- Moderate ad-hoc/analytical queries need SQL.
- Ecosystem and operational skills already exist.
- Specific PostgreSQL extensions or features add value.

Still measure connection pooling, indexes, locks, query plans, replication, and partitioning. Picking PostgreSQL does not automatically solve data ownership or cross-service transactions.

### 9.2. When a Document Database Fits

Often suitable when:
- Document aggregates match access structures cleanly.
- Reads/writes primarily target document keys.
- Schemas vary across use cases.
- Scaling and replication semantics align.
- The team understands its consistency, indexing, and transaction limits.

Never choose it solely because "schema-less means easy changes". Document databases still require logical schemas, validation, migrations, and compatibility. If most queries need complex joins, this choice can complicate the application.

### 9.3. Database-per-Service Is an Ownership Decision

Database-per-service does not require every service to use a different database engine. An organization can run PostgreSQL for many services while each owns its own schema/database and write path.

Key principles:
- Other services never write directly to an owner's data.
- Query/event contracts are published.
- Projections/copies have explicit purposes and retention.
- Owners manage migrations.
- Credentials and permissions are isolated.
- A path exists to split physical databases when needed.

Polyglot persistence helps when workloads diverge sharply, though every extra technology adds backup, monitoring, security patching, incident skills, and migration overhead. Never adopt extra databases just to look modern.

## 10. Message Brokers and Event Technologies

Choosing Kafka, RabbitMQ, cloud queues, or alternatives must align with semantics.

| Need | What to Evaluate |
|---|---|
| Work queues | ACKs, retries, visibility timeouts, dead-letter queues, fairness |
| Event logs/replay | Retention, partitions, offsets, ordering, consumer groups |
| Request/reply | Latency, correlation, timeouts, ownership |
| Broadcast/fan-out | Consumer isolation, throughput, subscription lifecycles |
| Scheduled/delayed work | Delay semantics, persistence, cancellation |
| Large payloads | Size limits, object references, retention/security |
| Exactly-once claims | Actual transaction boundaries, idempotency, failure modes |

Kafka often suits event streaming, retention, and multiple independent consumers per partition; RabbitMQ is frequently used for message routing/queue semantics; managed cloud queues minimize broker operations. These are starting heuristics—always verify version details, managed-service quirks, throughput, and contract semantics.

### 10.1. Technology Does Not Guarantee Business Consistency

Using Kafka does not automatically build sagas. Using RabbitMQ does not automatically ensure consumers process once. Cloud queues do not automatically order every message.

Design explicitly:
- Outbox/inbox.
- Idempotency.
- Ordering scopes.
- Retries/backoff.
- DLQs/replay.
- Schema versioning.
- Consumer lag SLOs.
- Reconciliation.
- Event ownership and data classification.

### 10.2. Evaluate Brokers Across Their Full Lifecycle

Include:
- Provisioning and upgrades.
- Partition/queue management.
- Monitoring and alerting.
- Schema registries.
- Consumer scaling.
- Retention/storage costs.
- Backup/restore or replay.
- Security ACLs and secret rotation.
- Incident response skills and on-call load.
- Vendor limits and portability.

A broker that benchmarks 20% faster may not be worth adopting if the organization lacks operational skill for it and does not need that throughput.

## 11. Cache Technology Does Not Replace Cache Architecture

Redis, Memcached, Caffeine, or CDNs are tools. Architectural decisions must clarify:
- Which data is cached?
- Who owns freshness?
- TTL, soft TTL, and hard TTL?
- Invalidation when sources change?
- How are cache stampedes prevented?
- L1/L2 consistency?
- Fallback during cache outages?
- Hot-keys and global loader budgets?
- Should sensitive data be cached at all?
- When must the source of truth be re-verified?

Redis can provide shared caching and atomic primitives. Yet if every cache miss hammers the DB unboundedly, Redis fails to protect the database. Add single-flight collapsing, distributed refresh coordination, staleness policies, and workload-aware admission control.

### 11.1. Caching Is a Data Decision

Caches create replicas. Plan retention, access control, encryption, tenant-scoped keys, and deletion. Never store credentials or raw PII in caches assuming "it expires in a few minutes" if TTLs and invalidation cannot be reliably enforced.

### 11.2. Do Not Add a Cache Before Finding the Bottleneck

If latency stems from missing indexes or N+1 queries, adding Redis adds complexity without fixing the root cause. Inspect traces, query plans, and hit/miss ratios first; cache only when a clear use case and freshness contract exist.

## 12. API Styles and Serialization

REST, gRPC, GraphQL, messaging, and internal RPC shape integration contracts.

### 12.1. REST

Often fits resource-oriented APIs, browser/mobile/client integrations, HTTP caching, and broad ecosystems. Design:
- Resource/operation semantics.
- Status/error models.
- Pagination.
- Idempotency.
- Versioning/deprecation.
- Auth scopes.
- Rate limits.
- Caching headers.
- Request sizes/deadlines.

### 12.2. gRPC

Often fits service-to-service calls needing schema contracts, code generation, streaming, or binary protocol efficiency. Evaluate:
- Browser/client compatibility.
- Proxy/ingress support.
- Deadline propagation.
- Error/status semantics.
- Protobuf evolution.
- Observability tooling.
- Operational debugging.

### 12.3. GraphQL

Often fits clients needing flexible data shapes across multiple sources. Manage:
- Query complexity/depth limits.
- Field/resolver-level authorization.
- N+1 issues and data loaders.
- Caching.
- Schema lifecycles.
- Rate/cost limits.
- Error semantics and partial data.

### 12.4. Serialization Formats

JSON, Protobuf, Avro, and others are technical choices, whereas schema evolution and semantics are architectural. Adding fields, changing enums, nullability, defaults, and units all impact consumers.

Never pick a format solely because payloads are "smaller" while ignoring debuggability, compatibility, tooling, and client ecosystems.

## 13. Frameworks and Platforms Can Impose an Operating Model

A technology often pulls organizational patterns along with it:
- Spring Boot suits Java application services with a rich ecosystem.
- Reactive stacks demand non-blocking thinking, backpressure, and context propagation.
- Serverless promotes stateless execution, event triggers, and time-bounded invocations.
- Kubernetes drives container lifecycles, health probes, declarative configs, and rollouts.
- Managed databases eliminate engine administration while introducing vendor feature, quota, and limit dependencies.

Before choosing, ask:
- What must the team learn and operate?
- Can on-call debug production incidents effectively?
- Does it match current skills and hiring?
- What lock-in exists in APIs, data formats, IAM, or deployment?
- Do upgrades have schedules and owners?
- As services scale, does the platform preserve desired semantics?
- Which assumptions will be hard to reverse after broad adoption?

**Developer experience and operational capability are architectural criteria**, not afterthoughts.

## 14. Reversibility: Which Decisions Are Hard to Change?

A framework choice can be fairly easy to swap if domain logic does not couple tightly to it. A database choice can be very hard to change once queries, transactions, and data models rely on engine-specific traits. A platform can create lock-in through IAM, storage, event services, and proprietary APIs.

Classification:

| Level | Characteristics | Decision Approach |
|---|---|---|
| Easily reversible | Small scope, few dependent consumers/data | Experiment fast, measure, swap if needed |
| Moderate migration cost | Affects modules/services, needs adapters or migrations | Prototype, ADR, migration plan |
| Hard to reverse | Large data volumes, many consumers, contracts, or vendor lock-in | Deep analysis, PoC, risk review, migration strategy |
| Nearly irreversible short-term | Regulatory, hardware, ecosystem, or massive historical data | Executive/business decision, contingencies, long-term governance |

Not every hard-to-reverse decision should be stalled. Simply clarify risks, assumptions, cost of delay, and lock-in mitigations.

### 14.1. Keeping Domain Models Independent of Frameworks

Ways to reduce coupling:
- Avoid having domain models inherit framework base classes unnecessarily.
- Use adapters for persistence, messaging, and transport.
- Map DTOs/APIs at boundaries.
- Place transaction boundaries in the application layer.
- Do not let framework exceptions leak into domain contracts.
- Test domain logic without booting the full runtime.

This is not an absolute rule. Using JPA annotations on entities can be a valid trade-off. The goal is knowing where dependencies live and whether change costs are acceptable.

### 14.2. Portability Has a Cost

Writing abstractions to swap every database, cloud, broker, and framework can produce lowest-common-denominator code, forfeit useful capabilities, and inflate maintenance. Invest in portability only when:
- Multiple concrete targets exist.
- Disaster recovery or vendor-exit mandates apply.
- Lock-in risk is substantial.
- Commercial/negotiation leverage justifies it.
- Adapters can genuinely be tested across multiple implementations.

Do not build abstractions "just in case someday" without concrete triggers and owners.

## 15. Trade-Off Analysis: Comparing with Unified Criteria

A decision matrix can help:

| Criterion | Weight | Option A | Option B | Evidence |
|---|---:|---:|---:|---|
| Functional fit | 20% | 4/5 | 3/5 | Use case coverage |
| Reliability | 20% | 3/5 | 4/5 | Failure tests |
| Performance | 15% | 4/5 | 4/5 | Representative benchmarks |
| Security/compliance | 15% | 4/5 | 4/5 | Control reviews |
| Operability | 10% | 4/5 | 2/5 | Team runbook/PoC |
| Team capability | 10% | 5/5 | 2/5 | Skills and support |
| Total cost | 10% | 3/5 | 4/5 | 3-year estimate |

Scores facilitate structured discussion; they are not an automated selection algorithm. An option failing a hard constraint on security or data residency cannot be rescued by a high performance score.

### 15.1. Weights Must Be Justified

A payment system may rank correctness, security, and auditing above developer convenience. An analytics batch pipeline may prioritize throughput, cost, and replay. Never reuse identical weights across all workloads.

### 15.2. Distinguish Facts, Estimates, and Opinions

Back every score with evidence type:
- **Fact:** benchmark results on the documented workload.
- **Estimate:** operating cost modeled from pricing and projected usage.
- **Assumption:** traffic will grow 5x.
- **Opinion:** the team finds one framework nicer to use.
- **Unknown:** no evidence yet on multi-region failover behavior.

Flagging unknowns guides targeted PoCs or experiments instead of treating guesses as facts.

## 16. Prototypes and Proofs of Concept

A PoC should validate a specific architectural risk. Do not build a full demo app just to prove a framework boots.

Example PoC questions:
- Can the database handle required concurrency and transaction patterns?
- Does the broker satisfy throughput/lag and replay policies?
- Does the framework integrate tracing, security, and transactions properly?
- Does the platform handle startup, graceful shutdown, and autoscaling?
- Can migrations run online within allowable downtime?
- Can the team operate it and debug failures?

### 16.1. PoCs Must Have Exit Criteria

~~~text
Hypothesis:
  Managed queue can support the required event workload.

Workload:
  Peak event rate, payload size, consumer count, retention.

Failure cases:
  Consumer crash, duplicate delivery, provider throttling.

Measures:
  p95/p99 processing latency, lag, recovery time, cost.

Exit criteria:
  Meets approved SLO and security/data policy.

Decision:
  Adopt / reject / extend experiment.
~~~

Never let PoCs drag on indefinitely. Once the hypothesis is proven or disproven, record findings and decide.

### 16.2. Benchmarks Must Be Representative

A credible benchmark covers:
- Production-like payloads and data distributions.
- Realistic concurrency and traffic shapes.
- Cold and warm caches.
- Authentication and observability enabled.
- Database/broker network hops.
- Errors, timeouts, and retries.
- Memory/CPU and GC behavior.
- Scale-out and scale-in.
- Failure and recovery.
- Cost at projected workload levels.

A "hello world" benchmark only measures a trivial startup path. It cannot justify framework suitability for real systems.

## 17. Architecture Decision Records (ADRs)

An ADR captures consequential decisions so future contributors understand the context and review triggers.

Compact template:

~~~markdown
# ADR-042: Use PostgreSQL for Order state

Status: Accepted

## Context
Order requires transactional state changes, unique constraints,
and queries over customer/order/time.

## Decision
Use PostgreSQL as the authoritative store for Order data.
Only Order Service owns writes to its schema.

## Alternatives
- Existing shared database schema
- Document database
- Distributed key-value store

## Consequences
- Order owns migrations, backups and connection budget.
- Other services consume API/events or approved projections.
- Team must manage indexes, transaction duration and restore tests.

## Quality attributes
Correctness, auditability, operability and query flexibility.

## Review triggers
Sustained scale beyond the tested range, new residency constraint,
or change in transaction/query patterns.
~~~

An ADR is not technology marketing material. It should state:
- Context and problem.
- Requirements/constraints.
- Options considered.
- Rationale and trade-offs.
- Impacted quality attributes.
- Owner and status.
- Migration/rollout needs if any.
- Positive and negative consequences.
- Review triggers.

### 17.1. Record What Was Rejected Too

For instance, explain why Kafka was not chosen: the workload only needs a small queue without long replay, an existing managed queue meets SLOs, and the team lacks Kafka operational readiness. This prevents future teams from rehashing old debates with stale assumptions.

### 17.2. ADRs Have Statuses and History

Common statuses:
- Proposed.
- Accepted.
- Rejected.
- Superseded.
- Deprecated.

Never delete old ADRs when decisions change; write a new ADR superseding the old one and explain what changed. This creates an architectural evolution log.

## 18. Architecture Runway and Phased Decisions

You do not need to pick every future technology upfront. Build enough runway for the next likely capability while avoiding over-building the platform prematurely.

Example:
- Initial phase: modular monolith + PostgreSQL + managed deployment.
- As team/domain grows: enforce module boundaries and ownership.
- When a domain needs separate scaling/isolation: extract a process.
- As event consumers multiply: evaluate brokers with suitable retention/replay.
- When multi-region becomes a requirement: design replication, routing, and recovery.

Each step needs:
- Measurable triggers.
- Expected benefits.
- Costs and risks.
- Prerequisites for rollout.
- Rollback or forward-transition plans.
- An owner.

### 18.1. Avoid Over-Engineering for Hypothetical Futures

With one team and moderate traffic, simultaneously adopting microservices, service meshes, active-active multi-region, CQRS, and event sourcing adds massive overhead without solving current problems.

Design for **an evolutionary path**, not immediate deployment of every future stage. Clean boundaries, data ownership, and contracts let you expand once evidence arrives.

### 18.2. Avoid Under-Engineering Known Requirements

Conversely, if regulatory audits, tenant isolation, low RPO, or high throughput are confirmed requirements, do not skip them merely for simplicity. Address known requirements from the start.

## 19. Technology Changes While Architectural Decisions Endure

Good architecture allows swapping implementations without changing goals or contracts.

Example:

~~~text
Order Application
       |
       +-- Order Repository Port
       |        |
       |        +-- JPA Adapter
       |        +-- JDBC Adapter
       |
       +-- Event Publisher Port
       |        |
       |        +-- Kafka Adapter
       |        +-- Managed Queue Adapter
       |
       +-- Payment Port
                |
                +-- HTTP Adapter
                +-- gRPC Adapter
~~~

Ports/adapters can isolate technology, though avoid meaningless abstractions. If changing an adapter alters transaction, ordering, or delivery semantics, contracts must reflect those differences.

### 19.1. Changing Frameworks Need Not Change Architecture

You can move from Spring MVC to another framework while preserving:
- Domain boundaries.
- Public APIs.
- Data ownership.
- Transaction semantics.
- Event contracts.
- SLOs and security policies.

Still, if the new framework alters execution models, transaction contexts, startup/shutdown, or serialization, re-verify quality attributes and operations.

### 19.2. Changing Platforms Often Has Deeper Impact

Moving from VMs to Kubernetes or self-hosted databases to managed databases can change:
- Network topologies.
- Identity models.
- Secret delivery.
- Storage durability.
- Failover semantics.
- Autoscaling.
- Cost models.
- Vendor dependencies.
- Operational responsibilities.

Platform migrations can therefore be major architectural initiatives—not just swapping deployment YAML files.

## 20. Example Comparison: Spring Boot, Quarkus, and Micronaut

Java frameworks can implement the same service architecture while differing in ecosystem, startup, memory, build-time processing, runtime behavior, and team familiarity.

| Criterion | Spring Boot | Quarkus | Micronaut |
|---|---|---|---|
| Ecosystem | Broad, mature, extensive integrations | Strong Kubernetes/GraalVM integration | Compile-time DI processing, cloud-native focus |
| Startup/memory | Stack/config-dependent; tunable | Geared toward fast startup and native builds | Tunable for lean startup/memory |
| Learning curve | Familiar to many Java teams | Requires learning its ecosystem/build model | Requires learning conventions/ecosystem |
| Integrations | Very rich | Extension-dependent | Module/extension-dependent |
| Native image | Supported via relevant ecosystem | Common core focus | Supported |
| Operational fit | Depends on workload and tuning | Depends on workload and tuning | Depends on workload and tuning |

Never declare one framework universally faster or better. Benchmarks depend on:
- JDK and framework versions.
- JVM mode vs. native image.
- Actual dependencies.
- Startup profiles and warmup.
- Database/broker/HTTP clients.
- Tracing/security instrumentation.
- Heap/GC and concurrency.
- Container resource limits.
- Build times and CI costs.

### 20.1. Right Questions Before Switching Frameworks

- Is the current pain startup, memory, throughput, or developer experience?
- What is the measured cost today?
- Can configuration and dependency tuning resolve it first?
- Does switching impact transactions, security, observability, or API semantics?
- Must both runtimes run side by side during migration?
- Does the team have capacity and skills to support it?
- Do 12–24-month benefits exceed migration costs?

A new framework will not fix broken boundaries, shared-database coupling, or workflows missing idempotency.

## 21. Example Platform Choice: Kubernetes vs. PaaS

Suppose a team operates 8 Java services:
- Traffic is fairly steady.
- One service needs autoscaling on queue lag.
- Remaining services have low traffic.
- The platform team has two engineers.
- Both a managed container platform and a Kubernetes cluster already exist in the company.

Evaluation may include:

| Criterion | Managed PaaS / Container | Kubernetes |
|---|---|---|
| Onboarding | Fast for straightforward services | Needs templates and platform support |
| Control | Bounded by service features | Greater configuration control |
| Operations | Provider manages much of the stack | Cluster lifecycles and policies managed in-house |
| Autoscaling | Per provider capabilities | Flexible, requires configuration and tuning |
| Portability | Often provider-tied | More consistent across environments, lock-in still exists |
| Team skills | Often easier entry depending on platform | Requires Kubernetes expertise |
| Cost | Pay per service/resource | Carries cluster overhead and shared platform cost |
| Security | Relies on provider controls | Must manage multiple cluster/workload layers |

If PaaS satisfies SLOs, data policies, and scaling, it may be the better choice. Kubernetes pays off only when its control, shared platform, or workload needs justify the operational cost.

### 21.1. Platform Decisions Must Account for Full Ownership

Who is responsible for:
- Cluster upgrades?
- Node failures?
- Ingress/DNS/certificates?
- Network policies?
- Secrets?
- Persistent storage?
- Observability?
- Quotas and cost allocation?
- Security patches?
- On-call when the control plane breaks?

If the answer is "application teams handle it" when they lack skills or permissions, the platform choice shifted burden without building capability.

## 22. Example Database Choice by Access Pattern

Suppose Catalog has:
- Product metadata.
- Category hierarchies.
- Price history.
- Multi-criteria search/filtering.
- Inventory snapshots.
- Audit changes.

A "SQL vs. NoSQL?" discussion should separate workloads:
- Metadata and relations need constraints/queries.
- Search may justify a dedicated search index.
- Price history may warrant time-series or partitioning strategies depending on volume.
- Inventory is its own business authority if reservation invariants apply.
- Audits require retention and append semantics.

Everything does not have to sit in one database, nor should every data type get its own database technology. One relational database plus a search engine may suffice; polyglot persistence pays off only when concrete needs prove the benefit.

### 22.1. CQRS Does Not Require Two Different Databases

CQRS separates command models and query models. Both can start on the same database. Add a separate read store only when scale, query shapes, availability, or distinct read models deliver real benefits.

### 22.2. Event Sourcing Is a Data-Model Decision

Choosing Kafka does not mean Event Sourcing. Event Sourcing means events are the source of truth for state, reconstructed via event-stream semantics. It brings:
- Event schema evolution.
- Replay/upcasting.
- Snapshot strategies.
- Event retention.
- Privacy/deletion constraints.
- Query projections.
- Operational recovery.

Adopt it only when audit/history/time-travel/domain semantics provide substantial value over standard state storage.

## 23. Lock-In Risks and Mitigation Strategies

Vendor or framework lock-in is not automatically bad. A managed service can slash toil and raise reliability markedly. The real issue is whether the organization understands exit costs and accepts them consciously.

### 23.1. Types of Lock-In

- **API lock-in:** code couples to proprietary APIs.
- **Data lock-in:** difficult formats, exports, or migrations.
- **Identity lock-in:** authorization/secret models tied to one vendor.
- **Operational lock-in:** only one vendor/group knows how to run it.
- **Skill lock-in:** knowledge concentrated in a single person.
- **Contract lock-in:** clients/consumers depend on vendor-specific semantics.
- **Commercial lock-in:** pricing, licenses, quotas, and egress fees.

### 23.2. Selective Lock-In Mitigation

- Keep domain contracts independent of providers.
- Isolate external services behind adapters.
- Maintain recoverable export/backup formats.
- Avoid proprietary APIs inside the domain core unless necessary.
- Periodically test exit plans for critical data.
- Version schemas and contracts.
- Maintain operational access and documentation.
- Keep abstractions only where real portability needs exist.

Never try to wrap every cloud service behind a generic lowest-common-denominator interface. That strips useful features, bloats code, and prevents teams from benefiting from managed services.

## 24. A Responsible Technology Decision Process

A workflow:

~~~text
1. State the problem and desired outcome
             |
             v
2. Capture functional/NFR requirements
             |
             v
3. Identify architecture decisions and constraints
             |
             v
4. List viable options and trade-offs
             |
             v
5. Separate hard constraints from preferences
             |
             v
6. Prototype only the highest-risk unknowns
             |
             v
7. Record ADR with owner and review triggers
             |
             v
8. Implement behind stable boundaries
             |
             v
9. Measure outcomes in representative workload
             |
             v
10. Keep, adjust or supersede the decision
~~~

### 24.1. Who Should Participate?

- Product/business owner: goals, user journeys, cost/value.
- Domain/service owner: business semantics and data ownership.
- Engineering team: implementation, maintainability, testing.
- Platform team: deployment/runtime/operability.
- Security/privacy: risks, identity, data handling.
- Operations/SRE: SLOs, recovery, capacity.
- Finance/FinOps: unit economics and vendor costs.
- Consumers/partners: contracts and migration impacts.

Not every role needs to join every decision. Invite only those with needed expertise or direct impact; small, easily reversible decisions should stay with the team closest to the code.

### 24.2. Decision Owners and Consultation

Every decision needs a single accountable owner/group to finalize it. Consultation does not require unanimous consensus. When conflicts arise:
- Restate agreed criteria.
- Clarify mandatory constraints.
- Compare evidence.
- Identify the risk owner.
- Record dissenting views.
- Set deadlines and review triggers.

Do not let a local decision stall just because another team prefers a different framework; likewise, do not let a team bypass shared safety policies unilaterally.

## 25. When to Write an ADR, an RFC, or Just Do Code Review?

| Change Type | Appropriate Record |
|---|---|
| Renaming classes, refactoring private methods | Code review |
| Swapping a small library in one module, easily reversible | Code review or brief note |
| Switching frameworks affecting runtime and transactions | ADR, possibly with a PoC |
| Selecting a database for a new domain | ADR |
| Changing service boundaries or data ownership | ADR/RFC and consumer review |
| Breaking API/event changes | Contract change proposal, migration plan |
| Organization-wide platform shift | RFC, system-level ADR, and rollout plan |
| Security/data policy exceptions | Time-bound exception process with owner |
| Adjusting pool sizes within SLOs | Change review/operational validation |

Do not write an ADR for every dependency bump. Yet when a decision carries long-term consequences, skipping an ADR leaves future teams guessing why a technology was chosen.

## 26. Measuring Outcomes After Selecting a Framework or Platform

Do not consider a decision finished when configuration merges. Post-rollout, measure:
- SLOs and user-journey outcomes.
- Latency/throughput on representative workloads.
- CPU/memory/startup/GC.
- Failure and recovery behavior.
- Deployment lead time and rollback success.
- Incident toil and support burden.
- Security findings and patch turnaround.
- Cost per successful operation.
- Team onboarding/learning time.
- Upgrade complexity and dependency health.

If a framework speeds up startup yet harms transaction correctness or observability, weigh the overall trade-off. If Kubernetes increases deployment control yet turns the platform team into a bottleneck, the desired outcome has not been met.

### 26.1. Set Review Triggers Before Choosing

Examples:
- If p99 latency misses targets after two tuning cycles, revisit the runtime/database choice.
- If cost per transaction exceeds budget for three consecutive cycles, review architecture/platform choices.
- If the team cannot upgrade versions within support windows, reduce coupling or replace the dependency.
- If workload exceeds tested capacity, run scaling experiments.
- If a vendor changes pricing or APIs, reopen the relevant ADR.

Triggers must suit the decision and be observable. Do not reopen every ADR monthly as empty bureaucracy.

## 27. Common Anti-Patterns

**Picking a framework first, then hunting for a problem to justify it.** Teams get led by tool features and build more complexity than needed.

**"Kubernetes is our architecture."** Kubernetes is a platform/runtime; domain, data, and interaction boundaries still need design.

**"Spring Boot dictates microservices."** Spring Boot can run monoliths, modular monoliths, workers, or standalone services.

**"NoSQL automatically scales better than SQL."** Scaling depends on access patterns, partitioning, consistency, indexing, workloads, and operational design.

**"Kafka means event-driven architecture."** A broker is just infrastructure; event ownership, semantics, idempotency, and workflows make it event-driven.

**"A service mesh solves all communication issues."** It helps with traffic/security/telemetry, yet cannot fix broken contracts or business coupling.

**"The fastest framework benchmark is always best."** Benchmarks omit production realities, ecosystems, skills, security, upgrades, and cost.

**"Use abstractions to avoid all lock-in."** Generic wrappers obscure semantics and cost more than the risks they mitigate.

**"Choosing technology by personal preference."** Preference helps estimate learning curves, yet cannot replace evidence and requirements.

**"Every decision needs architect approval."** Creates bottlenecks and erodes team ownership. Use guardrails and clear decision rights.

**"No documentation needed; the code explains it."** Code omits assumptions, considered alternatives, rejected options, and review triggers.

**"A successful PoC means production-ready."** Demo paths rarely test load, security, failures, backups, upgrades, and on-call.

**"Once chosen, never revisit."** A decision right in an earlier context may become wrong when traffic, organization, or constraints shift.

**"Using many technologies proves flexibility."** Polyglot sprawl raises cognitive load, security patching, and operational skill demands.

**"The platform has the feature, so we must use it."** Unused features with no real demand add unnecessary complexity and cost.

**"Technical optimization is the end goal."** Better latency matters only when it improves user journeys, costs, or risks as intended.

## 28. Exercise: Choosing a Framework and Platform for Order Service

A team is building Order Service with assumed requirements:
- 1,500 requests/s at peak.
- Writing orders and order items must be atomic.
- Payment/Inventory are independent services.
- Order-creation requests must be idempotent.
- `OrderCreated` events must never be lost after order commit.
- Service must deploy independently.
- Team is experienced in Java/Spring.
- Organization already operates PostgreSQL and Kubernetes.
- Currently two engineers share on-call for this domain.

### 28.1. Questions

1. Which items are architectural decisions?
2. Which items are technology/platform choices?
3. Why shouldn't `@Transactional` span Payment and Inventory?
4. Is Kafka needed from day one, or do a managed queue/outbox worker suffice?
5. Can PostgreSQL handle the transaction and query patterns? What PoC is needed?
6. Does Kubernetes add more value than a managed container platform for a two-person team?
7. How do you prove events are not lost after commit?
8. Under what conditions can the framework be swapped without changing public contracts?
9. Which lock-in and upgrade risks belong in the ADR?
10. Which outcomes should be measured post-rollout?

### 28.2. Solution Approach

**Architectural decisions:**
- Order owns order state and schema.
- Local transactions write order/items/outbox atomically.
- An outbox relay publishes events after commit.
- Payment/Inventory are invoked via workflows with timeouts, idempotency, and saga semantics.
- The service has explicit SLOs, data contracts, and an owner.
- Consumers never write directly to Order DB.

**Technology choices:**
- Spring Boot for the runtime/application framework.
- PostgreSQL for the local transactional store.
- Broker/managed queue chosen by retention, throughput, replay, consumer needs, and team operations.
- Kubernetes or PaaS chosen by platform capabilities and on-call capacity.

**Evidence to gather:**
- Integration and concurrency tests.
- Outbox crash/retry tests.
- Load tests under representative traffic.
- Failure simulations with Payment/Inventory.
- Backup/restore and migration rehearsals.
- Cost/operations estimates.

**Post-deployment outcomes:**
- Order completion SLO.
- Duplicate order/payment rate.
- Outbox oldest-message age.
- Change lead time and release coupling.
- p99 latency and connection pool health.
- Cost per successful order.
- Incident recovery and on-call toil.

No single framework, broker, or platform choice fits every organization. Decisions must rest on documented requirements, evidence, constraints, and operational capacity.

## 29. Checklist Before Finalizing a Technology Choice

1. **Problem:** What specific problem is being solved?
2. **Outcome:** Which outcomes will improve, and how will they be measured?
3. **Architecture:** Are boundaries, ownership, interactions, and consistency clear?
4. **Requirements:** Are functional requirements and quality attribute scenarios concrete?
5. **Constraints:** Are hard constraints, soft preferences, assumptions, and non-goals separated?
6. **Alternatives:** Are viable alternatives listed with reasons for rejection?
7. **Fit:** Does the technology match workload, data model, protocol, and scale?
8. **Security:** Identity, authorization, secrets, data residency, and patching?
9. **Reliability:** Timeouts, retries, failover, backups, restores, and SLOs?
10. **Operability:** Monitoring, debugging, on-call, and incident response?
11. **Team capability:** Are skills, owners, and learning/operating time available?
12. **Lifecycle:** Release cadence, support windows, upgrades, and deprecation?
13. **Cost:** Licenses, cloud, network, storage, support, and engineering toil?
14. **Lock-in:** How can API/data/identity/operational dependencies be exited?
15. **Reversibility:** What is the cost of change once many consumers/data depend on it?
16. **PoC:** Which high-risk unknowns require validation?
17. **ADR:** Are context, alternatives, decision, consequences, and review triggers recorded?
18. **Migration:** Rollout, compatibility, rollback, and data movement?
19. **Governance:** Who decides, who is consulted, and who manages exceptions?
20. **Evidence:** Post-rollout, which metrics confirm the choice fits?
21. **Exit trigger:** What conditions will reopen the decision?
22. **Scope:** Is technology serving the architecture, or silently dictating it?

## 30. Key Takeaways

- **Architectural decisions shape structure, boundaries, ownership, interactions, and quality attributes.** Frameworks/platforms are tools to implement and operate those decisions.
- **Never pick frameworks or platforms before understanding the problem and constraints.** Technology names do not replace requirements, SLOs, data contracts, or business semantics.
- **A framework can influence architecture**, yet it does not decide service boundaries, data ownership, consistency, or failure behavior on its own.
- **Platform choices can create long-term constraints** across identity, storage, networking, deployment, and vendor APIs; account for operating models and exit costs.
- **Evaluate technologies using representative workloads, security, reliability, operability, team capability, and total cost**—not bare benchmarks or hype.
- **Separate hard constraints, assumptions, and preferences** so tastes do not masquerade as mandates.
- **ADRs capture rationale, trade-offs, alternatives, and review triggers**, allowing decisions to evolve safely.
- **PoCs should test high-risk unknowns** with explicit workloads, failure cases, measurements, and exit criteria.
- **Stable boundaries make frameworks/platforms easier to swap**, though abstractions are worthwhile only when they deliver real value.
- **Measure post-deployment outcomes:** user journeys, SLOs, change lead time, recovery, security, and cost per unit of useful work.
- **Technology serves architectural and product goals; the number of frameworks, platforms, or tools is never proof of a better system.**
