# Responding to Change over Following a Plan

> **Chapter:** Agile Values  
> **Module:** AGILE_DEVELOPMENT — adaptive software development through early feedback, incremental delivery, and continuous improvement.

In software development, plans are usually created when the team **knows the least** about user behavior, technical complexity, and operational conditions. After building a slice of the product, testing, and receiving feedback, the team learns new things that may render the initial plan unsuitable. If the team insists on completing the exact locked feature list, it may deliver on schedule while solving the wrong problem.

The fourth value in the **Agile Manifesto** is:

> **Responding to change over following a plan.**  
> Prioritizing **responding to change** over **following a plan**.

The Manifesto also states clearly that the right side still has value. Therefore, Agile **does not demand abandoning planning**, nor does it encourage changing direction whenever a new opinion appears. Teams need goals and plans clear enough to coordinate, while proactively adjusting execution when reliable evidence emerges.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain why the ability to respond to change is a core Agile value.
2. Distinguish between goals, assumptions, plans, work scope, and mandatory constraints.
3. Evaluate a change based on expected value, evidence, cost, risk, and impact on work in progress.
4. Apply the Product Backlog and Sprint Goal in Scrum, WIP limits in Kanban, and XP engineering practices for controlled adaptation.
5. Design a feedback loop from need discovery to software delivery, operations, and priority adjustment.

## 2. Understanding Both Sides of the Agile Value

### 2.1. Planning Remains Important

Plans help answer: what outcome the team wants to achieve; which work should come first; what dependencies exist; how much time, staffing, and budget are required; who needs to coordinate; and what could cause risks. A good plan creates transparency and gives stakeholders a basis for aligning expectations.

However, a plan is a **forecast based on information at a single point in time**. In high-uncertainty products, several initial assumptions will almost certainly need re-examination:

- Do real users behave the way the team predicted?
- Does the requested feature solve the right problem?
- Can the current API, data, and architecture support the chosen design?
- Will partners, regulations, the market, and operational conditions stay constant?
- Does actual time match initial estimates?

When new data invalidates a critical assumption, clinging to every detail of the plan can increase the cost of fixing mistakes later.

### 2.2. Responding to Change Is a Responsible Decision

Responding to change means **detecting a new signal, assessing its impact, and adjusting actions when doing so achieves the goal better or significantly reduces risk**. It is not a reflex to accept every request immediately or change direction constantly just to look flexible.

| Strictly Following a Plan | Proactively Responding to Change |
| --- | --- |
| "The spec is locked, so keep implementing to the end." | "Which assumption was just disproven by real feedback?" |
| Measure success mainly by percentage of planned tasks completed. | Measure by user value delivered, quality, and learning capability. |
| Clarify every feature upfront and resist revisiting them. | Clarify progressively, detailing near-term work first and testing risky assumptions. |
| Accept or reject new requests by reflex. | Compare value, cost, risk, urgency, and alternative options. |
| Treat plan updates as failure. | Treat reasoned, clearly communicated plan updates as the result of learning. |

**Example:** A booking app plans to build a location filter first. After a trial run, the team sees many users failing at the time-slot confirmation step and risking duplicate bookings. The team should consider prioritizing confirmation clarity and booking data protection first; finishing the location filter on schedule means little if the core capability is unreliable.

Conversely, if someone suggests redesigning the entire UI just because they prefer another color, with no impact data while the team is resolving a severe bug, reacting with "Agile means changing right away" is also wrong.

### 2.3. Goals, Plans, and Constraints Differ

| Element | Question | Reasonable Degree of Change |
| --- | --- | --- |
| **Product Goal / desired outcome** | What benefit must the product create for users and the organization? | Relatively stable to provide direction; revisit when strategy or foundational evidence shifts. |
| **Assumptions** | What does the team believe without full verification yet? | Proactively test and update as evidence arrives. |
| **Solution and scope** | Which features, designs, or workflows will we try? | Can be split, reordered, replaced, or dropped by priority. |
| **Execution plan** | When will it happen, who does it depend on, and how will it be delivered? | A forecast to update when new information emerges. |
| **Quality standards** | What conditions must an Increment meet to be used safely? | Never arbitrarily lowered to meet a date; changing standards requires valid rationale and authority. |
| **Obligations and limits** | Legal, security, contractual, budget, fixed deadlines? | Must be respected or explicitly renegotiated with authorized parties, never silently bypassed. |

A helpful mnemonic is **stay clear on the problem to solve, stay flexible on how to solve it**. Yet even the goal itself is not absolutely immutable if real needs and context genuinely shift.

## 3. Why Does Change Happen Frequently?

### 3.1. Uncertainty About Needs

Users might ask to "add ten filters" when the real problem is "cannot find suitable items." Interviews, usability observations, usage data, and prototypes help the team separate proposed solutions from real needs.

### 3.2. Technical Uncertainty

A seemingly simple integration may hit API limits, performance bottlenecks, permission issues, or data migration hurdles. Small technical spikes, early integration, and testing help uncover these risks early instead of waiting until project end.

### 3.3. Environmental Shifts

A partner may deprecate an API version; data privacy regulations may change; operational support demand may spike; a new user segment may emerge. These cases carry different urgency levels and must be evaluated individually.

### 3.4. Knowledge Grows with Every Delivery

Teams rarely hold enough evidence from the start. A prototype shows how users understand the interface; an integrated slice exposes technical limits; a live release reveals real effectiveness and operational incidents. Thus, incremental delivery is a **learning mechanism**, not merely a way to split progress.

~~~mermaid
flowchart LR
    A["Assumptions and goal"] --> B["Small slice / experiment"]
    B --> C["Appropriate testing and release"]
    C --> D["Feedback, data, incidents"]
    D --> E{"Are assumptions still valid?"}
    E -->|Yes| F["Continue and refine plan"]
    E -->|No / unclear| G["Revisit approach and priorities"]
    F --> B
    G --> B
~~~

Feedback loops limit the **cost of heading in the wrong direction**. Not every uncertainty requires an expensive experiment: verification effort should be proportional to the consequence of error, cost of change, and reversibility of the decision.

## 4. Flexible Planning Across Multiple Horizons

Overly detailed long-term plans can create an illusion of certainty. A sensible approach is multi-horizon planning, adding detail only as execution nears:

| Horizon | What to Clarify | When to Adapt |
| --- | --- | --- |
| **Strategy / Product Goal** | Users, problems, expected value, and boundaries. | When strategic evidence or business conditions shift significantly. |
| **Outcome-oriented Roadmap** | Priority problems or outcomes by phase; dependency milestones. | When needs, risk levels, or delivery capacity change. |
| **Product Backlog** | Options that create value or reduce risk; priority order. | Regularly, through discovery and post-delivery feedback. |
| **Short-term / Sprint Plan** | Specific goal and nearest execution approach. | As the team learns more, within goal and collaboration rules. |
| **Daily Plan** | Active work, blockers, and coordination. | Whenever new info arrives from testing, integration, or users. |

This approach is often called **rolling-wave planning**: near-term plans are more detailed, while distant plans stay at the level of goals, assumptions, and forecasts. There is no need to specify exact tasks months ahead while key information is still missing.

### 4.1. Make Implicit Assumptions Testable

If a team writes "integrate payment system A in two weeks," they may be implicitly assuming:

- API A provides all required data fields.
- Sandbox environment and credentials are ready.
- Transaction and security rules are understood accurately.
- Users need integration A ahead of other alternatives.
- The work can be tested and operated within the estimated timeframe.

Writing down key assumptions shows the team **which signals require adjusting the plan**. If the API cannot support a core case, changing the implementation approach is the responsible move.

### 4.2. Conflicts Cannot Be Solved by Silently Dropping Quality

When deadlines, budgets, and scope are all constrained, change requires explicit choices: reduce scope, reorder items, negotiate timing, or increase capacity if feasible. Never hide risk by skipping tests, dropping post-release monitoring, or relying on sustained overtime.

## 5. A Six-Step Process for Handling Proposed Changes

### Step 1 — Identify the Signal and Root Problem

Do not start with "let's add this button." Ask: **Who is facing what problem, in what situation, and with what consequence?** Did the signal come from usage observation, product analytics, incident reports, customers, partners, or new regulations?

For instance, "customers click Book twice on slow networks" describes a concrete phenomenon better than "need to redesign the screen."

### Step 2 — Check Evidence and Urgency

Not all signals carry the same priority:

| Change Type | Example | Typical Appropriate Response |
| --- | --- | --- |
| **Urgent incident** | Data loss, service outage, vulnerability actively impacting users. | Prioritize mitigation and damage control per policy; communicate impact on other work. |
| **Time-bound mandatory obligation** | Legacy API deprecation date; legal compliance deadline. | Verify scope, deadline, risks, and dependencies; schedule appropriately. |
| **Evidence-backed product opportunity** | Users repeatedly drop off at the same step; recurring feedback across sources. | Assess priority, test a small solution, and measure outcomes. |
| **Weakly evidenced idea** | One individual's suggestion; unverified trend. | Record hypothesis, explore further, or defer until timing fits. |

A small observation sample can expose usability issues yet is insufficient to accurately estimate prevalence across all users. Separate **what was observed** from **what is inferred** before making major scope changes.

### Step 3 — Weigh Benefits Against Costs and Risks

For each option, examine:

1. **Value:** Which outcome does the change serve, and for which users?
2. **Evidence:** What supports or contradicts the hypothesis?
3. **Cost:** Development, testing, integration, support, and maintenance.
4. **Disruption:** How much work in progress (WIP) and context switching will occur if changed immediately?
5. **Risk:** Security, data integrity, correctness, reliability, accessibility.
6. **Cost of delay:** If we wait a week or until the next Sprint, what is lost?
7. **Reversibility:** Can we run a limited trial and roll back quickly?

You do not need to force every factor into pseudo-precise scores. For low-risk changes, a short discussion backed by evidence may suffice. For hard-to-reverse or high-regulatory-impact changes, deeper analysis and authorized sign-off are needed.

### Step 4 — Decide and Update the Plan Transparently

Valid outcomes include: **do now**, **move to top of backlog for next cycle**, **experiment first**, **defer**, or **do not do**. Briefly record the rationale, owner, and review date.

If changing the plan, explicitly show **what will be deferred or dropped**, along with effects on timelines, budgets, risks, and dependent teams. Simply adding work without reducing WIP or updating forecasts makes everything less reliable.

### Step 5 — Deliver Small Slices and Protect Quality

Break the change into verifiable slices, define acceptance criteria, write required tests, integrate early, and monitor after deployment. Depending on risk, use feature flags, limited rollouts, canary releases, rollback plans, or roll-forward strategies.

### Step 6 — Measure and Learn from Real Outcomes

Measure **primary outcomes** alongside **guardrail metrics**. For example, if signup completion rises while fraudulent accounts also rise, the improvement cannot be declared a success. After reviewing results, the team continues, adjusts, or stops the hypothesis.

~~~mermaid
flowchart TD
    A["New signal"] --> B["Identify problem and evidence source"]
    B --> C{"Urgent / mandatory obligation?"}
    C -->|Yes| D["Prioritize per incident or compliance policy"]
    C -->|No| E["Evaluate value, cost, WIP, and risk"]
    E --> F{"Sufficient basis to change?"}
    F -->|Not yet| G["Explore further / defer / decline"]
    F -->|Yes| H["Decide and update backlog"]
    D --> I["Execute with quality standards"]
    H --> I
    I --> J["Measure outcomes and feedback"]
    J --> B
~~~

A concise decision-record template you can use immediately:

~~~text
New signal      : Users drop off at the phone verification step.
Evidence        : Funnel data + observation; need to verify impact scale.
Goal            : Increase valid registration completion rate.
Options         : Keep as is / simplify / limited experiment.
Switching cost  : Defer low-value item, add verification tests.
Guardrail metrics: Fraud rate, registration errors, personal data protection.
Decision        : Test prototype before altering release backlog.
Decision-maker  : ...
Review date     : ...
~~~

## 6. Scrum: Adapting While Protecting the Sprint Goal

Scrum helps teams inspect and adapt Sprint by Sprint. The **Product Owner** is accountable for maximizing product value and managing the Product Backlog effectively. The backlog is an ordered list of work updated as the team learns—not a commitment to finish every item in its old order.

### 6.1. Product Goal and Sprint Goal Give Direction to Change

The **Product Goal** is the long-term objective for the Scrum Team; the **Sprint Goal** creates a shared purpose for the Sprint. According to the Scrum Guide 2020, during a Sprint:

- No changes are made that would **endanger the Sprint Goal**.
- **Quality does not decrease**.
- The Product Backlog is refined as needed.
- Scope may be clarified and renegotiated with the Product Owner as more is learned.

Therefore, "having selected ten stories means we must finish all ten under any circumstances" is not a Scrum rule. Developers create the Sprint Backlog and adapt their execution plan as new understanding emerges while staying focused on achieving the Sprint Goal.

**Example:** The Sprint Goal is "customers can book a valid appointment." The team discovers that when two people book the same time, duplicate appointments can occur. Prioritizing concurrent transaction handling and testing this scenario directly serves quality and the Sprint Goal. An unrelated request to add a color filter can wait in the Product Backlog.

If the Sprint Goal truly becomes obsolete, **only the Product Owner has authority to cancel the Sprint** per the Scrum Guide. Canceling a Sprint is not a routine reaction to every incoming request.

### 6.2. Scrum Events Support Updating Decisions

| Event | Contribution to Adaptability |
| --- | --- |
| **Sprint Planning** | Select the Sprint Goal and forecast an execution plan based on current information. |
| **Daily Scrum** | Developers inspect progress toward the Sprint Goal and adapt the daily plan. |
| **Sprint Review** | Inspect the Increment and new context with stakeholders to adapt the Product Backlog. |
| **Sprint Retrospective** | Review effectiveness, quality, and collaboration to improve the work system. |

The Sprint Review is not merely a demo or status report. Neither is the Retrospective meant to blame whoever estimated poorly; what matters is learning how to forecast, coordinate, and protect quality better.

## 7. Kanban: Responding to New Priorities While Preserving Flow

Kanban shines when work arrives continuously, such as maintenance requests, operational support, and small feature items. **Visualizing flow**, making **process policies** explicit, and limiting **work in progress (WIP)** expose the cost of changing priorities.

~~~text
Prioritized -> Ready -> In Progress [WIP: 3] -> Review [WIP: 2] -> Done
                             |                     |
                          Blocked?              Queueing?
~~~

The WIP limits in the example are purely illustrative. Actual numbers must be tuned to team capacity and the nature of work. If the Review column is full, starting even more new work increases queues and stretches completion times.

When a new request arrives:

1. Determine urgency using an explicit policy.
2. Check current WIP, nearly finished items, and bottlenecks.
3. If normal, place it in the prioritized queue and pull when capacity opens.
4. If genuinely urgent, apply the expedite policy and make visible what gets paused.
5. Use **cycle time**, **throughput**, WIP, and blocked-item counts to verify whether the policy works.

**Cycle time** is the elapsed time from when a work item begins active processing until completion per the agreed definition; **lead time** can be measured from request intake to final delivery. When measurement points or item slicing methods change, metrics should not be compared directly.

Some teams use **classes of service** to distinguish expedite items, fixed-date items, and standard items. This organizes policy by context; avoid labeling every request "urgent," as doing so neutralizes WIP limits.

**Effective responsiveness sometimes means not starting immediately**: finishing nearly complete high-value work can deliver value sooner than opening three more items.

## 8. XP: Technical Capability Enables Changing Direction at Reasonable Cost

A sound product decision to pivot can still be slow and risky if code is hard to modify or lacks tests. **Extreme Programming (XP)** provides practices that lower the cost and risk of change:

| Practice | Benefit When Requirements Change |
| --- | --- |
| **Test-driven development (TDD)** | Expresses expected behavior through tests, catching regressions when modifying code. |
| **Continuous integration (CI)** | Integrates frequently to surface conflicts and related defects early. |
| **Refactoring** | Improves internal structure without changing external behavior; keeps code readable and modifiable. |
| **Pair programming / code review** | Shares knowledge and tests design assumptions via direct collaboration. |
| **Simple design** | Avoids over-building unproven capabilities, reducing maintenance load when pivoting. |
| **Small steps, sustainable pace** | Limits blast radius of bugs and avoids reliance on prolonged overtime. |

**Example:** To add a new payment method, a system with payment behavior tests, API contract tests, CI, and well-separated responsibilities carries far less risk than one cramming all payment logic into a single untested function.

"Designing for change" does not mean building every imaginable abstraction layer upfront. Teams should design sufficiently for current understanding while maintaining quality so future evolution stays straightforward.

## 9. End-to-End Example: Reprioritizing for a Booking Product

Suppose a team is building a mobile consultation-booking app. For the first six weeks, the planned sequence is:

1. Build the consultation-type selection screen.
2. Add the time-slot browsing and selection flow.
3. Add confirmation emails.
4. Build multi-location filters.

**Goal:** Users book valid appointments quickly, with low drop-off and zero duplicate bookings.

### 9.1. New Information

The team delivers a basic slice and tests it with users. They observe:

- On small screens, the final confirmation button is unclear.
- On slow connections, some users tap the Book button multiple times.
- Many users exit the flow before seeing a result.

These observations suggest a hypothesis that there is an issue at the confirmation step. However, a small observation sample is **not enough** to infer exact impact rates across all users.

### 9.2. Reasoned Decision Changes

| Item | Link to Goal | Illustrative Decision |
| --- | --- | --- |
| Clarify confirmation button and status | Could reduce drop-off | **Prioritize**, test a small change and measure. |
| Prevent duplicate requests from double-booking | Protects correctness | **Must fix** before broader release. |
| Post-booking confirmation email | Useful, yet does not solve the booking-step issue | **Keep in backlog**, revisit ordering. |
| Multi-location filter | No evidence yet of urgent need | **Defer** for further discovery. |

If the team uses Scrum with the Sprint Goal "enable customers to book a valid appointment," fixing double-booking directly serves that goal. Developers and the Product Owner discuss scope impacts rather than automatically accepting every request. If using Kanban, the team checks WIP and defect-handling policies before pulling work.

### 9.3. Deliver Small Slices, Measure Outcomes, Protect Quality

The team updates the design, adds duplicate-submission tests, tests network failures, and performs a limited rollout. Afterward they track:

- **Outcome metrics:** successful booking rate over valid starts, completion time.
- **Guardrail metrics:** duplicate bookings, API error rate, confirmation latency, support tickets.
- **Qualitative feedback:** do users understand the "processing" status and know the next step?

The numbers below are **hypothetical for illustrating analysis**, not empirical results:

| Period | Completion Rate | Failed Booking Request Rate |
| --- | ---: | ---: |
| Before change | 44% | 2.0% |
| After limited release | 52% | 1.4% |

These figures **do not prove causation by themselves**: the team must also consider sampling, traffic-source shifts, seasonality, and telemetry accuracy. To estimate causal impact, an appropriate controlled experiment can be designed. If errors increase or duplicate bookings occur, quality must take priority even if completion rates rise.

### 9.4. What Makes This Example Demonstrate the Agile Value?

The team **kept the goal of creating a reliable booking experience**, yet reordered the backlog when feedback arrived. Deferred items and reasons for plan changes were shared clearly. Changes were shipped as verifiable slices and measured again, rather than accepting requests by gut feel.

## 10. When Should You Not Change the Plan Immediately?

### 10.1. When the Request Lacks Evidence or Connection to the Goal

"Our competitor has a chatbot so we must have one too" is a hypothesis, not proof of value. Before adding features, examine where users actually need help and which solution fits.

### 10.2. When Disruption Outweighs Short-Term Value

An unsubstantiated minor UI tweak can wait if the team is preparing to release a core capability. Constant task-switching increases WIP, context switching, and wait times.

### 10.3. When the Change Threatens Quality or Mandatory Obligations

You cannot skip identity verification or access controls just to reduce clicks. Explore lower-friction designs that still fulfill safety, privacy, and legal requirements.

### 10.4. When Contractual Milestones Require Negotiation

If the customer has specific delivery commitments, changes to scope or deadlines must be communicated and decided by authorized roles. Agile values do not erase customer obligations.

### 10.5. When New Data May Be Noisy

A single-day conversion drop could stem from an ad campaign, user-mix shifts, tracking bugs, or seasonality. Verify context and data reliability before reversing strategy.

## 11. Common Misconceptions

| Misconception | Consequence | Accurate Understanding |
| --- | --- | --- |
| "Agile needs no plan." | Lack of direction; inability to forecast dependencies and resources. | Plan clearly enough and regularly revisit assumptions. |
| "Accept whatever the customer asks right away." | Bloated backlog, unfinished work, lost focus. | Weigh value, risk, and WIP; prioritize responsibly. |
| "Every backlog change is a failure." | Teams hide new info to protect the original plan. | Backlogs evolve as learning grows; explain decision rationale openly. |
| "Nothing may change inside a Sprint." | Ignoring issues needed to achieve the Sprint Goal. | Scrum allows clarifying and renegotiating scope while protecting the Sprint Goal and quality. |
| "Changing fast means skipping tests." | Regression bugs, technical debt, and rising cost of change. | Uphold DoD, testing, integration, and safe releases. |
| "Follow numbers blindly." | Pivoting on random fluctuations or bad data. | Inspect metric definitions, sample, context, and plausible causes. |
| "Not changing the plan isn't Agile." | Unnecessary pivots draining team capacity. | Keep the plan when evidence continues to support it; change when justified. |

## 12. Measuring Adaptability

**How often the plan changes** is not a measure of Agility. A team changing constantly may simply lack direction. More useful metrics reflect **the ability to learn and deliver value under changing conditions**:

| What to Understand | Signals / Metrics | Caution |
| --- | --- | --- |
| Are we solving the right need? | Task completion rate, feature adoption, user feedback. | Combine quantitative and qualitative data; account for external factors. |
| How long from feedback to decision? | Time from problem detection to validation or decision. | Fast does not mean right without supporting evidence. |
| Is work flowing smoothly? | Cycle time, lead time, throughput, WIP, blocked time. | Standardize measurement points; never use raw metrics to rank individuals. |
| Are changes safe? | Regression bugs, error rate, latency, recovery time, SLO attainment. | Balance speed with reliability. |
| Are we learning from outcomes? | Validated hypotheses, feedback-driven backlog updates, re-evaluated process improvements. | Meeting counts or experiment counts alone do not prove value. |

Metrics from **DORA** research can help understand software delivery capability and operational stability. They must be viewed alongside product outcomes. Deploying more frequently does not automatically create more value.

**Story points and velocity**, if used for forecasting, do not directly measure product value or individual productivity. Never compare them across teams to pressure people into taking on extra work when plans change.

## 13. Applied Exercises

### Scenario A — A Mid-Sprint Change

A Scrum Team is on day five of a two-week Sprint. The Sprint Goal is "customers can book an appointment and receive valid confirmation." The team just discovered two users can book the exact same slot under concurrent requests. Sales also asks to add a color filter for next week's demo.

**Questions:**

1. Which signal directly affects the Sprint Goal and quality?
2. Who needs to collaborate to clarify Sprint scope?
3. Should the color filter enter the Sprint immediately? Why or why not?
4. What additional tests and acceptance criteria are needed?

**Hint:** Investigating and fixing double-booking is essential to achieving the goal; Developers adapt their technical approach and consult the Product Owner if scope needs negotiation. The color filter goes into the Product Backlog to assess value and priority order; it is not pulled into the Sprint without a goal-related reason.

### Scenario B — Data That Has Not Proven Causation

A team operates an enrollment flow using Kanban. One day after release, completion rate drops from 61% to 58%. That same day, an ad campaign starts bringing new users into the product. Someone demands an immediate rollback.

**Questions:**

1. Are the user sample and metric definitions identical before and after?
2. Are there severe service errors or safety signals?
3. How should data be segmented or verified further?
4. When is urgent action required even before root cause is confirmed?

**Hint:** First check service health and telemetry quality. If critical errors exist, follow incident response procedures. If it is only a small fluctuation with unclear cause, segment by traffic source, device, version, and time before making a major decision.

### Exercise for Your Current Project

Complete the table below with your team:

| Question | Answer |
| --- | --- |
| What product goal is currently prioritized? | ... |
| What is the riskiest assumption in the plan? | ... |
| What evidence would make the team change direction? | ... |
| What is the smallest slice to test that assumption? | ... |
| If we pivot, which items will be deferred or dropped? | ... |
| Which quality standards and constraints must not be broken? | ... |
| When and with which metrics will the team review the decision? | ... |

The team can use this table in backlog refinement, Sprint Review, or workflow improvement sessions, depending on their collaboration setup. The purpose is to clarify **conditions for changing a decision**, not to create paperwork for formality's sake.

## 14. Checklist Before Accepting a Change

- [ ] Clearly stated the root problem and affected users.
- [ ] Identified evidence sources, reliability, and remaining uncertainties.
- [ ] Stated alignment with the Product Goal, Sprint Goal, or prioritized outcome.
- [ ] Weighed value, cost of delay, risk, dependencies, and current WIP.
- [ ] Specified what gets deferred, dropped, or renegotiated.
- [ ] Assigned an appropriate decision-maker and a plan to communicate impact to stakeholders.
- [ ] Planned small-slice delivery, testing, quality safeguards, and post-release monitoring.
- [ ] Defined outcome metrics and guardrail metrics to evaluate real-world effectiveness.

## 15. Core Takeaways

**Responding to change over following a plan** means treating a plan as **a tool to create value under uncertainty**, rather than treating line-by-line plan compliance as the end goal. Teams need clear goals, incremental software delivery, early feedback, responsible change evaluation, and continuous improvement.

Scrum provides a cadence to inspect and adapt around the Sprint Goal; Kanban exposes workflow and the cost of reprioritizing; XP lowers modification cost through engineering discipline. Choose and combine them based on real problems, always protecting quality and reliability.

A good decision can be to **pivot**, **stay the course**, **run a small trial first**, or **decline a new request**. What they share is that the decision is explained through goals, evidence, impact, and how it will be verified next.

### Recommended Original Reading

- [Manifesto for Agile Software Development](https://agilemanifesto.org/) — original text of the four values.
- [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — principles on welcoming change, frequent delivery, and improvement.
- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — Product Backlog, Sprint Goal, Sprint Review, and Sprint rules.
- [The Kanban Guide](https://kanbanguides.org/) — visualizing flow, WIP, and flow metrics.
- [DORA](https://dora.dev/) — research documentation on software delivery and operations.
