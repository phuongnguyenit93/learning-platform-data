# Ordering Work by Value, Risk, Dependencies, and Cost of Delay

## 1. Why must a backlog be intentionally ordered?

In Agile software development, a **backlog** is the collection of things a team may need to do to create or protect product value. Ideas can come from user feedback, business opportunities, defects, security risks, integration dependencies, technical debt, or experiment results. Execution capacity is always finite, while needs change over time. Thus, the key question is not only **“what needs to be done?”** but also **“what should we do next, why, and what can wait?”**

*Ordering* helps teams focus on important outcomes, get early feedback, and minimize the cost of waiting. Within the **AGILE_DEVELOPMENT** module, it bridges user stories, backlog management, Increment delivery, Scrum, Kanban, XP technical practices, and workflow metrics.

Consider an online learning platform with five requests: fix a duplicate-registration bug, add course filters, allow self-cancellation, improve access control, and build a reporting dashboard. If the team only picks what is “easiest to build” or “just requested by the highest-paid person,” it risks missing high-damage problems or delaying the most useful capabilities.

**Prioritization is an investment decision with limited capacity.** Every choice involves a trade-off: doing item A today usually means item B waits longer. Good decision-making requires clear goals, solid evidence, explainable rationale, and willingness to adapt when new information arrives.

## 2. Understanding the backlog and prioritization properly

### 2.1. A backlog is not a commitment to build everything

In Scrum, the **Product Backlog** is an emergent, ordered list of what is needed to improve the product. The **Product Owner** is accountable for maximizing product value and effective Product Backlog management, including ordering Product Backlog Items. They may delegate part of the work, yet remain ultimately accountable.

In teams not using Scrum, a backlog can still follow similar principles: work is described clearly enough, someone owns prioritization, an intake policy exists, and items are reviewed periodically. Do not mistake a backlog for a promise to execute every recorded item.

Items close to execution should be clarified and broken down further than distant ideas. This is **adaptive planning**: invest detail in current decisions while reducing waste on specifying work that might never be prioritized.

### 2.2. “Important,” “urgent,” and “first” are not synonyms

An item is **important** when it carries high value or impact; it is **urgent** when timing heavily alters the result or risk; it is done **first** when that choice fits real constraints like dependencies, capacity, and work-in-progress limits.

Examples:

- An export-report feature has high value, yet users will not need it until next quarter.
- An actively exploited vulnerability may require immediate response regardless of estimate size.
- Self-cancellation has high value, yet depends on an authorization API that is not ready.
- A small experiment can be cheap and validate a major assumption before investing in an expensive solution.

Therefore, **high priority does not always mean start immediately**. Teams must order both by value and by a feasible execution sequence.

### 2.3. Four complementary lenses

| Factor | Core Question | Decision Example |
| --- | --- | --- |
| **Value** | Completing this delivers or protects what benefit, and for whom? | Prioritize registration flow so learners complete signup faster. |
| **Risk** | What could fail, how severe is it, and what uncertainty does doing it early reduce? | Test concurrent registration handling before traffic grows. |
| **Dependency** | What must come first, who needs to coordinate, and where is the critical path? | Confirm API contract before integrating cancellation. |
| **Cost of Delay** | What do we lose for each unit of time we wait? | Every week of delaying a bug fix causes more support load and lost signups. |

No single scoring formula fits every product. These four lenses help teams **explain trade-offs** and check biases in their decisions.

## 3. Prioritizing by value: seek outcomes, not feature counts

### 3.1. Separate output from outcome

**Output** is what the team builds: screens, APIs, reports, code. **Outcome** is a beneficial change in user or organizational behavior/state: self-completed registration, reduced manual processing time, fewer production defects, or protected data.

Examples:

| Item | Output | Expected Outcome | Observable Evidence |
| --- | --- | --- | --- |
| Online course registration | Form, API, and enrollment record | Learners self-register successfully. | Completion rate, registration time, registration errors. |
| Course filtering | Topic filter tool | Learners find fitting classes faster. | Discovery rate, interaction count, test results. |
| Fix duplicate registration | Concurrency rules and tests | Fewer bad records, less manual work. | Duplicate count, support tickets, error rate. |
| Improve logging | Structured logs and alerts | Faster detection, investigation, and recovery. | Time to detect, time to restore, alert quality. |

A feature delivered cleanly in technical terms yet rarely used or failing to solve a problem delivers **less value than expected**. Hence, the backlog should tie items to verifiable outcomes, not just completion time estimates.

### 3.2. Value takes multiple forms

Value is not synonymous with revenue:

- **User value:** fewer steps, better accessibility, higher reliability and satisfaction.
- **Business value:** higher conversion, retention, cost savings, meeting service commitments.
- **Protective value:** avoiding losses, security breaches, data corruption, or operational outages.
- **Enabling future capability:** improving technical foundations, architecture, and automation so other value can be delivered faster.
- **Learning value:** a small experiment that prevents heavy investment in a false assumption.

A technical item like adding database concurrency tests or upgrading a library may have no new UI screen, yet still deserves high priority because it **protects delivery capability and user trust**.

### 3.3. Ask “value for whom?” and “how strong is the evidence?”

When evaluating an item, determine:

1. Who benefits, and how severe is their current problem?
2. What outcome change is expected? Is there baseline data?
3. Is the evidence based on real behavior, small tests, interviews, or mere assumptions?
4. Is there a smaller option to capture most of the same value?
5. What happens if we do not build this item in the current window?

An idea with **very high expected value but weak evidence** should often be prioritized for a *spike* or discovery experiment before building the entire feature. Do not treat “low certainty” as an automatic reason to reject an opportunity; treat it as a signal to design an efficient way to learn.

## 4. Prioritizing by risk: tackle danger and unknowns

### 4.1. Distinguish risk from uncertainty

**Risk** is the chance that an uncertain event or condition impacts a goal. Each risk should be examined at least for **likelihood** and **impact**. In practice, qualitative ratings such as low/medium/high are often more useful than falsely precise numeric scores.

**Uncertainty** covers what is not yet known: whether users truly want a feature, whether a partner API meets performance targets, or whether duplicate prevention works under real load.

Doing part of the work early can:

- Reduce the probability or impact of a risk, such as fixing access control.
- Provide information to make decisions, such as a load-capacity spike.
- Avoid late discovery of costly problems, such as incompatible data contracts.
- Protect work being built on a critical technical assumption.

### 4.2. A risk matrix is only a discussion tool

A team might use a qualitative scale:

| Risk | Likelihood | Impact | Reference Priority Action |
| --- | --- | --- | --- |
| Broken authorization exposes personal data | Unknown | Very high | Inspect, contain, and resolve under security policy before expanding usage. |
| External API changes response schema | Medium | High | Contact contract owner, write contract tests, and build compatibility handling. |
| Course filter rarely used | Medium | Low to medium | Test prototype/UI, measure interest before full development. |
| Minor layout glitch on secondary screen | Low | Low | Schedule based on actual impact and agreed DoD. |

Never use average scores to delay **mandatory obligations** such as data protection, incident response, or regulatory deadlines. These form **decision constraints** before normal priority scores are compared.

### 4.3. Reduce risk at reasonable cost

For example, the team plans to integrate a new payment provider without knowing if the API supports safe retry handling. Instead of immediately prioritizing a full payment UI, the team can:

1. Clarify idempotency and reconciliation requirements with domain authorities.
2. Run a timeboxed spike testing dropped connections, retries, and duplicate responses.
3. Document findings, remaining risks, and design decisions.
4. Split subsequent implementation into verifiable Increments.

A spike generates **learning value**, not a finished user-facing Increment. Timebox it with a clear question and next decision to avoid turning hard work into “open-ended research.”

### 4.4. Technical debt must also be evaluated by risk and value

Do not prioritize technical debt merely because “code isn't pretty,” nor build only new features. For each debt item, ask:

- How much is it currently causing defects, slowing releases, or hindering testing?
- How often does the team modify or touch this component?
- Does the cost of continuing to defer improvement grow over time?
- Is there an incremental, test-protected way to improve it?
- Is it a prerequisite for delivering upcoming value?

An architectural change can be worth doing early when it reduces severe risk or unlocks multiple features; however, **do not automatically put every refactor ahead of user work**.

## 5. Prioritizing by dependencies: value order vs. execution order

### 5.1. Common dependency types

A **dependency** is a relationship where one task requires a condition, output, decision, or resource from another task or party before it can start or finish.

| Dependency Type | Example | How to Handle |
| --- | --- | --- |
| **Technical** | Cancellation requires an API verifying learner permissions. | Define a minimal contract; build or mock cleanly before integration. |
| **Data / business** | System needs rules defining “full capacity.” | Clarify with Product Owner/domain experts before locking design. |
| **Cross-team** | Another team owns email, payment, or shared data services. | Agree on owners, contracts, timing, and integration checks. |
| **Approval / compliance** | Missing privacy review or sandbox credentials. | Prepare evidence early; coordinate with authorized reviewers via process. |
| **Capacity / resource** | A test environment or specialist only supports limited work at once. | Plan capacity, limit WIP, and prioritize work unblocking many items. |
| **Knowledge / discovery** | Unsure if a partner service meets load requirements. | Run timeboxed validation to reduce risk before large commitments. |

Dependencies must be visible on the backlog or work board, not buried in a rarely read plan document.

### 5.2. Separate “must finish first” from “convenient if finished first”

Some dependencies are genuinely mandatory—for instance, integration testing against a real system cannot happen without credentials. Others are created by how work is organized: “the entire database must be done before frontend starts.”

Teams can reduce dependencies through:

- **Vertical slices:** build a complete user behavior across needed layers.
- **Explicit interface contracts:** agree on API schemas, error codes, examples, and compatibility windows.
- **Test doubles and contract tests:** develop in parallel once the contract is clear, then verify against the real service.
- **Splitting capabilities:** deliver basic registration before reports, filters, and reminders.
- **Early alignment with dependent teams:** expose prerequisites, owners, and completion evidence.

Never mark integration Done solely because mock tests passed if the DoD requires verification against the real system.

### 5.3. Dependency graph and path to value

Suppose **C — Self-cancellation** needs **B — Permission check API**. Features **A — Fix duplicate registration** and **D — Course filter** can proceed independently:

~~~mermaid
flowchart LR
    B["B: Permission API"] --> C["C: Self-cancellation"]
    A["A: Fix duplicate registration"]
    D["D: Course filter"]
~~~

If C has very high value while B is incomplete, a feasible execution order must account for B. Options include:

1. Build B with minimal scope to unblock C.
2. Develop independent parts of C in parallel against an agreed contract.
3. Ask whether C can be split into a smaller slice that does not need all of B.
4. Evaluate the priority of the entire **B → C chain**, instead of scoring B alone as “low value” and starving the chain.

An *enabler* item can carry large indirect value by unlocking other items. Avoid adding all of C's value onto B and then counting that same value again in C; if scoring, publish rules to avoid **double counting value**.

### 5.4. Do not turn every dependency into an excuse to stall

When spotting a dependency, ask if the team can:

- Agree on a minimal interface to develop in parallel.
- Reorder tests to validate the riskiest part first.
- Use properly anonymized/synthetic data for early testing.
- Reduce item size instead of waiting for a complete system.

If a dependency sits outside team control, expose the risk and coordinator. **Waiting should not automatically trigger starting lots of extra work**, which bloats WIP and cycle time.

## 6. What is Cost of Delay?

### 6.1. Definition

**Cost of Delay (CoD)** is the **economic value lost or cost incurred by delaying delivery of an outcome** compared to an earlier date. It shifts the question from “which item is important?” to “what does each extra week of delay cost us?”

CoD can include:

- Missed revenue or conversion opportunities.
- Ongoing manual handling or customer support costs.
- Customer churn risk and declining satisfaction.
- Losses from unresolved bugs, incidents, or risks.
- Blocked value of other dependent features waiting to be unlocked.
- Damage from missing an event, business season, or deadline.

CoD is an **assumption-dependent estimate**, especially regarding user behavior and future opportunities. Do not mistake a two-decimal estimate for verified fact.

### 6.2. Simple calculation example

Suppose a registration bug forces staff into manual work costing an estimated **4 million VND per week**, assuming similar ongoing cost until fixed. If the fix is delayed by **3 weeks**, the estimated direct cost is:

\[
\text{Cost of Delay} \approx 4\ \text{million VND/week}\times 3\ \text{weeks}=12\ \text{million VND}.
\]

The **12 million VND** figure reflects only the manual cost assumption in this example. It excludes satisfaction, churn, severe incidents, build effort, and benefits achievable from other work. If weekly cost varies over time, estimate by period or use an appropriate model.

If doing item A this week delays item B by one week, weigh the **marginal cost of delay** of B during that week rather than only total long-term benefit.

### 6.3. Cost of Delay is not always linear

| Curve Pattern | Characteristics | Example |
| --- | --- | --- |
| **Nearly linear** | Each unit of delay incurs relatively steady loss over a window. | Weekly staff cost to fix errors manually. |
| **Fixed deadline** | Little impact before the cutoff; heavy damage past the deadline. | Feature required for an event or compliance date. |
| **Decaying opportunity** | Value drops as a market window closes or competitors move. | Back-to-school promo only matters during enrollment. |
| **Accumulating / non-linear risk** | Hazard grows sharply with scale, load, or affected users. | Unpatched security vulnerability or data-loss bug. |
| **Near zero for a period** | Short delay loses little current value. | Rarely used report before sufficient data exists. |

For hard deadlines or severe incidents, follow risk governance policies first. Never use a simple CoD calculation to rationalize skipping required controls.

### 6.4. Estimating when reliable monetary figures are unavailable

Teams can start with **value ranges** or **relative tiers**:

1. State the outcome and who is affected when work is delayed.
2. Pick a comparison timeframe (a week, month, or up to a milestone).
3. List supporting evidence: support tickets, production bugs, active sessions, actual revenue, staff hours.
4. Estimate low/medium/high ranges or relative levels.
5. Record assumptions and confidence; update as new data arrives.

**Never add metrics with incompatible units** such as “8 satisfaction points + 3 million VND + 5 story points” and present the sum as an economic figure. If using conventional points, label them clearly as **discussion scores**, not currency or measured loss.

## 7. Techniques to support backlog ordering

The techniques below only help **structure conversation**. The Product Owner, team, and stakeholders still must examine risks, dependencies, deadlines, learning value, and product goals.

### 7.1. Value–Effort ordering

A simple matrix:

| Expected Value | Low Effort / Cost | High Effort / Cost |
| --- | --- | --- |
| **High** | Usually review early, if unblocked and free of special risks. | Consider slicing or running an uncertainty-reducing spike. |
| **Low** | Can be done with clear rationale if it doesn't displace more important work. | Usually defer or drop, unless mandatory/strategic enabler. |

Easy to use, yet ignores **time sensitivity** and **dependencies**, making it suitable only as an initial filter.

### 7.2. Weighted Shortest Job First (WSJF)

**WSJF** prioritizes based on **relative cost of delay compared to job size**:

\[
\text{WSJF}=\frac{\text{Cost of Delay}}{\text{Job Size}}.
\]

One implementation used in frameworks such as SAFe estimates Cost of Delay via three components—**User/Business Value**, **Time Criticality**, and **Risk Reduction / Opportunity Enablement**—using **relative points**, divided by relative **Job Size**. Recognize this as **a prioritization model built on assumptions and conventions**, not an exact economic formula or mandatory Agile/Scrum rule.

Notes:

- Compare items within the same context and scoring convention.
- Job Size must be non-zero and reflect discussed relative volume/complexity.
- A high-WSJF item can still be blocked by dependencies.
- Account for mandatory work and quality limits before applying the order.
- Do not let a WSJF score excuse ignoring learning potential or under-scored ripple effects.

If CoD is estimated in money/week and size in person-days as in the example below, the quotient is a **unit-bearing comparison ratio**, not automatically “standard SAFe WSJF.” Comparisons are only meaningful when assumptions are reasonably consistent.

### 7.3. RICE, MoSCoW, and other approaches

| Technique | Perspective | Limitations to Remember |
| --- | --- | --- |
| **RICE** | Reach × Impact × Confidence / Effort to compare product opportunities. | Assumptions are easily inflated; does not fully capture dependencies, deadlines, or mandatory duties. |
| **MoSCoW** | Must have, Should have, Could have, Won't have (for now) to negotiate scope. | If everything is marked “Must,” it loses utility; requires clear scope boundaries. |
| **WSJF** | Relative CoD / job size, highlighting the cost of waiting. | Scores depend on estimation; does not automatically resolve dependency chains. |
| **Value–Effort Matrix** | Compares value and effort on two axes. | Simple, yet easily overlooks timelines, risks, and hard constraints. |

Do not apply every technique at once to simulate precision. Choose a method **just complex enough for sound decisions** and validate effectiveness via post-delivery results.

## 8. Realistic scenario: ordering a backlog for an online learning platform

The team is building course registration and management capabilities. All items have valid reasons, yet capacity only allows handling a subset in the next cycle.

### 8.1. Goals and constraints

**Current product goal:** learners independently complete registration and manage their seats reliably, reducing errors and support effort.

**Constraints:** do not expose personal data, do not confirm registrations past capacity, Increments must meet the Definition of Done. If an active incident occurs, the team follows incident response procedures before regular work ordering.

The **hypothetical estimates** below are for practicing reasoning. CoD reflects only assumed economic impact in million VND/week and size is estimated person-days; data is **not from a real product**.

| ID | Work Item | Estimated CoD (M VND/week) | Size (person-days) | CoD / Size | Dependencies |
| --- | --- | ---: | ---: | ---: | --- |
| **A** | Fix duplicate registration bug | 12 | 3 | 4.00 | None |
| **B** | Complete learner permission API | 5 | 4 | 1.25 | None; needed before C |
| **C** | Allow learner self-cancellation | 10 | 5 | 2.00 | Needs B |
| **D** | Add topic filter for courses | 4 | 2 | 2.00 | None |
| **F** | Experiment improving new-learner onboarding step | 3 | 1 | 3.00 | None |

Example calculation:

\[
\text{Ratio for A}=\frac{12}{3}=4,\qquad
\text{Ratio for C}=\frac{10}{5}=2.
\]

Ordering purely by ratio gives roughly **A → F → C/D → B** (C and D tied). However, **C cannot finish before B** under the stated assumptions. Hence that is **not yet a valid execution plan**.

Suppose there is also item **E — Fix data access permission vulnerability**, assessed as severe and requiring action under security policy. The team must verify severity, deploy proper remediation, and allocate necessary capacity per mandatory procedure. **Do not place E into a hypothetical CoD table and let a low score cause it to be ignored.**

### 8.2. From score order to feasible plan

After addressing urgent obligations, the team can discuss:

1. **A** has high assumed CoD, small size, and protects the primary registration flow; it is a strong candidate for early action.
2. **F** has a high ratio, yet its value is still a hypothesis; a small prototype can gather feedback at low effort.
3. **C** brings substantial benefit yet requires **B**; do not compare B and C simply as isolated items. Examine combined value, size, delivery timing, and whether B can be split.
4. **D** is independent and relatively small; it can be delivered quickly when supporting the product goal or using available capacity.
5. Weak CoD or size assumptions should be updated after consulting engineering, users, and the product owner.

An **illustrative plan**, after checking capacity and context, is doing A, running experiment F, preparing a minimal slice of B, then completing C; D can be scheduled when appropriate. This is **not the only right order**: if filter D is urgently needed before enrollment season while C lacks demand evidence, the team may prioritize D.

### 8.3. Evaluating the full dependency chain

If B has low direct value yet **unlocks C and other items**, B's standalone score understates its utility.

~~~mermaid
flowchart LR
    A["A: Fix duplicate registration"] --> G["Reliable registration flow"]
    B["B: Permission API"] --> C["C: Self-cancellation"]
    C --> H["Reduced support workload"]
    F["F: Onboarding experiment"] --> I["Learn from new learner behavior"]
    D["D: Filter"] --> J["Find suitable courses"]
~~~

The question is not only “what is B's score?” but also:

- If we drop B, what downstream value is lost or delayed?
- Can we build a **minimal version of B** serving only C?
- Can we start UI/design work on C while waiting for B without creating useless WIP?
- Do we need to lock down the API contract before teams develop in parallel?

Prioritization **evaluates what to invest in**; execution planning **tests what can actually be delivered**. Both steps must be connected.

### 8.4. What happens when evidence changes?

After the experiment, the team finds F does not improve initial learner completion as hoped. They can deprioritize expanding F instead of continuing just because it once had a good ratio.

Once bug A is fixed and support tickets drop sharply, A's cost of delay no longer justifies similar items without fresh evidence.

If approaching enrollment season gives D a narrow value window, D's **time criticality** shifts, and the backlog must be reordered. That is the essence of adaptive prioritization: **decisions based on new information, not defending an old order at all costs**.

## 9. A practical process for ordering a backlog

### Step 1 — Align on goals and non-negotiable conditions

State the Product Goal or period objective. Identify:

- What outcome do users need?
- What criteria verify success?
- Which security, legal, quality, and operational obligations are mandatory?
- What real deadlines, incidents, or major dependencies exist?

Consistent ordering is impossible if each party is optimizing a different goal.

### Step 2 — Clarify each item just enough to compare

For items likely to be executed soon, capture:

- Beneficiary, problem, and expected value.
- Behavioral examples or verifiable outcomes.
- Risks of doing/not doing, confidence in assumptions.
- Cost of delay or urgency signals, if any.
- Relative size/effort, dependencies, and stakeholders.
- A smaller slice if the item is too big.

Distant items can stay at the idea level; there is no need to specify every acceptance criterion immediately.

### Step 3 — Surface and handle mandatory or urgent items

Flag incident response, security controls, compliance duties, and deadlines with real consequences. Decide actions via proper procedures before applying regular scoring models.

This does not mean **everything labeled “urgent” gets top priority**. Require impact evidence and confirmation from authorized decision-makers.

### Step 4 — Compare remaining opportunities by value, risk, CoD, and size

Use a simple discussion table:

| Question | Supporting Data |
| --- | --- |
| Which item creates/protects value most clearly? | Outcome metrics, user feedback, revenue/cost, defects. |
| Which item is accumulating Cost of Delay? | Wait time, seasonal window loss, weekly support cost. |
| Which item reduces major risk or uncertainty? | Severity, bug evidence, spikes, tests, safety reviews. |
| Which item unblocks others? | Dependency map, integration contracts, critical path. |
| Is there a smaller slice for early delivery? | User journey analysis, MVP/experiment options, team estimates. |

If using RICE/WSJF, publish scoring rules and assumptions; **do not turn a formula into the decision-maker**.

### Step 5 — Check execution order against capacity and workflow

A well-ordered backlog is not yet an execution schedule. Developers must inspect:

- Actual capacity, needed skills, and collaboration bandwidth.
- Whether dependencies can be resolved or need unblocking plans.
- Active work in progress, WIP limits, and context-switching impacts.
- Testing, integration, release, and Definition of Done.
- Risks of running too many parallel items or integrating too late.

Avoid pulling multiple “top priority” items simultaneously without capacity to finish them. **One Done, usable increment generates better feedback than many newly started items.**

### Step 6 — Deliver, measure outcomes, and reorder

After delivering an Increment or completing an experiment:

1. Verify the software meets acceptance criteria and DoD.
2. Measure appropriate usage/business outcomes and quality.
3. Re-examine assumptions about value, delivery time, risk, and dependencies.
4. Update the backlog: add, split, reorder, defer, or drop ideas.
5. Briefly record key decisions and stakeholder impacts.

Good prioritization is a **continuous learning process**, not a one-time scoring exercise kept unchanged all quarter.

## 10. How Scrum and Kanban apply prioritization differently

### 10.1. In Scrum: Product Backlog and Sprint Goal

In Scrum, the Product Owner is accountable for **ordering** the Product Backlog. Developers contribute insight on size, engineering, dependencies, risks, and feasibility; users and stakeholders provide value context.

**Backlog refinement** helps break down and clarify upcoming Product Backlog Items. In **Sprint Planning**, the Scrum Team agrees on a Sprint Goal; Developers select and plan items fitting that goal within expected capacity. During the Sprint, the team inspects and adapts to new information.

Key distinctions:

- **Product Backlog order** shows how product-improvement opportunities are currently prioritized.
- **Sprint Goal** states the shared objective the Sprint aims toward.
- **Sprint Backlog** is the plan owned and updated by Developers to reach the Sprint Goal.
- **Definition of Done** is the quality standard an Increment must meet; never lower quality to make progress look better.

Do not automatically pull the highest-scoring items into a Sprint if they do not cohere around a Sprint Goal or cannot be completed. When new facts emerge, scope can be clarified and renegotiated with the Product Owner, yet should not change in ways that jeopardize the Sprint Goal.

### 10.2. In Kanban: prioritization tied to pull policies and WIP

Kanban emphasizes **visualizing workflow, actively managing work in progress, managing flow, and continuous improvement**. A team can keep an ordered queue before a “Ready” column and use a **pull** policy to take work as capacity opens.

Example simple policy:

| Stage | Rule |
| --- | --- |
| **Intake** | Record goal, beneficiary, and impact; separate ideas from real incidents. |
| **Ordering** | Review value, time criticality, risk, dependencies, and size. |
| **Ready** | Item is clear enough for the team, with acceptance conditions and key dependencies identified. |
| **Start** | Pull new work only when capacity exists, honoring WIP policies. |
| **Blocked** | Display blocker, coordinator, and resolution plan; do not hide item age. |
| **Done** | Meets quality standards; collect feedback to update subsequent ordering. |

Kanban does not require Sprints, yet teams still need a cadence to review the backlog, dependencies, and results. An “urgent” item should not act as a free pass to break every WIP limit; exceptions need clear definitions and observed impact.

### 10.3. XP and technical quality protect prioritized value

**Extreme Programming (XP)** practices such as continuous integration, automated testing, refactoring, and close collaboration with domain experts turn prioritized backlog items into reliable Increments.

For example, if the team prioritizes fixing duplicate registrations, concurrency tests, integration checks, and controlled refactoring may be needed to fix the root cause. Do not cut them just because high-value items are waiting; **software below quality standards does not create sustainable value**.

## 11. Tough calls: high value alongside high risk, cost, and dependencies

### 11.1. Large, high-value work

If self-cancellation offers huge benefit yet spans many components, the choice is not just “build all” or “defer all.” Look for vertical slices:

1. Allow learners to cancel under one simple agreed condition.
2. Log state change history.
3. Expand cancellation deadline rules.
4. Add notifications or exception flows after gathering feedback.

Each slice must meet quality standards and work within its stated scope. Do not split work into “database week 1, API week 2, UI week 3” and call unintegrated pieces a valuable Increment.

### 11.2. Cheap items with low impact

A one-hour item does not automatically belong ahead of an important waiting item. “Picking all the easy tasks” can inflate apparent throughput while core problems persist.

Spare capacity can handle small items when a dependency temporarily blocks primary work, while balancing **context switching, WIP, and current goals**.

### 11.3. Necessary work whose value is hard to see

Security upgrades, recovery readiness, or pipeline fixes may have no button users click directly. Reframe “upgrade library” into **protective outcomes** like reducing vulnerability exposure, removing end-of-life dependencies, or cutting failed deployments.

Such items should have clear verification criteria, not vague promises like “will make everything faster” that cannot be evaluated.

### 11.4. Influential stakeholders requesting an item

The source of a request is useful context, yet **a requester's job title is not automatically a value criterion**. Ask: which goal is affected, which users benefit, what loss occurs if delayed, and what work does this displace?

At the same time, respect authorized decisions under organizational policy. Transparency prevents conflicts caused by stakeholders assuming every request is a commitment.

## 12. Measuring whether prioritization works

A neat scoring spreadsheet does not guarantee the backlog is ordered well. After execution, measure **real value and delivery flow quality**:

| Signal | Purpose | Cautions |
| --- | --- | --- |
| **Outcome metrics** | Check whether changes delivered user/organizational benefit. | Pick goal-aligned metrics; avoid jumping to causal conclusions. |
| **Lead time** | Track time from an agreed request point to agreed completion/delivery. | Start/end points must be standardized and published. |
| **Cycle time** | Time from active start to completion. | Compare similar work types; examine distributions and outliers. |
| **Throughput** | Items completed per period. | High counts do not prove high value; sensitive to slicing size. |
| **WIP / work item age** | Surface unfinished work and aging stalled items. | Use to spot bottlenecks, not blame individuals. |
| **Quality** | Post-release defects, recovery time, deployment failures. | Never trade quality to game priority scores or throughput. |
| **Actual vs. assumed CoD** | Check whether delay-loss estimates were realistic. | Many benefits are hard to monetize and face external factors. |
| **Time to learn** | Time from hypothesis to feedback good enough for a decision. | Fast tests still require right audiences and clean data. |

**Example:** A team prioritizes course filters believing they boost conversion, yet enrollment rates do not improve after release. They should inspect experiment design, target users, and value assumptions, then update the backlog. Continuing to invest just because “it scored high earlier” contradicts Agile thinking.

### 12.1. Do not turn scores into individual KPIs

Story points, ticket counts, and WSJF/RICE scores are not measures of personal productivity. Evaluating staff on completed points encourages artificial splitting or cherry-picking easy tasks, distorting decision-making.

Use data to ask questions like “why is the team waiting so long for APIs?”, “which item is blocking major value?”, and “what outcome showed our last priority call worked?”

## 13. Anti-patterns in backlog ordering

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| **Loudest voice wins** | Backlog swings erratically, product goal blurs. | Publish criteria for value, risk, CoD, and decision authority. |
| **Everything is “P0” or “Must have”** | No way to distinguish urgency. | Define priority levels and required evidence for urgent work. |
| **Pick only easy items or high ratios** | Misses dependencies, major risks, and long-term value. | Inspect dependency chains and mandatory constraints before planning. |
| **Treat scores as absolute precision** | Debates over decimals while ignoring assumptions and context. | Use ranges, confidence levels, and explicit evidence. |
| **Double-count value across enablers and features** | Inflates the benefit of a chain of work. | Review direct vs. unlocking value without counting twice. |
| **Blindly follow unverified deadlines** | More critical work gets crowded out. | Ask who set the date and the real consequence of missing it. |
| **Never update backlog after feedback** | Keeps investing in disproven assumptions. | Regularly review outcomes, risks, CoD, and dependencies. |
| **Ignore maintenance and testing** | Increments become hard to release, quality decays. | Include technical risks and DoD conditions in planning. |
| **Start too many top priorities at once** | High WIP, slow feedback, few Done items. | Limit WIP and focus on finishing valuable slices. |
| **Never explain why a request was deferred** | Stakeholders assume it was forgotten or quietly committed. | Record decisions, review triggers, and trade-offs. |

## 14. Practice exercises

### Exercise 1 — Calculate and critique a CoD / size order

A team has three independent items with **illustrative figures**:

| Item | CoD (M VND/week) | Size (person-days) |
| --- | ---: | ---: |
| X — Reduce manual support | 9 | 3 |
| Y — Improve search | 8 | 4 |
| Z — Fix error alerts | 6 | 2 |

1. Compute the CoD / size ratio for each item.
2. Based purely on the ratio, what is the priority order?
3. What might cause the team to pick a different order?

**Suggested solution:** X = 9/3 = **3**, Y = 8/4 = **2**, Z = 6/2 = **3**. By ratio, **X and Z tie**, followed by Y. Consider time criticality, risk, learning value, constraints, and dependencies. If alert Z is needed to catch severe outages, it may come first despite tying X; if X's CoD data is unreliable, the team needs further validation.

### Exercise 2 — Handling dependencies

The team wants to deliver **T — Learner self-rescheduling**, yet T depends on **P — Reschedule permission API**. Another proposal **R — Topic filter** is independent and fast to complete.

Answer:

1. Why can't you just compare T's score against R's?
2. What small slice of P could unblock T?
3. Who must the team coordinate with to confirm rescheduling rules?
4. While waiting on P, what should you do to avoid unnecessary WIP?
5. What evidence shows T meets the DoD?

**Hint:** Examine the P → T chain and parallel development via an API contract; confirm rules with the Product Owner/business owner; limit independent work and complete integration tests before calling Done.

### Exercise 3 — Estimating Cost of Delay with a deadline

An organization must update data exports to comply with a regulation taking effect on a fixed date. A manager suggests scoring it **“2 user value points because few users click export.”**

Explain:

1. Why does this scoring miss something critical?
2. Which obligations, consequences, and dates must be clarified?
3. By what constraints should the item be prioritized and verified?
4. If splittable, what must ship before the deadline?

**Hint:** Compliance can be a mandatory constraint with severe penalties at the deadline. Verify applicable rules, approvals, and data standards, then plan delivery of a minimum compliant, quality-verified capability ahead of the cutoff.

### Exercise 4 — Making decisions in a backlog refinement session

Select four to six items from a product you know. For each item, write:

- Beneficiary and expected outcome.
- Risk level or unvalidated assumptions.
- Key dependencies and decision owner.
- Urgency signals or Cost of Delay.
- Relative size and a feasible small slice.
- Decision: do early, experiment first, split, defer, or drop.

Then compare the order when **assumptions change**—for instance, a dependent API slips by a month or an item approaches a real deadline. The goal is **explaining decisions clearly**, not producing an unarguable set of numbers.

## 15. Pre-ordering checklist

- [ ] Product Goal and target user outcomes are clear.
- [ ] Near-term items describe value and appropriate verification methods.
- [ ] Security, quality, operational risks, and major uncertainties are assessed.
- [ ] Real deadlines, mandatory obligations, and incident handling are checked.
- [ ] Dependencies, owners, and small-slicing options are identified.
- [ ] Cost of delay or waiting value loss is examined with explicit assumptions.
- [ ] If using scores, everyone understands conventions, data sources, and formula limits.
- [ ] Execution order aligns with capacity, WIP, and integration/testing capability.
- [ ] Decisions to defer, replace, or drop items are communicated transparently.
- [ ] Review points exist after feedback and real data.

A checklist supports conversation; it does not replace professional judgment. For urgent incidents or mandatory obligations, apply the appropriate procedure before normal work ordering.

## 16. Key takeaways

**Value** shows what is worth pursuing. **Risk** shows what needs early protection or verification. **Dependencies** show what order is executable and which work unlocks other value. **Cost of Delay** shows what waiting costs. Combining them with size, capacity, and quality standards enables purposeful backlog ordering.

Agile does not mandate a fixed prioritization formula. What matters is **explaining trade-offs, picking a deliverable slice of value, getting early feedback, and reordering as evidence changes**.

### Key terms

| Term | Brief Meaning |
| --- | --- |
| **Backlog** | List of work, opportunities, and needs considered to create or protect value. |
| **Product Backlog** | Emergent, ordered list of what is needed to improve the product in Scrum. |
| **Ordering / prioritization** | Deciding relative work sequence based on goals and trade-offs. |
| **Value / outcome** | Meaningful benefit or change for users, the organization, or stakeholders. |
| **Risk** | Possibility that uncertainty affects goals; requires examining likelihood and impact. |
| **Dependency** | Relationship requiring another condition, output, or decision before starting or finishing. |
| **Enabler** | Work that supports, reduces risk, or unlocks other value-creating capabilities. |
| **Cost of Delay (CoD)** | Value lost or cost incurred by delaying an outcome. |
| **WSJF** | Method comparing relative Cost of Delay to job size. |
| **Job Size** | Relative scale/effort needed to finish an item in a prioritization model. |
| **Backlog refinement** | Ongoing activity of clarifying, splitting, and updating understanding of Product Backlog Items. |
| **Definition of Done (DoD)** | Shared quality standard defining when an Increment is complete. |
| **Increment** | Concrete, integrated, usable stepping stone toward the Product Goal meeting DoD. |
| **WIP** | Number of items started but not yet finished. |
| **Lead time / cycle time** | Two ways to measure waiting/delivery time and active processing time between clearly defined start and end points. |
