# Incident Reviews and Corrective Action Tracking

## 1. Objective

In a Microservices system, restoring service after an outage is necessary but insufficient. If operations merely patch symptoms, close the incident ticket, and return to shipping features, the same failure class can recur on the next deployment. Conversely, an overly long postmortem meeting focused on assigning personal blame or spawning dozens of unowned tasks does nothing to make the system more reliable.

An **incident review (postmortem)** reconstructs what happened, identifies the conditions that enabled the outage to arise and spread, evaluates detection/response effectiveness, and extracts verifiable improvements.

**Corrective and preventive action tracking** ensures lessons do not stop at documentation: every action must have an accountable owner, priority, deadline, expected outcome, and evidence proving risk was reduced.

This lesson belongs to the **Operations and SLO** track and focuses on turning operational telemetry and incident reviews into continuous architectural and procedural improvements.

After reading, learners can:

- Distinguish incidents, symptoms, impacts, triggers, contributing factors, and systemic flaws.
- Prepare evidence-based, blameless incident reviews.
- Reconstruct accurate timelines from metrics, logs, traces, deployment events, and customer reports.
- Quantify impact using SLIs/SLOs, error budgets, impacted users, and disrupted business flows.
- Analyze not only technical mechanisms, but also factors increasing failure probability, blast radius, and duration.
- Categorize actions into prevention, detection, containment, recovery, and learning.
- Write actions with a DRI/owner, deadline, success criteria, verification evidence, and status.
- Evaluate action effectiveness via tests, dashboards, game days, or targeted drills.
- Track recurring incidents and continuously improve response and deployment workflows.

## 2. Concepts to Distinguish

| Concept | Meaning | Example |
|---|---|---|
| Event | An observable occurrence | Pod restart, rising HTTP 503s |
| Alert | Signal flagged per a rule | Checkout success below threshold |
| Incident | Service disruption or degradation requiring coordinated response | Users unable to place orders |
| Symptom | Visible manifestation of the incident | Timeouts, elevated p99, queue lag |
| Trigger | Event close to onset | Deploying a new retry config |
| Contributing factor | Condition making failure more likely, worse, or harder to spot | Missing retry budget, missing alerts |
| Root cause | One or more core mechanisms within a specific causal model | Retry amplification exceeding provider quota |
| Impact | Harm to users or business | 9,000 failed checkouts |
| Mitigation | Action quickly reducing harm | Disabling feature flag, shifting traffic |
| Resolution | Incident no longer causes impact per defined criteria | Business success recovered |
| Corrective action | Fixing an exposed weakness | Bounding cross-service retries |
| Preventive action | Reducing likelihood of similar failure variants | CI chaos test for downstream 429s |
| Follow-up | Tracked work after an incident | Has owner, deadline, acceptance criteria |
| Postmortem | Post-incident record and analysis | Timeline, impact, factors, actions |

**An incident does not equal a single bug.** An outage often emerges from multiple systems and conditions combining: 429 handling code, retry configs, rising traffic, provider limits, and an insufficiently sensitive alert.

**Mitigated does not mean root cause fixed.** Shifting traffic back to an older version stops errors, yet if shared retry policies stay flawed, the risk remains.

**Closed ticket does not mean risk reduced.** An action only delivers value when its effect is verified or residual risk is explicitly accepted.

## 3. Three Goals of Incident Reviews

### 3.1. Understand What Happened

Build a shared, evidenced account: what users experienced, which services and dependencies participated, how state transitioned, and when impact began and ended.

### 3.2. Understand Why the System Allowed It to Happen

Go beyond "caused by the new deploy." Ask why a change passed testing, deployment, and monitoring yet caused wide harm; why retries amplified load; why a dependency glitch cascaded; and why detection lagged.

### 3.3. Change Future Response Capability

Produce a small set of high-leverage actions: stronger prevention, smaller blast radius, earlier detection, faster recovery, or better responder data. Then track them through to verified proof.

A 20-page postmortem with zero actionable items is far less useful than a concise, accurate document driving three owned, verifiable improvements.

## 4. Blameless Culture

Incident reviews aim to improve systems, not find someone to punish. In real operations, people make decisions based on visible information, time pressure, tools, and existing processes.

Ineffective questions:

- "Why did Engineer A deploy a broken change?"
- "Who forgot to watch the dashboard?"
- "Who is to blame for the service going down?"

Effective questions:

- "At deploy decision time, which signals were visible?"
- "Which missing guardrail let this change through the pipeline?"
- "What information would have helped on-call spot this sooner?"
- "What conditions caused a reasonable action at the time to yield large harm?"
- "How can we design the system so similar errors are harder to trigger or less impactful?"

Blameless **does not mean zero accountability for execution**. Every follow-up needs a Directly Responsible Individual (DRI) and clear decisions. Accountability here drives improvement—never use postmortems as disciplinary records.

Stick to verifiable facts, separate facts from hypotheses, and avoid rewriting history using knowledge only learned after the incident.

## 5. When Should You Hold an Incident Review?

Not every minor alert warrants a big meeting. Base criteria on impact/risk, such as:

- A critical SLO was breached or substantial error budget burned.
- Users could not complete core business journeys.
- Data was lost, corrupted, or exposed—or risked being so.
- A safety, security, compliance, or financial incident occurred.
- Recovery exceeded target times.
- A failure mode recurred.
- A near miss could have caused major harm under slightly different conditions.
- A complex failure spanned multiple services or third parties requiring shared learning.
- The incident drove major changes to release or operational processes.

Multiple review tiers can be used:

| Tier | Example | Review Format |
|---|---|---|
| Severe | Widespread checkout outage, data loss | Formal multi-team postmortem |
| Moderate | Single region or cohort impacted, recovered | Template-based review |
| Minor | Brief outage, limited impact | Short review or grouped trend review |
| Near miss | Guardrail caught defect before user impact | Evaluate what protected users and remaining gaps |

Organizations set exact tiers. Never incentivize downgrading incidents just to dodge meetings or avoid recording error-budget burn.

## 6. Lifecycle from Detection to Verified Improvement

A manageable lifecycle:

~~~text
Detect and confirm impact
            |
            v
Declare incident, assign severity
            |
            v
Respond and mitigate impact
            |
            v
Recover, verify user restoration
            |
            v
Collect evidence, finalize timeline
            |
            v
Blameless incident review
            |
            v
Create actions with owners and success criteria
            |
            v
Prioritize, implement, verify
            |
            v
Monitor effectiveness / recurrence
            |
            +----> Update runbooks, SLOs, architecture, training
~~~

Do not wait until every causal question is answered before restoring service. During an incident, prioritize mitigating harm; deep analysis follows once the system stabilizes and key evidence is preserved.

## 7. Roles During Response and Review

An incident may involve these roles depending on team size:

- **Incident Commander (IC):** coordinates response, aligns priorities, decides escalations, ensures every track has an owner.
- **Technical Lead / Operations Lead:** leads technical triage, executes mitigations/rollbacks, checks safety.
- **Communications Lead:** sends internal and customer updates on an agreed cadence.
- **Scribe / Timeline Owner:** logs milestones, actions, evidence, hypotheses, and outcomes.
- **Service Owner:** provides system context, verifies behavior, and owns service-level actions.
- **Review Facilitator:** runs the postmortem, separates facts from speculation, keeps focus non-punitive.
- **Action DRI:** individual responsible for driving one action through to verified completion.

Not every incident needs seven distinct people. In small teams one person wears multiple hats, though during major outages avoid forcing the engineer fixing production to simultaneously handle all communications and timeline scribing.

Incidents touching customers, security, or legal duties must involve the proper functions; technical docs do not replace mandatory notification workflows.

## 8. Gathering Evidence Before the Review

Strong reviews draw from multiple sources:

| Source | Can Confirm | Interpretation Warning |
|---|---|---|
| Metrics/SLIs | Error rates, latency, traffic, error budget | Distinguish missing data from 0 |
| Distributed traces | Request paths, retries, dependencies, critical path | Sampling and missing spans |
| Structured logs | Error classes, timestamps, correlation IDs | Log volume shifts across versions |
| Deploy events | When images/configs/flags/schemas changed | Deploy started differs from traffic shifted |
| Change audits | Who/what altered policies, flags, infra | Do not assume latest change caused it |
| Kubernetes events | Pod restarts, readiness, scheduling | Event retention can be short |
| Database metrics | Pool waits, locks, query latency, saturation | A long DB span does not always mean slow SQL |
| Broker metrics | Lag, backlogs, retries, DLQs | Queue delay differs from processing delay |
| External provider status | 429s, quotas, outages, regions | Provider status updates often lag |
| Customer support | Broken user journeys and scope | Reports arrive late or skew non-representative |
| Chat/incident notes | Response decisions and actions | Human memory errs |

Preserve references to dashboard snapshots, trace IDs, deployment records, changelogs, commits, and permissible logs. Never dump passwords, tokens, card data, or PII into a postmortem archive merely for "completeness."

### 8.1. Evidence Must Be Preserved

Metrics may downsample or expire; logs rotate; ephemeral Pods vanish; rollout history gets overwritten. Scribes should capture key snapshots/links under proper retention and access policies instead of relying on memory days later.

### 8.2. Surface Unknowns Explicitly

Example:

~~~text
FACT: 14:12 checkout error rate jumped to 12%.
FACT: Payment CLIENT spans show three attempts.
HYPOTHESIS: Retry amplification exceeded provider quota.
UNKNOWN: Cache-miss impact in first 4 minutes due to missing metrics.
EVIDENCE NEEDED: Per-minute Provider 429s and retry attempts per request.
~~~

This separation stops unverified guesses from solidifying into false facts.

## 9. Building Timelines in Absolute Time

A clear timeline states dates, timezone, sources, and event types. Below is an illustrative scenario, not real system data:

| Time (ICT, UTC+7) | Event | Evidence |
|---|---|---|
| 14:00 | Deploy Checkout v2.4.1 starts | CI/CD deployment event |
| 14:05 | Canary 5% receives traffic | Gateway traffic split |
| 14:10 | Canary scales to 50% | Rollout controller |
| 14:12 | Checkout errors begin rising | Request error metric |
| 14:14 | Provider 429s surge | Provider response metrics |
| 14:18 | SLO burn-rate alert fires | Alert rule |
| 14:21 | On-call acknowledges incident | Incident channel |
| 14:25 | Rollout paused | Rollout event |
| 14:29 | Canary traffic drained to 0 | Gateway config |
| 14:33 | Request error rate drops | Per-version metrics |
| 14:37 | Checkout business success recovers | Business SLI |
| 15:05 | Backlog confirmed cleared | Queue/dashboard |
| 15:20 | Incident closed, moved to monitoring | Incident record |

Never conflate **onset** with **detection**. Here failures started at 14:12, alerts fired at 14:18, on-call acknowledged at 14:21, mitigation took effect at 14:29, and users recovered at 14:37.

Gaps between milestones spotlight improvements:

- Why did detection lag 6 minutes?
- Why 3 minutes from alert to acknowledgment?
- Why 8 minutes from acknowledgment to traffic rollback?
- Why did business success recover slower than traffic shift?
- Did queues, stale connections, or corrupted data linger?

Note clock-skew uncertainty across hosts when relevant. Store raw UTC timestamps where possible and render in one consistent timezone.

## 10. Quantifying User Impact

Never summarize impact merely as "Checkout was down for ~25 minutes." Ask **who was impacted, what broke, where, for how long, and with what business consequences**.

Impact dimensions include:

- User impact start/end (not just incident open/close).
- Count of failed or deadline-breaching requests.
- Unique impacted users/tenants/sessions where validly measurable.
- Regions, API routes, payment methods, client types, or cohorts.
- Checkout/payment/order success rates.
- Count of duplicate, missing, or reconciliation-needed transactions.
- Delayed or DLQ-routed events.
- Consumed SLA/SLO error budget.
- Support tickets and operational load.
- Revenue impact when backed by sound data analysis.
- Correctness, privacy, security, or compliance impact if relevant.

Never equate failed request counts with impacted users: one user retrying multiple times inflates requests. Without proper deduplication, write "9,000 failed requests"—never "9,000 affected customers."

### 10.1. Technical Impact vs. Business Impact

An API returning 200 does not guarantee users succeeded. Example:

~~~text
HTTP 2xx held at 99.9%
Checkout completion dropped from 98% to 90%
Payment authorized without Order creation surged
~~~

Measuring only 5xx misses business outages. Reviews must inspect business events, reconciliation, and data consistency.

### 10.2. Near Misses Matter Too

A canary rollout halted automatically by guardrails before hitting customers can be a defensive win. Reviews should examine what worked, any lingering gaps, and whether those guardrails would hold at larger scale.

## 11. Linking Impact to SLIs, SLOs, and Error Budgets

### 11.1. SLIs and SLOs

An **SLI** is a measurable quality indicator, such as valid checkout requests completing accurately under two seconds.

An **SLO** is the window target for that SLI, e.g., 99.9% of checkout requests meeting criteria over 30 days.

An **error budget** permits a bounded miss rate, e.g., with a 99.9% SLO the budget is 0.1% of valid requests in the same window.

Illustrative example:

~~~text
SLO:                     99.9% good requests
Window:                  30 days
Eligible requests:       20,000,000
Error budget:            0.1% × 20,000,000 = 20,000 bad requests
Incident bad requests:    9,000
Budget consumed:          9,000 / 20,000 = 45%
~~~

If 6,000 bad requests were already spent earlier, total 15,000 represents 75% of the window's budget. Figures here are illustrative, not live data.

Bad request counts must follow the exact SLI definition, window, and eligible traffic set. Never grab raw 5xx from an arbitrary route and compare it directly against an error budget defined over different journeys.

### 11.2. Request-Based SLOs vs. Time-Based SLOs

An availability SLO measured by minutes or time intervals has a different error budget from a request-based SLO. Never convert 0.1% of requests into equivalent downtime minutes unless traffic assumptions and measurement rules permit it.

With a continuous minute-based 99.9% SLO over 30 days, the time fraction equals ~43.2 minutes, though real calculations depend on how "good minute" and windows are defined. Every organization must publish its measurement model.

### 11.3. Burn Rate

**Error budget burn rate** describes budget consumption speed relative to the steady allowed pace. When high burn persists, multi-window alerts detect issues far earlier than watching monthly error totals alone.

Reviews should ask:

- When did alerts fire relative to when the SLI began degrading?
- Were alerts noisy or delayed by aggregation windows?
- Did indicators slice properly by journey/region/version?
- Did HTTP-only checks miss business correctness failures?
- Did on-call see burn rate and impact, or merely high CPU?

Never reuse one rigid burn-rate threshold across systems with differing SLOs and risk profiles.

## 12. Response Milestones and Definitions

Common timing metrics:

- **Time to detect:** from impact start until the signal is detected.
- **Time to acknowledge:** from alert/page until responder acknowledgment.
- **Time to mitigate:** from chosen anchor (e.g., impact start or incident declare) until impact drops to acceptable bounds.
- **Time to restore/recover:** until service and business SLIs recover per criteria.
- **Time to resolution:** until the incident closes per process, possibly after recovery.
- **Time to learn/verify:** until critical actions are verified effective.

Abbreviations like MTTD, MTTA, and MTTR are defined differently across organizations—especially MTTR, which can mean repair, restore, or resolve. **Always state definitions and start/end anchors**; never compare numbers across teams using different definitions.

Mechanically averaging recovery times can hide extreme tail outages. Inspect distributions, severity breakdowns, and the slowest stages.

## 13. Using Traces, Logs, and Metrics to Understand Failure Mechanics

Example trace:

~~~text
POST /checkout                Checkout v2.4.1       4,200 ms
  inventory.reserve          Inventory v1.9.0        200 ms
  payment.authorize          Payment v3.2.5        3,500 ms
    provider attempt 1       429                    250 ms
    retry.wait                                     500 ms
    provider attempt 2       429                    250 ms
    retry.wait                                   1,000 ms
    provider attempt 3       timeout              1,500 ms
  order.persist              not executed
~~~

Questions to answer:

- Why did Payment retry HTTP 429? Is 429 retryable per contract?
- Did retries apply exponential backoff/jitter and an overall retry budget?
- Did upstream retry an RPC that Payment was already retrying internally?
- Is there a shared provider quota or rate limit?
- Did API Gateway/Checkout enforce deadlines to halt retries?
- Did errors hit only the new revision or stable as well?
- How did pre-deploy behavior differ in attempts and wait times?
- Were transactions or connection pools held open while sleeping between retries?

Traces inspect individual request paths; metrics quantify system-wide rates. If head/tail sampling keeps more error traces than successes, never count traces to estimate error rates.

Logs supply error classes, response codes, correlation IDs, and fallback branches. Deployment markers supply runtime changes. Synthesize all three before confirming hypotheses.

## 14. Moving from "Root Cause" to Multi-Factor Models

A weak explanation:

> Root cause: Developer forgot to configure retries properly.

A systems-grounded explanation:

~~~text
TRIGGER
  Checkout rollout changed timeouts and enabled new payment path
        |
        v
MECHANISM
  Client 429 retries + downstream Payment retries
        |
        v
AMPLIFICATION
  Multiple attempts per checkout rapidly exhausted provider quota
        |
        v
USER IMPACT
  Checkout timeouts / failed payment authorizations
        |
        +-- Late detection due to HTTP-5xx-only alerting
        +-- Canary promoted 5% -> 50% with insufficient business samples
        +-- Slow rollback due to missing one-step traffic shift
        +-- In-flight data required post-recovery reconciliation
~~~

This model captures:

- **Trigger:** the rollout change.
- **Direct mechanism:** retry amplification exceeding provider capacity.
- **Contributing factors:** unbudgeted multi-layer retry policies, shared quota.
- **Detection weakness:** alerts missed business-success drops early.
- **Response weakness:** unstandardized rollback steps.
- **Lingering impact:** queues and transactions needing reconciliation.

You do not need to force a single "root cause." In complex systems, mapping multiple contributing factors lets teams add improvements across several defense layers.

## 15. Root-Cause Analysis Techniques

### 15.1. Five Whys: A Prompt, Not a Rigid Linear Chain

Example:

1. Why did checkout time out? Payment requests exceeded the deadline.
2. Why did Payment exceed the deadline? Multiple retries and backoffs occurred.
3. Why were retries excessive? Both Checkout and Payment retried.
4. Why did both retry? There was no end-to-end policy or unified retry budget.
5. Why was there no policy? Lacked resilience/contract test criteria for dependency quotas.

This explores one causal branch; it does not prove only one cause existed. Examine provider outages, load spikes, quotas, and alerting in parallel.

### 15.2. Fault Trees or Causal Graphs

Map **AND/OR** conditions leading to impact. For instance, "Checkout fails" occurs if `(Payment times out AND no fallback exists) OR (Order DB outage)`. Causal graphs catch parallel branches missed by linear Five Whys.

### 15.3. Counterfactuals

Ask what would have happened **if a different defense layer existed**:

- With a shared attempt cap/budget, would provider 429s still amplify?
- Had canary halted at 5%, would blast radius shrink?
- With business-completion alerts, would the team detect before 14:18?
- With an automated rollback runbook, would recovery time drop?

Counterfactuals evaluate improvement leverage rather than asserting certainty about an unobserved alternate history.

### 15.4. Separating Evidence from Hypotheses

Back every conclusion with evidence links or timestamps. Where data lacks, mark "likely" or "unresolved," identify missing instrumentation, and note how uncertainty affects decisions.

## 16. Reviewing the Response, Not Just the Technical Bug

An incident review should inspect every stage:

| Stage | Key Questions |
|---|---|
| Detection | What was the first signal? Why was alerting early or late? |
| Triage | Were scope, severity, and owners identified quickly? |
| Diagnosis | Did dashboards/traces/runbooks pinpoint the bottleneck? |
| Mitigation | Were fast, safe mitigations available? |
| Communication | Did teams/users get clear, accurate updates? |
| Recovery | Were business SLIs and side effects verified? |
| Handoff | Were backlogs, customer support, or reconciliation overlooked? |
| Learning | Are improvements owned and verified? |

Record what **worked well** too—for example, canary traffic splits drained to 0 quickly; cross-service trace IDs sped up triage; support teams had clear escalation channels. Preserving and scaling effective practices is also improvement.

### 16.1. Alert Fatigue

If on-call received a hundred unrelated CPU pages before business-success alerts fired, the problem is not "pay closer attention." Cut alert noise, route on actionable symptoms, and link alerts to runbooks.

### 16.2. Information Flow

Useful incident updates state: current impact, scope, timestamps, active mitigations, next steps, and confidence level. Avoid promising recovery ETAs without solid grounds. Post-incident, log communication delays or gaps to improve without blaming individuals.

## 17. Categorizing Improvement Actions

Not every follow-up is "fix a bug." A balanced plan covers five layers:

### 17.1. Prevention

- Revise retry contracts and idempotency.
- Add API/event/schema compatibility tests.
- Enforce safer defaults and concurrency limits.
- Validate inputs/configs before rollout.
- Reduce coupling or introduce bulkheads.

### 17.2. Early Detection

- Add business-completion SLIs.
- Build multi-window burn-rate alerts.
- Attach version/deployment markers and trace context.
- Measure oldest queue age and dependency rate limits.
- Add controlled synthetic transactions.

### 17.3. Containment

- Canaries with guardrails and policy-driven auto-pause.
- Rate limiting, circuit breakers, backpressure.
- Retry budgets and load shedding.
- Resource/tenant or regional partitioning.
- Safe fallbacks per business contract.

### 17.4. Rapid Recovery

- Traffic-shift and rollback runbooks.
- Tested feature-flag kill switches.
- Controlled restore/reconciliation scripts.
- Queue replay and idempotent consumers.
- Regional failover or dependency recovery drills.

### 17.5. Learning

- Clear incident timeline templates.
- Dependency and ownership dashboards.
- Bounded resilience/chaos testing.
- On-call onboarding and failure-mode sharing.
- Recurring reviews of overdue actions and repeat incidents.

You do not need an item in every bucket for every incident. Pick actions matching real causes and risks rather than checking boxes for optics.

## 18. Selecting Actions by Risk and Leverage

A good action changes **the system or workflow** to cut likelihood, blast radius, or duration. Prioritize by:

- Failure-mode severity (users, data, financials).
- Recurrence probability and observed frequency.
- Detectability before broad impact.
- Number of services/tenants/regions exposed.
- Expected risk reduction.
- Implementation cost and ongoing operational cost.
- Complexity and risk of implementing the action itself.
- Cross-team or vendor dependencies.
- How long remaining risk can be tolerated.

Qualitative prioritization matrix:

| Tier | Example | Action |
|---|---|---|
| P0/Critical | Risk of lost money/data or security violation | Immediate mitigation, top priority |
| P1/High | Severe SLO failure likely to repeat | Assigned owner, near deadline, escalation |
| P2/Medium | Raises risk or slows recovery | Scheduled in appropriate planning cycle |
| P3/Low | Secondary optimization, minor impact | Backlogged with rationale and review cadence |

Organizations define P0–P3; this is only a pattern. Never sort follow-ups purely by "easiest first," leaving foundational weaknesses untouched.

## 19. Good Actions Are Specific and Verifiable

Weak action:

> Improve monitoring for Payment Service.

Stronger action:

> Add metrics for retry attempts per checkout, provider HTTP 429 ratio by version, and business completion SLI; configure burn-rate alerts at agreed thresholds; verify via simulated provider 429 tests; owner Payment team; complete prior to next rollout cycle.

Another example:

> Cap Payment retries at max 2 attempts within overall deadline, verified by integration tests under provider 429 and timeout injection; preserve idempotency keys across attempts without exceeding tested provider load.

Quality criteria for actions:

1. **One clear outcome:** exactly what must change.
2. **One specific DRI:** who drives it to completion.
3. **Deadline or gating milestone:** when it must finish.
4. **Priority and rationale:** which failure mode/risk it reduces.
5. **Acceptance criteria:** what measurement or test proves success.
6. **Evidence:** links to PRs, dashboards, test reports, runbooks, or drills.
7. **Dependencies:** teams or systems needing coordination.
8. **Fallback if delayed:** escalation, temporary mitigation, or risk-acceptance decision.

"PR merged" proves code merged—not that it deployed or that guardrails work in production.

## 20. Action Register: Minimum Fields to Track

Use issue trackers, ticketing systems, or tracking tables; the tool matters less than data structure and governance.

| Field | Purpose |
|---|---|
| Action ID | Identifier for referencing and avoiding duplicates |
| Incident ID | Source incident or related incidents |
| Title | Concise, clear, action-verb phrasing |
| Failure mode | Risk/consequence being reduced |
| Category | Prevent/Detect/Contain/Recover/Learn |
| Priority | Agreed importance tier |
| DRI | Single accountable individual |
| Supporting teams | Collaborators and dependencies |
| Due date | Target date or release gate |
| Status | Explicitly defined workflow state |
| Success criteria | Conditions proving effectiveness |
| Evidence links | PRs, tests, dashboards, runbooks, deploys |
| Risk remaining | Residual risk while incomplete |
| Verified by/date | Reviewer and verification timestamp |
| Notes | Decisions, blockers, scope changes |

Avoid giant umbrella actions like "Improve Checkout Reliability" bundling 15 unrelated tasks; split into independent deliverables linked under one objective.

Equally, avoid filing dozens of trivial tickets just to inflate closed-ticket counts. Follow-ups should represent meaningful operational changes.

## 21. Example Action Register After an Incident

Suppose incident `INC-2026-042` was a Checkout business-success drop caused by retry amplification during a canary. Illustrative entries:

| ID | Action | Category | DRI | Priority | Due | Acceptance Criteria | Status |
|---|---|---|---|---|---|---|---|
| ACT-101 | Bound Payment retries inside overall deadline | Prevention | Payment lead | P1 | 20/11 | 429/timeout tests stay within attempt budget | Planned |
| ACT-102 | Add business SLI for checkout completion | Detection | Observability lead | P1 | 18/11 | Dashboard and alert catch simulated outage | In progress |
| ACT-103 | Block canary promotion without enough samples | Containment | Platform lead | P1 | 25/11 | Rollout controller pauses in simulation | Planned |
| ACT-104 | One-step traffic rollback runbook | Recovery | SRE lead | P2 | 30/11 | Game day shifts traffic and measures TTM | Planned |
| ACT-105 | Reconcile transactions from incident window | Recovery | Finance/Order lead | P0 | 13/11 | Zero unresolved missing payments or duplicate orders | In progress |

Dates illustrate a scenario rather than live commitments. Actions touching financial or customer data require explicit sources of truth, access permissions, and organizational approvals.

Link every action to its incident, evidence, and dashboards. The DRI need not execute every subtask personally, yet owns status updates and verification evidence before closure.

## 22. Lifecycle of an Action

A transparent state workflow:

~~~text
PROPOSED
   |
   v
TRIAGED
   |
   +--> REJECTED / ACCEPTED_RISK (with rationale and approver)
   |
   v
PLANNED
   |
   v
IN_PROGRESS
   |
   +--> BLOCKED (with blocker, owner, next step)
   |
   v
IMPLEMENTED
   |
   v
VERIFICATION_PENDING
   |
   +--> FAILED_VERIFICATION --> IN_PROGRESS
   |
   v
VERIFIED
   |
   v
CLOSED
~~~

**IMPLEMENTED is not VERIFIED.** Merging a retry cap into `main` without deploying or testing under provider 429 conditions has not proven reduced risk.

**BLOCKED** requires a stated reason, deadline impact, and unblocking step. Never let tickets sit blocked indefinitely without updates.

**ACCEPTED_RISK** is not a euphemism for "ignored." State the risk, authorized approver, review expiration date, and temporary mitigations if any.

### 22.1. Scope Changes

If the initial fix turns out unsuitable, adjust the action while recording the decision, rationale, and impact on the failure mode. Never close an action by substituting unrelated work just to report progress.

## 23. Tracking Actions So Lessons Are Not Forgotten

Tracking needs a consistent review cadence:

- During review: lock in the action list, DRIs, priorities, and tentative due dates.
- Post-review: service owners confirm feasibility and dependencies.
- Weekly or per sprint: review P0/P1s, blockers, overdue items, and verifications.
- Before risky releases: verify which gating actions are mandatory preconditions.
- Monthly/quarterly: inspect recurrence rates, open action age, and accepted risks.
- Upon completion: confirm via evidence and mark `VERIFIED`/`CLOSED`.

Cadence scales with severity; avoid daily meetings just to read unchanged tickets aloud.

### 23.1. Action Tracking Dashboard

Useful dimensions:

| Metric | Question |
|---|---|
| Open P0/P1 actions | Are critical risks still unmitigated? |
| Overdue actions | Which actions slipped and why? |
| Age by priority | Is critical work stagnating? |
| Verified / implemented ratio | How much work is actually verified, not just merged? |
| Blocked by dependency | Which teams/systems bottleneck remediation? |
| Repeated failure modes | Are incidents recurring with the same pattern? |
| Risk accepted | Which risks are deliberately tolerated? |
| Time to verification | Lag from review to proven effectiveness? |

Never rely solely on closed-ticket counts: closing 100 tiny tickets does not cut risk like fixing one core architectural flaw.

### 23.2. Escalation

When a P1 goes overdue, establish clear escalation owners, temporary mitigations, and whether releases may continue. Not every overdue item automatically blocks production, yet if the failure mode risks data loss without mitigation, evaluate release risk explicitly.

## 24. Verifying Action Effectiveness

Actions should undergo verification independent of "the developer says it's done."

### 24.1. Repeatable Tests

Example for bounded retries:

~~~text
Given: Provider returns 429 for 60 seconds
When: 100 valid checkout requests hit Payment
Then:
  - No request exceeds policy max attempts
  - Overall deadline is respected
  - Zero duplicate payments from retries
  - Provider call volume stays within designed limits
  - Checkout returns meaningful error/fallback per contract
~~~

Verify in integration/load tests and a monitored canary. Never induce a production outage merely to prove a test.

### 24.2. Validating Dashboards/Alerts via Simulation

When adding a business-success alert, do not stop at checking the rule exists. Inject synthetic/test data to confirm the rule triggers on the right signals, routes to the right responders, and opens working runbook links. Check both false positives and missing-data behavior.

### 24.3. Game Days or Resilience Exercises

Simulate a slow provider, growing queue backlog, or unavailable service in a controlled environment. Measure detection time, response path, and recovery outcomes. Drills touching production require approval, bounded blast radius, stop conditions, and accountable owners—never run uncontrolled chaos experiments.

### 24.4. Long-Term Observation

Passing one test does not guarantee failures never return. Watch incident recurrence, provider 429/retry rates, burn rates, latency, and related signals after deployment. Schedule periodic reviews and revisit hypotheses if new data contradicts assumptions.

## 25. Confirming Business Recovery Post-Incident

In many systems, API recovery does not mean fallout is resolved. In checkout/payment flows, you may still have:

- Authorized payments missing an Order.
- Created orders whose events never reached fulfillment.
- Timeouts causing client retries and duplicates.
- Messages stranded in DLQs.
- Stale cache entries.
- Interrupted batch jobs needing resume or replay.
- Abandoned customers requiring support.

After mitigation, spin up a reconciliation workstream with separate completion criteria. Never claim all consequences are fixed simply because HTTP 5xx dropped. If policy keeps incidents open until remediation completes, distinguish clearly between **service restored** and **customer impact fully remediated**.

### 25.1. Idempotency and Reconciliation

When reprocessing transactions, use idempotency keys, authoritative data sources, and audit trails. Data-repair scripts require dry runs, authorization, change control, and rollback/compensation plans. Never run ad-hoc bulk production updates straight out of a postmortem without safety gates.

## 26. Reusable Postmortem Markdown Template

~~~markdown
# Incident Review: [INC-ID] [Short Title]

## Overview
- Severity:
- Incident commander:
- Services / regions:
- Impact started:
- Detected:
- Service restored:
- Business remediation completed:
- Related SLIs/SLOs:
- Conclusion status (confirmed / likely / unresolved):

## Summary
3–5 sentences: what happened, how users were impacted,
how impact was mitigated, and post-recovery state.

## Impact
- Failed or slow requests:
- Impacted users/tenants (if measurable):
- Business outcomes:
- Error budget consumed:
- Data integrity / compliance impact:
- Measurement limits and error bounds:

## Timeline (single consistent timezone)
| Time | Event | Evidence |
|---|---|---|
| ... | ... | ... |

## Investigation Findings
### Confirmed facts
### Direct mechanism and contributing factors
### Unknowns / missing evidence
### Why existing defenses failed to contain impact

## Response and Recovery
- Detection:
- Triage:
- Mitigation:
- Recovery:
- What went well:
- What needs improvement:

## Follow-up Actions
| ID | Action | Failure mode | DRI | Priority | Due | Verify |
|---|---|---|---|---|---|---|

## References
- Dashboards:
- Logs / trace IDs:
- Deployment / change records:
- Runbooks:
- Related incidents:

## Residual Risk Decisions
- Risk:
- Interim mitigation:
- Approver:
- Review date:
~~~

Adapt the template to incident severity and organizational data policies; minor incidents do not need every field. What matters is keeping facts, impact, factors, actions, and evidence crisp.

## 27. Worked Example: Retry Amplification in Microservices

Consider the topology:

~~~text
Client
   |
   v
API Gateway
   |
   v
Checkout Service ----> Payment Service ----> Payment Provider
       |                      |
       +--- retries           +--- retries
~~~

### 27.1. What Happened

Checkout v2.4.1 entered canary with a new timeout config. When the provider began returning partial HTTP 429s, Payment retried internally; Checkout also retried the entire Payment call. Attempts multiplied across layers, exhausting quota further and spiking latency/timeouts.

The canary promoted from 5% to 50% before business-completion SLIs had enough samples. Technical HTTP-5xx alerts fired after checkout completion rates had already fallen. The team drained canary traffic to 0; service recovered, leaving several transactions needing reconciliation.

### 27.2. Contributing Factors

- No end-to-end retry budget.
- Inconsistent retry behavior on HTTP 429.
- No per-business-operation attempt metrics.
- No business-success guardrail on canary promotion.
- Pipeline promoted stages on elapsed time without enough validation.
- Rollback runbook omitted verifying provider quota/backlogs.
- Reconciliation for in-flight transactions was manual.

### 27.3. Priority Actions

1. Cap retries and enforce deadlines with idempotency.
2. Add retry-attempt and business-completion metrics.
3. Block canary stage promotion until guardrails and sample counts pass.
4. Standardize rollback and recovery-verification runbooks.
5. Reconcile backlogged transactions with completion evidence.
6. Build resilience tests injecting provider 429s and network delays.

### 27.4. What Must Be Verified?

Do not stop at testing "Payment returns 200." Measure provider calls per checkout, duplicate ratios, timeouts, latency, business success, and behavior under sustained provider 429s. Confirm requests fail fast with clean semantics without generating unbounded traffic.

## 28. Tracking Recurring Incidents

When similar incidents repeat across different services, the cause often sits in a shared platform library or policy.

Example:

~~~text
INC-041: Checkout retry storm -> Payment provider
INC-057: Notification retry storm -> Email provider
INC-066: Inventory retry storm -> Warehouse API
~~~

Though services differ, the failure mode is identical: unbudgeted layered retries ignoring rate limits. High-leverage actions target a **standardized retry client library**, default policies, deadline propagation, shared test suites, and per-service dashboards—not patching services one by one.

Tag recurring failure modes (`retry-storm`, `db-pool-exhaustion`, `cache-stampede`, `schema-incompatibility`, `queue-poison`, `missing-alert`, `rollback-delay`) to spot systemic patterns. Avoid categories so broad they drive no action.

### 28.1. Incident Recurrence Rate

Track recurrences per failure mode over a window. Note that refined incident classification or higher alert sensitivity can increase logged incident counts even while reliability improves. Pair recurrence rates with user impact, SLO budgets, and time-to-recovery.

### 28.2. Cross-Team Learning

A lesson about Payment timeouts and retries applies to Checkout, Inventory, Search, and batch workers. Reviews should extract reusable failure-mode summaries, platform-level actions, and owners responsible for propagating the knowledge.

## 29. Managing Communications and Publishing Postmortems

Not every postmortem detail should be public. Tailor sharing to contracts, security, privacy, and legal constraints:

- **Internal engineering:** detailed technical data for investigation, scrubbed of secrets/PII.
- **Leadership and product:** user impact, risks, SLOs, decisions, and remediation progress.
- **Customers:** impact scope, duration, mitigations, and publishable preventive commitments.
- **Partners/vendors:** coordination details without over-exposing internal data.

Keep communications accurate and state uncertainty openly. While causes remain unverified, state that investigation is ongoing rather than presenting a guess as confirmed fact just to ship an early report.

Postmortems are learning artifacts yet still require access controls, retention limits, redaction, and safe log/trace references. Never copy raw auth headers or personal transaction payloads into documents.

## 30. Automating Action Tracking

Basic integration across incident management, issue trackers, and observability supports:

~~~text
Incident marked Restored
        |
        v
Generate review draft + timeline/dashboard links
        |
        v
Facilitator finalizes factors and actions
        |
        v
Each action spawns ticket with DRI, due date, and verify criteria
        |
        v
Summary dashboard by priority/status/age
        |
        v
Overdue reminders and appropriate escalation
        |
        v
On implementation -> require verification evidence
        |
        v
Close action and update incident record
~~~

Do not auto-generate dozens of tickets from every bullet point without triage; that bloats backlogs and scatters focus.

### 30.1. Sample Data Schema

~~~json
{
  "action_id": "ACT-101",
  "incident_id": "INC-2026-042",
  "title": "Bound Payment retries within one end-to-end deadline",
  "failure_mode": "retry-amplification",
  "category": "prevention",
  "priority": "P1",
  "owner": "payment-team-dri",
  "due_date": "2026-11-20",
  "status": "verification_pending",
  "success_criteria": [
    "No more than configured attempts per checkout",
    "429 simulation does not amplify provider requests",
    "Idempotency retained across retries"
  ],
  "evidence": [
    "integration-test-report",
    "canary-metric-dashboard"
  ]
}
~~~

IDs, dates, and owners are model examples, not real data. Trackers should enforce required fields and update permissions. Moving to `VERIFIED` must require reviewable evidence rather than merely typing "done."

### 30.2. Meaningful Event-Driven Notifications

Rather than nagging continuously, notify when:

- A P0/P1 action reaches or passes its due date.
- A blocker lingers without next steps.
- Verification fails and the action returns to `IN_PROGRESS`.
- A new incident shares the failure mode of an unfinished action.
- A release depending on the action is about to deploy.

Assign explicit owners and recipients; avoid shifting alert fatigue from paging systems into ticket trackers.

## 31. Measuring Program Effectiveness

Do not optimize "postmortems written" or "actions closed" in isolation. Better indicators:

| Metric | What to Understand |
|---|---|
| User-impacting incidents | Are incidents genuinely harming users declining? |
| Error budget consumed | SLO impact across evaluation cycles |
| Time to detect/mitigate | Are detection and containment getting faster? |
| Repeat incidents | Do addressed failure modes keep coming back? |
| Open high-risk actions | Are severe risks sitting unmitigated? |
| Verification completion | Is work verified rather than merely merged? |
| Action age/overdue | Are lessons stalling in backlogs? |
| Rollback/recovery time | Is recoverability improving? |
| Alert precision | Are alerts more actionable and less noisy? |
| Correctness/consistency | Are business data and behavior improving? |

Account for shifts in incident classification, observability coverage, traffic, and product scope over time. More minor incidents caught can reflect better detection rather than worse reliability.

A strong program balances **early detection, containment, and root remediation**, rather than trying to shrink incident ticket counts artificially.

## 32. Case Exercise

Suppose over 30 days, Checkout has a 99.9% SLO across 20 million eligible requests. An incident causes 9,000 requests to miss target and leaves 250 transactions needing reconciliation. Timeline:

~~~text
14:02  New retry config applied
14:07  Provider 429s climb
14:11  Checkout completion drops
14:17  HTTP 5xx alert fires
14:22  On-call acknowledges incident
14:30  Flag rollback begins
14:35  HTTP metrics recover
14:42  Business completion recovers
16:00  250 transactions triaged for reconciliation
~~~

**Question 1 — Error budget:** What fraction of the request-based error budget did the incident consume?

Answer: budget = 0.1% × 20,000,000 = 20,000 bad requests. The incident used 9,000, equal to **45%** of the period's budget assuming all 9,000 belonged to the SLI.

**Question 2 — Detection:** Taking business-impact start as 14:11 and alert firing at 14:17, what is time to detect?

Answer: **6 minutes** under that definition. If the team anchors on Provider 429 rise at 14:07, the duration differs; always state measurement bounds.

**Question 3 — Recovery:** Why not end the impact assessment at 14:35?

Answer: HTTP metrics recovered at 14:35, yet business completion only recovered at 14:42 and 250 transactions still needed reconciliation. User impact and remediation often outlast API recovery.

**Question 4 — Factors:** Can you conclude "root cause = retry config" from the timeline alone?

Answer: No. You need retry mechanics, attempts per request, provider quotas, concurrent feature/config changes, and disconfirming checks. A timeline only proves temporal correlation.

**Question 5 — Action:** Write a detection follow-up.

Suggestion: add a business-completion SLI and burn-rate alert; test with simulated completion drops; assign Observability owner, deadline, dashboard, and alert-routing evidence.

**Question 6 — Action:** Write a prevention follow-up.

Suggestion: unify end-to-end retry budgets and idempotency across Checkout/Payment; test multi-layer 429/timeout scenarios; verify provider call counts do not amplify.

**Question 7 — Verification:** Why is merging a PR capping retries insufficient to close the ticket?

Answer: code may not be deployed to the right environment, run with live configs, or pass failure-mode tests. Require integration/canary test evidence and post-deploy metrics.

**Question 8 — Prioritization:** Should you reconcile pending transactions or polish the postmortem template first?

Answer: work touching customer funds/data takes safety priority over secondary documentation improvements.

## 33. Facilitator Review Checklist

### Before the Review

- [ ] Incident has ID, severity, owner, and recovery status.
- [ ] User/business impact and affected SLOs quantified.
- [ ] Timeline built with one timezone and evidence sources.
- [ ] Related dashboards, traces, logs, and deploy/flag/config events gathered.
- [ ] Facts and hypotheses clearly separated.
- [ ] Data collected on detection, mitigation, recovery, and side effects.
- [ ] Right service owners, responders, and support/partners invited as needed.
- [ ] Secrets/PII scrubbed from shared documents.
- [ ] Facilitator reinforces learning goal, never personal blame.

### During the Review

- [ ] Describe the incident from the user perspective.
- [ ] Verify key timestamps, explicitly flagging uncertainties.
- [ ] Analyze triggers, contributing factors, and defense layers.
- [ ] Capture both what worked well and response improvement areas.
- [ ] Link causes to risk-reducing actions.
- [ ] Prioritize by severity, recurrence, blast radius, and cost.
- [ ] Every action gets a DRI, deadline, success criteria, and evidence.
- [ ] Deferrals recorded explicitly with owner/approver.
- [ ] Separate service restored from customer/data remediation.

### After the Review

- [ ] Postmortem stored and shared under proper permissions.
- [ ] Actions created in tracker and linked to incident.
- [ ] DRIs confirm ownership and plans.
- [ ] Cadence checks overdue items, blockers, and verification.
- [ ] P0/P1s escalate if delayed or risk shifts.
- [ ] Actions implemented and verified with appropriate tests/metrics.
- [ ] Runbooks, alerts, dashboards, and ownership docs updated.
- [ ] Business side effects resolved or tracked separately.
- [ ] Recurring incidents linked to shared failure modes and platform actions.
- [ ] Residual risks and next review dates recorded.

## 34. Common Mistakes

1. **Looking only for someone to blame:** stifles honesty and hides systemic flaws.
2. **Recording a single simplistic "root cause":** ignores factors driving blast radius and recovery lag.
3. **Missing timelines:** debates rely on memory and hindsight.
4. **Conflating facts and hypotheses:** asserting causes without proof.
5. **Counting failed requests as failed users:** distorts impact sizing.
6. **Measuring only HTTP 5xx:** misses broken business completion, data corruption, or queue lag.
7. **Ignoring SLOs/error budgets:** makes cross-incident risk prioritization hard.
8. **Closing incidents on API recovery before reconciling data:** drops business fallout.
9. **Vague actions like "improve monitoring":** impossible to verify.
10. **Actions lacking DRIs or deadlines:** nobody owns completion.
11. **Closing on PR merge alone:** code not yet proven live or tested on failure modes.
12. **Spawning too many tiny tickets:** backlogs lose focus.
13. **Ignoring repeat incidents:** patching individual services for shared platform flaws.
14. **Opaque risk acceptance:** using "won't fix" to dodge accountability.
15. **Not measuring effectiveness:** blind to whether the program cuts risk.
16. **Omitting rollback/mitigation guides:** next outage recovers slowly again.
17. **Loose access controls on postmortems:** leaking secrets or customer data.
18. **Treating postmortems as paperwork:** failing to turn lessons into system changes.

## 35. Key Takeaways

Incident reviews are tools for learning how systems behave under stress, never trials to punish individuals. Strong reviews begin with **user impact**, build an **evidenced timeline**, identify **mechanisms and contributing factors**, and evaluate why detection, containment, and recovery fell short.

SLOs and error budgets turn technical impact into comparable risk—provided consistent SLI definitions and windows are used. Metrics quantify scale, traces map paths, logs detail events, and change timelines expose concurrent modifications.

Lessons yield lasting value only when converted into **concrete actions with a single DRI, priority, deadline, success criteria, and verification evidence**. Implemented does not mean verified; service restored does not mean business fallout is completely resolved.

**Core principle: ask not only "Why did this incident happen?", but also "How will the system detect sooner, contain blast radius better, and recover more safely next time?"—then track until evidence proves that capability actually improved.**
