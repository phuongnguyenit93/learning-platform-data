# Handling Urgent Work with Explicit Service Policies

## 1. Why Does Kanban Need a Dedicated Policy for Urgent Work?

A software development team might be finishing search enhancements, fixing UI bugs, and improving tests when word arrives: the payment system just charged two transactions for the same order. This incident directly affects customer money and product trust; the team needs a rapid response.

Yet if every stakeholder can slap **"urgent"** onto their request, a Kanban board quickly turns into a long line of items all marked "do immediately." Then:

- Active work gets interrupted constantly, driving up context-switching costs.
- Many items sit half-finished and take longer to complete.
- Requests get prioritized not by real impact, but by whoever speaks loudest.
- Genuinely severe bugs wait behind things that are merely "urgent" in someone's opinion.
- Users and stakeholders cannot predict when regular work will finish.

**Kanban** manages workflow by visualizing items moving through the system, controlling work in progress (**WIP**), establishing explicit policies, and improving from observation. For urgent work, what matters is not a flashy red column, but agreeing **when exceptions are allowed, who decides, which work is impacted, and how the system returns to normal pace**.

In this lesson, **"service policies"** are publicly shared, agreed rules governing how different kinds of work enter, get classified, selected, processed, transitioned, and finished. A common approach uses **classes of service** to distinguish different handling needs—such as urgent items, fixed-date work, or standard work.

This topic belongs to the **AGILE_DEVELOPMENT** module: understanding and practicing Agile for early feedback, incremental delivery, and continuous improvement while combining user stories, backlogs, Scrum, Kanban, XP, and flow metrics. Good emergency handling is an important adaptive capability, yet **it must never trade away safety or erase transparency across the rest of the workflow**.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish **severity**, **urgency**, **cost of delay**, and **deadlines**.
2. Explain how classes of service work in Kanban and why **Expedite** must remain a tightly ruled exception.
3. Design policies covering intake, classification, WIP limits, decision authority, communication, and exiting urgent mode.
4. Run a rapid-response lane while respecting quality, safety, and active work in progress.
5. Observe how interruptions affect **cycle time, throughput, work item age, blocked time**, and service forecasts.
6. Apply policies to payment incidents, regulatory deadlines, and standard backlog work.

## 2. Understanding "Urgent": Not Every "ASAP" Request Is the Same

**Urgency** measures how soon action is needed because waiting creates consequences or loses opportunity. **Severity / impact** describes the scale of harm or effect on users, product, or organization. The two relate without being identical.

| Concept | Question to Ask | Example |
|---|---|---|
| **Impact / severity** | How many people are affected, and how severe is the harm or risk? | Customers may be double-charged during checkout. |
| **Urgency** | What worsens if the team waits? Within what window must we react? | Every new checkout could cause more financial errors, needing fast containment. |
| **Cost of delay** | How does lost value or risk grow over time? | Delaying fixes increases bad transactions and reconciliation effort. |
| **Deadline** | Is there a concrete target date or cutoff? | A new authentication policy takes effect on a published date. |
| **Uncertainty** | What remains unclear and needs immediate verification? | Unclear yet whether the bug hits one payment gateway or all methods. |

A high-impact defect with unknown root cause may still require **immediate mitigation**, while root-cause investigation continues afterward. Conversely, adding an icon for "tomorrow morning's internal demo" has a near deadline yet does not automatically jump ahead of an ongoing security incident.

### 2.1. Urgent Does Not Mean Most Important Long Term

Upgrading a backup system can be crucial long term yet have no active outage and fit normal planning. An active data leak is both **severe** and **urgent**. A commercial opportunity ending in a few days may carry a **fixed date**, yet still requires assessing real impact and certainty rather than automatically overriding everything else.

Making this distinction helps the team choose **the right service policy**, rather than splitting all work into just "priority" and "non-priority."

### 2.2. Distinguishing "Needs Immediate Response" from "Needs Complete Fix Now"

In production incidents, at least three moments matter:

1. **Detection and triage:** has someone acknowledged, assessed the situation, and begun responding?
2. **Impact mitigation:** can we disable the faulty flow, switch to a safe fallback, or halt further harm?
3. **Full resolution:** fix root cause, run regression checks, recover data, and add preventive safeguards.

A team can respond very fast yet still need time for a thorough fix. Never replace an incident-response policy with **one single target duration**, especially when money, safety, or personal data are at stake.

## 3. Classes of Service in Kanban

A common Kanban practice differentiates work by **cost of delay** and service expectations. The classes below are **common illustrative patterns**, not a mandatory list or universal priority hierarchy for every team.

| Class of Service | When Appropriate | Typical Handling | What to Watch Out For |
|---|---|---|---|
| **Expedite** | Waiting risks major harm or unacceptable loss. | Immediate handling per policy, coordinated owner, typically capped at very few concurrent items. | Frequent use slows everything else down and destroys predictability. |
| **Fixed Date** | Real external deadline where delay cost spikes sharply afterward. | Plan and start early enough based on risk and execution duration. | Waiting until the last minute and then labeling it Expedite. |
| **Standard** | Value and cost of delay do not demand immediate interruption. | Handled by priority order and standard team pull policies. | Easily starved if expedite interruptions keep recurring. |
| **Intangible** | Long-term reliability, tech debt, or future risk without immediate symptoms. | Allocate dedicated capacity periodically; track long-term impact. | Indefinitely postponed until it explodes into a real outage. |

**Key point:** a class of service is an **agreement about how work is served**, not merely a colored label or column name.

### 3.1. Expedite Does Not Mean "Anything from Management"

Requests from senior stakeholders must still be evaluated against **impact, urgency, evidence, and agreed policy**, unless organizational emergency authority or mandatory obligations apply.

Cases worth considering for Expedite:

- Defect actively double-charging payment transactions.
- Data leak or actively exploited vulnerability needing harm containment.
- Widespread outage of a critical service.
- Incident severely impacting safety, access control, or operational compliance.

Cases usually **not automatically** Expedite:

- "Build a new button by this afternoon for a demo."
- "Leadership wants to see a fresh report right away."
- "This story sat in the backlog a long time, so finish it immediately."

The latter items may still matter, yet belong under general prioritization or **Fixed Date** when a genuine deadline exists.

### 3.2. Fixed Date Means Starting Early, Not Waiting for a Fire

If a regulatory change takes effect on a set date, **clarify early**, assessing dependencies, capacity, uncertainty, and verification time.

Pushing fixed-date work right up to its deadline and reclassifying it as Expedite usually signals **poor planning**. A Fixed Date policy stops deadlines from becoming excuses to constantly cut in line.

### 3.3. Intangible Does Not Mean "Optional Forever"

Adding regression tests, improving observability, updating aging libraries, or reducing single-person bottlenecks may not yield immediate revenue. Yet postponing them indefinitely compounds risk and change costs.

Schedule periodic review and capacity for such work when appropriate. If evidence emerges of an active exploit or severe bug, an item can be **reclassified** based on current reality instead of keeping its old tag.

## 4. What Must an Explicit Service Policy Contain?

In Kanban, **explicit policies** help everyone using the system understand **when items enter, get selected, change states, receive priority, and finish**.

At minimum, an urgent-work policy should answer:

| Element | Key Question | Illustrative Example |
|---|---|---|
| **Trigger criteria** | Which situations qualify for Expedite? | Active or imminent incident causing financial loss, data loss, or critical outage. |
| **Minimum evidence** | What must be known before classifying? | Symptoms, affected users, detection source, confidence level, trend over time. |
| **Decision authority** | Who confirms class of service and coordinates? | On-call incident lead or service owner per policy; Product Owner joins when product priorities shift. |
| **Interruption rules** | What pauses or defers, and how do WIP exceptions work? | Focus on one primary Expedite incident, pick responders, flag paused work. |
| **Concurrency cap** | How many Expedite items can run at once? | Target one active Expedite stream; multiple severe incidents trigger dedicated multi-incident coordination. |
| **Service expectations** | What response and update cadence applies? | Regular incident update cadence, comms channel, and next check-in time. |
| **Exit criteria** | When does urgent mode end? | Ongoing harm stopped/contained to acceptable levels, verified evidence, clear handoff of follow-up work. |
| **Post-review** | How do we improve the policy? | Inspect root cause, total interruption duration, standard-work impact, and preventive actions. |

Policies can stay concise provided they are **easy to find, applied consistently, and updated from evidence**—not buried in an unread document.

### 4.1. Example Team Service Policy Document

~~~text
CLASS OF SERVICE POLICY - ILLUSTRATIVE DRAFT

1. Intake:
   - Every request states problem, impact, urgency, and contact.
   - For incidents causing major live harm, use the incident channel immediately;
     do not wait for regular backlog replenishment meetings.

2. Classification:
   - Expedite: active major impact or imminent severe risk.
   - Fixed Date: real mandatory milestone, plannable ahead of time.
   - Standard: handled via normal ordering and pull policies.
   - Intangible: long-term benefit or risk prevention, reviewed periodically.

3. Authority:
   - Designated coordinator confirms Expedite and announces rationale.
   - Product Owner / priority owner updates backlog impacts.
   - Organizational safety/security response rules take effect immediately when needed.

4. Coordination:
   - Target max one primary Expedite item in progress.
   - Needed responders swarm; paused items must be explicitly marked.
   - If multiple severe incidents hit simultaneously, trigger concurrent-incident
     coordination instead of silently ignoring one or hiding WIP.

5. Communication:
   - Assigned owner posts status updates and next update time.
   - Share known facts, unknowns, impact, and containment actions.

6. Exiting Urgent Mode:
   - Confirm ongoing impact is controlled against agreed criteria.
   - Remaining follow-up work is classified, ordered, and tracked clearly.
   - Review root cause, wait times, and impact on other items.
~~~

Limits and roles in this draft are **examples for teams to tailor**, not universal Kanban rules. During severe safety or security incidents, mandatory organizational response procedures always apply.

## 5. Designing an Expedite Flow on the Kanban Board

A useful Kanban board shows **the real workflow** from acceptance into the system through meeting completion criteria.

For example, suppose a team uses these states:

~~~text
Backlog -> Selected -> In Progress -> Verifying -> Completed
                       (WIP 3)        (WIP 2)
~~~

These WIP numbers are **illustrative only**. Teams can add tags, cards, or an **Expedite swimlane** spanning all states when useful. Never create a vague "Urgent" column where items sit without showing which stage they are in.

### 5.1. What Does an Expedite Swimlane Do?

A swimlane differentiates an item's service class while preserving execution steps and completion standards.

| Class / State | Selected | In Progress | Verifying | Completed |
|---|---|---|---|---|
| **Expedite** | Only qualified and coordinated items. | Incident actively mitigated or fixed. | Check fix effectiveness, regressions, and related risks. | Confirm exit from urgent mode; next tasks clear. |
| **Fixed Date** | Pulled early enough per deadline and uncertainty. | Executed per known milestones and dependencies. | Tested with appropriate buffer time. | Meets quality before the effective deadline. |
| **Standard / Intangible** | Pulled under normal policies. | WIP limited, focus on finishing. | Continuous checking, avoid end-of-cycle crunch. | Finished under agreed Done definition. |

**A swimlane creates zero extra execution capacity.** If only three team members can debug payment flows, dragging ten cards into Expedite will not finish all ten faster.

### 5.2. Decision Flow Illustration

~~~mermaid
flowchart TD
    A["New request or incident"] --> B["Confirm impact, urgency, evidence"]
    B --> C{"Causing major risk needing immediate action?"}
    C -->|Yes| D["Trigger incident response & evaluate Expedite"]
    C -->|No| E{"Genuine fixed deadline?"}
    E -->|Yes| F["Fixed Date: plan early enough"]
    E -->|No| G["Standard or Intangible per policy"]
    D --> H["Coordinate, cap WIP, flag interrupted work"]
    H --> I["Mitigate impact, fix, and verify"]
    I --> J{"Immediate risk under control?"}
    J -->|Not yet| H
    J -->|Yes| K["Hand off follow-up work, post-review, restore flow"]
    F --> L["Pull and verify through workflow"]
    G --> L
~~~

The diagram aids discussion; **it does not replace an incident-response playbook**. Actions stopping active harm may have to begin before full classification details are gathered.

## 6. Intake and Triage: Evidence-Based Urgency Decisions

**Triage** is rapid situational assessment to pick the right response level. For urgent work, aim for **an initial good-enough, adjustable decision** instead of waiting for a lengthy report.

### 6.1. Minimum Intake Information

| Question | Rationale |
|---|---|
| What is happening? | Separate real incidents from feature ideas or impressions. |
| Who and how many are affected? | Gauge impact and blast radius. |
| What happens if we wait? | Check whether immediate action is required. |
| Is harm still occurring? | Decide whether to halt faulty flows, roll back, or degrade scope. |
| What evidence exists, and what is uncertain? | Avoid treating assumptions as proven facts. |
| Who holds authority to mitigate, notify, or toggle features? | Avoid delays or unauthorized actions. |
| Who sends updates, and when is the next check-in? | Keep communication consistent so work isn't forgotten. |

When incidents involve money, personal data, or safety, follow specialized response procedures and obligations. **Kanban policies manage workflow; they never replace security, legal, or incident responsibilities.**

### 6.2. Separating Real Urgency from "Noise"

Examples:

| New Request | Signal | Likely Appropriate Initial Class |
|---|---|---|
| Multiple customers double-charged on the same order. | Active faulty transactions, mounting financial harm. | Expedite or directly invoke severe incident response. |
| Form changes for a regulation effective in six weeks. | Real deadline with time to plan. | Fixed Date. |
| Executive wants button color changed before tomorrow's meeting. | Near date from internal plan, unclear impact. | Assess within Standard/Fixed Date per value and agreement; not automatically Expedite. |
| Old library reaches end-of-support with no known exploit yet. | Long-term risk needing assessment. | Intangible or Standard; raise priority if evidence shifts. |
| Publicly exploited vulnerability in a live service. | Immediate high-severity risk. | Trigger security response; Expedite needed workflow actions. |
| Feature misses business KPIs yet runs safely. | Needs value iteration, not necessarily an immediate outage fix. | High-priority Product Backlog item if warranted, not necessarily Expedite. |

**Classification is a revisable decision.** When new evidence shows higher or lower impact than first thought, authorized owners adjust the class and explain why.

## 7. Who Decides Interruptions and What Must Be Disclosed?

Policies work only when **decision authority and communication duties** are clear. If anyone can tag "Expedite," the class loses meaning. If only one person has authority with no backup when absent, policies themselves delay incidents.

Illustrative mechanism:

1. **Discoverer** reports symptoms, impact, evidence, and contact; high-risk events use the incident channel immediately.
2. **Authorized coordinator** evaluates and confirms or adjusts service class, with designated backups ready.
3. **Responders** clarify immediate actions, divide responsibilities, and verify outcomes.
4. **Product priority owner** such as the Product Owner (in Scrum) clarifies impact on Product Backlog, Sprint Goal, or business commitments.
5. **Communicator** updates stakeholders on an agreed cadence so active responders aren't constantly interrupted by individual status pings.

Organizations use different titles—incident commander, service owner, on-call engineer. **Kanban mandates none of those titles**; what matters is showing clearly who owns each decision and how urgent communication works.

### 7.1. Making Interruption Costs Visible

When triggering Expedite, record clearly:

- Which regular items pause or lose capacity?
- Who is shifting onto the incident?
- Are any Fixed Date items threatened?
- Who needs notice of shifted forecasts, scope, or commitments?
- When will urgency be reassessed and paused work resumed?

You don't need exact dollar costing immediately, yet **interruption cost must stay visible**. Otherwise the organization treats Expedite as "free work" and keeps shoving unplanned work into the system.

## 8. WIP and Urgent Work: Immediate Priority Without Infinite Concurrency

A core Kanban principle is **managing work in progress**. For Expedite, many teams target **at most one primary urgent item in progress** to focus effort and limit context switching. This is a **capacity-based design policy**, not a mandatory limit for every Kanban system.

### 8.1. Expedite May Be an Exception to Normal Pull Rules

In Standard flow, teams normally pull new items when WIP slots open. Expedite can permit **an explicit, documented override**—pausing certain active items and focusing needed hands.

Still, **a conditional exception differs from ignoring WIP altogether**. Specify:

1. When is exceeding a WIP limit or swapping priority permitted?
2. Who confirms the exception?
3. Which work pauses and how is it marked?
4. When must status be re-checked?
5. When does Expedite end and normal pull resume?

### 8.2. What If Two Severe Incidents Hit Simultaneously?

A "max one Expedite" policy **never means ignoring a second critical outage**. When two severe incidents strike at once, respond based on actual impact and capacity:

- Assess which incident causes greater or faster-spreading harm.
- Trigger multi-incident coordination or pull in authorized extra hands.
- Where feasible, split response teams by service/expertise instead of forcing one person to thrash between both.
- Communicate capacity constraints and residual risk openly.
- Log the WIP exception and rationale for post-incident review.

**WIP limits make trade-offs transparent**; they are never an excuse to delay mandatory incident response.

### 8.3. Don't Turn Expedite into a Half-Done Storage Lane

A bug might be mitigated within hours while full root-cause investigation, remediation, and hardening span days. Once immediate harm is contained:

1. Confirm exit conditions for urgent mode.
2. Separate follow-up items: permanent fix, affected-data cleanup, monitoring improvements, documentation, and prevention.
3. Prioritize follow-ups using classes matching **remaining risk**, instead of leaving everything in Expedite forever.
4. Resume paused work with updated status and forecasts.

While high active risk persists, downgrading Expedite merely to "clear the lane" is inappropriate.

## 9. Service Level Expectation and Service Timeframes

Kanban can use a **Service Level Expectation (SLE)** to express **how long items are expected to take through the system**, typically grounded in historical cycle time and a percentile/confidence level.

Hypothetical example:

> Over the past 12 weeks, roughly 85% of Standard items finished in 8 days or less, measured from start of work to meeting the team's Done criteria.

This aligns stakeholder expectations and flags items risking unusually long runs. It **is not a guarantee** that any specific item finishes in 8 days; statistics depend on sample data, item types, and how start/finish boundaries are defined.

### 9.1. Never Use a Standard SLE to Promise Expedite Timing

Expedite items use preemption and differ sharply in work nature, uncertainty, and risk. Mixing them into one dataset and quoting one combined percentile misleads stakeholders.

Consider **analyzing by class of service** once enough observations exist, and distinguish:

- **Response time:** from detection/report to first acknowledgment or initial response.
- **Mitigation time:** from detection to controlling ongoing impact against clear criteria.
- **Cycle time:** from starting active workflow work to completion per flow definition.
- **Resolution time:** until root cause or faulty behavior is resolved to required depth.

An incident might be mitigated quickly yet require longer reconciliation and durable fixes. Policies should state **which milestone is measured and why**.

### 9.2. SLE Does Not Replace SLOs, SLAs, or Incident Obligations

A **Service Level Objective (SLO)** is a service target such as availability; a **Service Level Agreement (SLA)** may be a customer commitment with explicit terms. Kanban's **SLE** is a workflow-duration expectation aiding forecasting and coordination.

They relate yet **are not synonyms**. Where products carry SLAs, compliance rules, or immediate incident scenarios, meet those mandatory mechanisms—never cite a statistical backlog SLE as reason to stall.

## 10. Case Study: Double-Charging Payment Bug

**All scenarios, timestamps, and policies below are hypothetical examples for learning**, not operational instructions or payment procedures for real organizations.

### 10.1. Context

An e-commerce product and operations team uses Kanban for:

- Standard features: improving search and order-tracking pages.
- Fixed Date work: adding a new verification step for upcoming regulations.
- Intangible work: improving payment alert quality and cleaning legacy transaction code.

Tuesday morning, support logs multiple reports of customers charged twice when clicking "Pay" after a brief app connection drop.

Initially it is unclear whether the bug lies in the UI, backend, payment gateway, or duplicate webhook handling. What is clear is **active potential financial harm continuing to occur**.

### 10.2. Triage and Activation Decision

| Question | Hypothetical Info | Action |
|---|---|---|
| Is a live incident occurring? | Multiple transactions show duplicate charges, confirmed via initial check. | Trigger incident channel immediately. |
| Is impact ongoing? | New checkouts may hit the same bug. | Prioritize stopping further faulty charges safely. |
| Does it qualify for Expedite? | Direct financial harm risk; cannot wait in standard queue. | Authorized owner confirms Expedite and logs rationale. |
| Who coordinates? | Designated incident rep, payment engineer, and business owner. | Single coordination point for status and decisions. |
| Which work is affected? | Search feature paused; part of team capacity shifts to incident. | Mark interrupted work and revisit forecasts. |
| Special obligations? | May require security, reconciliation, and customer notice procedures. | Follow applicable policies and authority. |

**Key point:** responders start safety protections per incident procedures immediately, without waiting for a formal Kanban sync before investigating or halting harm.

### 10.3. Illustrative Response Flow

**Step 1 — Contain ongoing harm.** Verify scope and consider temporarily pausing the risky payment flow, switching to a safe fallback, or rolling back under authorized procedures. Weigh impacts on valid transactions and data instead of blindly shutting down everything.

**Step 2 — Establish shared facts.** Log timestamp, blast radius, deployed version, non-sensitive log/trace markers, confirmed case counts, and open uncertainties. Coordinator updates stakeholders on an agreed cadence.

**Step 3 — Find and fix root cause.** Suppose the team finds retries after timeouts emit two charge commands due to missing safe idempotent handling. Concrete technical fixes depend on evidence—possibly involving idempotency keys, transaction state machines, gateway reconciliation, and webhook handling.

**Step 4 — Verify before reopening.** Test normal payment, timeout, retry, duplicate/out-of-order callbacks, ambiguous transaction states, and access controls. Verify customer status display and procedures for already-affected transactions.

**Step 5 — Recover and post-review.** Once harm is controlled per agreed criteria, put non-urgent follow-ups into the backlog ordered by residual risk, resume paused work, update Fixed Date forecasts, and improve policies or monitoring.

### 10.4. The Kanban Board During the Incident

| Item | Class of Service | Before Incident | During Response | After Harm Contained |
|---|---|---|---|---|
| Fix duplicate payment charges | Expedite | Not on board. | Top priority for responders and checks; continuous updates. | Finishes upon meeting response/DoD criteria; follow-ups logged separately. |
| Search page improvements | Standard | In progress. | Explicitly marked paused, not falsely closed. | Reassess priority and expected completion. |
| Regulatory verification step | Fixed Date | Prepared ahead of deadline. | Watch deadline impact; protect minimum capacity if possible. | Replan or flag risk before missing deadline. |
| Payment monitoring upgrade | Intangible | Scheduled periodically. | Part may run immediately to aid diagnostics. | Prioritize extra alerts and prevention per post-review. |

The lesson is not merely "how fast the bug got patched," but how **total cost and impact across the entire value-delivery system** were made visible and managed.

### 10.5. Post-Incident Review

A learning-focused post-incident review asks:

1. Which signals surfaced the incident, and which signals were missing?
2. Did detection-to-triage and mitigation times match the risk?
3. Was the Expedite decision clear and fast enough?
4. Which items were interrupted, and how much WIP remained afterward?
5. Where must quality standards and pre-release checks improve?
6. Was communication to customers and stakeholders accurate and consistent?
7. Which preventive work gets priority, who owns it, and when is it reviewed?

Post-reviews focus on **systemic causes and working conditions**, never hunting for an individual to blame.

## 11. Handling Fixed-Date Work Without Creating Fake Emergencies

Products receive API-contract changes, data regulations, or launch-event features with concrete deadlines. Distinguish **Fixed Date** from **Expedite** to avoid reactive firefighting.

### 11.1. Backward Planning with Uncertainty

A sound Fixed Date policy may require:

- Evidence of the real deadline and consequences of delay.
- Duration estimates grounded in data, complexity, and dependencies.
- Building testing, integration, and mandatory approvals into the schedule.
- Monitoring **work item age** and risk signals ahead of the cutoff.
- Pre-set decision points to trim scope or add authorized coordination before time runs out.

Rather than waiting until one day before cutoff, clarify **when work must start to achieve acceptable confidence**.

### 11.2. Compliance Deadline Example

A new authentication rule takes effect at the end of next month. The team tags it Fixed Date, checks partner dependencies, and schedules integration early. If trials show a partner hasn't provided needed support, the team flags risk and seeks compliant options well before the deadline.

If imminent non-compliance risk later emerges, trigger appropriate escalation; upgrading to Expedite should reflect **real risk and authorized decision**, never cover up planning neglect.

## 12. Building Standard Pull Policies and Protecting Long-Term Work

A healthy Kanban flow handles emergencies well while keeping regular work **completing steadily and predictably**.

### 12.1. Explicit Pull Rules

When WIP slots open, members pull eligible items from the policy-ordered queue. With no active Expedite item, the team prioritizes near-finished work and items serving key product goals.

Rules must clarify:

- Who adds or orders candidate work?
- When does an item hold enough information to enter the flow?
- Under what conditions may standard ordering be overridden?
- When WIP is full, how does the team prioritize unblocking vs. granting exceptions?
- When items stay open too long, who inspects and acts?

**Pulling work into the system must rest on real capacity and agreed policies**, not someone having a few spare minutes.

### 12.2. Avoiding Starving Standard and Intangible Work

If Expedite hits constantly, routine work stalls and risk-preventing improvements never happen. Monitor:

- Share of capacity spent on urgent incidents.
- Count and age of paused Standard/Intangible items.
- Threatened Fixed Date work.
- Recurring issues preventable via upfront investment.

Remedies include reserving maintenance capacity, lowering WIP, boosting early observability, or revising intake rules. If emergencies occur so often they cease to be "exceptions," **fix the system and operational resilience** rather than printing more Expedite tags.

## 13. Measuring Service Policy Effectiveness

You cannot judge urgent-work handling successful merely because "Expedite finished fast." Inspect **overall flow, recovery, quality, and user outcomes**.

| Metric / Signal | Meaning | Improvement Question |
|---|---|---|
| **WIP** | Active items under team definition. | Did Expedite cause WIP to expand uncontrollably? |
| **Cycle time** | Duration from start to finish per item. | Do Expedite and Standard durations match their respective policies? |
| **Throughput** | Items finished in a period. | Did frequent urgent interruptions shrink total completion capability? |
| **Work item age** | How long unfinished items have sat in flow. | Are standard items forgotten or risking SLE breach? |
| **Blocked time** | Time stalled due to dependencies. | Is Expedite stuck waiting on approvals, environments, or decisions? |
| **Expedite count** | Frequency of urgent-class usage. | Are too many items tagged urgent or incidents repeating? |
| **Expedite disruption** | Paused item count, recovery time, forecast shifts. | Is interruption cost staying visible? |
| **Response / mitigation time** | Defined incident response milestones. | Did the team stop harm early enough? |
| **Repeat bugs / follow-on incidents** | Do similar incidents recur? | Did we patch symptoms while leaving root causes untouched? |
| **Outcomes and guardrails** | Impact on users, safety, security, and quality. | Did rapid action truly protect users and product value? |

### 13.1. Hypothetical Data Example

| Observation | Month A | Month B | Month C |
|---|---:|---:|---:|
| Items classified Expedite | 2 | 6 | 11 |
| Standard throughput (items/month) | 22 | 18 | 13 |
| Median Standard cycle time (days) | 5 | 7 | 10 |
| Standard items paused due to preemption | 2 | 5 | 9 |

**These are illustrative figures, not benchmark thresholds.** The trend suggests rising Expedite volume may erode predictability of routine work. Still, before concluding, inspect item sizing, capacity changes, shifting classification criteria, severity, and incoming request volume.

Sensible actions include inspecting **why Expedite spiked**, improving monitoring and prevention, curbing unjustified cut-ins, or adjusting response capacity. Never simply target "fewer Expedite tags," which pushes people to **hide real incidents**.

### 13.2. Segmenting Data by Class of Service

An Expedite item may finish fast because multiple people swarm on it, while Standard items wait longer due to interruptions. Reporting one blended average cycle time hides that trade-off.

When sample sizes allow, inspect cycle time distributions, work item age, and throughput **by class of service**, alongside interruption counts and disruption costs. Where Expedite counts are small, qualitative review of each incident tells more than noisy percentiles.

### 13.3. Checking Forecast Stability

If an SLE is published for Standard work, check:

1. Which open items are nearing or exceeding expected durations?
2. Did Expedite occurrences shift the Standard cycle time distribution?
3. Do pull policies, WIP limits, or service capacity need tuning?
4. Must the SLE be republished from fresh data with updated scope and confidence notes?

Never alter start/finish definitions arbitrarily just to make "on-time" rates look better.

## 14. Improving Policies Through Short Feedback Loops

Kanban encourages **starting from the current system, making work explicit, and improving gradually with data**, instead of forcing an entire organization to swap every role overnight.

Illustrative improvement loop:

~~~mermaid
flowchart LR
    A["Set explicit service policies"] --> B["Observe urgent work and standard flow"]
    B --> C["Inspect impact, blockers, and data"]
    C --> D["Choose one small change"]
    D --> E["Trial for one period"]
    E --> F["Evaluate quality and predictability"]
    F --> A
~~~

### 14.1. Example Testable Change

**Problem:** Over one month, numerous "urgent" requests enter immediately from any stakeholder; WIP climbs and stories sit half-done.

**Improvement hypothesis:** Requiring clear impact and designated approval for Expedite while capping concurrent urgent work will cut unnecessary interruptions while keeping rapid response for true incidents.

**Experiment:** Apply transparent triage, clear authority, and one primary Expedite lane during a trial period, with multi-incident escalation rules.

**Observations:** Reclassification counts, real-incident response times, interrupted Standard items, work item age, quality, and stakeholder feedback.

**Decision:** Keep, tune, or drop parts of the policy based on evidence. If severe incidents stall behind approval steps, fix that bottleneck immediately.

### 14.2. Keeping Review Cadences Lightweight

Teams can tune policies during replenishment, service delivery reviews, risk reviews, or retrospectives. Meeting names matter less than **actually inspecting data and adapting habits**.

During live outages, direct communication or incident channels take priority; never wait for a scheduled meeting just to gain permission to act.

## 15. Combining Kanban Policies with Scrum and XP

**Kanban and Scrum are not mutually exclusive.** Scrum Teams can use Kanban practices to visualize flow, cap WIP, and resolve blockers while preserving Scrum's accountabilities, artifacts, commitments, and events.

### 15.1. When Using Scrum

If a critical incident strikes mid-Sprint:

- Developers actively verify and coordinate resolution within authority.
- Product Owner stays informed of priority impacts and works with Developers to clarify or renegotiate Sprint scope if needed.
- Scrum Master helps the team and organization clear impediments, preserving transparency and Scrum effectiveness.
- The team inspects impacts on the **Sprint Goal** and **Definition of Done**, never silently dropping quality just to keep every selected item.
- At Sprint Review and Retrospective, the team learns from product results and how it responded to change.

A severe production bug requires immediate response even before the next Scrum event. Fixed-length Sprints never mean **real-world emergencies must wait for next Sprint**.

### 15.2. When Using XP

**Extreme Programming (XP)** practices—continuous integration, automated testing, TDD, pair programming, and refactoring—cut bug detection/fix times and keep software safe afterward.

For example, tests checking payment idempotency prevent duplicate-charge regressions. Still, **green tests alone do not prove a live incident is over**; verify fix effectiveness and monitor operations closely.

### 15.3. Choosing Practices by Work Type

| Work Type | Useful Practices | What Not to Confuse |
|---|---|---|
| Incident needing immediate harm containment | Response playbook + authorized Expedite + unified comms. | Kanban board replacing security, legal, or safety protocols. |
| Regular features | Product Backlog, pull policies, WIP, user feedback. | Opening more tickets delivers value faster. |
| Fixed-date items | Early planning, SLE/forecast data, dependency prep. | Waiting until deadline week to call it urgent. |
| Quality improvements | Reserved capacity, retrospection, testing, refactoring. | Invisible short-term value means unnecessary. |

## 16. Common Anti-Patterns

| Anti-Pattern | Consequence | Adjustment to Trial |
|---|---|---|
| **Every request is P0 / Expedite.** | Classes lose meaning; standard work constantly stalls. | Require impact criteria and clear classification authority. |
| **Seniority automatically cuts the line.** | Priorities ignore real cost of delay or risk. | Apply shared policies and accountable exception rules. |
| **Uncapped concurrent urgent work.** | Multiple emergencies fight over the same people; chaos ensues. | Cap concurrency appropriately; maintain multi-incident procedures. |
| **Creating an "Urgent" column with no execution states.** | Tagged items lack coordinators and Done criteria. | Keep flow states; use proper service-class swimlanes/tags. |
| **Turning Fixed Date into Expedite at the last minute.** | Repeated missed deadlines. | Plan and track risks ahead of cutoffs. |
| **Pausing normal work without marking it.** | Broken forecasts; stakeholders miss disruption costs. | Mark interrupted work, update status and estimates. |
| **Measuring only fix time, ignoring intake wait.** | Hides delays before response begins. | Separate response, mitigation, cycle, and resolution times. |
| **Applying a quick patch and closing everything.** | Root causes and prevention go untracked. | Run post-reviews; track follow-ups by residual risk. |
| **Using mocks or demos to declare incidents fixed.** | Real integration bugs may remain live. | Verify in appropriate environments; monitor post-fix impact. |
| **Skipping testing and security for "urgent work."** | Triggers new outages or worse damage. | Trim scope and swarm fast while keeping mandatory controls. |
| **Using overtime as permanent policy.** | Erodes sustainable pace, raises bugs, causes burnout. | Review on-call capacity, prevention, WIP, and workload balance. |
| **Treating SLA as SLE or SLE as a hard guarantee.** | Misstates reliability and service obligations. | Define metrics, scope, confidence, and formal legal terms separately. |
| **Cutting Expedite counts by not logging them.** | Real incidents go dark; data lose meaning. | Focus on safety, quality, root causes, and predictability. |

## 17. Practice Exercise: Classifying Work and Designing Policies

Suppose an e-learning team faces these items:

| ID | Situation |
|---|---|
| A | A newly introduced bug lets learner A view private progress data of learner B. |
| B | Marketing wants to swap a banner before tomorrow morning's showcase. |
| C | A new regulation requires updating data-retention flows in five weeks. |
| D | Neglected automated test suites are slowing bug detection. |
| E | Many new learners struggle to find how to resume lessons; functionality works safely. |
| F | No learners can log in because the authentication service is down. |

### Question 1 — Which Classifications Make Sense?

**Analysis Hints:**

- **A:** likely warrants security response and Expedite due to ongoing data-exposure risk.
- **B:** lacks sufficient evidence for Expedite; evaluate real value/deadline under Standard or Fixed Date policy.
- **C:** fits Fixed Date if the effective date is binding; plan early rather than waiting until deadline week.
- **D:** Intangible/Standard quality work; reclassify if concrete severe risk appears.
- **E:** prioritize in the Product Backlog by outcome; does not automatically cut in like an outage.
- **F:** likely requires immediate severe-incident response and Expedite because a core service is down.

These are **initial classifications**, to be verified against impact, scope, data, and real organizational policies.

### Question 2 — What If A and F Happen Simultaneously?

**Analysis Hints:** never ignore A or F merely due to a one-Expedite guideline. Trigger multi-incident coordination, assess scope and harm, mobilize right skills, and assign clear coordinators. Prioritize protecting data and restoring access to minimize total risk. Disclose capacity limits, decisions, and stakeholder updates transparently.

### Question 3 — When the Incident Ends, What Returns to Standard?

**Analysis Hints:** downgrade only after urgent exit conditions are met. Preventive enhancements, test upgrades, or architecture cleanup can shift to Standard/Intangible once immediate risk is gone; urgent data-remediation, customer, or compliance obligations keep matching priority.

### Question 4 — How Do We Measure Whether the Policy Works?

**Analysis Hints:** inspect response/mitigation times for real incidents, interrupted item counts, WIP, Standard cycle time, SLE by class, repeat-incident counts, post-fix quality, and stakeholder feedback—not just closed red tickets.

## 18. Team Adoption Checklist

Before placing an item into an urgent class:

- [ ] Are **impact, urgency, and cost of waiting** clearly described?
- [ ] Have we distinguished an active incident from a dated request or routine proposal?
- [ ] Does initial evidence exist with uncertainties noted?
- [ ] Are the Expedite approver and coordinator clear?
- [ ] Do safety, security, and mandatory obligations have dedicated response channels?
- [ ] Are response capacity and concurrent urgent-work limits understood?
- [ ] Are interrupted items and Fixed Date risks visible?
- [ ] Is a communicator and next update timestamp assigned?
- [ ] Are exit criteria defined for leaving urgent mode?

After handling:

- [ ] Was the fix verified commensurate with risk?
- [ ] Are remaining follow-ups logged and ordered clearly?
- [ ] Do paused Standard/Intangible items have recovery plans?
- [ ] Were affected forecasts or SLE revisions communicated?
- [ ] Did the team review root causes, waits, repeat bugs, and prevention?
- [ ] Are any policy tweaks queued to test and measure next cycle?

Checklists are **aids for discussion and rapid response**, never bureaucratic approval gates stalling severe incidents. Design processes fast enough for true emergencies and disciplined enough to stop priority abuse.

## 19. Conclusion

**Handling urgent work with explicit service policies** lets Kanban combine rapid responsiveness with workflow transparency and stability. Instead of letting every request declare itself urgent, teams classify service based on **impact, cost of delay, real deadlines, risk, and evidence**.

The **Expedite** class serves exceptional urgent cases requiring clear coordination, appropriate WIP controls, unified updates, exit criteria, and post-reviews. **Fixed Date** gets dated work started before it turns into a fire; **Standard** keeps regular delivery moving; **Intangible** protects long-term capability and risk prevention. These classes are adaptable contextual practices, not rigid rules forced onto every Kanban system.

Tracking **WIP, cycle time, throughput, work item age, blockers, and service expectations** exposes interruption costs and guides policy improvement. Combined with Scrum and XP practices, urgent-work management goes beyond **fast firefighting** to **preventing repeat outages, upholding quality, learning empirically, and sustaining reliable value delivery**.
