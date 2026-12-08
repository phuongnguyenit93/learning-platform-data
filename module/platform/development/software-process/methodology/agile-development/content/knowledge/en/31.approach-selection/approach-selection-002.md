# Assessing Interruption Frequency, Work Types, and Handoff Capability to Select an Agile Approach

> **Core idea:** Do not choose Scrum, Kanban, or a hybrid approach just because another team uses it or because your tool comes with a board template. Before deciding, examine **how work actually enters the team**, **how often work must cut in**, **the uncertainty and deadlines of each work type**, and **whether work can be transferred between people/teams without losing knowledge, decision authority, and quality**. Those observations help select the right planning cadence, pull policies, urgent-handling mechanisms, and engineering practices.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **real interruptions**, controlled reprioritization, policy-defined urgent work, and routine support demand.
2. Collect data on **frequency, timing, impact level, duration, and repeatability** of interruptions, rather than merely counting chat messages or tickets labeled urgent.
3. Classify work by **demand source, predictability, urgency, uncertainty, risk, size, and skill requirements**, without treating every Product Backlog Item as identical.
4. Assess **handoff capability** through clarity of goal, status, verification evidence, required knowledge, access permissions, coupling level, and external dependencies.
5. Understand when a cadence with a Sprint Goal, Product Backlog, and Increment in **Scrum** is useful, when managing **workflow with Kanban** is useful, and when **XP** practices reduce switching costs.
6. Propose **intentional combinations** without calling a Kanban board Scrum, calling every meeting a Scrum Event, or dropping the Definition of Done to chase urgent requests.
7. Allocate capacity based on **historical data and uncertainty**, maintaining policies for urgent work and WIP control without promising a universal "standard buffer" percentage for every team.
8. Use **WIP, throughput, cycle time, work item age, SLE, and quality/outcome signals** to check whether the chosen way of working is effective.
9. Design a small improvement experiment with a hypothesis, review timeframe, and keep–adjust–stop criteria.
10. Analyze a case study of an online learning platform team that must simultaneously deliver new features, handle incidents, support requests, and partner dependencies.

## 2. Opening Scenario: One Team with Three Different Demand Streams

An online learning platform team has the following responsibilities:

- Building the **save and resume lesson** flow, which requires rule discovery, slicing, and user value validation.
- Handling **production bugs**: sometimes there is a progress-loss incident requiring immediate response; sometimes it is only a minor display bug with low impact.
- Supporting an **SSO identity partner**: configuration requests arrive unevenly, and many tasks must wait for external confirmation.

The team previously ran two-week Sprints. Some Sprints went according to plan; others were disrupted by incidents and waves of support questions. Afterward, one member proposed:

> "We should drop Scrum and switch completely to Kanban, because Sprints don't fit a team with so much unplanned work."

Another person objected:

> "We need to keep Scrum, because without Sprints everyone will just chase support tickets and stop delivering new features."

Both see part of the problem, but **there is not yet enough evidence to choose**. Disruption may genuinely be high and unpredictable; or the team may simply lack an incident triage policy, a clear Product Goal, or have many non-urgent requests labeled "urgent." It is possible to run a support flow with its own WIP and policies **right inside the Scrum Team**, or use a continuous-flow model while maintaining product direction.

The team needs to assess three axes:

| Assessment Axis | Question | Risk If Ignored |
|---|---|---|
| **Interruption frequency and impact** | How many requests cannot wait? How much capacity do they consume and how much work do they leave unfinished? | Sprints repeatedly break plans or every ticket gets labeled urgent |
| **Work type** | Feature, discovery, bug, incident, support, operations, compliance, or partner dependency? What uncertainty and deadline does each have? | One policy applied to all work fails to protect risk and value |
| **Handoff capability** | Can another person continue from existing state, docs, tests, and permissions? | Many items open yet stuck on one individual, one time zone, or one department |

**Choosing a way of working is an operational hypothesis to test**, not a popularity vote on "whether Scrum or Kanban is better."

## 3. All Three Assessment Axes Must Be Viewed Together

### 3.1. Why Can't You Only Look at the Number of Urgent Items?

Two teams both receive ten unplanned tickets per week:

- **Team A:** nine tickets are small questions with clear documentation and designated handlers; one ticket is truly a high-priority incident. They consume little capacity and can be handled in small batches.
- **Team B:** six tickets are security/incident disruptions requiring hours of investigation involving the same specialists building features; context switching stretches out every PBI.

If you only count "ten tickets," the two teams look alike. Yet the **impact on Sprint Goal, plannability, and completion flow** is very different.

Similarly, a team with continuous incoming work and **strong handoffs** can operate with a clear flow; a team with few incidents where every decision waits on a single specialist still accumulates long queues.

### 3.2. Qualitative Estimation Matrix Before Gathering Data

| Axis | Conditions Favorable for Short-Term Goal Planning | Conditions Requiring Tighter Flow/Interruption Management |
|---|---|---|
| **Incoming demand** | Most work can be clarified and proactively selected | Many random arrivals with varying deadlines |
| **Urgency** | Most items can wait until the next prioritization point | Many cases harm users if delayed |
| **Uncertainty** | Can be sliced and clarified within a Sprint | Incident investigation, discovery, or hard-to-forecast dependencies |
| **Work duration** | Many items are small enough to create Increments regularly | Some items drag on without a clear endpoint |
| **Handoffs** | Clear state, tests, contracts, and shared knowledge | Individual dependency, special permissions, or tacit knowledge |
| **Feedback quality** | CI/tests/DoD provide reliable evidence | Late checks, requiring multiple rounds of follow-up questions |
| **Dependencies** | Team owns most of the work loop autonomously | Waiting on partners, other teams, or external review schedules |

This is an **observation framework**, not an absolute scoring rubric. A team may sit in both columns for different types of work.

### 3.3. Empirical Decision Diagram

~~~mermaid
flowchart TD
    A["Observe for 2–6 weeks or an appropriate cycle"] --> B["Classify demand, interruptions, dependencies"]
    B --> C["Measure impact on flow, quality, Sprint Goal"]
    C --> D["Assess handoff / autonomy capability"]
    D --> E{"Can work be grouped into short-term goals?"}
    E -->|"Mostly yes"| S["Consider Scrum with Sprint Goal and urgent-work policy"]
    E -->|"Few or highly volatile demand"| K["Consider managing flow with Kanban and explicit policies"]
    E -->|"Multiple demand types"| H["Design intentional coordination of flows/cadences"]
    S --> X["Add XP practices and WIP control where appropriate"]
    K --> X
    H --> X
    X --> F["Experiment for a defined period, measure results"]
    F --> G{"Are flow, quality, and value better?"}
    G -->|"Unclear or no"| B
    G -->|"Yes with guardrails met"| I["Keep approach, continue improving"]
~~~

The diagram does not mean one form must be chosen once and kept forever. **Scrum can use Kanban practices**, and **XP is a set of engineering practices that can complement many coordination approaches**.

## 4. What Is an "Interruption" and What Is Not?

### 4.1. Working Definition

In this lesson, a **work interruption** is an event or request that forces a person/team to **stop, redirect, reprioritize, or abandon work in progress** outside the planned cadence; it may originate from customers, incidents, dependencies, tooling, or organizational decisions.

However, do not count every new arriving item as an interruption. For example:

| Situation | Necessarily an Interruption? | What to Check |
|---|---|---|
| An ordered PBI in the Product Backlog is pulled when capacity opens | **No** | This is normal workflow |
| A user asks how to use a feature via an assigned support channel | **Not necessarily** | Does it require pulling a Developer off feature work? |
| Production suffers data loss and the team must stop other work to respond | **Yes, usually an urgent interruption** | Impact level, decision rights, and incident response policy |
| An extra acceptance example is clarified while building a PBI | **Not necessarily** | This may be normal learning and scope refinement |
| A stakeholder asks for "urgent" without stating valid impact/deadline | **Inconclusive** | Needs triage; do not auto-escalate priority |
| CI turns red and blocks merge | **May be a blocker on current work** | Fix within the flow or shift resources from other work? |
| Someone switches between three open PRs due to constant messages | **Has context-switching impact** | Is there genuinely urgent new work or poor WIP/communication policy? |
| A new deadline-bound obligation is confirmed | **May require reprioritization** | Effective deadline, risk, dependencies, authority |

Separating **incoming demand** from **disruptions causing reallocation** makes data far more reliable.

### 4.2. Five Attributes to Record for an Interruption

1. **Source:** incident, customer, stakeholder, operations, partner, engineering, or confirmed obligation.
2. **Timing:** when it appeared and when action was required; does it recur on a schedule?
3. **Urgency and cost of waiting:** if it waits until the next ordering point, what consequence occurs?
4. **Effort and context-switching time:** who had to switch work, for how long, and did they have to resume the original work?
5. **Impact on goals and quality:** how are Sprint Goal, Product Goal, DoD, SLA/SLE, wait time, and affected users impacted?

Do not apply a generic **P1/P2/P3 label** across all teams unless defined by the organization. Priority levels need **criteria based on impact, urgency, and designated triage authority**.

### 4.3. Frequency Does Not Equal Damage

Three different questions:

- **Frequency:** how many times in a period did work get redirected?
- **Load:** how much total capacity was consumed by unplanned demand?
- **Disruption cost:** how much work had to stop, wait, be reworked, or suffer quality risk?

Example of **hypothetical** data in one week:

| Unplanned Type | Count | Total Direct Effort | Side Impact |
|---|---:|---:|---|
| Account configuration questions | 12 | 3 hours | Handled by shift support, little impact on Developers |
| Lesson content bugs | 4 | 6 hours | Can be ordered by impact |
| Severe progress-loss incident | 1 | 16 hours | Multiple people stop work, re-verify rollout |
| Waiting for SSO partner confirmation | 3 | 1 hour of direct communication | One PBI sits waiting for three working days |

If you only count occurrences, **account configuration** looks most alarming. Yet the **progress-loss incident** hits capacity, users, and plans far harder. **Waiting on a partner** takes very few direct working hours but can sharply inflate **work item age**.

### 4.4. Good Interruptions vs. Preventable Interruptions

Not all interruptions are bad:

- A user reports real data loss: **critical feedback requiring response**.
- Automated tests catch a safety bug: necessary interruption to protect quality.
- A market shift forces re-examining the Product Goal: potentially a learning opportunity.

Interruptions that can be reduced:

- Repeated questions caused by missing documentation.
- Integration bugs from inconsistent API contracts.
- Red builds due to flaky tests sharing state.
- People without coordination responsibility being pinged "urgently" for non-urgent issues.
- A large PR requiring multiple rounds of clarification due to missing context.

The goal is **not to drive interruptions to zero**, but to protect users and product value while reducing unnecessary context-switching costs.

## 5. Collecting Interruption Data Properly

### 5.1. The Observation Window Must Adequately Reflect the Workflow

You can start with **a few recent weeks or Sprints** and verify whether they are representative. If the team experiences seasonal incidents, major releases, or monthly support cycles, choose a wider window or segment by phase.

**There is no standard number of weeks.** The purpose is to understand *incoming demand and real impact*, not to collect the longest possible dataset.

A minimal log:

| Field | How to Record |
|---|---|
| Arrival time | Date/time and time zone or consistent timestamp |
| Request type | Incident, support, defect, policy, dependency… |
| Impact level | Users, data, system, or obligations involved |
| Urgency | Does other work need to stop? Based on what criteria? |
| Pickup time | When work started, not conflated with arrival time |
| People/group involved | By role or group; avoid individual timesheet surveillance |
| Outcome | Resolved, waiting, investigating, escalated |
| Effort and impact | Good-enough estimate, PBIs disrupted or waiting |
| Evidence/source | Permitted ticket/incident/CI/log link, without confidential data |

**Do not build individual surveillance profiles.** System-level data is enough to improve workflow; protect sensitive information according to policy.

### 5.2. Example of Calculating Unplanned Work Ratio

In four **hypothetical** weeks, a team starts 40 work items, consisting of:

- 25 items selected from prior planning/ordering.
- 15 items that arrived later and were pulled in earlier than planned.

Ratio by **started item count**:

\[
\text{Unplanned item ratio}=\frac{15}{40}=37.5\%.
\]

However, if those 15 items took only 20 hours while the remaining items took 180 hours, the ratio of **direct effort** spent on unplanned work is:

\[
\text{Unplanned effort ratio}=\frac{20}{20+180}=10\%.
\]

The two ratios **differ because the denominators differ**. Neither captures **time lost to context switching, queues, disrupting others, or degraded quality**.

Do not pick a single ratio and declare "above 30% must use Kanban." Such thresholds are **not rules of the Scrum Guide or Kanban Guide**.

### 5.3. Measuring Across Different Dimensions

| Question | Appropriate Observation |
|---|---|
| Do requests arrive randomly? | Arrivals per day/week and by type |
| Do they cluster around releases? | Incident history by release phase |
| When cut in on, how long does old work sit waiting? | Work item age, blocker duration |
| Can support demand be routed? | Resolution rate at intake tier vs. pulling Developers |
| Is urgency applied accurately? | Post-review sample of incidents against policy |
| Does it break the Sprint Goal? | Sprint Goals achieved/missed and why, not just completion points |
| Is quality evidence declining? | DoD, CI, post-release regressions/incidents |

**A missed Sprint Goal alone does not prove Scrum is unsuitable.** Look at the cause: real incidents, oversized goal, dependencies, priority shifts, technical debt, or coordination.

### 5.4. Reading Distributions Instead of Only Averages

A team might have zero incidents for three weeks and four major incidents in week four. "An average of one incident/week" hides **volatility**.

Examine:

- Requests/week by type.
- Size and duration of each case.
- Extreme weeks, not only the average.
- Wait times and long-open items.
- Data confidence intervals or small-sample limits where needed.

The aim is not to build complex statistical models, but to avoid **over-confident planning** from an unrepresentative mean.

## 6. Classifying Work Before Choosing an Operating Model

### 6.1. Do Not Force Every Piece of Work into One User Story Type

A software team may receive many types of demand:

| Work Type | Example | Characteristics to Inspect | Useful Approach |
|---|---|---|---|
| **Feature delivery** | Save learner progress | Has Product Goal, incremental value, needs AC and DoD | Small vertical slices, Sprint Goal or appropriate continuous flow |
| **Product discovery** | Verify why learners drop off | High uncertainty; output may be evidence rather than a feature | Timeboxed research, hypotheses, and learning criteria |
| **Routine defect** | Misalignment on a specific device | Can assess impact and order | Same backlog/flow; not urgent by default |
| **Production incident** | Verified progress loss | May be urgent; needs response and recovery | Triage/incident policy and limits on cut-in work |
| **Operational request** | Grant valid config for a partner | Repeatable; needs permissions and input data | Clear workflow, automate repeatable parts when safe |
| **Technical improvement** | Reduce flaky tests or refactor save logic | Reduces risk and cost of change | Tie to DoD and ability to deliver Increments |
| **Compliance/security** | Control progress access permissions | Obligation/risk; decision rights and evidence | Clarify source, verify early, handle exceptions via authority |
| **External dependency** | Wait on SSO provider contract confirmation | High wait time, low coding time | Expose blockers, handoff contracts, and escalation points |
| **Learning/spike** | Test new API to assess feasibility | Solution unknown; limit investment | Timebox, stop criteria, and decision log |
| **Maintenance** | Planned library version upgrade | Varying predictability; has risk/regression | Order, test compatibility, and record evidence |

One PBI may carry **multiple traits**: a library upgrade can trigger security obligations; a new user story may require prior research. The table is an **analytical lens**, not a legal taxonomy or Scrum mandate.

### 6.2. Six Attributes to Record per Work Type

1. **Purpose:** create outcome, reduce risk, operate, recover, or test a hypothesis?
2. **Clarity:** are there reliable acceptance criteria or finish conditions yet?
3. **Predictability:** are arrivals and effort fairly steady or highly volatile?
4. **Urgency:** if it waits until the next planning cadence, what is the consequence?
5. **Dependencies and handoffs:** who is needed, what permissions, how much context?
6. **Quality sensitivity:** does it affect data, security, experience, or obligations?

A verified security bug may need immediate priority even if hard to predict; a "update description" task can run in normal flow. **Difficulty does not automatically equal urgency.**

### 6.3. Discovery Does Not Necessarily Output Code

Suppose the Product Owner asks: "Why do many learners start studying but not finish?"

A discovery PBI might output:

- Definition of cohort and sufficiently trustworthy data sources.
- Observation/interviews with several learners in an appropriate manner.
- Distinguishing hypotheses: lesson difficulty, progress saving, study reminders, mismatched expectations.
- Proposal for **a small product experiment** and how to check outcomes.

If learners actually need a fix for data currently being lost, the team must address quality per policy; **discovery must not be used to delay protecting users**.

For discovery work, do not treat "no code" as failure, yet set **investment caps, conclusions, and next decisions** so discovery does not turn into endless activity.

### 6.4. Scheduled Work vs. Random Work Differ

Two requests both relate to operations:

- **Periodic configuration renewal:** predictable by schedule and preparable in advance.
- **Partner API suddenly rejects all requests:** unpredictable and can become an incident.

Therefore, do not label all operations "unplannable." Part of it can enter the backlog by schedule, be automated, or standardized to reduce variability.

### 6.5. Risks of Using a Single Undifferentiated Channel for All Work

If everything enters one backlog without policies:

- Real incidents may be buried under feature requests.
- High-long-term-value features get dropped for "urgent" tickets of unclear impact.
- Research spikes get judged by number of features shipped.
- Compliance work gets pushed to the end because it adds no new UI.
- Partner-blocked work gets disguised as "Developers are slow."

You can use **one board with explicit work types and policies**, or separate streams with **coordination mechanisms**. Separating tools does not require splitting one product into isolated teams.

## 7. Handoff Capability: An Often Underestimated Axis

### 7.1. A Handoff Transfers Ability to Act, Not Just a Ticket

A good handoff answers:

> "Does the recipient have sufficient **goal, decisions, permissions, true state, evidence, knowledge, and finish criteria** to continue safely without reinvestigating everything?"

If a ticket says "finish the rest" with no links to the API contract, tests, and blockers, moving statuses on a board only creates **an illusion of moving work**.

**Good handoffs do not require passing through as many people as possible.** For complex decisions, keeping someone with end-to-end context or pairing can cost less than passing across multiple roles.

### 7.2. Six Dimensions for Assessing Handoffs

| Dimension | Question | Risk Example |
|---|---|---|
| **Goal and scope** | Does the recipient understand the outcome to build and what is intentionally out of scope? | Adding unrequested scope or skipping key risks |
| **Knowledge and decisions** | Are acceptance examples, specs, ADRs, and decision authorities present? | Two places using two definitions of "Saved" |
| **Status and evidence** | Which tests ran; does the PBI meet DoD; which CI build is linked? | Confusing PR approved with Increment Done |
| **Permissions and resources** | Are environments, test data, and valid permissions available? | Recipient waits all day for an admin account |
| **Dependencies and contacts** | Waiting on whom, why, and what response milestone? | Ticket bounces between UI–API–partner |
| **Sliceability and reversibility** | Can a valuable slice be delivered and verified independently? | Entire system must change before anything can be verified |

**Do not evaluate handoffs solely by document quality.** A polished wiki page cannot compensate for missing test permissions or depending on the only person authorized to make a business decision.

### 7.3. Illustrative Handoff Assessment Scale

| Level | Observed Description | Appropriate Action |
|---|---|---|
| **0 — Cannot hand off safely** | Missing essential permissions, scope, decisions, or evidence | Do not pass as Done; resolve blockers first |
| **1 — Dependent on original owner** | Ticket exists but recipient must call back to understand most context | Pairing, add examples and decision sources |
| **2 — Assisted handoff** | Descriptions/evidence exist, but questions remain for original owner | Timeboxed sync, checklist-backed handoff |
| **3 — Relatively independent handoff** | Recipient can continue well-defined work with proper permissions and tests | Pull by capacity, update blockers and results |
| **4 — Standardized repeatable work** | Clear inputs/finish criteria; reliable verification tools | Appropriate self-service/automation and exception monitoring |

This is a **self-designed practical scale**, not an official Scrum or Kanban scale. Do not use it to **grade employees**; use it to identify work that needs fewer dependencies.

### 7.4. Example: Same API Change, Two Ways to Hand Off

**Weak handoff:**

> "Save progress API is done, frontend please continue."

**Actionable handoff:**

~~~yaml
# Illustrative handoff card, not a mandatory standard.
pbi: "LEARN-42 — Resume lesson"
purpose: "Learners receive reliable save status"
current_state: "Backend merged, PBI does not yet meet DoD"
source_of_truth:
  acceptance_criteria: "AC-07"
  api_contract: "progress-api-v2"
  decision: "ADR-012"
verified:
  - "Unit tests for CONFIRMED, FAILED, UNKNOWN"
  - "Contract checks in linked build"
not_yet_verified:
  - "Integration test with database on staging environment"
  - "Frontend handling UNKNOWN semantics accurately"
blocker: "Integration environment currently unavailable"
handoff_to: "Recipient confirmed to have appropriate permissions and capacity"
next_steps:
  - "Check integration results once environment is restored"
  - "Build UI slice and test UNKNOWN state"
quality: "Do not move to Done before meeting Definition of Done"
~~~

There is no need to create a separate YAML file in real work; this information fits inside **existing tickets/PRs**. What matters is that the recipient sees **what is known, what is unknown, and the safe next step**.

### 7.5. Handoff Capability and Batch Size

A three-week PBI touching ten services without integration is usually harder to hand off than three small slices with clear contract interfaces, tests, and criteria.

However, **do not artificially slice** into dozens of "rename function" tickets that deliver no value and cannot be verified independently. The goal is **vertical slices small enough to reach Done**, not inflating card count.

### 7.6. Handoff Cost Can Exceed Documentation Cost

A handoff can cost:

- Time for the recipient to reconstruct the problem.
- Time for the sender to answer follow-up questions after handing off.
- Missed chances to catch bugs early when context is fragmented.
- Wait time for permissions or specialists.
- Rework risk from divergent interpretations.

In operational data, **direct time writing handoff notes** is not the full cost; also examine **work item age, rework, and quality**.

### 7.7. Time-Zone Distribution Differs from Lack of Handoff Capability

A team spread across two regions can still perform well if:

- API contracts and decisions have current sources of truth.
- PRs are small, tested, and describe risks.
- Review ownership and working-hour response expectations are clear.
- Work not meeting DoD is never handed off as Done.

Conversely, a co-located team can still stall if everything lives in one person's head. **Geography is one factor, not the sole explanation for poor handoffs.**

## 8. Mapping Workflow and Wait Points

### 8.1. Status Columns Must Describe Real Work

Example Definition of Workflow for a team:

~~~text
Ready
  Has goal, work type, acceptance criteria / finish conditions.
In Progress
  Actively creating changes or investigating; counts toward WIP.
Review / Verify
  Waiting for or undergoing review/testing; still counts toward WIP.
Blocked
  Has explicit impediment; still open work; do not remove from WIP.
Done
  Meets applied Definition of Done / finish standard.
~~~

A team may define a different workflow; states need **clear transition policies and trustworthy data**. If a support ticket only requires providing information, its completion criteria differ from a software Increment, yet the work type being measured must still be clearly defined.

### 8.2. Visualizing Dependency Flows

~~~mermaid
flowchart LR
    A["New demand"] --> T{"Triage type and impact"}
    T -->|"Incident"| I["Respond per policy"]
    T -->|"Feature / discovery"| P["Product Backlog and goals"]
    T -->|"Support / ops"| S["Service flow"]
    T -->|"Dependency"| X["External wait with owner"]
    P --> R["Execute / verify"]
    S --> R
    X --> R
    I --> R
    R --> Q{"Done criteria met?"}
    Q -->|"Not yet"| B["Blocked / fix / keep checking"]
    B --> R
    Q -->|"Met"| D["Completed / Increment / service outcome"]
~~~

**Distinguish user-value work from service tickets** when aggregating throughput; mixing them into one count creates forecasting illusions.

### 8.3. Blocked Work Differs from Actively Developed Work

An item waiting two days for specialist confirmation may **take few coding hours** yet still extend time to value. If the team only asks "who is busy?" rather than "what is waiting?", blockers stay hidden.

Display:

- **Wait reason:** decision, environment, review, external service, data.
- **Time waiting started.**
- **Person/contact authorized to resolve it.**
- **Condition to unblock.**
- **Impact on Sprint Goal or users.**

Do not automatically start five new PBIs whenever one item is blocked; that can raise **WIP and context-switching load** without resolving the bottleneck.

### 8.4. Kanban Metrics That Require Consistent Definitions

| Metric | Definition | Question It Helps Answer |
|---|---|---|
| **WIP** | Work items started but not yet finished in the workflow | Is there too much unfinished and waiting work? |
| **Throughput** | Number of work items completed in a period | Is delivery flow steady, per work type? |
| **Cycle time** | Elapsed time from start to finish of Done items | How long does completed work typically take? |
| **Work item age** | Elapsed time an open item has spent since starting | Which items are aging and need intervention? |
| **SLE** | Service Level Expectation: history-based expectation for item completion time, usually with an associated percentile | Is the current item exceeding flow expectations? |

An SLE is a **probabilistic expectation**, not automatically a **contractual SLA** or guaranteed promise for every ticket.

Example a team might use:

> "Based on historical data for work type A, roughly **85%** of items completed within **8 working days or less**."

This is an **illustrative example**, not a universal benchmark; item type, measurement points, historical window, and representativeness must be defined. Do not infer that every new item will definitely finish in eight days.

### 8.5. Continuous Flow Can Maintain Long-Term Direction

A team using Kanban does not merely "pick the ticket that waited longest." They still need:

- A clear **product or service goal**.
- Ordering rules across features, support, and risks.
- Cadences to evaluate product demand and outcomes.
- Policies for incidents/urgent work.
- Engineering practices to protect quality.

**No Sprint does not mean no planning.** Conversely, having Sprints does not mean demand is predictable enough for high-quality planning.

## 9. Selection Matrix by Interruption Frequency, Work Type, and Handoffs

### 9.1. Typical Scenarios and Candidate Hypotheses

| Context | Key Characteristics | Approach to Consider | What to Watch Out For |
|---|---|---|---|
| Product development with clear goal, mostly proactive work selection | Viable Sprint Goal, few true cut-ins | **Scrum** with small PBIs, DoD, and feedback | Pushing testing to Sprint end or rigid Sprint Goals |
| Continuous support/ops stream, unpredictable arrivals | Diverse requests, uneven arrival timing | **Kanban** with explicit policies, WIP, and per-type SLE | Chasing every ticket without evaluating value and risk |
| One team with features and occasional incidents | Has Product Goal yet must handle incidents | **Scrum + Kanban practices** and transparent triage | Using an "urgent" lane to push all requests through |
| Many small repeatable requests, strong handoffs | High standardization potential | **Flow/pull + automation** where valid | Dropping quality controls during automation |
| High-uncertainty research work | Cannot commit to a solution yet, can cap learning time | **Discovery timebox** feeding results into backlog/flow | Calling work "research" so it never concludes |
| Frequent severe incidents, weak handoffs | Both volatile and reliant on one person's knowledge | **Stabilize response, share knowledge, tests, reviews** before debating framework labels | Switching from Scrum to Kanban while incidents and bottlenecks stay unchanged |
| External partner/control dependencies | Work mostly consists of waiting for decisions | **Visualize flow, handoff/evidence, escalation**, alongside Product Goal | Grading Developers by external wait time |
| High-risk work requiring independent review | Handoffs need evidence, permissions, and standards | **Risk-based controls integrated into workflow** | Cutting mandatory approvals to raise throughput |

The matrix offers **hypotheses to test**, not rules deriving a framework from a few checkboxes.

### 9.2. A Chosen Option Must Also State What Is Out of Scope

Example:

> "The team keeps a Sprint Goal for the learning flow, while applying clear triage and WIP policies for incidents. We will **not** spin up a separate 24/7 on-call team without formal need/resources. We will **not** count routine support tickets toward feature velocity. We will review after three Sprints based on outcomes and workload."

Stating **limits and trade-offs** prevents the team from unconsciously drifting into another model.

### 9.3. Avoid Confusing Scrum, Kanban, and XP

- **Scrum:** framework with accountabilities, events, artifacts, and commitments; includes Sprint Goal, Product Goal, Increment/DoD.
- **Kanban:** method for managing **workflow**, defining and visualizing workflow, controlling WIP, measuring flow, and improving policies.
- **XP (Extreme Programming):** set of values/principles/engineering practices such as TDD, CI, pair programming, refactoring, and small releases to deliver software more safely.

They address **different layers of questions**. A Scrum Team can apply Kanban strategy to optimize flow and use XP to reduce technical risk. Never reduce them to "Scrum = meetings," "Kanban = board," "XP = just writing tests."

## 10. When Is Scrum Useful and How Does It Adapt to Interruptions?

### 10.1. What Value Does a Sprint Goal Create?

In Scrum, a Sprint creates a fixed-length cadence for **inspection and adaptation**, of one month or less. The **Sprint Goal** creates shared purpose; the **Sprint Backlog** comprises the Sprint Goal, selected Product Backlog Items, and an actionable plan; the **Increment** must meet the Definition of Done (DoD).

Scrum is beneficial when:

- The team has a relatively clear **product goal** over the short term.
- It can select **a set of PBIs fitting capacity** toward a Sprint Goal.
- Regular moments are needed to inspect the Increment and gather stakeholder feedback.
- The team has sufficient authority, knowledge, and collaboration to **create a usable Increment**.
- Unplanned demand can be **triaged** and handled without turning every day into a Sprint Goal change.

**A Sprint Goal is not a checklist of every ticket that must finish**; it is a guiding objective allowing scope adaptation as learning grows.

### 10.2. Scrum Does Not Promise "Zero Cut-Ins"

According to the 2020 Scrum Guide, during a Sprint:

- **No changes are made that would endanger the Sprint Goal**.
- **Quality does not decrease**.
- The Product Backlog is refined as needed.
- Scope may be clarified and renegotiated with the Product Owner as more is learned.

This differs from the misconception "once in a Sprint, new work is strictly forbidden." When a **severe incident** occurs, the team must act according to risk and policy, while transparently communicating the impact on the Sprint Goal and adjusting the plan with the Product Owner.

Only the **Product Owner** has the authority to cancel a Sprint if the Sprint Goal becomes obsolete; this differs from normal Sprint Backlog adaptation or incident response.

### 10.3. Designing an Incident Stream Within a Scrum Team

The team can establish policies:

| Signal | Illustrative Response | Plan Impact |
|---|---|---|
| Low-impact display bug | Log in backlog, Product Owner orders it | Does not cut into the Sprint automatically |
| Bug affecting one segment with a workaround | Triage risk level, decide when to handle | May negotiate Sprint Backlog adjustment |
| Learners losing progress widely | Respond per policy, assign accountable responder | Transparent, prioritize protecting users, assess Sprint Goal |
| Routine SSO configuration request | Support stream or ordered PBI | Avoid pulling Developers out of Sprint unnecessarily |
| Red CI blocking current Increment | Handle quality within workflow | Do not report Done while DoD is unmet |

A good triage policy reduces **fake emergencies**, without blocking real urgent response.

### 10.4. Capacity Considerations and Sprint Planning

When incidents recur yet consume a bounded share of capacity:

- Use historical data to **avoid planning features up to 100% of nominal capacity**.
- Check whether support rotation staff can work on easily pausable, low-dependency PBIs.
- Choose a Sprint Goal achievable despite observed uncertainty.
- Keep PBIs small and WIP low so interruptions do not leave many half-done branches.
- Track Goal achievement and impact on quality.

**There is no Scrum rule requiring "20% time reserved for support."** Any percentage is only a data-informed hypothesis that must be adjusted.

### 10.5. When Does Scrum Stop Providing Enough Benefit?

If multiple consecutive Sprints consist solely of unpredictable incidents and urgent tasks, and the Sprint Goal is repeatedly invalidated despite triage, slicing, and engineering improvements, the team should **re-examine how demand flows are organized**.

Still, analyze carefully:

- Do incidents belong to **one product and the same root risk** needing remediation?
- Is support routing pulling the wrong people?
- Can the Product Owner prioritize eliminating incident root causes instead of always shipping new features?
- Should **response capacity** be separated or rotated under valid policy?
- Does the team need **Kanban flow** for this work type while keeping a Product Goal?

Do not switch methods merely to avoid fixing a recurring quality problem.

## 11. When Is Kanban Useful and What Policies Are Needed?

### 11.1. Kanban Is Not Just a Three-Column Board

Kanban helps define, visualize, and manage a **Definition of Workflow**, control WIP, and measure flow for improvement.

A workflow can describe:

- **Work item types** and when each type is accepted.
- **Start and finish points** for work items.
- **States** for active work, review, blocked, and Done.
- **WIP control** (limits, policies).
- **Explicit policies** for pulling, ordering, resolving blockers, and exceptions.
- **Service Level Expectation (SLE)** grounded in data.

A colorful board lacking column-exit criteria, a clear meaning of Done, WIP limits, or metrics will barely help the team learn from workflow.

### 11.2. Flow Helps When Requests Arrive Unevenly

A team handling support and incidents may not be able to batch demand into stable two-week packages. With Kanban, they can:

- Recognize continuous demand and **pull when capacity is available**.
- Rank by **impact, urgency, and service policy**.
- Focus on **finishing** before starting too much work.
- Spot items **open too long** to help clear blockers.
- Forecast using historical data instead of cramming everything into a Sprint.

**Continuous flow does not mean working on every new item immediately.** Triage and WIP policies protect finite capacity.

### 11.3. How WIP Limits Reduce Context-Switching Costs

Suppose three Developers are juggling eight PBIs while PR reviews and tests sit waiting.

Instead of starting three more items, they can try:

1. Limiting work in progress by workflow and capacity.
2. When at the limit, prioritizing **helping with reviews, testing, or unblocking**.
3. Never removing blocked tickets from WIP to free slots.
4. Reviewing throughput, work item age, and DoD during the trial.

A WIP limit is **not "one ticket per person."** Pairing or parallel work is sometimes helpful; limits are chosen and adjusted through real observation.

### 11.4. Kanban Cadences and Prioritization Decisions

You do not need Sprints to hold review points:

| Review Type | Question | Who Should Join |
|---|---|---|
| **Demand triage** | Is this truly urgent or a standard request? | Designated triage lead per policy |
| **Replenishment** | When capacity opens, which item should be pulled per Product Goal/risk? | Prioritization owner and delivery team |
| **Flow review** | Which work item age, WIP, and blockers are at risk? | Workflow owner and people able to remove impediments |
| **Service delivery review** | Are forecasts/SLE, service quality, and feedback aligned? | Service delivery team and relevant stakeholders |
| **Improvement review** | Did testing the new policy improve flow? | Execution team and people authorized to change policies |

Names and cadences may vary; do not treat these as **Scrum Events** or mandatory rules for every Kanban implementation.

### 11.5. Be Careful with SLEs and Deadline Commitments

Example historical SLE:

> "For type B defect PBIs completed during the observation period, 85% had a cycle time of six working days or less."

This is an **expectation**, not a guarantee that every incoming PBI will finish in six days. Check:

- Are work types similar?
- Does the historical window reflect current capacity?
- Has demand composition changed?
- Are there unusual incidents or new dependencies?
- Did "Done" truly follow DoD?

When an obligation has a real contractual deadline, an SLE **does not replace** committed schedules, accountability, or risk mitigations.

### 11.6. Kanban Pitfalls When Product Direction Is Missing

If everyone optimizes only for throughput:

- Small, low-value tasks get picked to inflate Done ticket counts.
- Hard items critical to the Product Goal get neglected.
- Work fixing root causes of incidents is not prioritized.
- Every hour is consumed by easy support tickets that do not improve outcomes.

Therefore, **value and risk prioritization principles** must run alongside flow; never use throughput as the sole measure.

## 12. XP: Reducing Interruption and Handoff Costs at the Engineering Layer

### 12.1. Coordination Frameworks Are Not Enough When Code Is Hard to Change

If every small change causes regressions due to missing tests, every PR waits on one person, or integration happens at month-end, the team will stall under either Scrum or Kanban.

**Extreme Programming (XP)** supports technical change and fast feedback:

| Practice | Helps with Interruptions | Helps with Handoffs |
|---|---|---|
| **TDD** | Small-rule checks allow safe edits | Tests express behavior recipients can run |
| **Continuous Integration** | Catches conflicts early when switching/merging | Versioned builds/tests create shared evidence |
| **Pair programming** | Two people tackle hard bugs, reducing single-person dependency | Transfers knowledge during work transitions |
| **Refactoring** | Code stays cleaner under frequent edits | Easier for newcomers to understand and modify |
| **Simple design** | Avoids heavy design before feedback | Change boundaries stay small and explainable |
| **Small releases** | Limits blast radius if rollback is needed | Clear outcomes per slice |
| **Collective code ownership** | Others can step in per capacity | Reduces silos while keeping quality standards |
| **Sustainable pace** | Prevents overload → bugs → incidents → overload loop | Handoffs do not turn into 24/7 firefighting |

**XP does not triage incidents or order the Product Backlog by itself.** It is a crucial part of the solution when switching costs and technical quality destabilize workflow.

### 12.2. Tests Enable Plan Changes but Have Limits

Example TDD for a small rule:

~~~java
// Standalone Java example illustrating business conditions.
// Does not replace real security/DB/API verification.
enum SaveResult { CONFIRMED, FAILED, UNKNOWN }

final class SaveStatus {
    static String message(SaveResult result) {
        return switch (result) {
            case CONFIRMED -> "Saved";
            case FAILED -> "Unable to save";
            case UNKNOWN -> "Save result not yet confirmed";
        };
    }
}
~~~

Checks should ensure **UNKNOWN never reports "Saved."** Even so, unit tests for this function **do not prove real data was persisted or API permissions are right**. Choose contract/integration/E2E tests according to risk.

### 12.3. Pairing Does Not Mean Every Task Requires Two People

Pairing can be especially valuable when:

- An incident touches code only one person understands.
- A design decision with many exceptions needs review.
- A new member needs to learn product boundaries.
- Cross-team handoffs cause repeated misunderstandings.

Timebox sessions, state the goal, and leave behind **tests/PRs/decision logs**. Do not pull everyone onto long calls as a substitute for clarifying work.

### 12.4. Refactoring and Quality Prevent Future Interruptions

If the same service repeatedly generates incidents:

1. Mitigate current impact according to urgency.
2. Run a post-incident review on root cause and detection.
3. Add valuable quality improvements to the backlog.
4. Slice changes while keeping the system running.
5. Check incident recurrence, cycle time, and changeability.

Only applying "quick patches" repeatedly without capacity for **root causes** keeps interruption frequency permanently high; conversely, demanding a full rewrite before addressing active harm is also inappropriate.

## 13. Hybrid Approaches: Avoid Picking a Label Instead of Designing

### 13.1. Scrum Combined with Kanban Practices

A Scrum Team can:

- Keep **Product Goal, Sprint Goal, Sprint Review, and Retrospective**.
- Use a **board reflecting real workflow**, not just To Do/In Progress/Done.
- Limit WIP where helpful to finish PBIs early.
- Monitor throughput, cycle time, work item age, and blockers within Sprints.
- Maintain clear incident triage policies and respond by risk.
- Use XP to test and integrate frequently.

This **does not require dropping Scrum**, yet the team must preserve accountabilities and commitments rather than turning Sprints into "run continuous tickets and report to management at Sprint end."

### 13.2. Kanban Flow for Support, Scrum Cadence for Product: Needs Clear Boundaries

An organization may choose:

- Product team focuses on Increments and user outcomes.
- Service desk receives, triages, and handles support along a workflow.
- Severe incidents have a mechanism to pull product specialists when truly needed.
- Work items exceeding tier authority are **handed off with context**, not bounced like ping-pong.

Risks:

- Support silo stops sharing systemic root causes with the product team.
- Product Developers lose direct touch with user pain points.
- Root-cause-fix PBIs never get prioritized.
- Handoffs increase and wait times grow.

Therefore, if splitting streams or capacity, establish **learning loops and end-to-end accountability**, not just ticket forwarding.

### 13.3. One Team, Multiple Service Types: Watch for Hidden WIP

A team can use **lanes by work type** with distinct policies, while total member capacity remains one pool:

| Lane | Illustrative Policy | Risk |
|---|---|---|
| Feature | Small PBIs, goal-focused, DoD | Features constantly interrupted if urgent lane is uncapped |
| Standard support | Triage, self-service, or pull by capacity | Small tickets consume all time if unrouted |
| Incident | Severity policy, authorized response | Every request gets labeled incident to jump the queue |
| Discovery | Timebox, learning criteria, next decision | Research has no endpoint |
| Compliance | Verified source and evidence | Review becomes a bottleneck at the end of flow |

**Five lanes do not create five teams.** If total WIP exceeds handling capacity, unfinished work still grows. Monitor **overall flow and real capacity**.

### 13.4. "Scrumban" Is a Practice Label, Not a Single Standard

In practice, many combinations of Scrum and Kanban are called **Scrumban**, yet implementations vary widely. Do not assume having an "Expedite" column and a daily meeting means following one universal standard process.

When describing an approach, clearly specify:

- Are there Sprints and a Sprint Goal?
- Who is accountable for **work ordering**?
- How is WIP limited?
- Who triages incidents and orders changes?
- What does Done mean?
- What is the cadence for checking outcomes and adjusting workflow?

**A method name never replaces designing operating policies.**

### 13.5. When Must Organizational Structure Change Rather Than the Board?

If all work passes through one scarce specialist, one shared integration environment, or one understaffed approval group, switching from a Sprint board to a Kanban board will not make the bottleneck disappear.

Consider:

- Building review/pairing capability and reducing single-person knowledge.
- Agreeing on response SLAs and handoff contracts with dependent teams.
- Automating repetitive checks and fixing flaky tests.
- Negotiating environment and access permissions per policy.
- Adjusting Product Goal scope, capacity, or service responsibilities.

The Scrum Master can help remove organizational impediments in Scrum; resource and policy decisions still require **authorized decision-makers**.

## 14. Capacity Allocation When Demand Cannot Be Forecast with Certainty

### 14.1. Capacity Differs from Throughput and from Commitment

- **Capacity:** actual time/people capacity available for work in a period after leave, support, and constraints.
- **Throughput:** number of work items completed in a period along a defined workflow.
- **Forecast:** prediction of how much work can finish or when, with uncertainty.
- **Commitment in Scrum:** Product Goal, Sprint Goal, and DoD tied to artifacts; **not synonymous with a rigid promise on every estimated ticket**.

Do not treat velocity or story points as **absolute hours**. Teams differ in work classification and sizing.

### 14.2. Capacity Calculation Example with Hypothetical Data

Suppose over two weeks a team has **240 allocatable working hours** after subtracting leave and fixed obligations. Observing four recent cycles:

| Cycle | Direct Reactive/Support Effort | Share of Hypothetical 240 Hours |
|---|---:|---:|
| A | 18 hours | 7.5% |
| B | 42 hours | 17.5% |
| C | 28 hours | ≈ 11.7% |
| D | 64 hours | ≈ 26.7% |

Mean direct reactive effort:

\[
\frac{18+42+28+64}{4} = 38\text{ hours/cycle}.
\]

Assuming equivalent nominal capacity and valid data, 38/240 ≈ **15.8%**. Yet cycle D required 64 hours, so **planning all remaining 202 hours as a guaranteed commitment** would be illusory.

The 38-hour figure is only **historical information, not the "right" buffer quota for the future**. Account for seasonality, response policies, context-switching drag, and quality.

### 14.3. Planning with Scenarios Instead of a Single Certain Number

Three scenarios can be modeled:

| Scenario | Hypothetical Unplanned Demand | Plan Approach |
|---|---|---|
| **Light** | Few incidents; support contained in its own tier | Continue ordered PBIs, keep DoD |
| **Typical** | Near reasonable historical range | Sprint Goal / flow capacity with reserve and moderate WIP |
| **Heavy** | Major incidents consume large capacity | Triage, respond, adjust scope, and communicate forecast transparently |

Do not view "reserve" as **idle wasted time**. When no incident occurs, the team pulls prioritized work, tests, environment improvements, or appropriate discovery.

### 14.4. Support Rotation Mechanism

Some teams trial a **support rotation**:

- One person or small group handles routine support on schedule.
- Clear criteria exist to pull extra specialists when risk exceeds capacity.
- The on-rotation person picks work with appropriate **pause/handoff capability**.
- Sufficient runbooks/docs and verification permissions exist.
- After-hours on-call duties are governed by separate policy, not imposed automatically on the whole team.
- Post-incident reviews turn into risk-reduction backlog items.

This experiment can protect focus time, yet carries the risk of **isolating the rotation person or lacking response skill**. Monitor load and quality.

### 14.5. Do Not Create "Pretty History" by Stripping Incidents from Data

If you only measure feature throughput and strip out all incident hours, forecasts turn overly optimistic. Conversely, mixing tiny support tickets with complex PBIs into one throughput count makes forecasting features hard.

Publish **work types, start/finish points, homogeneity, and exclusions**; use metrics to learn, not to pressure individual productivity.

## 15. Urgent Classification Policies and Service Ordering

### 15.1. "High Priority" Differs from "Must Cut In Now"

A Product Backlog Item vital to the Product Goal may be **high priority without needing to halt active work this hour**. A rare incident may require immediate action because it is actively losing data.

Before cutting in, ask:

- Which users/operations are impacted, with what evidence?
- If it waits until the next ordering cadence, what harm could occur?
- Is there a **mitigation** that avoids pulling the whole team?
- Who holds authority to confirm incident severity or obligation?
- Which in-progress PBIs are interrupted and what is the impact on the Sprint Goal?
- Are there quality, security, data, or urgent notification rules?

**High value** and **time urgency** are two separate dimensions. Never use the word "urgent" to bypass the Product Owner or workflow policy.

### 15.2. Service Classes Commonly Discussed in Kanban

In Kanban community practice, **classes of service** are sometimes used, such as:

| Illustrative Class | When Appropriate | Necessary Policy |
|---|---|---|
| **Expedite** | Significant cost of delay; must be handled ahead of standard flow | Who can tag, entry/exit criteria, capacity cap, post-review |
| **Fixed Date** | Confirmed binding date | Verify date, required deliverable, progress, delay risk |
| **Standard** | Regular work ordered by value/risk | Pull by order and WIP |
| **Intangible** | Tech-debt or long-term risk reduction prone to postponement | Capacity allocation policy based on impact so it is not forgotten |

**These four classes are not mandatory in the Kanban Guide.** Teams can design different classes or skip labels; what matters is **explicit, inspected, and adapted policies**.

### 15.3. Curb Abuse of Expedite

If every ticket gets tagged **Expedite**, the label loses meaning and other important items stall indefinitely.

An illustrative policy:

1. Tag Expedite only when **impact and time criteria** are verified.
2. Specify **authorized triage role(s)**.
3. Make paused work items and opportunity cost visible.
4. Never lower **Definition of Done, quality gates, or mandatory controls**.
5. Conduct a post-incident review after resolution; address root causes of recurrence.
6. Review expedite volume and impact on other streams during reviews.

Do not set a rigid cap like "only one real incident per Sprint" if a worse outage occurs. You may **limit expedite WIP by capacity**, while incidents exceeding response capacity require **escalation and organizational action**, not ignoring harm.

### 15.4. Distinguishing Incidents from Product Requests

Examples:

| Arrival | Reasonable Triage | Remember |
|---|---|---|
| Learners have verified, ongoing progress loss | Incident per policy; protect users and remediate | Do not wait for perfect statistics before stopping harm |
| Someone suggests adding gamification | Product idea; assess demand before prioritizing | One person's request does not automatically become urgent |
| SSO partner announces a confirmed scheduled API change | Dependency / fixed-date work if contractually aligned | Prepare early, track contract, and verify |
| A flaky test repeatedly blocks merges | Engineering quality issue | Can prioritize fixing to stop recurring disruptions |
| Requirement to prove access control with a real deadline | Confirmed constraint needing controls/evidence | Do not score it like a cosmetic feature |
| Customer wants it "fixed by 15:00" without stating impact | Clarify and negotiate | A wished-for deadline is not automatically a binding obligation |

### 15.5. Keep Triage Policies Connected to the Product Goal

After resolving an incident, ask:

> "What conditions allowed this incident to recur? Should fixing the root cause be prioritized ahead of new features to protect the Product Goal?"

If you only close tickets one by one, the team can burn all capacity on preventable outages. **Incident data is an input to Product Backlog management**, not merely an operations report.

## 16. Reducing Handoff Costs Across Roles, Teams, and Partners

### 16.1. Four Common Handoff Patterns

| Pattern | Context | Risk | Adjustment |
|---|---|---|---|
| **Developer → Reviewer** | PR needs inspection | Huge PR/missing tests, reviews stall across time zones | Small PRs, describe why/risk, complete checks before review |
| **Product → Developers** | Clarifying business rules | Unresolved assumptions, missing examples | Acceptance examples, Product Goal, open questions |
| **Support → Engineering** | User ticket exceeds tier-1 capability | Missing repro steps, impact, or version | Triage template, safe logs, impact, urgency |
| **Team → Partner/specialist** | API contract or approval | Unclear decision-maker, wait time, and contract source | Handoff with scope, evidence, milestones, escalation |

**Not all handoffs can be eliminated.** The challenge is ensuring **information and ability to act** are not lost at transfer points.

### 16.2. Handoff Template for Blocked Work

~~~text
PBI / INCIDENT:
Product or service goal:
Work type / impact level:
Outcome/confirmation needed from recipient:
In scope and out of scope:
True state / work completed so far:
What is verified (links to permitted tests, builds, logs):
Unknowns or assumptions:
Blocker and timestamp when waiting began:
Impact of waiting:
Contact and decision authority:
Target response time with time zone / rationale:
Safe parallel work possible while waiting:
Finish conditions / DoD:
~~~

The template can live inside the ticket or PR; **do not generate extra files just to prove a handoff occurred**.

### 16.3. Frontline Tiers and Escalation

A team can design **intake tiers**:

- Documented questions can be resolved by support staff without pulling Developers.
- Complex tickets escalate with **context and evidence**, not just "customer reported a bug."
- Incidents route by impact level to the right responders.
- Recurring issues trigger **documentation, self-service tooling, or product fixes**, not just hiring more support staff.

Separating frontline intake must not **cut Developers off from user feedback**; maintain learning paths from support into the Product Backlog and Sprint Review / flow reviews.

### 16.4. Handoffs Across Time Zones

In distributed teams:

- Specify **explicit date/time/time zone**, never just "tomorrow afternoon."
- Distinguish normal response times from formal on-call duties.
- State **untested parts** explicitly rather than saying "done."
- Do not treat meeting absentees as having agreed.
- Keep current contracts/specs/decision logs in one accessible source.
- Rotate synchronous meeting schedules when regions share the burden.

Avoid applying **follow-the-sun** mechanically to deep, poorly understood investigations, because passing across multiple people can consume more time rebuilding context than it saves.

### 16.5. Synchronous vs. Asynchronous Communication by Ambiguity

| Situation | Suggested Mode |
|---|---|
| Reviewing a small PR with clear tests and risks | Async in PR |
| Finalizing an API rule with three poorly understood exceptions | Brief prepared sync call, then log decision |
| Asking partner to confirm an OAuth/SSO case | Async with examples and response milestone; sync if back-and-forth drags |
| Active high-harm outage | Incident coordination per policy |
| Routine status updates | Board/ticket; no separate status meeting needed |
| Debugging why a bug reproduces on only one machine | Synchronous pairing/debugging if helpful |

**Async-first does not mean never meeting.** Sync adds value when preventing multiple rounds of misunderstanding; async adds value when the topic is clear and focus time should be protected.

### 16.6. Access Permissions and Controls Also Determine Handoff Capability

A fully documented ticket still cannot advance if the recipient:

- Lacks permission to run integration tests.
- Is not permitted by policy to view logs.
- Has no safe environment to reproduce the issue.
- Needs security/compliance approval from another authority.

Never "solve" this by sending credentials or learner data over private chat. **Resolve permissions and dependencies legitimately**, making wait times visible in the workflow.

### 16.7. When Should You Not Hand Off?

Some tasks carry **too high a context-splitting cost**:

- Investigating a race condition without clear reproduction steps.
- Architectural design with unsettled trade-offs.
- A major incident needing one coordinator to maintain decision continuity.
- Complex business analysis with many exceptions and no reference source yet.

Keep the person who deeply understands it **owning the investigation thread**, while pairing to spread knowledge, updating logs, and gradually making the work **handoff-ready in the future**. Never enforce a "must hand off work every day" mandate just to make the board look busy.

## 17. Case Study: An Online Learning Team with Repeatedly Disrupted Sprints

### 17.1. Context and Goal

A Scrum Team owning the learning platform has a **Product Goal**:

> "New learners can reliably start, save, and resume their first lesson, increasing seven-day learning completion."

The team includes a Product Owner, Scrum Master, and Developers across UI, backend, and testing/ops. Real demand consists of three streams:

1. **Feature delivery:** improving progress saving, designing resume-lesson experience, and measuring completion.
2. **Reactive work:** production bugs, support questions, blocked CI, and configuration changes.
3. **External work:** partner SSO integration requiring API contract approval and staging permissions.

Previously the team ran two-week Sprints; each incident forced multiple people off features. Several PBIs carried over to the next Sprint waiting on review and integration.

### 17.2. Initial Data: Four Illustrative Cycles

**All numbers in this case study are hypothetical for practice.** Here a "cycle" corresponds to a two-week interval; PBIs are counted under the same illustrative definition.

| Indicator | Cycle 1 | Cycle 2 | Cycle 3 | Cycle 4 |
|---|---:|---:|---:|---:|
| Allocatable team capacity | 240 hours | 240 hours | 240 hours | 240 hours |
| Direct reactive/support effort | 18 hours | 42 hours | 28 hours | 64 hours |
| Incidents pulling Developers off features | 0 | 2 | 1 | 3 |
| Feature PBIs started | 8 | 9 | 7 | 10 |
| Feature PBIs meeting DoD | 6 | 6 | 6 | 4 |
| Feature PBIs still open at cycle end | 2 | 3 | 1 | 6 |
| PBIs blocked by partner/CI > 2 days | 1 | 2 | 2 | 4 |
| Sprint Goal met per team assessment | Yes | Yes, scope adjusted | Yes | No |

**Do not infer from the table that:**

- The three incidents in cycle 4 were the sole cause of missing the Sprint Goal.
- Reactive effort equals total disruption cost; context switching and queues are not fully captured.
- Feature PBIs have identical size, risk, or complexity.
- Lower Done count always means Developers worked poorly.
- Keeping Scrum is definitely wrong after just four cycles.

### 17.3. Analyzing Interruption Frequency and Load

Reactive demand varies: 18, 42, 28, 64 hours across cycles; average **38 hours** out of a hypothetical **240 hours**, or about **15.8%** of direct capacity.

However, the observed peak is **64/240 ≈ 26.7%**, excluding time to return to features, regression checks, and waiting on support permissions.

The team noticed:

- Some support requests **could be resolved at tier 1**.
- Some real incidents require UI and API together and cannot wait until next Sprint.
- Several "urgent" items were actually desired feature requests.
- A recurring CI failure caused by shared test data frequently forced Developers to switch tasks mid-stream.

**Initial hypothesis:** with policy-based triage and fewer recurring test failures, the team can better protect the Sprint Goal **without yet abandoning the Scrum cadence**.

### 17.4. Classification and Impact by Stream

| Demand Group | Source | Predictability | Urgency | Handoff | Main Risk |
|---|---|---|---|---|---|
| New progress-save flow | Product Goal, learner feedback | Medium; sliceable into PBIs | Usually not immediately urgent | Medium if API contract/AC exist | Value, DoD, regression |
| Verified progress-loss bug | Production incident | Low; sudden | High by impact | Low in early investigation | Data loss, user harm |
| Button/color change request | Stakeholder feedback | Usually can wait | Low unless special obligation | High | Waste if cutting in |
| Periodic SSO config | Partner/operations | Fairly scheduled | Per real deadline | High once standardized | Permissions and config changes |
| Sudden SSO API contract change | Partner | Low | Depends on impact/contract | Low if decision unclear | Service break, awaiting approval |
| Fix flaky integration test | Internal | Plannable improvement | Urgent if mainline blocked | Medium | Unreliable quality evidence |
| Drop-off learner interviews | Product discovery | Proactively scheduled | Usually does not cut in | Medium via research notes | Misinterpreting user problem |

Thus, a blanket policy "put everything into a Sprint in order" may fail incidents; conversely, "put every request into a FIFO flow" may fail to protect the **Product Goal**.

### 17.5. Assessing Real Handoff Capability

The team examined five situations:

| Work Item | Handoff Observation | Illustrative 0–4 Score | Improvement Priority |
|---|---|---|---|
| SSO config with standard runbook/permissions | On-call handler works independently | 4 | Keep and safely automate repeatable parts |
| Progress-save feature with AC and contract, env-dependent tests | Clear parts can proceed, blocker remains | 2 | Improve environment and tests |
| Progress-loss incident under investigation | Logs only, root cause unknown, needs context owner | 1 | Coordinate incident, pair, log timeline |
| Stakeholder UI change request | Easy to pass description, unclear value | 2 | Clarify outcome; good handoff ≠ high priority |
| Unconfirmed SSO contract change | No decision rights or current spec | 0 | Escalate, fix contract and authority first |

**Key observation:** strong technical handoff capability **does not prove work deserves priority**; poor handoffs **cannot be solved simply by hiring more people**. Separate value, risk, and execution readiness.

### 17.6. Three Hidden Bottlenecks

**Bottleneck A — Unclear triage:** support and the Product Owner could ping any Developer directly. Feature Developers were interrupted even for non-urgent requests.

**Bottleneck B — External SSO decisions:** a ticket moved to In Progress when the team sent an email, then sat there for days. Workflow failed to distinguish **wait time** from **active work time**.

**Bottleneck C — Integration quality:** CI had flaky tests and lacked risk-based contract tests. One small PR pulled several people into debugging unreliable test results.

Switching frameworks alone will not fix all three. You need **triage, handoff, and engineering policies** alongside coordination cadence.

## 18. Selecting an Option and Designing a Two-Sprint Experiment

### 18.1. Comparing Real Options

The Product Owner, Scrum Master, and Developers weigh:

| Option | Expected Benefit | Risks / Trade-offs | Prerequisites Before Trying |
|---|---|---|---|
| **A. Keep Scrum and old habits** | Low change cost, familiar events | Unclear triage, WIP, and flaky tests persist | Only reasonable if data shows temporary blip |
| **B. Switch entire team to Kanban** | Handles continuous demand, exposes WIP/wait and SLE | May lose Sprint Goal focus if not replaced by outcome ordering | Design Product Goal, policies, and new review cadence |
| **C. Keep Scrum, add Kanban flow/policies and XP** | Preserves product cadence; protects incidents via triage and improves tests | Needs improvement capacity and clear responsibilities | WIP, urgent criteria, handoff template, test ownership |
| **D. Split routine support and feature capacity** | Protects focus time, handles repeatable tickets | Risk of silos, losing user feedback, more handoffs | Runbooks, escalation, coordination, enough incident responders |

Do not treat C as "the universal best option everywhere." In this **hypothetical** case study, C is the **least disruptive experiment that directly targets observed causes**, potentially combined with part of D once handoffs are verified.

### 18.2. Testable Decision Statement

> "For the next two Sprints, keep a valuable Product Goal and Sprint Goal; apply clear incident/standard triage policies, prioritizing finishing PBIs before opening more; trial a business-hours support rotation; add contract/integration checks for the progress-save flow and an SSO handoff template. We will measure interrupted work, wait times, quality, and Sprint Goal attainment. After two Sprints we will decide whether to keep, adjust, or test a broader continuous-flow model."

This is an **operational hypothesis**, not declaring "we chose Scrum for life."

### 18.3. Working Agreements for the Trial Period

1. **Work intake:** every request has a properly described ticket; incidents use the policy-defined response channel.
2. **Triage:** designated lead classifies by impact/urgency; Product Owner owns product backlog ordering.
3. **Sprint Goal:** keep short-term goal clear; when incidents arise, Developers keep impact transparent and negotiate scope with the Product Owner.
4. **WIP:** trial limiting open PBIs per real capacity; blockers remain visible inside WIP.
5. **Handoffs:** SSO tickets include contract version, environment, partner confirmation needed, and response milestone.
6. **CI:** flaky tests are triaged and fixed; do not rerun until green and call it resolved.
7. **DoD:** feature PBIs reach Done only when meeting shared quality standards.
8. **Review:** Retrospective examines metrics and experience without ranking individuals.

### 18.4. Separating Urgent Work from Deferrable Work

| Signal | How Handled in the Experiment |
|---|---|
| Learners losing progress due to verified bug | Respond, mitigate, log opportunity cost and post-review |
| Customer wants button color changed | Capture feedback; PO orders backlog by value and evidence |
| Red CI because code broke a mandatory check | Preserve quality; fix and retest before Done |
| Routine SSO config with clear runbook | Intake tier / rotation handles within permissions |
| Unclear SSO contract decision | Mark Blocked, structured handoff, escalate to authority |
| Unclear why completion is not rising | Timeboxed discovery; do not commit to large solutions yet |

**Do not cram every request into the Sprint Goal.** Incident response follows its own urgency logic, yet still connects to product goals and impact.

### 18.5. Reducing WIP and Integrating Early

The team noticed many PBIs stalled because:

- UI waited for API specs.
- Reviewers waited on oversized PRs.
- Integration tests ran late.
- Developers switched to support without handoffs.

Countermeasures:

1. Split PBIs into verifiable vertical slices.
2. Update acceptance examples/contracts before parallel UI and API work.
3. Pair on hard areas and share knowledge instead of single-person ownership.
4. Write tests from unit to integration aligned with risk.
5. Prioritize finishing PBIs waiting in review/testing before starting new work.

Never chase "lower In Progress ticket count" by **pushing cards to Done before DoD is met**; that only polishes the dashboard.

### 18.6. Post-Experiment Results: Illustrative Data, Not Proof of Causality

Suppose two subsequent cycles show:

| Indicator | Pre-Trial: Cycle 4 | Post: Cycle 5 | Post: Cycle 6 |
|---|---:|---:|---:|
| Direct reactive effort | 64 hours | 38 hours | 40 hours |
| Feature PBIs started | 10 | 7 | 8 |
| Feature PBIs meeting DoD | 4 | 6 | 7 |
| Feature PBIs still open at end | 6 | 1 | 1 |
| Real incidents requiring response | 3 | 1 | 2 |
| PBIs waiting > 2 days on partner/CI | 4 | 2 | 1 |
| Sprint Goal met | No | Yes | Yes |
| Learners hitting progress-save bugs post-release | Insufficient data | Insufficient data | Insufficient data |

**All numbers are completely fabricated**, not real results, and **insufficient to prove** the policies caused every improvement. Incidents may have dropped due to luck or seasonality, PBI scope may differ, and product outcomes remain unknown.

A cautious conclusion might be:

> "The team shows signs of fewer unfinished items and shorter long waits. There is not yet enough data on user value or long-term stability. Keep helpful policies, add quality measurements, and observe incoming demand across volatile periods."

### 18.7. When Should You Change Course?

**Keep or expand the experiment** if:

- The team creates DoD-compliant Increments and advances toward the Product Goal.
- Incidents are handled appropriately to risk.
- Work item age and wait times trend down for similar work types.
- Pace is more sustainable without increased overtime or production bugs.

**Adjust or change the model** if:

- Sprint Goals repeatedly become unviable due to genuinely random demand despite triage and bug reduction.
- A support stream has clear work types and sufficient handoffs to operate better under its own flow.
- Many items block on dependencies outside team authority, requiring coordination/resourcing changes rather than just board tweaks.
- New policies add meeting and approval overhead without reducing risk.

**Never drop DoD or omit logging incidents to claim a new model succeeded.**

## 19. Additional Constraints That Can Change the Decision

### 19.1. Product Safety and Control Requirements

A team building features involving money, sensitive data, access control, or critical systems needs:

- Confirmed requirements and controls.
- Scoped testing and evidence.
- Policy-defined review/approval rights.
- Response and recovery procedures.
- Handoffs with full context and permissions.

This **does not dictate Scrum or Kanban**. It shapes how **workflow, DoD, releases, and interruptions** are designed within whichever option is chosen.

### 19.2. Fixed Time Windows Where Scope Can Adjust

A public event or contractual obligation with a confirmed date does not automatically mean every feature must ship on that day.

The team must distinguish:

- **Real binding deadlines** and their authorities.
- **Minimum required scope**.
- Parts that can be reduced/changed to protect quality.
- Risks and dependencies affecting forecasts.
- Decision points if indicators show targets cannot be met.

Sprints help inspect Increments regularly; Kanban helps expose flow and forecasting. **No method turns uncertainty into a guaranteed fixed date.**

### 19.3. Team Structure and Autonomy Level

If work must pass through five departments with separate authorities:

- Do handoffs have sufficient contracts, criteria, and evidence?
- Can dependencies be **reduced through architecture and team design**?
- Who can improve wait times?
- Is there a shared product goal or local department optimization?
- Is an authorized cross-team decision coordinator needed?

A Scrum Team is expected to be **cross-functional and self-managing** within product boundaries. If the organization does not enable the team to create Increments, renaming meetings solves nothing.

### 19.4. Remote Work and Time Zones

When implementers/reviewers span time zones:

- Write handoffs with decisions, tests, risks, blockers, and next steps.
- Use async for clear tasks; short sync calls for ambiguous problems.
- Define response times in **real working hours**, rather than forcing everyone online.
- Monitor work item age at cross-zone review points.
- Maintain legitimate on-call procedures for urgent outages.

Do not force "follow-the-sun" if **handoff costs exceed benefits** or threaten privacy and quality.

### 19.5. Untrustworthy Tools and Metrics Data

If the board shows many Done tickets while CI is red and production still breaks:

1. Standardize **Done definitions and workflow states**.
2. Confirm start/finish milestones for measuring flow.
3. Separate work item types instead of mixing features/support/incidents.
4. Verify logging/telemetry and data permissions.
5. Only then use data to compare methods.

**A neat board neither replaces quality nor proves the product delivers value.**

## 20. Measuring Whether the Chosen Approach Actually Works

### 20.1. State an Operational Hypothesis Before Changing Process

Do not simply state:

> "We are switching to Kanban to go faster."

State instead:

> "Because support demand arrives unevenly and many PBIs wait in review, if we apply clear triage policies and limit WIP, we expect **work item age in review to fall, near-Done work to finish more steadily, and incidents to be handled appropriately**, without increasing production bugs or overtime."

This hypothesis is **falsifiable**, preventing retrospectives from becoming rubber-stamp sessions validating the proposer's choice.

### 20.2. Keep Signals Balanced

| Group | Signal | What to Look For | What Not to Infer |
|---|---|---|---|
| **Incoming demand** | Arrivals by type, verified incident count | Real volatility and pressure | Many tickets means the team works poorly |
| **Interruptions** | Context switches, direct reactive hours, stopped work | Impact cost on plans | One universal percentage dictates the framework |
| **Workflow** | WIP, work item age, cycle time, throughput | Which items age, wait, and stall | Higher throughput always equals more value |
| **Quality** | DoD, CI reliability, regressions, incidents | Are late-stage bugs decreasing? | Green CI proves zero remaining risk |
| **Product outcomes** | Study continuation/completion rate, user feedback | Is the team advancing toward the Product Goal? | One before–after number proves causality |
| **Handoffs** | Clarification rounds, blockers from missing context/access | Can recipients act safely? | More documentation is always better |
| **Sustainable pace** | Overtime, disruption level, perceived workload | Is it sustainable across cycles? | Few complaints means everything is safe |
| **Dependencies** | Partner/specialist wait times, blocked PBIs | Are handoff contracts and escalations effective? | Every wait day is the ticket assignee's fault |

Metrics must carry **denominators, definitions, and context**. Comparing two periods with different work mixes without recording scope easily produces false conclusions.

### 20.3. A Compact Decision Card

~~~yaml
# Illustrative decision card; not a mandatory standard.
decision_id: FLOW-APPROACH-02
product_goal: "Learners save and resume lessons reliably"
observations:
  - "Reactive effort fluctuates sharply between cycles"
  - "Many PBIs wait on CI/review and SSO dependencies"
  - "Routine support can be routed"
uncertainties:
  - "Context-switching cost not yet fully measured"
  - "Insufficient post-release outcome data"
options:
  - "Keep Scrum and change policies"
  - "Switch entire team to Kanban flow"
  - "Separate support by responsibility with clear handoffs"
decision_to_try: "Keep Scrum; apply WIP/triage and XP for two Sprints"
owner_context:
  product_priority: "Product Owner"
  delivery_and_quality: "Developers"
  scrum_effectiveness: "Scrum Master"
  incidents: "Per organizational policy"
signals:
  - "Work item age at review/integration"
  - "Incidents, reactive load, and Sprint Goal"
  - "DoD, production bugs, and overtime"
guardrails:
  - "Do not lower quality to raise throughput"
  - "Do not treat every stakeholder request as an incident"
review_point: "Retrospective after two Sprints and extend evaluation if unrepresentative"
decision_options: ["Keep", "Adjust", "Stop"]
~~~

In practice this can live in a team decision log or doc; no extra tool is needed just to store cards.

### 20.4. What Signals Should Prompt Reconsidering the Decision?

| New Evidence | Potential Adaptation |
|---|---|
| Most "interrupts" are routine questions resolvable at tier 1 | Improve routing; keep product cadence if helpful |
| Real incidents consume most capacity despite fixing recurring causes | Re-examine response structure and flow cadence |
| Work item age grows waiting on external organizational approvals | Fix authority/handoffs, not just the board |
| Features hit Done steadily yet user outcomes do not improve | Re-examine product hypotheses, not just throughput |
| Support rotation overloads the on-duty person and hurts quality | Adjust rotation, docs, capacity, or specialist support |
| XP tests reduce regressions yet review waits remain long | Reduce PR size, expand review permissions, tighten handoff contracts |
| Work becomes standardizable and self-serviceable | Automate repeatable parts with proper controls |

Adapting based on evidence is **a condition for Agile success**, not a sign the team "has no process."

### 20.5. Do Not Turn Metrics into Ends in Themselves

A team can "improve" throughput by splitting one PBI into ten tiny tickets and marking each Done, while learners still cannot save progress.

A team can "reduce incidents" by relabeling tickets as defects or failing to log them.

A team can "cut work item age" by closing unfinished tickets and opening new ones.

That is why **Definition of Done, transparent workflow, quality, and outcomes** must accompany flow metrics. Never rank individuals by ticket count or story points.

## 21. Misconceptions About Choosing Scrum, Kanban, and Hybrids

| Misconception / Anti-Pattern | Why Wrong or Incomplete? | Corrective Action |
|---|---|---|
| "Lots of unplanned tickets means drop Scrum." | Unknown which are truly urgent or real load | Triage and measure impact first |
| "Having Sprints means incidents cannot be handled mid-Sprint." | Scrum protects the Sprint Goal without forbidding urgent response | Handle risk, be transparent, adapt responsibly |
| "Kanban needs no goals or prioritization." | Workflow must still tie to value and policies | Manage flow alongside Product/service goals |
| "Creating a To Do–Doing–Done board means using Kanban." | Lacks Definition of Workflow, WIP, flow metrics, and policies | Clarify states, start/Done, control WIP |
| "Scrum means many meetings; Kanban means zero meetings." | Confuses event structure with collaboration | Choose inspect/adapt activities for purpose |
| "XP is just writing more unit tests." | XP spans multiple engineering practices and values | Combine TDD, CI, refactoring, pairing where helpful |
| "Scrumban is a framework with a fixed ceremony checklist." | Combinations vary; the label defines no policies | Explicitly describe the real operating model |
| "Lots of interrupts? Just add a 20% buffer." | History varies; hidden switching costs and impacts differ | Forecast multiple scenarios and review |
| "Above 30% automatically requires Kanban." | No universal official threshold exists | Weigh work type, uncertainty, handoffs, outcomes |
| "Incidents and stakeholder requests are both urgent." | Different impacts and costs of waiting | Apply triage, evidence, and classification authority |
| "Tagging Expedite makes work finish faster." | Total capacity and WIP do not change | Cap exceptions and expose opportunity cost |
| "WIP limits forbid handling real outages." | WIP limits do not override safety procedures | Define urgent handling and escalation policies |
| "Blocked items can be excluded from WIP." | Hides unfinished work and bottlenecks | Keep blockers visible and managed explicitly |
| "High work item age means the assignee is weak." | Often waiting on dependencies, access, review, or envs | Analyze flow and working conditions |
| "Higher ticket throughput proves higher value." | Ticket size and type may have shifted | Measure outcomes, quality, and flow together |
| "Velocity can compare two teams directly." | Estimation scales, work mix, and DoD differ | Use a workflow's own history with clear definitions |
| "Support must be split off so Developers aren't bothered." | Can create silos and lose product feedback loops | Assess handoff capability and coordination cost |
| "Good handoffs just mean writing lots of docs." | Missing permissions, tests, or decision-makers still stall | Ensure safe ability to continue |
| "Follow-the-sun always reduces cycle time." | Rebuilding context can exceed wait time saved | Hand off work with crisp boundaries |
| "One single specialist speeds up decisions." | Creates single points of failure and queues | Pair, rotate reviews, and share knowledge |
| "No need to measure blockers; only count coding hours." | Wait times extend time to value | Measure work item age and dependencies |
| "Green CI equals Done." | Tests have limits; other DoD criteria remain | Enforce DoD and risk-based evidence |
| "To react fast, skip tests or mandatory approvals." | Increases risk of harming users | Slice smaller, automate safely, preserve quality |
| "Sprint Goal means committing to every ticket in the Sprint." | A goal guides work, not an absolute checklist | Focus on the Goal and keep scope adaptable |
| "Kanban SLE promises every item finishes on time." | SLE is a probabilistic data-backed expectation | State scope, percentile, uncertainty, and real SLAs if any |
| "After an incident, just resume the old plan." | Fails to address root causes | Run post-reviews and prioritize recurrence prevention |
| "Pick the best model once and lock it forever." | Demand, product, and team evolve | Experiment, measure, keep–adjust–stop |
| "Buying a new tool will fix blocked work." | Missing authority and quality will not vanish | Clarify policies, handoffs, and capabilities |
| "Optimizing each team optimizes the whole system." | Handoffs and dependencies can lengthen lead time | View the end-to-end value stream |
| "The fastest person should handle every urgent item." | Builds individual dependency and burnout risk | Use response policies, pairing, and sustainable capacity |

## 22. Approach-Selection Checklist

### 22.1. Observing Demand

1. **Product/service goal:** what outcome is the team optimizing for whom?
2. **Demand sources:** features, discovery, support, incidents, compliance, dependencies?
3. **Frequency:** how many requests per week/cycle by type?
4. **Volatility:** are there unusually heavy weeks or seasonal spikes?
5. **Real load:** what are direct effort and context-switching costs?
6. **Impact:** which work genuinely causes harm if delayed?
7. **Urgency policy:** who classifies, under what criteria?
8. **Fake emergencies:** which requests belong in the normal Product Backlog?
9. **Capacity:** are leave, reviews, incident response, and quality accounted for?

### 22.2. Work Characteristics

10. **Value:** do PBIs connect to outcomes and the Product Goal?
11. **Uncertainty:** what needs discovery before building?
12. **Size:** are there small slices that can reach Done and be verified?
13. **Dependencies:** partners, specialists, environments, or approvals required?
14. **Risks:** data, security, permissions, operations, users?
15. **Repeatability:** which work fits runbooks or automation?
16. **Deadlines:** which dates are real, confirmed by whom?
17. **Definition of Done:** is the quality standard applied consistently?

### 22.3. Handoff Capability

18. **Goal/scope:** can someone else read the ticket and know what to build?
19. **Decisions:** do acceptance criteria, contracts, and ADRs have a current source?
20. **Evidence:** are tests/builds/logs and check statuses clear?
21. **Permissions:** does the recipient have valid environments, access, and test data?
22. **Contacts:** who confirms business rules and who unblocks?
23. **Just-enough docs:** neither scattered duplicates nor missing context?
24. **Working hours:** do time zones/handoffs have fair response mechanisms?
25. **Concentrated knowledge:** is single-person dependency mitigated via pairing/sharing?

### 22.4. Designing and Evaluating Options

26. **Cadence:** does a Sprint Goal create value, or does continuous flow fit better?
27. **WIP:** are pull policies and unfinished-work limits clear?
28. **Triage:** do incident/standard/fixed-date items have criteria and authority?
29. **Engineering:** do TDD/CI/contract tests/refactoring reduce change risk?
30. **Quality:** are DoD and mandatory controls protected?
31. **Forecasting:** are uncertainty and capacity scenarios communicated?
32. **Metrics:** do WIP, cycle time, age, throughput, and quality/outcome share definitions?
33. **Sustainability:** are overtime, on-call, and review loads monitored?
34. **Experiment:** are option, scope, collaborators, and guardrails stated?
35. **Review:** when will keep–adjust–stop be evaluated from evidence?

The checklist **is not 35 mandatory steps for every decision**. Focus on questions likely to shift the team's choice and risk level.

## 23. Practice Exercises

### Exercise 1 — Distinguish Real Interruptions from Normal New Work

A Scrum Team receives six situations over two days:

1. Learners cannot log in; the bug currently affects most users.
2. A stakeholder wants to change the "Continue" button color.
3. CI turns red while merging an active PR.
4. A partner asks how to call a well-documented endpoint.
5. A data-access control vulnerability is verified.
6. The Product Owner adds an acceptance example after the team uncovers an unclear timeout case.

**Tasks:**

- For each situation, identify whether it is **new demand, a blocker on current work, or an interruption requiring reprioritization**.
- List missing facts needed to decide urgency.
- Propose the **intake path**: backlog, support, CI/debug, or incident process.
- Explain why request #2 must not receive the same urgency as #5.
- Note potential impacts on Sprint Goal and DoD.

**Hint:** #6 may be normal scope clarification during learning; #1 and #5 require risk-based user protection assessment.

### Exercise 2 — Calculate Interruption Frequency and Load

In one cycle, a team records:

| Type | Item Count | Direct Effort |
|---|---:|---:|
| Proactively selected features | 12 | 168 hours |
| Routine support | 9 | 12 hours |
| Severe incident | 1 | 24 hours |
| Unplanned partner contract changes | 2 | 36 hours |

**Tasks:**

1. Compute total items and total hours.
2. Treating support, incidents, and partner changes as unplanned, compute the **unplanned item ratio**.
3. Compute the **unplanned direct-effort ratio**.
4. Explain why the two ratios differ and **what is missing** regarding context switching.
5. Explain why Scrum vs. Kanban cannot be chosen from a single ratio alone.

**Check hint:** total 24 items and 240 hours; 12/24 = **50% unplanned items**; (12+24+36)/240 = **30% direct hours**. Classifying these as "unplanned" is an exercise assumption; real data requires clear definitions.

### Exercise 3 — Work Type Classification and Policy Design

A team receives:

- A user story developing a resume-learning feature.
- A spike testing feasibility of a recommendation algorithm.
- An access-provisioning request with an approval workflow.
- A low-impact UI bug.
- An ongoing data-loss bug.
- A dependency upgrade with a confirmed policy deadline.

**Tasks:** build a table with columns for **goal, predictability, urgency, risk, verification method, handoff capability, and prioritization method**. State which items should be timeboxed, which pulled through workflow, and which require immediate incident response.

### Exercise 4 — Score Handoff Capability with Evidence

Three PBIs:

- **A:** Has acceptance criteria, API contract, green tests, recipient access permissions, and clear next steps.
- **B:** One Developer says "I understand it all"; code sits on a private branch, no tests, no reviewer.
- **C:** Full documentation exists, but requires environment access controlled by a partner; grant date unknown.

**Tasks:**

1. Rate each PBI on the illustrative 0–4 scale and explain why.
2. Identify **what must be done** to improve handoff readiness.
3. Distinguish "good documentation" from "ability to continue."
4. If B involves a critical incident, should it be handed off to someone unfamiliar with it just to lower work item age?
5. Describe one way pairing helps reduce knowledge-concentration risk.

### Exercise 5 — Choosing Scrum, Kanban, or a Hybrid

Consider three teams:

**Team A:** builds new features with a clear Product Goal; can create an Increment every Sprint; real incidents are rare.

**Team B:** operates a service receiving many random requests of varying impact; much work is small, repeatable, and standardizable.

**Team C:** builds new product features while supporting a legacy app; major incident weeks halt features; only one specialist understands the API.

**Tasks:**

- Propose **at least two viable options** for each team.
- Pick one option **to trial first**, without claiming it is the absolute answer.
- State the biggest risk of choosing wrong.
- Propose a triage policy and one handoff improvement.
- Identify three signals to review after several cycles.

**Hint:** for Team C, fixing the single-specialist bottleneck may matter more than renaming the methodology.

### Exercise 6 — An Incident Arrives Mid-Sprint

The Sprint Goal is "Learners save and reopen progress reliably." On day six, production hits a bug causing progress loss for a group of learners. At the same time, a stakeholder demands redesigning the entire homepage UI within this Sprint.

**Tasks:**

1. Classify urgency of both items by **impact and evidence**.
2. Describe roles of the Product Owner, Developers, and Scrum Master.
3. Explain how to adjust the **Sprint Backlog/scope** while protecting the Sprint Goal where possible.
4. List DoD elements that must not be skipped.
5. When is Sprint cancellation considered and who holds authority?
6. Propose one retrospective action to reduce recurrence risk.

### Exercise 7 — Designing a Kanban Definition of Workflow

A support team has statuses "New," "In Progress," "Waiting on Partner," "Review," and "Done." Tickets frequently move to "Waiting on Partner" with no owner or review date.

Fill in the template:

~~~text
Service goal:
Work item types:
Start point:
Done point:
States and transition policies:
Trial WIP limits and rationale:
How Blocked is shown and supported:
Expedite policy if genuinely needed:
How SLE is derived from history (work type and percentile):
Cycle time / work item age / throughput signals:
Quality checks before Done:
Review milestone and adjustment criteria:
~~~

**Hint:** do not exclude Blocked tickets from WIP just to make the board look lighter.

### Exercise 8 — Capacity Forecasting Under Volatility

A team has a two-week capacity of **240 hours**; over the past four cycles direct reactive work took **18, 42, 28, and 64 hours**.

**Tasks:**

1. Compute the mean, minimum, and maximum.
2. Compute the mean as a percentage of 240 hours.
3. Propose how to run Sprint Planning or flow planning **without promising one guaranteed number**.
4. Name two factors that could make historical data unrepresentative of the future.
5. Propose how to monitor overtime and quality to protect sustainable pace.

**Hint:** mean 38 hours ≈ 15.8%; min 18, max 64. Do not turn the mean into a "fixed right buffer" for every Sprint.

### Exercise 9 — Cross-Time-Zone Partner Handoff

Frontend in Vietnam awaits confirmation from an SSO partner in Europe. The ticket only says "waiting SSO"; the Developer opens three other PBIs. A week later, the partner replies asking for the contract version and environment.

**Tasks:**

- Write a handoff containing **specific questions, version, scope, evidence, milestones, and authority**.
- Design how to display work item age and Blocked status.
- Propose a targeted synchronous activity when email Q&A drags on.
- State how to reduce WIP while waiting.
- Explain why the Developer should not be graded on a one-week partner wait.

### Exercise 10 — Classifying Classes of Service

A team proposes four classes: Expedite, Fixed Date, Standard, Intangible. A manager wants to tag **every major customer request** as Expedite.

**Tasks:**

1. Write a verifiable entry definition for Expedite.
2. Distinguish **high value** from **true urgency**.
3. Give an example of Fixed Date with a confirmed deadline source.
4. Propose practical limits and how to act when incidents exceed response capacity.
5. Explain why these four classes are **a practical option**, not a mandatory Kanban structure.

### Exercise 11 — Focusing on Users, Not Just Throughput

After switching to continuous flow, a team closes more support tickets, yet the rate of learners returning to lessons does not rise. Meanwhile, progress-saving bugs keep recurring.

**Tasks:**

- Distinguish **output, flow, and outcome**.
- Identify prioritization decisions that may need to change.
- Propose one PBI addressing incident root cause.
- List two quality conditions requiring verification.
- Design how to review value with the Product Owner/stakeholders.

### Exercise 12 — Designing an Approach-Selection Experiment for Your Team

Pick a real team or hypothesize a software service. Complete:

~~~text
Product Goal or service goal:
Work types and mix, how data is gathered:
Frequency of arrivals / incidents by type:
Interruption impact on capacity and quality:
Volatility patterns (seasonality, releases, dependencies):
Wait times and blockers:
Handoff capability, rating scale, and evidence:
Scrum / Kanban / hybrid options:
First option to trial and why:
Needed XP practices or technical improvements:
Triage / WIP / handoff policies:
Capacity allocation and how uncertainty is expressed:
Accountable owner for priority and urgent decisions:
Flow, quality, and Product Goal signals:
Guardrails for DoD, security, and sustainable pace:
Trial window and review point:
Keep / adjust / stop criteria:
~~~

**Self-check:** did you explain **why the team's work requires that cadence**, or only name a framework? Did you specify how to **test the choice and change course when new evidence emerges**?

## 24. Summary

Assessing interruption frequency, work types, and handoff capability is a key step in **Agile approach selection**, because it clarifies **work reality** before imposing a framework:

1. **Do not count interruptions mechanically:** distinguish arrivals, work switches, direct load, context switching, wait times, and user impact.
2. **Do not treat all work types identically:** features, discovery, incidents, support, technical improvements, compliance, and external dependencies differ in goal, urgency, predictability, and verification.
3. **Evaluate handoffs as ability to act:** requires goals, scope, decisions, tests/evidence, permissions, blockers, and next steps—not merely an assigned ticket.
4. **Scrum is useful when a Sprint Goal and Increment cadence create value**, while still responding to real incidents, adapting scope, and upholding the Definition of Done.
5. **Kanban is useful when managing continuous demand and wait times**, with clear Definition of Workflow, WIP, throughput, cycle time, work item age, SLE, and triage policies.
6. **XP enables safe change and lowers handoff costs:** TDD, CI, pairing, refactoring, small releases, and sustainable pace support either Scrum or Kanban.
7. **Hybrids require concrete design:** specify who orders work, when items are pulled, urgent policies, handoffs, and quality; the label "Scrumban" does not replace rules.
8. **Forecast using evidence and uncertainty:** there is no universal buffer ratio or interruption threshold; use history, scenarios, and quality to pick sensible capacity levels.
9. **Measure flow, quality, and outcomes together:** pretty throughput or velocity means nothing if learners keep losing progress, PBIs miss DoD, or the team works habitual overtime.
10. **Treat approach selection as a testable hypothesis:** try small changes, publish trade-offs, monitor guardrails, and **keep–adjust–stop** based on feedback.

> **Question to remember:** "Is the team interrupted by **genuinely urgent demand**, by **unclear ordering and WIP limits**, or by **hard-to-hand-off work and weak engineering quality**? What would change if we tuned policies, engineering, and coordination cadence—and what evidence will we measure?"

### References

- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — Sprint Goal, Product Goal, Increment, Definition of Done, accountabilities, and adaptation rules within a Sprint.
- [Manifesto for Agile Software Development](https://agilemanifesto.org/) and [12 Principles](https://agilemanifesto.org/principles.html) — prioritizing collaboration, working software, early feedback, technical excellence, and sustainable pace.
- [The Kanban Guide](https://kanbanguides.org/) — Definition of Workflow, WIP, throughput, cycle time, work item age, and Service Level Expectation.
- [Scrum.org — Kanban Guide for Scrum Teams](https://www.scrum.org/resources/kanban-guide-scrum-teams) — guidance on using Kanban practices to support Scrum.
- [Agile Alliance — Extreme Programming](https://agilealliance.org/glossary/xp/) — TDD, pair programming, continuous integration, and complementary engineering practices.
- [Martin Fowler — Continuous Integration](https://martinfowler.com/articles/continuousIntegration.html) — frequent integration to catch mismatches early.
- [Martin Fowler — Feature Toggles](https://martinfowler.com/articles/feature-toggles.html) — separating deployment from feature release to reduce risk.
- [DORA](https://dora.dev/) — metrics and research on software delivery performance, considering context before comparing numbers.
