# Allocating Capacity for Testing, Integration, Maintenance, and Emergent Work

## 1. Why Must Agile Plans Account for Non-Feature Work?

A team building an online learning platform just selected user stories for the next two weeks: course search, course enrollment, and confirmation emails. If the team only counts coding time for those three features, it easily assumes all capacity is used up and everything else can wait "until we have spare time." Yet for learners to use the product reliably, the team also needs behavioral testing, component integration, bug fixing, system operations, dependency updates, and handling unpredictable incidents.

Without reserving capacity for these activities, the following commonly happens:

- Coding is reported "done," while testing and integration pile up at the end of the cycle.
- Many items fail to meet the **Definition of Done** (DoD), even though progress reports look healthy.
- Every production defect or support request pulls members away from planned work.
- The team regularly works overtime to cover work that was predictable from the start.
- Preventive maintenance gets deferred, making future changes slower, costlier, and riskier.

**Adaptive planning** is creating a plan clear enough to coordinate while retaining the ability to adjust when new feedback or unexpected facts arrive. For the **AGILE_DEVELOPMENT** module, the aim is delivering valuable software incrementally, gathering early feedback, and improving continuously. To achieve that, plans must reflect **all capacity required to deliver value safely**, not only coding hours for new features.

A pragmatic rule:

> **Plan for end-to-end completion work, deliberate maintenance, and likely uncertainty; when reality changes, adjust scope and priority order transparently.**

This does not mean keeping an identical reserve percentage across every team, nor doing testing or bug fixes only if buffer remains. **The testing and integration required to reach DoD are part of the core work itself.**

## 2. Classifying Work So Nothing Gets Missed

A reliable plan starts by making visible all demand categories sharing team capacity.

| Work Category | Example on Online Learning Platform | How to Reflect in Planning |
| --- | --- | --- |
| **Building product capabilities** | Learner can enroll in a course | Estimate complete slice, including coding, review, testing, and integration per DoD |
| **Testing and quality assurance** | Checking duplicate enrollment, permissions, failed payment flows | Included inside related work items or separate quality work when having an independent goal |
| **Integration and release** | Integrating APIs with UI, checking data and pipelines, release prep | Counted explicitly inside increments or scoped release activities |
| **Corrective maintenance** | Fixing failed confirmation email delivery | Prioritized by impact; reserve capacity if occurring regularly |
| **Preventive maintenance / upgrades** | Updating end-of-life libraries, renewing certs, improving alerts | Placed in backlog or ops plan with intentional capacity |
| **Routine support and operations** | Account incident support, answering customer-service requests | Based on rotation schedules, statistics, and actual workload |
| **Discovery and risk reduction** | User trials, clarifying refund rules, testing third-party integrations | State learning outcome, timebox, and next decision |
| **Unpredictable emergent work** | Service outages, severe defects, urgent regulatory demands | Have triage policies, reserve capacity, and reprioritization paths |
| **Coordination and improvement** | Reviews, planning, retrospectives, needed training | Factor into availability and real capacity; do not assume it is free time |

Two cautions when using this table:

1. **Avoid double-counting.** If a story's integration testing is already inside the story estimate, do not subtract that same time again under a general "testing bucket." Conversely, an independent infrastructure upgrade should be represented explicitly.
2. **Classify to manage, not to build silos.** A severe defect can involve quality, operations, and maintenance at once. What matters is knowing who handles it, which goal is impacted, and where capacity comes from.

## 3. Capacity, Workload, and Commitment Are Three Different Things

**Capacity** is the resources genuinely available for work over a period, accounting for leave, operational duties, coordination, and other limits.

**Workload / demand** is all pending or likely incoming work.

**Commitment or scope forecast** is what the team and stakeholders agree upon based on goals, capacity, risks, and remaining uncertainties. In Scrum, the **Sprint Goal** is the commitment of the Sprint Backlog; selected Product Backlog Items form a forecast and plan that can be clarified or renegotiated under Scrum rules, rather than a rigid promise on every detail regardless of new facts.

These three must never be treated as identical:

~~~text
Work demand: may vastly exceed capacity
        | prioritize + split + handle dependencies
Actual capacity: bounded by people, time, and systems
        | select with appropriate uncertainty
Plan: goal, projected scope, quality, and adaptation mechanism
~~~

A team "100% busy" does not equal healthy delivery flow. When everyone works on too many items at once, items waiting for review and testing grow and completion times stretch. The goal should be **finishing value slices at agreed quality at a sustainable pace**, not packing every calendar slot.

### 3.1. Estimating Work Until It Is Truly Done

Suppose the story "Learner enrolls in a free course" involves these activities:

| Needed Activity | Illustrative Estimate |
| --- | ---: |
| Clarify enrollment conditions and acceptance examples | 0.5 person-days |
| Implement UI, business logic, and data layer | 2 person-days |
| Review, adjust, and integrate with existing system | 1 person-day |
| Test behavior, errors, permissions, and needed regressions | 1.5 person-days |
| Verify ops readiness and docs required by DoD | 0.5 person-days |
| **Total reference effort to finish** | **5.5 person-days** |

This is an **effort** estimate, not a claim the story finishes in exactly 5.5 calendar days. A tester may be available only at certain times; the integration environment may be blocked; some tasks run concurrently. Actual calendar delivery time depends on dependencies, queues, and uncertainty.

Teams do not have to split every story into a person-day table like above. If using story points or throughput for forecasting, ensure historical data and Done definitions **already include quality work**, not just coding.

### 3.2. Capacity Is Not Fully Interchangeable Across Roles

For instance, five members having 25 available person-days does not mean a tester, security specialist, or deployment owner can be substituted instantly by any other teammate.

The team should also check:

- Who understands the business rules needing confirmation?
- Who holds environment permissions or change approvals?
- Is the workflow bottlenecked at review, testing, or integration?
- Will urgent support pull the sole key specialist off an increment?
- Can pairing, cross-training, or automation cut dependencies in the future?

Summing total person-days is therefore only a **starting point**. Plans must also check skill constraints, timing availability, and real integration readiness.

## 4. A Two-Week Capacity Allocation Example

Suppose a team of **5 people** works across **10 working days**. All numbers below are purely hypothetical to illustrate the method:

| Capacity Line Item | Person-Days |
| --- | ---: |
| Total calendar time: 5 × 10 | 50 |
| Known leave and absences | −4 |
| Recurring coordination, planning, refinement, improvement outside specific items | −6 |
| Predictable routine operational support | −6 |
| Reserve for incidents or unknown emergent work | −6 |
| **Projected capacity allocatable to planned work** | **28** |

The team can allocate the **28 person-days** as follows:

| Planned Work Group | Person-Days | Definition of Done |
| --- | ---: | --- |
| New value slices, including all needed review, testing, integration | 18 | Items meet criteria and DoD |
| Preventive maintenance and required upgrades | 7 | Risks or maintenance issues resolved with test evidence |
| Demand discovery and technical risk reduction | 3 | Conclusions reached and actionable next decisions made |
| **Total** | **28** | |

**Key clarifications:**

- **6 reserve days** cover uncertainty—**not 6 days meant to be spent by default**. If fewer emergencies arise, the team can pull a small prepared valuable item or improvement aligned with goals and policies.
- **18 days for new capabilities already includes necessary testing and integration.** Never plan 18 days of coding hoping testing happens in leftover time.
- **7 maintenance days** represent known, purposeful work, distinct from the 6-day reserve for unpredictable incidents. If a critical bug hits during the cycle, reprioritize based on real impact.
- **3 discovery days** add value by preventing misguided investment, yet need clear learning questions and outputs.
- If a required specialist lacks availability when needed, the plan may still need adjustment even if total 28 person-days remain.

**No universal reserve ratio fits every team.** The 6/50 share above merely illustrates arithmetic. Teams must tune reserves from real data: incident frequency, support distribution, peak seasons, product churn, and risk levels.

### 4.1. Thinking Formula and Its Limits

At a simple level:

\[
\text{Planning capacity}
= \text{Calendar capacity}
- \text{Absences}
- \text{Fixed responsibilities}
- \text{Expected support work}
- \text{Variability reserve}
\]

This is a **capacity management formula**, not an exact productivity equation. Deductions must be defined so they **do not overlap**, and completion work must still be estimated end-to-end.

If a team already uses historical throughput that naturally reflects support work and leave, do not mechanically subtract all those items a second time. Pick one consistent method: **allocated capacity forecasting** or **actual delivery-rate forecasting**, adjusting when context shifts.

## 5. Reserving Capacity for Early Testing

Testing provides information on risk, quality, and product fitness. Testing does not start only after developers announce coding is done.

### 5.1. Testing Across the Entire Story Lifecycle

| Stage | Possible Activities | Benefit |
| --- | --- | --- |
| **Backlog clarification** | Draft Given–When–Then examples, edge cases, data, and risks to check | Cuts requirement misunderstandings |
| **Solution design** | Check testability, error handling, permissions, and observability | Avoids building hard-to-verify architecture |
| **Implementation** | Unit tests, component tests, code change checks | Catches bugs near their origin |
| **Integration** | Verify API contracts, data, permissions, and cross-system flows | Exposes mismatches between components |
| **Before marking Done** | Check against acceptance criteria, regressions, and DoD standards | Ensures Increment meets quality |
| **Post-release** | Error monitoring, user feedback, usage telemetry | Catches risks visible only in production |

For example, the enrollment story must test double-clicking "Enroll," connection loss on submit, unauthorized users, and ensuring success is not shown before data persists. Waiting until Sprint end to think of these cases can force rushed fixes to architecture and UI.

### 5.2. Risk-Based Test Prioritization

Not every change needs identical test suites. Weigh:

- Damage if a bug occurs, such as double billing or exposing learner data.
- How often users execute the behavior.
- Integration complexity and churn across dependent components.
- Defect history, observability, and recoverability.
- Safety, security, accessibility, and organizational compliance standards.

**Risk-based testing does not mean skipping tests to hit schedules.** The goal is picking suitable verification methods; mandatory DoD standards and external obligations must still be met.

### 5.3. If Testing Bottlenecks, Change Workflow

Suppose near Sprint end eight stories are "code-complete" while one tester can thoroughly verify only two. Calling all eight "almost Done" creates zero finished Increments.

The team can:

1. Reduce concurrently open stories; prioritize **finishing together** waiting stories.
2. Split stories into **vertical slices**, integrating and testing small increments.
3. Have Developers share quality accountability, supporting test setup and early bug fixes rather than treating testing as one job title's sole duty.
4. Automate repetitive checks where maintenance cost makes sense.
5. Clarify early when testing expertise is needed, rather than dumping review requests on the final day.

**Never solve bottlenecks by lowering DoD** or declaring necessary regression testing "next Sprint's job."

## 6. Continuous Integration and Release Also Need Capacity

A feature may run on a developer's machine yet fail against a real database, email service, or another team's module. Late integration increases unverified assumptions and makes isolating failing changes harder.

### 6.1. Commonly Underestimated Integration Activities

- Aligning UI, APIs, and data models as business rules evolve.
- Preparing environments, configs, access permissions, and test data.
- Handling API backward compatibility or migrations.
- Code reviews, merge conflicts, and CI pipeline checks.
- Cross-service flow testing, log inspection, and error behavior checks.
- Deployment prep, post-release monitoring, and rollback plans when risk warrants.

Teams must include these activities in **completion capacity**, or as explicit backlog items when shared infrastructure work is involved. Avoid situations where members finish separate branches yet nobody has time left to integrate.

### 6.2. Example Workflow Reducing End-of-Cycle Pileups

~~~mermaid
flowchart LR
    A["Clarify small slice"] --> B["Develop and test early"]
    B --> C["Review, integrate, check CI"]
    C --> D{"Meets criteria and DoD?"}
    D -->|"No"| B
    D -->|"Yes"| E["Usable Increment"]
    E --> F["Release per appropriate decision"]
    F --> G["Monitor and gather feedback"]
~~~

This illustrates a continuous flow. **An Increment meeting DoD is usable**, which does not mean **it must be publicly released the instant it hits Done**. Release depends on product, operational, permission, and regulatory decisions.

Practices like frequent integration, automated testing, small change sets, configuration management, and error tracking control risk. They also require setup and upkeep capacity; a flaky CI pipeline wastes time if left unimproved.

### 6.3. Measuring Integration Wait Costs

Observe:

- Time from pull request ready to reviewed.
- CI pipeline failure rates and causes.
- Number of items queued waiting for integration.
- Defects caught only during cross-system runs.
- Time from code integration to product readiness for use.

These metrics locate bottlenecks. Never use commit counts or lines of code as direct measures of individual worth.

## 7. Reserving Capacity for Maintenance and Long-Term Risk Reduction

Software maintenance covers several types of work:

| Type | Example | Why It Cannot Be Skipped |
| --- | --- | --- |
| **Corrective** | Fixing wrong price display or duplicate enrollments | Protects user experience and correctness |
| **Adaptive** | Updating system for a provider's new API version | Keeps software working as environment evolves |
| **Perfective** | Speeding up search, simplifying workflows | Improves usability and maintainability |
| **Preventive** | Upgrading risky dependencies, stabilizing tests, cleaning brittle code | Cuts probability and cost of future failures |

Not all "technical debt" shares the same urgency. When prioritizing, describe **concrete impact**:

> "The course-enrollment test pipeline fails flakily, forcing repeated reruns on every fix and slowing integration. We want to stabilize this suite to cut wait times and catch real regressions reliably."

This is more actionable than "We need 20% of time for technical debt" without naming what gets fixed or achieved.

### 7.1. Known Maintenance vs. Unknown Incidents

Separate:

- **Known maintenance:** Items that can be prioritized and forecast, like upgrading libraries before end-of-support.
- **Unknown incidents:** Demand whose exact items and timing cannot be predicted, though load can be estimated from history.
- **Known probabilistic risks:** e.g., integrating a new service likely to surface environment issues; time can be allocated early to reduce risk.

Do not use "reserve buffer" as a dumping ground for all known maintenance, because doing so hides opportunity costs and prevents deliberate prioritization.

### 7.2. Maintenance Creates Product Value Too

Upgrading a security library does not add a visible button for learners, yet protects data and lowers outage probability. Improving deployability helps future increments ship more safely. Thus, the Product Owner and team should weigh maintenance value **alongside** new features, rather than assuming maintenance adds no value.

Work mandated by security policies, compliance, or support deadlines must be executed even if it gets few votes in the backlog. Make those constraints transparent.

## 8. Emergent Work: Have Reserves, Still Need Clear Policies

No plan predicts every incident, support ticket, and required change accurately. **Reserve capacity** keeps teams from assuming everything always goes smoothly.

However, merely writing "10% buffer" leaves key questions unanswered: **when new work appears, who evaluates it, how is priority decided, and which planned items take the hit?**

### 8.1. Triage Levels for Emergent Work

| Situation Group | Example | Response |
| --- | --- | --- |
| **Urgent, severe-impact incident** | Data leak, widespread billing errors, core service outage | Run incident/approval procedures prioritizing safety; communicate plan impact |
| **Important but non-urgent defect** | Display bug on one device group with a workaround | Assess severity, log in backlog, prioritize accordingly |
| **Product change request** | Add course filter from new feedback | Clarify value, cost, and what must be deferred or reordered |
| **Routine support** | Look up enrollment status, handle valid account requests | Follow service policies and projected load |
| **Improvement opportunity** | Cut pipeline runtime from 20 to 8 minutes | Weigh value and impact; schedule into planned work |

If using **classes of service** or an expedite lane in Kanban, define "urgent" strictly so not every senior stakeholder request becomes an emergency. Make priority trade-offs visible: pulling an urgent item in means which item gets delayed?

### 8.2. Process for Handling Unplanned Work

~~~mermaid
flowchart TD
    A["Request / incident arrives"] --> B["Assess impact, urgency, and decision authority"]
    B --> C{"Needs immediate response?"}
    C -->|"Yes"| D["Execute incident workflow prioritizing safety"]
    C -->|"No"| E["Place into backlog / queue and prioritize"]
    D --> F["Estimate impact on capacity and goals"]
    E --> F
    F --> G["Adjust scope, WIP, or plan transparently"]
    G --> H["Inspect results and update forecast data"]
~~~

Urgent work may bypass certain standard prep steps, yet **must never bypass mandatory safety controls**. Follow approved incident workflows and bring impacted in-flight work cleanly back into the plan.

### 8.3. When Reserve Capacity Is Not Enough

Suppose in section 4's table the team reserved **6 person-days** for emergent work, yet a severe incident consumes **8 person-days**.

- The overrun beyond reserve is **8 − 6 = 2 person-days** under simple effort math.
- Assess real impact on affected people, dependency chains, and selected items.
- Without remaining capacity, **adjust at least an equivalent portion of scope/risk**, realign the plan with stakeholders, or arrange suitable support.
- **Never drop testing or DoD to "save 2 days."**

Real balancing is rarely simple subtraction of 2 person-days: an incident may pull away the sole engineer who knows payment-gateway integration, delaying an item far longer. Evaluate **bottlenecks and role availability**, not just total hours.

If less emergent work occurs than expected, the team can pull additional clarified high-value work. Still, avoid stuffing every gap with unfinished items; finishing tests, maintenance, and lowering WIP often delivers greater benefit.

## 9. Balancing Work in Scrum, Kanban, and XP

### 9.1. Scrum: Capacity Supporting the Sprint Goal and Increment

In Scrum, Sprint Planning should weigh **current capacity, past performance, and the Definition of Done** when Developers forecast achievable PBIs. Required testing, integration, and maintenance cannot sit outside the plan simply because they do not build UI directly.

Key points:

- **Sprint Goal** is the Sprint Backlog commitment; **DoD** is the Increment commitment.
- Developers plan the work needed for a Done Increment and adapt the Sprint Backlog as new facts surface.
- The Product Owner is accountable for value and Product Backlog order; Developers collaborate to negotiate Sprint scope without endangering the Sprint Goal.
- If a severe incident threatens the Sprint Goal or product needs shift, handle it via Scrum mechanisms rather than treating a Sprint as a fixed contract for every PBI.
- Sprint Retrospective inspects planning quality, emergent workload, testing/integration bottlenecks, and next-Sprint improvements.

**Scrum does not prescribe fixed ratios like "X% for maintenance" or "Y% buffer."** Teams decide based on product, capacity, risk, and real data.

### 9.2. Kanban: Managing Continuously Arriving Work

With Kanban, teams typically run continuous flow, categorizing items and visualizing waiting/active work. Policies like **WIP limits, pull rules, classes of service, and blocked-item handling** balance planned and unplanned work.

For example, an online learning support/product team might structure queues:

| Queue | Example | Coordination Rule |
| --- | --- | --- |
| New value development | Save favorite courses | Pull only when downstream steps have capacity |
| Known maintenance | Library upgrade or permission bug fix | Prioritize by impact and risk; do not let age endlessly |
| Routine support | Account request handling | Rotate assignments or allocate agreed capacity |
| Urgent | Widespread payment outage | Dedicated incident policy; cap and track disruption cost |

Metrics like **work item age, cycle time, throughput, WIP, and blocked time** reveal where work slows down. There is no need to force Sprints if workflow and context do not fit.

### 9.3. Extreme Programming (XP): Quality Enables Sustainable Pace

XP encourages **automated testing, test-driven development, continuous integration, refactoring, and small releases**. These practices reduce defects and preserve the ability to pivot as understanding grows.

Yet they are not free: building tests, maintaining pipelines, and improving design must sit inside capacity planning. Skipping quality work to boost short-term story count can cripple future delivery capacity.

### 9.4. No Single Allocation Model Fits All Frameworks

| Aspect | Scrum | Kanban | XP |
| --- | --- | --- | --- |
| Work planning | Sprint Planning, Sprint Goal, Sprint forecast | Pull decisions and continuous flow management | Small stories, frequent feedback |
| Handling emergent work | Assess impact on Sprint Goal, negotiate scope | Class-of-service, WIP, and queue policies | Small deliveries, integration, and tests for safe changes |
| Quality | Increments meeting Definition of Done | Completion policies and system-appropriate quality bars | Technical discipline, testing, and frequent integration |
| Improvement | Sprint Retrospective | Review flow, policies, and metrics | Fast feedback on both product and engineering |

Teams can combine suitable practices, while distinguishing framework rules from voluntary working agreements and organizational constraints.

## 10. Which Data Helps Tune Reserve Capacity?

Too little reserve breaks plans often; too much reserve can slow valuable features if capacity sits idle. What matters is not picking a "magic number," but **continuously learning from real variability**.

| Signal | Question to Investigate | Avoiding Misinterpretation |
| --- | --- | --- |
| **Support/incident person-days per period** | What is typical support load and how volatile is it? | Separate rare anomalies from regular baseline load |
| **Frequency of urgent reprioritizations** | What causes active work to be interrupted? | Do not label every backlog tweak an incident |
| **WIP and work item age** | Is too much open, and which items are aging in queues? | Large items and blocked items behave differently |
| **Cycle time / throughput** | Is completion flow stabilizing? | Inspect distributions and work types, not just averages |
| **Post-release defects** | Is cutting testing creating risk? | Read alongside severity, scope, and detection capability |
| **Wait times for CI, review, environments** | Where is capacity leaking? | Do not blame every wait on individual accountability |
| **Maintenance backlog growth** | Are foundational risks accumulating? | Separate real business value from subjective code-polishing desires |
| **Unplanned overtime** | Is workload sustainable? | Examine at team level, respecting privacy and context |
| **User outcomes** | Do increments improve learner journeys? | Delivered feature count alone does not prove value |

### 10.1. Never Let an Average Hide Variability

Suppose incident person-days across six recent periods were: **2, 3, 2, 11, 3, 3**. The average is **4 person-days**, yet five of six periods needed **at most 3**, while one period spiked to **11**.

Reserving exactly 4 person-days per cycle without an escalation policy for major incidents leaves the team exposed during abnormal spikes. Conversely, reserving 11 person-days every cycle may be wasteful if major incident protocols already allow transparent replanning.

Look at **distribution, root causes, seasonality, and acceptable risk**. With sparse data, do not claim a reserve guarantees a specific completion probability; experiment and tune alongside stakeholders.

### 10.2. Measure Improvement, Not Individual Rankings

Velocity, stories completed, or bug-fix times should never directly measure individual productivity. They depend on item size, risk, role constraints, and invisible coordination work.

Metrics should help answer **"What is reducing our ability to deliver value, and how can we improve it?"**. When teams optimize closed task counts by skipping testing and maintenance, numbers can look great while quality and trust erode.

## 11. Six-Step Process for Adaptive Capacity Planning

### Step 1 — Define Goals and Non-Negotiable Standards

Clarify the Product Goal, Sprint Goal if using Scrum, service levels to uphold, quality bars, and mandatory data, security, and operational rules. Goals guide highest-value choices; DoD and hard constraints prevent "shipping on time" by cutting quality.

### Step 2 — Gather Demand and Capacity Data

Inspect prior cycles: how much time went to support, bug fixes, coordination, and integration; who will be absent; when external dependencies arise. Separate known work from unknown risks.

### Step 3 — Allocate Capacity for Essential Activities

Determine capacity for expected operational work, known maintenance, and appropriate reserves. **Testing, review, and integration needed for Done must sit inside completion estimates**, never left as "extra."

### Step 4 — Select Small Slices by Value and Completion Feasibility

Choose items with appropriate payoff and risk; clarify acceptance criteria, dependencies, and decision authority. Split by usable user behavior rather than only by technical layer.

### Step 5 — Monitor and Adapt When Reality Shifts

Track WIP, incidents, quality, and blockers. When new demand hits, clarify what is affected; renegotiate priority/scope or reorganize work. Surface risks early when goals are threatened; never wait until the final day to announce infeasibility.

### Step 6 — Reflect and Improve Forecasting

Compare projections to actuals, diagnose gaps, and update assumptions about capacity, DoD, incidents, and dependencies. The goal is **better planning decisions next time**, not blaming people when environments change.

## 12. Common Mistakes

**1. Estimating only coding time.** Reviews, testing, integration, and Done conditions get left out. Look at work from clarification to completed Increment.

**2. Pushing testing to Sprint end.** Late defects force rushed rework and DoD violations. Test early, keep stories small, integrate often.

**3. Treating maintenance as "zero value."** Security, stability, and modifiability enable the product to keep serving users.

**4. Dumping everything into the buffer.** Known maintenance, routine support, and unpredictable incidents need distinct management. Merging them into "reserve" hides priorities.

**5. Enforcing a rigid buffer percentage on all teams.** Products, operational environments, and lifecycle phases vary in volatility. Use historical data and risk assessment.

**6. Double-counting the same effort.** Estimating stories inclusive of testing while subtracting testing separately creates inconsistent math. Define cost boundaries and state assumptions clearly.

**7. Treating every external request as urgent.** When everything is top priority, real prioritization vanishes. Use clear triage criteria and decision authority.

**8. Keeping all original scope after a major incident.** If capacity was consumed handling an outage, adjust the plan or discuss resources and timelines; do not default to overtime.

**9. Cutting testing or lowering DoD to "stay on schedule."** This turns sub-quality work into fake progress and pushes risk onto users and later cycles.

**10. Planning at 100% capacity and calling it optimal.** Leaves zero room for emergent work, learning, and unblocking; high WIP lengthens turnaround times.

**11. Optimizing story count over user outcomes.** One valuable, stable Increment can outweigh many unintegrated code items.

**12. Forgetting post-release feedback.** Deployed features still need monitoring for bugs, usability, and impact. Real feedback informs the next adaptive plan.

## 13. Case Exercise: Sprint Capacity Consumed by an Incident

A Scrum Team building a course-enrollment system has **5 people** in a **10-working-day** Sprint. They project:

| Item | Person-Days |
| --- | ---: |
| Calendar total | 50 |
| Known leave | 5 |
| Fixed coordination outside PBIs | 6 |
| Routine support | 7 |
| Reserve for emergent work | 8 |
| **Capacity for planned backlog** | **24** |

The team plans to allocate 24 person-days across:

- **17 person-days**: User stories for course enrollment and management; includes testing, review, and integration to meet DoD.
- **5 person-days**: Security library upgrades and fixing known operational alerts.
- **2 person-days**: Prototyping course-selection UI with users.

Mid-Sprint, a severe incident consumes **11 person-days** instead of the 8-day reserve. The person authorized to handle the integration environment is also pulled into the incident.

### Questions

1. Calculate calendar capacity and backlog capacity; is the arithmetic consistent?
2. By how many person-days did the incident exceed the reserve?
3. What should the team do with Sprint scope to protect DoD and the Sprint Goal?
4. With the integration owner pulled into the incident, why can't you just use total remaining person-days to claim work will still finish?
5. In the Sprint Retrospective, which data and agreements should be reviewed to plan better next time?

### Suggested Solution

**Question 1:** Calendar total is \(5 \times 10 = 50\) person-days. Projected backlog capacity is \(50 - 5 - 6 - 7 - 8 = 24\) person-days. The allocation \(17 + 5 + 2 = 24\) is consistent, assuming items are not double-counted.

**Question 2:** The incident exceeded reserve by \(11 - 8 = 3\) person-days.

**Question 3:** Handle the incident per agreed protocols and evaluate impact on the Sprint Goal and selected items. Developers and the Product Owner clarify and renegotiate Sprint scope per Scrum; protect core value slices and mandatory security work, deferring lower-urgency items if needed. Discuss risks with stakeholders early without cutting required tests.

**Question 4:** Work has **role- and timing-specific capacity dependencies**. Losing three person-days on the exact person authorized to integrate can block multiple stories even when teammates have spare hours. Find support options or reorder work rather than assuming all person-days are interchangeable.

**Question 5:** Review incident history and resolution time; urgency triage criteria; wait times for environments, reviews, and testing; WIP; DoD pass rates; overtime; reserve adequacy; and opportunities to cross-train or reduce single-person dependencies. Turn changes into improvement experiments with owners and review points.

### Follow-Up Exercise

Suppose the next cycle sees no major incidents and uses only **2 of 8 reserved person-days**. What can the team do with the remaining capacity? Weigh between:

- Pulling an additional small, clarified value slice achievable at proper quality.
- Improving automated tests or integration pipelines that cause waiting.
- Tackling preventive maintenance with clear risk.
- Keeping response availability if time remains in the cycle and uncertainty persists.

There is no rule saying "must fill all 6 leftover days." The right choice depends on goals, risk, and ability to produce **completed results**.

## 14. Pre-Lock Planning Checklist

Before Sprint Planning or the next work replenishment:

1. **Goal:** Which value slice matters most to users and the product goal?
2. **Capacity:** Who is genuinely available, considering leave, ops rotations, and skill dependencies?
3. **Completion work:** Do estimates include review, testing, integration, security, and DoD?
4. **Maintenance:** Which known issues must be handled this cycle, and what is the risk of deferring?
5. **Emergent work:** What does history show for support and incidents, and what triage policy applies?
6. **Reserve:** Is the reserve justified and free of double-counting against planned work?
7. **Workflow:** How might WIP, review/test queues, and blocked items affect results?
8. **Boundaries:** Are there mandatory requirements for quality, permissions, contracts, or deadlines?
9. **Adaptation:** If capacity drops or priorities shift, who participates in scope decisions?
10. **Feedback:** After delivering increments, how will the team measure value and improve processes?

**Takeaway:** **Testing and integration are part of building a Done Increment; known maintenance requires explicit prioritization and capacity; emergent work needs reserves plus triage policies; and plans must adapt when reality shifts.** Effective Agile teams do not try to pack every minute with new features—they sustain reliable value delivery, protect quality, gather early feedback, and improve continuously.
