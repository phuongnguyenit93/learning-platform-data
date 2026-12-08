# Controlled Operational Changes and Incident Drills

A microservices system rarely stops changing after release. Engineering teams must tune configurations, upgrade application versions, bump libraries, rotate secrets, adjust network policies, scale resources, migrate data, and maintain infrastructure. Every change can improve performance or security, yet simultaneously opens a path to incidents: misconfiguration, incompatible API contracts, added load on dependencies, missed timeouts, lost access permissions, or irreversible data state mutations.

**Controlled operational changes** introduce modifications through a process with pre-defined goals, scope, eligibility criteria, observability, and stop/recovery plans. **Incident drills** proactively practice detection, coordination, mitigation, and recovery in a safely designed scenario, rather than waiting for a live outage to test organizational readiness.

The two practices reinforce each other: controlled changes reduce the probability or blast radius of incidents; drills uncover gaps in runbooks, access permissions, monitoring, and recovery paths before real incidents strike.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish planned changes, standard changes, emergency changes, routine operational tasks, and fault drills.
2. Connect change decisions to **SLIs**, **SLOs**, **error budgets**, service risk, and affected dependencies.
3. Design a change record capturing purpose, scope, owner, test evidence, rollout plan, rollback, and success criteria.
4. Use progressive delivery, feature flags, maintenance windows, and promotion gates appropriately to bound blast radius.
5. Run game days and chaos experiments with hypotheses, steady state, fault injection, guardrails, and stop conditions.
6. Practice incident response roles: incident commander, technical lead, communications lead, and scribe.
7. Evaluate recoverability using metrics such as MTTD, MTTA, MTTR, RTO, RPO, and business impact.
8. Write post-incident reviews and convert drill lessons into concrete, owned improvements.
9. Distinguish a successful drill from a system proven resilient against all failures.

## 2. Why Do Microservices Make Operational Changes Harder?

A monolith typically has one primary deployment path; microservices contain many components with independent lifecycles:

~~~text
Client
  |
  v
API Gateway
  |
  +--> Order Service --------> Order DB
  |       |
  |       +--> Inventory Service ----> Inventory DB
  |       |
  |       +--> Payment Service ------> Payment Provider
  |       |
  |       +--> Publish Event --------> Message Broker
  |                                      |
  |                                      v
  |                                 Notification Worker
  |
  +--> Catalog Service -------> Cache / Catalog DB
~~~

Changing `payment.timeout` in Order Service can raise user errors, trigger retries to Payment Service, create indeterminate transactions, and indirectly bloat the message broker backlog. Changing a Kubernetes `NetworkPolicy` can sever connections to DNS or an external payment provider even while all Pods report Running.

Therefore, an operational change requires understanding:

- **Request paths:** which service calls which; sync/async boundaries; deadlines and retries.
- **Shared resources:** databases, caches, brokers, gateways, cluster nodes, service meshes, cloud quotas.
- **Data contracts:** event schemas, database schemas, API contracts, idempotency, and version compatibility.
- **User scope:** regions, tenants, user cohorts, critical endpoints, and business flows.
- **Observability:** whether SLIs, telemetry, logs/traces, and alerts can distinguish the new version from stable.
- **Recoverability:** whether code rollback suffices, or if migrations, stateful side effects, and persisted data are involved.

A seemingly simple tweak in one service can be high-risk if it touches a shared dependency with many consumers or irreversible state.

## 3. How Operational Changes Differ from Incidents

| Concept | Purpose | Characteristics |
|---|---|---|
| **Planned change** | Proactively improve quality, maintain, or release | Has a plan, risk assessment, and deployment window |
| **Standard change** | Execute a repeatable, low-risk, pre-approved operation | Has an automated runbook and clear preconditions |
| **Emergency change** | Restore service or mitigate active risk | Needs speed while retaining owner, audit, and minimum checks |
| **Incident** | Respond to service degradation or customer impact | Prioritizes damage containment and safe recovery |
| **Game day** | Practice response and test procedures in a simulated scenario | Has script, roles, observation, and stop conditions |
| **Chaos experiment** | Test a fault-tolerance hypothesis via controlled disruption | Has steady state, fault injection, blast-radius cap, and evaluation |
| **Disaster recovery exercise** | Verify recovery after losing data, region, or infra | Measures RTO/RPO, integrity, and post-restore operability |

Never equate chaos engineering with "shutting off machines at random." An experiment is valuable only when you know **what hypothesis you are testing**, have observability, cap potential harm, and maintain a halt path.

## 4. SLIs, SLOs, and Error Budgets in Change Decisions

An **SLI (Service Level Indicator)** measures service quality, such as request success ratio, latency, or timely job completion ratio.

An **SLO (Service Level Objective)** is the target for an SLI over a defined window, for example:

- 99.9% of valid `POST /orders` requests complete successfully over 30 days.
- 99% of catalog read requests have latency <= 200 ms over a 28-day window.
- 99.5% of `OrderCreated` events are processed within 5 minutes.

An **error budget** is the allowable failure to meet the objective over that window. For a 99.9% request-based success SLO, the error budget is 0.1% of valid requests in the same window. Calculations must align with the SLI definition, denominator, and exclusions; never swap downtime duration for request error ratio when the SLI is not time-based.

Illustrative estimate:

~~~text
SLO success: 99.9%
Window: 30 days
Eligible requests: 1,000,000
Max errors per budget: 1,000 requests

An incident with 700 SLI-counted errors
  -> consumed roughly 70% of the example budget.
~~~

More important than the arithmetic is the **budget policy**. If the error budget is nearly exhausted or burn rate spikes, teams can restrict high-risk changes, prioritize reliability fixes, and demand tighter controls on remaining releases. This illustrates one usable policy—it does not mean every organization must mechanically freeze all changes when budget hits 0.

### 4.1. Error Budgets Are Not a "Quota to Break Things"

Budgets balance change velocity against committed reliability. They never authorize ignoring security risks, payment discrepancies, data loss, or legal violations. Failure modes with irreversible impact require dedicated guardrails even while latency/availability SLOs look green.

A change can cause zero 5xx errors while corrupting prices, duplicating transactions, or sending wrong emails. Alongside technical SLIs, monitor **business correctness** and core invariants.

## 5. Pre-Change Decision Model: Users, Services, and Data

Before making a change, operations should answer:

1. **Why change?** Fix a bug, add capacity, harden security, cut cost, or alter behavior?
2. **Where is the impact?** Services, namespaces, clusters, regions, tenants, endpoints, and dependencies.
3. **What is the primary risk?** Downtime, data loss, auth failures, latency regression, backlogs, or duplicate messages?
4. **Can it roll out incrementally?** Canary by traffic, Pod, region, tenant, or feature flag?
5. **How will we tell good from bad?** SLIs, health, alerts, business KPIs, and version-tagged logs/traces?
6. **How do we roll back or roll forward?** Trigger criteria, expected duration, data impact, and execution authority?
7. **What if data is missing?** HOLD—never guess the system is healthy from an empty dashboard.
8. **Who is accountable?** Change owner, observer, dependency on-call, and emergency approver.

### Risk Classification

| Example | Typical Risk | Appropriate Control |
|---|---|---|
| Edit dashboard title | Low | Simple review and audit |
| Scale replicas within tested bounds | Low to moderate | Capacity check, autoscaling guardrails, monitoring |
| Change gateway timeout/retry | Moderate to high | Load tests, canary, watch timeouts and retries |
| Enable new network policy | High if touching critical path | Dry run/rule check, staged rollout, backout |
| Migrate database primary | High | Rehearsal, data protection, replication checks, failback |
| Rotate payment secret | High | Overlap/rotation plan, verify all Pods and jobs |
| Drop old schema | Very high if consumers remain | Contract matrix, compatibility gate, recovery plan |
| Remove unused feature flag | Depends on impact | Verify cohorts and equivalent behavior |

Risk depends not just on change type, but also on traffic volume, timing, runbook maturity, and recoverability.

## 6. Change Records: Document Enough for Someone Else to Verify

Every change should have a concise, readable, versioned, and evidenced record.

~~~yaml
change:
  id: CHG-EXAMPLE-204
  service: order-service
  environment: production
  owner: team-orders
  purpose: "Adjust outbound payment timeout"
  artifactRevision: "git:8cf13b0"
  configRevision: "orders-config-v18"

scope:
  region: "region-a"
  initialTrafficPercent: 5
  dependencies:
    - payment-service
    - order-db

risk:
  primary: "Potential increased timeout/retry rate"
  dataMigration: false

preconditions:
  - "SLO indicators available and fresh"
  - "No conflicting production rollout"
  - "Rollback config revision validated"
  - "Payment on-call reachable"

success:
  - "Payment timeout rate within approved threshold"
  - "Checkout completion rate not regressing"
  - "No error-budget burn-rate alert"

onFailure: "Stop promotion and revert config rollout"
onUnknown: "Hold and investigate telemetry"
~~~

This YAML **illustrates change-record contents**, not a schema for a specific deployment tool. Real records can live in tickets, GitOps PRs, release orchestration, or change-management systems.

At minimum, capture: reason, scope, owner, pre-change evidence, rollout method, stop conditions, recovery path, and post-change verification. Do not force heavy manual forms when actions are automated with strong evidence; avoid turning change management into rubber-stamp bureaucracy.

### 6.1. Tying Changes to Exact Revisions

Never log "deployed latest" without identifiers. For apps, record commit SHA, image digest, and manifest revision. For configs, record config revision/feature-flag version. For databases, record migration IDs. During incident triage, these markers pinpoint what changed **before** SLIs degraded.

## 7. Change Calendars, Freezes, and Deployment Windows

Not all times carry equal risk. Changing Payment Service at peak hours hits more traffic than off-peak; deploying overnight with thin on-call coverage delays detection.

Consider:

- Traffic forecasts and regional distributions.
- Campaign schedules, batch reconciliation, payroll, flash sales, or peak seasons.
- Availability of service and dependency owners.
- Concurrent changes on the same cluster/DB/broker.
- Unresolved incidents or fast error-budget burn.
- Time needed to gather sufficient samples and recover if needed.

A **change freeze** makes sense during severe instability or high-stakes business events. Yet freezes must carry scope, exceptions, and end criteria; never treat freezes as a substitute for improving rollout safety and recovery capability.

## 8. Automating Preflight Checks

Preflight automation can verify:

1. Artifact and config revisions match the approved plan.
2. Compile, unit, integration, security, and contract checks passed thresholds.
3. No other deployment is targeting the same workload concurrently.
4. Change is compatible with running legacy Pods/consumers.
5. Backups, replication, and restore paths are verified if data is at risk.
6. Dashboards/alerts/trace correlation distinguish canary from stable.
7. Capacity exists for canary, blue-green, or rolling back to stable.
8. Permissions exist to pause, abort, and shift traffic if needed.
9. Change record captures owner, timestamp, version, and halt conditions.
10. Release-blocking SLO alerts or incidents are cleared per policy.

Preflight differs from post-change proof. Kubernetes accepting a new Deployment only confirms partial configuration validity; inspect live requests, business KPIs, and dependency health once traffic shifts.

## 9. Staged Rollouts to Bound Blast Radius

A tiny change can cause massive damage if applied to 100% of replicas at once. Staged rollout flow:

~~~text
Stable: 100%, New: 0%
          |
          v
Canary 5% -> observe -> gate
          |
       PASS?
    /    |      \
  YES   NO     UNKNOWN
   |     |        |
   v     v        v
 25%   ABORT     HOLD
   |
   v
50% -> observe -> gate
   |
   v
100% -> post-change monitoring
~~~

For configs, roll out a separate revision to a subset of Pods. For feature flags, enable per cohort. For cluster/network changes, target a non-critical namespace or region before expanding.

### 9.1. Pick Canaries by Impact, Not Percentage Alone

A 5% canary is unhelpful when:

- Traffic hitting it never exercises the modified code path.
- All requests are health checks with zero business transactions.
- The cohort does not represent customers affected by the change.
- A shared backend dependency is impacted by both stable and canary, muddying comparison.
- The change is a database schema migration affecting all users before traffic shifts.
- Request volume is too low for statistically meaningful decisions.

Pick the containment boundary that fits best. For data migrations, batch/partition limits and checkpoint validation beat simple HTTP traffic percentages.

## 10. Promotion Gates: PASS, FAIL, and UNKNOWN

A good gate distinguishes three outcomes:

- **PASS:** required metrics have adequate data and meet thresholds; proceed to expand scope.
- **FAIL:** thresholds or invariants are breached; halt or roll back per playbook.
- **UNKNOWN:** insufficient samples, missing telemetry, delayed queries, invalid baseline, or concurrent dependency incident; hold rollout and investigate.

| Signal | Example Condition | When Unmet |
|---|---|---|
| Ready replicas | Available replicas not below minimum | HOLD or FAIL depending on fault |
| 5xx ratio | Within SLO/change policy threshold | FAIL if data sufficient |
| p95/p99 latency | No regression above allowed delta vs. stable | FAIL/HOLD |
| Payment success | Not below business threshold | Immediate FAIL for severe regression |
| Queue lag | No abnormal growth post-change | HOLD/FAIL |
| Dependency health | No cascading downstream errors | HOLD/FAIL |
| Metric freshness | Fresh samples, accurate version labels, enough requests | UNKNOWN if missing |
| Error-budget burn | No alarming burn rate | FAIL/HOLD per policy |
| Security/data invariants | No unauthorized access, duplicate transactions, or data loss | FAIL and trigger incident response |

Choose thresholds from actual SLOs, baselines, and business sensitivity. Illustrative numbers are not universal defaults. Above all, **missing metrics never equate to "zero errors."**

## 11. SLO Burn Rate and Observation Windows

SLOs may report 30-day rolling figures while a bad release causes outages within minutes. **Burn rate** compares current error-budget consumption speed against uniform consumption across the SLO window.

For a 99.9% target, allowed error fraction is 0.1%. If error rate hits 1% in a window with adequate samples, burn rate against that budget is roughly 10×. That is an example for a request-based SLI with sufficient samples, not a direct measure of a specific incident if the SLI is defined differently.

Policies often pair multi-window alerts to avoid slow detection and noise. Change gates also need:

- Minimum meaningful request or job counts.
- Windows starting **after** the canary actually receives traffic.
- Fresh telemetry tagged by version/cohort.
- Comparing stable vs. canary across comparable request mixes.
- A business-correctness signal independent of technical SLOs.
- Awareness of shared dependency outages that could skew results.

"No burn-rate alert fired" is not always proof to promote. Alerts can be suppressed, lose data, or lack enough elapsed time.

## 12. Rollback Plans Before Deployment

Saying "roll back if it fails" is not enough. Specify clearly:

1. **Roll back what?** Traffic, image digest, config, feature flag, network policy, database schema, or credentials?
2. **Who executes it?** Human/on-call or controller holding permissions in the target environment.
3. **Trigger conditions?** 5xx spike, violated invariant, lost readiness, high latency, error-budget burn.
4. **How long does it take?** Measured duration of traffic shifts, Pod readiness, cache warm-up, or failovers.
5. **Is state reversible?** Emitted messages, executed payments, applied DB migrations.
6. **How is recovery verified?** Not just command success, but traffic/SLIs/business KPIs returning to acceptable levels.
7. **When is rollback unsafe?** Roll-forward fix, disable feature flag, compatibility layer, or rehearsed restore.

### 12.1. Code Rollback Does Not Undo Data

~~~text
App v1 -> DB schema v1
   |
   | EXPAND schema
   v
App v1 + v2 running concurrently -> expanded DB schema
   |
   | v2 begins writing new format
   v
Rollback image v2 -> v1
   |
   +--> Can v1 still understand the written data?
~~~

Never assume v1 can read schemas/data written by v2. Use expand–migrate–contract, compatibility tests, versioned events, and compensation/reconciliation plans. For financial transactions, completed side effects require proper business handling—not "deleting logs" or blindly deploying an older image.

## 13. Runbooks and Playbooks: Usable Under Pressure

A **runbook** guides repeatable operational procedures, e.g., verifying readiness, rolling back a Deployment, clearing queue lag. An **incident playbook** outlines response to a characteristic incident class like elevated Payment timeouts or database failover.

A useful runbook includes:

- Purpose, exact service/namespace/cluster.
- Trigger conditions and red flags forbidding execution.
- Required permissions and accounts.
- Step-by-step commands/actions and what they mean.
- Expected evidence to inspect after each step.
- Stop/recovery rules if results diverge from expectations.
- On-call contacts and escalation paths.
- Last updated date/version, owner, and latest drill result.

Never write a runbook saying only "restart service" without explaining why restarting is safe, whether enough replicas exist, and what happens to in-flight requests or messages.

## 14. Runbook Example: Rolling Back a Kubernetes Deployment

The following applies to a stateless Deployment, assuming the prior image/config revision remains compatible and no release controller simultaneously overwrites state.

~~~bash
# Identify revisions and current status.
kubectl -n orders rollout history deployment/orders-api

# Check rollout and Pods before mutating.
kubectl -n orders rollout status deployment/orders-api
kubectl -n orders get pods -l app=orders-api

# If playbook criteria call for rolling back one revision:
kubectl -n orders rollout undo deployment/orders-api

# Watch rollout completion, not just command submission.
kubectl -n orders rollout status deployment/orders-api

# Continue verifying via gateway/tracing/metrics:
# live traffic returned to stable revision,
# error rate, latency, and business completion rate recovered.
~~~

Commands are **examples for authorized environments**. In GitOps setups, controllers reconcile desired state and can overwrite manual `undo`s; modify the GitOps source of truth or trigger rollback via the release controller per process so two tools do not fight over state.

A rollback is complete only once actual results are verified:

- Expected replica set/digest is serving traffic.
- Capacity suffices for full load.
- Errors, latency, saturation, and business KPIs stabilize.
- Background jobs and consumers stop producing faulty side effects.
- No DB/event schema incompatibilities surface from the reverted change.

## 15. Incident Response: First Priority Is Reducing Impact

Handle operational incidents in priority order:

~~~text
Detect
   |
   v
Triage: impact, scope, severity
   |
   v
Assign roles / establish communication
   |
   v
Mitigate / contain blast radius
   |
   v
Restore critical user flows
   |
   v
Verify recovery and observe
   |
   v
Document timeline, root causes and follow-ups
~~~

Early on, you do not have to prove the exact root cause before reducing harm. If a timeout tweak just spiked payment failures, **halting the rollout or safely reverting** may be the immediate move while investigation continues.

### 15.1. Severity Based on Real Impact

Illustrative model:

| Level | Indicators | Response |
|---|---|---|
| SEV-1 | Widespread payment/ordering outage, data loss, or severe security risk | Activate incident command, mitigate immediately, regular comms |
| SEV-2 | Region or large user cohort degraded; rapid SLO burn | Cross-service coordination, prioritized investigation and recovery |
| SEV-3 | Scoped degradation with workaround, minor user impact | On-call triage, monitor, schedule fix |
| SEV-4 | Non-user-facing bug or internal issue | Backlog with owner and priority |

These are examples; organizations must define severity by business impact, security, financials, data integrity, and notification obligations, not merely 5xx volume.

## 16. Incident Response Roles

One person can handle multiple roles in minor outages, yet major incidents should avoid making one individual investigate, coordinate, and communicate simultaneously.

| Role | Responsibilities |
|---|---|
| **Incident Commander (IC)** | Sets priorities, owns overall action decisions, coordinates, adjusts severity |
| **Technical Lead / Ops Lead** | Leads technical investigation, proposes/executes mitigations, ensures commands are peer-checked |
| **Communications Lead** | Updates users/stakeholders on cadence with verified facts |
| **Scribe / Timeline Owner** | Logs events, timestamps, decisions, telemetry, and operators |
| **Service Owner / SME** | Supplies system context and assesses technical risks of steps |
| **Security/Data Lead** | Joins whenever secrets, data loss, authorization, or security obligations arise |

Use one **incident channel** and one shared timeline document. Major decisions like DB failover or disabling payment integrations require clear owners and result verification. Precise timestamps establish causal ordering, yet never paste tokens or customer data into timelines.

## 17. Formulate a Hypothesis Before Drilling

Drills are most valuable when testing an observable hypothesis:

> "If one Redis instance becomes unreachable for 3 minutes, Catalog Service holds error rates below its threshold using local caching and bounded fallback, without overloading the database."

A strong hypothesis specifies:

- **Steady state:** normal baseline metrics before the test, e.g., success ratio, latency, queue lag.
- **Fault:** injected failure, e.g., blocking traffic from one canary Pod to Redis.
- **Blast radius:** one Pod, a test namespace, a region, or a traffic slice.
- **Expected behavior:** timeouts, circuit breakers, graceful degradation, retry budgets, and recovery.
- **Measurements:** SLIs, error-budget impact, origin fallback rate, p95 latency, DB CPU.
- **Guardrails/stop:** caps on 5xx, DB saturation, customer impact, and max duration.
- **Recovery action:** clear fault injection, restore routes, scale capacity, verify data.
- **Owner/approval:** who knows how to intervene and holds authority to abort.

**"Let's kill Redis and see what happens"** lacks a hypothesis, scope, and stop rules. If you cannot measure the behavior under test, improve observability before injecting faults.

## 18. Drill Types from Low Risk to Fault Injection

You do not need to start by severing production networks.

### 18.1. Tabletop Exercise

Participants step through a scenario on paper or in a scripted meeting:

~~~text
10:00 Alert: checkout 5xx exceeds threshold
10:03 Dashboard: payment timeouts rising in region-a
10:06 Found recent timeout config change
10:08 Config owner is off-shift
10:10 Question: who has permission to abort the release?
10:12 Question: if we roll back, is the DB compatible?
~~~

Measures ability to locate runbooks, page the right people, scope impact, and make safe choices. Zero live-system changes keep risk tiny; however, it does not prove commands actually execute cleanly.

### 18.2. Game Day on Staging

Inject faults in a production-representative environment, such as:

- Killing a Pod actively serving requests.
- Blocking DNS or a mocked dependency.
- Throttling CPU/memory to test autoscaling and readiness.
- Adding latency or timeouts on a downstream endpoint.
- Pausing a consumer to observe backlog/lag and recovery.
- Emitting duplicate events to test idempotency.
- Simulating broken `ServiceAccount` permissions.

Use synthetic test data, bound resources, and never accidentally connect to production systems.

### 18.3. Narrowly Scoped Chaos Experiments

After staging validation, teams may run tightly bounded production experiments given approvals, observability, blast-radius limits, and automated rollbacks—for instance, targeting a single canary Pod with tiny traffic, short duration, and strict abort thresholds.

Never treat production chaos as mandatory. If a service holds sensitive customer data, irreversible risks, or unproven restores, stick to staging, shadow traffic, or tabletops until ready.

### 18.4. Disaster Recovery Exercises

Assumptions worth testing:

- Losing an availability zone.
- Losing a node pool, broker partition, or database replica.
- Losing access to the primary region.
- Having backups that restore slowly or turn out corrupted.
- Secrets manager or identity provider unavailable.
- Shipping a hotfix while CI/CD or the GitOps controller is down.

DR drills must verify data integrity and business outcomes post-restore, not merely that servers boot.

## 19. Safety Scope and Drill Stop Conditions

Every fault-injection drill needs explicit guardrails:

1. Scenario has an owner and environment-appropriate approval.
2. Never use real customer data in test environments lacking equivalent protections.
3. An observer holds fault-abort authority independent of the controller under test.
4. Bound region, service, replicas, traffic cohort, and duration.
5. Capture baseline and verify dashboards/alerts work before injecting.
6. Define **stop conditions** on error rate, latency, DB saturation, customer impact, or data corruption signs.
7. Prepare and pre-test rollback/restore on a small scope.
8. Forbid concurrent unrelated changes on the test target.
9. Maintain on-call comms and alerts in case impact leaks outside scope.
10. After stopping, verify fault injection is fully cleared so broken configs never linger.

**Stop conditions are not just timers expiring.** If data corruption or out-of-bounds impact appears, abort immediately per assigned authority without waiting for the timer.

## 20. Game Day Example: Payment Provider Latency Spike

### 20.1. Context

Order Service calls Payment Service, which calls an external provider. The payment path enforces a timeout budget and idempotency. The team wants to test whether elevated latency causes request pile-ups, retry storms, or duplicate payments.

~~~text
Client -> Gateway -> Order -> Payment -> Provider
                          |            |
                          |            +-- latency injection
                          |
                          +-> Order DB / event broker
~~~

### 20.2. Hypothesis

"If the provider adds a defined latency delay in the test environment, Payment Service returns controlled outcomes within the request deadline, circuit breakers/timeouts protect thread pools, retries stay within budget, and zero duplicate transactions occur."

### 20.3. Preparation

- Run in staging or against a sandbox provider with synthetic data.
- Establish a 10–15 minute baseline matching test traffic.
- Record p95/p99, timeout rates, retry counts, pool utilization, queue depths, and transaction statuses.
- Ensure every payment command carries proper idempotency keys.
- Prepare one-click fault removal and config restoration.
- Strictly forbid production credentials or live payment accounts.

### 20.4. Phased Execution

~~~text
T0:  Confirm system steady state
T1:  Enable latency injection for bounded test traffic
T2:  Observe timeouts, retries, error classes, and queueing
T3:  Alert fires; on-call performs triage
T4:  Test runbook mitigations (curb retries, circuit breaker...)
T5:  Remove fault injection
T6:  Verify recovery time, data integrity, and job states
~~~

Steps need not follow rigid fixed intervals. If any stop condition trips, abort and recover immediately.

### 20.5. Results to Record

- Did alerts reach the right responders?
- Did the team pinpoint `Payment → Provider` as the bottleneck?
- Did retries exceed budget?
- Did any request hang longer than promised client deadlines?
- Did pools/threads/DB degrade?
- Were there duplicate transactions or unreconciled "unknown" states?
- After clearing the fault, did services self-heal or need restarts?
- Were runbooks executable safely?

Drills exist to expose gaps; finding flaws is valuable data for hardening the system, never a reason to hide or discard observations.

## 21. Game Day Example: Message Broker Backlog

Suppose Notification Worker consumes broker events to send emails. The team tests pausing consumers for 10 minutes.

~~~text
Order Service -> Broker Topic -> Consumer Group -> Notification Worker
                     |
                     v
               Queue lag climbs
~~~

Hypothesis: while consumers are down, the broker retains messages per durability policy; lag climbs as expected; once consumers recover, backlogs drain without sending duplicate emails outside the idempotency contract.

Verify:

- Do producers keep succeeding or hit backpressure?
- Do broker retention and disk hold messages across the test window?
- How do consumer group rebalances behave?
- Are messages redelivered upon restart?
- Do workers enforce idempotency keys and deduplication?
- While draining backlog, do workers rate-limit to avoid overloading the email provider?
- Did queue-lag alerts fire?
- Is there dead-letter handling separating malformed messages from transient errors?
- Do MTTD and recovery time meet event-processing SLOs?

Warning: **broker lag returning to 0 does not prove zero lost or duplicate messages**. Cross-check message counts, outcomes, and business invariants during the test.

## 22. Database Failover Drill Example

A DB primary failover differs from Deployment rollbacks because of state and replication:

~~~text
Service Pods -> DB Primary A ---- replication ----> Replica B
                        |
                        | simulated controlled failover
                        v
                     New Primary B
~~~

Before the drill:

- Verify backup/restore points and permissions.
- Assess replication lag, failover policy, and risk of unreplicated writes.
- Use test data or risk-matched environments.
- Inspect DNS/service discovery, connection pools, and transaction retries.
- Ensure writes enforce proper idempotency/transaction semantics.
- Define acceptable RPO and post-failover data reconciliation checks.

During the drill, log when writes stall, when the new primary accepts traffic, when services succeed again, and client connection recovery lag. Never trigger production failovers "just to see" without formal approvals and data-safety guarantees.

## 23. RTO, RPO, MTTD, MTTA, and MTTR

Metrics enable comparing recovery capability, provided measurement points are defined explicitly.

| Metric | Practical Meaning | Caveat |
|---|---|---|
| **MTTD** – Mean Time To Detect | Average time from failure onset until monitoring/on-call detects it | "Failure onset" must be simulated or derived from a trusted timeline |
| **MTTA** – Mean Time To Acknowledge | Average time for on-call to acknowledge an alert | Not equivalent to mitigation |
| **MTTR** – Mean Time To Restore/Recover | Average time to restore service per organizational definition | Define "restored": serving users properly, not merely Pod Ready |
| **RTO** – Recovery Time Objective | Target maximum time to restore service after disruption | A target, not an automated measurement |
| **RPO** – Recovery Point Objective | Maximum acceptable data loss measured in time | Applies to stateful restore/DR scenarios |
| **Error-budget burn** | Consumption speed of allowable SLO misses in a window | Depends on SLI and denominator |

A single drill measuring 9 minutes from fault injection to steady state is **one observation** in one scenario, not your organization's MTTR. Collect multiple categorized incidents/drills before claiming trends.

### Example Targets by Critical Flow

- Checkout: recovery target set by business needs; zero duplicate charges allowed.
- Search: degraded mode acceptable while rebuilding indexes.
- Notifications: brief delays tolerable if broker retention and user commitments allow.
- Reporting batches: multi-hour RTO may fit, while RPO/data completeness remains strict.

Never apply identical RTO/RPO across every service; ground targets in business requirements and architectural reality.

## 24. Blameless Post-Incident Reviews

After an incident or game day, clarify **what happened, why the system allowed it to happen, how teams responded, and what changes will make the next time better**.

Review outline:

1. **Summary:** user and system impact, scope, duration.
2. **Timeline:** changes, metrics, alerts, detection, actions, recovery.
3. **What worked:** effective measures, e.g., canary capping blast radius at 5%.
4. **What did not work:** late alerts, missing rollback permissions, dashboards lacking version splits.
5. **Contributing factors:** architecture, policies, tests, dependencies, comms, runbooks.
6. **Detection gap:** which SLIs/alerts missed real business impact.
7. **Recovery gap:** slow steps or actions lacking safe execution paths.
8. **Action items:** concrete improvements, priorities, owners, due dates, verification checks.
9. **Follow-up:** plan to verify fixes and re-drill failed parts.

A **blameless** mindset does not mean skipping professional accountability; it uncovers the systemic, incentive, and technical conditions that invited error rather than stopping at "operator typed the wrong command." Every remediation item still requires clear owners and deadlines.

## 25. Remediation Actions Must Be Verifiable

Items like "improve monitoring" or "be more careful" are impossible to verify complete. Replace them with specifics:

| Finding | Verifiable Action |
|---|---|
| Alerts paged someone on vacation | Configure on-call escalation and test paging backup |
| Couldn't tell which Pods ran new config | Tag config revisions in deployment metadata and dashboards |
| GitOps controller overwrote manual rollback | Create GitOps source-of-truth rollback runbook and drill it |
| Cache outage overloaded database | Bound fallback concurrency, add circuit breaker, and load-test |
| Low 5xx yet broken checkout | Add business completion SLI and invariant checks |
| Secret rotation owner unknown | Register ownership, expiry alerts, and rotation drills |
| Broker redelivery sent duplicate emails | Add idempotency store and duplicate-message integration tests |
| Migration state unclear post-revert | Add expand–contract checklist and compatibility tests |

Each action item needs:

- Accountable owner.
- Impact-based priority.
- Measurable completion criteria.
- Evidence from tests or production rollout.
- Target verification date.
- Proof that the identified failure mode is reduced.

## 26. Automating Incident Drills Without Automating Harm

A drill framework can trigger test-environment scenarios via scripts or chaos controllers. However, automation needs strict bounds:

~~~text
Controller starts experiment
   |
   v
Verify preflight:
  target allowlisted?
  environment correct?
  incident already active?
  observers available?
  abort path tested?
  monitoring healthy?
   |
   +-- No --> REFUSE TO RUN
   |
   v
Apply bounded fault (time/namespace/traffic)
   |
   v
Observe and compare with stop thresholds
   |
   +-- Stop threshold crossed --> REMOVE FAULT + RESTORE
   |
   v
End experiment
   |
   v
Remove fault + verify recovered steady state
   |
   v
Export evidence and open action items
~~~

**"Disable fault injection after X minutes" is unsafe if automation crashes midway.** Build TTLs/leases, external cleanup, or watchdogs decoupled from the component under test. Pair hard-timed faults with an independent monitor controller and verify cleanup in test environments first.

When using network policies, chaos meshes, or service-mesh fault injection, allow only registered targets; never accept arbitrary namespace/Pod selectors from unauthorized callers.

## 27. Sample Game Day Plan

**Topic:** "Loss of one Order Service Pod and rising retries when Payment Service slows down."

**Goal:** verify readiness, retry budgets, error rates, alerting, runbooks, and multi-team coordination.

### 27.1. Before the Exercise

- Pick staging or an approved production slice.
- Write the hypothesis and stop conditions.
- Confirm synthetic traffic, test data, and zero real payments.
- Record baseline SLIs and infra metrics.
- Assign IC, technical lead, communications lead, and scribe.
- Test fault-abort permissions and rollback paths.
- Notify teams who might see test alerts so drills are not mistaken for live outages.

### 27.2. During the Exercise

1. Inject a bounded fault, e.g., latency on the Payment mock.
2. Scribe logs injection timestamp and first shifting metric.
3. Observe alert firing and on-call acknowledgment.
4. IC classifies impact severity and assigns investigators.
5. Technical lead isolates the slow dependency and selects mitigation.
6. If guardrails trip, abort proactively rather than forcing completion.
7. Remove the fault and verify requests succeed again.
8. Inspect non-terminal transactions or events.

### 27.3. After the Exercise

- Finalize detection and recovery timelines.
- Compare against SLOs/error budgets and blast-radius limits.
- Document gaps in runbooks, permissions, dashboards, and coordination.
- Create owned action items and re-test.
- Archive results by environment and release/config revision for future comparison.

## 28. Game Day Report Template

~~~markdown
# Game Day: Payment latency

## Scope
- Environment: staging
- Services: order-service, payment-service
- Fault target: payment mock, synthetic traffic only

## Hypothesis
- Order Service maintains bounded timeout/retry behavior.
- No duplicate payments or inconsistent order state.

## Preconditions
- Observability/alerting verified
- Rollback path tested
- IC and technical observer assigned

## Steady state
- Success rate: [measurement]
- p95 latency: [measurement]
- Queue lag: [measurement]

## Timeline
- T0: baseline confirmed
- T1: fault injected
- T2: first SLI regression
- T3: alert acknowledged
- T4: mitigation performed
- T5: fault removed
- T6: service restored

## Findings
- Detection:
- Diagnosis:
- Recovery:
- Data integrity:
- Communication:

## Follow-ups
- Action:
- Owner:
- Verification:
~~~

`[measurement]` fields are template placeholders, not real measurements. Actual reports must include timestamps, dashboard/trace links, and change records while omitting secrets or customer data.

## 29. Data and Security Controls in Drills

Game days can trigger security incidents if teams casually use production accounts, inspect secrets, disable auth, or send synthetic payloads to live partners.

Rules:

- Use test/sandbox credentials and synthetic data in staging.
- Never copy PII, tokens, or live transaction payloads into tickets/recordings.
- If experiments touch third-party providers, use sandboxes or explicit agreements and bounds.
- Manage privileged steps via temporary roles, audits, and expirations.
- Never disable security controls "to make the game day easier" in live environments.
- Never pass fault-injection payloads through unauthenticated paths.
- When replaying recorded messages, isolate synthetic traffic from production business events.
- Post-drill, confirm test resources, temporary permissions, debug logs, and fault configs are cleaned up.

Security is part of success: a drill proving great latency resilience while leaking secrets into logs still exposes a flaw needing remediation.

## 30. When Must a Change Be Halted?

The following situations typically warrant HOLD or ABORT depending on policy:

- Critical-flow SLIs drop with evidence linked to the change.
- Canary exhibits correctness bugs or irreversible side effects.
- Unstable readiness, recurring Pod restarts, or insufficient spare capacity.
- Metrics stop distinguishing stable/canary versions or lag severely.
- Database replication lag crosses safe limits.
- Queue lag and retries trend toward exhausting dependencies.
- An active incident hits the same resource group, corrupting test comparisons.
- No one holds rollback permissions or the rollback path is broken.
- Preflight results mismatch approved artifact/config revisions.
- Security, data-loss, or unauthorized-access alerts fire.

During an urgent hotfix for an active outage, organizations may allow exception paths with dedicated approvals and controls. Always log rationale, execution authority, and post-action verification—never allow anonymous bypasses.

## 31. Connecting Changes to Observability

With only CPU and Pod Ready dashboards, teams struggle to tell where a change breaks users. A minimum SLO-based observability stack includes:

- **Metrics:** request success/latency, dependency errors, retry rates, queue lag, saturation, and business outcomes.
- **Traces:** request paths across HTTP/RPC/brokers; spans tagged with release/config revisions where policy permits.
- **Logs:** structured events by severity, error codes, and trace correlation; zero raw tokens/PII.
- **Release annotations:** deployment/config-switch markers overlaid on dashboards.
- **Alerts:** multi-window SLO burn rate, critical invariants, and dependency outages.
- **Synthetic checks:** safe test journeys supplying signal when real traffic is sparse.
- **Audit trails:** who changed configs/feature flags/network policies, when, and the outcome.

When traces are sampled, one healthy trace never proves the whole system is safe. Conversely, one isolated error trace does not prove the entire canary is failing; combine metrics and business impact.

## 32. Coordinating with Peer Service Owners

A Gateway change can impact Order, Catalog, and Auth. The Gateway team cannot declare a change safe solely because gateway Pods are Ready.

Coordination steps:

1. List affected downstream services and request classes.
2. Confirm on-call responders and contacts across dependencies.
3. Align on business invariants: no double charges, no lost orders, no data leaks.
4. Identify shared dashboards to watch and owners per SLI.
5. Document intervention authority: who can roll back gateway, toggle flags, stop consumers, or shift traffic.
6. Run an end-to-end check with synthetic data.
7. Post-change, watch both user flows and dependencies, not just the modified component.

Across multiple timezones, make runbooks explicit enough that the next shift's on-call can take over from the change record without tracking down the original author.

## 33. Case Exercise: A Config Change Triggers an Outage

An ordering flow follows:

~~~text
Mobile Client
    |
    v
API Gateway
    |
    v
Order Service
    |----> Inventory Service -> Inventory DB
    |----> Payment Service -> External Provider
    |
    +----> Kafka: OrderCreated
                |
                v
         Notification Worker
~~~

A team plans to lower `payment-client-timeout` from 800 ms to 250 ms to improve latency. The service processes 40,000 valid requests per hour; Payment Provider occasionally responds in 300–500 ms. A 10% canary rollout is scheduled, yet dashboards currently track only aggregate 5xx ratio for Order Service.

### Questions

1. Which dependencies and business behaviors could this change impact?
2. What preflight checks are missing before opening 10% traffic?
3. Why is Order Service's aggregate 5xx insufficient to decide promotion?
4. How should PASS, FAIL, and UNKNOWN criteria be defined?
5. If Payment Service sees a request timeout, should it unconditionally retry the charge?
6. When errors spike, must rollback plans consider already-emitted transactions or messages?
7. Design a staging game day to test elevated provider latency without triggering real charges.
8. Post-drill, which actions need owners and re-testing?

### Analysis Guide

- Tight timeouts can spike client cancellations, retries, pending payments, and indeterminate outcomes; rely on idempotency/reconciliation to prevent double charges.
- Preflight needs provider latency distributions, retry budgets, deadlines, canary/stable isolation in metrics, business success rates, and validated rollback configs.
- Aggregate 5xx masks failures confined to a 10% cohort; slice metrics by release version, route, and dependency.
- PASS requires sufficient samples, fresh metrics, and passing timeout/latency/success thresholds. FAIL triggers when errors or correctness cross limits. UNKNOWN applies on missing data, cohort mismatch, or concurrent dependency incidents.
- Retries must follow idempotency contracts and confirmed provider states, never assuming a timeout means unpaid.
- Rolling back timeout configs does not undo already-sent payments or events; monitor pending states and reconcile data.
- Game day uses a latency-injected provider mock, synthetic orders, guardrails, and an abort switch.
- Action items cover version-sliced dashboards, retry-budget tests, timeout SLO reviews, rollback playbooks, and duplicate-prevention tests.

## 34. Common Mistakes

1. **Deploying to 100% before verifying:** failing to bound blast radius when canarying is possible.
2. **Relying solely on Pod health:** ignoring business success and downstream effects.
3. **Lacking owners/rollback paths:** nobody knows who holds halt authority during outages.
4. **Changing configs without revisions:** impossible to trace which Pods hold which values.
5. **Treating an empty dashboard as zero errors:** data may be missing; HOLD instead.
6. **Treating error budgets as permission to break things:** ignoring data corruption and security risks.
7. **Drilling by randomly killing production services:** lacking hypotheses, guardrails, or approvals.
8. **Skipping baseline measurements before injection:** impossible to isolate the injected impact.
9. **Cleaning up faults manually without TTLs/leases:** a crashed controller leaves faults active indefinitely.
10. **Measuring only Pods returning Ready:** fails to prove user journeys recovered.
11. **Ignoring queues and side effects:** workers replay messages and duplicate transactions.
12. **Rolling back images while forgetting DB migrations:** legacy code breaks on newer data formats.
13. **Writing raw secrets/PII into drill reports:** leaking sensitive data outside production logs.
14. **Blame-focused postmortems:** overlooking tooling, process, and design flaws.
15. **Slogan action items:** lacking owners or verification tests.
16. **Not re-drilling after fixes:** never verifying the failure mode is truly eliminated.
17. **Stacking overlapping changes:** obscuring causality and complicating targeted rollbacks.
18. **Closing incidents when alerts clear:** ignoring data integrity and lingering backlogs.

## 35. Controlled Operational Change Checklist

- [ ] Purpose, artifact/config revisions, and service owner identified.
- [ ] Affected dependencies, user scope, and data mapped.
- [ ] Risk classified; SLO/error budget and active incidents weighed.
- [ ] API, message, and database schema compatibility verified where relevant.
- [ ] Preflight checks and version-sliced metrics/traces ready.
- [ ] Staged rollout, canary/flags, or appropriate blast-radius bounds configured.
- [ ] Explicit PASS, FAIL, UNKNOWN criteria and next actions defined.
- [ ] Minimum sample size, observation window, and metric freshness enforced.
- [ ] Practical rollback/roll-forward path and operator permissions verified.
- [ ] No conflicting concurrent changes against the same target.
- [ ] Active observer and on-call contacts confirmed during rollout.
- [ ] Post-change verification confirms SLIs, business outcomes, and data integrity.
- [ ] Change record, decisions, and evidence archived without secrets.
- [ ] Follow-up process ready for any deviations or incidents.

## 36. Incident Drill Checklist

- [ ] Hypothesis stated for a specific failure mode.
- [ ] Steady state measured before the experiment.
- [ ] Smallest meaningful environment and scope selected.
- [ ] Synthetic data used and real side effects isolated where possible.
- [ ] Fault, duration, blast radius, and stop conditions defined.
- [ ] IC/technical observer and abort-authorized operator assigned.
- [ ] Dashboards, alerts, runbooks, and permissions checked before injection.
- [ ] Rollback/cleanup operates independently of the component under test.
- [ ] Practiced triage, mitigation, communications, and recovery.
- [ ] Measured MTTD/MTTA/recovery, backlogs, and business invariants.
- [ ] Verified fault removed and system returned to steady state.
- [ ] Archived timeline report, findings, and owned action items.
- [ ] Verified fixes via re-drill or appropriate integration tests.

## 37. Conclusion

Controlled operational change means **exposing risk before expanding blast radius**: knowing exactly what changes, who owns it, which metrics prove safety, when to HOLD or ABORT, and how to recover. SLOs and error budgets offer a shared language to balance change velocity against service quality, without replacing data protection, security, and business correctness.

Incident drills turn runbooks into real capability. A strong game day pairs a hypothesis, steady state, bounded fault, thorough observation, stop conditions, and recovery verification; its output is evidence to harden systems and teamwork, never reckless risk-taking. Combining **progressive delivery + SLO-based decisions + practiced recovery** lets microservices ship more frequently while keeping incident scope and duration under control.
