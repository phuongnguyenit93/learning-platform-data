# Consolidating Services When Boundaries Add Unnecessary Overhead

> **Topic:** Software Design Architecture → System Architecture → Microservices  
> **Knowledge Area:** Service Boundaries  
> **Objective:** Recognize when splitting into multiple services is making the system harder to change, costlier to operate, or less reliable; evaluate whether to merge; and execute controlled consolidation while protecting critical business boundaries.

## 1. Context: Splitting Is a Decision, Not a Destination

A system with more microservices is not automatically better than one with fewer services. A service boundary's value lies in creating **useful independence**: clear ownership, independent change and deployment, fault containment, workload scaling, or protection of a distinct business domain. Every boundary crossing the network also brings costs in communication, contract governance, testing, deployment, operations, observability, and distributed data handling.

In overly decomposed systems, a simple task must cross multiple APIs, pipelines, and teams. Services may be separate processes yet remain **tightly coupled in business logic and change cycles**. When independence benefits are smaller than overhead costs, merging some services back together can be a sound architectural decision.

**Service consolidation** here means combining one or more deployment/operational units into a more suitable unit while deliberately redesigning how modules and responsibilities interact. Merging does not necessarily turn everything into an “unstructured ball of code,” nor does it require erasing well-defined **bounded contexts**. Contexts can remain modules with explicit contracts inside a **modular monolith**.

### Expected Learning Outcomes

Learners will be able to:

- Distinguish business domain boundaries, module boundaries, process boundaries, and team boundaries.
- Identify costs incurred when services are split separately yet must change or operate together.
- Use evidence on coupling, latency, reliability, data, releases, and ownership to evaluate merge candidates.
- Compare merging services against lighter alternatives like revising APIs, reducing network calls, caching, or redesigning flows.
- Plan migrations, compatibility guarantees, data management, rollouts, monitoring, and rollbacks.
- Avoid breaking boundaries required for security, load, data lifecycles, or fault tolerance.

## 2. Four Kinds of Boundaries to Keep Distinct

Before debating “should we merge two services?”, clarify which boundary is under discussion.

| Boundary Type | Meaning | Example | Must Match Deploy Boundary? |
| --- | --- | --- | --- |
| **Bounded context** | Scope where a domain model/language has consistent meaning | Payments, Ordering, Inventory | No |
| **Module/package** | Dependency boundary in source code and internal APIs | `commerce.pricing`, `commerce.promotion` | No |
| **Process/deployable** | Unit built, run, scaled, deployed, and monitored | `pricing-service`, `promotion-service` | Is the deploy boundary itself |
| **Team/ownership** | Group deciding and accountable for changes/operations | Commerce team, Payment team | No, though must align with real accountability |

One bounded context can share a process with another context while keeping data, rules, and language separated via modules. Conversely, splitting two processes does not remove coupling if they share tables, bounce requests back and forth, or always release together.

Example:

~~~text
Before:
 [Pricing service] <---HTTP---> [Promotion service]
          \                 /
            same 1 team
            same release cycle

After:
 [Commerce deployable]
     |-- Pricing module
     |-- Promotion module
     |-- Clear internal contract

Bounded contexts can still remain distinct
within a single deployment unit.
~~~

**Service count is not an architectural quality metric.** The real question is whether the achieved independence justifies the distributed overhead.

## 3. Costs Commonly Created by Service Boundaries

### 3.1. Communication and Latency Costs

An in-process call is typically simpler than a network call. Crossing a process boundary adds serialization, authentication, service discovery, network hops, timeouts, retries, circuit breakers, tracing, and handling cases of “not knowing whether the other side already processed the request.”

If a flow must sequentially call A → B → C → D, response time suffers across all steps. When steps degrade or spike in latency together, tail latency can worsen sharply. Caching or parallel calls mitigate part of the cost, yet do not replace revisiting whether the boundaries are necessary.

Hypothetical example: a request averages 35 ms in A, 50 ms in B, 40 ms in C, and 60 ms in D, excluding networking. If all must run **sequentially**, this execution path already spends around 185 ms on internal processing; tuning one individual service will not cure the dependency chain length. These numbers illustrate the point only and are not a direct formula for p95 or p99.

### 3.2. Reliability and Error-Handling Costs

Suppose a flow requires four components all to be up; if each independently has 99.5% availability and we temporarily assume **independent** failures, the probability all four are available together is roughly:

\[
0.995^4 \approx 98.01\%
\]

This is an illustrative model showing dependency chain effects, not a real-world availability forecast: faults are often correlated, systems use caches/fallbacks, loads vary, and request types differ. The core point is that a seemingly minor service can become a mandatory failure dependency for many transactions.

Splitting processes also complicates scenarios: delayed responses, retries creating duplicate actions, idempotency, network partitions, partial failures, emitted events not yet processed by consumers, or multi-step rollbacks.

### 3.3. Development and Coordination Costs

Common symptoms:

- One user story consistently edits two or three repositories simultaneously.
- Teams dare not release A before B runs a matching version.
- A minor change requires API contracts, mocks, integration tests, staging tests, and multiple pull requests.
- Ownership cannot be separated: one team owns all the services yet maintains multiple on-call dashboards, alerts, and CI/CD pipelines.
- Debugging requires stitching logs and traces across multiple applications for a single business rule.

**Independent deployment** has value when teams can genuinely change independently. If a service pair always travels in the same release, independence on the diagram yields no benefit.

### 3.4. Data and Consistency Costs

When one business rule needs data from two services, teams must choose between remote synchronous reads, eventual consistency, data projections, or compensating flows. Each choice carries cost.

For example, calculating a cart's final price needs base prices, applicable discounts, voucher rules, and free-shipping thresholds. If data for one business decision are split without good reason, coordinating across services can trigger race conditions or show users inconsistent prices.

However, **consistency difficulty does not automatically imply merging**. Sometimes multiple independent data owners are genuinely required by the business domain; adjust workflows, event flows, or transaction definitions rather than erasing boundaries.

### 3.5. Operational and Infrastructure Costs

Every service typically requires its own image, runtime environment, configurations, secrets, health checks, autoscaling, dashboards, alerts, logs, tracing, pipelines, and authorization policies. This cost can be small on a well-automated platform, yet heavy for teams without platform engineering maturity.

Merging can cut fixed overhead. However, if merging forces scaling an entire monolith to serve one resource-heavy function, compute costs can rise. Measure **cost before and after**, rather than treating container count as the sole proxy.

## 4. Signs Current Boundaries May Be Unsuitable

No universal threshold fits every product. Look for a **pattern of multiple converging signals**, rather than deciding from one metric.

| Observed Sign | What It May Indicate | Evidence to Gather |
| --- | --- | --- |
| Two services frequently edited for the same business demand | Change-cycle coupling | Git history, issues, release notes, related PRs |
| Multi-hop synchronous call chains within one request | Latency overhead, dependent failure points | Distributed tracing, service maps, p95/p99 |
| A calls B and B calls back into A to finish one decision | Cyclic dependency or missing decision authority | Call graphs, sequence diagrams, incidents |
| Two services deploy simultaneously and rarely independently | Independent deployment value has not materialized | Deployment logs, calendars, change histories |
| Same team owns both, shares on-call and error management | Overhead of multiple operational units | Ownership maps, on-call schedules, runbooks |
| Two services require cross-network transactions for most use cases | Boundary cuts across a business invariant | Business rules, transaction traces, compensation errors |
| Many events exist solely to immediately forward commands | Distributed complexity without benefit | Message flows, event schemas, consumer counts |
| Business objects arbitrarily split into “CRUD services” | Decomposed by tables/nouns rather than behavior | Domain models, command ownership |
| Incident recovery time grows due to circular dependencies | Operational accountability is hard to pin down | Postmortems, MTTR, escalation logs |

Conversely, a long API call chain can stem from poor aggregation design. Distinguish a **service boundary** issue from an **interaction design** issue.

### Initial Diagnostic Questions

1. What requires these two services to be independent today? Does that reason still hold?
2. If the two deployments merge, which functions lose separate scaling or releasing?
3. Which business rules truly need co-located transactions?
4. Do the parts share one domain language or still belong to different contexts?
5. Could a fault in part A bring down part B after merging? What resource limits are needed?
6. Do regulatory, permission, retention, or audit mandates require keeping separate runtimes?
7. Without merging yet, could most overhead be eliminated by revising APIs, caches, event flows, or ownership?

## 5. When Not to Merge

Merging makes sense only when net benefits are clear and risks are controllable. Cases requiring keeping independence or exercising extra caution:

- **Divergent scaling profiles:** video processing, ML inference, or data streaming consume heavy CPU/GPU whereas lightweight business APIs have different latency needs.
- **Critical fault isolation:** notification delivery or report generation can back up and must never crash payment processing.
- **Security/compliance boundaries:** Payment isolates card data, secrets, and strict access controls. Merging into a shared app can widen compliance scope.
- **Proven independent release lifecycles:** two teams have different roadmaps, release cadences, and SLAs, interacting through stable contracts.
- **Sharp differences in domain language and rules:** forcing code into one shared model corrupts bounded context correctness.
- **Organizational scale or multi-tenancy:** demands performance isolation, data residency, or independent change across business units.
- **Low communication load and already-optimized operations:** no cost large enough to justify a risky migration.

Sometimes the right answer is keeping two deployables while improving contracts, batching, caching, or making a step asynchronous. Evaluate that alternative under the exact same criteria as merging.

## 6. Evidence-Based Decision Framework

Evaluate across five dimensions: **business coupling, deployment coupling, runtime coupling, data consistency, operational cost**.

### 6.1. Business Coupling

Ask:

- Do rules and terms change together?
- Does the same business person/group validate correctness?
- Do they share a core business journey or merely reference each other's data?
- Would merging force one context to adopt another context's ill-fitting model?

If a single business decision continually straddles two processes with no clear owner, that is a strong sign to revisit boundaries.

### 6.2. Deployment Coupling

Measure over a representative period (e.g., 8–12 weeks or several release cycles, matching product rhythm):

- Share of changes in A forcing edits in B.
- Independent A/B deployments versus coordinated deployments.
- Contract breaks or version-mismatch incidents.
- Lead time from approved change to running in production.
- Teams and handoffs needed for one user story.

Do not treat “two repos merged on the same day” as sufficient evidence: changes might be business-independent. Establish causal links.

### 6.3. Runtime Coupling

Inspect real traces:

- Percentage of A's requests that must call B.
- Sequential hops on the critical path, fan-out, and timeouts.
- Per-endpoint latency, p95/p99, and service dependencies.
- Retries, transitive errors, failovers, and degraded modes.
- Share of network/serialization time versus business processing time.

Never sum individual p95s directly to claim chain p95. Rely on end-to-end traces and actual distribution analysis.

### 6.4. Data and Consistency Coupling

Ask:

- How often must invariants update atomically across A/B?
- Which service owns canonical data for each entity?
- Is B merely a CRUD copy of A with no business decisions of its own?
- Do current compensation/saga flows arise from real domain needs or arbitrary deployment splits?
- Are there shared databases or direct cross-ownership joins?

A shared database does not automatically mean merging services. You may need to fix data ownership, add APIs/projections, or migrate specific capabilities.

### 6.5. Operational Coupling

Track:

- Minimum infrastructure, environment, and resource costs per service.
- Effort maintaining pipelines, secrets, dashboards, alerts, and dependency updates.
- Incidents needing multiple teams together; actual MTTR.
- Ease of executing rollbacks and root-cause analysis.
- Development and operational cost of version synchronization.

Quantification should avoid “false precision.” Qualitative scores backed by evidence work well, without treating numerical scores as a binding formula.

### 6.6. Reference Decision Matrix

| Criterion | Likely Favors Merging | Likely Favors Keeping Separate |
| --- | --- | --- |
| Business changes | Always change together, same decision owner | Clearly independent changes and releases |
| Runtime | Heavy synchronous calls on critical path | Low, stable traffic; tolerates delay well |
| Data | One invariant continually cut across two services | Two distinct sources of truth and lifecycles |
| Operations | Overhead exceeds isolation gains | Independent on-call, SLOs, and ownership work well |
| Scale | Very similar load profiles | One part needs vastly different scaling |
| Fault isolation | Failures routinely propagate across both due to tight coupling | Failures are successfully isolated when separated |
| Security | No significant trust-boundary differences | Distinct security/compliance controls |

All conclusions must fit concrete context and explicitly document assumptions.

## 7. Comparing Total Cost Before Picking an Option

Use a mental model rather than simply counting services:

~~~text
Total architectural cost over time
  = operational cost
  + change and coordination cost
  + failure/latency losses
  + data and consistency cost
  + migration/transition cost
  + cost of lost independence benefits
~~~

Separate **one-time costs** (migration) from **recurring costs** (CI/CD, on-call load, latency, incidents, feature development). A merge may save monthly overhead yet prove too risky if it destroys isolation the product truly relies on.

### Hypothetical Quantitative Example

Suppose **Pricing** and **Promotion** are maintained by one team:

| Hypothetical 90-Day Metric | Observation |
| --- | --- |
| User stories changing both Pricing and Promotion | 21/25 pricing-related stories |
| Releases requiring coordination of both services | 14/16 releases |
| Checkout total requests calling both | 93% |
| Incidents linked to integration/version bugs between them | 5 incidents |
| Security and scaling requirements are comparable | True within measured scope |
| Independent team ownership benefit | None yet; single team |

These numbers **are not real-world data**. They depict a scenario with converging evidence favoring deployable consolidation. Even then, before merging, verify SLOs will not degrade, no resource contention will arise, modules keep separate rules, and a safe data migration path exists.

A real business case should document *baseline → options A/B/C → expected metrics → risks → stop conditions*, rather than merely stating “reduce two services to one.”

## 8. Alternatives to Compare Before Consolidating

Between the status quo and a full merge lie several levels of intervention.

| Option | Approach | When Suitable | Limitations |
| --- | --- | --- | --- |
| Keep services, fix APIs | Combine multi-call endpoints, batch requests, cut chatty calls | Coupling stems mainly from inefficient communication | Runtime/deployment boundary remains |
| Keep services, change data flow | Caches, projections, async events, query models | Eventual consistency or read caching is acceptable | Adds invalidation/schema complexity |
| Keep services, optimize platform | Templates, shared observability, CI/CD, version policies | Operational overhead stems from lacking automation | Does not cure business coupling |
| Merge deployment, keep modular | One deployable, modules with clear internal APIs | Shared team, lockstep releases, need lower distributed cost | Independent scale/release is lost |
| Merge model boundaries too | One module/aggregate or one owning rule set | Old business boundaries were genuinely wrong | Risks oversized models if decided hastily |
| Keep one boundary, fix ownership | Establish team, accountability, and contracts | Two independent domains tangled by team/process chaos | Does not reduce process count |

Never “merge to stop network calls” and then allow cross-imports, shared tables, and one giant uncontrolled module. Merging processes can make sense, yet **source-code dependencies must remain directional and governed by rules**.

## 9. Main Example: Consolidating Pricing and Promotion in an E-Commerce Platform

### 9.1. Current State

Hypothetical diagram:

~~~text
             [Checkout API]
                   |
                   v
            [Pricing service]
                   |
           HTTP: apply voucher
                   v
           [Promotion service]
                   |
            HTTP: fetch base price
                   v
            [Pricing service]
~~~

Pricing owns price lists; Promotion owns discount eligibility rules. Yet certain total-calculation rules need both price and promotion details to decide. Call loops exist, adding timeout variance, while nearly every pricing business change modifies both services. One Commerce team covers on-call and deployments for both.

**The issue is not merely two services**: the call cycle reveals ambiguity over who owns the “final payable price” decision. Resolve that before choosing how to merge.

### 9.2. Target Boundaries

A candidate design:

~~~text
[Checkout API]
      |
      v
[Commerce deployable]
   +--------------------------------------+
   | Checkout-facing Pricing Application  |
   |     |                    |           |
   |     v                    v           |
   | Pricing module    Promotion module   |
   |  (base price)     (promo conditions) |
   |     \                    /           |
   |      v                  v            |
   |     Quote/Price Decision             |
   +--------------------------------------+

External callers see a stable quote contract.
Internal modules have clear responsibilities and dependencies.
~~~

Domain choices to finalize:

- Who is accountable for determining the **final amount** and defining an “effective quote”?
- How long are quoted prices held for customers? Do new prices affect already-placed orders?
- Can one voucher apply multiple times? At which moment do usage limits apply?
- Is a locked pricing snapshot needed on Order before passing to Payment?
- Is promotions a genuinely distinct bounded context or a policy within Pricing?

If Promotion has a sufficiently distinct domain model, keep a **Promotion module** inside the same deployable communicating through interfaces. Infrastructure consolidation does not require erasing Promotion's language and invariants.

### 9.3. Example Java Module Structure

~~~text
commerce/
  application/
    QuoteService.java
  pricing/
    api/
      PricingPort.java
    domain/
      PriceRule.java
      PriceAmount.java
  promotion/
    api/
      PromotionPort.java
    domain/
      PromotionPolicy.java
      VoucherEligibility.java
  checkout/
    api/
      CheckoutFacade.java
  infrastructure/
    persistence/
    http/
~~~

Inside the same process, the application service coordinates both modules via defined interfaces:

~~~java
public final class QuoteService {
    private final PricingPort pricing;
    private final PromotionPort promotion;

    public QuoteService(PricingPort pricing, PromotionPort promotion) {
        this.pricing = pricing;
        this.promotion = promotion;
    }

    public Quote quote(QuoteRequest request) {
        BasePrice base = pricing.resolveBasePrice(request.items());
        Discount discount = promotion.evaluate(
            request.customerId(), request.voucher(), base);
        return Quote.from(base, discount);
    }
}
~~~

This is a pseudo-implementation illustrating dependency direction. Multi-use voucher rules, payment invariants, and transaction boundaries require dedicated design. The code uses internal interfaces rather than Pricing making HTTP calls to Promotion and back.

### 9.4. What to Measure After Merging?

- **End-to-end price calculation** latency, not just one Java method call.
- Errors from timeouts/contract mismatches and retries in the quoting flow.
- Lead time and deployment count needed for a pricing/promotion feature.
- Memory/CPU cost of the new deployable during major campaigns.
- Independence of change between pricing and promotion modules via module boundary checks.
- Correctness of quoted prices, discount application order, rounding, and expired-voucher cases.

If a voucher campaign generates load markedly different from regular quoting, consider keeping campaign analytics or heavy computation in a separate background worker. Merging does not mean every workload must run in one synchronous thread.

## 10. Counterexamples: Why Some Service Pairs Should Stay Split

### 10.1. Ordering and Payments

Ordering needs to know whether payment was accepted, yet Payments owns payment-gateway interactions, refunds, reconciliation, and access to sensitive data. Both contexts can have vastly different security standards, audit processes, runbooks, and failure modes.

Even when every ordering flow calls Payments, that alone is insufficient grounds to merge. A better option can be:

- Ordering issues payment requests through an explicit contract.
- Payments records real outcomes and emits appropriate events.
- Ordering reacts and updates order state.
- While outcomes are temporarily uncertain, the UI displays pending/reconciling status.
- Retries and cancellations have explicit idempotency/timeouts.

What needs fixing may be the protocol and order-completion rules, not deployment boundaries.

### 10.2. Reporting and Transactional Flows

Reporting reads huge datasets and tolerates lag, while Checkout must respond in hundreds of milliseconds. Merging heavy reporting into checkout causes CPU/connection-pool contention and amplifies incidents. Merging just because two teams use the same data can worsen the system.

Typical remedies are data projections/read models, async pipelines, or a separate analytical warehouse.

## 11. Controlled Service Consolidation Process

Migrations must be designed as observable, pausable, and recoverable changes. Never swap all APIs, databases, and runtimes at once when incremental steps are possible.

### Phase 1 — Define the Problem and Baseline

Gather data before changing anything:

1. Inventory of capabilities, APIs, consumers, jobs, events, databases, secrets, and service dependencies.
2. End-to-end paths of critical use cases.
3. Release cadence, lead time, coordinated-change frequency, incidents, and MTTR.
4. p50/p95/p99, error rates, throughput, CPU, memory, queue lag.
5. Current operational costs, SLOs, and security boundaries.
6. Success/stop criteria and the person accountable for cutover.

**Never write “too many microservices” as the problem statement**; write a verifiable statement, such as: “The quoting flow has three mandatory synchronous hops; the Commerce team coordinates releases on 80% of pricing changes and suffered multiple version-mismatch bugs.”

### Phase 2 — Clarify Business Domains and Target Boundaries

Run workshops with engineers and domain experts; use Event Storming, context mapping, or use case flows with real data:

- Identify commands, events, rules, aggregates, and invariants.
- Designate the source of truth for each concept.
- Separate **deployable consolidation** from **domain model consolidation**.
- Define package/module APIs, dependency directions, and owners.
- Scope which data will migrate and which will stay put.

One outcome might be one deployable hosting two schema-separated modules; another might be one unified module because there truly is only one business model. The two options are not equivalent.

### Phase 3 — Inventory Existing Contracts

Do not list only known REST endpoints. Include:

| Contract Type | Example | What to Check |
| --- | --- | --- |
| Synchronous API | `POST /quotes`, `GET /prices` | Callers, timeouts, versions, auth, error semantics |
| Async events | `PriceChanged`, `PromotionActivated` | Producers/consumers, schemas, replay, ordering |
| Batches/jobs | Daily price-list sync | Schedules, retries, idempotency |
| Data access | Price tables, voucher usage | Data owners, transactions, retention, migrations |
| Operational contracts | Health checks, metrics, logs, alerts | Dashboards, on-call, runbooks |
| Security boundaries | OAuth scopes, secrets, network policies | Access rights and compliance controls |

In practice, “invisible” consumers such as reports, ETLs, automations, or integration scripts are major risk sources. Do not read only the two services' codebases; verify all clients consuming published contracts.

### Phase 4 — Build the New Module Structure While Preserving External Contracts

A low-risk strategy is building the **new deployment unit with compatible APIs**, gradually migrating each part's logic into modules with explicit interfaces. Maintain legacy contracts temporarily via gateway or adapters if clients cannot switch yet.

Example:

~~~text
Client A/B
   |
   v
API Gateway
   |             transition phase
   +-- /prices ------> Commerce / Pricing module
   +-- /promotions --> Commerce / Promotion module

Internal:
   Pricing API <-> Application orchestration <-> Promotion API
   No circular HTTP calls between the 2 modules
~~~

Once clients update, public APIs/contracts can be simplified; never delete an endpoint solely because the old service disappeared.

**Define module interfaces explicitly:** a module exposes only operations other contexts are allowed to call. Never directly access “internal” classes or tables of another module just because they share a JVM.

### Phase 5 — Design the Data Migration Plan

This is usually the hardest part. Establish sources of truth and write-authority transfers:

- Choose target data storage: same database with separate schemas, dedicated databases, or merged structures where genuinely domain-aligned.
- Identify tables/records owned by each module.
- Establish ID mappings, unique keys, encodings, money rounding, and data constraints.
- Choose snapshot + catch-up/CDC or maintenance-window migration, depending on volume and allowed downtime.
- Confirm handling of in-flight events, jobs, and webhooks during cutover.
- Define reconciliation: record counts, sensible checksums, total amounts, business invariants, and exception records.

**Never create two independent writers for the same fact without safeguards.** Direct dual-writes between two databases easily diverge when one side fails. If transitional syncing is required, designate the primary writer, replication strategy, idempotency, reconciliation, and ownership handoff sequence.

Consolidating processes does not automatically require merging all database tables. Keeping separate schemas/ownership inside a modular monolith cuts source coupling and eases future re-extraction.

### Phase 6 — Migrate Behavior in Small Vertical Slices

Pick a controllable vertical slice—for example, pricing carts without vouchers, then promotion types. Each slice must preserve agreed contracts and compatible behavior.

Reference sequence:

1. Implement equivalent business logic in the new module and build compatibility adapters.
2. Run critical property checks and compare outcomes on anonymized real scenarios/data.
3. For **pure reads**, consider shadow reads and diffing without affecting user responses.
4. For **writes or side effects**, never shadow-write casually; use test data or strict controls to prevent double-charging or double-reserving stock.
5. Shift a small traffic share or client cohort via routing mechanisms.
6. Monitor latency, errors, data drift, and resource contention before expanding.

Do not merge all endpoints in one giant cutover when staged transitions reduce risk.

### Phase 7 — Cutover, Monitoring, and Recovery Readiness

Set up beforehand:

- **Feature flags/routing switches** per critical route, with clear operator permissions.
- Comparison dashboards for old vs. new systems: business success, p95/p99, error rates, CPU, memory, queue lag, data invariants.
- Alerts tailored to post-cutover tasks, not just HTTP 5xx.
- Stop triggers for price discrepancies, double charges, unrecoverable errors, or SLO breaches.
- Runbooks for timeouts, retries, reconciliation, and infrastructure faults.

**Code rollback does not equal data rollback.** Once write authority moved or incompatible schemas changed, reverting to old binaries can corrupt state. For hard-to-reverse migrations, prioritize compatibility via **expand → migrate → contract** or tested **forward recovery** paths.

### Phase 8 — Evidence-Based Decommissioning

After traffic and consumers move:

- Verify no clients, jobs, or event consumers still call legacy endpoints.
- Wait out retry windows, TTLs, backlogs, and relevant retention periods.
- Run final reconciliation on migrated data and unprocessed message states.
- Hand over dashboards/on-call/runbooks and revoke unused secrets per procedure.
- Shut down old services and release infrastructure only once dependencies are verified gone.
- Update architecture diagrams, service catalogs, and ADRs.

Shutting down old services too early can surface bugs only during month-end batch runs or on outdated client versions.

## 12. Controlling Module Quality After Consolidation

A modular monolith works well only when preserving **true modularity**, not just placing files in different folders.

### Dependency Direction and Public APIs

Example convention:

~~~text
commerce.pricing.api       <- used by application
commerce.pricing.internal  <- accessed only by pricing

commerce.promotion.api     <- used by application
commerce.promotion.internal<- accessed only by promotion

Disallow promotion.internal importing pricing.internal
Disallow checkout reading voucher tables directly
~~~

Enforce package visibility, module boundaries, ArchUnit, or CI dependency-graph checks to block cross-module internal imports. The aim is making **coupling visible and rule-governed**, not blindly recreating distributed architecture inside one process.

### Explicit Transaction Boundaries

Sharing a process and database can make certain actions local transactions. Still, never wrap commands from many contexts into one massive transaction. Put business rules needing immediate invariants inside appropriate boundaries; external calls (payment gateways, emails) still need separate timeouts, retries, and failure handling.

A long transaction holding locks while making network calls can stall the whole deployable. Merging services does not solve every consistency concern.

### Resource Control

When modules share a JVM/process, watch:

- Shared thread pools, connection pools, and memory.
- Slow workloads or heavy batches starving latency-sensitive APIs.
- Garbage collection, cold starts, and artifact size.
- Concurrency limits, thread/worker-level bulkheads, and backpressure.
- Scaling the entire deployable when only one module sees a load spike.

If one piece needs strong isolation, keep it as a separate worker/process within the same codebase or ownership, rather than rebuilding the full distributed service stack.

### Change Accountability

Inside a shared team, technical stewards can still be assigned for pricing and promotion modules. Merging does not erase code reviews, API versioning discipline, telemetry, or contract-change rigor.

## 13. Anti-Patterns During Consolidation

| Anti-Pattern | Why Dangerous | How to Avoid |
| --- | --- | --- |
| **Big-bang merge** of all code, data, APIs at once | Hard to isolate root causes and roll back | Migrate in slices, compatible adapters, checkpoints |
| **Shared-everything monolith** post-merge | Responsibility boundaries vanish; edits ripple everywhere | Module APIs, data owners, dependency rules |
| **Hiding API calls behind method calls while keeping cyclic logic** | Business coupling stays intact, just minus network | Redesign decision points and dependency direction |
| **Deleting events because “same process now”** | Other consumers still depend on contracts or audits | Inventory all producers/consumers first |
| **Uncoordinated dual-writes** | Data diverge when one write fails | Pick source of truth, use outbox/CDC/reconciliation as needed |
| **Wrapping external calls inside DB transactions** | Long locks and indeterminate states on network errors | Separate local transactions from external calls |
| **Measuring success by fewer pods/containers** | May worsen latency, load, or cost of change | Measure business outcomes, SLOs, lead time, run cost |
| **Ignoring prior security boundaries** | Expands privileges and risk surface | Threat models, module/process-level access controls |
| **Leaving legacy endpoints/jobs unretired** | Duplicates logic and leaks long-term maintenance cost | Consumer lists, sunset dates, clear ownership |
| **Merging around temporary org charts** | Team reshuffles quickly make architecture obsolete | Base on business cohesion and required independence |

## 14. Illustrative 4-Week Evaluation Plan

This is a hypothetical planning schedule, not a mandatory timeline for all projects:

| Phase | Activities | Gate to Next Step |
| --- | --- | --- |
| Week 1: Observe | Collect traces, incidents, release coupling, contract inventory | Clear problem statement and reliable baseline |
| Week 2: Design | Domain workshops, pick target boundaries, ADR, data plan | Known data owners, external consumers, recovery paths |
| Week 3: Pilot | Migrate one vertical slice, run diffs, benchmarks, security review | Correct behavior, SLOs intact, stop switch verified |
| Week 4: Small rollout | Routing/canary, monitoring, data reconciliation, decommission prep | No material drift; stability evidence collected |

For payment systems, large datasets, or multi-partner contracts, the process may span months. Never use sample schedules to skip critical engineering checks.

## 15. Sample ADR for a Service Merge Decision

~~~markdown
# ADR: Consolidating Pricing and Promotion Deployables

## Context
- Pricing and Promotion are owned by the same Commerce team.
- Over 90 days, most pricing features required editing both.
- Quoting path has mandatory HTTP dependencies between the two services.
- Base pricing rules and promotion eligibility rules must remain distinct.

## Decision
- Consolidate into the Commerce deployable.
- Keep Pricing module and Promotion module, each with internal APIs.
- A Quote Application Service composes the final quote decision.
- Maintain compatible public endpoints during migration.
- Transfer write authority and data under a reconciled plan.

## Alternatives Compared
A. Keep two services and add batching/caching.
B. Merge deployables while keeping two modules.
C. Merge all domain models into one module.

## Rationale
Chose B because it cuts runtime/deployment coupling while protecting
distinct languages and rules that are not yet unified.

## Consequences and Risks
- Loss of separate Pricing/Promotion deployments.
- Promotion workloads may impact quoting latency.
- Requires dependency discipline and in-process resource limits.

## Success Metrics
- Quoting latency and error rates meet agreed SLOs.
- Fewer forced coordinated releases and contract-mismatch bugs.
- Zero double-applied vouchers or wrong order totals.
- Lower operational maintenance cost after decommissioning.

## Recovery
Routing switches, compatible migrations, and data-handling runbooks ready.
Do not roll back to old binaries after source-of-truth cutover
without verifying data compatibility.

## Review Conditions
Team/scale/compliance changes, or one module shows clear evidence
of needing resource or release-cadence isolation.
~~~

A good ADR records **what is given up** by merging. That helps future engineers understand why the architecture looks this way and what conditions would trigger re-splitting.

## 16. Case Study Exercise

A subscription-management SaaS product has four services:

1. **Plan service:** defines plans and quotas.
2. **Discount service:** computes discounts by plan and campaign.
3. **Subscription service:** manages signup and renewal states.
4. **Billing service:** generates invoices and connects to payment providers.

Hypothetical metrics:

- Plan and Discount share one team; over 75% of plan changes require editing both.
- Subscription must call Plan, then Discount to calculate renewal fees.
- Billing must maintain isolated permissions and separate reconciliation.
- Promotional seasons bring heavy discount lookups while payment transaction counts barely shift.
- A past renewal bug occurred because Subscription saw a new price paired with an old discount.

**Questions:**

1. Which signals support merging Plan and Discount? Which signals are insufficient?
2. Should Billing be merged into the same deployable? Why?
3. Which business invariants must be defined when calculating renewal fees?
4. Would keeping the services separate and changing APIs/query models suffice? What should be measured?
5. Propose a target architecture, module APIs, and the owner of the fee calculation outcome.
6. List at least five migration steps covering data ownership, compatibility, rollout, and recovery.
7. Write three success metrics and two rollout stop conditions.

### One Possible Explanation

Plan and Discount could merge inside a **Subscription Catalog deployable** with separate modules, yet only after agreeing who is responsible for producing a **point-in-time locked renewal quote**. Subscription can request a quote from a single published boundary rather than combining data from two services and risking version skew.

Billing should generally stay independent if it owns distinct security controls, reconciliation, and failure modes. However, never conclude from service names alone; verify data contracts, SLOs, ownership, and real rules.

Another option is keeping Plan/Discount separate while introducing a unified pricing API and versioned data projections. Compare both options using the same metrics for latency, change coupling, pricing discrepancies, and operational cost.

## 17. Project Implementation Checklist

**Before the decision**

- [ ] Described concrete costs caused by boundaries using metrics or incidents.
- [ ] Distinguished business, runtime, deployment, data, and organizational coupling.
- [ ] Questioned valid reasons to keep boundaries: scaling, security, resilience, ownership.
- [ ] Compared at least one lighter alternative to deployable consolidation.
- [ ] Confirmed bounded contexts and data owners, rather than looking solely at repository names.

**Before migration**

- [ ] Inventoried APIs, events, jobs, consumers, databases, and external integrations.
- [ ] Defined module boundaries, internal contracts, and dependency directions.
- [ ] Recorded baseline SLOs and change measurement targets.
- [ ] Prepared data migration, in-flight request handling, and rollback/forward-recovery plans.
- [ ] Provided compatibility paths for clients unable to update immediately.
- [ ] Controlled security, resource contention, and slice-by-slice rollout.

**During and after rollout**

- [ ] Reconciled business outcomes across critical flows.
- [ ] Monitored end-to-end latency, error rates, throughput, resources, and incidents.
- [ ] Tested operational stop conditions and canary switches.
- [ ] Verified zero remaining dual writers or stalled consumers post-cutover.
- [ ] Decommissioned unused components on schedule.
- [ ] Updated ADRs, service catalogs, runbooks, and ownership records.

## 18. Key Takeaways

**Service boundaries are a tool for creating autonomy and containing change, yet also a source of distributed overhead.** When services repeatedly change together, chat synchronously, fragment a single business decision, and consume excessive operational effort, consolidation merits serious evaluation.

Good decisions often **simplify deployment while preserving domain structure**: consolidate deployables where justified, while protecting module boundaries, data ownership, and public contracts. Decide using evidence on change lead time, latency, reliability, business rules, and total cost; then migrate incrementally with monitoring and recovery plans.

Architecture is allowed to evolve. Split when independence benefits exceed costs; merge when boundary costs exceed benefits and critical constraints can be protected with a simpler design.
