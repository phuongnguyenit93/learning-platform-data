# Service Granularity and Why It Is Not Measured by Lines of Code

## 1. What Is Service Granularity?

In microservices architecture, **service granularity** is the degree to which a service encompasses business responsibilities, data, behavior, and related changes. A service may be responsible for a narrow business capability, a tightly related set of rules, or an entire bounded context. Granularity is not equivalent to file size, number of classes, number of endpoints, number of tables, or Lines of Code (**LOC**).

A granularity decision essentially answers:

> **Which responsibilities belong within the same boundary so they can change, protect data invariants, and operate independently with a reasonable level of coordination?**

If split too finely, the system easily ends up making many network calls for a single task, synchronizing multiple contracts, handling distributed transactions, and coordinating multiple release teams. If grouped too coarsely, unrelated capabilities become coupled when modifying, testing, scaling, or deploying.

The goal is not to create the maximum number of services or make every service roughly equal in lines of code. The goal is to find **boundaries coherent enough that owning teams can evolve and operate a business capability reliably**.

## 2. Why Can LOC Not Measure Appropriate Granularity?

### 2.1. LOC Measures Source Text Volume, Not Responsibility

Two services with the same 3,000 lines of code can be very different:

- Service A handles a simple pricing flow but depends directly on data from Checkout, Promotion, and Inventory.
- Service B consists of 3,000 lines managing an independent business rule set, with clear data ownership, stable APIs, and independent deployability.

Service A can cause high coupling despite short code. Service B can have good boundaries despite having the same line count. A 20,000-line service can still be a reasonable bounded context; a 200-line service can still be a “nano-service” with heavy coordination overhead.

### 2.2. LOC Varies by Language and Coding Style

The same behavior can take different line counts in Java, Kotlin, Go, or Python; even two Java developers may use different annotations, libraries, mappers, or abstractions. Collapsing code onto one line does not make the system less coupled. Splitting a method across more lines does not increase responsibility.

Line counts are also affected by:

- Configuration files, DTOs, mappers, entities, and framework boilerplate classes.
- Tests, migrations, documentation, schemas, and auto-generated code.
- How blank lines, comments, minified files, or generated code are counted.
- Reusing a library versus implementing the same behavior in-house.
- Code style policies and package conventions.

If a rigid threshold such as “no more than 2,000 LOC per service” is used, teams easily split mechanically by size without considering business relationships.

### 2.3. LOC Does Not Reveal Distributed Overhead

Splitting one function into two services introduces problems that line counts do not express:

- Authentication and authorization between processes.
- API contracts and version compatibility strategies.
- Serialization, network latency, timeouts, retries, circuit breakers, and bulkheads.
- Idempotency, duplicate message handling, eventual consistency, and compensation/sagas when needed.
- Distributed tracing, correlation IDs, logging, metrics, and alerting.
- Independent deployment, configuration, secrets, autoscaling, on-call, and incident response processes.
- Cross-boundary data flows, data ownership, and schema migrations.

A decision to “reduce 5,000 LOC per service” might increase network hops in the payment path from one internal call to five remote calls. In that case, system quality goals can become harder to achieve.

### 2.4. Where Can LOC Be Useful?

LOC remains useful in the **context of code maintenance**: suggesting modules to review, tracking codebase growth, estimating reading scope, or spotting oversized files. However, LOC is only a secondary indicator, not a criterion for deciding service splits. Never use LOC to prove a boundary has good cohesion or to set a target number of microservices.

## 3. Too Fine-Grained vs. Too Coarse-Grained

| Aspect | Too Fine-Grained | Too Coarse-Grained |
|---|---|---|
| Business decomposition | A transaction must traverse very many small services | Multiple distinct capabilities inside one service |
| Feature changes | Must modify multiple contracts and coordinate deployments | Changing one feature forces testing/releasing the entire service |
| Data | One invariant is split across multiple data owners | Multiple domains share a large model/schema |
| Communication | Many synchronous calls, queues/topics, and failure modes | Fewer network boundaries, yet prone to internal coupling |
| Scaling | Can scale separately, yet platform overhead for many services is high | May have to scale the whole service for one small workload |
| Ownership | Fragmented ownership; on-call and platform burden increases | Multiple teams may contend to modify the same component |
| Operations | Distributed alerts, deploys, configs, tracing, and incidents | Blast radius within the same process can be large |
| Risk | Distributed monolith: separate processes still forced to deploy together | Disguised monolith at the service level: one service holds unrelated domains |

Both extremes cause problems. There is no “standard” size for every company or every bounded context.

## 4. Criteria More Important Than Lines of Code

### 4.1. A Dominant Reason to Change (Cohesion)

Ask: **Do behaviors inside the service typically change for the same business need?**

For example, coupon creation rules, eligibility conditions, and validity management may belong together in the Promotion capability. Conversely, putting tax calculation, email sending, payment, and stock updates into Promotion just because they are all invoked after checkout can create a tangled mix of responsibilities.

How to observe:

- Inspect PR/issue history: how many domains does each change typically touch?
- Compare co-changes across modules in context, excluding formatting campaigns or bulk dependency upgrades.
- Analyze which business terms, decisions, and rules share the same owner.
- Ask SMEs or the Product Owner which rules truly belong to the same capability.

Co-change is a useful signal, but insufficient to merge services if the cause is merely a shared library or common release pipeline.

### 4.2. Bounded Context Boundaries

In Domain-Driven Design, a bounded context defines the scope where a model and business language have consistent meaning. For instance, the word “Order” can carry different meanings in Checkout, Fulfillment, and Billing. Each context may need its own state representation and lifecycle.

Use bounded contexts as a **starting point** for service boundaries, without concluding that one bounded context must be exactly one service. A large context can have multiple deployment units when there is a clear reason; a team can manage several small contexts inside one modular monolith if runtime distribution is not yet needed.

To evaluate boundaries, identify:

1. The business capability the service provides.
2. Which terms and rules the service owns.
3. Which data only this service has write authority over.
4. Events and APIs exposed to other contexts.
5. Which invariants must stay consistent at a given point in time.

### 4.3. Data Ownership and Transactional Invariants

A service should control reads and writes to its core data through valid interfaces. If two services directly update the same table or require the same database transaction for every operation, the boundary may be cutting across a business invariant.

Example:

> When confirming a product reservation, the system must not sell beyond available quantity.

If checking inventory and recording the reservation must always be atomic, splitting them into two independent services can introduce race conditions and require complex protocols. In this case, first determine **who is responsible for protecting the invariant**. There is no rule saying “Inventory must be a service because there is an Inventory table.”

Conversely, an ordering flow may need to coordinate independent contexts like Checkout and Payment. They can communicate via commands/events with idempotency, transaction states, and clear compensation if the business accepts phases of eventual consistency. Split only once consistency requirements are understood and handled.

### 4.4. Independent Change and Deployment

A boundary is valuable when a team can change internal behavior while limiting modifications outside.

Signs of high coupling:

- One PR frequently must edit two repositories simultaneously just to change one rule.
- Changing an internal DTO in A forces B, C, and D to update at the same time.
- Any version of A requires B to be deployed at the exact same version.
- A change in B forces the whole system to stop or share a schema migration.
- Teams cannot roll back independently because data/interfaces break compatibility.

A service can have 30,000 lines of code and still have stable APIs and independent releases. A service with 500 lines of code where every change forces edits to 5 other services very likely has inappropriate granularity.

**Independent deployment does not mean zero dependencies:** contracts, versioning, backward compatibility, and integration testing still must be managed. The goal is to **reduce mandatory coordination**, not expect services to have zero interaction with one another.

### 4.5. Scalability and Distinct Load Characteristics

Splitting a service can be useful if one domain has load characteristics or infrastructure requirements different from the rest:

- Search needs dedicated read throughput and indexing capacity.
- Video processing requires heavy, asynchronous CPU/GPU workloads.
- Checkout needs low latency and high reliability.
- Reporting has batch workloads running during off-peak hours.

However, independent scaling must yield **measurable benefits**. If a service routinely depends on six synchronous calls, scaling that service alone may not improve end-to-end throughput.

Check p95/p99 latency, throughput, resource saturation, failure rate, and cost per transaction before drawing conclusions.

### 4.6. Ownership and Operational Capability

Can a team understand, modify, deploy, observe, and troubleshoot the service? Boundaries must align with operational responsibility and clear owner identification.

Splitting a context into dozens of tiny services can demand too many pipelines, secrets, dashboards, and on-call rotations. If most services are maintained by the same team and always modified together, splitting processes may simply inflate overhead.

Do not mechanically convert team headcount into a number of services. Check whether each service has clear ownership and acceptable real-world operational cost.

## 5. Example: 200 Lines of Code Can Still Be Too Small a Service

Suppose an e-commerce system split an order-processing chain as follows:

```text
Client
  |
Checkout API
  |
  +--> CartValidator
  |
  +--> PromotionCalculator
  |
  +--> ShippingFeeCalculator
  |
  +--> InventoryChecker
  |
  +--> OrderWriter
```

Each component is deployed as a separate process/service, even with each service only around 200–500 LOC. One checkout request requires five synchronous calls. Meanwhile, every change to the cart structure may require updating three contracts, running multiple integration tests, and coordinating deployments.

**What is the problem?** It is not that “a 200-LOC service is wrong.” The problem is that boundaries may have been split by function names, turning a simple business request into a distributed operation with many failure points and difficult independent deployment.

Questions to ask:

- Does each service genuinely own a distinct capability and its own data?
- Do these calculations need independent deployment, scaling, or lifecycles?
- Do they change together because of checkout rules?
- Can they remain internal components of a single context with in-process calls?

A viable option is keeping `CartValidator` and `ShippingFeeCalculator` as internal modules of an appropriate service/context, while splitting Pricing/Promotion only when they have genuine independent ownership, contracts, data, and change cycles.

## 6. Counterexample: 20,000 Lines of Code Can Still Be Reasonable

Consider a **Billing** service of around 20,000 LOC comprising:

- Managing invoices, invoice lines, and issuance lifecycles.
- Invoice adjustment policies, credit notes, and billing schedules.
- Calculating receivable balances, internal reconciliation, and invariant checks.
- Schema migrations, business tests, and provider integration adapters.

If these responsibilities sit within a single bounded context, share data ownership, are operated together by the Billing team, and can release independently from other contexts, then the line count **by itself** is not a reason to split into more microservices.

Of course, if Billing becomes a bottleneck in ownership, distinct load, or release cadence, smaller boundaries can be analyzed further. The basis for splitting must be an **evidenced problem**, not crossing an LOC threshold.

## 7. Evaluating Granularity with a Practical Question Set

Do not optimize a single metric. For each proposed boundary, apply the following questions:

| Perspective | Decision Question | Evidence That Can Be Collected |
|---|---|---|
| Business | Does the service have a clear capability and language? | Domain map, business examples, discussions with domain experts |
| Cohesion | Do internals share the same reason to change? | PR/issue history, code ownership, change clustering |
| Coupling | Does changing one service drag along many other services? | Cross-service PRs, contract changes, release coordination |
| Data | Who owns the schema and invariants? | Data flow, transaction map, schema/table ownership |
| Runtime | Are there too many synchronous calls and chained dependencies? | Distributed traces, request graphs, error propagation |
| Performance | Does each part genuinely need separate scaling under real load? | Throughput, p95 latency, CPU/memory, capacity tests |
| Deployment | Can it deploy/roll back independently while staying compatible? | Pipelines, version history, contract tests |
| Operations | Who handles on-call, debugging, and end-to-end SLOs? | Ownership maps, runbooks, MTTR, incident reviews |
| Cost | Do independence benefits exceed distributed overhead? | Cloud bills, operational staffing, alert and incident counts |

If most answers are unclear, clarify bounded contexts in code before splitting infrastructure.

### Signs to Consider **Merging** Services

- Two services always need to deploy together after minor changes.
- A common request is split into multiple synchronous steps just to invoke very simple functions.
- Data and rules cannot have separate ownership without complicating transactions.
- The same team owns both, with the same lifecycle and load profile, while operational overhead rises sharply.
- The split was based solely on line counts or noun names on the domain model.

### Signs to Consider **Splitting** a Service

- Two parts have distinct responsibilities and business vocabularies, evolving independently.
- Each part has its own data owner, invariants, and stable contracts.
- One part has markedly different load, SLO, or security/compliance requirements.
- Changes in one part are causing release collisions with the remaining parts.
- Teams have sufficient ownership capability and measurable benefits from distribution.

These are **signals to investigate**, not a checklist where a few checkmarks automatically trigger splitting or merging.

## 8. Measuring Granularity via Independence of Change

If directional metrics are needed instead of LOC, the following practical measures can be used.

### 8.1. Cross-Boundary Change Rate

```text
Cross-boundary change rate
  = Number of business changes modifying 2 or more services
    / Total business changes in measurement scope
```

Define consistently what constitutes “one change”: a PR, ticket, or feature. A high rate may indicate poor boundaries, unstable contracts, or unsuitable PR organization. Examine the **root cause** before concluding.

### 8.2. Coordinated Deployment Rate

```text
Coordinated deployment rate
  = Number of releases requiring version synchronization across multiple services
    / Total releases in the analysis scope
```

Do not count incidents where teams happened to deploy at the same time by coincidence. Count only cases where coordinated deployment was **mandatory** for compatibility or data reasons.

### 8.3. Synchronous Hops on Critical Paths

Track the number of service-to-service calls on an end-to-end journey such as placing an order. Alongside hop count, measure **percentile latency**, timeouts, and dependency availability. Do not aim for “0 hops” since some interactions represent legitimate business boundaries; what matters is whether costs and failure modes are acceptable.

### 8.4. Change Lead Time and Reliability

Track lead time for changes, deployment frequency, change failure rate, and recovery time scoped accurately to the service/team. Good granularity must support product and operational goals, rather than merely optimizing a class matrix.

### 8.5. Operational Overhead per Capability

For example: number of pipelines, secrets, dashboards, alerts, and on-call hours per business capability; total cloud and tooling cost per successful transaction. Splitting into many tiny services can increase fixed costs without yielding corresponding independence.

**No universal threshold:** a 15% cross-boundary change rate may be too high for a context meant to be independent, or reasonable for a cross-domain orchestration flow. Tie metrics to system goals and baselines.

## 9. Step-by-Step Approach to Finding Service Boundaries

### Step 1: Map Capabilities, Do Not Start from Directories

Work with domain-knowledgeable stakeholders to identify Checkout, Payment, Inventory, Fulfillment, Catalog, etc. Define inputs, outputs, rules, and terms for each context. Distinguish business capabilities from technical operations like “SaveEntityService” or “EmailFormatterService.”

### Step 2: Document Invariants and Data Owners

For each context, list core data and update operations. Who guarantees “no double payment,” “no overselling inventory,” or “only valid invoices are issued”? Group rules requiring the same transaction into the same control boundary when appropriate.

### Step 3: Analyze Change History

Review 3–6 months of PRs/issues or several recent release cycles (depending on the project). Find pairs of modules frequently edited together, contract changes triggering edits in other services, and features requiring cross-team coordination. Exclude/tag noisy bulk changes.

If two domains are frequently edited together due to a single rule, check whether the boundary splits responsibility. If co-edited due to a shared library or framework upgrade, address it by reducing technical coupling.

### Step 4: Cross-Check Runtime and Deployment

Inspect call graphs, p95/p99 latency, retry/timeout counts, cascading failure points, and shared data. Verify whether services can deploy/roll back separately with backward-compatible APIs or event schemas.

### Step 5: Compare Alternatives

Compare at least:

1. **Keep together in a modular monolith:** clear internal boundaries, in-process calls, no distributed overhead yet.
2. **One service per bounded context:** independent deployment once the context is mature enough.
3. **Split a narrower service:** only when there is a clear need for independence in change, data, load, SLO, or ownership.
4. **Merge overly small services:** when they change, deploy, and process transactions as a single unit.

Evaluate each option against the same KPIs and guardrails, not just service count.

### Step 6: Run a Bounded Experiment

Pick a low-risk business flow, clarify contracts, and add tracing and contract tests. If splitting, use a rollback-capable migration path (e.g., the strangler pattern where suitable). Maintain data and interface compatibility step by step. Avoid sudden data splits that make rollback impossible.

### Step 7: Evaluate and Adjust

After a representative number of change cycles, compare:

- Number of changes requiring edits across multiple services.
- Number of times coordinated deployment was needed.
- Lead time and change failure rate.
- p95 latency and errors on critical journeys.
- Operational costs, alerts, incidents, and on-call burden.

Service boundaries **can evolve**. A right decision in an early phase is not necessarily optimal as business scope, team size, and load change.

## 10. Illustrative Scenario: Splitting Payment from Checkout

Initially, a system has Checkout and Payment modules inside the same application. The team argues that because Payment is only 1,200 lines of code, it is “not big enough to be a microservice.”

Analyze instead of counting LOC:

- **Business:** Payment manages payment requests, transaction states, refunds, and idempotency; Checkout creates and confirms orders.
- **Data:** Payment owns payment attempts and provider states; Checkout owns orders and ordering states.
- **Change:** payment gateway integration policies can change independently of order-creation logic.
- **Operations:** Payment requires separate monitoring, access controls, and release schedules.
- **Interaction:** Checkout still must coordinate payment states; pending/succeeded/failed flows, duplicate callbacks, and explicit timeouts must be designed.

In this hypothetical scenario, Payment **can** be a separate service if independent deployment/ownership benefits are large enough and the team can handle asynchrony, consistency, and operations. Having only 1,200 LOC does not invalidate that boundary.

Conversely, if Checkout and Payment always change together because they share a schema and lack separate data ownership, physically splitting before resolving data boundaries can produce a distributed monolith.

### Hypothetical Comparison Table

| Measured Metric | Before Change | After Trial Split | Meaning to Examine |
|---|---:|---:|---|
| Share of Payment changes requiring Checkout edits | 65% | 20% | Sign of reduced change coupling |
| Payment releases requiring co-deployment with Checkout | 70% | 10% | Independent deployability improved |
| Checkout journey p95 | 450 ms | 520 ms | Latency cost increased; compare against SLO |
| Payment error rate | 0.15% | 0.14% | Reliability guardrail has not degraded |
| Operational cost per 1,000 payments | 100 units | 125 units | Overhead rose; weigh against benefits |

**All figures in the table are illustrative**, not standard microservices benchmarks. If independent release goals are met yet latency breaches SLOs or costs outweigh benefits, the conclusion may be to optimize the design, adjust boundaries, or revert to a simpler option.

## 11. Java Example: Same Functionality, Different Boundaries

Consider an operation “calculate cart total”:

```java
public final class CheckoutCalculator {
    private final PricingPolicy pricingPolicy;
    private final TaxPolicy taxPolicy;

    public Money calculate(Cart cart) {
        Money subtotal = pricingPolicy.subtotal(cart.items());
        Money tax = taxPolicy.tax(subtotal, cart.destination());
        return subtotal.plus(tax);
    }
}
```

Here, `PricingPolicy` and `TaxPolicy` can be **objects/modules within the same process**. Short code does not force them into three services. Turning every policy into a service merely because “each class has one responsibility” forces checkout to add network communication and contract governance while potentially delivering zero independent value.

However, if pricing and tax belong to two genuinely distinct bounded contexts, with separate ownership, regulatory cycles, data, and deployment needs, splitting may make sense. In that case, APIs/events, input data, consistency, and final result accountability must be designed.

**The Single Responsibility Principle does not mean “every class/method is a microservice.”** From class level to service level, the unit of “reason to change” must be viewed in organizational and business context.

## 12. Common Misleading Counterexamples

**“A microservice is a service with fewer than N lines of code.”** There is no universal number N. Line counts do not measure data ownership, business cohesion, deployability, or distributed costs.

**“Every database table is a service.”** Tables may jointly serve one invariant or belong to one aggregate. Splitting tables into services does not equate to separating bounded contexts.

**“Every UI screen feature is a service.”** One screen may aggregate data from multiple contexts; conversely, multiple screens may use the same business capability.

**“Having multiple repositories means good microservices.”** Multiple repositories can still suffer from version lockstep, shared databases, or simultaneous deployments.

**“Any service with many LOC must be cut in half.”** A context can be large due to complex rules yet still be well-cohesive. First inspect internal cohesion and cost of change.

**“Any service with small LOC must be merged.”** A small adapter owning a security boundary or independent event stream can have valid operational reasons to stay separate. Base decisions on goals and trade-offs, not LOC as the sole signal.

**“Splitting smaller automatically scales better.”** Many network hops, shared databases, and shared bottlenecks can worsen scaling. Measure end-to-end workloads.

**“Merging services automatically reduces coupling.”** Merging runtimes can reduce network calls yet retain messy internal design if boundaries, APIs, and ownership are not clarified.

## 13. Service Granularity Decision Record Template

Use a short Architecture Decision Record (ADR) so decisions remain reviewable:

```markdown
# ADR: Boundary and Granularity for <business capability>

Context:
- Business capability and bounded context:
- Owning team:
- Measured problem:
- Evidence from PRs/issues, runtime, and operations:

Data and Transaction Boundaries:
- Data owned by this component:
- Invariants to preserve:
- Interactions with other contexts:
- Contracts and compatibility requirements:

Options:
1. Keep together in modular monolith
2. One service for the context
3. Split out a separate part
4. Merge existing services

Trade-offs per Option:
- Cohesion / independent change:
- Data / consistency:
- Runtime / latency / resilience:
- Scaling / cost:
- Ownership / operations:

Decision and Rationale:
Assumptions to Validate:
Baseline / Target KPIs:
Guardrails:
Experiment and Rollback Plan:
Review Date:
```

LOC may be recorded in the ADR to describe current scale, but **never use LOC in place of decision rationale**.

## 14. Practice Exercise

A SaaS product has three components:

- **TenantProfile:** 600 LOC, changed 9 times in three months, with 8 changes requiring edits alongside Billing due to a shared schema.
- **Billing:** 22,000 LOC, changed 20 times, owns invoices, reconciliation, and charging, and deploys independently.
- **Notification:** 4,000 LOC, changed 15 times, handles email/SMS delivery, runs queue workers, and needs separate scaling during peak periods.

The engineering team proposes splitting Billing into 11 services of 2,000 LOC each, while keeping TenantProfile merged because it is “too small to split.”

Answer the following:

1. Why is splitting Billing into equal-sized services by LOC insufficiently justified? List at least three risks.
2. For TenantProfile, what does 8 out of 9 co-changes with Billing suggest? What evidence should be inspected before choosing to merge or split?
3. What independence reasons matter more for Notification than its 4,000 LOC?
4. Propose two boundary structures: one prioritizing a modular monolith, and one prioritizing service extraction where operational needs are clear.
5. Choose three KPIs and two guardrails to validate the approach across several release cycles.

Hint: examine data ownership, reasons to change, deployment independence, runtime coupling, workloads, and costs rather than looking for the “right” LOC number.

## 15. Pre-Lockdown Granularity Checklist

- [ ] Identified business capabilities and the language of each bounded context.
- [ ] Designated a clear owner for important data and invariants.
- [ ] Checked whether common changes are scattered across multiple services.
- [ ] Mapped synchronous calls, events, and cross-domain transactions.
- [ ] Considered impacts on latency, cascading failures, and consistency.
- [ ] Justified any need for independent deployment or scaling.
- [ ] Clarified team responsibilities, on-call, contracts, and SLOs.
- [ ] Compared operational costs against expected benefits.
- [ ] Prepared a pilot plan, baseline measurements, guardrails, and rollback path.
- [ ] Avoided using lines of code as a primary criterion or service-splitting threshold.

## 16. Key Takeaways

**Service granularity is a decision about responsibility boundaries and degree of independence, not dividing total LOC by a number of services.** A small service can be tightly coupled to its neighbors; a large service can still have high cohesion. Choose granularity through understanding bounded contexts, data ownership, invariants, change history, runtime behavior, deployability, and operational cost. Optimize for **safe and sufficiently independent business change**, then validate with real metrics.
