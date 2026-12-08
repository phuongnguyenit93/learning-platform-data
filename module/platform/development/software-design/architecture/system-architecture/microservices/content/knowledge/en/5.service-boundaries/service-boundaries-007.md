# Extracting Services When There Is Evidence of Independent Change Needs

> **Principle:** Never split a module into a microservice merely because the codebase has grown large, the diagram has many boxes, there are many APIs, or the organization wants to “use microservices.” Consider extracting when there is **recurring evidence** that a business capability needs to change, release, scale, or operate on its own lifecycle, while business and data boundaries can be established clearly enough that benefits outweigh distributed costs.

This lesson belongs to the **service boundaries** topic. The focus is deciding **when** to extract and **based on what evidence**, not merely moving a Java package into a new Spring Boot project.

## 1. Expected Outcomes

After this lesson, you can:

1. Explain why module boundaries, bounded contexts, deployment units, and microservices are related yet not identical concepts.
2. Recognize real signals of independent change needs, distinguishing them from a subjective feeling that “the monolith is too big.”
3. Gather evidence from commit history, pull requests, releases, incidents, system load, staffing, and business requirements.
4. Evaluate an extraction candidate by expected benefits, business cohesion, data ownership, and distributed overhead.
5. Plan a safe incremental extraction with compatible contracts, data ownership transfer, and clear rollbacks.
6. Analyze scenarios and know when **keeping a modular monolith** is the right decision.

## 2. Why Does “Can Be Split” Not Equal “Should Be Split”?

Suppose an e-commerce system has these modules:

~~~text
commerce/
  catalog/
  pricing/
  promotion/
  ordering/
  inventory/
  payment/
  fulfillment/
~~~

The code is sensibly partitioned by business domain. This can be a **modular monolith** running in one Spring Boot process and deployed as one artifact. When the Catalog module edits product descriptions, the application rebuilds and releases the whole artifact. Still, that is not automatically a bottleneck worth paying distributed architecture costs for.

Extracting Catalog into a Catalog Service adds substantial work:

- Building explicit REST/gRPC/message contracts in place of internal method calls.
- Handling timeouts, retries, idempotency, network failures, and undetermined states.
- Planning data ownership, migrations, and preventing cross-service database access.
- Setting up separate CI/CD, configurations, secrets, metrics, tracing, alerts, and version management.
- Managing cross-area consistency through events, read models, or orchestration workflows.
- Operating and troubleshooting across multiple deployment units.

If Catalog rarely changes, every change involves Ordering, scaling is not an issue, and the team has only a few developers, splitting can increase costs without delivering added value.

**The deciding question:** Which form of independence is missing, what concrete damage does its absence cause, and will moving that boundary into a separate deployment genuinely resolve that damage?

## 3. What Does “Independent Change” Mean?

Independence does not mean “two services never call each other.” In business systems, capabilities still must coordinate. Independence can be examined along several dimensions:

| Dimension | Practical Question | Example |
| --- | --- | --- |
| **Business** | Can a rule change within a clear scope of responsibility? | Changing loyalty-point math without editing ordering logic |
| **Source code** | Does changing this module force edits in many other modules? | Adding a Pricing rule does not alter Ordering entities |
| **Testing** | Can contracts and behavior of this part be verified in relative isolation? | Pricing has dedicated unit/component/contract tests |
| **Release** | Can a compatible change reach production without redeploying other parts? | Releasing Pricing this week while Ordering stays on its old version |
| **Resource scaling** | Is there a distinct scaling need large enough to justify separate infrastructure? | Search needs heavy CPU; Ordering prioritizes consistency |
| **Operations/incidents** | Can faults be contained, observed, and recovered without taking down other parts? | Search failing does not halt the payment flow |
| **Organization** | Is there a clear owning team with a distinct change cadence? | Logistics team ships warehouse-selection rules multiple times a week |

A service can depend on results from another service in a business flow, yet when **contracts remain stable**, internal implementation changes and releases can still happen independently.

Conversely, even when split into separate processes, if every schema change requires three teams to edit code and deploy on a locked schedule, the system still suffers high **change coupling**. That is the hallmark of a distributed monolith.

### 3.1. Distinguishing Independent Change from Independent Deployment

**Independent change** is the ability to evolve rules and implementation with minimal impact on other components. **Independent deployment** is the ability to push a new version of a unit into its own runtime environment. The two reinforce each other without replacing one another.

For example, a modular monolith can have great boundaries: editing Pricing only touches Pricing code, and module contracts stay stable, even though release is still one JAR. If shared releases cause no delays, the gain from independent deployment is small. Splitting then is not necessarily beneficial.

Conversely, three services with separate CI/CD pipelines that import a `shared-domain.jar` with volatile entities, or write to the same schema, still must change together. Having “independent deployment” on a pipeline diagram does not guarantee genuine independent change.

### 3.2. Independence Is Relative

No architecture eliminates changes that cut across multiple domains. For example, adding an international ordering model may touch Pricing, Tax, Ordering, Payment, and Fulfillment simultaneously; coordination is necessary. The goal is ensuring changes **belonging to a single domain** do not continually drag other domains into edits or releases.

## 4. Evidence Must Come from Reality, Not Diagram Box Counts

The signals below merit investigation. A single signal on its own is a **hypothesis**, not a verdict to split a service.

### 4.1. Change and Release History

Inspect recent changes over a window representative of the product's rhythm, such as 8–12 weeks or several release cycles. That window is an **example**, not a mandatory standard.

Useful indicators:

- How many pull requests touch only a single domain?
- How often does editing module A force editing module B due to a shared contract or data type?
- How often do changes in A wait on B's release?
- Are there recurring meetings or “release trains” coordinating otherwise unrelated components?
- Has rolling back component A forced rolling back independent features in B?
- Do overlapping changes occur because **business rules genuinely intertwine**, or because code/schemas are tangled?

Counting commits is insufficient: a large PR might touch many files for formatting, mechanical refactoring, or cross-cutting features. Tie changes to **business reasons and concrete dependencies**.

### 4.2. Bottlenecks from Divergent Release Cadences

For example, Pricing needs daily campaign updates, whereas Ordering undergoes regression testing and releases biweekly. If an urgent pricing fix can ship only after the “shared release” stabilizes, waiting time is a measurable cost.

Conversely, if both change for the same campaigns and require joint end-to-end business testing, splitting services may not reduce time to market.

**Evidence stronger than intuition:** record time from “code ready” to production, wait reasons, blocked teams, delayed releases, and tangible consequences.

### 4.3. Incidents and Blast Radius

For instance, Search's batch indexing spikes CPU and slows down the checkout API. If isolating Search reduces risk and enables dedicated resource planning, that is a concrete operational signal.

However, one module crashing the whole application **might** be solvable via pool limits, queues, circuit breakers, query tuning, or better module structure without splitting processes. Before extracting, pinpoint the root cause and compare simpler remedies.

### 4.4. Distinct Scaling Needs

A reporting service may process millions of records overnight while payments demand steady latency. Running them together forces scaling the entire system for the heaviest job, wasting resources or causing load interference. Isolating workloads can pay off when backed by measurements.

Observe CPU, memory, I/O, database connections, queue depth, latency, throughput, and cost. “This module has many endpoints” or “traffic looks high” is not solid scaling evidence.

### 4.5. Distinct Policy and Lifecycle Needs

One domain may require isolated security, data residency regions, log retention, approval workflows, or markedly different SLAs. These requirements can contribute to an extraction decision, while still requiring assessment of data boundaries, contracts, and separate operational costs.

### 4.6. Maturity of Business Boundaries

A candidate may change constantly because *the domain is not yet well understood*. Splitting prematurely into rigid network APIs turns wrong assumptions into hard-to-change distributed contracts. Often keeping internal modules, iterating with domain experts, and refining the ubiquitous language is a better move.

**Key evidence is not just “needs frequent changes,” but also “knowing what is allowed to change independently and what must remain under the same invariant.”**

## 5. Minimum Evidence Package for a Split Decision

Instead of starting with a “monolith vs. microservices” debate, build a dossier for each candidate.

| Evidence Area | How to Collect | What to Confirm |
| --- | --- | --- |
| Business ownership | Domain expert interviews, use case specs, rules | Clear capability and accountability boundaries |
| Code changes | PRs, commits, dependency graphs, module architecture | Changes mostly localized; coupling can be untangled |
| Releases | Release logs, pipelines, approvals, blocker notes | Real cost of waiting on shared releases |
| Incidents | Incident reports, tracing, error budgets | Need for fault isolation or separate recovery |
| Load/resources | Metrics, profiling, infrastructure billing | Significant scaling or resource profile differences |
| Data | ERDs, migration history, read/write access | Clear write authority and ownership migration path |
| Contracts | Consumer inventory, DTO/API/event schemas | Compatibility maintainable during separate releases |
| Operational readiness | CI/CD, alerts, on-call, observability | Team and processes ready for distributed operations |

A strong extraction dossier answers three questions:

1. **What is the observed problem?** Example: seven Pricing releases waited on Ordering over two months.
2. **How will splitting eliminate the root mechanism?** Example: Pricing owns price tables and the quote contract, allowing independent rollouts without rebuilding Ordering.
3. **What are the new costs and risks?** Example: pricing call latency, unit-price consistency, timeouts, data ownership, separate monitoring and operations.

If question 2 cannot be explained clearly, adding another deployment may merely shift coupling from compile-time to runtime.

## 6. Example: Should Pricing Be Extracted from Ordering?

Suppose an e-commerce Spring Boot system has two modules inside one application:

~~~text
Commerce application
  |-- Ordering module
  |     |-- CreateOrder
  |     |-- ConfirmOrder
  |     +-- Order history
  |
  |-- Pricing module
  |     |-- Price lists
  |     |-- Customer segment rules
  |     +-- Campaign pricing
  |
  +-- Shared application deployment
~~~

### 6.1. Observed Facts

**Hypothetical illustrative scenario**, not measurements from a production system:

- Over 10 weeks, the Pricing team made 32 policy changes, 25 of which required zero changes to ordering rules.
- 9 Pricing releases were delayed because Ordering's regression suite had not finished.
- Two urgent price-bug fixes had to wait for the shared deployment window.
- Pricing code already has a clear domain model: `PriceList`, `PriceRule`, `PriceQuote`, `PriceValidity`.
- Order lines need snapshots of confirmed prices rather than continually relying on current live prices.
- Operations already has suitable tracing, alerting, pipelines, and on-call capacity.

These facts suggest a **potentially valuable independent change need**. Yet before extracting, verify whether Ordering runs `JOIN`s directly against Pricing tables or shares transactions writing `PriceQuote`, and whether the pricing contract fits latency/availability constraints.

### 6.2. Defining Business Boundaries

**Pricing Context** owns pricing policies and returns quotes for meaningful business inputs: product SKUs, market, customer segment, effective timestamp, and currency.

**Ordering Context** owns Orders, ordering lifecycles, and accepted price snapshots. Order never directly edits Pricing's `PriceRule`. At checkout, Ordering requests a valid quote and decides whether to accept the purchase offer under ordering policies.

An example communication contract:

~~~text
Request:
  customerSegment: "LOYAL"
  market: "VN"
  currency: "VND"
  items:
    - sku: "SKU-123"
      quantity: 2

Response:
  quoteId: "Q-2026-1001"
  effectiveUntil: "2026-11-11T15:30:00+07:00"
  currency: "VND"
  lines:
    - sku: "SKU-123"
      quantity: 2
      unitPrice: 195000
      lineTotal: 390000
  total: 390000
~~~

Details are illustrative only. Real contracts must define rounding, tax, promotions, quote validity guarantees, and expired-quote handling. Currency amounts are study examples.

### 6.3. Expected Benefits and Success Criteria

If Pricing can change implementation or pricing rules and release independently while Ordering stays on a compatible contract, shared-release wait times drop. Ordering stores accepted snapshots so order history does not shift when live price lists change.

When Pricing times out, however, Ordering must have a business fallback: report pricing unavailable, pause checkout, allow valid verified quotes, or apply another policy. Never fall back to “price 0” or unauthorized stale prices merely to complete the request.

**Outcomes to verify:** times Pricing waited on Ordering, merge-to-production time, cross-domain incidents, checkout latency, quote error rate, and post-split operational cost.

## 7. Counterexamples: When Not to Extract Yet

### 7.1. A 100,000-Line Module

Large code volume signals a need to inspect architecture quality, yet does not by itself justify a separate deployment. You can split packages, enforce module boundaries, break circular dependencies, improve tests, and decompose bloated classes first.

### 7.2. “One Bounded Context = One Microservice”

A bounded context is a **boundary of domain models and language**; a microservice is a decision about an execution/deployment and operational unit. A bounded context can be a module inside a monolith. A microservice may house part of a model or adjust boundaries for practical scale. One-to-one mapping is a common option, not a mandatory rule.

### 7.3. Domains Co-Changing Around a Shared Invariant

If `InventoryReservation` and `StockLedger` must always commit consistently to prevent overselling, splitting them into two services just because they are two tables forces invariant enforcement over the network. Identify aggregates and transaction boundaries; components needing atomic consistency generally belong in the same ownership boundary.

### 7.4. Team Lacks Operational Capacity for Multiple Services

If logs, tracing, alerts, secrets, pipelines, rollbacks, and contract versioning are not yet well managed, splitting can turn straightforward local bugs into hard-to-reproduce distributed incidents. Strengthen operational foundations or pilot a low-risk candidate first.

### 7.5. Demanding Scale Without Measuring

High CPU may come from missing query indexes or connection-pool settings rather than shared deployment architecture. Splitting services before profiling can keep the bottleneck intact while adding network overhead.

### 7.6. Splitting by Technical Layers

~~~text
Client -> Controller Service -> Business Service
        -> Validation Service -> Repository Service -> Database
~~~

This is typically a chain of technical layers pushed over the network. None of the services represents an independent business capability, and every use case change still touches every layer. Process separation does not solve change coupling.

## 8. Distinguishing Symptoms, Root Causes, and Remedies

One symptom can have multiple remedies. Before splitting, ask whether the problem can be fixed at lower cost while meeting the goal.

| Symptom | Root Cause to Verify | Simpler or Parallel Remedies to Try First |
| --- | --- | --- |
| Slow releases | Slow test suites, sequential pipelines, broad approval gates | Selective justified tests, CI optimization, feature flags |
| Change in A edits B | Large shared models, reverse dependencies, blurry ownership | Extract interfaces, redesign modules and contracts |
| Poor performance | N+1 queries, contention, blocking I/O | Profiling, controlled caching, indexes, resource pools |
| Cascading failures | Missing timeouts, shared pools, unbounded retries | Bulkheads, timeouts, backpressure, isolation |
| Staffing overlap | Unclear team boundaries and domain ownership | Clarify responsibilities, audit dependencies |
| Migration collisions | Multiple modules writing the same table | Assign one data owner, redirect write paths |
| Feature needs separate release | Shared artifact and genuine release-cadence gap | Consider extracting deployment once boundaries stabilize |

Evaluate options by **how they resolve the underlying mechanism**, not technology trends. If pipeline tuning removes most wait time, extraction may no longer be urgent.

## 9. An Architectural Decision Framework

Plot two axes:

- **Need for independence:** evidence of distinct change frequency, release delays, resource divergence, fault isolation, or operational compliance.
- **Readiness for safe separation:** clarity of bounded contexts, data ownership, contracts, invariants, and operational maturity.

| | Low Readiness to Separate | Relatively High Readiness to Separate |
| --- | --- | --- |
| **Low Need for Independence** | Keep in monolith, clarify module boundaries | Keep clean modules; extract only when new value appears |
| **High Need for Independence** | Prioritize untangling data/code coupling, measure, clarify domain | Strong candidate for controlled microservice extraction |

The matrix aids discussion rather than acting as a “score threshold triggers split” algorithm. For instance, a domain needing extraction for regulatory compliance may be prioritized even while code remains coupled, requiring upfront investment in decoupling before migrating live data.

An extraction proposal should capture these fields:

~~~text
Candidate: Pricing Context
Business owner: Team accountable for pricing policies
Observed pain: Independent price changes blocked by Ordering releases
Evidence window: 10 weeks
Evidence: PR counts, release wait counts, incidents, latency, cost
Bounded context: prices, rules, quotes, and validity
Data owner: Pricing is source of truth for policies/quotes
Consumers: Ordering, Catalog, Support
Contract: QuoteRequest/QuoteResponse, price-update events if needed
Consistency: Ordering stores accepted price snapshot
Failure behavior: timeouts, quote expiry, duplicate requests
Operational owner: team responsible for CI/CD and on-call
Alternatives: modular boundary + release process improvements
Expected benefit: reduced wait time for Pricing releases
Expected cost: networking, consistency, operations, migration
Rollback strategy: keep controlled legacy read path during transition
Decision: split / defer / gather more evidence
Review date: after an agreed observation cycle
~~~

Do not apply universal rules of thumb like “more than 5 releases/week requires splitting.” Decisions depend on wait costs, risk, and team size in each system.

## 10. Major Risks When Turning a Module into a Service

### 10.1. Data Boundaries

If Ordering and Pricing currently both write to `price_rules`, moving the Pricing package into another application does not establish ownership. You must define **who holds write authority** and which access path is the official contract.

A service may share a database server at the infrastructure level during transition, yet must not share write privileges or depend directly on another's internal schema. Database-per-service emphasizes ownership and independent evolution, not strictly a dedicated physical server per service.

### 10.2. Data Consistency and Transactions

In a monolith, a use case can wrap multiple repositories in one ACID transaction. After splitting, operations across two databases generally cannot assume atomic commits.

For example, Ordering creates an Order and asks Inventory to reserve stock:

1. Order moves to `PENDING`.
2. Ordering issues `ReserveStock` with an idempotency key.
3. Inventory decides whether stock can be reserved or rejected and persists the outcome durably.
4. Ordering receives the result and transitions to `CONFIRMED` or `REJECTED` per business policy.
5. For timeouts or uncertain outcomes, use status queries, safe retries, and reconciliation.

Use transactional outboxes for messages originating from local transactions, and Sagas when workflows need compensation steps. Never assume sequential HTTP calls form an automatic distributed transaction.

### 10.3. Contracts and Compatibility

If Pricing Service renames `amount` to `unitPrice` while Ordering still uses the old contract, independent deployments can break checkout. A contract evolution strategy is required:

- Make non-breaking changes for existing consumers whenever possible.
- Add new fields with clear defaults without changing legacy field semantics.
- Contract tests verify consumer expectations and provider compliance.
- Deprecate old fields on a schedule; delete only after confirming consumers migrated.
- Never publish JPA entities or database schemas directly as API contracts.

### 10.4. Network Reliability

New failure modes include timeouts, dropped connections, lost responses despite server-side success, duplicate requests/events, and retry storms. Design timeouts, bounded retries, backoff, idempotency, rate limits/bulkheads, and business-level alerting. **A timeout means an unknown outcome, not failure.**

### 10.5. Observability and Change Control

A checkout failure can traverse Ordering, Pricing, Inventory, and Payment. Tracing with correlation IDs, endpoint and business-outcome metrics, per-service logs, health checks, audit trails, and runbooks pinpoint root causes. Separate deployments without end-to-end observability can sharply inflate incident resolution costs.

## 11. Step-by-Step Extraction Process: From Stable Module to Separate Deployment

The workflow below applies to a candidate with credible evidence and clarified boundaries. This is an **illustrative roadmap**; actual ordering can adapt to data risk.

### Step 1 — Lock Measurable Goals

For example: cut wait time to ship Pricing rules to production, or isolate indexing load from checkout. Record baselines, success criteria, and safety guardrails such as latency, consistency, and error rates. Never set a goal simply to “create another service.”

### Step 2 — Clarify Domain Boundaries in Existing Code

Separate Pricing Context and Ordering Context by language, rules, models, and data sources. Forbid other modules from directly touching Pricing's implementation or tables. Inside a modular monolith, use interfaces as communication ports.

~~~text
Before:
Ordering -> PricingJpaRepository -> shared pricing tables

Boundary-first:
Ordering -> PriceQuotationPort
               |
               v
          Pricing module implementation
~~~

If clean boundaries cannot be achieved in-process, moving them over the network usually makes dependencies harder to fix.

### Step 3 — Design Consumer-Driven Contracts

Define which commands/queries/events are exchanged, minimal payloads, versions, errors, timeouts, idempotency, and semantics. Avoid exposing raw internal Pricing objects.

An example port interface in Ordering:

~~~java
package example.ordering.application;

import java.time.Instant;
import java.util.List;

public interface PriceQuotationPort {
    PriceQuotation quote(QuoteRequest request);
}

public record QuoteRequest(
        String customerSegment,
        String currency,
        List<QuoteLineRequest> lines) {}

public record QuoteLineRequest(String sku, int quantity) {}

public record PriceQuotation(
        String quoteId,
        String currency,
        long totalMinorUnits,
        Instant expiresAt) {}
~~~

`totalMinorUnits` represents the currency's smallest unit; currency and rounding policies must be specified in the actual contract. Code illustrates an inter-context interface only, not a complete production program.

### Step 4 — Allow Swapping Implementations via Adapters

Inside the monolith, the Pricing module can implement `PriceQuotationPort` directly. Upon extraction, Ordering keeps the port and swaps in an HTTP/gRPC client adapter.

~~~text
Phase A:
OrderApplicationService -> PriceQuotationPort
                              |
                              v
                      In-process Pricing adapter

Phase B:
OrderApplicationService -> PriceQuotationPort
                              |
                              v
                         HTTP client adapter
                              |
                              v
                         Pricing Service
~~~

This keeps Order's domain free of direct dependency on vendor DTOs, exceptions, or REST clients. Network contracts must still carry clear business semantics; merely wrapping a repository call in HTTP does not create a business boundary.

### Step 5 — Separate Data Ownership Before Retiring Legacy Paths

Map all readers, writers, and cross-module `JOIN` queries. Define who has write authority over prices and quotes, and who only holds snapshots. Design a migration plan covering data copy/backfill, temporary sync, integrity verification, cutover, and disabling old write paths.

Avoid two parties **both holding write authority** without explicit reconciliation rules. If using dual-writes or CDC during transition, specify the source of truth, duplicate/drift handling, and reconciliation. Data migration is usually the riskiest part of extraction.

### Step 6 — Build an Independent Operational Path

Set up build/deploy pipelines, appropriate configs/secrets, metrics, tracing, alerts, health checks, and rollbacks for Pricing Service. Confirm ownership, on-call, and runbooks. Run contract tests against consumers still on older versions.

### Step 7 — Shift Traffic Under Control

Use routing or feature flags to shift a subset of requests from the in-process adapter to the new service adapter if business rules permit. Monitor quote discrepancies, latency, errors, and timeouts. Choose canary, shadow reads, or gradual traffic shifts depending on operation safety.

**Warning:** shadow reads are safer for query operations; never duplicate side-effecting operations such as charging money, recording orders, or reserving stock solely to compare two systems.

### Step 8 — Remove Old Coupling and Verify Goals

Once the new service is confirmed as the source of truth, remove direct writes/queries to old tables, legacy code, old adapters, and temporary migration paths. Verify whether Pricing genuinely releases independently and whether the original pain dropped. If not, the cause may lie in organizational processes or contracts that remain overly coupled.

## 12. A “Before/After” Example via Release Behavior

### Before Extraction: Release Coupling

~~~text
Change Pricing rule
  -> Modify Pricing module
  -> Rebuild Commerce application
  -> Run shared regression suite
  -> Wait for Ordering release approval
  -> Deploy one Commerce artifact
~~~

Significant downside arises only if waiting, test scope, or shared release risk is a **measured, recurring problem**. One artifact can remain suitable when release cycles are short and pipelines are stable.

### After Well-Designed Extraction: Independent Change via Stable Contract

~~~text
Change Pricing rule
  -> Modify Pricing Service internal implementation
  -> Run Pricing tests + consumer contract tests
  -> Deploy Pricing version N+1
  -> Ordering keeps running version M
  -> Monitor pricing outcome and checkout health
~~~

Conditions: Ordering still understands the existing contract; Pricing owns its data/logic; no shared migration forces Ordering to bump versions. Changes genuinely affecting both sides still require joint design coordination.

### After Flawed Extraction: Distributed Monolith

~~~text
Change Pricing rule
  -> Modify Pricing Service schema
  -> Modify Ordering shared entity/SQL
  -> Modify Promotion shared entity/SQL
  -> Publish new common-model library
  -> Deploy all services in a coordinated window
~~~

Every component stays locked to one schedule; networking and operational overhead were added without achieving independent value.

## 13. Measuring Before and After Architectural Changes

Measurement must tie directly to **stated goals**, avoiding metrics picked merely because they are easy to count.

| Goal | Baseline Needed | Post-Extraction Tracking |
| --- | --- | --- |
| Reduce release wait | Domain change lead time, shared release wait, blockers | New lead time, independent release count |
| Reduce cross-edits | PRs touching multiple modules from coupling | Localized change ratio, contract breaking changes |
| Fault isolation | Incidents in one domain hitting other domains | Blast radius, cascading error rate, MTTR |
| Separate scaling | CPU/RAM/DB load per workload, cost | Scaling behavior, capacity/cost, p95/p99 latency |
| Autonomy | Handoff steps and frequent multi-team coordination | Changes requiring multi-team approval/sync |
| System stability | Error rates, SLOs, rollback frequency | Failures/retries, drift states, reconciliation rate |

**Hypothetical** example figures:

~~~text
Before extraction (8 weeks):
  Pricing-only business changes: 18
  Releases blocked by unrelated regression/release window: 7
  Median waiting time: 4 days
  Checkout p95: 420 ms

After extraction (8 weeks):
  Pricing-only business changes: 21
  Releases blocked by unrelated regression/release window: 1
  Median waiting time: 0.5 day
  Checkout p95: 470 ms
~~~

Do not declare “unqualified success” just because wait times dropped: checkout latency rose, so inspect SLOs, customer impact, and infrastructure cost. Also account for team size changes, feature volume, test suite updates, or seasonal campaigns between the two periods. This is an engineering evaluation against the initial hypothesis, not an unconditional scorecard.

If results miss expectations, inspect leftover coupling, unaddressed release delays, and new distributed costs. The architectural decision may need adjustment or consolidation.

## 14. Review Questions Before Approving an Extraction

When someone proposes “extract module X into a microservice,” reviewers can ask:

1. Which business capability is X responsible for? Which rules and terms belong exclusively to X?
2. Among recent changes, which cases slowed down or failed because X shared a deployment with Y?
3. Are there concrete numbers or release/incident examples illustrating the pain?
4. If extracted today, **which components will no longer have to change or release alongside X**?
5. Which data does X uniquely own? Does anything else read/write those tables directly?
6. Which invariants in X require local transactions? Which cross-boundary workflows must be redesigned?
7. Which consumers call X, and can they remain on older versions while X deploys a new version?
8. How will timeouts, retries, duplicate requests, and uncertain outcomes be handled?
9. Can the problem be solved first via modular boundaries, CI improvements, or resource isolation?
10. Who monitors operations, owns alerts, logs, tracing, and resolves incidents?
11. Is there a migration, cutover, and rollback plan if data or calls fail?
12. Which metrics will confirm after an operational period that extraction actually solved the problem?

Answers like “we already have Docker/Kubernetes/API Gateway,” “we split repositories,” or “each team will own a service” describe deployment or organization; on their own, they do not prove independent change needs.

## 15. Practical Scenarios

### Scenario A: Worth Considering Extraction

The Search module changes ranking algorithms 3–4 times a week; batch indexing frequently slows checkout even though Search plays no role in payment processing. The Search team wants independent CPU scaling, has an independent projection data model, and has a stable query contract.

**Analysis:** Evidence exists for change cadence, load, and dedicated fault isolation. Search is a strong extraction candidate, though you still must assess how Search ingests Catalog data, handles stale indexes, timeouts, and UX fallbacks. Workload or queue isolation can also be trialed first to measure impact.

### Scenario B: Not Ready to Extract

A small app has Order and OrderLine modules. Almost every OrderLine edit accompanies an Order edit; both share total-amount and order-status invariants. The team plans to extract OrderLine Service to shrink class counts inside Order.

**Analysis:** No evidence of independent change needs; splitting fragments an aggregate and creates complex transactions. Refactor internal module structure instead, keeping shared invariants together.

### Scenario C: Real Pain, Yet Not Ready to Extract

Pricing releases often, yet Ordering directly `SELECT`s `price_rules` to compute totals itself, Promotion also `UPDATE`s that table, and all three modules import `common-domain.jar`.

**Analysis:** Release pain is real, yet ownership boundaries and contracts are unready. First designate a data owner, define a Quote contract, and move consumers off shared tables and shared entities. After untangling coupling, re-evaluate the benefit of separate deployment.

### Scenario D: Shared Deployment, Yet Already Independently Changeable Enough

Catalog and Review sit inside a modular monolith. They never import each other's implementations, integration tests are fast, the pipeline is continuous, and the app deploys several times a day. Review changes features without Catalog slowing it down, and scaling is fine.

**Analysis:** No clear benefit to extracting. Keep the current architecture and enforce module boundaries with dependency checks.

### Scenario E: Separate Processes Did Not Create Independence

Inventory and Ordering were split into two Spring Boot services running on Kubernetes. Yet both write to the `reservation` table, both update a shared DTO every release, and Inventory outages cause Order requests to retry infinitely.

**Analysis:** Classic distributed monolith signs. Clarify reservation ownership, contracts, idempotency, and timeouts/backpressure. Without those, deployment count rose without corresponding independent changeability.

### Scenario F: Extraction Driven by Regulatory Requirements

A Payments domain handles sensitive data with stricter access control, auditing, and release governance than marketing content systems. Business and compliance mandates require separating privilege boundaries and operations.

**Analysis:** This can be sufficient evidence of distinct operational/security needs, even if Payments changes infrequently. Design around actual compliance rules, permissible data storage, and party accountabilities; extracting a service does not automatically create compliance.

## 16. Self-Assessment Exercises

**Exercise 1.** A team has 14 microservices, yet renaming one Customer field requires building 11 services simultaneously. Has splitting achieved independent change?

*Hint:* No. Analyze shared models, published contracts, bounded contexts, and Customer semantics in each context.

**Exercise 2.** A shipping-fee module changes daily, 80% of changes are purely internal, yet the team deploys the monolith only once a month due to manual QA processes. What should be done first?

*Hint:* Measure exactly where the bottleneck lies; improve testing/pipelines and module boundaries. If shared releases remain a bottleneck after those improvements and boundaries are clean, extracting the service is a solid candidate.

**Exercise 3.** Fulfillment needs to scale overnight warehouse batch processing, while Order has a low-latency SLO. Should Fulfillment be split solely because of CPU peaks?

*Hint:* That fact warrants investigation, not an automatic split. Compare worker pools/queues/resource isolation against service extraction; inspect data, Order–Fulfillment flows, and consistency policies first.

**Exercise 4.** After extracting Pricing, the team still has to release Ordering every time pricing policy changes. What are three plausible causes?

*Hint:* Ordering embeds pricing algorithms; the API contract changes whenever rules change; Ordering shares entities/schemas or directly reads Pricing data. Verify the real observed cause before concluding.

**Exercise 5.** The team wants to extract Inventory for independent deployment. However, a reservation fails between `OrderPlaced` and `PaymentCaptured`. What design elements must be added?

*Hint:* Intermediate business states, idempotent commands, timeouts, reconciliation, events/outbox, or Sagas/compensation—while keeping inventory invariants inside Inventory.

**Exercise 6.** A modular monolith is partitioned into clear bounded contexts with clean internal contracts, and every change deploys in minutes without incidents. Why can “not splitting microservices yet” still be a good decision?

*Hint:* Independent deployment benefits may not yet outweigh distributed costs; module boundaries already satisfy current change needs.

## 17. Checklist for Preparing a Responsible Extraction Proposal

Use this checklist during design discussions:

- [ ] Clear business problem and domain model boundaries.
- [ ] Concrete evidence of changes, release waits, load, or incidents over time.
- [ ] Baseline and expected improvements defined via metrics.
- [ ] Simpler alternatives evaluated to address the root cause.
- [ ] Explicit data owner, write authority, and invariants.
- [ ] Sufficiently stable contracts and identified consumers.
- [ ] Timeouts, retries, idempotency, consistency, and recovery designed.
- [ ] Suitable migration, cutover, monitoring, and rollback paths.
- [ ] CI/CD, logging, tracing, metrics, alerting, and operational readiness.
- [ ] Post-extraction evaluation criteria and decision-review mechanism.

The checklist supports architecture decision sessions; it is not a rigid gate or microservices certification.

## 18. Takeaways

- **Split when there is evidence of independence needs:** code changes, releases, scaling, or operations must have concrete, recurring, and sufficiently valuable reasons.
- **Strong evidence comes from real changes:** PR/release history, wait times, failures, and resource limits; package, endpoint, or container counts are insufficient.
- **Start with business boundaries and data ownership.** If you cannot establish who decides an invariant or who has write authority, splitting processes typically makes problems harder.
- **Independent deployment requires stable contracts and distributed fault handling.** Separate pipelines alone do not prove domains can evolve independently.
- **A modular monolith is a valid option and often a strong preparation step.** If module boundaries, tests, and release processes already solve the pain, there is no need to pay microservices overhead yet.
- **Re-measure after extracting.** Architecture delivers value only when it resolves observed bottlenecks without introducing costs and risks exceeding the gains.
