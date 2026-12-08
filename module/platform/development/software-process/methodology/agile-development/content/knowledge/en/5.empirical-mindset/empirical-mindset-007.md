# Making Decisions Under Incomplete Information and High Change

## 1. Common Problem: Deciding Before Knowing Enough

In software development, teams rarely have complete data to know for certain which feature users will prefer, how high traffic will climb, or whether a technical approach works smoothly in every scenario. Meanwhile, customer needs, regulations, technology, budgets, and business context can shift mid-execution.

For example, an online learning platform sees many visitors start course registration without finishing. The team may offer several explanations: the form is too long, learners do not see the benefit, connection errors, or they only want to preview content. Rebuilding the entire registration flow immediately based on one opinion turns an **assumption** into a **major investment decision**.

An **empirical mindset** guides decision-making here: clarify what is known and unknown, form hypotheses, pick small safe steps to collect evidence, then inspect and adapt direction. This is a foundational **Agile** capability: delivering incrementally, getting early feedback, and continuously improving. Teams need not wait until all uncertainty disappears to act, yet never treat hunches or isolated numbers as solid fact.

> Practical question: **“Given current evidence, what next step creates value or teaches us the most important thing at acceptable risk?”**

## 2. Understanding Uncertainty and Change Properly

Not everything “unclear” is alike. Identifying the type of uncertainty helps choose the right response.

| Type of Uncertainty | Example | Suitable Way to Learn |
| --- | --- | --- |
| **Desirability & value** | Do learners truly want to register immediately or try a preview first? | Interviews, behavioral observation, prototypes, small releases |
| **Usage behavior** | Do users abandon because of the form or lack of trust? | Journey analysis, event auditing, controlled tests when appropriate |
| **Technical** | Can the current system sustain expected traffic? | Proof of concept, timeboxed spike, load tests, integration checks |
| **Coordination & flow** | Are stories stalled in review or waiting on another team? | Work board observation, item age, cycle time, root-cause discussions |
| **External environment** | Will payment partners or new regulations change? | Monitor official notices, prepare fallbacks and review milestones |

Two sources of uncertainty are often distinguished: **lack of knowledge reducible by investigation** (e.g., not yet knowing why users drop off) and **inherent real-world variability** (e.g., traffic fluctuating by time). Gathering data reduces the first type; for the second, design systems and plans resilient to fluctuation rather than demanding exact forecasts.

A requirement can be **unclear** yet stable, or **clear today** yet likely to change next month. Teams must track both current knowledge clarity and how fast the context changes.

### Separating Four Components Before a Decision

1. **Observed fact:** data or behavior recorded with a concrete source and scope; e.g., “during the trial week, 76/200 form starts reached successful confirmation.”
2. **Hypothesis:** an explanation that could be right or wrong; e.g., “many drop off because the phone number field appears too early.”
3. **Unknown:** missing information affecting the choice; e.g., “among drop-offs, how many hit a network error?”
4. **Constraint:** rules that must be respected regardless of results; e.g., personal data protection, authentication, and registration integrity.

If a claim sounds factual yet lacks a measurement method or data source, verify it before deciding. Separating these four groups avoids circular reasoning like “the form is too long because completion is low, and completion is low definitely because the form is too long.”

## 3. Transparency – Inspection – Adaptation: The Empirical Decision Rhythm

Scrum uses three pillars—**transparency, inspection, adaptation**—to govern empirical process control. That spirit also helps outside Scrum: relevant info must be transparent; teams regularly inspect product and practices; when meaningful deviations appear, teams adapt promptly.

```mermaid
flowchart LR
    A["Goals & current information"] --> B["Testable hypothesis"]
    B --> C["Decide small step"]
    C --> D["Execute and generate evidence"]
    D --> E["Inspect results + data limits"]
    E --> F{"Hypothesis still plausible?"}
    F -->|"Yes, sufficient evidence"| G["Expand or continue"]
    F -->|"Unclear"| H["Add verification check"]
    F -->|"No"| I["Adjust or stop"]
    G --> A
    H --> A
    I --> A
```

The three pillars do not demand measuring every metric or holding endless meetings. **Transparency** requires shared understanding of “done,” risks, and data sources; **inspection** compares actual outcomes against expectations; **adaptation** demands concrete action after learning something new. If reports look tidy while the backlog and habits stay frozen despite new evidence, the empirical loop has not truly closed.

In Agile, this loop operates across multiple levels:

- **Product level:** inspect user stories, Increments, and user feedback; reorder the Product Backlog.
- **Technical level:** inspect solutions via tests, CI, performance checks, and incident telemetry; fix design assumptions.
- **Process level:** inspect WIP, wait times, cycle times, and blockers; test improvements and re-measure.
- **Strategic level:** revisit market, demand, and ROI assumptions at fitting decision milestones.

## 4. Calibrating Analysis Depth by Impact and Reversibility

Not every decision warrants the same research effort. Changing button copy can be adjusted fast, whereas switching payment providers or personal-data storage schemas carries major, hard-to-undo consequences.

| Decision Profile | Example | Recommended Approach |
| --- | --- | --- |
| **Low impact, easily reversible** | Tweaking a button label, reordering minor info fields | Test quickly, measure feedback, revert if needed |
| **High impact, safely reversible** | Enabling new signup flow behind a feature flag | Verify safety checks, roll out gradually, monitor, prepare rollback |
| **Low impact, hard to reverse** | Committing to a third party on a niche integration format | Check dependencies and change costs before locking in |
| **High impact, hard to reverse** | Migrating customer data to another platform | Gather deeper evidence, assess risks, obtain expert review and migration plan |

**Reversibility** must be verified in practice, not merely assumed via “we can roll back.” UI tweaks can toggle off via flags, yet data written in a new format may not convert backward; notifications already sent to users cannot be unsent like a deployment.

Teams must weigh together:

- **Cost of waiting:** how much opportunity is lost or risk accrued by delaying a decision?
- **Value of additional information:** if we learned one more thing, would we actually pick a different option?
- **Damage if wrong:** how are users affected—does it touch money, data, or legal obligations?
- **Recovery time and cost:** how long to halt, repair, or undo consequences?

**Application rule:** easily changeable decisions can proceed on good-enough evidence with rapid checks; hard-to-reverse, high-consequence decisions demand matching certainty thresholds and approvals. “Experimentation” never permits gambling carelessly with user privacy, safety, or money.

## 5. Seven-Step Process for Deciding with Incomplete Information

### Step 1 – Define the Target Outcome, Not the Solution

Frame goals in observable impact: “help more people complete valid registration and start learning” is clearer than “rebuild the registration page.” Specify target users, review milestone, and non-negotiable constraints. Without shared goal alignment, comparing options becomes difficult.

### Step 2 – List Facts, Assumptions, and Evidence Gaps

Example: logs record 200 registration starts and 76 completions; the team **does not know** how many dropped due to usability friction, technical bugs, or intentional mind changes. Audit data quality first: definition of “start,” counting users vs. sessions, duplicate events, and evaluated timeframe.

### Step 3 – Propose Several Realistic Options, Including Waiting

The team could (A) clarify instructions and re-measure, (B) simplify one form step, (C) explore a new login method, or (D) keep things unchanged while investigating operational bugs first. For each option, note expected impact, risk, effort, and what will be learned. Choosing “gather more evidence” is also a valid decision, provided it has a concrete question and timebox.

### Step 4 – Test the Riskiest Assumption First with a Small Step

If causes remain murky, a few user observation sessions plus error audits can rule out false assumptions before writing production code. Once signals are strong enough, pick a complete **vertical slice**, e.g., changing only how optional fields appear in free-course signup while preserving authentication and persistence logic.

### Step 5 – Set Metrics, Stop Conditions, and Observation Window Before Testing

Define the outcome metric (e.g., valid registration completion rate), diagnostic signals (form validation errors, drop-off step), and **guardrails** (server errors, duplicate signups, security incidents). Specify who monitors, for how long, and what triggers a pause. Primary metric gains are insufficient if other facets degrade.

### Step 6 – Examine Evidence Critically

Compare results against goals and baseline conditions. Distinguish **correlation** from **causation**: higher conversion might stem from user mix shifts, seasonality, traffic sources, or tracking bugs. Qualitative observation explains *why*, while quantitative data reveals *scale and trends*. With small or skewed samples, treat results as preliminary signals.

### Step 7 – Make the Next Decision and Document Why

Choose to continue, expand, adjust, test further, or stop. Update the Product Backlog, owner, and review date; briefly log the evidence behind the choice. **Staying the current course** is still a decision needing rationale, especially when new evidence is too weak to overturn the current approach.

## 6. End-to-End Example: Reducing Drop-Off in Course Registration

### 6.1. Context and Hypothesis

An online learning platform team wants to raise the rate at which learners start studying after choosing a free course. In a hypothetical trial week, the system saw **200 starts** and **76 successful registrations**, i.e., `76 / 200 = 38%`. These are **illustrative figures** for practicing decision-making, not field data.

Observation showed several people hesitating at the phone-number field. The team forms a hypothesis:

> “For free courses not requiring phone contact, explaining purpose clearly and moving the optional phone field to post-registration profile setup will help more people complete signup, while preserving account security and required data quality.”

The team does not assume every drop-off comes from phone numbers. Before editing, the Product Owner and stakeholders verify whether business, legal, or operational rules require that field. If mandatory, change the plan; never unilaterally drop controls.

### 6.2. Comparing Options

| Option | Learning Value | Main Cost / Risk | Initial Decision |
| --- | --- | --- | --- |
| **Edit helper text under field only** | Tests effect of communication clarity | Low, yet leaves data-privacy hesitation untested | Quick-test candidate |
| **Move optional field to post-signup profile** | Tests impact of reducing friction | Needs data-requirement confirmation and full-flow testing | Product-slice candidate |
| **Build brand-new login and profile system** | Might solve broader issues | Huge scope, integration risk, long lead time | Insufficient evidence to prioritize |
| **Hold and analyze errors first** | Separates technical bugs from UX friction | Does not directly improve UI yet | Run in parallel at sensible scope |

After confirming phone numbers are optional in this case, the team chooses a small change. The story might read:

> As a learner signing up for a free course, I want clear visibility into which fields are required at registration so I can complete signup and start learning without supplying unnecessary information.

Acceptance criteria include: flow works for valid learners; existing registrants cannot create duplicate records; required fields are validated server-side; failed signups grant no course access; error and success screens reflect true state. This is a **complete slice across UI, API, and storage**, rather than isolated tasks testable only after merging later.

### 6.3. Designing a Fitting Test

If traffic and clean group assignment allow, the team can run a controlled comparison:

- **Group A:** current workflow.
- **Group B:** version clarifying data use and minimizing optional fields per the new design.
- **Primary metric:** completion rate = people who start and validly register / people who start under agreed definitions.
- **Secondary metrics:** rate of opening lesson 1 post-signup; validation errors; time to complete; user feedback.
- **Safety conditions:** no rise in duplicate signups, permission bugs, server errors, or mishandled personal data.

Assign participants consistently and measure in the same context; never let one person flip between versions and count in both. For small samples, prioritize interviews/observation first or accept lower quantitative certainty. Method selection must match feasibility and risk—having two UIs does not automatically mandate an A/B test.

### 6.4. Reading Results Without Overclaiming

Suppose an illustrative test period yields:

| Group | Started Registration | Valid Completions | Completion Rate |
| --- | ---: | ---: | ---: |
| A – current | 200 | 70 | 35% |
| B – small change | 200 | 88 | 44% |

The observed difference is **9 percentage points** (`44% - 35%`), equivalent to roughly a **25.7% relative increase** over Group A (`9 / 35`). These two expressions differ; never call a 9 percentage-point gain a “9% increase.”

These figures **do not yet prove B is definitively better**. Check randomization quality, sample size, confidence intervals / uncertainty, run duration, measurement bias, and guardrails. Specifically, avoid peeking repeatedly and stopping the moment B leads without proper analysis rules. If signals remain weak, gather additional observations, run to planned sample size, or consider a limited rollout if impact is low-risk and safely reversible.

If signup rises while opening lesson 1 falls, investigate whether the team optimized the wrong journey step. **A single screen’s output metric never replaces true learner outcomes.**

### 6.5. Updating the Backlog After Learning

The team may prioritize refining prompt copy, tweaking layout, investigating a browser-specific bug, or improving views of enrolled courses. Choices follow new evidence. An initially top-ranked item like “social login” may move down if data shows it is not the main bottleneck.

## 7. Weighing Evidence: Good Enough for Which Decision?

No single data threshold fits every situation. “Good enough” evidence depends on **risk, decision cost, recoverability, and measurement quality**.

| Information Source | Helps Answer | Limitations to State |
| --- | --- | --- |
| User interviews | What do users think, feel, and expect? | Stated opinions do not always match real behavior; easy sampling skew |
| Usability test observation | Where do users stall and how do they react? | Small samples; test setting can alter behavior |
| Event logs and funnels | Where do drop-offs concentrate and how often? | Events can drop or duplicate; does not explain *why* |
| Controlled experiments | How do two options differ under controlled conditions? | Demands clean tracking, sample size, duration, and assignment |
| Error logs, system monitoring | Are technical bugs, overload, or anomalies occurring? | Does not fully explain user desires or perceptions |
| Expert judgment | What constraints, hidden costs, and tech/legal risks exist? | Can still rest on untested assumptions |

### Common Cognitive Biases

- **Confirmation bias:** if believing the form is too long, only asking “why is this long form annoying?”. Ask successful completers and drop-offs with other reasons too.
- **Loud-user effect:** a few strong opinions spark useful hypotheses yet rarely speak for everyone. Cross-check against segmented behavioral data.
- **Survivorship bias:** interviewing only successful registrants misses voices of those who abandoned.
- **Equating correlation with causation:** higher conversion alongside a UI update does not prove the UI caused it.
- **Sunk cost fallacy:** months already spent building are no reason to continue if evidence shows the product fails to solve needs.
- **False confidence from precise digits:** a `38%` metric can hide flawed event rules or skewed cohorts; extra decimals do not make data reliable.

A helpful habit is assigning someone to present **alternative options and evidence that could change the team’s mind**. That person stress-tests reasoning, rather than opposing every decision reflexively.

## 8. Decision-Making Across Scrum, Kanban, and XP

Empirical thinking does not force using Scrum; Agile works across varied collaboration styles. Each provides distinct inspection rhythms and adjustment mechanisms.

| Practice | Timing / Evidence Source | Supported Decisions |
| --- | --- | --- |
| **Product Backlog Refinement** | Emerging needs, acceptance criteria, dependencies, story risks | Split, clarify, and reorder work before starting |
| **Sprint Planning (Scrum)** | Product Goal, backlog order, real capacity, prior Sprint results | Set Sprint Goal and choose a feasible Sprint plan |
| **Daily Scrum (Scrum)** | Progress toward Sprint Goal, emerging impediments | Developers adapt daily plan toward the goal |
| **Sprint Review (Scrum)** | Increment, stakeholder feedback, market shifts | Review outcomes and adjust Product Backlog |
| **Sprint Retrospective (Scrum)** | Incidents, quality, collaboration, pace, team sentiment | Pick workflow improvements for next cycle |
| **Kanban** | WIP, throughput, cycle time, work item age, blockers | Tune WIP limits, priority flow, and unblocking rules |
| **XP** | Tests, integration feedback, pair programming, design quality | Early design changes, refactoring, and engineering adjustments |

In Scrum, teams never need to wait until Sprint end to raise emerging risks. The Sprint Backlog adapts within the Sprint to meet the Sprint Goal, while the Product Backlog can always be reordered as new information surfaces. In Kanban, adjustments happen continuously along the workflow; Sprints are not required to make decisions.

### Using Workflow Data to Spot Planning Uncertainty

Useful metrics include:

- **WIP (Work in Progress):** started but unfinished items; high WIP often brings bottlenecks and context switching.
- **Throughput:** items finished per time period using consistent item definitions.
- **Cycle time:** elapsed time from starting work to completion under team rules.
- **Work item age:** how long an active item has remained in progress so far.
- **Lead time:** time from intake or commitment to delivery, depending on published definitions.

**Example:** three stories sit blocked in review for days while developers keep starting new stories. Rather than waiting for delays to mount, the team tests a policy: “prioritize clearing items waiting for review before pulling new work,” then tracks item age and cycle time over several cycles. If wait time does not improve, check whether bottlenecks stem from review capacity, oversized changes, or testing delays.

Workflow metrics describe **the work system**, not individual productivity or worth. Never use story counts or lines of code as sole personal evaluation metrics; that invites meaningless ticket splitting or avoiding hard tasks.

## 9. Tools to Lower Risk When Deciding Early

**Timeboxed spike:** answers a concrete technical question before committing to an architecture. Example: “Within one day, verify whether our payment service supports async confirmation and safe retries.” Outputs are findings, options, and remaining risks; spikes are not automatically usable Increments.

**Prototypes or concept checks:** ideal for testing comprehension before building full systems. Label readiness honestly; never infer production integrity or performance from a polished prototype.

**Vertical slices and incremental delivery:** choose a narrow yet complete end-to-end flow to verify behavior, integration, and technical quality early. Standalone backend/frontend layers may work as internal tasks, yet rarely generate value feedback until connected.

**Feature flags and limited rollouts:** expose features to small audiences, observe, and expand under pre-set criteria. Control visibility, new data generated, and recovery paths; never assume flipping a flag undoes all effects.

**Brief decision log:** preserves enough context so future teammates understand why choices were made and when to revisit them. Especially valuable when teams or environments shift rapidly.

Decision log template:

```text
Date: <decision date>
Accountable owner: <role/decision-maker>
Goal: <desired outcome>
Available evidence: <source, time, scope, limitations>
Hypotheses & unknowns: <what needs verifying>
Options considered: <A / B / hold>
Decision & rationale: <choice made, accepted trade-offs>
Safety guardrails: <conditions not to violate>
Check signals: <metrics or observations, thresholds/criteria>
Review milestone: <date or new-evidence trigger>
Next actions: <who does what>
```

This is a communication and learning tool, not mandatory bureaucracy for minor tweaks. Record just enough to revise decisions when new facts arrive, avoiding heavy administrative overhead.

## 10. Anti-Patterns When Facing Uncertainty

| Anti-Pattern | Consequence | Adjustment |
| --- | --- | --- |
| **Waiting for 100% clarity before starting** | Delays feedback, misses product learning | Name key hypotheses; pick a small safe check |
| **Deciding too fast on gut feel alone** | High risk of heavy investment in wrong root cause | Separate facts from assumptions; find proportional tests |
| **Holding many meetings without naming a decision owner** | Endless debate, fuzzy accountability | Clarify decision owner, deadline, and selection criteria |
| **Choosing metrics after seeing outcomes** | Temptation to cherry-pick justifying numbers | Lock primary metrics, guardrails, and reading rules upfront |
| **Treating every tiny fluctuation as solid proof** | Constant thrashing; hard to assess real impact | Check reliability, effect size, and sample context |
| **Treating plan changes as failure** | Teams hide disconfirming signals | Judge decisions by reasoning quality and adaptability |
| **Optimizing ticket counts instead of outcomes** | Lots of closed tasks with minimal real value | Balance product outcomes, quality, and workflow signals |
| **Using “experiment” as an excuse to drop controls** | Data leaks, financial loss, broken trust | Enforce security, legal, and stop constraints from day one |

## 11. Practice Exercise: Should We Build a Course Recommender Right Away?

**Scenario.** The product lead proposes spending three months building a machine-learning course recommender because many learners browse the catalog without enrolling. Existing data shows only low click-through from catalog to course details; it is unclear whether the cause is search quality, few fitting courses, course titles, or lack of recommendations.

Try answering four questions:

1. What are the **facts, hypotheses, and unknowns** in this scenario?
2. Before committing three months, what **smallest test** can reduce the risk of choosing the wrong solution?
3. What **outcome, quality, and guardrail metrics** should be set?
4. Once results arrive, what signals tell the team to proceed, pivot, or pause?

**Suggested approach:**

- Document existing facts with clear user/session definitions and timeframes; do not jump to blaming missing algorithms.
- Interview/observe catalog browsers; examine zero-result searches, detail-page click rates, and course descriptions.
- Test a simple slice like topic-based “related courses” or improved search/display before heavy ML models, if discovery points that way.
- Measure rates of finding suitable courses and starting study, while monitoring errors, latency, accessibility, and differing user segments.
- Expand only when credible evidence shows meaningful improvement within constraints; otherwise reprioritize the backlog and record learnings.

No single answer fits all. A strong decision explains **why the current step makes sense given existing evidence and risks**, along with what signals would reverse it.

## 12. Checklist Before Locking In a Tough Decision

- [ ] Can I describe the **goal and desired impact** without naming a specific solution?
- [ ] Have I separated **facts, hypotheses, unknowns, and constraints**?
- [ ] Have I considered at least one **alternative**, including gathering more data or holding steady?
- [ ] Do I understand **how reversible the decision is**, and the damage if wrong?
- [ ] Is there a **small, safe, informative step** available before larger commitments?
- [ ] Have I defined **metrics, data quality checks, guardrails, and stop conditions**?
- [ ] Have I examined **disconfirming evidence**, potential biases, and inference limits?
- [ ] Is it clear **who owns the decision**, who executes, and when we review?
- [ ] Will new results actually **adapt the backlog, engineering, or collaboration**?

**Key takeaway:** In fast-changing environments, decision quality does not mean predicting everything perfectly. It means **seeing the limits of current knowledge, shrinking the cost of wrong choices, gathering real feedback, and staying ready to adapt**. That turns user stories, backlogs, Scrum, Kanban, XP, and flow metrics into tools for learning and adapting rather than rituals enforcing a static plan.
