# Measuring Cognitive Load and Avoiding Over-Fragmentation Beyond Organizational Capacity in Microservices

> **Topic:** Software Design Architecture → System Architecture → Microservices → Team Organization.
>
> **Key Message:** Microservices architecture does not merely split source code into smaller processes. It distributes **knowledge, decision authority, communication, deployment, security, operations, and accountability** across many boundaries. If the number of boundaries exceeds the team's capacity to understand and manage them, an organization may end up with many technically “independent” services that become more coupled, harder to change, and more failure-prone. **Cognitive load** provides a lens for evaluating those limits alongside technical evidence and operational reality.

## 1. Learning Outcomes

After this lesson, you can:

1. Explain **cognitive load**, distinguishing load caused by intrinsic business complexity from load reducible through work organization, tooling, and architectural design.
2. Identify the fixed overhead of each microservice: repository, pipeline, runtime, configuration, API/event contracts, data, IAM, observability, on-call, and incident handling.
3. Assess whether a team has sufficient **full-lifecycle ownership capacity** or depends excessively on other teams.
4. Analyze how service count, tech diversity, interface churn, and handoff points add coordination work.
5. Design a measurement approach combining interviews, short surveys, technical telemetry, deployment data, and operations without turning “cognitive load” into a rigid metric imposed on individuals.
6. Apply ideas from **Team Topologies**: stream-aligned teams, platform teams, enabling teams, complicated-subsystem teams, and three common interaction modes.
7. Choose microservice boundaries around **bounded contexts, data ownership, rate of change, autonomy, and operability** rather than class names or line counts.
8. Determine when a **modular monolith**, modules in one repository, or a larger service is the right choice.
9. Establish “ready-to-split” criteria and an ADR workflow before adding a new deployment boundary.
10. Plan complexity reduction: merging services, standardizing platforms, cutting synchronous dependencies, clarifying ownership, removing manual toil, and improving on-call.
11. Evaluate the impact of organizational changes on lead time, incidents, user experience quality, and infrastructure cost.

Numbers in this lesson are **illustrative examples for discussion**, not mandatory quotas on “maximum services per engineer.” Appropriate thresholds depend on product, scale, platform maturity, compliance obligations, automation level, risk, and team skills.

## 2. Opening Scenario: More Services, Slower Delivery

A company has 12 backend engineers. Initially, the system has three deployables: Web API, Background Worker, and Analytics Pipeline. Wanting faster deployments, the team splits the Web API into 25 microservices.

Six months later:

- A small checkout feature requires edits across 6 repositories and coordination across 4 teams.
- Each service has its own pipeline, config, secrets, health checks, dashboards, and cloud permissions.
- A two-engineer team runs on-call for 8 services, including services they rarely touch.
- One enum change in an event causes 4 consumers to misparse data.
- Release coordination meetings multiply; newcomers take weeks to understand the ordering flow.
- Individual deploys increased, yet **time to deliver a valuable feature to customers** grew longer.
- Databases and IAM remain shared, so most services cannot truly change independently.

On a diagram, the architecture looks “very microservices.” Organizationally, it shows signs of **over-fragmentation**: many deploy/ownership boundaries without enough autonomy, contract quality, or operational capacity.

**The crucial question is not “how many services is too many?” but:**

> Can each boundary be explained, changed, tested, deployed, observed, and recovered in reasonable time by the existing team without routinely needing outsiders to rescue it?

## 3. What Is Cognitive Load?

**Cognitive load** is the mental effort and attention an individual or team must spend to understand, decide, and execute work. In software engineering, it is not just lines of code to read, but the number of concepts, boundaries, rules, and exceptions held in working memory.

A useful mental framework breaks it into three parts:

### 3.1. Intrinsic Load

Complexity inherent to the problem domain:

- Pricing, tax, and refund rules.
- Multi-tenant authorization.
- Order and payment invariants.
- Consistency across inventory, orders, and transactions.
- Security regulations or data recovery rules.

You cannot erase intrinsic load without shrinking business scope. You can **draw boundaries and model domains** so each team only needs to master one meaningful slice.

### 3.2. Extraneous Load

Complexity created by how work or deployments are organized:

- More than ten different pipeline styles.
- Deployments requiring manual config copying across environments.
- No shared dashboards or trace/log standards.
- Changing one field requires messaging multiple teams to synchronize releases.
- Every service uses a different language, framework, or cloud SDK without clear justification.
- Missing runbooks, forcing newcomers to ask a specific individual how to handle failures.

This is the load you can **cut sharply** via golden paths, platform tooling, automation, documentation, and boundary redesign.

### 3.3. Germane Load

Mental capacity spent understanding the business domain, building mental models, and learning skills that directly solve problems.

For example, mastering event ordering and order state machines brings high value. Yet if engineers burn all their energy troubleshooting tokens across 15 CI jobs, little capacity remains for domain modeling.

This three-part model is a thinking aid, **not a clinical metric or exact formula for software teams**. In practice, focus on observable symptoms and lived experience rather than assigning individual psychological scores.

## 4. Why Microservices Carry Fixed Overhead per Boundary

A new microservice is never just one more controller and Docker image. It typically brings:

| Aspect | New or ongoing work |
| --- | --- |
| Code/repository | Dependency management, reviews, versioning, branching |
| Build/CI | Compilation, tests, security scans, artifact releases |
| Deploy/CD | Environments, manifests, rollouts, rollbacks, approvals |
| Runtime | CPU/memory, scaling, placement, probes, shutdown |
| Service discovery | DNS, endpoints, ingress/mesh, routing policies |
| Network security | TLS/mTLS, IAM, secrets, network policies |
| API/event contracts | Schemas, versions, compatibility, deprecation |
| Data | Database ownership, schema migrations, backups/restores |
| Observability | Logs, metrics, tracing, dashboards, alerting |
| Resilience | Timeouts, retries, idempotency, backpressure, circuit breakers |
| Operations | On-call, incidents, runbooks, SLOs, postmortems |
| Governance | Data classification, audits, access reviews, compliance |
| Coordination | Ownership, handoffs, dependency change requests |
| Documentation | Purpose, boundaries, architecture decisions, onboarding |

With strong platform automation, the marginal cost of adding a service drops dramatically. Without it, a simple service can generate more repetitive maintenance than actual business logic.

### 4.1. Cost Does Not Always Scale Linearly

Suppose there are \(N\) services. A complete graph connecting every pair contains:

\[
E_{\max}=\frac{N(N-1)}{2}
\]

undirected service pairs, or more when directed. **Real systems typically have sparse graphs**, so never use \(N(N-1)/2\) to forecast actual dependencies.

However, coordination cost grows with **meaningful dependency edges**, contract change frequency, call-chain depth, and the number of teams involved per change—not merely \(N\).

### 4.2. A Service “Small” in Code Can Be “Large” in Operations

A 300-line service that sends emails may still require:

- Provider secrets and quotas.
- Retries/backoff, DLQs, and idempotency.
- Personal data and consent handling.
- Bounce/complaint webhooks.
- Observability and escalation.
- Security reviews and credential rotation.

Fewer lines of code do not mean fewer operational concepts to master.

## 5. Service Size Differs from Operational Complexity

There is no universally valid rule such as “a service must stay under 1,000 LOC,” “max 5 services per team,” or “one bounded context equals one repository.”

Better questions to examine:

- Does the service have a **unified business reason and cohesive responsibility**?
- Do changes inside the service naturally happen together?
- Can it deploy without forcing 5 other services to change simultaneously?
- Can the team handle incidents without asking another team to explain how it works?
- Does the service own clear data/contracts and enforce invariants?
- Does it have genuinely distinct performance, scaling, or security requirements?
- Is the boundary's total operational overhead repaid by **autonomy, fault isolation, change velocity, or business value**?

One larger yet cohesive service with strong tests and a clear owner can be far easier to maintain than 12 tiny services with overlapping responsibilities.

## 6. Qualitative Signals of Cognitive Load

A team can self-assess with questions like:

1. “Can I explain the main request flow end-to-end without asking three other teams?”
2. “When an incident happens, do we have dashboards and runbooks good enough to begin isolating it?”
3. “Can a change in our domain deploy autonomously most of the time?”
4. “Do I know which service is the source of truth for the data we use?”
5. “Do I understand why every service I am on call for exists?”
6. “How many technologies/frameworks in our scope require constant keeping up?”
7. “Can I test an important change on a laptop or in CI without spinning up the whole platform?”
8. “Are there repetitive tasks burning hours without delivering customer value?”
9. “Do we have enough time for refactoring, domain learning, and reliability work?”
10. “Are there areas where only one person knows how to fix or deploy?”

Never use survey results to rank “who has lower cognitive capacity.” The goal is uncovering **systemic and organizational burdens we can fix**, with psychological safety and genuine voice.

### 6.1. Simple 5-Point Survey

For instance, members rate agreement from 1 to 5:

| Statement | 1 | 5 |
| --- | --- | --- |
| I can change most of the business logic we own without many handoffs | Strongly disagree | Strongly agree |
| Build/deploy/observe tools let me focus on the domain | Strongly disagree | Strongly agree |
| I know how to diagnose common incidents | Strongly disagree | Strongly agree |
| The number of technologies and services in my scope feels manageable | Strongly disagree | Strongly agree |
| I have enough time for engineering improvements rather than just firefighting | Strongly disagree | Strongly agree |

Add open questions: “What causes you the most context switching?” and “What single system change could lighten load next month?”

Read trends over cycles alongside interviews. Do not over-interpret tiny score differences as “objective truth,” especially with small sample sizes.

## 7. Quantitative Signals Supporting Organizational Load Assessment

Observable indicators include:

| Signal category | Examples | Careful interpretation |
| --- | --- | --- |
| Ownership | Number of owned services/runtime environments | High count is only a clue, not a flaw by itself |
| Handoffs | Teams needed to push a feature to production | Many handoffs suggest misaligned boundaries |
| Change coupling | Ratio of changesets touching multiple services | Could stem from shared releases or broad features |
| Lead time | Time from code to deploy / useful outcome | Influenced by process and tests, not just architecture |
| Deployment | Deploy frequency, rollbacks, release coordination | Frequent deploys do not equal fast value delivery |
| Reliability | Incident count/severity, recovery time, SLO burn | Normalize by risk and traffic |
| On-call | Actionable pages, noisy pages, off-hours, toil | Heavy paging crowds out improvement time |
| Developer experience | Setup time, local tests, finding owners/runbooks | Reveals extraneous load |
| Dependencies | Edges/hops, synchronous chains, fan-out | Deep chains create coupling and latency |
| Contract churn | Breaking changes, consumer failures | Reflects boundary quality and governance |
| Operational toil | Manual hours, updating certs/configs | Often automatable |
| Knowledge spread | Bus factor, single-expert bottlenecks | Signals ownership risk |
| Work in progress | Active items/person/team, blocked time | Excessive WIP drives context switching |

Avoid misusing metrics to **evaluate, reward, or punish individuals, or chase numbers**. Track **system and team** trends, interpret in context, protect privacy, and never turn indicators into standalone targets.

### 7.1. Measuring Multi-Service Change Rate

Suppose out of 60 recent features, 42 required editing 3 or more services:

\[
CrossServiceChangeRate = \frac{42}{60}=70\%
\]

This signal warrants investigation, yet never jump straight to “70% is wrong.” A product spanning multiple domains may legitimately require coordinated changes. Distinguish:

- Genuine cross-domain business workflow changes.
- Editing the same field/enum across services due to duplicated logic.
- Changes caused by unstable shared libraries/configs.
- Synchronized deployment changes despite compatible runtime contracts.

### 7.2. Measuring Time Blocked by Other Teams

Across a sample of work items, track time waiting on ownership clarification, contract approvals, shared environments, or release coordination. If “coding time” is 2 days while “waiting/handoff” is 12 days, shaving 5 minutes off CI will not fix the primary bottleneck.

### 7.3. Measuring On-Call Toil

Track hours spent on recurring alerts/incidents, ratio of non-actionable pages, manual interventions, and roadmap disruption. Record causes and automation potential, not merely total alert counts.

## 8. Measuring Cognitive Load Is a Process, Not a Single Number

A scoring rubric can guide workshops without pretending to be scientific measurement. Example **organizational risk assessment** across five dimensions:

| Dimension | 0 — Low | 2 — Moderate | 4 — High |
| --- | --- | --- | --- |
| **Domain breadth** | One cohesive business domain | A few related domains | Many unrelated domains |
| **Operational surface** | Uniform runbooks/observability | Some bespoke services | Many unstandardized stacks/alerts |
| **Coordination** | Changes mostly autonomous | Periodic handoffs | Every release needs many teams |
| **Change coupling** | Stable contracts, independent deploys | Occasional coordination | Frequent lockstep deploys |
| **Uncertainty** | Clear ownership/docs | Some ambiguous areas | Unclear SoR/owner/incident path |

Scores 1 and 3 capture intermediate states. The 0–20 total is only for **internal discussion and tracking progress within the same team**; never mechanically compare across teams or tie to performance reviews.

### 8.1. Using the Scorecard Properly

1. Have members score independently without forcing immediate consensus.
2. Discuss divergences to understand perspectives.
3. Gather concrete examples: an 8-day blocked PR, missing runbooks, 12 useless pages.
4. Pick one or two testable improvements.
5. Set leading and lagging metrics—e.g., fewer manual deploy steps and lower blocked time.
6. Revisit after enough time to observe trends.

**Do not:** mandate “score under 8 this quarter,” which pushes people to hide problems.

## 9. You Cannot Compute Team Capacity from Headcount Alone

Saying “an 8-engineer team can manage 8 services” rests on no solid foundation.

Real capacity depends on:

- Familiarity with the domain, stack, and production.
- Maturity of CI/CD and observability platforms.
- Support from security, DBA, networking, and SRE.
- Whether the product is stable or changing constantly.
- On-call and compliance obligations.
- Time-zone spread, sync hours, and turnover.
- Support workload, incident frequency, and roadmap pressure.
- Quality of automated tests, contract tests, and local dev setups.

A four-person team with a strong golden path and three cohesive services can outperform a ten-person team maintaining fifteen inconsistent stacks.

### 9.1. Capacity Must Account for Non-Feature Work

Suppose a team has 6 engineers at 40 scheduled hours/week—240 theoretical hours. Real hours also go toward:

- On-call and incident response.
- Meetings and coordination.
- Code reviews and mentoring peers.
- Security patches and dependency updates.
- Flaky CI, infra upgrades, and cost controls.
- Domain learning and onboarding.
- Leave and training.

Never treat 240 hours as guaranteed feature-delivery capacity. Nor target 100% utilization, which leaves zero slack for incidents or shifting priorities.

## 10. Illustrative Boundary Cost Model

Think of total team workload as:

\[
L_{\mathrm{team}} \approx L_{\mathrm{domain}}
+ \sum_{i=1}^{N}L_{\mathrm{service\ overhead},i}
+ \sum_{e \in E}L_{\mathrm{coordination},e}
+ L_{\mathrm{oncall}}+L_{\mathrm{change\ uncertainty}}
\]

This is a **conceptual model**, not a measurable physical law. It highlights that:

- Domain complexity remains even when fragmented.
- Each deployable adds recurring tasks and obligations.
- Each contract/handoff adds coordination cost.
- Uncertainty spikes when ownership is ambiguous.
- On-call and platform maturity can either shrink or inflate total burden depending on architecture.

### 10.1. Concrete Contrast

A team can comfortably run 4 services with:

- One build/deploy standard.
- Uniform logging/tracing/metrics.
- One clear domain.
- Low incident frequency.
- Golden-path self-service for DB/IAM.
- Clear runbooks and ownership.

That same team can struggle with 4 different services when:

- Each service uses a different runtime.
- There are 20 external dependencies.
- Another team must execute deploys.
- Local test environments do not exist.
- Secrets rotate manually.
- Every change triggers simultaneous releases.

**Load is multi-dimensional, not a pure service count.**

## 11. Conway's Law and Organizational Structure

**Conway's Law** is commonly stated: a system's structure tends to reflect the communication structure of the organization that designed it.

If backend, database, QA, security, and deployment are separate silos handing work over constantly, the architecture develops matching technical seams while no team holds authority over end-to-end outcomes.

Example:

~~~text
Backend Team → writes code
DBA Team     → creates migrations by hand
QA Team      → runs manual tests
Ops Team     → deploys weekly
Security     → grants permissions via ticket
~~~

A microservice behind five such handoffs struggles to deliver independent deployability.

### 11.1. Inverse Conway Maneuver

When targeting **value streams / bounded contexts**, organizations intentionally form teams with matching authority and accountability:

~~~text
Checkout Team
  ├─ understands checkout domain
  ├─ owns APIs/data contracts
  ├─ writes tests and deploys
  ├─ monitors SLOs
  └─ joins incidents/on-call

Platform Team
  └─ supplies self-service tooling for many teams
~~~

Yet reorganizing merely to “look like microservices” fails if teams lack skills, permissions, or staffing.

### 11.2. Anti-Conway: Do Not Split Teams per Class or Service

Some companies spin up a tiny team per endpoint or microservice, forcing simple workflows to coordinate across too many teams. Coordination cost then outweighs parallelization gains.

**Align ownership around value streams and cohesive domains**, never basing team creation on service count.

## 12. Team Topologies: Four Useful Team Archetypes

The Team Topologies framework suggests four organizational shapes to optimize flow of change and limit cognitive load:

### 12.1. Stream-Aligned Team

A team continuously accountable for a **value stream** or product/domain slice: Checkout, Seller Onboarding, Fulfillment.

Traits:

- Understands business rules and user experience.
- Executes end-to-end changes within owned scope.
- Owns quality, SLOs, and operations.
- Minimizes unnecessary handoffs and cross-team coordination.

A stream-aligned team may own **one service, multiple services, or part of a modular monolith**. Never assume deployable count equals team count.

### 12.2. Platform Team

Supplies shared capabilities as an **internal product**, such as:

- Golden-path build/deploy.
- Service/database provisioning.
- IAM, secrets, mTLS, observability.
- Logging/tracing/metrics dashboards.
- Standard runtimes and service templates.
- Backups and self-service infrastructure.

The goal is reducing extraneous load for stream-aligned teams. **Platform must not become a ticket gate** where every service waits to change an environment variable.

### 12.3. Enabling Team

A specialist team helping other teams raise capabilities: event-driven design, SRE practices, domain modeling, security, performance.

Enabling teams usually engage **temporarily**, coaching and pairing so product teams become self-sufficient afterward.

Never use an enabling team to “run all observability forever”; that adds handoffs and erodes ownership.

### 12.4. Complicated-Subsystem Team

When a subsystem demands deep specialized knowledge, such as:

- Complex route optimization algorithms.
- Research-heavy fraud detection models.
- Storage engines or real-time pricing optimizers.
- An exceptionally complex multi-country tax engine.

A dedicated specialist team can expose a stable contract so stream-aligned teams avoid carrying that specialized load.

**Do not slap “complicated-subsystem” onto every module just because it feels hard.** Splitting adds cost and must prove it reduces overall cognitive load.

## 13. Three Common Team Interaction Modes

### 13.1. Collaboration

Two teams work closely for a period to explore designs or solve novel problems—e.g., Checkout and Fraud defining a fraud decision contract.

Pros: fast learning, resolves ambiguity. Cost: high communication overhead. Keep it goal-driven and time-bounded rather than permanent collaboration on every release.

### 13.2. X-as-a-Service

One team offers a capability with clear APIs, docs, SLOs, and self-service so others consume it without daily coordination.

For example, Platform offers “create a service with CI, logs, and secrets,” or Fraud offers a risk-scoring API behind a clear contract.

### 13.3. Facilitating

An enabling team guides another team in adopting practices—like writing contract tests or runbooks—then tapers off dependency.

### 13.4. Choosing Interaction Modes by Stage

The same two teams may collaborate when designing a new product, then transition to X-as-a-Service once contracts stabilize. No single mode fits every moment.

**Principle:** minimize ongoing coordination through clear interfaces and ownership, while keeping room to collaborate when a domain is still poorly understood.

## 14. Bounded Contexts and Ownership Boundaries

A microservice should encapsulate a cohesive set of business invariants and behaviors, not necessarily one database noun.

E-commerce example:

~~~text
Checkout Flow
  ├─ Order Domain
  │    ├─ create/cancel orders
  │    └─ manage order state
  ├─ Inventory Domain
  │    └─ reserve/release stock
  ├─ Payment Domain
  │    └─ authorize/capture/refund
  └─ Fulfillment Domain
       └─ shipment/tracking
~~~

These domains may warrant splitting when:

- Ownership is clear and rules are stable.
- Authoritative data is distinct.
- Multiple consumers rely on relatively stable contracts.
- Change cadence or scaling profiles differ.
- Teams can deploy and operate independently.

Conversely, slicing Order into `OrderValidatorService`, `OrderStatusService`, `OrderDiscountService`, and `OrderPersistenceService` forces a single create-order command across multiple RPCs just to enforce one internal invariant.

### 14.1. Cohesion and Coupling

Two diagnostic questions:

- **Cohesion:** do components inside the same module/service frequently change together for a single business reason?
- **Coupling:** does a small change in A force B, C, and D to update at the same time?

The goal is not zero coupling. Systems communicate to work; aim for **stable boundaries and contracts** while minimizing unnecessary coupled changes.

### 14.2. Do Not Split by CRUD Tables

“There is a `Product` table so create `ProductService`” and “there is a `Price` table so create `PriceService`” is not enough. Examine business rules, point-in-sale pricing, promotions, ownership, and consistency. A domain called “Catalog” can house multiple internal modules before splitting deployables.

## 15. When Should You Keep a Modular Monolith?

A **modular monolith** is a single deployable with explicit module boundaries and logical ownership. It can offer:

- Internal communication via interfaces and dependency rules.
- Consistent transactions within one database when fitting.
- Faster testing than multi-RPC contract setups.
- Fewer pipelines, secrets, service discovery configs, and on-call surfaces.
- Easy domain refactoring while business rules still shift.
- Future extraction of a module into a service once justified.

~~~text
Monolith deployable
  ├─ Order Module
  ├─ Catalog Module
  ├─ Inventory Module
  ├─ Payment Integration Module
  └─ Notification Module
      ↓
 Modules communicate via public interfaces / internal events
~~~

It never means “every module queries everyone else's tables freely.” Without enforced boundaries, a modular monolith decays into a big ball of mud.

### 15.1. When a Modular Monolith Is Wise

- Product is still finding product-market fit or the domain is unstable.
- Small team without a self-service platform.
- Features routinely modify multiple modules at once.
- Scaling needs do not yet differ sharply.
- SLO/availability does not demand per-module deploy isolation.
- Microservices overhead currently exceeds benefits.

### 15.2. When to Extract a Module

- Domain ownership and contracts are sufficiently stable.
- A distinct team needs to change/deploy that slice independently.
- Workload shows a markedly different scaling or isolation profile.
- A failing module threatens the whole system and needs process isolation.
- Data ownership and migration paths are defined.
- Platform supports CI/CD, observability, IAM, security, and on-call.
- Splitting yields a measurable business outcome.

**A modular monolith is not an “outdated” phase.** It can be a durable target architecture for many systems.

## 16. Service-per-Team, Team-per-Service: No Fixed Rule

Two extremes commonly cause trouble:

- **One team owns too many unrelated services:** domain and runtime load becomes unmanageable.
- **One service is co-owned by too many teams with unclear authority:** every change requires negotiation and incidents lack clear owners.

A pragmatic model:

- Every service/dataset has a **primary owning team**.
- The owning team understands build, test, deploy, monitoring, and incidents.
- Critical components have secondary support/escalation.
- A team can own multiple services **when scope is cohesive and operations stay within capacity**.
- Shared platforms have dedicated team/platform owners offering self-service contracts.
- Ownership follows structured handoff workflows during org changes.

Never force “one service = one team” on a small organization; it invents virtual teams and roles with no real operators behind them.

## 17. Ownership Lifecycle: “You Build It, You Run It” in Practice

A team is genuinely autonomous when it can:

1. Understand business outcomes and user SLOs.
2. Modify code and test the domain.
3. Inspect dependency contracts.
4. Deploy, roll out/canary, and roll back.
5. Inspect logs/metrics/traces.
6. Analyze incidents and execute mitigations.
7. Manage data migrations/backups through supported platform tools.
8. Apply security updates and rotate secrets per policy.
9. Plan capacity and cost.
10. Transfer documentation and skills to new members.

Yet **autonomy does not mean everyone must be a specialist in every layer**. Platform/SRE/Security assist via products and guidance, while business and behavioral accountability stay clear with the owning team.

### 17.1. On-Call Is the Acid Test of Ownership

If a team deploys a service yet cannot view metrics or logs when it breaks, “ownership” is incomplete. If an on-call team cannot understand the business logic and always calls another team, ownership is split in the wrong place.

### 17.2. Preventing a Low Bus Factor

Ensure a second person can:

- Deploy.
- Recover common incidents.
- Ship a small business fix.
- Access runbooks and dashboards.
- Explain security boundaries.

Not everyone needs to memorize the entire system, yet vital paths must never rely solely on one individual.

## 18. Microservice Granularity and Change Coupling

A new service should reduce—or at least not excessively increase—**the number of coordinated changes**.

Example:

~~~text
Before split:
  Order Module → Discount Module (same codebase/deployable)
  Discount rule change: one PR, one test suite, one rollout.

After split:
  Order Service → Discount Service (HTTP)
  Discount rule change: update clients, schemas, retries,
  dashboards, deployments, compatibility, multiple on-call boundaries.
~~~

If Discount is an independent domain with a dedicated team, many consumers, and distinct scaling, splitting can pay off. If it is merely an internal helper called only by Order, overhead likely outweighs value.

### 18.1. Measuring Coupling from Change History

Over a representative change window, check:

- How many user-facing features require editing both A and B?
- Must A and B deploy together to avoid errors?
- Do event schemas, enums, or shared data need frequent joint edits?
- Can backward-compatible contracts isolate them?
- Can they release separately and be verified independently?

If two services constantly change together for one business invariant, consider merging them or shifting responsibilities.

### 18.2. Avoid Confusing “Commits on the Same Day” with Coupling

Two teams might deploy every Thursday due to a shared release cadence even though their code is wholly independent. Separate **temporal correlation** from **semantic change coupling**.

## 19. Dependency Diagrams Reveal Coordination Load

Example Organization A:

~~~text
Checkout Team
    ├──► Order API
    ├──► Payment API
    ├──► Inventory API
    └──► Customer API
~~~

Each edge needs a contract and owner. If a checkout change forces updates to Payment and Inventory because their APIs are unstable, coordination load is high.

A dependency graph should annotate:

- Caller/callee, operation, and criticality.
- Synchronous vs. asynchronous.
- Owner team.
- Contract version.
- Co-change rate.
- SLO/latency budget.
- Related incident count.
- Wait time for approvals/contract updates.
- Whether fallbacks exist.

### 19.1. Do Not Count Edges Alone

One stable `Order → Payment` edge with solid API/contract tests and docs adds less load than 3 edges to ownerless legacy systems. Assess **volatility and change cost per edge**, not raw edge count.

### 19.2. Call-Chain Depth and Fault Isolation

~~~text
Gateway → A → B → C → D → E
~~~

Deep synchronous chains raise timeout probability, complicate propagation, and obscure root causes. Sound microservice decomposition never licenses arbitrary fan-out; manage deadlines, idempotency, tracing, and bounded contexts.

## 20. Evaluating New Boundaries by Asking “What Gets Easier?”

Before creating a new service, write an ADR answering:

1. **What is the current problem?** Change velocity, ownership, scale, reliability, or security isolation?
2. **What if we do not split?** Could module boundaries, CI, config, or team ownership fix it?
3. **What concrete benefit will we measure?** Lower lead time, fewer deploy failures, smaller blast radius, or infrastructure cost?
4. **Who owns the new service?** Domain, code, data, on-call, SLOs, security?
5. **Where does authoritative data live?** DB migration required, or just a read projection?
6. **Who are the consumers and contracts?** How many services could be impacted?
7. **Synchronous or asynchronous communication?** Transactions, consistency, retries, ordering?
8. **Do local testing and CI get easier or harder?**
9. **Does the platform provide a golden path?** Provisioning, secrets, monitoring, releases?
10. **What is the plan to roll back or re-merge if wrong?**
11. **Who reviews outcomes after 30/60/90 days?**
12. **Do team size and experience cover full operational lifecycle?**

Answering “to follow microservices best practices” is never enough.

## 21. Service-Splitting Decision Table

| Criterion | Keep as module | Extracting a service may make sense |
| --- | --- | --- |
| Domain boundary | Unclear; invariants change together | Clear and stable |
| Independent delivery | Changes always ride with other modules | Truly needed and independently releasable |
| Data ownership | Tightly coupled transactions/SoR | Clear ownership and consistency model |
| Workload | Similar to peer modules | Significantly different scale, latency, or isolation |
| Organization | Same small team, weak ops support | Capable owner and mature platform |
| API/contract | Unstable, schema shifts constantly | Stable contract backed by tests |
| Reliability | Module faults do not need process isolation | Fault isolation delivers clear value |
| Security/compliance | Same trust boundary | Requires distinct trust/permission boundary |
| Deployment | Extra boundary adds handoffs | Automation is mature |
| Observability | Hard to trace/test over network | Metrics/traces/runbooks ready |

There is no magic count of “yes” rows. A strict legal mandate may justify splitting despite high cost; a small feature may stay a module even if engineers love microservices.

## 22. Example: A 6-Person E-Commerce App

Suppose a 6-person backend team owns:

- 1 Checkout API.
- 1 Catalog API.
- 1 Inventory API.
- 1 Payment Orchestrator.
- 1 Notification Worker.
- 1 Reporting Worker.

All services share the same Spring Boot runtime, managed PostgreSQL, Kafka, and one standard CI/CD platform.

### 22.1. Initial Assessment

- Domain: Checkout/Catalog/Inventory/Payment are related yet hold distinct invariants.
- Operations: 6 deployables, on-call, runbooks—manageable when incidents are rare and golden paths are strong.
- Dependencies: external Payment provider, Kafka, DB; failure modes must be understood.
- Change coupling: 20% of checkout features touch more than one API.
- Developer experience: solid templates, tracing, and CI.

Under these assumptions, the setup can be healthy. **Never judge solely by “6 services = 6 people.”**

### 22.2. Proposal to Split `DiscountService`, `CouponService`, and `PromotionRuleService`

Questions to ask:

- Do all three truly have independent owners and contracts?
- Do they need to scale differently from Checkout?
- Will promotion changes force all three to update together?
- Is there one authoritative source for eligibility and pricing?
- If `CouponService` times out mid-checkout, what happens to the transaction?
- Who runs on-call for three more services?
- Are double-discounts and stale promotion data prevented?

If rules shift together inside one business decision, a **Pricing/Promotion module** inside one deployable avoids extra RPCs and contracts.

### 22.3. When Splitting Still Pays Off

If Promotion serves multiple products, has a dedicated team, runs separate simulations/optimizations, and scales independently, one domain-aligned service can deliver value. Splitting a single “Promotion Domain” beats creating multiple CRUD services.

## 23. Example Comparing Two Architectural Options

A customer onboarding flow has five steps: identity verification, consent, profile, welcome notification, and CRM sync.

### Option A — Five Microservices

~~~text
Gateway
  → IdentityVerificationService
  → ConsentService
  → ProfileService
  → WelcomeEmailService
  → CRMSyncService
~~~

Fits if domains have distinct owners, strict separate compliance, and independent demand. Yet requires five pipelines, contracts, data flows, and on-call surfaces.

### Option B — One Onboarding Service with Module Boundaries

~~~text
Onboarding Service
  ├─ Verification module
  ├─ Consent module
  ├─ Profile module
  ├─ Notification adapter
  └─ CRM integration adapter
~~~

Fits small teams and fast-evolving workflows, simplifying end-to-end tests and internal transactions.

### 23.1. Empirical Evaluation Criteria

- Time to add a new field to onboarding.
- Count of repositories/PRs/handoffs.
- Local testing difficulty.
- Ability to isolate provider failures.
- Recovery time when the email provider is unavailable.
- Count of data ownership ambiguities.
- Ratio of truly independent deploys.
- CPU/DB/network/observability costs.

Never assume Option B is always better; intrinsic compliance complexity in identity/consent may genuinely warrant an independent boundary.

## 24. Platform Engineering Cuts Extraneous Load

A platform team can provide a **golden path**—a paved route to build and run services with vetted defaults.

Example of spinning up a service from a template:

~~~text
create-service order-pricing
    ↓
Repository + standard build
    ↓
CI tests + security scanning
    ↓
Deployment manifest + rollback strategy
    ↓
Secrets/workload identity
    ↓
OpenTelemetry/metrics/logs
    ↓
SLO dashboard + alert links
    ↓
Ownership + runbook template
~~~

Specific tools and versions vary by infrastructure. More important than tooling is letting **product teams self-serve with fast feedback and safe defaults**.

### 24.1. Capabilities Worth Standardizing

- CI/CD and artifact signing/scanning.
- Secrets/IAM and access requests.
- Service discovery, ingress, TLS.
- Standard HTTP/gRPC client timeouts, retries, and tracing.
- Feature flags and config distribution.
- Data migrations and backup/restore practices.
- Error handling, structured logs, and trace propagation.
- Dashboards and SLO templates.
- Contract/schema registries.
- Local development/test environments.

### 24.2. Do Not Turn Platform into a “Central Super-Microservice Team”

If every config tweak requires a ticket waiting on Platform, product teams lose autonomy. Platform-as-a-product needs:

- Self-service documentation.
- SLOs for key developer workflows.
- Roadmap driven by internal user feedback.
- Default “paved road” with a governed escape hatch.
- Telemetry tracking adoption, setup time, failure rates, and support burden.

### 24.3. Right-Sizing the Platform Function

A 6-person organization does not need a dedicated 4-person platform team. Start with **shared templates and clear part-time ownership**, specializing once repetitive needs and bottlenecks are evident.

## 25. Cutting Unnecessary Technology Diversity

A team running Java, Node.js, Python, Go, and Ruby with multiple Kafka clients, three API gateways, and four deploy styles carries steep cognitive load even with few services.

**Technology diversity** pays off when workloads genuinely need it:

- Python for ML workflows.
- Go for network-intensive components.
- Java for core business APIs where the team has expertise.
- Specific performance or ecosystem demands.

Yet changing stacks for “novelty” brings:

- Multiple security patching streams.
- Harder on-call sharing.
- Harder metric/trace standardization.
- Dependency incompatibilities.
- Complex onboarding and developer tooling.

Adopt a simple tech radar / selection policy: default to familiar stacks, granting exceptions with an ADR and clear owner.

**The goal is not banning innovation**, but recognizing the multi-year total cost of owning another technology.

## 26. Standardizing Observability to Cut Root-Cause Time

When every service uses different log formats, metric names, and trace headers, incident responders open dozens of dashboards and guess request flows.

A minimal standard set:

- Service name, version, environment, region/AZ.
- Trace ID / correlation ID.
- Inbound request rates, errors, p95/p99.
- Outbound dependency attempts, timeouts, retries.
- Thread/connection pool saturation.
- DB/broker lag and event IDs where needed.
- SLOs/error budgets and runbooks.
- Deployment/config annotations.

Never put PII, access tokens, or high-cardinality request IDs into metric labels. Place them in access-controlled logs/traces where permitted.

### 26.1. Fewer Tools to Diagnose

One gateway dashboard for “user-facing symptoms,” one service map for dependencies, and direct links to traces/logs beat sprawling ad-hoc dashboards with conflicting metric meanings.

### 26.2. SLOs Prioritize Instead of Paging on Every CPU Spike

A CPU spike that leaves user SLIs untouched does not warrant the same page as an unavailable checkout. Tie alerts to impact and actionability to cut alert fatigue.

## 27. Organizing Sustainable On-Call

A team owning multiple services with zero time budgeted for incidents quickly runs out of bandwidth for features and learning.

### 27.1. Signs of Overload

- Nighttime pages several days in a row.
- Frequent non-actionable alerts waking responders up.
- Services lacking runbooks, forcing calls to original authors.
- Incidents “fixed” by restarting pods without finding root causes.
- Roadmaps constantly derailed by support tickets.
- Zero capacity after postmortems to implement corrective actions.
- Most engineering time spent firefighting.

### 27.2. How to Reduce Load

1. Classify alerts by actionability and user impact.
2. Delete noisy alerts or downgrade them to dashboards/tickets.
3. Write runbooks for the top 5 recurring failure modes.
4. Set clear SLOs and escalation paths.
5. Automate safe remediations backed by evidence.
6. Harden retries, timeouts, and circuit breakers.
7. Assign owners to orphan services or merge them where fitting.
8. Reserve capacity for postmortem action items.

Never hardcode one minimum on-call team size across every company; weigh time zones, criticality, support tiers, and actual incident rates.

## 28. Coordination Costs When Changing APIs or Events

A service with 8 clients remains low-load if contracts stay stable. Yet if the producer constantly breaks fields/enums without backward compatibility, every change sparks PRs and meetings.

### 28.1. Contract Ownership

- Producer defines semantics and publishes versions.
- Consumers read only needed fields, decoupled from internal implementation.
- Tests verify consumer/provider compatibility.
- Schema evolution honors deprecation windows.
- Breaking changes are announced with owned migrations.

### 28.2. Designing Fitting Boundaries

If a feature requires modifying a producer and 5 consumers simultaneously because everyone relies on internal DTOs, inspect:

- Can we publish a more stable read model?
- Should shared business logic live in one domain/module?
- Is the producer leaking too many implementation details?
- Can an optional field evolve compatibly instead of breaking?
- Does the API-owning team have enough decision authority?

### 28.3. Async Does Not Automatically Delete Cognitive Load

Replacing HTTP calls with events reduces runtime coupling yet introduces:

- Broker schemas.
- Duplicate and out-of-order handling.
- DLQs and replay.
- Eventual consistency.
- Debugging correlation and data governance.
- Consumer lag and freshness SLOs.

Adopting event-driven styles solely to “avoid calling each other” without ownership and observability can actually raise total load.

## 29. Clear Data Ownership Cuts Coordination Load

Suppose three services all update `customer.email` in a shared database. When data goes wrong, nobody knows who has authority to fix it.

Solution:

~~~text
Customer Service = authoritative email
    │
    ├── Customer API
    └── CustomerEmailChanged event
          ├── Notification projection
          └── Analytics projection
~~~

Key elements:

- One authoritative writer per business rule.
- Consumers hold projections with clear freshness and usage rights.
- Versioned contracts.
- Replay/reconciliation when events are missed.
- User-facing flows handle pending/degraded states gracefully.

**However**, splitting Customer into 8 micro-services just to partition table columns creates needless boundaries. Design clear ownership at the **domain level** before deciding deployable boundaries.

## 30. Warning Signs of Over-Fragmentation Beyond Organizational Capacity

Strong signals when multiple appear together:

1. Nobody can explain the main flow without consulting multiple teams.
2. Small changes require editing many services, APIs, and pipeline configs.
3. Many services lack clear primary owners.
4. On-call gets pulled into incidents without deploy/debug permissions.
5. Wait/handoff time far exceeds active engineering time.
6. Numerous repositories are mostly pass-through proxies or trivial CRUD wrappers.
7. Every service implements logging, tracing, and security differently.
8. Contract changes regularly break production.
9. Duplicate data and writers proliferate with no SoR.
10. CI pipelines and flaky tests prevent fast PR feedback.
11. Only one person understands several critical services.
12. Services deploy on a coordinated release train despite claiming independence.
13. Incident recovery spends most of its time hunting down owners or permissions.
14. Teams have zero time to pay down reliability debt.
15. Teams maintain many things they no longer actively develop.

A single symptom is inconclusive. For instance, a release train might stem from compliance rules; evaluate cost and improvement options in context.

## 31. How to Decide When to Merge Microservices

Consolidating is not admitting defeat. Good architecture includes **removing boundaries that no longer deliver value**.

### 31.1. Candidates for Consolidation

- Two services always change together.
- Neither has meaningful independent consumers or owners.
- They share the same data and business invariants.
- They communicate synchronously on nearly every request.
- Both deployments lack distinct scaling or trust boundaries.
- One service merely forwards requests or wraps trivial CRUD.
- Incidents always require debugging both as a single unit.

### 31.2. Cases Where You Should Not Merge Yet

- One subsystem has distinct security/isolation mandates.
- Workloads differ sharply in scale or latency.
- Independent owning teams and business outcomes are clear.
- Data carries separate retention/sovereignty obligations.
- Fault isolation is a proven requirement.
- An API serves many consumers behind a stable contract.
- Merging would create more domain coupling than benefit.

### 31.3. Safe Consolidation Workflow

1. Document business behavior and API/event contracts.
2. Capture baselines: lead time, incidents, latency, cost.
3. Map data ownership and migration plans.
4. Fold logic into one codebase/module with clear internal boundaries.
5. Keep compatibility adapters or endpoints during transition.
6. Shift traffic/consumers incrementally, canarying where suitable.
7. Reconcile data; verify idempotency and event replay.
8. Decommission obsolete runtimes, secrets, queues, dashboards, and IAM.
9. Update ownership records and runbooks.
10. Measure gains at 30/60/90 days.

**Never delete a service simply because traffic was zero for 24 hours**: it might run monthly batches or serve a fallback path. Verify inventories and owners first.

## 32. Modularization Cuts Coupling Before Splitting

Suppose a monolith has packages:

~~~text
com.shop.order
com.shop.payment
com.shop.inventory
com.shop.catalog
~~~

Enforce dependency rules: Order calls Payment through a public port, never importing Payment's persistence classes; each module owns domain contracts and tests.

Conceptual Java example:

~~~java
public interface PaymentAuthorizationPort {
    AuthorizationResult authorize(
            String orderId,
            Money amount,
            String idempotencyKey);
}
~~~

In a modular monolith, the adapter calls the internal module directly. When process extraction is genuinely warranted, the same port can be implemented via an HTTP/gRPC client with timeouts, retries, and observability.

**Important:** interfaces reduce code-level coupling yet do not automatically solve data ownership or transactions; boundaries still need rules and tests.

### 32.1. Testing Architecture Boundaries

Write tests checking import/module dependencies or use architecture-testing tools. Examples:

- Catalog module cannot touch Order tables.
- Payment module cannot import Order implementation classes.
- Public APIs have contract tests.
- Domain invariants are tested inside the owning module.

These tests prevent a modular monolith from collapsing into circular dependencies.

## 33. Developer Experience as an Indicator of Extraneous Load

A newcomer wants to add a field to the Invoice API yet must:

1. Install three programming languages.
2. Request six cloud permissions.
3. Clone twelve repositories.
4. Create 25 local secrets.
5. Boot full Kafka + DB + Redis + service mesh locally.
6. Run undocumented scripts.
7. Wait for an idle shared staging environment.
8. Ask an old-timer how to deploy.

That burden does not come from Invoice business logic.

### 33.1. High-Leverage Improvements

- Dev containers or standardized development environments.
- Local fakes / service virtualization for dependencies.
- Testcontainers for key DB/broker boundaries.
- Service and dependency contract templates.
- One-command local component tests.
- Standard config profiles and safe secret injection.
- Automated preview environments when needed.
- Contract tests running in CI.
- Documentation covering “clone to first successful request.”
- Ownership catalogs and troubleshooting guides.

### 33.2. Measuring Time to Productive Capability

A useful metric is “median time from valid access grant to running a local end-to-end test in a new domain.” Gather it with consent and never use it to grade individuals. The aim is cutting systemic friction.

## 34. Lightweight Governance to Prevent Unchecked Service Sprawl

New service creation can require a **short ADR** and cross-review by domain owners + platform/security where appropriate:

| Question | Required content |
| --- | --- |
| Business purpose | User outcome or domain responsibility |
| Ownership | Primary team, on-call, data owner |
| Boundary | APIs/events, dependencies, no shared DB writes |
| Independence | Why separate deploy/scale/trust is needed |
| Lifecycle cost | CI, observability, IAM, SLOs, runbooks |
| Alternatives | Module/modular monolith, library, existing service |
| Risks | Data migrations, consistency, retries, failure modes |
| Success metrics | Lead time, reliability, cost, cognitive-load outcomes |
| Revisit date | When to test the split hypothesis |

Never build a review board adding handoffs to minor edits. Automate compliant golden-path changes, reserving deep review for new boundaries or sensitive data.

### 34.1. The “Service Tax” Principle

To keep full costs visible, an ADR can list mandatory obligations for every service:

- Assigned owner/on-call.
- Contract/versioning policy.
- Appropriate SLIs/SLOs.
- Dashboards/logs/traces.
- CI/CD, scanning, rollback.
- Secrets/IAM and backup/restore if stateful.
- Documented incident playbook.

If a proposal lacks capacity to meet those minimums, **do not add a new deployable boundary yet** unless an urgent risk compels splitting with a staffing plan.

## 35. Example ADR: Should We Extract Promotion Service?

~~~markdown
# ADR: Extract Promotion Domain as an independent service?

## Context
Checkout and Catalog both use promotion logic. 60% of promotion
changes currently touch both Order and Catalog. Checkout team
already runs on-call for several integrations.

## Options
A. Keep Promotion module inside Checkout.
B. Build a shared Promotion module inside the modular monolith.
C. Extract Promotion Service with its own API/version/owner.

## Decision factors
- Is there an owner for promotion rules and pricing semantics?
- Do consumers have stable contracts?
- Is independent scaling or rollout needed?
- Can eligibility be tested against accurate data and timestamps?
- Are synchronous hops and latency budgets acceptable?
- When Promotion is unavailable, how does checkout behave?
- Data freshness, caching, checkout-time snapshots?

## Expected benefits
- Fewer coordinated changes, shorter lead time.
- Clearer data owner and pricing rules.
- Independent testing and release of promotion rules.

## Costs
- Extra runtime, monitoring, IAM, support, and on-call.
- API/event schemas, timeouts, retries, idempotency.
- Data migration/caching and provider dependencies.

## Decision
Do not decide on line count alone.
Trial module boundaries and contracts for an observable
period; extract a separate runtime only when benefits beat overhead.

## Validation
Measure cross-service changes, lead time, SLOs, and on-call toil.
~~~

This is an illustrative ADR template for discussion; real decisions must be made by the team holding the data and authority.

## 36. Dashboards Tracking “Flow of Change” and Operations

An engineering-organization dashboard can cover:

### 36.1. Flow Metrics

- Lead time for **a complete value-delivering change**.
- Number of handoffs and blocked time.
- Cross-service changes per feature.
- Wait time for contract reviews/deploys.
- Deployment frequency paired with change failure rate.
- Time to restore service after faulty changes.

### 36.2. Reliability Metrics

- User-facing SLO burn.
- Incidents by severity and affected journeys.
- Mean time to detect/mitigate/restore (with distributions, not just means).
- Repeated incidents and postmortem corrective action completion.
- On-call pages, actionability, and time spent.

### 36.3. Architecture Metrics

- Services per owner team and missing owners.
- Distinct runtime stacks/pipelines.
- Synchronous dependency chain length on critical journeys.
- Breaking contract changes.
- Databases with uncontrolled multiple writers.
- Services missing CI/readiness/SLOs/runbooks.
- Platform golden-path adoption.

### 36.4. Developer Experience

- Environment setup time.
- Local test pass rate and runtime.
- CI flakiness.
- Cognitive load and tooling burden surveys.
- New-domain onboarding time.
- Count of manual repetitive tasks.

**Never roll every metric into one “team quality score”** to rank staff. Dashboards guide improvement decisions, not competitions among teams with unequal scopes.

## 37. Quarterly Cognitive Load Workshop Method

A 60–90 minute workshop can follow:

1. **Prepare:** service inventory, owners, flow/SLO dashboards, incidents, recent change sample.
2. **Individual 5-statement ratings:** domain clarity, autonomy, tooling, on-call, uncertainty.
3. **Map context switches:** trace one real feature across teams/repos/deploys.
4. **Pick top 3 extraneous burdens:** e.g., shared staging, cloud permissions, divergent pipelines.
5. **Classify fixes:** module boundary, platform automation, contract stabilization, docs, or org change?
6. **Pick one 4-week improvement:** with owner, scope, and verification criteria.
7. **Schedule review:** compare before/after data and gather qualitative feedback.

Do not force public disclosure of individual answers. In small teams, aggregated scores can still reveal individuals; foster trust and never quote answers out of context.

## 38. Reducing Load Without Re-Architecting Everything

Small improvements often deliver bigger impact than immediately merging or splitting services:

### 38.1. Standardize Contracts

Use OpenAPI/protobuf/event schemas and contract tests with compatibility/deprecation policies. Stop pinging colleagues just to ask what a JSON field means.

### 38.2. Centralize Repetitive Mechanics

Provide reusable CI templates, dashboard/runbook templates, secret-rotation workflows, and standardized rollbacks. Cut the overhead of maintaining multiple services.

### 38.3. Clarify Data Ownership

One authoritative writer per business concept; consumers use APIs/events/projections rather than modifying shared databases ad hoc.

### 38.4. Cut Synchronous Hops on Critical Paths

Consolidate tiny helper services or move non-blocking tasks onto async flows behind fitting contracts and SLOs.

### 38.5. Reduce Context Switching

Limit work in progress, group changes in the same domain, clarify owners, and reserve reliability time. Stop pulling engineers into excessive roadmaps and incident channels.

### 38.6. Clean Up Abandoned Services

Evaluate ownerless, consumerless, or trivial-proxy services for retirement/consolidation after checking cold paths and batch jobs.

### 38.7. Maintain Living Architecture Docs

Update service catalogs, data flows, runbooks, ADRs, ownership, and incident links alongside PRs/deploys. Docs reduce reliance on one person “knowing everything.”

## 39. 90-Day Improvement Plan — Example

### Days 1–15: Establish Baseline

- Inventory services, owners, repos, and on-call schedules.
- Map critical journeys and cross-service dependencies.
- Sample recent PRs/features to compute cross-service change rate.
- Record SLOs, incidents, on-call toil, and setup/deploy friction.
- Run a brief cognitive load survey.
- Avoid big structural shifts before understanding root causes.

### Days 16–30: Pick Bottlenecks

Suppose findings show:

- 10 services lack runbooks.
- 5 pipelines deploy differently.
- 60% of checkout features edit two modules solely due to a shared DTO.
- One team bottlenecks all test-environment access grants.

Pick one **platform** fix (standard CI + observability) and one **boundary** fix (stabilize DTO contract or merge helper).

### Days 31–60: Bounded Rollout

- Pilot the golden path on 2–3 services.
- Automate local environment/test setup.
- Write ownership/runbooks for critical services.
- Trial contract tests on two frequently breaking interfaces.
- Merge/fold one helper microservice into a module backed by an ADR and rollback.
- Coach teams via enabling interactions so they stay self-sufficient later.

### Days 61–90: Verify

- Measure blocked time, lead time, and cross-service changes.
- Compare on-call pages and incident mitigation.
- Interview developers on cognitive load.
- Assess whether data justifies adding or removing deployable boundaries.
- Scale proven fixes; drop ideas that failed to help.

**Never promise a percentage improvement** before measuring a baseline. Commit to clear outcomes like “cut manual deploy steps” and verify with real data.

## 40. Scenario: A 4-Person Team Owning 18 Microservices

Suppose a team has 4 engineers, 18 services, 5 languages/runtimes, 4 DB engines, zero platform support, and 24/7 on-call.

### 40.1. Observations

- Multiple stacks carry separate security update streams.
- One incident spans four systems with unclear ownership.
- PRs wait on whichever engineer knows that language.
- Engineers have little time left for domain improvements.
- Local tests require booting many dependencies.

There is **high cognitive load risk**, though never conclude purely from `18/4`. Inspect service usage, criticality, CI automation, incidents, and skill spread.

### 40.2. Options

1. **Shrink surface area:** fold helper services lacking valuable boundaries; retire unused services.
2. **Standardize stacks:** favor core team runtimes/skills, keeping exceptions justified.
3. **Platform support:** templates, secrets, deployments, observability.
4. **Realign ownership:** clear domain groupings with trained backups.
5. **Cut synchronous coupling:** stable contracts, data projections, or async where fitting.
6. **Adjust roadmap:** allocate capacity to pay off reliability/deployment debt.
7. **Add staffing/specialists:** when domain workload truly demands it, never merely to inflate service count.

### 40.3. What Not to Do

Spin up three more services “to break down the 18 services” without new owners, reduced work, or removed dependencies. Deployable count rises while organizational limits stay unchanged.

## 41. Scenario: Overly Centralized Platform

An organization has 8 stream teams and a small platform team. Everything—creating DBs, changing env vars, running canaries, viewing logs—requires filing a platform ticket. Every PR waits days.

### 41.1. Diagnosis

Platform was meant to lower load, yet operating as a **central queue** increases handoffs and cognitive load on both sides.

### 41.2. Remedies

- Convert routine tasks into policy-backed self-service APIs/UIs/CLIs.
- Use GitOps/PR templates with automated approvals for safe changes.
- Scoped RBAC, audit trails, and quotas.
- Clear dashboards, docs, and standard defaults.
- Measure platform request lead time, failure rate, and satisfaction.
- Focus platform time on high-complexity needs instead of repetitive basics.

### 41.3. Trade-Off

Self-service needs guardrails to prevent overly broad permissions, runaway cloud spend, or data loss. Cutting handoffs **must never mean dropping security controls**.

## 42. Scenario: “One Team per Domain,” Yet One Feature Still Touches 7 Teams

A checkout feature involves:

- Identity.
- Customer.
- Catalog.
- Pricing.
- Inventory.
- Order.
- Payment.

This may be a genuinely cross-domain business process that cannot be avoided by collapsing everything into one service. Yet coordination drops through:

- **Stable APIs and event contracts**.
- Clear ownership of workflow/orchestration.
- Backward-compatible schema evolution.
- Consumer/provider contract tests.
- Automated integration testing environments.
- Versioned business events and idempotency.
- Time-boxed roadmap/architecture collaboration for new features.

**Never chase “every feature edits one service” at all costs.** Some business changes legitimately span domains. Eliminate **coordination caused by poor architecture**, without erasing real domain boundaries.

## 43. Relationship Between Reliability and Cognitive Load

Microservices multiply independently failing components. When requests traverse many services, on-call must understand:

- Timeouts and deadline budgets.
- Retry amplification.
- Circuit breaker states.
- Bulkhead/concurrency limits.
- Eventual consistency and duplicate events.
- DB failovers and schema migrations.
- Network/TLS/IAM errors.
- Container scheduling/scaling.
- User-facing SLOs and business correctness.

If failure modes multiply without matching growth in telemetry and runbooks, teams spend most of their time investigating.

### 43.1. Designing to Lower Incident Load

- Cross-service trace context propagation.
- Service dependency graph with owners.
- Alert grouping by root dependency/impact.
- Correlation between deployments and regressions.
- Playbooks for top failure modes.
- Safe rollouts/rollbacks.
- Bounded retries and idempotency.
- Consistent logs and error formats.

### 43.2. Do Not Use “SRE Will Handle It” as an Escape Hatch

SRE/Platform can help with infrastructure and reliability engineering, yet cannot substitute for domain knowledge. If only SRE takes pages while service owners never join incidents, runbook quality and ownership steadily decay.

Collaboration models must define accountability, escalations, and authority to act.

## 44. Testing Organizational Capability with One Real Feature

Pick a small yet valuable change, e.g., “support a new coupon type at checkout.”

Measure:

1. Time from understanding the request to design completion.
2. Number of domain/service boundaries modified.
3. Number of PRs/repos touched.
4. Reviews/waits on other teams.
5. Environment/contract dependencies needed to test.
6. Deployments and release coordination steps.
7. Ease of rollback.
8. Post-deploy error/latency SLIs.
9. Whether new docs/runbooks/debt were created.
10. Team feedback on confusing steps.

Then try the smallest improvement—such as stabilizing the promotion module contract or adding self-service deploys—and re-measure on a comparable change. This links **cognitive load** directly to **flow** and **business outcomes** without inventing pseudo-psychological scores.

## 45. Checklist Before Splitting Out a New Microservice

### Business and Architecture

- [ ] Cohesive bounded context and responsibility exist.
- [ ] Benefits from deploy/scale/fault/security isolation are clear.
- [ ] Compared against modules/modular monolith and less-fragmented options.
- [ ] Not splitting solely due to a new table or large codebase.
- [ ] Consumer contracts and compatibility plans are defined.
- [ ] Data SoR/write ownership is clear; no overlapping writers added.
- [ ] Latency, consistency, and failure modes of added network hops are acceptable.

### Organization

- [ ] Primary owning team holds full-lifecycle accountability.
- [ ] Skills for coding, testing, deploying, observing, and incidents live in or near the team.
- [ ] On-call/escalation and backup coverage fit risk.
- [ ] Service will not turn routine changes into multi-team handoffs.
- [ ] Platform supplies a golden path or a solid minimal operations plan exists.
- [ ] Capacity covers security patches, cost, and data retention.
- [ ] ADR records expected benefits, costs, and a revisit date.

### Technical and Operational

- [ ] CI/CD, automated tests, and deploy/rollback run independently.
- [ ] SLOs, dashboards, structured logs, trace propagation, and alerts exist.
- [ ] Readiness/liveness, graceful shutdown, timeouts, retries, idempotency work.
- [ ] IAM/secrets, network policies, and dependency patching are set.
- [ ] DB migrations/backups/restores and event/contract versioning exist if stateful.
- [ ] Local/CI component tests run without booting the entire live system.
- [ ] Runbooks for common failures and catalog/ownership entries exist.

### Effectiveness Measurement

- [ ] Baselines for lead time, blocked time, change coupling, and incidents exist.
- [ ] Expected outcomes and verification data are defined.
- [ ] Extra deployable, on-call, and infrastructure costs are accounted for.
- [ ] 30/60/90-day review scheduled.
- [ ] Willing to re-merge or change architecture if the split hypothesis fails.

## 46. Checklist for Reducing Load in an Already Fragmented System

- [ ] Inventory services and primary owners; flag orphan services.
- [ ] Count/observe contracts that frequently change together.
- [ ] Identify top incident paths and missing runbooks.
- [ ] Collect qualitative feedback on context switches without grading individuals.
- [ ] Measure CI/local-test friction and manual deployments.
- [ ] Spot stack/tool diversity lacking proven payoff.
- [ ] Separate intrinsic business complexity from automatable platform overhead.
- [ ] Propose consolidating tiny helper/proxy services.
- [ ] Preserve data ownership and backward compatibility during mergers.
- [ ] Review on-call coverage and time spent on toil.
- [ ] Replace ticket handoffs with platform self-service.
- [ ] Reserve capacity for reliability and domain learning.
- [ ] Re-measure SLOs, lead time, coordination, and team feedback post-change.

## 47. Self-Study Exercises

### Exercise A — Are More Services Always Higher Load?

Two teams each have 5 engineers:

- Team A owns 10 services in one domain, same runtime, CI golden path, stable contracts, and rare on-call incidents.
- Team B owns 4 services across four unrelated domains, three runtimes, waiting on Platform for every deploy, with recurring incidents.

**Question:** Which team carries higher cognitive load?

**Approach:** You cannot tell from service count alone. Team B shows strong extraneous load and context switching, yet you still need survey, incident, lead-time, and ownership data. Assess load multi-dimensionally.

### Exercise B — Should We Split Out `OrderStatusService`?

Every create/cancel order request calls `OrderStatusService`; every change to Order's state machine edits both services and deploys together. Both share one owning team.

**Approach:** Question why a separate deploy boundary exists. If it only splits state logic, folding it into a module inside Order Service preserves invariants and cuts synchronous hops.

### Exercise C — Platform Becomes a Bottleneck

Every team waits 5 days for a test database even though provisioning is safe and repetitive.

**Approach:** Build a self-service provisioning workflow with policies, quotas, and audits to remove ticket handoffs. Measure request-to-ready time before/after while keeping security guardrails.

### Exercise D — Missing System of Record

`ProfileService` and `CustomerService` both update `customer.email`. Support reports intermittent stale or inconsistent values.

**Approach:** Designate one authoritative owner for email, define API/event contracts, revoke overlapping write rights, and reconcile data. This is an ownership fix, not solved by adding a `SyncService`.

### Exercise E — Seven Services Changed for One Feature

A minor pricing update requires editing the same field across many consumers because APIs pass unversioned internal DTOs.

**Approach:** Review bounded contexts, public contracts, backward-compatible schemas, and materialized read models; do not automatically merge seven business domains.

### Exercise F — Overloaded On-Call

A 6-person team receives 80 alerts/week, of which only 10 require action; members frequently get paged off hours.

**Approach:** Measure actionability, consolidate/downgrade noisy alerts, adopt SLO-based paging, improve runbooks, and fix recurring causes. Never conclude “we need more services to split load.”

### Exercise G — Unstable Product-Market Fit

A 4-engineer startup alters onboarding workflows weekly with no CI/CD platform yet. They want 12 microservices—one per UI screen.

**Approach:** Consider a modular monolith with clean module boundaries, tests, and domain contracts; extract services only when real scaling/ownership needs and ops capacity emerge.

### Exercise H — Team Topologies

A stream team repeatedly cannot configure OpenTelemetry, so an enabling team builds dashboards for them for 2 years straight.

**Approach:** Facilitating must include a skill-transfer plan; Platform can supply golden dashboards while the team learns SLOs/traces to operate autonomously. Avoid permanent specialist dependency.

### Exercise I — Extracting a Complex Subsystem

A company's fraud engine requires deep ML/rule research and tuning; checkout developers cannot grasp all internals yet need risk scores.

**Approach:** A complicated-subsystem team behind clean APIs/contracts reduces overall load. Separate along genuine domain and responsibility boundaries without splitting every model class into a service.

### Exercise J — Measuring Success After Consolidation

Three proxy microservices merged into a Checkout module. Deployable count dropped, yet promotion changes still edit 5 repos.

**Approach:** Fewer deployables do not guarantee less semantic coupling. Inspect contract boundaries, data ownership, workflows, and handoffs; track blocked time and change coupling after improvements.

### Exercise K — Deploys Up, User Impact Slowed

After splitting services, deploys jumped from 5 to 30/week, while lead time from request to user-facing feature rose from 8 to 18 days.

**Approach:** Track deployment frequency **alongside** useful-outcome lead time, handoffs, cross-service changes, and CI/contract failures. Never equate higher deploy counts with faster value delivery.

### Exercise L — Shared Resources Owned by One Team

Many microservices share one database, IAM setup, and broker, yet nobody wants to own cross-domain schema migrations.

**Approach:** Clarify logical data owners, platform custody, permissions, and change contracts. Until data splits, document shared dependencies and owned migration workflows rather than pretending process splits gave isolation.

## 48. Guiding Questions for an Architecture Review

1. What knowledge must every developer master to ship a routine change?
2. How much of that is core business domain vs. setup/tools/handoffs?
3. Can each team trace user SLO impact from its services to end users?
4. How many services lack someone who genuinely understands and runs on-call for them?
5. Are deploys truly independent or still releasing in lockstep?
6. Which network edges exist solely from turning an internal function into an HTTP call?
7. Are shared database, identity, and network dependencies explicitly shown in the architecture?
8. Did any new service add pipelines and monitoring without improving flow or fault isolation?
9. Why does it take newcomers so long to ship their first change?
10. If we remove one layer or service, what gets simpler and which risks rise?
11. Does Platform deliver self-service or mostly process tickets?
12. Which bounded context owns each business decision?
13. Is load-reduction work on the roadmap with real allocated capacity?
14. When will we proactively consolidate boundaries that stopped paying off?
15. Which metrics would make us change our minds about the chosen architecture?

## 49. Misconceptions to Avoid

**“Smaller microservices are always cleaner.”**  
There is no optimal size independent of domain, runtime, and organization. Every new boundary carries cost.

**“Each team should own at most X services.”**  
Fixed thresholds ignore operational complexity, skills, and platform maturity.

**“Splitting services splits cognitive load.”**  
True only when ownership, business boundaries, and dependencies shrink what each team must know without exploding coordination overhead.

**“Teams only write code; platform handles everything else.”**  
Without clear ownership of SLOs, data, and incidents, autonomy remains low.

**“Cognitive load can be measured precisely from ticket counts or survey scores.”**  
Numbers are proxies only. Pair them with interviews and behavioral observation rather than scoring individuals psychologically.

**“Small services mean small incidents.”**  
A helper service on a critical path or a shared database can trigger a full-system outage.

**“Event-driven always reduces coupling.”**  
It cuts synchronous coupling while adding event schema, ordering, deduplication, and observability demands.

**“A modular monolith is failure.”**  
A single deployable with strong module boundaries often carries lower overhead and faster delivery than microservices in many contexts.

**“The more authority the platform team holds, the better.”**  
Central platform gates become queues that slow flow. Self-service and guardrails matter more than manual control.

**“DORA metrics evaluate individual productivity.”**  
Flow/reliability metrics work at system and team levels in context; abusing them to rank individuals distorts behavior.

**“Reducing service count is enough.”**  
Without clear data ownership and boundaries, merging deployables merely changes the shape of coupling.

## 50. Summary

**Cognitive load is a real architectural constraint**, not a private problem of individual engineers. Adding a microservice adds independent deployment, scaling, and isolation **if** backed by sound business boundaries, capable owners, and supporting platforms. Missing those conditions, it mostly adds network hops, contracts, pipelines, data consistency headaches, and on-call burden.

To avoid over-fragmentation beyond organizational capacity:

1. **Measure reality:** psychologically safe surveys, change coupling, handoff/blocked time, on-call toil, SLOs, and developer experience.
2. **Design around domains:** bounded contexts, sources of truth, owners, and contracts; never split by CRUD/class.
3. **Cut extraneous load:** platform golden paths, self-service, standardized runtimes/observability, test automation, and runbooks.
4. **Right-size fragmentation:** modular monoliths where fitting; extract when deploy/scale/fault/security isolation pays off; merge when boundaries lose value.
5. **Re-evaluate continuously:** use ADRs, production data, team feedback, and post-change reviews.

Good architecture lets **the teams you actually have understand enough of what they own, ship valuable changes safely to customers, recover incidents under control, and keep capacity to learn and improve the system**—not the architecture with the highest microservice count.
