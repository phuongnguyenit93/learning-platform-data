# Measuring Organizational and Technical Platform Readiness for Microservices

> **Context:** This topic belongs to the **Architecture Selection** group under **Software Design Architecture → System Architecture → Microservices**. The goal is to evaluate in an evidence-based manner whether the organization, teams, and operational platform can absorb the distributed complexity of Microservices—and thus decide whether to proceed, run a bounded pilot, invest in platform capabilities, or continue with a Modular Monolith.

## 1. Why Measure Readiness?

Microservices divide a system into services with relatively independent business boundaries and deployment lifecycles. Potential benefits include parallel multi-team development, selective scaling, per-service deployment, and partial fault isolation. In return, the application must handle network communication, partial failures, cross-service data consistency, API versioning, multi-component monitoring, and higher operational costs.

An architecture can be sound on paper yet fail when the organization lacks operational ownership, lacks deployment automation, or cannot trace a transaction across multiple services. Therefore, the question to answer is not "Can we run Docker/Kubernetes?", but rather:

- **Need:** Do business problems and scale of change genuinely demand independent deployment, ownership, and scaling?
- **Organization:** Do teams have decision-making authority and end-to-end accountability across the service lifecycle?
- **Technology:** Can releases, monitoring, security, recovery, and data management be executed repeatably across many services?
- **Economics:** Does the value gained exceed infrastructure, platform, staffing, coordination, and incident costs?
- **Evolvability:** Can the transition proceed incrementally and stop if evidence shows expected benefits are unmet?

**The output of the assessment** must be an architectural decision with conditions and an action plan: continue with a Modular Monolith; execute a bounded pilot; or adopt Microservices by business domain. Scores are only part of the evidence, not a substitute for architectural judgment.

## 2. Define Scope Before Scoring

Do not ask generically "is the company ready for Microservices?" if different products, teams, and environments have different capabilities. State the assessment scope explicitly:

| Attribute | What to define | Example |
|---|---|---|
| Product | System/business flow under review | Online retail platform |
| Objective | Problem to solve and desired outcome | Reduce waiting dependencies between Checkout and Catalog teams |
| Boundaries | Candidate business domains to extract | Catalog, Checkout, Fulfillment |
| Current state | Architecture, traffic, change frequency, incidents | Monolith with modules, shared deployment |
| Operational scope | Production, staging, regions, sensitive data | Production across two regions |
| Horizon | Decision/re-measurement timeframe | Current assessment and after 90 days |
| Decision makers | Product, technical, and risk owners | Product lead, tech lead, SRE, security, data owner |

Distinguish **distribution needs** from **technology preferences**. For instance, an application with moderate traffic where three teams constantly block each other on releases may need separate deployment boundaries; conversely, high traffic does not automatically require Microservices since an optimized, replicated Monolith may suffice.

## 3. Gathering Evidence: Measure Real Operations

Score based on evidence over a representative timeframe, such as the past 4–12 weeks, and state the observation period explicitly. Combine quantitative data with interviews and exercises. Pull data from deployment pipelines, monitoring systems, incident logs, repositories, change records, dependency maps, and ownership registries.

**Four recommended evidence groups:**

1. **Development flow:** how long from merge to production, how many manual steps, change failure rate, and recovery time; break metrics down by service or product so averages do not mask weak areas.
2. **Operations and reliability:** SLIs/SLOs, actionable alerts, time to detect and resolve incidents, runbooks, on-call logs, and ability to trace requests across components.
3. **Organizational structure:** team topology, decision authority, who owns code–runtime–data, paths for schema/API changes, and how cross-team dependencies are handled.
4. **Platform capability:** infrastructure as code, pipeline templates, secrets management, access control, registries, disaster recovery, cost management, API conventions, and test environments.

**Do not confuse "having tools" with "using tools proficiently."** A Kubernetes cluster does not prove an organization can operate Microservices if configured manually without resource limits, centralized logs, or incident owners. Likewise, an org chart showing "one service per team" does not prove teams have independent deployment authority.

For every finding, record: description, evidence source, timeframe, responsible team, confidence level, and caveats. Where data is missing, mark **not yet measured** instead of awarding maximum marks by assumption.

## 4. Maturity Scale 0–4

Use a consistent scale for each assessment dimension. This is a **suggested rubric for internal decision-making**, not a mandatory industry standard.

| Level | Description | Typical evidence |
|---|---|---|
| **0 — None** | Capability does not exist or has no identified owner | No pipeline, no on-call rotation, no process |
| **1 — Ad hoc / Individual** | Some individuals can perform it, relying on tribal knowledge | Manual releases, only one person knows how to roll back |
| **2 — Repeatable** | Documented/regular practice exists, but many steps remain manual | Basic pipelines, deployment checklists, partial dashboards |
| **3 — Standardized / Automated** | Most teams use shared mechanisms with measurement and controls | CI/CD with quality gates, tracing, ownership, rehearsed rollbacks |
| **4 — Self-service / Optimizing** | Product teams act autonomously within guardrails and improve using data | Golden paths, SLOs, automated recovery, periodic cost and risk reviews |

A dimension achieves level 3 only when **the majority of workflows in scope** genuinely operate at that level. One successful demo does not prove stable capability. If teams vary widely, record both the typical level and the weakest level on critical flows.

## 5. Ten Dimensions to Evaluate

A 50% split for organization/economics and 50% for technical platform is recommended. Weights can be adjusted with rationale and must be locked **before** scores are known.

| Code | Dimension | Weight | Core question |
|---|---|---:|---|
| O1 | Business boundaries and product goals | 12 | Do we know why and where to split? |
| O2 | Autonomous teams and service ownership | 10 | Does one team own the full lifecycle? |
| O3 | Development and operational skills | 10 | Are skills, on-call capacity, and coordination sufficient? |
| O4 | Architectural governance and decisions | 8 | Do teams have clear agreements while remaining autonomous? |
| O5 | Economics and investment capacity | 10 | Are budgets, opportunity costs, and value metrics clear? |
| T1 | CI/CD and independent releases | 12 | Can we build–test–deploy–roll back safely? |
| T2 | Infrastructure, runtime, and platform | 10 | Are environments consistent and self-service? |
| T3 | Observability and reliability | 10 | Can we observe, isolate, and handle distributed failures? |
| T4 | Data, integration, and contracts | 10 | Are data boundaries, APIs, and consistency models clear? |
| T5 | Security and access control | 8 | Can we govern identities, secrets, and audits? |
| | **Total** | **100** | **Organization 50, Technical 50** |

### O1. Business Boundaries and Product Goals (12%)

**What to check:** critical business flows, bounded contexts, inter-module coupling, change cadence, shared release bottlenecks. Analyze domains via Event Storming, business capability maps, data-flow diagrams, and co-change history.

**Evidence:** list of capabilities and owners, dependency diagrams, frequency of small changes hitting multiple modules/teams, differing scale demands, measurable targets like lead time or stability of a domain.

**Signs of unreadiness:** boundaries drawn by database tables or technical layers; teams lack a shared business language; basic tasks require synchronous calls across many services. Clarify modules and contracts inside the Monolith first.

### O2. Autonomous Teams and Service Ownership (10%)

**What to check:** does each service have a clear owning team from roadmap to production, including testing, deployment, alerting, and remediation decisions? Is there backup coverage when an owner is away? Can teams deploy within agreed guardrails?

**Evidence:** service catalog, primary/backup owner matrix, on-call duties, history of autonomous deploys, dependency on central approvals, cross-team change dependency maps.

**Signs of unreadiness:** every service waits on an operations team to act on its behalf, or multiple teams mutate each other's data. Splitting code into multiple repositories does not solve ownership.

### O3. Development and Operational Skills (10%)

**What to check:** proficiency in distributed systems, networking, timeouts/retries, idempotency, eventual consistency, event processing, security, operational observability, and incident response. Assess reliance on key individuals or external vendors.

**Evidence:** incident drills, game day outcomes, actively used runbooks, peer reviews of distributed failure cases, product teams' ability to execute standard releases independently.

**Signs of unreadiness:** no production on-call capability; no one has handled retry-induced duplicate writes; current staffing only covers feature delivery and Monolith incident fixes. Allocate real capacity for training and platform support.

### O4. Architectural Governance and Decisions (8%)

**What to check:** boundary principles, API/event versioning, baseline standards for security, telemetry, ownership, deprecation, ADRs, and dependency checks. Is there a mechanism to resolve data-boundary disputes without creating approval bottlenecks?

**Evidence:** real ADRs, compatibility policies, API version catalogs, contract-change reviews, maintained reference architectures and golden paths.

**Signs of unreadiness:** every team invents incompatible protocols/logging/auth, or conversely every minor decision awaits an architecture board. Governance should constrain shared risks while preserving autonomy over internal details.

### O5. Economics and Investment Capacity (10%)

**What to check:** total cost of ownership including infrastructure, environments, logs/traces/metrics, platform, security, bandwidth, backups, operational toil, and migration costs. Define expected benefits and re-measurement timing, including the opportunity cost of pausing product work to split the system.

**Evidence:** current cost baseline, cloud and telemetry forecasts, platform team capacity, training budget, business-value targets, and architectural rollback plan.

**Signs of unreadiness:** the sole rationale is "to look like big tech"; environment/per-service costs are unknown; dozens of services are split without maintenance capacity. **Microservices are not automatically cheaper, faster, or more reliable.**

### T1. CI/CD and Independent Releases (12%)

**What to check:** builds, unit/integration/contract tests, security scans, immutable artifacts, production pipelines, zero-downtime deploys, feature flags, rollback/roll-forward, and schema compatibility. Does releasing one service force redeploying everything?

**Evidence:** test release from commit to production, pipeline history, manual step ratio, change failure rate, recovery time, rollback logs, and risk-based change approval rules.

**Signs of unreadiness:** releases depend on SSH steps, environments drift, contracts are untested, and no data recovery path exists for schema changes. Adding services in this state increases release failure probability and cost.

### T2. Infrastructure, Runtime, and Platform (10%)

**What to check:** infrastructure defined as code, configs and secrets separated from artifacts, repeatable provisioning, discovery/DNS, ingress, TLS, quotas, autoscaling where needed, registries, resource policies, and environment lifecycles. Kubernetes is an option, not a mandatory prerequisite.

**Evidence:** creating a new environment from code, service templates/golden paths, capacity dashboards, platform runbooks, developer self-service lead time, and cross-environment drift.

**Signs of unreadiness:** every service requires bespoke manual configuration, lacks resource limits, lacks infrastructure management, or the platform team bottlenecks every release.

### T3. Observability and Reliability (10%)

**What to check:** service-level and user-experience metrics, structured logs, cross-boundary correlation/trace IDs, distributed tracing, user-impact alerts, SLIs/SLOs, dashboards, runbooks, timeouts, circuit breakers, bulkheads, retries with backoff/jitter, and incident processes.

**Evidence:** pick a failed transaction and trace it across services; inspect latency/error-rate dashboards; verify alerts; simulate a slow or unavailable dependency; review postmortems with follow-up actions.

**Signs of unreadiness:** only seeing HTTP 500 at the gateway without knowing where it failed; unbounded retries amplifying load; all alerts routed to one person; no way to verify business impact.

### T4. Data, Integration, and Contracts (10%)

**What to check:** domain-based data ownership, avoiding direct access to another service's tables, sync/async communication patterns, API/event versioning, idempotency, handling late/duplicate/out-of-order data, outbox/inbox where needed, sagas or compensation workflows, reconciliation, and recovery.

**Evidence:** data ownership diagrams, list of cross-domain transactions, contract tests, network-partition test scenarios, consistency model docs, expand–migrate–contract schema plans, and data recovery tests.

**Signs of unreadiness:** requiring ACID transactions across multiple databases with no business alternative, shared databases with unrestricted write permissions, consumers breaking when producers alter payloads. These risks typically outweigh container orchestration concerns.

### T5. Security and Access Control (8%)

**What to check:** service-to-service authentication, least-privilege authorization, TLS and encryption in transit/at rest, secrets management, key rotation, environment isolation, dependency/image scanning, auditing, data classification, and vulnerability remediation processes.

**Evidence:** identity propagation from client through gateway to service, per-workload permission audits, data-store access policies, secret rotation logs, pipeline scans, penetration test/threat analysis results, and credential revocation drills.

**Signs of unreadiness:** shared static credentials across services, secrets in source code, internal services implicitly trusted, lack of controls over who accesses sensitive data. Distribution multiplies the number of endpoints needing protection.

## 6. Metrics: Avoid Subjective Impressions

Maintain an observation dataset small enough to sustain regularly. Choose metrics linked to transformation goals and record baselines before piloting.

| Category | Metric | Interpretation and caveats |
|---|---|---|
| Delivery | Production deployment frequency | Measure per team/domain; higher deploy counts matter only alongside stability |
| Delivery | Lead time for changes | From code change recorded to running in production; define exact start/end points |
| Delivery | Change failure rate | Define failures requiring rollback/hotfix/incident; agree on the denominator |
| Recovery | Failed deployment recovery time | Measure directly from incident logs; examine distributions, not just averages |
| Reliability | Availability and latency per SLI/SLO | Measure from user experience, not just pod health |
| Reliability | Cross-service incidents | Count cascading failures, retry storms, and timeouts; classify by impact |
| Operability | Percentage of flows fully traced | Ability to link gateway, services, queues, and data operations |
| Ownership | Coverage with owner/on-call/runbook | Evaluate practical maintainability, not merely names on a spreadsheet |
| Independence | Changes requiring multi-team coordination | Share of changes waiting on another team's release/merge/schema |
| Platform | Time to provision environment or new service | From request to a usable, safely operated environment |
| Cost | Operational cost per capability/traffic | Includes infrastructure, telemetry, and engineering effort |
| Data | Contract/reconciliation errors | Track schema errors, duplicate/lost events, and remediation time |

For example, a **99.9%** availability SLO over 30 days corresponds to an error budget of roughly **43.2 minutes** of non-compliance (when measured by time with an appropriate SLI definition). This illustrates the calculation, not a mandatory SLO. If the product does not yet track reliable SLIs, add instrumentation before concluding the system is "stable."

Delivery metrics commonly cited in DevOps/DORA practices should be used as **operational signals**, not targets to game at all costs. A team releasing frequently with manual rollbacks and constant incidents has not demonstrated readiness.

## 7. Weighted Scoring and Hard Gates

For each dimension with weight $w$ and maturity level $s$ from 0 to 4:

**Contribution score = $w \times s / 4$.**

**Total score = sum of contributions across all 10 dimensions, from 0 to 100.**

Also compute **organizational score (O1–O5, max 50)** and **technical score (T1–T5, max 50)** so strength on one side does not mask weakness on the other. Include **evidence confidence** (high/medium/low) and mark unmeasured items explicitly.

**Reference** interpretation table—calibrate to product risk, scale, and requirements:

| Total score | Preliminary direction | Accompanying conditions |
|---:|---|---|
| 0–39 | Not ready to scale out Microservices | Prioritize modularization, CI/CD, ownership, and instrumentation |
| 40–69 | Can explore/run a small bounded pilot | Test only in an isolated scope; close missing gate gaps |
| 70–84 | Can extract capabilities incrementally | Both org and tech reach acceptable levels, all hard gates pass |
| 85–100 | Substantial operational capability | Must still prove business value and sound boundaries |

Never use the total score as the sole criterion. For instance, add a condition requiring **at least 30/50 on each side** before expanding and zero unresolved critical risks. This is a governance threshold adjustable to practical context.

### Hard Gates

Mark each gate as **Pass / Fail / Insufficient Evidence**. "Insufficient Evidence" must not be treated as passing:

- **G1 — Ownership:** every production service has an owner, backup, incident responder, and authority to halt deployments.
- **G2 — Safe release:** repeatable pipelines, risk-appropriate minimum tests, rollback/roll-forward capability, and schema compatibility procedures.
- **G3 — Observability and incidents:** logs, metrics, cross-service transaction tracing, and runbooks for critical flows.
- **G4 — Security:** no secrets in code, least-privilege access, inter-component authentication, and vulnerability patching workflows.
- **G5 — Data:** designated owner per dataset, defined consistency model, duplicate-handling strategy, and reconciliation/compensation mechanisms.
- **G6 — Sustainability:** dedicated time, budget, staffing, and clear accountability to operate after a pilot enters production.

Failing a gate **does not always forbid all experimentation**. You can build a prototype on synthetic data or in an isolated environment to learn; however, do not promote it to a critical production service or expand service count before resolving the associated risk.

### Example Scoring of a Product

| Dimension | Weight | Level 0–4 | Contribution score |
|---|---:|---:|---:|
| O1 | 12 | 2 | 6.0 |
| O2 | 10 | 3 | 7.5 |
| O3 | 10 | 2 | 5.0 |
| O4 | 8 | 2 | 4.0 |
| O5 | 10 | 1 | 2.5 |
| T1 | 12 | 3 | 9.0 |
| T2 | 10 | 2 | 5.0 |
| T3 | 10 | 2 | 5.0 |
| T4 | 10 | 1 | 2.5 |
| T5 | 8 | 2 | 4.0 |
| **Total** | **100** | | **50.5 / 100** |

The organizational score is **25.0/50**; the technical score is **25.5/50**. If G5 also fails because two domains write to a shared table with no reconciliation mechanism, the sound conclusion is **do not expand Microservices yet**. The team can continue improving independence inside a Modular Monolith, add data governance, and pilot one well-bounded capability.

## 8. Step-by-Step Assessment Method

### Step 1 — Lock the Decision Hypothesis

Write a testable statement: "Extracting capability X into an independent service will reduce release wait time from A to B while maintaining SLO Y and keeping cost increases within budget Z." Without a clear hypothesis, scoring easily turns into rubber-stamping a predetermined choice.

Select at least one value metric (e.g., time to ship features to production), one safety metric (e.g., error rate/incidents), one cost metric, and a measurement timebox.

### Step 2 — Map Boundaries and Dependencies

List capabilities, owning teams, current modules, database tables, APIs/events, and dependencies. Identify what routinely changes together. If two parts always need immediate transactions and co-evolving schemas, that signals **no clean separation boundary yet**; consider keeping them in the same module or service.

Do not just draw service boxes. Annotate dependency types: synchronous calls, event consumption, shared DB, shared release pipeline, shared credentials, or shared on-call. These dependencies dictate real autonomy.

### Step 3 — Interview Multiple Roles and Cross-Check Data

Talk to product owners, developers, QA, SRE/operations, platform, data, security, and finance. Ask each for a recent example: a successful release, a failed release, a schema change, an incident, provisioning an environment, and granting access. Cross-check narratives against logs/pipelines/tickets; flag discrepancies as open questions.

Use the 10-dimension rubric and require at least one verified piece of evidence for any score of level 2 or higher. Unmeasured areas must generate baseline-establishment tasks.

### Step 4 — Execute a Practical Verification Test

Choose a critical flow with controlled risk. Run through in order:

1. Provision an environment from code or a standard template.
2. Make a small change to one component; build, test, and deploy via the normal pipeline.
3. Record duration, manual interventions, and organizational dependencies.
4. Intentionally inject a controlled fault (dependency timeout, duplicate event delivery, or instance termination).
5. Detect via telemetry, follow trace/logs, resolve using the runbook, and roll back/recover.
6. Inspect post-incident data; confirm no duplicate orders/payments or lost states.
7. Gather evidence and actual timings, then close identified gaps.

This test reveals far more than asking in an interview "does the team know how to operate Microservices?". Conduct all fault injection in controlled environments and scopes.

### Step 5 — Score, Verify Gates, and Prioritize Risks

Have two or more independent roles score from the same evidence, resolving discrepancies with concrete data. Finalize total score, org/tech sub-scores, six gate statuses, residual risks, and confidence level. Do not round up to clear a threshold.

Rank gaps by **likelihood × impact × blast radius**, factoring in remediation cost and dependencies. A security or data-consistency gap may outrank several low-scoring but low-impact maturity items.

### Step 6 — Decide, Assign Owners, and Re-Measure

Record the decision in a discoverable ADR or decision log: context, options, evidence, criteria, benefits, costs, risks, go/no-go conditions, and re-evaluation date. Every remediation item gets an owner, deadline, and measurable completion criteria. Re-measure after the pilot or upon major shifts (org changes, platform shifts, traffic surges, major incidents).

## 9. Decision Table: Microservices or Modular Monolith?

Technical readiness scores only answer "how well can we operate it"; you must still ask "is splitting necessary?".

| Situation | Usually sensible option | Rationale to verify |
|---|---|---|
| A few small teams, domain still changing rapidly | Modular Monolith with clear module boundaries | Simplifies transactions, debugging, and deployment while boundaries settle |
| Multiple teams with different lifecycles, relatively stable capability | Microservices pilot on one capability | Validates independent deployment and ownership |
| One component with a distinct load or reliability profile | Extract as a specialized service if cost-benefit holds | Enables dedicated scaling and risk isolation |
| Shared releases cause waiting, yet code is tightly coupled | Reduce coupling and improve pipelines first | Splitting deployments creates no autonomy while runtime/data remain coupled |
| Immediate consistent transactions needed across multiple domains | Consider keeping within one boundary | Avoid turning simple operations into hard-to-recover distributed workflows |
| Strong platform, on-call, telemetry, and domain ownership exist | Incremental extraction aligned with product goals | Added complexity has clear accountability |

**A Modular Monolith is not a step backward.** It preserves clear modules, contracts, tests, and ownership under one deployment unit. If needs shift, well-bounded modules form a strong starting point for service extraction. Conversely, a Distributed Monolith has multiple processes that still deploy together, share databases, and require constant coordinated edits.

## 10. Practice Scenario: E-Commerce System

Suppose a product has **Catalog**, **Checkout**, **Inventory**, and **Payment** domains. The current system is a Monolith with three product development teams. Catalog changes frequently; Checkout and Payment both update several shared tables. Production deployments are automated, but tracing only covers the API gateway; there is no dedicated on-call for payments; every schema change requires multi-team coordination.

**Stated needs:** the Catalog team wants independent releases because shared schedules delay them, while the Checkout team must guarantee no duplicate orders/payments under flaky connections.

**Reading readiness:**

- **T1 is fairly good:** pipelines are automated, though schema-change rollbacks and contract tests must be verified before splitting.
- **T3 has gaps:** if Checkout–Payment are split, timed-out requests will obscure whether payment succeeded; trace/correlation IDs and runbooks are needed.
- **T4 poses a gate risk:** shared writes to common tables leave data boundaries unclear; ownership, contracts, and idempotency/reconciliation strategies are required.
- **O2/O3 are uncertain:** increasing service count without dedicated on-call and incident-response capacity for new services creates risk.
- **O1 shows opportunity:** Catalog has relatively independent language and lifecycle, making it a safer pilot candidate than the payment flow.

**Recommended decision:** keep Checkout–Payment in a shared operational boundary initially; clarify modules and table ownership; standardize tracing, SLOs, and on-call. Then consider extracting **Catalog read capability** or a non-financial flow as a pilot, if release/scaling benefits are measurable. Do not split all four domains simultaneously just because the target diagram shows four service boxes.

**Pilot success definition (illustrative):** the Catalog team can modify and release without requiring Checkout to deploy; old and new API versions coexist safely during transition; simulated failures are detected and rolled back within acceptable time; operational costs are measured and have an accountable owner. Exact thresholds must come from the product's own baseline/SLOs.

## 11. Phased Readiness Roadmap

A 90-day plan illustrates how to organize work, not a universal timeline commitment for every team:

| Illustrative phase | Activities | Verifiable exit criteria |
|---|---|---|
| Days 1–15: Baseline | Build capability map, owner map, measure delivery/reliability, interview | Baseline metrics and critical risks documented |
| Days 16–30: Minimum platform | Standardize CI/CD, secrets, templates, logs/metrics/traces | One team self-deploys and traces an error end-to-end |
| Days 31–45: Contracts & data | Assign data owners, versioning, contract tests, idempotency | Old-consumer and duplicate-event simulations pass |
| Days 46–70: Pilot | Extract suitable capability, run canary/feature flags, measure cost/SLIs | Evidence of deploy, rollback, incident handling, and ownership |
| Days 71–90: Decision | Compare with baseline, update rubric/ADR and roadmap | Clear decision to expand, adjust, or stop based on criteria |

Do not run every workstream in parallel at once. Fix deficiencies that **block safe deployment** first: ownership/on-call, pipelines, observability, secrets, and data boundaries. Low-risk improvements can begin immediately inside the Monolith and remain valuable even if Microservices are never adopted.

### Example Capability Improvement Backlog

| Issue | Concrete action | Potential owner | Acceptance evidence |
|---|---|---|---|
| Cannot find root cause across components | Add correlation IDs, trace context, and business-transaction dashboards | Platform + service teams | Trace a transaction end-to-end when a dependency fails |
| Schemas force synchronized releases | Establish expand–migrate–contract and consumer tests | Data owner + service teams | Old consumers continue working during transition windows |
| Rollbacks depend on one individual | Standardize pipelines and rehearse roll-forward/rollback | DevOps + product team | Any on-call member can execute via the runbook |
| Unclear who is on call per service | Service catalog, on-call rotation, escalation, postmortems | Engineering manager | Every service has an owner and tested escalation path |
| Costs lack transparency | Tag workloads, collect infra/telemetry costs | Platform + FinOps | Cost report broken down by capability and period |
| Retries cause duplicate transactions | Implement idempotency keys, deduplication, and reconciliation | Domain team | Network-failure/duplicate-message tests create no double effect |

## 12. Interview Questions and Practical Verification Tests

**For Product/Business:** Which capabilities need independent change and why? What revenue, UX, or time-to-market is harmed by shared releases? If we split for six months and lead time does not improve, do we continue?

**For Engineering:** When did changing one module last require editing another? Can a capability release without waiting on another team? When APIs/schemas change, what happens to older consumers? Which boundaries are stable versus still evolving?

**For Operations/SRE:** If a dependency times out for 15 minutes, who gets paged and which dashboard do they open? Can you distinguish network, business, and data failures? Who authorizes rollback, and how is data recovered? Have drills run when the primary specialist is absent?

**For Platform/DevOps:** What steps does a team take to create and safely deploy a new service? Do services include logs, metrics, traces, secrets, policies, and pipelines by default? Are quota/cost guardrails enforced? How is self-service measured?

**For Data/Security:** Who has write permissions to another domain's data? How are duplicate or late events reconciled? How are inter-service credentials issued and rotated? If one workload is compromised, is its blast radius contained?

**Suggested technical test:** present the scenario "Customer clicks Pay; Payment succeeds, but Checkout never receives the response." The team must specify order states, idempotency, payment-status lookup, timeouts/retries, reconciliation, telemetry, and user-facing messaging. An executable, testable design shows far higher readiness than a generic "just use a message queue."

## 13. Common Assessment Mistakes

1. **Counting tools instead of capability:** having Docker, Kafka, or Kubernetes does not mean having pipelines, ownership, resilience, and safe operations.
2. **Using a total score to mask gate risks:** a high aggregate score does not excuse a security hole or inability to recover financial transactions.
3. **Forcing every team into the same architecture:** domains have different needs and capacities; a hybrid architecture can be sensible.
4. **Interviewing only leadership:** the reality of releases and incidents is usually clearer to those deploying and operating daily.
5. **Using a one-off demo to score maturity:** capabilities must be repeatable across teams, people, and situations, even when key specialists are away.
6. **Ignoring cognitive load:** more services multiply repositories, environments, contracts, dashboards, alerts, pipelines, and cross-team decisions.
7. **Treating network calls like local function calls:** requests can time out after succeeding; retries can duplicate effects; failures can cascade or linger.
8. **Splitting databases before clarifying ownership:** shared tables and distributed transactions will expose unresolved coupling.
9. **Drawing boundaries from temporary org charts:** teams rename and reorganize; domain boundaries must anchor to business capabilities and adjust via change evidence.
10. **Lacking stop criteria:** pilots without baselines and go/no-go gates can turn into uncontrolled full-system splits.

## 14. Reusable Assessment Record Template

Below is an assessment record structure for each product or capability:

**Input Information**

- Product/capability name and scope version:
- Business goal and current problem:
- Sponsor, decision makers, assessors:
- Data collection window and evidence systems:
- Business boundaries and notable dependencies:
- Current architecture and candidate alternatives:

**Scoring Table**

| Dimension | Level 0–4 | Weighted score | Evidence/links | Confidence | Gaps and owner |
|---|---:|---:|---|---|---|
| O1 | | | | | |
| O2 | | | | | |
| O3 | | | | | |
| O4 | | | | | |
| O5 | | | | | |
| T1 | | | | | |
| T2 | | | | | |
| T3 | | | | | |
| T4 | | | | | |
| T5 | | | | | |

**Gates:** G1 __; G2 __; G3 __; G4 __; G5 __; G6 __ (Pass / Fail / Insufficient Evidence).

**Results:** Organizational score __/50; Technical score __/50; Total __/100; Confidence __; Critical risks __.

**Decision:** Select one reasoned option: (a) maintain/standardize Modular Monolith; (b) bounded pilot; (c) incremental extraction by capability. Specify entry conditions, experiment scope, rollback method, target metrics, cost cap, accountable owner, and re-evaluation date.

### Short ADR Template

**ADR: Evaluating readiness to extract Catalog**

- **Status:** Proposed / Accepted / Rejected / Superseded.
- **Context:** Shared releases make the Catalog team wait on Checkout; need to improve change independence.
- **Options:** (1) Keep Modular Monolith and separate ownership/modules; (2) Extract Catalog into a service with explicit APIs; (3) Split the entire system at once.
- **Evidence:** lead time and deploy baseline, 10-dimension scores, six gate statuses, data-boundary analysis, cost/operational capacity.
- **Decision and rationale:** state the chosen option based on proven benefits and risk level.
- **Conditions:** owner/on-call, API contracts, telemetry, CI/CD, rollback, and data boundaries.
- **Measurements:** lead time, incidents/SLOs, changes requiring coordination, operational costs, developer feedback.
- **Revisit:** after pilot or when business/technical conditions change.

## 15. Pre-Decision Meeting Checklist

### Organization and Goals

- [ ] A concrete business problem exists that independent deployment or scaling solves.
- [ ] Capability map, bounded contexts, and critical dependencies are documented.
- [ ] Each candidate service has a primary owner, backup, and escalation path.
- [ ] Teams have deployment authority within shared safety guardrails.
- [ ] 24/7 operational capacity or support matching product SLOs is in place.
- [ ] Budget/timebox exists for platform, training, incidents, and tooling.
- [ ] Baselines exist for lead time, incidents, costs, and cross-team dependencies.
- [ ] Decision makers and a re-evaluation date are assigned.

### Technical and Operational

- [ ] CI/CD build–test–deploy runs repeatably and supports rollback.
- [ ] APIs/events have version compatibility policies and contract tests.
- [ ] Environments/configs/secrets are managed consistently and reproducibly.
- [ ] Logs, metrics, and traces allow tracing transactions end-to-end.
- [ ] SLIs/SLOs, actionable alerts, runbooks, and incident drills exist.
- [ ] Timeouts, bounded retries, backoff, and idempotency exist where needed.
- [ ] Data owners, consistency models, compensation, and reconciliation are defined.
- [ ] Inter-service auth/authz, secret rotation, and auditing are in place.
- [ ] Resource limits, environments, traffic, and observability costs are controlled.
- [ ] Load tests, partial-failure tests, recovery checks, and pilot rollback are ready.

### Evidence and Decision

- [ ] Every rubric score has explicit evidence and confidence level.
- [ ] Total and sub-scores use the same locked weight version.
- [ ] All six gates have statuses and remediation plans if failing.
- [ ] Microservices are compared against Modular Monolith on real goals.
- [ ] The pilot has a small scope, go/no-go metrics, owner, and budget.
- [ ] The decision is recorded in an ADR and will be re-measured with data.

## 16. Practical Conclusion

Readiness for Microservices is the ability to **take multiple services through their full lifecycle independently, safely, observably, and at an acceptable cost**. Use business goals to decide whether that independence is needed, use the rubric and hard gates to measure execution readiness, and use a bounded pilot to test the hypothesis.

If business boundaries remain unstable or the platform does not yet guarantee safe releases, data integrity, security, and incident response, strengthening a **Modular Monolith, module ownership, CI/CD, and observability** represents genuine progress. Once needs and capabilities are clear, extracting individual high-value capabilities and measuring outcomes controls risk far better than splitting the entire system wholesale.