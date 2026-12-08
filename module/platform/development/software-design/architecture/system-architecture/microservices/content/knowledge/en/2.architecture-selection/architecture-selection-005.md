# Conditions for Continuing with a Monolithic Architecture

## Context and Objectives

When learning about Microservices, the critical question is not only "when should we split into services?" but also **"when should we NOT split yet?"**. A monolithic architecture can be the right, deliberate choice if it meets business needs, operational capacity, and team change velocity.

**Monolith** means the main components of an application are built and deployed as a single unit. That **does not mean** messy source code. A **modular monolith** (a monolith with clear modules) can still separate business domains, enforce dependency rules, and test boundaries while running within a single process or deployment.

After this lesson, learners will be able to:
- Identify conditions where a monolith continues to deliver greater benefits than the cost of migrating to Microservices.
- Distinguish code-organization issues from issues that genuinely require system distribution.
- Use evidence about the product, team, load, operations, and data to make decisions.
- Define thresholds for re-evaluating the architecture and prepare a path for future service extraction.

## 1. First, Clarify What Options Are Being Compared

| Organization style | Characteristics | Points to note |
| --- | --- | --- |
| Unmodularized monolith | Multiple features in one application; dependencies and business boundaries may be mixed | Hard to maintain primarily due to internal design |
| Modular monolith | Single deployment unit, yet separated into clear business modules, internal APIs, and data ownership | Suitable when keeping transactions and operations simple |
| Microservices | Multiple independently deployable services; network communication and separate contracts/data | Increases autonomy, but introduces distribution, consistency, monitoring, and coordination |

Having one repository and one pipeline is not inherently a problem. Conversely, splitting into many services where every change still requires simultaneous deployment and shared data tables does not achieve true autonomy.

**Decision question:** Does the current problem strictly require multiple independent deployment and operational units to solve? If not, prioritize improving structure, processes, and performance within the existing architecture.

## 2. Conditions for Continuing with a Monolithic Architecture

### 2.1. The Product and Business Boundaries Are Still Changing Rapidly

If the team is still discovering requirements, business flows change constantly, and it is unclear which domains have independent lifecycles, splitting into Microservices too early can lock in the wrong boundaries.

**Practical signals:**
- New features routinely alter data, rules, and flows across multiple parts simultaneously.
- Naming, responsibilities, and boundaries between business domains are not yet stable.
- The team frequently experiments, removes, or redesigns features.

**Why a monolith fits:** Adjusting module boundaries, changing data types, and refactoring transactions within one codebase is simpler than updating numerous API contracts, messages, and schemas across independent services.

**How to proceed:** Group code by business capability, clarify internal APIs, and document tightly coupled areas. Preserve flexibility to adjust boundaries as domain understanding matures.

### 2.2. The Team Is Still Small and Coordinates Effectively Directly

If one or a few small teams can understand the system together, align on changes, and release without queuing behind one another, the cost of owning multiple services can outweigh the benefits.

**Practical signals:**
- Changes are quickly agreed upon among those responsible.
- There are not yet multiple teams needing independent release schedules.
- Expertise in infrastructure, security, monitoring, and incident handling is concentrated in a few people.

**Why a monolith fits:** Microservices require the team to additionally manage API contracts, versioning, discovery, networking, per-service CI/CD, permissions, cross-service debugging, and operating more resources. Increasing the number of services does not automatically boost a small team's productivity.

**How to proceed:** Establish per-module ownership, review conventions, and boundary tests. As the organization grows, use data on wait times and change conflicts to decide whether independent deployment is needed.

### 2.3. A Single Deployment Still Meets Release Cadence

If the application can be built, tested, deployed, and rolled back fast enough for business needs, there is no mandatory requirement to deploy parts on separate schedules.

**Practical signals:**
- Releases typically complete within an acceptable window.
- CI/CD is reliable; build and test times can still be further optimized.
- Feature flags, staged rollouts, canary, or blue-green deployments can mitigate risk.
- A change in module A is not frequently blocked by module B.

**How to proceed:** Measure commit-to-production time, deployment failure rate, recovery time, and actual root causes. Invest in a balanced test pyramid, parallel pipelines, change control, and rollback capability before choosing a distributed architecture.

### 2.4. Performance and Scalability Requirements Can Still Be Handled Within a Monolith

Not every high-traffic system needs Microservices. A monolith can run multiple instances behind a load balancer, scaling vertically or horizontally if session state and shared resources are handled properly.

**Practical signals:**
- Latency, throughput, and availability metrics still meet targets.
- Load can primarily be handled via query optimization, indexing, caching, connection pools, or queues.
- Business areas do not yet diverge in scaling needs enough to make scaling the whole app unreasonably expensive.
- The actual bottleneck resides in the database or an external dependency; splitting processes will not solve that bottleneck on its own.

**How to proceed:** Measure P95/P99 latency, CPU, RAM, I/O, lock contention, queues, and query times under realistic load. With Spring Boot, you can scale multiple stateless application instances, externalize sessions if needed, and monitor connection pools and resource limits. Identify causes via profiling and load testing before extracting services.

**Note:** Scaling the entire monolith can waste resources when only one domain is very heavy. This is a signal to consider splitting, but compare over-scaling costs against operating a separate service.

### 2.5. The Business Requires Consistent Data Transactions and Tight Coordination

If multiple steps must enforce business invariants simultaneously, keeping them in one database with local transactions can be simpler and easier to verify.

For example, in an e-commerce system: creating an order and reserving inventory must satisfy the rule "never oversell stock." Within a properly designed transaction boundary, errors can roll back consistently.

When split into multiple services, the same flow may require messaging, idempotency, outbox, compensation, retries, and eventual consistency. These mechanisms are useful when distribution is genuinely needed, but they increase intermediate states that must be handled.

**How to proceed:** Identify business invariants, transaction boundaries, and consistency requirements per flow. Keep local transactions where steps remain tightly bound; avoid stuffing HTTP calls or external payments into long-running database transactions.

### 2.6. Operational Costs and Distributed Complexity Are Not Yet Justified

In a monolith, many calls are internal function calls; in Microservices, they become network exchanges with latency, timeouts, retries, and partial failures.

**Conditions favoring keeping the monolith:**
- The product does not yet require multi-region deployments, multiple fault-isolation tiers, or complex operational tooling.
- There is no on-call team with enough capacity to monitor many services 24/7.
- Budgets for infrastructure, observability, security, and CI/CD should stay focused on product features.
- Quality goals can be met with proper logging, metrics, tracing, and running multiple instances of the same application.

A separate service is only worthwhile when the gains in autonomy, scaling, or fault isolation exceed the costs of networking, contracts, data, operations, and cross-service incidents.

### 2.7. Modules Change Together and Lack True Autonomy

If major changes almost always cut across multiple modules, modules depend directly on each other's data models, and they must release together, physical separation easily creates a **distributed monolith**.

**How to proceed:** Before splitting deployments, decouple dependencies in code: external modules only call public APIs/ports; restrict direct access to each other's tables or entities; clarify data ownership and contracts. Observe co-change frequency to evaluate sensible boundaries.

## 3. Signal Matrix and Evidence to Measure

These conditions are **signals for consideration**, not rigid numeric thresholds for every organization.

| Dimension | Signal to continue keeping the monolith | Evidence to collect |
| --- | --- | --- |
| Product | Business domains are unstable, requiring continuous learning and adjustment | Requirement change history, frequency of boundary shifts |
| Development teams | Good coordination; minimal waiting dependencies between teams | Lead time, review time, and wait time |
| Releases | A single pipeline is fast, safe, and regular enough | Deployment frequency, change failure rate, rollback time |
| Performance | SLOs are met with current optimizations and scaling | P95/P99, throughput, CPU/RAM, DB metrics, load tests |
| Data | Many invariants require local transactions | Transaction diagrams, invariants, failure cases |
| Operations | Component count and costs remain manageable | Incident count, MTTR, on-call hours, infrastructure costs |
| Boundaries | Domains still frequently change and release together | Change coupling, percentage of changes touching multiple modules |
| Security/compliance | One deployment boundary and shared policies meet requirements | Threat model, authorization, auditing, data scope |

For example, "the build takes 18 minutes" is not automatically a reason to split services; determine whether 18 minutes delays release goals, which steps take the longest, and whether they can be parallelized or optimized.

## 4. Keep the Monolith, but Maintain Strong Internal Architecture

Deciding to keep a monolith **does not mean** keeping tangled source code. A modular monolith should have boundaries clear enough that each domain can evolve without arbitrary impact on others.

### 4.1. Organize by Business Capability

Example structure for a Spring Boot application:

~~~text
com.example.shop
  catalog/
    api/
    application/
    domain/
    infrastructure/
  ordering/
    api/
    application/
    domain/
    infrastructure/
  inventory/
    api/
    application/
    domain/
    infrastructure/
  shared/
    observability/
    security/
~~~

Meaning: each domain has clearly defined logic, data, and APIs. The `shared` folder holds only intentional cross-cutting infrastructure; do not turn it into a dumping ground for every entity, rule, or business utility.

### 4.2. Communicate Through Internal Contracts

The ordering module needs to reserve stock, but should not directly read repositories or modify internal entities of the inventory module. It calls a business contract exposed by inventory.

~~~java
// Public contract of the inventory module
public interface InventoryReservation {
    ReservationResult reserve(String productId, int quantity, String orderId);
}

// The ordering module depends only on the contract.
public class PlaceOrderUseCase {
    private final InventoryReservation inventory;

    public PlaceOrderUseCase(InventoryReservation inventory) {
        this.inventory = inventory;
    }

    public void place(String orderId, String productId, int quantity) {
        ReservationResult result =
            inventory.reserve(productId, quantity, orderId);
        if (!result.success()) {
            throw new IllegalStateException("Insufficient inventory");
        }
        // Continue updating order state in the application flow.
    }
}
~~~

This snippet illustrates **dependency boundaries**, not a complete implementation of transactions, concurrency, or idempotency. In a real system, design appropriate transactions, concurrency control for stock updates, and all failure paths.

### 4.3. Establish Rules to Preserve Boundaries

- Each module exposes a minimal API/port; external classes must not directly use internal entities, repositories, or tables without a contract.
- Keep business rules close to the owning domain; avoid circular dependencies between modules.
- Write unit tests for logic, integration tests for database/transactions, and internal contract tests at key boundaries.
- Use architecture tests where suitable, such as package dependency checks with ArchUnit or module boundaries with Spring Modulith.
- Document module owners, interfaces, owned data, emitted events, and usage flows.
- Maintain correlation-ID logging, metrics, and tracing for core flows even inside a single application.

These practices reduce change coupling today and create the option to split deployments if the need arises later.

## 5. Decision Example: Growing E-Commerce Platform

**Assumed context:** A company with 8 engineers across two teams, one Spring Boot application serving cart, orders, inventory, and admin. The application deploys 3 times a week, rollbacks are easy, and current SLOs are met. Orders and inventory require several consistent data operations. The team is continuously changing promotion rules and checkout flows.

**Assessment:**

| Question | Assessment from context | Reasonable action |
| --- | --- | --- |
| Does each domain need its own release schedule? | Not yet; teams align on one schedule | Keep one pipeline, improve test speed |
| Is there a performance bottleneck beyond current scaling? | No evidence yet | Measure P95/P99 and DB queries before changing architecture |
| Are domain boundaries stable? | No; checkout and promotions change frequently | Preserve ability to refactor boundaries in the monolith |
| Would distributing data add risk? | Yes, for inventory reservation rules | Prefer local transactions; clarify invariants |
| Does operational autonomy yield clear benefits yet? | No | Increase independence via modules first |

**Recommended decision in this scenario:** Continue using the modular monolith. Separate boundaries for catalog, ordering, and inventory; restrict cross-module data access; optimize CI/CD; load-test the checkout flow; establish metrics for release duration and incidents.

**When to revisit:** After an observation period, if the catalog team must release independently daily and those changes are regularly blocked by shared releases—or if catalog workload surges such that scaling the entire app becomes disproportionately expensive—evaluate extracting catalog into a separate service. Decisions still require measured data and a clear ownership boundary.

## 6. A Repeatable Decision Process

### Step 1 — State the Problem in Terms of Measurable Impact

Avoid conclusions like "the system is big so we must split" or "Microservices are more modern." Replace them with verifiable statements, such as:

- "A small catalog change routinely waits 4 days to release due to full-system regression testing."
- "Under peak load, checkout flow P99 exceeds SLO despite query tuning and reasonable resource increases."
- "Failures in background report generation degrade ordering API availability."

### Step 2 — Find the Root Cause

Distinguish problems caused by internal design, database issues, release processes, missing tests, missing observability, or genuinely by a shared deployment unit. Do not turn every performance or organizational issue into a service-splitting exercise.

### Step 3 — Try Lower-Cost Solutions

Candidate solutions include:
- Refactoring into modules with clear internal APIs.
- Offloading background tasks to workers/jobs within the same system where appropriate.
- Optimizing indexes, caching, batch processing, pagination, queues, or connection pools.
- Scaling horizontally across instances, managing sessions properly, adding timeouts and bulkheads for external dependencies.
- Parallelizing tests, using feature flags, improving deployment/rollback workflows and ownership.

"Lower cost" must be verified in the actual context; sometimes extracting a single service truly is the more economical choice.

### Step 4 — Compare Benefits Against Distributed Costs

When proposing Microservices, answer: which service is extracted, who owns it, which data belongs to it, how sync/async communication works, how transactions and partial failures are handled, who handles on-call, how much costs increase, and how post-split benefits will be proven.

Include data migration, contract compatibility, parallel operations, migration effort, and rollback costs—not just lines of code or module counts.

### Step 5 — Record the Decision and Set a Review Point

Write a concise Architecture Decision Record (ADR) covering context, options, metrics, rationale, accepted risks, owners, and re-evaluation conditions. Architectural decisions are evidence-backed hypotheses that evolve as needs change.

**Abbreviated ADR example:**

~~~text
Decision: Keep modular monolith for ordering + inventory.
Context: Both domains require consistent transactions; no independent release need yet.
Evidence: SLOs met; release cadence satisfies needs; team ownership clear.
Trade-off: Both domains still share deployment and some runtime resources.
Actions: Restrict internal APIs, test transactions, add metrics.
Revisit when: Measured release coupling or resource contention
              becomes a significant bottleneck.
~~~

## 7. Strong Signals to Consider Changing Direction

Keeping a monolith is a conditional decision, not a promise to stay forever. Consider evaluating service extraction when **multiple validated signals appear**:

1. **Release independence becomes a real requirement:** different domains have distinct owning teams, change cadences, and deployment risks; shared releases cause recurring delays.
2. **Large differences in load or resources:** one domain consumes CPU/RAM/I/O or requires scaling mechanics so different that scaling the whole app is prohibitively costly.
3. **Stronger fault isolation is required:** bugs in one feature repeatedly impact critical features even after applying proper timeouts, resource limits, and process-level isolation.
4. **Business and data boundaries are solid:** inter-domain contracts are relatively stable, ownership is clear, and constant cross-domain queries/updates are unnecessary.
5. **Operational capability is ready:** dedicated CI/CD, observability, alerting, security, incident response, versioning, and data strategies exist for multiple services.
6. **Quantified benefits outweigh costs:** the plan includes measurable criteria, bounded experimentation, a rollback path, and outcome owners.

There is no universal threshold for "how many users, tables, or engineers." Metrics must be interpreted alongside the organization's own load characteristics, costs, and requirements.

## 8. Common Mistakes When Keeping or Abandoning a Monolith

**"A monolith cannot scale."** False. A stateless monolith can scale horizontally across many instances. Actual limits depend on state, databases, bottlenecks, costs, and resource-isolation needs.

**"Moving to Microservices automatically improves code quality."** False. If business boundaries are unclear, distribution can turn code dependencies into harder-to-handle network call chains and transactions.

**"Monolith means modules can freely access each other's tables."** False. Clear logical and data ownership are required even inside a modular monolith; sharing a database does not mean lacking boundaries.

**"One incident in a monolith forces abandoning the architecture."** Insufficient. Analyze the root cause: OOM, slow queries, deadlocks, external dependencies, deployment config, overloaded queues. Several issues can be solved without splitting services.

**"Wait until the codebase is chaotic before splitting."** False. Invest in boundaries and observability early; use data to decide when a boundary should become an independently deployed service.

**"Sharing a database guarantees consistency."** Not necessarily. Transaction boundaries, concurrency, isolation levels, external side effects, and invariant design still must be verified.

## 9. Practical Checklist for Real Systems

Before approving keeping the monolith for the next phase, the team should answer:

- [ ] Can current business capabilities be separated into clear modules and internal APIs?
- [ ] Does a single deployment pipeline satisfy release cadence and rollback needs?
- [ ] Are performance/availability SLOs measured and met, or is there a concrete optimization plan?
- [ ] Have bottlenecks been analyzed with profiling, load testing, and production observability?
- [ ] Have critical transactions and data consistency rules been identified?
- [ ] Can teams collaborate and own code without routinely waiting on other teams' release schedules?
- [ ] Are build, test, scaling, operational, and incident-recovery costs within acceptable limits?
- [ ] Are inter-module dependencies controlled and verified with boundary tests?
- [ ] Have the rationale for keeping the monolith, accepted risks, criteria, and review date been documented?

If many questions cannot be answered, the first step is usually **gathering evidence and clarifying boundaries**, rather than rushing to switch or stay based on intuition.

## 10. Conclusion

Continue with a monolithic architecture when **a single deployment unit still serves product and team needs well**, while the distributed complexity of Microservices does not yet yield commensurate benefits. Key indicators include evolving business boundaries, effective team coordination, shared releases meeting targets, manageable load and SLOs, transactions needing local consistency, and multi-service operational costs not yet justified.

The pragmatic choice is often a **modular monolith with clear boundaries, measured operations, and explicit re-evaluation criteria**. Good architecture solves today's problems while preserving the ability to evolve when new evidence emerges.