# Relationship Between Kanban, Agile, and Existing Processes

## Learning Objectives

After this lesson, you can:

- Distinguish **Agile** as a system of values and principles, **Kanban** as a way to manage and improve workflow, and **existing processes** as how an organization currently delivers value.
- Explain why a team can **layer Kanban onto an existing process without replacing it wholesale**, and why putting up a card board alone does not mean flow is well managed.
- Design a right-sized **Definition of Workflow (DoW)**: unit of work, start/finish points, states, policies, **WIP** controls, and Service Level Expectation (**SLE**).
- Apply **pull, limiting work in progress, frequent feedback, and evolutionary improvement** to cut bottlenecks instead of keeping everyone busy at all costs.
- Distinguish **WIP, throughput, work item age, and cycle time**, using each properly without equating system speed with individual productivity.
- Describe how **Kanban pairs with Scrum**, XP, or ongoing maintenance, support, and deployment workflows without inventing non-existent rules for either method.
- Practice transforming an e-learning platform workflow, identifying bottlenecks, proposing policies, and selecting metrics to validate improvements.

## 1. Three Conceptual Layers to Keep Separate

A learning-platform team follows this process:

> Request from Product Owner → Analysis → Design → Coding → Testing → Release.

After hearing about Kanban, a member proposes: "Drop the old process, set up a To do / Doing / Done board, and we've switched to Agile."

That proposal conflates three distinct things:

1. **Agile** mainly answers: *Which collaboration and decision-making principles do we value to deliver value amid change?*
2. **Kanban** answers: *How do we define, visualize, manage, and continuously improve our workflow?*
3. **Existing processes** answer: *How does the organization currently intake requests, decide, build, verify, and ship results to users?*

Kanban can be applied **over an existing process**, rather than automatically replacing it. This works particularly well when arrival rates fluctuate, maintenance/incident requests mix in, or a team wants better delivery without immediately altering every organizational role and mandate.

### 1.1. Comparison Table

| Lens | Agile | Kanban | Existing Process |
| --- | --- | --- | --- |
| **Essence** | Values and principles for adaptive software development. | Strategy and practices for managing value flow and optimizing how work traverses the system. | Current steps, policies, roles, tools, and operating habits. |
| **Core question** | How do we build useful software, collaborate, and embrace feedback and change? | How does work start, wait, move, and finish—and what should improve? | Which steps does the team currently take, and who makes which decisions? |
| **Immediate overhaul required?** | Does not prescribe one single process. | Does not require tearing out existing steps upfront; requires defining and managing workflow. | Can keep helpful parts and fix wasteful ones. |
| **Measure of value** | User outcomes, feedback, software quality. | Smoothness, predictability, and delivery effectiveness. | Context-dependent; may currently emphasize staff utilization or compliance. |
| **Example** | Deliver small product slices for early feedback. | Limit WIP, track cycle time, monitor blocked work. | Mandatory security testing step and production release policy. |

Kanban **does not automatically mean Agile**. A team can use Kanban on steady operational tasks without iterative-incremental software development. Conversely, a Scrum Team can live Agile principles without Kanban metrics. Combined, Kanban helps teams **deliver value more often, get faster feedback, and improve continuously**.

### 1.2. Relationship Diagram

```mermaid
flowchart TD
    A["Agile: values and principles"] --> C["Build useful software, learn from feedback"]
    B["Existing process: actual steps and policies"] --> D["Definition of Workflow"]
    K["Kanban: manage and improve workflow"] --> D
    D --> E["Visualize, control WIP, pull rules"]
    E --> F["Measure flow and spot bottlenecks"]
    F --> G["Trial small improvements and measure results"]
    G --> D
    G --> C
```

The arrow from Kanban to Agile represents **Kanban's ability to support Agile goals**, not that Kanban is mandatory to be Agile.

## 2. Why Does Kanban Fit Evolutionary Improvement Thinking?

A defining trait of the **Kanban Method** in knowledge work is **starting with what you do now**, observing the live system, and changing via verifiable steps.

Commonly emphasized principles:

- **Start with current practice:** understand how requests actually traverse the organization before inventing an idealized workflow.
- **Respect existing roles, responsibilities, and policies:** do not erase needed titles or compliance steps just to "do Kanban."
- **Pursue evolutionary change:** surface issues, test improvements, observe impact, and adapt further.
- **Encourage leadership at every level:** anyone spotting a bottleneck can bring evidence and propose fixes.

This is an **organizational change approach**, not merely a fixed list of columns. That framing aligns with the *Kanban Method*; meanwhile **The Kanban Guide** describes Kanban as a **strategy for optimizing value flow through a process**. Both emphasize seeing, controlling, and improving workflow.

### 2.1. Small Steps Do Not Mean Tolerating Every Flaw

"Start with what you do now" does **not** mean:

- Keeping valueless approval steps that cause pure delay forever.
- Keeping departmental silos that fracture end-to-end feature delivery.
- Treating a card-filled board as enough without WIP limits or wait tracking.
- Delaying critical security fixes because "change must be slow."

Evolutionary change means **evidence-based, stepwise verification**. Critical risks or mandatory rules still require timely action matching their impact.

### 2.2. Example of a Small Yet Impactful Change

Current reality: coded features wait days on average for testing while developers keep starting new features.

Instead of buying new tools or rewriting the entire process, the team trials:

1. Separating **"Waiting for Testing"** and **"In Testing"** on the board.
2. Setting a policy against starting excessive new work while testing is congested.
3. Having Developers help prepare test data and automated tests when no items wait ready for dev.
4. Measuring cycle time, blocked-item age, and late defects before and after.
5. Keeping, tuning, or dropping policies based on evidence.

This is a **workflow improvement experiment**, fitting Agile's incremental delivery and continuous improvement.

## 3. From Current Process to Definition of Workflow

Effective Kanban starts by knowing **which value stream is being managed**. The Kanban Guide calls that shared definition and visualization the **Definition of Workflow (DoW)**.

A clear DoW clarifies:

1. **Unit of value / work item** flowing through the system: user stories, bugs, support requests, spikes, config changes?
2. **Start point:** when does an item begin counting as started in the workflow?
3. **Finish point:** when does an item count as completed?
4. **States** work traverses between those two milestones.
5. **WIP controls:** limits or policies regulating active items.
6. **Explicit policies** governing movement across the workflow, including transition criteria and blocked handling.
7. **Service Level Expectation (SLE):** expected completion window grounded in suitable evidence when available.

Teams need not share identical column counts or rules. A DoW simply needs enough clarity so **everyone shares the same boundaries**—otherwise metrics turn meaningless.

### 3.1. Start and Finish Points Matter More Than Column Names

One organization counts work "started" when a user submits a request; another counts "started" when the team actively pulls it. The two yield different measurements.

Example:

```text
Request Intake              INSIDE THE DoW
      │                    ┌──────────────────────────────────────────────┐
      ▼                    ▼                                              ▼
    Ideas → Clarify →   Ready   → Developing → Waiting Test → Testing → Done
                          ↑                                              ↑
                        Start                                          Finish
```

If the DoW starts at **Ready** and ends at **Done**, DoW cycle time **excludes time ideas sat unpulled in queues**. If users care about submission-to-service time, also track **lead time across a broader boundary**.

Never compare two metrics with different boundaries as if they measured the same thing.

### 3.2. Real Current State First, Ideal State Later

Documented diagrams often diverge from reality:

- Docs say "code → test → deploy"; reality includes waiting for security review.
- Docs say "testing done = release"; reality relies on one person provisioning staging.
- Docs say one task at a time; reality brings constant outage interruptions.

Kanban **brings hidden waits and steps into the open**, helping teams separate **system issues** from unfairly blaming individuals.

## 4. Visualizing Work and Value Flow

A Kanban board is a handy way to view a DoW, whether physical sticky notes or digital tools; **tools never create Kanban by themselves**.

Illustrative workflow for an e-learning team:

```text
Backlog | Ready | Developing (WIP 3) | Reviewing | Testing (WIP 2) | Done
   8   |   4   | S1  S2  S3         |    S4     |   S5  S6         | S7  S8

Illustrative policies:
- Every card shows item title, value, collaborators, start timestamp.
- Blocked cards stay clearly flagged and remain in WIP while inside
  active work boundaries.
- Pull new work only when capacity opens and agreed WIP limits hold.
- Done must satisfy product quality/completion criteria.
```

**WIP limits of 3 or 2 are purely illustrative**—no single number fits all teams. Whether limiting total workflow WIP, column WIP, or another policy, state counting rules, exception criteria, and responses when limits are reached.

### 4.1. What Should a Work Card Display?

| Information | Benefit for Flow Management |
| --- | --- |
| Desired user or product outcome | Stops optimizing card counts while forgetting value. |
| Item type and priority level | Separates critical bugs from routine enhancements. |
| DoW start timestamp | Enables computing work item age. |
| Current state and state-entry date | Exposes queues, congestion, and wait times. |
| Impediments / dependencies | Shows where help is needed instead of hiding blocks. |
| Done criteria | Keeps quality and finish boundaries consistent. |

Avoid turning cards into bloated forms full of fields nobody uses to make decisions. **Right-sized transparency** beats metadata overload.

### 4.2. Not Every Column Adds Value

Some review steps provide vital quality gates; others linger solely from cross-department handoff habits. Inspecting the flow map, ask:

- Which quality, safety, or compliance risk does this step protect?
- Does it inform decisions or merely generate wait time?
- Can checks run **earlier or in parallel** to cut waits?
- Can repetitive checks be automated while keeping proper accountability?

Aim to **deliver value more safely and predictably**, never arbitrarily deleting tests, security, or compliance just for prettier cycle times.

## 5. Pull and WIP Limits: Manage Instead of Piling On

### 5.1. How Push and Pull Differ

**Push:** When one person or group finishes their piece, they hand work to the next step regardless of whether downstream has capacity.

**Pull:** A team or step takes new work **when capacity opens under agreed policies**. Work moves through the flow at processing capacity instead of being shoved forward.

Example:

- Developers finish five stories while testing can handle only two, creating a three-story queue.
- If coding keeps opening fresh items daily, "code-complete" counts grow while **product completion dates** fail to advance.
- By swarming to test, slicing smaller, prepping test data, and capping active stories, the team delivers value slices sooner.

**Pull never means sitting idle when finished.** Contributors can help congested steps, lower risk, automate tests, clarify upcoming items, or strengthen team skills.

### 5.2. WIP and Its Effect on Completion Time

**Work in Progress (WIP)** is the count of work units started but not finished within DoW boundaries. Starting too much at once fragments capacity, raises context switching, lengthens queues, and obscures what needs finishing first.

WIP limits create **signals forcing flow conversations**:

1. When active development hits its cap, stop automatically pulling new work.
2. Find near-Done or blocked items needing support.
3. If testing clogs, focus collaboration on clearing testing.
4. Only once an item finishes and real capacity opens, pull the next item.

WIP limits **never measure individual output**. Stepping away from one's specialty briefly to help finish a vertical slice often improves whole-system results.

### 5.3. Handling WIP Limit Breaches

Production outages sometimes force urgent work. When that happens:

- State **the exception rationale** and authorized decision-maker.
- Mark paused or deferred work, reflecting true WIP.
- Communicate forecast shifts on other items.
- Once stable, examine why the exception happened and whether policies need tuning.

If the team invokes "exceptions" constantly to bypass WIP, limits stop regulating flow. The root issue is **unmanaged policies**, not just tight numbers.

## 6. Explicit Policies: Enabling Shared Understanding

Kanban encourages publishing **how work enters, progresses, shifts steps, handles risk, and finishes**. These are practical workflow operating rules, not heavy bureaucratic manuals.

Example table:

| Policy Area | E-Learning Product Example | Risk If Unclear |
| --- | --- | --- |
| **Intake** | Pull new stories only with clear target value, verifiable checks, and open capacity. | Vague items start and stall mid-way. |
| **Pulling** | When WIP opens, pick highest-ranked item by value and dependencies. | Everyone grabs easy or pet tasks. |
| **Moving to testing** | Integrated build and baseline data ready to verify behavior. | Testing stalls repeatedly on broken builds or missing data. |
| **Blocked handling** | Flag "Blocked," log reason and next step; keep WIP status consistent. | Stalled work disappears and skews metrics. |
| **Completion** | Meets Definition of Done or product quality standards. | Cards marked Done while users still can't use features. |
| **Urgent work** | Specific classification rules, impact notice, and incident handling. | Every requester tags their item urgent. |

If using Scrum, **preserve the Product Owner, Sprint Goal, Sprint Backlog, Increment, and DoD**; Kanban policies must never erase or blur Scrum's commitments.

## 7. Four Core Flow Metrics

The Kanban Guide highlights measuring **flow** via four minimum metrics: **WIP, throughput, work item age, and cycle time**.

| Metric | Interpretation | Example | Caveat |
| --- | --- | --- | --- |
| **WIP** | Started, unfinished items at viewing time. | 6 stories inside DoW today. | Keep boundaries and blocked rules consistent. |
| **Throughput** | Items completed per unit of time. | 4 stories Done this week. | Avoid naive comparisons if story sizes/types vary sharply. |
| **Work item age** | Elapsed time since an active item started. | Story S2 has been in the system 9 days unfinished. | Useful for early action; not remaining time. |
| **Cycle time** | Elapsed time from start to finish of a **completed item**. | S1 took 4 calendar days Start to Done. | Not effort hours; keep milestones consistent. |

Beyond these four, teams can watch **lead time**, per-state wait times, blocked rates, defect rates, or user-outcome metrics—useful whenever clearly defined and tied to decisions.

### 7.1. Arithmetic Example for One Workweek

Suppose under a DoW from **Started** to **Done**, the team finishes four items:

| Finished Item | Cycle Time |
| --- | ---: |
| S1 — Course overview page | 3 calendar days |
| S2 — Free enrollment | 5 calendar days |
| S3 — Open first lesson | 7 calendar days |
| S4 — Fix progress display bug | 9 calendar days |
| **Illustrative mean** | **6 calendar days** |

Calculation: (3 + 5 + 7 + 9) / 4 = **6 calendar days**. That is **the mean of four items**, not a promise the next item finishes in 6 days.

If story S5 sits active at day 11, it stays **outside the finished cycle time table**, yet **work item age = 11 days** signals delay risk worth checking today.

Inspect **distributions** and outliers, not averages alone. A team with many two-day items and a few three-week items behaves differently from one with uniform items.

### 7.2. Little's Law — Understanding Its Limits

In a stable system with consistent boundaries and measurement conditions, **Little's Law** states:

```text
L = λ × W

L: average number of items in the system
λ: average completion rate (when stable)
W: average time in the system
```

In software workflows, loosely:

```text
Average WIP ≈ Average Throughput × Average Cycle Time
```

**Illustrative example:** With average WIP = **8** and average throughput = **2 items/week**, average time in the system approximates **8 / 2 = 4 weeks**, when applicability conditions hold.

Never conclude:

- Every item finishes in exactly four weeks.
- Halving WIP definitely halves cycle time in all circumstances.
- Lower WIP is always better regardless of capacity, work mix, and goals.
- Boosting throughput via arbitrary card splitting automatically raises user value.

This relationship **helps frame system questions**, never guarantee dates for a specific story.

## 8. Forecasting with SLE: "Likely When?" Instead of "Promised Date?"

**Service Level Expectation (SLE)** describes how long items typically traverse the workflow from start to finish, commonly expressed with a **duration and probability** when suitable historical data exist.

For example, after reviewing cycle times for comparable items, a team can say:

> "From relevant historical data, roughly **85% of items** finished in **10 calendar days or less** from Start to Done."

That describes **the observed historical distribution**. It can anchor an **SLE for similar work**, yet never guarantees any arbitrary story finishes within 10 days. Verify similarity in sizing, policies, capacity, and data before forecasting.

### 8.1. SLE Differs from SLA

- **SLE:** workflow performance expectation helping teams and stakeholders discuss delivery risk; often probabilistic in Kanban.
- **SLA (Service Level Agreement):** formal service commitment with obligations and consequences per contract/policy, such as customer incident response deadlines.

They may relate yet **must never be conflated**. An SLE does not become a contractual guarantee on its own.

### 8.2. Acting on Work Item Age Before Too Late

Suppose internal SLE is "85% of items of this type finish in 10 days." Today:

| Story | Active Age | Status | Appropriate Response |
| --- | ---: | --- | --- |
| S6 | 2 days | In development, unblocked. | Monitor normally. |
| S7 | 7 days | Waiting on test data. | Check dependency, help unblock. |
| S8 | 11 days | Blocked on external integration. | Prioritize sync, assess forecast risk and handling rules. |

**Never assume** S8 definitely failed or its owner is incapable. Age simply states **how long the item has sat in the system**; investigate causes and cut risk.

## 9. End-to-End Case Study: Layering Kanban onto an E-Learning Process

### 9.1. Initial Context

A team builds enrollment, learning, and certificate features using this process:

1. Product Owner or business submits requests.
2. Analysts clarify requirements.
3. Developers build features.
4. Testers verify.
5. Operations ships builds to users.

The team already has release quality gates, an issue tracker, and weekly syncs. Yet **work repeatedly stalls between steps**:

- Developers finish code and dump it onto overloaded testing.
- Testing finds missing acceptance criteria and bounces items back for clarification.
- Integration bugs wait on data specialists or ops permissions.
- Managers count "code-complete" tickets yet struggle to know when software is **truly Done**.

There is no need to abolish Product Owners, testers, tracking tools, or compliance rules. First, **see the real workflow accurately**.

### 9.2. Building a DoW for One Item Class

Choose **user stories and routine product bugs** as the items in one workflow; critical incidents follow a separate policy.

| DoW Component | Agreed Illustrative Choice |
| --- | --- |
| **Work item** | Story or bug with clear outcome/completion criteria. |
| **Start point** | When pulled from "Ready" into "In progress." |
| **Finish point** | Meets "Done" standard, integrated and verified as required. |
| **States** | Ready → Developing → Reviewing → Testing → Done; blocked items flagged visibly. |
| **WIP control** | Max 4 active items across the flow during trial; adjust if data show misfit. |
| **Pull policy** | Pull by priority order when WIP has room, collaborators clear, and no mandatory prerequisite skipped. |
| **Completion policy** | Satisfies product requirements/DoD; never "code complete" alone. |
| **Initial SLE** | Collect baseline data before stating confident percentages; explicitly note "insufficient data yet." |

A limit of **4** here is a **trial figure**, not a universal rule. Teams can cap columns, item classes, or total flow provided rules stay public and genuinely manage WIP. When stories vary wildly in size, classify or slice them so metrics hold meaning.

### 9.3. First Small Change

Previously, the team kept **opening new work** despite three stories waiting in testing. Proposed shifts:

- Make started items, blocked items, and item ages clearly visible.
- Near the WIP limit, **prioritize finishing** queued stories instead of pulling the next story.
- Developers pair with testers to prep business examples and test data earlier.
- Selectively automate critical risk-based integration tests rather than pushing QA to the end.
- In short flow reviews, focus on aging cards, queues, and unblocking steps.

The team **keeps existing org roles**, preserving product priority authority and mandatory quality checks.

### 9.4. Comparing Outcomes with Fitting Metrics

Suppose the team gathers data keeping **Start/Done rules unchanged**, comparable items, and steady staffing. Numbers below are **purely illustrative**:

| Signal | Prior Period | Trial Period | What to Investigate |
| --- | ---: | ---: | --- |
| Average WIP | 9 stories | 5 stories | Did WIP drop from faster finishes or fewer starts? |
| Median cycle time | 13 calendar days | 8 calendar days | Did story sizes or external waits differ? |
| Mean throughput | 4 stories/week | 4 stories/week | Steadier delivery without raising ticket counts? |
| Cards blocked > 5 days | 5 | 2 | Did unblocking policies truly help? |
| Severe post-release defects | 1 in period | 1 in period | Too soon to claim better quality; keep monitoring. |

Do not rush to declare **Kanban cut cycle time by 38.5%** from two small samples without checking data hygiene and confounders. Numerically 13 to 8 is 5 days, yet **root causes of the difference require verification**.

Even more importantly, check **whether learners get features sooner, face fewer bugs, and provide faster feedback**. A clean board and low WIP create no user value on their own.

### 9.5. Adapting Further from Feedback

If post-trial bugs stem from vague acceptance criteria, add **three-amigos chats before pulling work**, write concrete examples, and test risks earlier. If blocks stem mostly from environment permissions, streamline access policies, self-service environments, or ops collaboration.

Kanban gives you **visibility and improvement mechanics**, yet solutions for each bottleneck must target **causes inside the real system**.

## 10. Kanban and Scrum: Can They Work Together?

**Yes.** Scrum and Kanban address different dimensions:

- **Scrum** is a framework of accountabilities, events, artifacts, and commitments helping teams create value via **Sprints** and **Increments**.
- **Kanban** helps teams **define, manage, and improve workflow**, without requiring replacing Scrum's accountabilities or events.

A **Scrum Team** can apply Kanban flow techniques inside Sprints—workflow boards, WIP limits, aging analysis, and cycle time.

### 10.1. Combination Example

A Scrum Team has the Sprint Goal:

> "Learners enrolled in Intro Java can safely resume their exact unfinished lesson."

Developers run the workflow:

```text
Sprint Backlog → Developing (WIP 2) → Testing (WIP 2) → Done (meets DoD)
```

In **Daily Scrum**, Developers inspect the Sprint Goal and Sprint Backlog while watching blocked cards and item ages. With two cards queued in testing, the team collaborates to finish them before starting new items.

This **does not turn Daily Scrum into another meeting**, replace the Sprint Goal with throughput targets, or turn the Scrum Master into a task dispatcher. It simply **layers flow management** inside Scrum's accountabilities.

### 10.2. What Must Stay Intact If Still Calling It Scrum

| Scrum Element | What Must Not Be Lost When Adding Kanban |
| --- | --- |
| **Product Owner** | Accountability for maximizing value and effective Product Backlog management. |
| **Scrum Master** | Accountability for establishing Scrum properly and Scrum Team effectiveness. |
| **Developers** | Self-managing plans, creating useful Increments, and upholding DoD. |
| **Sprints and events** | Keep Sprints plus Sprint Planning, Daily Scrum, Sprint Review, Sprint Retrospective true to purpose and timebox. |
| **Product Goal / Sprint Goal** | Use goals to guide selection and judge progress; never let flow metrics replace goals. |
| **Increment / DoD** | Work missing DoD never counts as a completed Increment. |

**Kanban does not force a Scrum Team into continuous deployment**, though teams can release Increments multiple times whenever product and policy permit. Neither does the Scrum Guide restrict releases solely to Sprint end.

### 10.3. Is Kanban "Scrum Without Sprints"?

No. Dropping Sprints and Scrum events means a team no longer practices full Scrum merely by keeping user stories or a Product Owner title. They may be using a flow-based approach, Kanban, or a hybrid. **Name the actual way of working accurately and clarify accountabilities and policies.**

Conversely, a Scrum Team using a pull board and WIP limits remains a Scrum Team as long as core Scrum elements stay intact.

## 11. Kanban, XP, and Quality Software Development

Kanban prescribes no specific software engineering techniques. It exposes stalls in testing, integration, or deployment; **Extreme Programming (XP)** and other engineering practices help fix those root causes.

| Signal via Kanban | Supporting Engineering Practice | What to Verify |
| --- | --- | --- |
| Stories wait too long for testing | Automated tests, TDD where fitting, dev–test pairing | Did wait times and regression defects fall? |
| Frequent integration failures | Continuous Integration (CI), small changes, API contract tests | Build failure rate, fix time, blocked story count. |
| Small changes drag due to rigid code | Refactoring, simple design, reviews, pair programming | Did cycle time, bugs, and modifiability improve? |
| Manual-heavy releases | Automated deployment, post-deploy verification, proper rollbacks | Time from Done to users, deployment incidents. |

**TDD, CI, and pair programming are not "mandatory Kanban rules."** They are technical options raising quality and adaptability. For an Agile team, the true goal remains shipping **working software**, gathering feedback, and improving continuously.

## 12. Kanban Outside Scrum Contexts

Kanban also fits environments not organized around Sprints:

### 12.1. Maintenance and Production Support Teams

Work arrives continuously with varying urgency. A workflow might look like:

```text
Intake → Triage → In Progress → Waiting Verification → Completed
```

Maintain explicit policies for **critical outages**, routine support tickets, and improvement work. Separate SLEs per item class when data warrant it. Never merge "fix typo" and "restore payment gateway" into one shared SLE when risk profiles differ sharply.

### 12.2. Multi-Gate Compliance Processes

Regulated or audited products may require mandatory sign-offs. Kanban helps:

- Expose items awaiting sign-off and their wait age.
- Prep compliance packages early to cut bounce-backs.
- Set intake and priority policies where approval capacity is tight.
- Measure per-stage times and propose improvements without dropping mandatory controls.

Kanban **is never an excuse to bypass compliance**. Instead, it shows stakeholders process costs and bottlenecks so policies can evolve legitimately with evidence.

### 12.3. Phased or Predictive Processes

Organizations running "analysis → design → build → test" phases can still apply Kanban to expose queues, policies, and waits. Doing so **does not automatically make a predictive process Agile**; true Agile adaptability also requires changing feedback loops, value slicing, and decision-making.

In high-uncertainty software projects, consider **vertical slicing by user behavior** for early validation instead of merely speeding documents across phase gates without shipping working software.

## 13. Kanban Improvement Should Follow a Learning Loop

A pragmatic loop:

```mermaid
flowchart LR
    A["Describe current way of working"] --> B["See states, waits, and WIP"]
    B --> C["Measure and name a concrete problem"]
    C --> D["Propose one small change"]
    D --> E["Trial with explicit policies"]
    E --> F["Observe outcomes and quality"]
    F --> G{"Did the change help?"}
    G -->|Yes| H["Keep and learn more"]
    G -->|No or unclear| I["Adjust hypothesis"]
    H --> B
    I --> B
```

### 13.1. Useful Questions for Flow Reviews

- Which item is **oldest**, and what stops it from finishing?
- Are we **starting too much** or genuinely finishing well?
- Which items await events, specialists, access, or testing?
- Are WIP and pull policies actually followed? If not, why?
- Are quality, security, and user value being traded for "prettier metrics"?
- Which small experiment can yield early proof of improvement?

Teams choose daily, weekly, or demand-driven cadences. **Kanban mandates no Scrum events**; cadence fits work types, volatility, and organizational rhythm.

### 13.2. Handling Differently Sized Items

Card-count throughput skews if one card tweaks a button label while another builds cross-device progress sync. For better forecasts:

- Slice large efforts into **independent, verifiable slices of value**.
- Group relatively homogeneous items during data analysis.
- Keep Started/Done rules and counting steady within each dataset.
- Combine quantitative data with knowledge of risks, dependencies, and quality.

Never chop one user story into ten meaningless cards just to boost throughput. **Flow improvement must serve real outcomes.**

## 14. Common Misconceptions

### 14.1. "Having a To do / Doing / Done Board Means Doing Kanban"

A simple board initiates transparency yet fails to manage flow without **boundaries, policies, WIP controls, metrics, and improvement**.

**Fix:** publish a DoW, Start/Finish points, transition criteria, and active-work rules.

### 14.2. "Kanban Means No Planning or Priorities"

Kanban never removes value decisions. Items require **selection policies aligned** with goals, urgency, and capacity. Under Scrum, the Product Owner remains accountable for Product Backlog ordering.

**Fix:** clarify selection rules, priority sources, and emergency policies.

### 14.3. "Lower WIP Always Makes a Better Team"

Overly tight WIP in multi-person or external-dependency flows can starve capacity or create fresh stalls.

**Fix:** test, measure, observe, and tune policies around value delivery and risk; never chase WIP numbers for their own sake.

### 14.4. "Keeping Everyone Busy Automatically Yields High Throughput"

100% individual utilization rarely finishes work fast: queues, context switching, and weak coordination lengthen cycle time.

**Fix:** optimize **system-level value flow**, prioritizing completion and helping bottlenecks over starting more work.

### 14.5. "Kanban Eliminates All Meetings, Roles, and Policies"

Kanban requires neither brand-new role titles nor rigid ceremony calendars. That never permits abandoning decision accountability, product governance, or feedback points.

**Fix:** preserve useful and mandatory structures while pruning steps that cause pure delay.

### 14.6. "Lower Cycle Time Guarantees More Value"

Teams can split tiny cards or skip tests to make metrics gleam while users still hit bugs or lack needed capabilities.

**Fix:** pair flow metrics with user outcomes, releasability, defects, rework, and DoD/quality compliance.

### 14.7. "Kanban and Scrum Cannot Be Used Together"

Kanban can **add flow-management practices** to Scrum without altering Scrum's accountabilities, events, or commitments.

**Fix:** preserve the Scrum framework and use Kanban to expose bottlenecks and improve Increment creation.

### 14.8. "An 85% SLE Means Every Story Has an 85% On-Time Guarantee"

A data-backed SLE states **a conditional expectation for a class of similar items**, not an individual promise or SLA contract.

**Fix:** document boundaries, work types, data sources, and change conditions that can shift forecasts.

## 15. Practice Exercises

### Exercise A — Separating the Three Conceptual Layers

A team says:

> "We run two-week Scrum Sprints, use Jira to track tickets, and want WIP limits because QA keeps getting overloaded."

Classify:

1. What supports the **Agile mindset**?
2. Which parts are **Scrum**?
3. Which **Kanban practices** are planned?
4. Is Jira mandatory for Scrum or Kanban?
5. May the team drop the Sprint Goal to chase throughput after adding WIP limits?

**Hints:** useful software, collaboration, and fast feedback fit Agile; two-week Sprints are a Scrum Sprint-length choice; WIP limits and flow management are Kanban techniques; Jira is optional; the Sprint Goal remains a Scrum commitment.

### Exercise B — Defining a DoW from an Existing Process

An e-learning team has these steps:

```text
Request → Clarify → Ready for Dev → Coding
        → Waiting Testing → Testing → Waiting Deploy → Completed
```

Determine:

1. What is the unit of work, and where should **Start/Finish** sit if measuring active-execution-to-Done duration?
2. Why display **Waiting Testing** and **Waiting Deploy** instead of burying everything under "In Progress"?
3. What criteria should govern transitions from "Coding" to "Testing" and to "Completed"?
4. Pick a **WIP control policy** and explain whether it applies per column or workflow-wide.
5. If work stalls long at deployment environments, what improvement can you trial without dropping mandatory quality controls?

**Guidance:** expose waiting times, dependencies, and real status; align Start/Finish with the question measured. No single WIP number fits every team.

### Exercise C — Analyzing Data Instead of Jumping to Conclusions

A team holds hypothetical data:

- Average WIP: **8 items**.
- Average throughput: **2 items/week**.
- One active story has run **6 weeks** unfinished.
- A test-environment dependency is confirmed.

Answer:

1. Assuming Little's Law applies, what is average time in the system in weeks?
2. Why is that **not a reliable forecast** for the current story?
3. What **work item age** insight does the 6-week story provide?
4. Name two decisions that cut delay risk without sacrificing testing.
5. Before declaring an SLE of "85% in 5 weeks," what extra data or checks are needed?

**Guidance:** average time under the relation is **8 / 2 = 4 weeks**, given stability and consistent milestones. The open story is **6 weeks old**, needing blocker investigation; never deduce single-item dates from an average. SLEs require fitting historical cycle times and reliable distribution calculations.

### Exercise D — Designing an Evolutionary Improvement Plan

An e-learning team hits three issues:

- Many stories wait for testing while Developers keep starting new stories.
- Vague business requirements cause repeated testing bounce-backs.
- Security bugs around lesson-view permissions escape post-release.

Plan **three improvement experiments**, each detailing:

| Element | Question to Answer |
| --- | --- |
| **Problem** | What are the real symptoms and evidence source? |
| **Hypothesis** | Which change might help and why? |
| **Trial policy** | Who needs to know, what scope, how applied? |
| **Flow signals** | Which WIP, age, cycle time, or throughput signals apply? |
| **Quality signals** | Permission bugs, regressions, test pass status? |
| **Review criteria** | Given what data will we keep, tune, or stop? |

**Hints:** trial WIP limits at congested steps; align on acceptance examples before starting; automate or pair on permission checks early. Never cut tests to pretty up cycle time.

### Exercise E — Choosing Between Standalone Kanban and Scrum with Kanban

Consider two teams:

- **Team A:** builds releases around a Product Goal, Sprint Goal, and Increments; Scrum events run steadily yet stories stall in testing.
- **Team B:** handles continuous outages and maintenance tickets with priorities shifting per live production state; currently uses no Sprints.

Which team would you advise to **layer Kanban techniques onto Scrum**, and which to **manage a Kanban flow directly over its support process**? Explain via work types, current accountabilities, goals, intake patterns, and quality needs—without assuming one answer fits every organization.

### Post-Exercise Self-Assessment

| Question | Mastery Signal |
| --- | --- |
| Does Kanban force replacing all processes? | Explains starting from current reality and improving with evidence. |
| Can you specify DoW boundaries? | Names work unit, Start/Finish, states, WIP, and policies. |
| Do you understand WIP and pull? | Prioritizes finishing instead of endlessly pushing active work. |
| Do you know the four flow metrics? | Distinguishes WIP, throughput, age, and cycle time with consistent milestones. |
| Do you grasp SLE? | Distinguishes probabilistic expectation from an SLA commitment. |
| Do you understand links to Scrum/Agile? | Doesn't turn WIP limits into Scrum rules or replace Sprint Goals with throughput. |
| Do you verify value and quality? | Tracks user outcomes and risks alongside card metrics. |

## 16. Core Takeaways

- **Agile** defines adaptive values and principles; **Kanban** defines, manages, and improves workflow; **existing processes** are the practical starting point, not something to smash overnight.
- **Kanban is more than a card board.** Clarify value units, Start/Finish boundaries, states, WIP, policies, and evidence-backed service expectations.
- **Pull and WIP control** focus teams on finishing value instead of starting lots of work and waiting on one another. WIP limits are learning and regulating tools, not individual output quotas.
- **WIP, throughput, work item age, and cycle time** clarify flow health; measure within consistent boundaries and inspect distributions and outliers.
- **SLEs** communicate conditional time expectations, never fixed-date guarantees or automatic SLAs.
- **Kanban complements Scrum, XP, or existing support processes**, provided each approach's real accountabilities, quality gates, and commitments stay clear.
- **Evolutionary improvement** means observing, trialing purposeful changes, measuring both flow and quality/user outcomes, and keeping learning. Never overhaul everything merely to wear an Agile or Kanban label.

The most important question when adopting Kanban is not **"How many columns does our board have?"**—it is: **"Where is value waiting, which policy causes it, and what small experiment can help deliver better outcomes?"**

## References

- [The Kanban Guide](https://kanbanguides.org/the-kanban-guide/) — value-flow optimization strategy, Definition of Workflow, policies, WIP, SLE, and flow metrics.
- [Kanban University](https://kanban.university/) — Kanban Method resources, starting from existing processes, and evolutionary change.
- [Manifesto for Agile Software Development](https://agilemanifesto.org/) — four Agile values, especially working software, collaboration, and responding to change.
- [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — frequent delivery, technical excellence, and continuous improvement.
- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — accountabilities, events, artifacts, and commitments to preserve when a Scrum Team adds Kanban practices.
- John D. C. Little, "A Proof for the Queuing Formula: L = λW," *Operations Research* (1961) — theoretical foundation linking average workload, throughput, and time in the system.
