# Distinguishing Performing Agile Activities from Changing How Decisions Are Made

A team can hold Sprint Planning, Daily Scrum, Sprint Review, and Retrospective regularly, maintain a neat Kanban board, and write user stories in the standard template, yet still build the product according to decisions locked down months earlier. When users report that a feature fails to solve their problem, the team still finishes the entire list because it was “committed in the plan.” That team is **performing activities commonly associated with Agile**, without necessarily **working with an Agile mindset**.

The critical difference lies in this question: **Does new information actually change the team's next choice?** A meeting, task board, or short release only produces Agile value when it helps accountable people see reality clearly, weigh trade-offs, and adjust actions in time.

In Agile Foundations, this topic connects directly to collaboration, working software, early feedback, incremental delivery, and continuous improvement. Practices such as Scrum, Kanban, and Extreme Programming (XP) are vehicles to support those values; adopting practices by itself does not prove that decision-making has changed.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **activities**, **outputs**, **decisions**, and **outcomes** in a software development cycle.
2. Recognize signs of “Agile in form only” versus signs of a team genuinely using feedback to adjust goals, priorities, scope, and ways of working.
3. Explain which decisions each common Scrum, Kanban, and XP practice should enable or improve.
4. Design feedback loops, decision rights, evaluation criteria, and change tracking for a practical scenario.
5. Evaluate progress by delivered value, quality, and adaptability instead of merely counting ceremonies held.

## 1. Two Different Layers of “Doing Agile”

**Agile activities** are observable behaviors: holding short daily meetings, splitting work into iterations, writing a backlog, updating board statuses, demoing software, running retrospectives, and writing automated tests. These activities create opportunities for coordination and learning.

**Changing how decisions are made** means changing the mechanism for choosing work and actions: who holds decision rights, what evidence informs decisions, when decisions are inspected, what can change, and what the team does when initial assumptions no longer hold.

These two layers are closely related yet not identical:

| Aspect | Merely Performing Activities | Truly Changing Decision-Making |
|---|---|---|
| Planning | Splits an annual plan into Sprints and keeps the entire list fixed | Sets direction, prioritizes uncertain parts, and updates the plan when new evidence arrives |
| Daily Scrum | Everyone takes turns reporting status to a manager | Team members jointly inspect progress toward the Sprint Goal, coordinate, and adapt the daily plan |
| Sprint Review or demo | Demonstrates finished features to get “sign-off” | Inspects the Increment with stakeholders; learns what helps and adapts the Product Backlog |
| Backlog | Immutable requirements list labeled as user stories | List is refined, reordered, or pruned based on goals and what is learned |
| Kanban | Cards move across To Do–Doing–Done columns | Backlog, bottleneck, and completion-time data drive decisions to cap WIP and unblock work |
| Retrospective | Everyone lists what went well and poorly; next cycle repeats the same | Team picks one testable improvement with an owner and a time to verify |
| Measurement | Reports story points, ticket counts, or number of meetings | Uses appropriate metrics to inspect value, reliability, quality, and predictability |

A team may **start** by setting up activities before getting comfortable with the new mindset. That is normal. Trouble begins when activities become the goal itself and the team stops asking what decisions those activities help make.

### 1.1. Activity, Output, Decision, Outcome

These four concepts are frequently mixed up:

- **Activity:** what the team does, such as interviewing five users or holding a Sprint Review.
- **Output:** what the team produces, such as a usable Increment, five user stories, or ten completed tickets.
- **Decision:** a choice made based on what is known, such as halting feature A and testing approach B.
- **Outcome:** a meaningful change for users, customers, or the system, such as users completing signup faster or fewer critical incidents.

For example: “Demoed the search feature” is an activity; “released new filters” is an output; “prioritized fixing result relevance before adding more filters” is a decision; “users find required documents more often” is an outcome. An output can work technically while still failing to generate the desired outcome.

### 1.2. Feedback Loops at the Center

Agile uses an empirical approach: **make information transparent, inspect reality, then adapt**. Not every decision requires an elaborate experiment; the essence is testing key assumptions against evidence within a short enough window.

~~~mermaid
flowchart LR
    A["Goals and assumptions"] --> B["Choose a small verifiable step"]
    B --> C["Build and put into use"]
    C --> D["Observe feedback, data, and risks"]
    D --> E{"Does the assumption still hold?"}
    E -->|Supporting evidence| F["Continue or expand"]
    E -->|Contradicting evidence| G["Change priorities, solution, or plan"]
    E -->|Insufficient evidence| H["Design the next validation step"]
    F --> A
    G --> A
    H --> B
~~~

A feedback loop can span a few hours for a live user-facing bug, a few days for a small interaction flow, or a few weeks for a major product hypothesis. **Short Sprints do not guarantee fast feedback** if work is only integrated, tested, or put in front of users months later.

A useful sanity-check question is: *“If observed results contradict our assumption, which specific decision will change?”* If the answer is always “nothing changes because the roadmap is locked,” the current feedback loop may be purely ceremonial.

## 2. Six Core Shifts in Decision-Making Mechanics

### 2.1. From Delivering Fixed Scope to Focusing on Outcomes

In output-driven management, success is easily defined as shipping every item on the initial list. In Agile, teams still make commitments, but commitments should center on **meaningful goals**, quality, and transparent forecasting. Detailed scope can serve as an adjustable variable in service of the goal.

For instance, the goal “help customers complete account setup independently” is better than a disconnected checklist of “build welcome screen, add three forms, create tutorial video.” The team might discover that clear error messages yield bigger gains than a new video. Adjusting scope in response is a rational reaction to new information.

This **does not mean** goals, budgets, launch dates, or legal obligations can change arbitrarily. Agile requires clarifying non-negotiable constraints versus what remains open to choice.

### 2.2. From Hierarchy Opinions to Evidence and Hypotheses

Leadership experience and judgment still matter, but they should be framed as testable hypotheses:

> We believe simplifying email verification will help more new users complete setup. We will observe seven-day post-signup completion rates while monitoring security errors and support ticket rates.

A strong hypothesis specifies **who** has the problem, what **change** is proposed, the expected **impact**, and the **signals** that confirm or refute it. Guardrail metrics prevent a team from improving one number by causing harm elsewhere.

Quantitative data is not the only valid evidence: user observation, interviews, support reports, production defects, accessibility checks, and technical expertise all count. Consider sample limits and context to avoid attributing random fluctuations to causality.

### 2.3. From Large, Late, Hard-to-Reverse Decisions to Small, Early Ones

Teams do not have to solve the entire problem before starting. Where risk allows, pick small steps that generate useful information: a prototype, an end-to-end functional slice, a narrowly scoped experiment, or a one-week process tweak.

The lower the cost of change, the more opportunities a team has to learn and adapt. Engineering practices such as automated testing, continuous integration, small batch changes, and safe deployment support this. Still, hard-to-reverse decisions—such as migrating sensitive data or altering contracts—require thorough review, controls, and appropriate approvals.

### 2.4. From Seeking Permission for Every Step to Clear Decision Rights

Empowerment does not mean “anyone can decide anything.” A team needs to know:

- **Who is accountable for value and priority order?** In Scrum, the Product Owner is accountable for maximizing product value and effective Product Backlog management.
- **Who is accountable for organizing how work is done?** In Scrum, Developers manage their own Sprint plan and how to build an Increment meeting the Definition of Done.
- **Who provides evidence and constraints?** Users, stakeholders, operations, security, legal, or architecture specialists supply essential input.
- **When conflicts arise, who decides and by what criteria?** This should be clarified before conflict occurs rather than waiting on the highest title for every call.

Well-coordinated teams do not require unanimous consensus on everything. Clear decision rights and clear accountability cut wait times while preserving safety boundaries.

### 2.5. From Optimizing Busyness to Optimizing Value Flow

“Everyone is busy” does not ensure customers receive value faster. When a team starts too many tasks at once, items wait in queues, handoffs multiply, and finishing stalls. Value-flow thinking encourages viewing the entire journey from need to outcome, limiting work in progress (WIP) when appropriate, and actively clearing bottlenecks.

A decision might be: “Today two members pair to finish a ticket blocked in QA; nobody pulls a new ticket yet.” Locally, one person might seem “not at 100% individual utilization”; system-wide, that choice gets work done and feedback collected sooner.

### 2.6. From Pro-Forma Lessons Learned to Accountable Learning

A Retrospective only works when it produces a concrete improvement experiment. For example: “For the next two weeks, API change requests must include sample request/response payloads before starting; we will track rework caused by contract misunderstandings.” The team checks whether the experiment helped, then keeps, refines, or drops it.

A good change needs an **owner, a review timeframe, and a signal of success**. It does not require adding more process; sometimes the most valuable decision is removing a step that no longer adds value.

## 3. Viewing Each Practice Through the Decisions It Supports

Scrum, Kanban, and XP address different facets of work. There is no rule saying “you must adopt all three to be Agile.” What matters is understanding **what each practice helps you observe, coordinate, or decide**.

### 3.1. Scrum: Events Must Create Opportunities to Inspect and Adapt

| Practice | Sign of Ceremonial Compliance | Decision or Adjustment It Should Support |
|---|---|---|
| Product Goal and Product Backlog | Lists all approved requests with no stated purpose | Clarifies long-term product direction; reorders items based on value, risk, and new learning |
| Sprint Planning | Fills the Sprint to estimated capacity, yet no one can explain the goal | Selects a meaningful Sprint Goal; Developers forecast achievable work and plan execution |
| Daily Scrum | Individual status reports to a supervisor, leaving blockers unaddressed | Developers inspect progress toward the Sprint Goal, adapt the Sprint Backlog, and align daily coordination |
| Sprint Review | One-way demo to collect praise and move to the next Sprint | Scrum Team and stakeholders inspect Sprint outcomes, usage context, and next options; Product Backlog may be adapted |
| Sprint Retrospective | Repeats “we need better communication” Sprint after Sprint | Selects concrete improvements to boost quality and effectiveness, checking impact in the next Sprint |
| Definition of Done | “Done” simply means the developer finished writing their code | Shared understanding of an Increment meeting quality standards; catches unfinished work early |

**Important note:** In Scrum, the Sprint Goal creates focus alongside flexibility in how to achieve it. If new insight emerges during a Sprint, scope can be clarified or renegotiated with the Product Owner without losing the Sprint Goal. Never quietly lower the Definition of Done just to “meet a commitment.” Nor is the Sprint Review a mandatory approval gate blocking product releases.

**How does a Daily Scrum change decisions?**

Suppose the Sprint Goal is “users can reset their password successfully.” Tuesday morning, the email-sending API risks a two-day delay.

- If merely reporting status: each person states a percentage complete and returns to working in isolation.
- If deciding in an Agile way: Developers jointly assess the risk to the Sprint Goal, assist with testing the API, switch to a viable integration fallback, or adjust the Sprint Backlog. When scope needs adjustment, they confer with the Product Owner.

The difference lies in the **decisions made after spotting the issue**, not whether the meeting lasted 10 or 15 minutes.

### 3.2. Kanban: Flow Policies Must Influence Behavior

A column board does not automatically cut delivery time. A Kanban system helps when the team **visualizes work, actively manages work in progress, and improves flow** with explicit policies.

For example, a bug-triage team has these policies:

1. “In Progress” column has a maximum of three items.
2. When at the WIP limit, prioritize finishing or unblocking active items before pulling new work.
3. Blocked items must display the blocker reason and helper rather than hiding silently in “In Progress.”
4. Weekly review of work item age, completion time, and recurring wait causes.

These policies drive concrete decisions: **whether to pull new work, which item to help first, where to unblock, and when to adjust WIP limits or collaboration**. Do not treat WIP limits as magic numbers; test, observe, and tune them to the actual system.

Common flow metrics include:

| Metric | Pragmatic Meaning | Decision Question |
|---|---|---|
| WIP | Number of items started but not yet finished | Are we opening too much work and slowing completion? |
| Work item age | How long an open item has been in progress up to now | Which item needs help or unblocking immediately? |
| Cycle time | Time from starting work to completion per agreed boundaries | How long does work take to pass through the system? Why are some groups of items slow? |
| Throughput | Number of items completed in a period | How can we forecast completion capacity for similar work? |
| Lead time | Time from when a request is logged/accepted until delivered per agreed definition | How long do customers actually wait? Which queue needs improvement? |

Start and end boundaries for each metric must be clearly agreed upon. Never use closed ticket counts to measure individual productivity when tickets vary in size and complexity. If optimizing a metric pushes people to artificially split tickets or hide blocked items, the measurement is driving the wrong behavior.

### 3.3. XP: Engineering Capability Makes Adaptive Decisions Feasible

A team might agree to reprioritize after feedback yet still be unable to change safely because code is hard to test, builds take too long, integration happens late, or deployments are risky. XP practices like test-driven development (TDD), pair programming when appropriate, refactoring, continuous integration, simple design, and small releases lower both feedback cost and the cost of reversing decisions.

For instance, previously a fee-rule change required days of manual testing, so the team avoided touching it. After adding meaningful regression tests and a reliable pipeline, the team can test a small-scope change, catch issues early, and decide whether to proceed or roll back based on results. **Good engineering cannot by itself pick what is valuable**, but it enables teams to change direction while keeping quality under control.

## 4. When Feedback Arrives, Which Decisions Actually Change?

To evaluate an Agile activity, trace backward from action to decision:

| Check Question | Observable Evidence |
|---|---|
| What does the team want to learn or solve? | Clearly articulated Sprint Goal, user problem, risk, or hypothesis |
| Which signals were collected? | User feedback, working Increment, flow data, bugs, or contextual observations |
| Who holds decision rights and who must be consulted? | Roles, accountabilities, and boundaries clarified before choosing |
| Which options did the team weigh? | Continue, stop, reprioritize, trim scope, change solution, help unblock, or test further |
| What changed after the meeting or inspection? | Backlog adjusted, work plan changed, a new experiment picked, or an assumption clearly confirmed |
| When will the team know if the decision worked? | Agreed next check-in point and outcome/quality signals |

No change occurring is **not automatically a failure**: new evidence may confirm the current direction remains sound. What matters is that the team intentionally tested the option, understands its confidence level, and knows what would trigger a pivot.

### 4.1. Concise Decision Template

Teams can record key decisions right inside the backlog, product docs, or a decision log:

~~~text
PROBLEM / GOAL: New users drop off during the account verification step.
ASSUMPTION: Confusing error messages are a primary cause.
CURRENT EVIDENCE: Support feedback, observation of 6 test sessions,
                  error logs, and signup completion funnel.
OPTIONS: (A) Rewrite error messages and recovery links;
         (B) Rebuild the entire verification flow.
DECISION: Test Option A first with a limited user group.
OWNERSHIP: Product Owner decides priority;
           Developers choose a safe implementation approach.
CONSTRAINTS: Do not weaken security requirements or store sensitive data improperly.
VALIDATION SIGNALS: Completion rate, verification errors,
                    related support ticket volume.
REVIEW TIMING: Once sufficient observational data is collected.
IF UNSUCCESSFUL: Conduct deeper interviews and consider Option B.
~~~

For routine daily decisions, a full template is unnecessary; clear goal, rationale, owner, and review timing suffice. High-impact decisions warrant fuller records for easier inspection and accountability.

## 5. End-to-End Scenario: Improving Account Activation

> **Hypothetical learning scenario.** The numbers below only illustrate how to use evidence, not research findings or universal product benchmarks.

A team building a SaaS platform observes 1,000 new signups in an initial observation period; roughly **38%** complete initial setup within seven days. Business leadership requests building 12 onboarding features this quarter. Engineering proposes splitting that list across six Sprints and releasing at quarter end.

### Approach A: Agile Activities with Fixed Decisions

- The team creates all 12 large user stories from the approved request list.
- Every two weeks they hold planning, daily, review, and retrospective.
- Reviews mostly demo completed stories; feedback that “users don't understand the instructions” gets logged for next quarter.
- When one new form produces no improvement, the team still builds the remaining five forms because the quarterly plan was committed.
- Reports highlight “10/12 features completed” and “velocity stayed steady.”

The issue is not choosing Scrum, but that **evidence does not influence priority order or how the problem is solved**. Completing a plan can yield high output without showing whether activation improved.

### Approach B: Using Activities to Change Decisions

**Step 1 — Define the goal and flexible zone.** The Product Owner and stakeholders agree to raise seven-day setup completion from the observed 38% baseline to an appropriate target, using **50%** as an illustrative goal for this phase. Budget, data safety, and review dates remain constraints. The list of 12 ideas is treated as changeable options rather than 12 mandatory outputs regardless of effect.

**Step 2 — Gather evidence before picking a big solution.** The team examines user journeys, checks technical errors, talks with support, and observes several user sessions. They discover many users do not understand why setup information is required in step two. This is a **hypothesis to test**, not yet sufficient proof of a single root cause.

**Step 3 — Deliver a small slice.** The Sprint Goal focuses on helping users understand and finish the setup step. The team simplifies instructions and surfaces inline field validation errors. Developers break down the work, add necessary tests, and finish an Increment meeting the Definition of Done.

**Step 4 — Inspect and decide.** The team conducts a controlled rollout, observes data under the same metric definitions, and reviews qualitative feedback. Suppose the next period shows completion rising from 38% to **43%**, without meaningful spikes in errors or support requests. The team notes a positive signal while checking sample size, user cohort differences, and external factors before concluding causality.

**Step 5 — Adapt the plan.** In the Sprint Review, the team discusses findings with stakeholders. Instead of immediately building all remaining planned screens, the Product Owner prioritizes fixing where users still stall on verification. A long video idea is deferred; a short inline-guidance experiment moves up. Meanwhile, the Sprint Retrospective flags long wait times for QA environments and chooses a pipeline improvement.

**Step 6 — Keep learning.** The team tracks activation, quality, and feedback after every change. When the goal is met or a higher-value problem emerges, the team bases its next decision on current evidence and priorities rather than defaulting back to the old list.

| Element | Approach A | Approach B |
|---|---|---|
| What is protected | List of 12 features | Goal of improving experience within agreed constraints |
| User feedback | Logged only | Used to adjust hypotheses, priorities, and scope |
| Sprint Review | Reports percentage completed | Inspects Increment, outcomes, and chooses next steps |
| Success | Number of features shipped | Usage outcomes, quality, and what the team learned |
| Accountability | “Built exactly what was assigned” | Transparency over decisions, forecasts, value, and risks |

This is not advice to abandon long-term planning. Teams still need direction, funding, cross-department coordination, and dependency management. The difference is treating the plan as a **forecast adjustable as reality evolves**, backed by transparent authority over who adjusts what.

## 6. Four Easily Confused Situations

### Situation 1: “We have two-week Sprints, so we are already adaptive”

Not sufficient. If each Sprint only completes partial code while integration testing and releases wait until quarter end, users still cannot give early feedback. The team may need vertical slices, frequent integration, a stronger Definition of Done, and ways to validate value sooner.

**Decision question:** What concrete real-world insight does each Sprint produce to guide what comes next?

### Situation 2: “Stakeholders keep changing their minds, so the team must accept every request”

Fresh feedback deserves consideration, yet Agile does not mean arbitrary churn or losing focus. The Product Owner must weigh value, cost, risk, and product goals. During a Sprint, the Scrum Team uses the Sprint Goal as its anchor; if new requests arise, impact is assessed and scope negotiated transparently.

**Decision question:** Is the new information important enough to reprioritize now, or should it wait for the next review cycle?

### Situation 3: “We held a retrospective and everyone agreed we need better communication”

A general wish is not yet a testable change. Try a concrete rule, such as requiring mutually agreed request/response examples before starting an API change; after two weeks, check whether rework from misunderstandings decreased.

**Decision question:** What will the team do differently starting tomorrow, who will check it, and when?

### Situation 4: “Velocity went up, so the team is more Agile”

Velocity in Scrum (if used) is an internal planning aid based on a team's own estimation habits, not an absolute measure of value and certainly unsuitable for ranking teams. Rising points might just reflect estimation drift or smaller task splits.

**Decision question:** Are users getting value earlier and more steadily? Have incidents, wait times, and predictability improved?

## 7. Measuring Change from Multiple Perspectives

A team can game any single metric if it optimizes only that number. Select a small set of metrics tied to goals, clearly defined, and interpreted in context.

| Perspective | Example Signals | Sensible Usage |
|---|---|---|
| User / business outcomes | Task completion rate, time to first value, user error rate, usability | Validate value hypotheses, prioritize real problems |
| Workflow | Lead time, cycle time, WIP, work item age, throughput | Spot waiting, bottlenecks, and improve forecasting |
| Quality and reliability | Escaped production bugs, recovery time, test results, post-change incidents | Avoid shipping fast by accumulating defects or risk |
| Learning and adaptation | Key hypotheses tested, time from feedback to decision, verified improvements | Check whether feedback loops operate or merely repeat rituals |
| Team sustainability | Chronic overtime, context-switching load, collaboration feedback | Check whether current pace is sustainable or causing burnout |

Measurement must not stop at **counting**; it must lead to **action**. For example, rising cycle time could stem from harder work types rather than declining performance. Teams should segment work types, inspect distributions, and find root causes before imposing new rules.

Avoid misuses: comparing individual productivity by story points, rewarding closed ticket counts, demanding velocity increases every Sprint, or cherry-picking favorable data to defend a past choice. Once a metric becomes a gaming target, it loses its value as a learning signal.

## 8. Creating Conditions for Good Decisions to Be Executed

Even when a team agrees to use feedback, it can still get stuck without execution mechanisms. Several factors must be addressed together:

**Clear goals and adjustable scope.** The team understands why the product exists, what constraints are mandatory, and what is negotiable. A Product Goal or service objective connects short-term choices to long-term direction.

**Decision rights aligned with information.** Whoever is accountable for value must have authority to order priorities; developers need technical decision rights within agreed boundaries. Decisions involving security, data, legal, or major costs still follow appropriate governance controls.

**Ability to produce inspectable Increments.** Slice by value, automate testing where effective, integrate frequently, and keep a trustworthy Definition of Done. If every change takes six weeks to deploy, “permission to adapt” remains hard to act on.

**Access to real feedback.** Engage users, customers, and support teams; observe usage behavior while respecting privacy. Ensure a direct path for feedback to reshape the backlog instead of dying in an unread report.

**Safety to surface risks and mistakes.** If a team is penalized when a hypothesis fails, people polish reports and avoid experiments. Encourage transparency, learning from mistakes, and systemic problem-solving while keeping accountability for quality and action.

**Appropriate review cadence.** Not every decision needs a meeting. Production incidents may demand immediate action; Sprint plans are inspected daily; product choices are usually revisited once an Increment and reliable signals are ready. Cadence organizes learning rather than serving as an excuse to delay critical feedback.

### 8.1. Four-Week Transition Practice

Here is an illustrative trial schedule for a team already doing Agile activities that feels decisions are not changing. Shorten or extend based on context.

| Timing | Actions | End-of-Step Evidence |
|---|---|---|
| Week 1: Observe | Pick three recent decisions; log who decided, what data was used, how long it took, and whether it was revisited | Clear visibility into one bottleneck in decision rights or feedback |
| Week 2: Pick an experiment | Write one meaningful goal, one testable hypothesis, and one small change in the backlog or WIP policy | Named owner, acceptance criteria, and review date |
| Week 3: Execute | Deliver a small slice or apply the new policy; gather real feedback and monitor risks | Actual data and remaining uncertainties |
| Week 4: Inspect and adapt | Compare against the hypothesis, discuss with stakeholders, choose continue/revise/stop | Concrete decision and lessons reflected in the next way of working |

Start with a decision impactful enough to show results without excessive risk. Do not overhaul the entire process before having evidence that the first change helped.

## 9. Team Self-Assessment Questions

For each question, find **one concrete example from recent weeks**. “We held a meeting” or “we have a document” is not sufficient evidence.

1. Can the team articulate the outcome the product or Sprint aims to achieve beyond a feature list?
2. When did user feedback last change backlog order or drop an idea?
3. When a plan is at risk of slipping, can the team proactively adjust actions within its scope of accountability?
4. Do stakeholders participate in inspecting Increments and discussing future options, or only watch a one-way demo?
5. Do recurring retrospective issues lead to verified improvement experiments?
6. Does the team know where work is blocked and choose to finish open items before pulling too much new work?
7. Do metrics discussed in meetings help pick actions rather than judging and comparing individuals?
8. Does the team have adequate testing, integration, and deployment mechanisms to safely change part of the product?
9. Are non-negotiable constraints (security, legal, budget, Sprint Goal, etc.) clearly communicated to stakeholders?
10. When evidence is insufficient, does the team know which experiment or observation to run next?

If several questions lack concrete examples, pick **one decision loop** to improve. Effective change usually starts from following one issue all the way through rather than adding many meetings and templates at once.

## 10. Practice Exercises

### Exercise A — Classify Four Statements

Given these statements:

1. “The team held all four Scrum events this Sprint.”
2. “The team completed eight user stories.”
3. “After customers tested the Increment, the Product Owner moved keyboard accessibility ahead of a new UI theme.”
4. “The task completion rate via keyboard increased in the tested group.”

Identify which statement mainly describes an **activity**, **output**, **decision**, or **outcome**; then explain why all four pieces of information can be useful yet cannot substitute for one another.

<details>
<summary>Suggested Answer</summary>

1 is an activity; 2 is an output; 3 is a decision; 4 is an observed outcome. Activities create coordination opportunities, outputs enable feedback, decisions choose courses of action, and outcomes indicate progress toward goals. Measurement methods should still be checked before claiming causality.

</details>

### Exercise B — Fixing a Ceremonial Sprint Review

The team just demoed a new search screen. A customer notes that few relevant results appear even though the screen loads fast. The meeting closes with “Feedback noted, let's stick to the quarterly plan.”

Propose at least three questions or actions that turn feedback into an accountable decision. Consider search intent, affected user segments, evidence to gather, trade-offs against new features, and who holds prioritization rights.

<details>
<summary>Suggested Answer</summary>

Ask what content the user was trying to find and how they define “relevant”; check query logs or observe relevant sessions; determine whether ranking issues jeopardize the current goal; have the Product Owner weigh Product Backlog adjustments with stakeholders; choose one small change with a search-quality metric and review milestone. There is no need to promise immediate reprioritization before enough evidence is gathered.

</details>

### Exercise C — A Kanban Team's Decision

A support team has four items in progress, two items blocked awaiting testing, while three new requests just arrived. A manager says: “Pull all three so everyone stays busy.”

Design a simple policy to handle this situation. Name at least one metric to review after two weeks and one exception condition for genuinely urgent requests.

<details>
<summary>Suggested Answer</summary>

The team can set an appropriate WIP limit, prioritize pairing to unblock the two waiting items before pulling new work, display blocker reasons visibly, and follow an agreed urgent-handling policy. After two weeks, inspect work item age, cycle time, and chronically blocked items. For severe production incidents impacting users, an expedite lane can be used while assessing its effect on existing work.

</details>

## 11. Principles to Remember

- **Ceremonies create opportunities; decisions create adaptation.** Meetings, boards, and tools must serve reality checks and action choices.
- **Value does not equal feature count.** Connect outputs to user problems, quality, and desired outcomes.
- **Feedback is only useful when someone is accountable for reviewing it.** Decision rights, criteria, and inspection timing must be clear enough.
- **Flexibility always pairs with discipline.** Maintain goals, constraints, Definition of Done, risk management, and transparency when adjusting.
- **Continuous improvement means testing a change and verifying it.** A good retrospective, helpful WIP policy, or small Increment must help the team make better decisions in the next cycle.

End every Agile activity with the question: **“What did we just learn, which decision does it affect, and when will we check again?”** When a team can answer with concrete examples, Agile is becoming how it operates rather than just a label for its meeting calendar.
