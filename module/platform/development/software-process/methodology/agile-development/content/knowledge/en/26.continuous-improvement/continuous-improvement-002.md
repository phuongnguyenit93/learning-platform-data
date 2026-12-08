# Organizing Event-Based Retrospectives Considering Working Conditions

> **Focus:** A *retrospective* in Agile is neither a meeting to find someone at fault nor a ritual asking "what went well, what didn't" that ends with a few vague promises. A useful retrospective **relies on verifiable events, listens to participants' experiences, and examines working-system conditions** to pick a small actionable change, measure feedback, and keep learning. It requires understanding both **what happened** and **why current collaboration, tools, queues, dependencies, and constraints** produced that outcome.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **events, observed data, feelings, cause hypotheses, decisions, and improvement outcomes**.
2. Explain the purpose of **Sprint Retrospective** in Scrum and distinguish it from **Sprint Review, Daily Scrum, individual performance appraisal, and incident postmortem**.
3. Collect just-enough data on **workflow, quality, collaboration, workload, and product feedback** without turning metrics into a blaming tool.
4. Facilitate a psychologically safe retrospective involving diverse perspectives, including distributed teams.
5. Build an **event timeline**, analyze working conditions, and apply **5 Whys, cause-and-effect diagrams, or bottleneck analysis** cautiously.
6. Select at most a few **improvement experiments with an owner, scope, verification criteria, and review point**, instead of creating an unacted task list.
7. Distinguish what **the team can change itself** from impediments requiring Scrum Master, Product Owner, or external support.
8. Combine continuous improvement with **Scrum, Kanban, Lean, and XP** while protecting the **Definition of Done** and a sustainable pace.
9. Read an online-learning platform case to propose options for reducing late defect detection, high WIP, environment dependencies, and overtime.

## 2. Opening Scenario: One Sprint, Many Explanations

A Scrum Team developing an online learning platform sets a **Sprint Goal**:

> "Learners can save and resume their first lesson on supported devices without receiving false success notifications."

At Sprint end, the team has these **illustrative** observations:

- **12 Product Backlog Items (PBIs)** were started; **7 PBIs** met the Definition of Done.
- **3 PBIs** were blocked at API integration; **2 PBIs** were still waiting for review or testing.
- An integration test failed repeatedly due to shared test data.
- In the last two days, several members worked overtime to fix regression bugs.
- Sprint Review gathered feedback: the success flow is clearer, but network-loss cases are not clearly explained to learners.

After the Sprint, people say:

| Statement | What It Reflects | What Still Needs Clarification |
|---|---|---|
| "Developers don't estimate well." | Feeling that committed work exceeded capacity | How much work was blocked by dependencies, WIP, and scope changes? |
| "QA gets work too late." | Testing work bunched up at the end | Why did PBIs reach testing late; were there small enough slices to check early? |
| "CI is always red." | Tests or integration feel unreliable to the team | Which failures are product bugs, environment issues, flaky tests, or contract changes? |
| "The Product Owner keeps changing requirements." | Perception of churn and interruption | What changed, when, toward what goal, and how did stakeholders communicate? |
| "We always have to work overtime to deliver." | Pace shows signs of unsustainability | Is this exceptional or recurring? What do queues and real capacity look like? |

If the Scrum Master only asks **"Who made a mistake?"**, the team becomes defensive and hides information. If they only ask **"How does everyone feel?"** without inspecting events, the meeting may stop at emotions without finding mechanisms to improve.

A good retrospective asks:

> "What happened, under what conditions, what evidence do we have, and what **change in how we work can we try in the next Sprint** so both quality and our ability to achieve the Sprint Goal improve?"

This does not deny individual accountability for professional behavior. It helps the team **fix the system generating the problem** rather than stopping at naming someone.

## 3. Foundation: Empiricism-Based Retrospectives

### 3.1. Separating Six Layers of Information

| Layer | Definition | Example | How to Use |
|---|---|---|---|
| **Event** | Something identifiable that happened at a specific time | "On Day 6, the API test returned an error due to data conflict." | Reconstruct sequence |
| **Observed metric** | Measurement under a clear definition | "3 PBIs were waiting for integration when the Sprint ended." | Inspect trends, scope, and bottlenecks |
| **Experience / feeling** | What participants went through and felt | "I was afraid to change code for fear of breaking tests." | Uncover hidden issues and collaboration conditions |
| **Cause hypothesis** | Plausible explanation needing verification | "Tests sharing data cause pipeline failures when run in parallel." | Propose checks or experiments |
| **Improvement decision** | Intentional change based on current information | "Each integration test creates isolated data." | Execute change within controllable scope |
| **Post-improvement result** | Signal observed after the trial | "Test failures tied to shared data decreased." | Keep, adjust, or stop the practice |

Do not turn **feelings into facts** without verification, yet do not dismiss feelings simply because no dashboard shows them. Feelings can be **early signals** of pressure, power dynamics, uncertainty, or hard-to-measure conditions.

### 3.2. Transparency – Inspection – Adaptation

Scrum rests on **empiricism**: decisions grounded in what is observed and learned from experience. Its three pillars are:

1. **Transparency:** participants understand the true state of work and quality standards.
2. **Inspection:** examining whether the product and way of working are moving toward goals, detecting deviations promptly.
3. **Adaptation:** adjusting when issues appear or new information emerges.

A retrospective that ignores transparency of the **Definition of Done** or uses inconsistent data will struggle to produce effective improvements. A sharp analysis meeting that **never tries a change** also leaves the adaptation loop open.

### 3.3. A Retrospective Is a Learning Activity, Not a Trial

What should be present:

- Describe concrete behaviors and conditions, **without labeling people**.
- Allow **evidence-based disagreement**; psychological safety does not mean everyone must agree.
- Use data to **understand the system**, not rank employees.
- Acknowledge unknowns instead of forcing a single causal story.
- Conclude with an **actionable change** that has a way to verify its effect.

An important exception: harassment, abuse, security breaches, or serious HR issues require **appropriate escalation channels**, never being dismissed as "just a process issue" or forcing affected individuals to recount details before the whole team.

## 4. Sprint Retrospective in Scrum: Purpose and Boundaries

### 4.1. What Does the Sprint Retrospective Inspect?

According to the **Scrum Guide 2020**, the purpose of the Sprint Retrospective is **to plan ways to increase quality and effectiveness**. The Scrum Team inspects how the last Sprint went with regards to:

- **Individuals:** how members worked, learned, and collaborated.
- **Interactions:** interactions within the team and with stakeholders.
- **Processes:** Increment-creation flow, policies, queues, and decision-making.
- **Tools:** CI, environments, tracking tools, testing, communication.
- **Definition of Done:** how quality standards were applied and what needs improvement.

The team discusses what went well, problems encountered, and the conditions that led to them. They then **identify the most helpful changes to improve effectiveness**, addressing them as soon as appropriate; they may even be added to the Sprint Backlog for the next Sprint.

The **Scrum Team** is accountable for this event. The **Scrum Master** is accountable for the Scrum Team's effectiveness and helps keep events positive, productive, and within the timebox, without monopolizing conclusions or policing everyone.

### 4.2. Timebox

For a one-month Sprint, the Scrum Guide caps the Sprint Retrospective at **a maximum of 3 hours**; shorter Sprints typically use shorter durations. A two-week Sprint team might choose **60–90 minutes as an illustration**, depending on needs.

There is no need to stretch to 3 full hours. Conversely, when a major issue warrants deeper investigation, the retrospective can **select an action and assign follow-up** rather than trying to resolve an entire technical incident in one session.

### 4.3. How Sprint Retrospective Differs from Sprint Review and Daily Scrum

| Activity | Primary Focus | Typical Question |
|---|---|---|
| **Daily Scrum** | Developers inspect progress toward the Sprint Goal and adapt the Sprint Backlog | "How do we adjust today's plan to move closer to the Sprint Goal?" |
| **Sprint Review** | Inspect the **Increment, product outcomes, and new context** with stakeholders; adapt the Product Backlog | "What value did what we delivered create, and how does feedback shift priorities?" |
| **Sprint Retrospective** | Inspect **how the Scrum Team works** and select quality/effectiveness improvements | "What conditions helped or blocked flow, and what change will we try?" |
| **Incident / post-incident review** | Clarify and learn from **a specific incident**, supporting prevention and recovery | "Through what mechanisms did the fault emerge, propagate, get detected, and recover?" |
| **Individual performance review** | HR management activity under its own process | Should never be disguised as a Scrum Team retrospective |

These activities can **exchange information** without being the same meeting. A data-loss bug can be investigated in an incident review, while the retrospective examines **how the whole team can cut detection time or improve coordination**—without forcing people to expose sensitive data.

### 4.4. Do Not Wait Until Sprint End to Address Impediments

Agile encourages continuous learning. If CI is red, the test environment is down, or learners face a severe bug, the team must react **when discovered**, not hold everything for the Sprint Retrospective.

The Retrospective is **a structured checkpoint to examine patterns and long-term improvements**, not the only place issues may be raised or fixed.

## 5. Working Conditions: Finding Mechanisms Instead of Labeling People

### 5.1. What Do "Working Conditions" Include?

In software development, working conditions are not just desks or hardware. They cover factors directly affecting the ability to create an Increment:

| Condition | Diagnostic Question | Example Problem |
|---|---|---|
| **Workload and WIP** | Is too much work open simultaneously? | 12 PBIs in progress while review handles only 2 PBIs/day |
| **Requirement clarity** | Are business examples, acceptance criteria, and goals clear enough? | "Saved successfully" has multiple interpretations |
| **Technical quality** | Do CI/tests/refactoring give trustworthy feedback? | Integration tests share data and fail randomly |
| **External dependencies** | Does the team have authority to resolve them or must it wait on another team? | Partner API changed schema without notice |
| **Skills and knowledge** | Is there a single-person dependency or lack of pairing? | Only one person understands the auth module |
| **Decision structure** | Who holds priority, risk-acceptance, and approval rights? | An expedite request cuts in with no clear sponsor |
| **Focus time** | Are there too many meetings, urgent requests, and context switches? | Developers lack long enough blocks to run tests and fix bugs |
| **Environments and tools** | Are dev/test environments reliable? | Cross-contaminated test data and shared accounts |
| **Communication and time zones** | Does critical info reach the right people? | Distributed team waits half a day for one answer |
| **Sustainable pace** | Are pressure, on-call load, and overtime recurring? | Last two days of every Sprint require rescuing builds |
| **Psychological safety and respect** | Can people raise risks without fear of penalty? | Red tests hidden to avoid blame |
| **Organizational support** | Are authority and resources available for systemic impediments? | No permission to provision isolated test environments |

Do not assume every condition lies within the Scrum Team's authority to change. Some things the team can fix itself; others require the **Scrum Master working with the organization** or the Product Owner negotiating priorities/resources.

### 5.2. Analyzing Around Actual Work

Instead of:

> "QA slows everything down."

Ask:

> "When do PBIs start waiting for testing? What changes happened earlier? Why can tests only run after all UI–API branches merge? How can we create smaller slices and earlier test feedback?"

Instead of:

> "Developer A is irresponsible."

Ask:

> "Where were regression bugs caught? Did we have adequate tests, reviews, pairing, DoD, and modification safeguards? What conditions made the author believe behavior was verified?"

**Systemic questions do not erase personal responsibility**; they uncover preventive safeguards so the team does not rely on everyone being flawless at all times.

### 5.3. Factors That Are Both Human and Technical

A team working overtime because "CI is too slow" may simultaneously face:

- Flaky tests forcing reruns.
- Oversized PBIs integrated late.
- Single-person module ownership slowing reviews.
- No urgent-work policy.
- Unadapted Sprint Backlog when new information arrives.

Do not merely propose **upgrading CI machines** if major causes are cross-contaminated test data and high WIP. Inspect **the entire flow**.

## 6. Gathering Evidence: Quantitative Data and Lived Experience

### 6.1. Four Signal Groups to Balance

| Group | Examples | Learning Question | What It Does Not Prove |
|---|---|---|---|
| **Workflow** | WIP, throughput, cycle time, work item age, review wait time | Where does work stall and under what conditions? | Individual productivity or product value |
| **Quality** | Regressions, CI failures, flaky tests, incidents, unmet DoD | Are deviations caught early or late, and do they recur? | That the product definitely solves the right need |
| **Collaboration / conditions** | Member feedback, overtime, dependencies, response times | What systemic factors make building an Increment hard? | That a single feeling represents the whole team |
| **Product outcomes** | User errors, lesson-resume rate, completion, stakeholder feedback | Does our way of working help deliver more reliable value? | Direct causation from a single retro |

**Principle:** metrics are **inputs for conversation and experimentation**, not a leaderboard of people or "targets to make look pretty at all costs."

### 6.2. Four Common Kanban Metrics

**Work in Progress (WIP):** number of work items started but not finished per the agreed **Definition of Workflow**.

**Throughput:** number of work items finished within a time period.

**Cycle time:** elapsed time from start point to finish point for completed work items.

**Work item age:** elapsed time an **open** work item has spent since its start point.

Illustrative work board example:

| PBI | Start Date | Status at Sprint End | Interpretation |
|---|---|---|---|
| LEARN-31 | Day 1 | Done Day 5 | Cycle time 4 days under the example's timestamp rule |
| LEARN-32 | Day 2 | Done Day 9 | Cycle time 7 days |
| LEARN-33 | Day 3 | Waiting for API on Day 10 | Work item age 7 days; **not completed cycle time** |
| LEARN-34 | Day 4 | Waiting for review on Day 10 | Work item age 6 days; not yet Done |

**Note:** day counts in the table illustrate intervals between day markers; real data must define exact timestamps, non-working days, and rounding rules. If a PBI waits long, what matters is **why value flow is blocked**, not who "holds the card" on the board.

### 6.3. Scrum Data: Do Not Use Story Points for Ranking

Scrum does not require story points or velocity. If a team uses velocity to aid forecasting, avoid:

- Comparing velocity across teams with different estimation scales.
- Using completed points as an individual performance KPI.
- Inflating points to report "higher productivity."
- Counting PBIs that missed Definition of Done as Done.

A retro can examine **Sprint Goal achievement, Increment transparency, queued work, and risks** rather than only comparing a "committed/completed" ratio.

### 6.4. CI and Quality Data

Useful questions:

- Are red builds due to **product bugs, test bugs, environment issues, or dependencies**?
- How long from commit to **results trustworthy enough to act on**?
- Do any tests regularly fail when run in parallel yet pass in isolation?
- Are regressions caught at **unit, contract, integration, E2E, or production**?
- Are mandatory **Definition of Done** checks completed before marking Done?

Do not automatically treat rising CI failures as bad: when adding valuable checks, a team may catch bugs that previously slipped into production. Watch **quality, resolution speed, and contextual trends**.

### 6.5. Qualitative Data: Asking Those Experiencing the Work

A set of open questions:

- "Which situation in the Sprint made finishing work easier?"
- "When did you wait or get interrupted the longest?"
- "Was there anything you hesitated to flag early? What caused that hesitation?"
- "What conditions made early review or testing difficult?"
- "Which decisions or information arrived too late?"
- "If we changed **one** thing about how we work, what would most likely help?"

Feedback should be received with **respect and without judgment**. When issues involve power, HR, or security, collect them via more appropriate channels rather than airing sensitive details before the whole team.

### 6.6. Checking Data Quality

Before drawing conclusions:

1. Do compared periods share the **same definitions of Done, start point, and PBI types**?
2. Did logging practices or tools change in ways making numbers incomparable?
3. Is sample size enough for conclusions, or just a few unusual items?
4. Were PBIs split artificially, moved across columns, or hidden off-board to beautify metrics?
5. Was defect severity distinguished, or were all bugs counted identically?
6. What is **missing from the data**: support work, investigation time, context switching, early risk catches?

Do not wait for perfect data to improve, yet stay transparent about **the limits of the evidence**.

## 7. Preparing a Useful Retrospective

### 7.1. Defining the Session Goal

You do not have to inspect every problem in one session. After a Sprint with many integration issues, you might set a focused question:

> "What conditions caused integration defects to surface late and PBIs to stall at Sprint end, and what change helps us detect them earlier while protecting quality?"

A concrete goal helps the team prepare **relevant data**, instead of opening 20 dashboards without knowing what they want to learn.

Still, leave space for participants to raise important issues the facilitator did not anticipate.

### 7.2. Preparing Evidence Before the Meeting

A **just-enough** evidence packet can include:

- Sprint Goal and what was actually achieved; PBIs meeting/missing **Definition of Done**.
- A short timeline of key events: API contract changes, CI failures, environment outages, scope shifts.
- Kanban board snapshot or WIP / work item age / cycle time data.
- Verified regressions/incidents and when they were detected.
- Sprint Review takeaways or user feedback **related to how we work**, without dumping the whole backlog into retro.
- Impediments logged by members and improvement items from the prior retro.

Consider **anonymizing names or unnecessary details** if doing so makes discussion safer; handle incident/security data per access rules and policy.

Do not build long slide decks just to prove the team does improvement activities. Bring **questions and evidence** close to those discussing them.

### 7.3. Inviting the Right People and Setting Participation Rights

In Scrum, the **Scrum Team** attends the Sprint Retrospective. Specialists or external representatives may be invited for specific segments **if the team finds it useful and openness is protected**, without turning the event into an interrogation before leadership.

Situations to consider:

- Teams with newcomers, quiet members, or power gaps: starting with **silent writing** lowers pressure to fight for airtime.
- Cross-function friction: facilitate around **process and evidence**, not letting senior titles dictate the narrative.
- Sensitive HR issues: use proper private channels instead of forcing public airing.
- Distributed teams: prepare shared boards, consider time zones, and gather async input.

### 7.4. An Illustrative 90-Minute Agenda

| Time Slot | Activity | Output |
|---|---|---|
| **0–10 min** | Open, state goal, psychological safety reminder, check previous retro actions | Everyone understands scope and conversation norms |
| **10–25 min** | Gather events, data, experiences: silent writing then theme clustering | Timeline and key signals |
| **25–45 min** | Explore conditions and cause hypotheses; ask what is missing | A few testable hypotheses |
| **45–65 min** | Compare viable interventions and pick 1–2 experiments | Prioritized changes and rationale |
| **65–80 min** | Write experiment cards: collaborators, scope, signals, guardrails, check point | Actions concrete enough to execute |
| **80–90 min** | Confirm commitments, check sentiment, and agree on follow-up | Ownership and plan to close the learning loop |

This agenda is **customizable**, not a mandatory schedule. For short Sprints or light data, compress it; for complex problems, assign a small subgroup to investigate further within proper authority.

### 7.5. Five Easy-to-Remember Facilitation Stages

A common retrospective facilitation framework:

1. **Set the Stage:** goal, context, safe participation norms.
2. **Gather Data:** events, metrics, experiences, and viewpoints.
3. **Generate Insights:** identify patterns, conditions, and hypotheses.
4. **Decide What to Do:** pick high-impact, actionable improvements.
5. **Close:** confirm assignments, check meeting quality, set review point.

This is a **reference facilitation framework**, not five Scrum Events or a mandatory Scrum rule.

### 7.6. An Opening Statement That Improves Conversation

The facilitator might say:

> "Our goal is not to identify who fell short. Let's start from observed events and real experiences, separating verified facts from hypotheses. When discussing issues, let's ask what conditions made them easy to happen or hard to catch. At the end, we'll pick a right-sized change with a way to check its effect and without hiding quality risks."

An opening only works if **actual behavior matches it**: when someone brings up a hard issue, the team must listen and handle it fairly. Reading a "safety" script and then punishing someone who reports a bug will drive future information underground.

## 8. From Raw Data to an Event Timeline

### 8.1. Why Does a Timeline Matter?

In a busy Sprint with overlapping tasks, participants remember differently. A UI author may remember "API changed last minute," while an API author remembers "requirements were unclear from Day 1."

A timeline shifts discussion from **broad impressions** to **specific milestones**:

| Sprint Day | Verifiable Event | Accompanying Conditions | Question to Explore |
|---|---|---|---|
| Day 1 | Sprint Planning selects progress-save flow | Some error states lack acceptance examples | Why wasn't timeout risk clarified? |
| Day 2 | UI and API start in parallel | New contract discussed verbally | Could a contract test be written earlier? |
| Day 4 | API adds an error status | UI owner busy elsewhere; high WIP | How was the change communicated to consumers? |
| Day 6 | Integration CI goes red repeatedly | Two tests share the same test account | Can test data be isolated per test? |
| Day 8 | Many PBIs move to review and QA | Lots of work started, few PBIs finished | Are WIP limits / vertical slicing appropriate? |
| Day 9 | False-success bug discovered | Some tests only cover happy path | Which test layer could catch this early? |
| Day 10 | 7 PBIs Done, 5 PBIs not Done | Members work overtime | How must planning and pace adapt? |

**Illustrative events** do not assert a single cause. A timeline builds a frame to analyze enabling or blocking mechanisms.

### 8.2. Writing Clear Event Cards

Card template:

~~~text
ID: EVT-06
Timing: Sprint Day 6
What was observed:
  CI integration tests failed in test environment when run in parallel.
Evidence source:
  Pipeline results and authorized test data logs.
Impact:
  PBIs could not finish verification; reviews stayed queued.
Related conditions:
  Multiple tests use the same account and mutate the same state.
Unknowns:
  Share of failures from overlapping data vs. real product defects.
Who can help clarify:
  Developers/Testers handling environment and integration.
~~~

This template avoids sweeping labels like "CI is terrible" while keeping the retrospective from turning into an individual blame dossier.

### 8.3. Include Positive Milestones, Not Just Failure Milestones

A timeline filled only with failures makes the team feel everything is broken. Also look at:

- A pairing session that resolved a bug quickly.
- A PBI split into a vertical slice that reached Done early.
- Product Owner feedback that corrected understanding before coding.
- A contract test that caught a regression pre-merge.
- A day the team **lowered WIP and swarmed items near Done**.

Helpful question: **"What conditions helped good outcomes happen, and how can we sustain them?"** Improvement is not just fixing faults; it is reinforcing existing strengths.

### 8.4. Tie Feelings to Specific Moments Rather Than Debating Generalities

Example:

> "I felt stressed from Day 8 because three PBIs needed review while I was still handling a CI incident."

This statement can be cross-checked against work item age, on-call logs, and review flow. What matters is **understanding what created pressure**, not debating whether that person "had a right to feel stressed."

**Not every personal experience must be proven with numbers.** Organizational behavior, trust, and psychological-safety risks must be received respectfully through appropriate protective channels.

## 9. Analyzing Causes Without Blaming Individuals

### 9.1. "Root Cause" Is Often a Network of Conditions

A bug in a software system often results from multiple conditions aligning:

- Business behavior was unclarified.
- Tests only protected the happy path.
- API changes were not communicated to consumers.
- CI was unreliable, eroding trust in red alerts.
- High WIP bunched review and testing at the end.
- Release schedules created pressure and shortened verification.

Do not force every issue into a single "root cause" when evidence shows interacting factors.

### 9.2. Using 5 Whys as a Questioning Tool

**Problem:** integration tests frequently fail when run in parallel.

| Question | Hypothesized Answer | What to Verify |
|---|---|---|
| **Why 1:** why do tests fail when run in parallel? | Two tests modify progress data for the same account | Do logs and test data confirm this? |
| **Why 2:** why the same account? | Test setup defaults to one shared account | Do any tests create isolated data? |
| **Why 3:** why isn't data isolated? | Current test helpers lack per-test account creation/cleanup | What is the cost of creating and cleaning data? |
| **Why 4:** why haven't helpers been improved? | Team prioritizes features; nobody owns test-infrastructure improvement | Is this work visible in the backlog? |
| **Why 5:** why is there no response mechanism for recurring flaky tests? | No policy or signal tracking CI stability | Who can help establish and sustain a policy? |

This is an **analytical hypothesis**, never proven solely by the question chain. Answers must be **checked against evidence**.

**Common trap:** asking 5 Whys until ending at "because the Developer was careless." That fails to explain why the process neither prevented nor caught the error and yields no sustainable improvement.

### 9.3. Cause–Condition Diagram

~~~mermaid
flowchart TD
    O["Outcome: late integration bugs, long PBI waits"] --> U["Unclear requirements"]
    O --> T["Unreliable CI / tests"]
    O --> W["High WIP and large PBIs"]
    O --> D["API and review dependencies"]
    O --> S["Late-Sprint time pressure"]

    U --> AC["Missing failure / timeout examples"]
    T --> DB["Shared test data"]
    W --> Q["Many open PBIs, few Done"]
    D --> C["API contract confirmed late"]
    S --> L["Overtime, easy to skip verification"]
~~~

The diagram highlights **branches to inspect**, without claiming proof for every arrow. The team should clearly mark items as:

- **Verified:** supported by logs, timeline, data, or consistent multiple sources.
- **Plausible:** reasonable explanation requiring further testing/investigation.
- **Unknown:** currently insufficient information.

### 9.4. Distinguishing Symptoms from Conditions Producing Them

Examples:

| Symptom | Condition Hypothesis | Possible Intervention |
|---|---|---|
| "Late reviews." | Large PBIs, many people starting work concurrently | WIP limits and smaller vertical slices |
| "CI keeps turning red." | Shared test data or timing-based assertions | Data isolation and state-based waits |
| "Overtime." | Plans do not adapt when dependencies drag | Capacity transparency, scope adjustment, interruption policy |
| "Production bugs escape." | Acceptance criteria lack error cases; late integration tests | Early examples, tests at proper boundaries |
| "Only one person can fix a module." | Concentrated knowledge and thin test safety net | Rotating pairing, tests, refactoring, appropriate access |

**Never promise** that an intervention will definitely solve the problem. These are hypotheses whose outcomes must be monitored.

### 9.5. Avoid Overusing Analytical Tools

5 Whys, fishbones, causal-loop diagrams, or timelines are merely **conversation aids**. Pick the simplest approach fitting the problem:

- Clear test bug cause: **fix immediately and note a brief lesson**.
- Multi-Sprint, cross-team recurring issue with unclear cause: use **timeline and systems analysis**.
- Serious conflict or power imbalance: involve a **suitable facilitator** and private channels if needed.
- Safety/security hazard: follow **authorized incident response and investigation procedures**, never posting sensitive details on a public retro board.

Do not let lengthy analysis meetings delay protecting users or fixing bugs with clear evidence.

## 10. Choosing Improvement Experiments Instead of a List of Promises

### 10.1. What Does a Good Retro Action Look Like?

Weak statement:

> "Communicate better and test earlier."

Actionable statement:

> "Over the next two Sprints, for PBIs changing the progress-save API, Developers and a Tester will clarify at least one success example and one error example before implementation; an appropriate contract test will run in CI pre-merge. At each Sprint end, review PBIs blocked by contract mismatches, CI feedback time, and bugs reaching learners."

The second version defines **scope, concrete behavior, timeframe, collaborators, evidence, and review criteria**.

### 10.2. Improvement Experiment Card

~~~yaml
# Illustrative; not a mandatory management-tool schema.
experiment_id: RETRO-EXP-02
problem: "API PBIs often wait until Sprint end for integration testing"
observations:
  - "Three PBIs waiting on API at the end of the last Sprint"
  - "CI failures linked to shared-data tests"
hypothesis: >
  If PBIs are split smaller, tests isolate data, and contract checks
  run early, integration waiting and late defect discovery will drop.
action:
  - "Each key integration test creates isolated data"
  - "Run API contract checks pre-merge for relevant changes"
scope: "Progress-save flow across two trial Sprints"
facilitator: "Scrum Master supporting impediment removal"
implementation_owners: "Developers with testing expertise"
product_alignment: "Product Owner confirms priority of reducing progress-save risk"
signals:
  - "Work item age at integration step"
  - "Count of PBIs blocked by contract mismatches"
  - "CI stability and feedback time"
guardrails:
  - "Do not skip mandatory checks in Definition of Done"
  - "Do not increase learner-facing defects post-release"
review_point: "Sprint Retrospective after two trial Sprints"
decision_options: ["Keep", "Adjust", "Stop"]
~~~

**Not every retro needs a YAML file.** It can live as an improvement PBI or Sprint Backlog item; what matters is that the right people see and track it.

### 10.3. Picking 1–2 Worthwhile Changes

A retro might uncover ten problems, yet committing to fix all ten easily **piles improvement work onto already high WIP**. Pick a few items that:

- Materially impact quality or the Sprint Goal.
- Have clear enough evidence or hypotheses to test.
- Fall within change authority or have empowered support.
- Have narrow enough scope for fast execution and early feedback.
- Have evaluation signals without heavy bureaucracy.

**Dot voting** or a scoring matrix can prioritize discussion topics, yet majority votes never override **safety, legal risks, or serious power issues**.

### 10.4. Distinguishing Team-Controlled Items from Impediments Needing Support

| Type | Example | How to Handle |
|---|---|---|
| **Team can change itself** | Split PBIs smaller, set WIP limits, pair on reviews | Trial next Sprint and track |
| **Needs Product Owner** | Allocate capacity to quality work over new features | Make opportunity cost transparent and link to Product Goal |
| **Needs Scrum Master / organization** | Request test-environment provisioning or resolve cross-team dependencies | Scrum Master supports impediment removal and tracks decisions |
| **Needs specialist / policy** | Alter security controls, access rights, test data | Consult and follow proper authority |
| **Beyond team authority, no solution yet** | Organizational policy or shared infrastructure limits | Document evidence/impact, escalate transparently, avoid pretending team caused it |

A team unable to self-grant infrastructure permissions **should not be judged as lacking improvement** simply because an impediment awaits an external decision. The team's responsibility is **transparency, proposing options, and collaborating**, not pretending to hold authority it lacks.

### 10.5. Connecting Experiments to Actual Work

In Scrum, impactful improvements can enter **the next Sprint's Sprint Backlog**. They are not "side chores" done with zero time budget.

Examples:

- Building a data-isolation test helper: needs effort and implementers.
- Adding an API contract test: needs code, review, and CI.
- Trialing a WIP limit: needs pull-policy shifts and collective adherence.
- Clarifying acceptance criteria: needs Product Owner and Developers collaborating.

If capacity is ignored, retro actions turn into **invisible overtime work**, violating sustainable pace.

### 10.6. Measure Results, Not Just Checking "Done"

"Added 10 tests" is an **output**. Better questions:

- Do PBIs still wait as long for integration?
- Do contract errors still slip past CI?
- Is build feedback time still acceptable?
- Do users encounter fewer related bugs?
- Does the team still work overtime to finish DoD?

An experiment can **follow the plan completely yet fail to improve outcomes**. Then learn and pivot rather than blaming executors for failing.

## 11. Structuring the Improvement Loop: From Retro to Next Sprint

### 11.1. Cycle Illustration

~~~mermaid
flowchart TD
    A["Sprint: events, work, Increment, feedback"] --> B["Retrospective: gather data"]
    B --> C["Explore conditions and hypotheses"]
    C --> D["Select 1–2 improvement experiments"]
    D --> E["Plan and allocate capacity"]
    E --> F["Execute, observe, handle blockers"]
    F --> G["Check effects and guardrails"]
    G --> H{"Keep, adapt, or stop?"}
    H -->|"Keep"| I["Standardize effective practice"]
    H -->|"Adapt / stop"| J["Adjust hypothesis and experiment"]
    I --> A
    J --> A
~~~

A common weakness in retros is **breaking between D and F**: teams name great improvements without allocating time or people.

### 11.2. Small Actions with Success Criteria

Examples:

| Problem | Small Experiment | Signals | Guardrail |
|---|---|---|---|
| Reviews bunch at Sprint end | For API-related PBIs, pair-review small changes same day | Work item age in review, PBIs meeting DoD | No rise in post-release defects |
| Red CI from flaky tests | Isolate data for risky integration test suites | Non-reproducible failure rate, CI time | Do not disable critical tests |
| Oversized PBIs | Split early-Sprint PBIs into verifiable vertical slices | Cycle time, open work count | Preserve value and acceptance criteria |
| UI–API bugs found late | Discuss error-state examples, add contract tests pre-merge | Contract errors and detection timing | Avoid brittle tests coupled to internals |
| Frequent expedite interruptions | Trial service-class policy and expose opportunity cost | Interruption count, work item age | Never drop real urgent incidents |
| Overloaded members | Cap WIP, rotate help on items near Done | Overtime, perceived load, waiting time | Do not impose stressful individual quotas |

No single WIP number or pairing duration fits every team. Agree on levels matching risk, capacity, and work type, then inspect results.

### 11.3. Mid-Sprint Tracking Without Adding Another Ceremony

Improvement actions should appear where the team **already watches work**:

- A technical PBI or improvement item in the Sprint Backlog.
- An updated working agreement on the board.
- An added CI check monitored on every run.
- A brief item on an impediment board with an active follower.

At Daily Scrum, Developers can check how an impediment affects the Sprint Goal, without turning the event into a management status update on retro actions.

### 11.4. Post-Trial Review

For every experiment, ask:

1. Was the action **executed within the intended scope**?
2. How did data change, with enough sample and consistent definitions?
3. Were there adverse effects on quality or users?
4. What other factors changed simultaneously?
5. Do participants **feel working conditions** are better or worse, and why?
6. Should we **keep, expand, adjust, stop, or test a different hypothesis**?

That is how retrospectives become **a continuous improvement loop** rather than an isolated meeting repeated each Sprint.

## 12. Case Study: From a Struggling Sprint to Changing Working Conditions

### 12.1. Context

A Scrum Team builds an online learning platform consisting of a Product Owner, Scrum Master, and Developers across UI, backend, testing, and data specialties. The team sets a **Product Goal**:

> "Learners can start, save, and resume lessons reliably, steadily improving first-lesson completion."

**Sprint Goal:** "Learners can save and reopen progress with accurate feedback on save success or failure."

Initial assumptions:

- PBIs are small enough to test inside the Sprint.
- CI is reliable with few reruns.
- UI and API can proceed in parallel with low end-of-Sprint integration risk.
- One dedicated API reviewer is enough.

The retrospective should test these assumptions instead of blaming any member.

### 12.2. Sprint A Evidence — Hypothetical Data

**All numbers in this case study are hypothetical for learning.**

| Signal | Sprint A | Proper Interpretation |
|---|---:|---|
| PBIs started | 12 | Started count, not delivered value |
| PBIs meeting DoD | 7 | Only truly finished PBIs |
| PBIs not Done, waiting on API or review/test | 5 | Must not be counted as Done |
| Recorded integration test failures | 14 runs | Must classify code, test, and environment causes |
| Verified test incidents from shared data | 8 runs | One evidence-backed technical cause |
| API contract bugs caught from Day 8 onward | 3 cases | Could these be caught earlier? |
| Members reporting late-Sprint overtime | 4 people | Inspect hours and recurrence; do not use to judge |
| Blocked PBIs with work item age > 5 days | 3 PBIs | Where are they waiting, and why? |
| Sprint Review feedback | Network-loss message unclear | Product Owner clarifies examples and priority |

The team **does not put individual names** next to these figures. When investigating specific incidents, tracing code changes and fix ownership remains transparent per engineering process; retro data must never become a scoreboard.

### 12.3. Listening to Perspectives Before Interpreting

During the retrospective:

- Frontend Developer: "When the API changed error states, I only learned at integration."
- Backend Developer: "Timeout rules weren't locked upfront; I had to revise the contract multiple times."
- Tester: "I could test earlier with an isolated endpoint and dedicated test data."
- Product Owner: "I answered user-behavior questions when asked, yet didn't know when the team needed decisions."
- Scrum Master observes: "Many PBIs stayed open while reviews and tests queued; there may be a WIP issue."

Each statement is **data about experience and risk**, never automatic proof someone else erred. The team matches them against the timeline and work states.

### 12.4. Reconstructing the Event Sequence

| Day | What Happened | Conditions Identified |
|---|---|---|
| 1 | Selected progress-save and UI feedback PBIs | No examples for timeout/unknown states |
| 3 | UI and backend implemented assumed states | No contract tests running with changes |
| 5 | Integration testing began; parallel runs went red | Two tests shared an account and state |
| 7 | Several new PBIs were started anyway | High WIP; older PBIs not yet Done |
| 8–9 | API/UI mismatches surfaced; regression piled up | Reviews depended on one person; flaky environment |
| 10 | 7 PBIs Done, 5 not Done, overtime worked | Planning and quality practices need adjustment |

Illustrative workflow diagram:

~~~mermaid
flowchart LR
    A["PBI started"] --> B["Code UI / API separately"]
    B --> C["Wait on contract / integration"]
    C --> D["Wait on review / test data"]
    D --> E{"Tests & DoD met?"}
    E -->|"No"| F["Fix, rerun, wait"]
    F --> C
    E -->|"Yes"| G["Increment"]
~~~

**The bottleneck is not just Testing.** PBI slicing, communication contracts, and test-data policy built up queues before Testing even had a chance to verify.

### 12.5. From "Blame" to Testable Hypotheses

Instead of "QA tests slowly," the team writes:

> **Hypothesis A:** because PBIs are built in separate UI/backend layers and integrated late, testers only get an end-to-end flow at Sprint end. Splitting vertical slices and providing early endpoints/test harnesses will help work reach DoD more smoothly.

Instead of "CI is unstable," the team writes:

> **Hypothesis B:** shared test data causes order-dependent and parallel failures. If each test creates/cleans its own data, failures unrelated to product code bugs will decrease.

Instead of "the Product Owner changes requirements," the team writes:

> **Hypothesis C:** success/failure/unknown states were not clarified in refinement; UI and API made different assumptions. Using acceptance examples and contract tests before integration will surface misunderstandings earlier.

Hypotheses can be **simultaneously partially true**. The team need not pick one person or department as the "sole root cause."

### 12.6. Choosing an Impactful Pair of Experiments

The team avoids changing everything at once. They pick two **illustrative** experiments:

**Experiment 1 — Reduce Late Contract Mismatches**

- **Scope:** PBIs changing the progress-save API in Sprint B.
- **Action:** brief Three Amigos clarifying success, failure, and unknown states; add UI–API contract checks in CI.
- **Collaborators:** Product Owner clarifies business meaning; Developers with UI/API/testing skills implement.
- **Signals:** contract mismatches after mid-Sprint, work item age at integration, CI feedback time.
- **Guardrails:** do not weaken DoD, avoid creating lots of redundant/brittle tests.

**Experiment 2 — Independent Integration Test Data**

- **Scope:** test suite with history of shared-account failures.
- **Action:** each test creates unique identifiers/data, performs controlled cleanup, and waits on state instead of fixed sleeps.
- **Collaborators:** Developers and testing/infrastructure specialists.
- **Signals:** non-reproducible failure rate, time spent diagnosing red tests.
- **Guardrails:** do not disable critical checks or use real learner data against policy.

**WIP** is tracked as a **supporting condition**: the team works to finish open PBIs without declaring a universal WIP target before assessing real capacity.

### 12.7. Sprint B Results — Illustrative, Not Causal Proof

Suppose after the trial:

| Indicator | Sprint A | Sprint B | Cautious Reading |
|---|---:|---:|---|
| PBIs started | 12 | 9 | Starting fewer is not automatically progress |
| PBIs meeting DoD | 7 | 8 | Sign of better finishing; check item types |
| PBIs still open at Sprint end | 5 | 1 | End-of-Sprint bunching may have eased |
| Integration failures from shared data | 8 | 1 | Consistent with data-isolation trial |
| Contract mismatches caught after mid-Sprint | 3 | 1 | Possibly caught earlier; needs more observation |
| Members reporting late-Sprint overtime | 4 | 1 | Check hours, context, and sentiment |
| Learner progress-save defects post-release | Insufficient data | Insufficient data | **Do not conclude production quality improved** |

You cannot claim the two changes **caused** the entire difference between Sprints. Scope, PBI difficulty, staffing, dependencies, and external events may vary. Still, the signals and accounts support **keeping the experiments for a few more cycles and continuing observation**.

### 12.8. Improvement Conclusions

At the next Sprint Retrospective, the team answers:

1. **What actually changed:** isolated test data and contract tests entered CI; progress-save PBIs were clarified earlier.
2. **What was observed:** fewer shared-data red tests, more PBIs Done in a small sample.
3. **What remains unknown:** whether production quality and learner outcomes improve long-term.
4. **What's next:** keep helpful changes, revisit WIP/reviews, and monitor real defects across several Sprints.
5. **What to communicate:** technical feedback loops improved, yet evidence is insufficient to claim the Product Goal is met.

That is empirical improvement: **not just acting, but knowing what was learned and what cannot yet be concluded**.

## 13. Adapting Retrospective Methods to Team Context

### 13.1. Distributed and Asynchronous Teams

A distributed retrospective can face:

- Members across time zones.
- Quiet participants struggling to jump into crowded calls.
- Information scattered across tools and private chats.
- Uneven network connections or tool access.

Helpful practices:

1. Share goals and **non-sensitive data** before the meeting.
2. Allow logging events, experiences, and questions **asynchronously**.
3. Use synchronous time for **explaining differences, analyzing, and deciding**, rather than reading the board item by item.
4. Rotate meeting times across time zones so one group does not always bear the burden.
5. Record decisions where everyone involved has authorized access.

Do not assume online anonymity is absolute security; teams must understand **access rights, retention, and anonymity limits**.

### 13.2. Newly Formed Teams or Teams with Newcomers

When a team is new to direct feedback:

- Start with **low-sensitivity events**, what went well, and one concrete workflow issue.
- Remind everyone of respectful behavior, no interrupting, and the right to opt out of sharing personal feelings.
- Use silent writing to balance loud voices.
- Avoid individual scoring or comparing personal speeds.
- Pick one small, achievable improvement and **actually follow through** to build trust.

Do not expect a single retrospective to make a low-trust team completely safe. Safety grows through **repeated feedback received fairly and followed by consistent action**.

### 13.3. Conflict or Power Imbalances

If a manager with performance-review authority attends, members may hesitate to surface real issues.

The facilitator should:

- Clarify purpose and how information will be used.
- Provide private input channels when needed.
- Never use named quotes as disciplinary evidence outside agreed purposes.
- Route harassment, discrimination, or severe violations to appropriate processes.
- Consider a neutral facilitator when conflict runs high.

**Blameless retrospectives do not mean zero accountability**, nor are they sessions forcing vulnerable people to expose private experiences before the whole team.

### 13.4. Teams Constrained by External Dependencies

If another team's API keeps changing late, a retrospective saying "the other team should collaborate better" changes nothing.

Actions the team can take:

- Log when contracts arrived, wait times, and PBI impact.
- Split PBIs to limit dependencies where feasible.
- Propose **contract tests, versioning, and sync cadences** with counterparts.
- Ask the Scrum Master to help remove cross-team impediments.
- Adjust priorities/integration cadence when external inputs are uncertain.

The team cannot override another team's authority, yet can bring **concrete evidence and proposals** so the organization resolves the issue.

### 13.5. Retro After a Production Incident

When data loss, authorization leaks, or downtime occur:

1. Prioritize **protecting users and restoring service** via incident response.
2. Post-incident reviews build the technical timeline, impact, detection signals, and conditions allowing failure to spread.
3. The retrospective examines **how Scrum Team collaboration and quality systems** can improve.
4. Handle sensitive info, privacy data, and legal obligations in authorized channels.
5. Do not force "fun icebreakers" while coping with severe damage; choose an appropriate format and pace.

The goal is lasting improvement, **not repeating a witch hunt to find someone to blame**.

### 13.6. When Quantitative Data Is Scarce

Small or new teams may lack reliable dashboards. They can still run solid retros using:

- A few PBIs with clear timelines.
- Observed work states and blockers.
- Recorded CI/review outcomes.
- Sourced examples of user complaints or feedback.
- Member experiences, noting limitations.

Then choose **one improvement in data collection** so the next Sprint has clearer visibility. Never invent numbers or turn "we feel faster" into a fake percentage.

## 14. Combining Scrum, Kanban, Lean, and XP in Continuous Improvement

### 14.1. Scrum: Inspect and Adapt Both Product and Way of Working

Scrum uses Sprint Review to inspect the Increment/product context and Sprint Retrospective to improve **quality and effectiveness of how the Scrum Team works**.

Examples:

| Signal | Appropriate Inspection Point | Action |
|---|---|---|
| Learners misunderstand save status on network loss | Sprint Review / product feedback | Product Owner reorders Product Backlog, clarifies acceptance criteria |
| UI–API contract mismatches caught late each Sprint | Sprint Retrospective | Trial early contract tests, vertical slicing |
| Sprint Goal threatened by a dependency today | Daily Scrum and needed coordination | Developers adapt Sprint Backlog/plan |
| DoD unmet due to red integration test | Mid-Sprint, without waiting for retro | Do not report Done; resolve risk, keep status transparent |

**Retrospective is not a place to legitimize delivering an Increment that missed DoD.** It improves mechanisms so that situation occurs less often.

### 14.2. Kanban: Looking at Workflow Rather Than Busy People

Kanban helps observe:

- Excessive **WIP** piling up unfinished work.
- **Work item age** showing which open items need attention.
- **Cycle time** and its distribution for Done work to gauge delivery capability.
- **Throughput** to track items completed per interval.
- **Pull policies** to prioritize finishing before starting more.

A retrospective can ask: "What conditions make work item age rise while everyone is super busy?" That is a **workflow question**, not a demand that individuals work faster.

Kanban does not mandate an event named "Sprint Retrospective," yet service delivery, flow, and policy-improvement reviews sustain **inspect/adapt** in the workflow.

### 14.3. XP: Engineering Changes That Speed Up Learning

**Extreme Programming** provides engineering practices that make great improvement actions:

- **TDD:** catches small rule bugs while code is fresh.
- **Pair programming:** creates early review, spreads knowledge, reduces single-person bottlenecks.
- **Refactoring:** improves structure for safer change.
- **Continuous Integration:** surfaces conflicts early through frequent integration.
- **Small releases:** gathers product feedback sooner on quality slices.
- **Sustainable pace:** breaks the burnout–skip tests–bugs–rework cycle.

Do not turn a retrospective into a decree to "adopt 100% of XP tomorrow." Pick **one problem and a few mutually reinforcing mechanisms**, then verify effects.

### 14.4. Lean: Fixing at the Source and Reducing Waste

Lean stresses value, seeing workflow, cutting waste, and continuous improvement (**Kaizen**).

For a bug discovered at Sprint end:

- Ask for the **earliest reasonable point** to prevent or detect it.
- Shrink **large batch sizes** and work in progress.
- Surface abnormalities and resolve causes instead of passing defects downstream.
- Try one small change, measure, and adjust.

**This does not mean** cutting every check because checks take time. Essential security, data, and quality controls **create value by preventing risk**, not mere waste.

### 14.5. One Problem, Multiple Complementary Lenses

**Problem:** API and UI regularly mismatch error states until Sprint end.

| Lens | How It Frames the Problem |
|---|---|
| **Scrum** | How does this affect the Sprint Goal, Increment, and DoD? |
| **Kanban** | Where are work item age and integration queues growing? |
| **XP** | Can TDD, contract tests, pairing, and CI give earlier feedback? |
| **Lean** | Why do defects reach late stages, and where can rework be prevented at source? |
| **Product** | Are acceptance conditions and needed learner states clarified? |

These are not mandatory checklists to apply everywhere, but **helpful lenses to locate causes and choose interventions**.

## 15. Facilitation Techniques Matched to Retrospective Goals

### 15.1. Start – Stop – Continue

Ask three questions:

- **Start:** what should we begin trialing to improve?
- **Stop:** what creates waste/risk and can be stopped or reduced?
- **Continue:** what helped create value and should be kept?

Example:

| Start | Stop | Continue |
|---|---|---|
| Clarify timeout examples before coding API | Waiting until Sprint end for integration testing | Pairing when modifying risky modules |
| Isolate integration test data | Opening more PBIs when review is already clogged | Keeping frequent CI feedback |

**Risk:** this format easily produces opinion lists lacking evidence. Require **one concrete event/example per card** and end with one selected experiment.

### 15.2. 4Ls: Liked, Learned, Lacked, Longed for

Questions:

- **Liked:** what went well and had value.
- **Learned:** what was newly learned.
- **Lacked:** missing resources, information, or support.
- **Longed for:** what the team wishes existed in the future.

Example **Lacked**: "No isolated test accounts for parallel runs." That turns "CI is bad" into **a concrete working condition**.

**Risk:** "Longed for" can become a huge wishlist. Find a **small, feasible next step** instead of committing to build every desired tool.

### 15.3. Timeline + Events–Feelings

For Sprints with incidents or heavy dependencies, draw a timeline with two rows:

1. **Verifiable events:** API changed, CI red, PBI blocked, release, feedback.
2. **Experiences:** uncertainty, relief, worry, pressure, or confidence at that moment.

For example, a member felt relieved when a contract test caught a bug pre-merge for the first time. The team can ask **what conditions created this positive feedback**, and preserve them.

Never require anyone to share personal emotions or situations they prefer to keep private.

### 15.4. "Mad, Sad, Glad" or Sentiment Check

A format helping participants share feelings, useful when workload and psychological safety are at stake. However:

- Do not treat feelings as exact quantitative data.
- Do not pressure participants to disclose sensitive experiences.
- Pair feelings with events and conditions, then ask "what change could help?".

### 15.5. Lean Coffee for Many Topics

When many topics arise, the team proposes topic cards, prioritizes discussion order together, sets short timeboxes, and votes to continue or switch topics.

**Risk:** the most-voted topic is not necessarily the highest risk. A serious safety incident must never be dropped just because few want to discuss it publicly; use appropriate channels.

### 15.6. When to Choose Which Technique?

| Context | Helpful Technique | What to Protect |
|---|---|---|
| Normal Sprint, need focused improvement | Start–Stop–Continue | Concrete evidence and specific action |
| Team wants to keep good habits while naming gaps | 4Ls | Keep wishes from turning into an infinite backlog |
| Incident occurred, many events and differing memories | Timeline | Keep timeline from turning into individual blame |
| Overloaded team or quiet voices hesitant to speak | Silent writing, 4Ls, safe sentiment check | Private channels for sensitive topics |
| Many topics, team needs active choice | Lean Coffee or card clustering | Do not overlook severe risks |
| Multi-Sprint recurring bottleneck | Kanban metrics + timeline + causal analysis | Defined data, never used for ranking |

Do not change formats every Sprint just to avoid boredom. **Pick the format matching the question and team conditions**, then focus on post-meeting action.

## 16. Misconceptions and Anti-Patterns to Avoid

| Misconception / Anti-Pattern | Why Harmful? | Correction |
|---|---|---|
| "Retrospective is to analyze who made mistakes." | Breeds defensiveness, hides bugs, ignores system conditions | Inspect events, interactions, processes, tools, and DoD |
| "Data is enough; no need to hear from team members." | Dashboards miss context switching, pressure, uncertainty | Combine quantitative data and lived experience |
| "Whatever someone feels is objective fact." | Confuses feelings with events | Respect feelings; check conditions and evidence |
| "Psychological safety means no disagreement." | Avoids hard issues and blocks learning | Enable respectful, evidence-based dissent |
| "Removing names is enough for anonymity." | Small contexts still reveal identities | Consider privacy, viewing rights, and proper channels |
| "Always ask Why five times for everything." | Produces fake causes or disguised blame | Use 5 Whys as a tool; verify with data |
| "Root cause is always one person." | Ignores multi-condition interactions | Inspect mechanisms, controls, and detection |
| "Every Sprint needs at least 10 action items." | Inflates WIP without execution capacity | Pick 1–2 measurable, worthwhile experiments |
| "Writing an action means we improved." | Nobody acts or verifies | Attach owner, scope, review point, and signals |
| "Implemented action means successful action." | Output does not prove outcome | Watch guardrails, flow, quality, and feedback |
| "Falling velocity means the team performed poorly." | Story points are incomparable and easily gamed | Check Sprint Goal, DoD, flow, and context |
| "Higher throughput always means good quality." | Can split tickets smaller or mark Done early | Pair with quality, outcome, and work-item definitions |
| "Green CI means all risks are gone." | Tests may be missing or run on unrepresentative environments | Check reliability, risk coverage, and production |
| "When CI flakes repeatedly, temporarily skip tests to finish Sprint." | Cuts bug detection and erodes trust | Investigate and stabilize tests; manage exceptions tightly |
| "If the team can't fix it, don't log the impediment." | Organizational issues stay hidden | Document evidence, authority, and support path |
| "Scrum Master must solve everything for the team." | Weakens self-management and shared ownership | Scrum Master helps remove impediments; Developers/PO own their spheres |
| "Product Owner can ask to drop DoD to hit a deadline." | Destroys Increment integrity and pushes risk to users | Uphold quality; negotiate scope appropriately |
| "Retrospective is the only place to raise blockers." | Feedback arrives too late | Handle blockers continuously; retro inspects patterns and system improvements |
| "Without big datasets, you cannot improve." | Misses low-risk small experiments | Note evidence limits, measure suitably, and learn |
| "The team progressed because Sprint B beat Sprint A." | Scope, sample size, and external factors may differ | Read before–after cautiously and continue testing |
| "Bring severe incidents straight to full-team retro." | May leak sensitive info or pressure affected members | Use incident response, postmortem, and authorized channels |
| "Retrospective must be cheerful, avoiding hard issues." | Hides conflicts and real pain points | Build respectful honesty and action |
| "Once an action is chosen, it cannot change." | Forces team to keep an ineffective trial | Keep–adapt–stop based on evidence |

## 17. Checklist for Running an Event-Based Retrospective

### 17.1. Before the Session

1. **Purpose:** what do we need to learn to raise quality or effectiveness?
2. **Sprint Goal:** are the Sprint Goal and actual status clear?
3. **DoD:** is Done distinguished from merely code-complete?
4. **Events:** do we have a timeline or enough evidence to discuss?
5. **Flow:** are WIP, work item age, cycle time, and throughput interpreted properly?
6. **Quality:** which regressions, CI signals, or user feedback apply?
7. **Conditions:** dependencies, capacity, WIP, tools, pace, and decision rights?
8. **Safety:** can participants speak without performance-review retaliation?
9. **Privacy:** are sensitive data and details protected?
10. **Prior actions:** did the team check outcomes of the last retro's experiments?

### 17.2. During the Session

11. **Distinguish:** events, metrics, feelings, and hypotheses?
12. **All voices:** do quieter or remote members have ways to contribute?
13. **Blameless:** do questions target mechanisms rather than labeling people?
14. **Balanced:** did we look at what helped succeed as well as what hindered?
15. **Causes:** are verified items marked separately from items needing checks?
16. **Authority:** what can the team change itself vs. what needs organizational support?
17. **Prioritize:** did the team pick few items rather than an endless list?
18. **Improvement hypothesis:** what change is expected to produce what effect?
19. **Quality:** are DoD and mandatory risk controls preserved?

### 17.3. After the Session

20. **Actions:** are collaborators, scope, and tracking place clear?
21. **Capacity:** is time allocated to improvement work instead of pushing it to overtime?
22. **Signals:** are review criteria defined for flow/quality/working conditions?
23. **Guardrails:** what must not worsen during the trial?
24. **Review point:** in or after which Sprint will we evaluate?
25. **Visibility:** do relevant stakeholders know the decision and trade-offs?
26. **Adaptation:** if results contradict predictions, are we ready to adjust/stop the trial?

This checklist is a **self-review tool**, not a rigid script to read item-by-item in every retrospective. Scale detail to risk and team context.

## 18. Practice Exercises

### Exercise 1 — Classifying Events, Feelings, and Hypotheses

Read these statements:

1. "At Sprint end, 5 of 12 PBIs had not met Definition of Done."
2. "I feel reviews always arrive too late."
3. "Three tests write to the same test account, possibly causing conflicts."
4. "On Day 6 the pipeline went red in parallel runs, yet passed when run alone."
5. "If we cap WIP in development, the testing queue may shrink."
6. "We should switch test accounts to an isolated-data mechanism."

**Task:** classify as **event/data, feeling, cause hypothesis, improvement hypothesis, or decision**. For unverified statements, note what evidence to gather.

**Hint:** (1) status data if DoD is applied consistently; (2) feeling; (3) cause hypothesis needing verification; (4) test event; (5) improvement hypothesis; (6) action proposal.

### Exercise 2 — Designing a 75-Minute Agenda

An eight-person team runs two-week Sprints. Some members work remotely; two newcomers rarely speak. Main issues are PBIs waiting for review at Sprint end and several flaky tests.

**Task:**

- Divide 75 minutes into **opening, gathering data, generating insights, choosing actions, closing**.
- Describe how to gather quieter members' input without forcing personal emotional disclosure.
- Identify three pieces of data to prepare beforehand.
- Write two conversation rules protecting psychological safety.
- Specify one minimum required output after the meeting.

### Exercise 3 — Building a Timeline

A Sprint has these milestones:

- Day 2: API starts changing error-status format.
- Day 4: UI finishes coding against old contract.
- Day 6: integration tests start running and fail.
- Day 8: team realizes UI and API assumed different formats.
- Day 9: Tester adds network-loss example, finding wrong message.
- Day 10: many PBIs remain waiting for testing and review.

**Task:**

1. Build a two-column timeline of **events** and **working conditions**.
2. Ask at least three non-blaming **"why?"** questions.
3. Point out where feedback could have arrived earlier.
4. Propose one improvement with a testable hypothesis.
5. Note one unknown requiring further investigation.

### Exercise 4 — Using 5 Whys Without Blame

Bug: integration tests frequently fail randomly on CI yet pass locally on a Developer's machine.

**Task:**

- Write up to five Why questions probing test data, concurrency, and environment conditions.
- Mark answers as **verified** or **hypothesis**.
- Do not end at "because person X was careless."
- Propose one technical improvement with collaborators and a reliability metric.
- State the risk of merely "rerunning until green."

### Exercise 5 — Choosing Few High-Impact Actions

In a retro, the team lists seven ideas:

1. Isolate data for integration tests.
2. Add more status-update meetings.
3. Add contract tests for key APIs.
4. Rewrite the entire frontend.
5. Pair when modifying single-owner modules.
6. Require every Developer to write at least 20 unit tests/day.
7. Trial a WIP limit to prioritize finishing.

**Task:** pick **at most two actions** for the next Sprint. Explain which events and risks they address, why the others are deferred now, and set two signals/guardrails.

**Hint:** avoid adding meetings and test-count quotas as ends in themselves; do not rewrite systems without evidence.

### Exercise 6 — Reading Sprint A and B Metrics

| Signal | Sprint A | Sprint B |
|---|---:|---:|
| PBIs started | 12 | 9 |
| PBIs meeting DoD | 7 | 8 |
| PBIs still open at Sprint end | 5 | 1 |
| Shared-data integration test failures | 8 | 1 |
| Post-release user defects | Insufficiently measured | Insufficiently measured |

**Task:**

1. Name two signals that may support continuing the trial.
2. Explain why you cannot conclude fixed productivity rose from two Sprints.
3. Point out one missing metric that should be added.
4. Ask one question about PBI definitions or complexity before–after.
5. Propose criteria for keeping or adjusting the trial in Sprint C.

### Exercise 7 — Retrospective in a Distributed Team

A team has members in Vietnam, Europe, and the US. Online retrospectives are usually dominated by the largest local group; others participate little, and some cannot attend due to time zones.

**Task:** design fairer asynchronous data collection and synchronous discussion. Specify:

~~~text
Retro goal:
How data is shared pre-session:
Input channel and privacy limits:
How quieter members participate:
How meeting timing is chosen:
How absent members' input is included:
Decisions / collaborators:
What to measure after a few cycles:
~~~

### Exercise 8 — Issues Beyond Team Authority

A team cannot run integration tests because the organization has only one shared environment, and test-database creation rights sit with another department. The Scrum Team logged this issue in three retrospectives.

**Task:**

1. Explain why this is a systemic impediment rather than telling Developers to "try harder."
2. Propose data proving impact: wait time, test failures, work item age, etc.
3. State the Scrum Master's support accountability and how to coordinate with authorities.
4. Offer a temporary mitigation **without violating access-control policies**.
5. Define a review point to avoid logging the same issue endlessly with no movement.

### Exercise 9 — Writing an Improvement Experiment Card

The team notices PBIs regularly wait until Sprint end for testing, causing regressions to be caught too late.

Fill in the template:

~~~text
Related Product Goal / Sprint Goal:
Concrete problem:
Baseline events and data:
Related working conditions:
Cause hypothesis:
Improvement hypothesis:
Concrete action next Sprint:
Trial scope:
Collaborators / support:
Flow signals:
Quality signals:
Guardrails / non-negotiables:
Review point:
Criteria to keep, adapt, or stop:
~~~

**Hint:** a good card can verify impact; do not just write "Whole team tries harder to test early."

### Exercise 10 — Incident Postmortem vs. Sprint Retrospective

After release, a bug wiped learner progress and forced overnight incident response. A manager wants to invite the entire company into the Sprint Retrospective to find "who wrote the bug."

**Task:**

1. Distinguish what belongs in **immediate response**, **incident postmortem**, and **Sprint Retrospective**.
2. Explain why turning retro into an individual blame session is harmful.
3. Describe how to protect learner data and sensitive details in discussion.
4. Propose one source-level control and one operational-feedback improvement.
5. State how to evaluate changes after a few Sprints.

### Exercise 11 — Balancing Metrics and Sentiment

A team reports rising throughput, yet many members feel burned out, work overtime, and frequently skip thorough reviews.

**Task:** explain why rising throughput **does not prove the working system improved**. Propose two quality signals, two sustainability signals, and a safe way to discuss with the team. Suggest WIP or planning adjustments that preserve DoD.

### Exercise 12 — Designing a Retrospective for Your Project

Pick a real Sprint or work period with authorized data. Complete a short design:

~~~text
Retrospective goal:
Participants and safety rules:
Key events:
Flow / quality / product signals:
Team experiences to listen to:
Prominent working conditions:
Verified facts / unknowns:
1–2 cause hypotheses:
Improvement actions within team authority:
Impediments needing organization / PO / Scrum Master help:
Scope, collaborators, signals, and guardrails:
Re-evaluation point:
What to communicate to stakeholders:
~~~

**Self-check:** does your design show participants **understanding the working system better and having a viable experiment**, or merely listing complaints and slogans?

## 19. Summary

Organizing retrospectives around verifiable events and working conditions turns **Sprint Retrospectives and Agile improvement loops** into high-impact learning:

1. **Start from what happened:** timelines, Done status, flow/quality data, and participant experiences.
2. **Separate events from feelings and hypotheses:** respect lived experience without inferring causes without evidence.
3. **Inspect system conditions:** WIP, PBI size, requirement clarity, CI, environments, dependencies, decision rights, and pace.
4. **Ensure psychological safety:** probe mechanisms rather than labeling people; use proper channels for sensitive matters.
5. **Use retrospectives for their true purpose:** improving quality and effectiveness; Sprint Review inspects Increment/product context, Daily Scrum adapts plans toward the Sprint Goal.
6. **Verify causal analysis:** 5 Whys, timelines, or causal maps only aid questioning—they are not proof by themselves.
7. **Select few actionable experiments:** state action, collaborators, scope, signals, guardrails, and review point; allocate real capacity.
8. **Measure outcomes and protect quality:** WIP, work item age, cycle time, throughput, CI, production bugs, and user outcomes must be viewed together; never weaken Definition of Done.
9. **Combine Scrum, Kanban, XP, and Lean as needed:** organizational, flow, and technical improvements reinforce each other for early feedback, reliable Increments, and sustainable pace.
10. **Close the learning loop:** after trialing, examine what changed and what remains unclear, then **keep, adapt, or stop** instead of repeating the same promise every Sprint.

> **Guiding question:** "If a difficulty recurs across multiple Sprints, **which events and conditions allow it to appear**, and what small experiment can produce **new evidence** that our way of working is improving?"

### References

- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — Sprint Retrospective purpose, improving quality/effectiveness, Scrum Team accountabilities, and Sprint Backlog.
- [Manifesto for Agile Software Development](https://agilemanifesto.org/) and [12 Principles](https://agilemanifesto.org/principles.html) — technical excellence, sustainable pace, and regular reflection to adjust behavior.
- [The Kanban Guide](https://kanbanguides.org/) — Definition of Workflow, WIP, work item age, throughput, and cycle time in workflow management.
- Esther Derby and Diana Larsen, *Agile Retrospectives: Making Good Teams Great* — Set the Stage, Gather Data, Generate Insights, Decide What to Do, and Close facilitation framework.
- [Agile Alliance — Retrospective](https://agilealliance.org/glossary/retrospective/) — purpose and common practices of Agile retrospectives.
- [Google SRE — Postmortem Culture](https://sre.google/sre-book/postmortem-culture/) — learning from incidents, blameless postmortems, and improving preventive mechanisms.
- [Agile Alliance — Extreme Programming](https://agilealliance.org/glossary/xp/) — TDD, pair programming, refactoring, continuous integration, and small releases.
- [Lean Enterprise Institute](https://www.lean.org/) — Kaizen, value-system thinking, waste reduction, and continuous improvement.
