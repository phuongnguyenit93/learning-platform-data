# Spotting Performative Improvement and Repeatedly Neglected Actions

## Learning Objectives

After this lesson, you can:

- Distinguish **genuine continuous improvement** from **performative improvement**: renaming meetings, drawing extra charts, or logging many actions without actually making work better.
- Recognize signs of **retrospective theater**, the **action-item graveyard**, board-only improvements, and recurring problem loops.
- Analyze why actions stall: **no dedicated capacity, no driving owner, oversized scope, external dependencies, missing verification signals, or a psychologically unsafe environment**.
- Design a **small improvement experiment** following **Plan–Do–Check/Study–Act (PDCA/PDSA)** with a hypothesis, baseline, facilitator, timebox, and review criteria.
- Use an **improvement backlog / action log**, clear WIP/priority/transparency policies, and rules to decide **keep – adjust – stop**.
- Separate **outputs** (held workshop, tweaked board), **behavior changes**, and **outcomes** (less waiting, fewer escaped bugs, better user goal attainment).
- Connect improvement practices to **Scrum Retrospective, Scrum Team accountabilities, Kanban, XP, Lean, and Agile**, without treating optional board templates or KPIs as mandatory rules.
- Practice on an **online learning platform** team moving from late-Sprint testing pileups to a transparent experiment and impact plan.

## 1. Opening Scenario: "Didn't We Already Improve This?"

A Scrum Team building a Java learning platform holds **Sprint Retrospectives** regularly. Over the last three Sprints, the board repeatedly lists:

- "Integration testing always arrives too late."
- "Too much work is in progress at once."
- "Backend and testers need better communication."
- "Let's try to finish earlier every Sprint."

At the end of each session, the team snaps a board photo, adds an *Action items* column, and closes with "Next Sprint will be better." Yet the following Sprint:

1. Developers still pull new PBIs before finishing stuck ones.
2. API testing still begins only after most features are coded.
3. Prior actions **never appear in the real work plan**.
4. Nobody knows how far an action progressed, whether it worked, or why it stopped.
5. By the next Retrospective, the team debates **the same problem with the same proposed solution**.

The team may be hardworking and sincere. The issue is **the improvement loop broke between deciding and acting/learning from results**.

This is a form of **performative improvement**: holding activities labeled improvement while the underlying working system stays virtually unchanged.

> **Improvement is not confirmed by meeting counts, idea counts, or action cards. Improvement is verified when how we work truly changes and the team has evidence showing whether that change helped, failed, or needs adjustment.**

### 1.1. Three Distinct Result Types

| Type | Example | What Does It Prove? |
|---|---|---|
| **Activity** | Held a 60-minute Retrospective. | The meeting happened. |
| **Output** | Created 12 action items and updated a Jira board. | Artifacts or decisions were recorded. |
| **Behavior change** | Team capped WIP, helped finish blocked PBIs, and ran integration tests early. | Collaboration shifted in the tested direction. |
| **Outcome** | Fewer aging PBIs, fewer late integration defects, learners reliably receive usable Increments. | Signals indicate the system performs better toward goals. |

Activities and outputs **may be necessary**, yet never suffice to call an improvement successful.

### 1.2. Why Not Blame Individuals Immediately?

If "automate testing" never gets done, reasons might be:

- Nobody holds authority to prioritize that work.
- The team gets pulled constantly into production incidents.
- The action is huge without a clear first slice.
- Missing CI environments or test data.
- An unresolved organizational dependency.
- Members assumed someone else owned it.
- Everyone gets evaluated solely by **new feature count** each Sprint, squeezing out technical improvement.

Diagnosis must inspect **priorities, capacity, policies, and dependencies**, never jumping straight to "people lack willpower."

## 2. What Is Genuine Continuous Improvement?

In Agile, **continuous improvement** is observing work and outcomes, identifying a meaningful problem, trialing a change in how work happens, verifying effects, and keeping, adjusting, or dropping the solution based on evidence.

Improvements can target:

- **Product value:** understanding learners better; cutting work on unused features.
- **Workflow:** reducing WIP, waiting times, blockers, and context switching.
- **Technical quality:** catching bugs earlier, reliable tests, frequent integration, modifiable architecture.
- **Collaboration:** surfacing assumptions early, crisp ownership, fewer needless handoffs.
- **Release & operations:** sharper observability, faster recovery, lower change risk.
- **Sustainability:** maintaining a steady pace instead of chronic overtime patching systemic flaws.

**Continuous** does not require "changing a process every single day." It means the team **regularly picks up signals, learns, and adapts** at a fitting rhythm rather than improving only during crises.

### 2.1. Good Improvement Includes Failed Experiments

An experiment with a clear hypothesis and test can show **no improvement**. Catching that early, keeping data honest, and pivoting still constitutes **valuable learning**.

Example:

> Hypothesis: "Cutting Daily Scrum from 15 to 7 minutes will improve coordination."

After trialing, meeting time dropped yet blocked PBIs went unmentioned and waiting rose. The team can conclude **not to keep this change**, or try a different facilitation style. Improvement never requires every experiment to "look successful on paper."

### 2.2. Cosmetic-Looking Tweaks Are Not Always Useless

Renaming board columns or shortening a meeting **can be genuinely helpful** if it fixes a real observed problem, such as eliminating confusion over item status.

It becomes **performative** when:

- No clear problem is articulated.
- Policies/behaviors stay unchanged or outputs go unused.
- There is no way to see impact.
- It exists solely to prove "the team is Agile."
- Ceremony cost outweighs benefit while nobody is allowed to question it.

**Judge not by surface appearances, but by problems, behaviors, and outcomes.**

## 3. Twelve Signs a Team Is Improving "On Paper Only"

| Sign | Why Suspicious? | Question to Ask |
|---|---|---|
| **1. Same problem recurs across multiple retrospectives.** | Action and learning loops stay unclosed. | Were prior actions executed, stopped, or blocked? |
| **2. Action items are pure slogans.** | "Communicate better" specifies no concrete shift. | Next week, who does what differently? |
| **3. No driving owner.** | Accountability dissolves even when everyone nods. | Who coordinates execution and unblocking? |
| **4. Actions have no place in plans or capacity.** | Improvement always loses to urgent tasks. | What capacity is allocated, and what gets deprioritized? |
| **5. Launching too many actions at once.** | Actions become another layer of overloaded WIP. | Can we trial one high-impact change first? |
| **6. Closing cards when activity ends without checking outcomes.** | Output gets mistaken for outcome. | Post-change, how did waiting/bugs/value shift? |
| **7. Tweaking boards/tools without changing policies.** | Interface shifts while workflow stays identical. | Did pull rules, Done criteria, or blocker handling change? |
| **8. KPIs rise while user experience stagnates.** | Metrics can be gamed via definitions. | Are quality and outcome guardrails tracked? |
| **9. Never reviewing old actions.** | Team keeps generating ideas without learning from trials. | When do we inspect evidence and decide keep/adapt/drop? |
| **10. External blockers written as "try harder."** | Ignores dependencies, capacity, or org mechanisms. | Who holds authority to unblock, and via which channel? |
| **11. Nobody dares voice bad news.** | Data warps out of fear of blame. | Is there a safe way to flag risks and get serious responses? |
| **12. Changing process every Sprint without tracking.** | Impossible to tell what works; high context-switch cost. | Which trial is active, for how long, with what stop criteria? |

**One sign alone does not prove performative behavior.** A recurring blocker may stem from genuinely hard organizational hurdles rather than lack of team effort. Check **evidence of progress, authority boundaries, and feedback**.

### 3.1. Example of a Name-Only Change

Before: board columns `To Do → Doing → Testing → Done`.

After "improvement": renamed to `Ready → In Progress → Verification → Complete`.

If the team still opens 12 PBIs at once, enforces zero WIP limits, leaves "Complete" undefined, and lets items wait days for testing, **renaming columns solves nothing**.

Yet if renaming accompanies **a new Definition of Workflow, WIP rules, transition criteria, and real alignment**, it can be one small part of genuine improvement.

## 4. What Does "Repeatedly Neglected Actions" Look Like?

An improvement action can fall through the cracks in many ways:

1. **Never written down:** everyone agrees verbally, then it vanishes after the meeting.
2. **Logged yet unprioritized:** sits outside Product/Sprint Backlog or real workflow.
3. **Assigned without capacity:** owner must still deliver 100% of original scope.
4. **Started then frozen:** hits a dependency and sits untouched.
5. **Replaced by shiny new items:** old action neither finished nor explicitly stopped.
6. **Implemented yet unverified:** nobody knows if it helped.
7. **Failed unrecorded:** team repeats the exact same failed idea next Sprint.
8. **Treated as one person's hobby:** shared change dumped on one person without coordination.
9. **Reopened repeatedly:** patched symptoms while underlying causes persist.
10. **Falsely marked Done:** tool installed while old policies and habits stayed unchanged.

### 4.1. "Neglected" vs. "Reasoned Deferral"

If a team realizes an action **matters less than fixing severe data corruption**, consciously deferring or stopping it is **not an improvement failure** when recorded and communicated:

- Which action was deferred/stopped?
- Why? What new data or risk emerged?
- Who held decision authority?
- When to revisit, or what condition triggers it?
- Any residual impact stakeholders must know?

**What worries us is silence and ambiguity**, not insisting every idea run regardless of priority.

### 4.2. Even a Blocked Action Provides Useful Data

Example: "Set up automated API tests" stalls because CI lacks permission to spin up test databases.

If the team logs **dependency, decision authority, wait time, and fallback options**, that feeds organizational flow improvement. Writing "Developers lack initiative" hides the real cause.

## 5. Why Do Improvements Get Forgotten? A Systems Loop View

A typical cycle:

```mermaid
flowchart TD
    A["Recurring bugs / delays"] --> B["Retrospective: propose many actions"]
    B --> C["No prioritization or capacity allocation"]
    C --> D["Actions sit outside real workflow"]
    D --> E["Neither outcomes measured nor blockers cleared"]
    E --> F["Problems continue"]
    F --> B
    C -.-> G["Too much unfinished WIP"]
    G --> E
    H["Pick 1 trial + owner + capacity + check milestone"] -.->|Break loop| C
    H --> I["Track action and outcomes"]
    I --> J["Keep, adjust, or stop with evidence"]
```

The right fix is never adding more forms to "police procrastination." It is **fixing the mechanism turning ideas into executable, verifiable, learnable work**.

### 5.1. Five Root Categories to Inspect

| Cause Category | Sign | Investigative Step |
|---|---|---|
| **Priority / capacity** | Every Sprint packed full of features; improvements never picked. | Expose trade-offs and realistic improvement capacity. |
| **Decision authority** | Team needs external approval yet doesn't know whom to call. | Identify authorities, dependencies, and escalation paths. |
| **Phrasing** | "Improve communication," lacking concrete trial. | Rewrite as observable behavior and desired outcome. |
| **Missing data** | Unknown how severe the issue is or whether trials help. | Gather a minimal baseline before changing. |
| **Psychological safety & culture** | Members dodge hard issues or get criticized for flagging bugs. | Build safe feedback channels and blameless responses. |

### 5.2. Ask "Why" Without Jumping to Conclusions

**Five Whys** helps dig deeper, yet guarantees no single "root cause." Software systems involve multiple interacting conditions.

Example:

> Problem: integration testing routinely catches bugs late in the Sprint.

- Why late testing? Items move to testers only when code is "finished."
- Why handed off late? Team splits work into backend/frontend/test, lacking vertical slices.
- Why no vertical slices? Priority rules reward "starting new pieces" over "finishing."
- Why that rule? Dashboards and reports celebrate starting work while ignoring work item age.
- Why unchanged? Policy improvement lacks room in plans and requires delivery-lead alignment.

This remains **a chain of hypotheses**, not proven fact. Inspect workflow data, trial policies, and listen to stakeholders rather than turning a causal diagram into moral judgment on individuals.

## 6. PDCA / PDSA Loop: From Improvement Idea to Evidence

**PDCA** stands for **Plan–Do–Check–Act**; **PDSA** emphasizes **Plan–Do–Study–Act**. Both model verifiable experimental learning loops.

| Step | Question to Answer | Late Integration Testing Example |
|---|---|---|
| **Plan** | Problem, baseline, hypothesis, trial, guardrails, owner, check point? | "Capping WIP and checking APIs early will lower PBI age waiting for testing." |
| **Do** | Execute change in a small controlled scope; log what happened. | One Sprint stream trials WIP cap and pairing near Done. |
| **Check / Study** | Compare observations to hypothesis; inspect data and side effects. | Compare PBI age, cycle time, escaped bugs, support time, blockers. |
| **Act** | Keep, expand, adjust, or stop? Update policies and backlog? | Keep if helpful and sustainable; revise if queue merely shifted elsewhere. |

**Never treat PDCA as a Scrum Guide mandate.** It is a general improvement thinking frame; teams may use any fitting feedback practice.

### 6.1. A Concrete Improvement Hypothesis

Vague statement:

> "Next Sprint we will test better."

Testable statement:

> "If we cap in-development PBIs and support API testing before pulling new PBIs, then PBI age waiting for testing will fall while severe authorization bugs do not rise."

This includes:

- **Intervention:** WIP limit, collaboration shift.
- **Prediction:** reduced wait time.
- **Guardrail:** no rise in severe bugs.
- **Observability:** PBI counts and durations in waiting-for-test state.

No threshold number is forced yet; inspect baseline and measurement readiness before setting targets.

### 6.2. Separating Activities from Outcome Hypotheses

| Proposed Improvement | Observable Output | Outcome to Evaluate |
|---|---|---|
| Add a **Blocked** column on board. | Column and tagging rules exist. | Blocked PBIs clear sooner; helpers know how to assist. |
| Write more API tests. | New tests run in CI. | API bugs caught earlier, fewer regressions, reliable pipeline. |
| Lower WIP. | WIP policy applied and followed. | Fewer aging/waiting items; cycle time and quality improve appropriately. |
| Hold early refinement. | Sessions held and business examples logged. | Fewer acceptance misunderstandings; less business rework. |
| Switch ticket-tracking tool. | Data migrated to new tool. | Decisions, collaboration, or flow actually improved. |

An improvement can trigger **multiple effects**: lowering WIP cuts one wait yet reveals or grows another queue. Watch **side effects** before concluding.

## 7. Designing Executable, Learnable Action Items

A good action item need not be long; it just needs to be clear enough not to require re-guessing next Sprint.

### 7.1. Seven Practical Elements

1. **Problem and evidence:** what phenomenon needs changing? What is the baseline?
2. **Concrete behavior/change:** what will the team try doing differently?
3. **Scope boundary:** which work type, module, or timeframe?
4. **Driver (owner/coordinator):** who tracks progress and proactively calls for help?
5. **Capacity and dependencies:** what time/resources are allocated, and who collaborates?
6. **Signals / guardrails:** how do we know results help or harm?
7. **Review point and decision:** which date/event evaluates **keep, adapt, drop, or expand**?

Do not turn every item into a long form. Tiny tweaks need one line; permission or DB changes need risk assessment and rollback plans.

### 7.2. Turning "Slogans" into Experiments

| Common Retrospective Phrase | Why Insufficient? | Concrete Trial Action |
|---|---|---|
| "More communication." | Unclear who talks about what. | For API-dependent PBIs, run three-perspective example/edge alignment before starting; review after one Sprint. |
| "Test earlier." | No timing or scope. | For authz PBIs, require at least one fitting API check in CI **before** marking ready for integration. |
| "Cut blocked work." | Names no blocker cause. | Tag blocked items with helpers; inspect blocked PBIs at Daily Scrum and unblock before pulling new work. |
| "Fewer meetings." | Shorter time doesn't ensure alignment. | Trial replacing one redundant status call with clear board updates; watch ad-hoc question volume. |
| "We must focus." | Becomes a hollow reminder. | Trial sensible WIP limit, swarming aging PBIs; check cycle time and quality. |
| "Boost velocity." | Velocity can be gamed and misses outcomes. | Target cutting test waits / rework; track DoD completion, flow, and bugs. |

### 7.3. Not Every Action Item Must Finish in One Sprint

Large organizational fixes take multiple loops. Break them into:

- **A verifiable first step** in a fitting scope.
- **Intermediate milestones** for dependencies.
- **Named decision makers** when beyond team authority.
- **A review schedule** preventing endless limbo.

If an idea is not yet actionable, log **investigation needed** or **dependency to clear**—never disguise it as a ready task.

## 8. Improvement Backlog Is Not a "Sticky-Note Graveyard"

**Improvement backlog** commonly refers to a managed list of improvement opportunities, trials, and tracked actions. It is **not a Scrum Guide required artifact**; teams can use a separate board, Product/Sprint Backlog items, Kanban policies, or any lightweight tracker.

### 8.1. A Sufficiently Useful Table Template

| ID | Problem | Hypothesis / Trial | Driving Owner | Status | Review Point | Evidence / Decision Criteria |
|---|---|---|---|---|---|---|
| CI-01 | PBIs wait long for testing. | Trial WIP cap and early API testing support. | Coordinating Dev + tester. | Trialing. | After next Sprint. | Work item age, cycle time, escaped bugs. |
| CI-02 | Authz bugs recur. | Add regression tests for critical permission rules. | Engineering practice lead. | Planned. | When integration suite runs. | Test fails reliably on repro; product bug rate. |
| CI-03 | CI environment approval drags. | Clarify rights and test-env request rules. | Ops liaison assignee. | Blocked. | Ops sync session. | Confirmed permission path/decision. |
| CI-04 | Proposal to swap tool despite unclear cause. | Investigate wait sources; do not switch tools yet. | Scrum Master assisting. | Analyzing. | Once baseline exists. | Evidence whether tool drives bottleneck. |

The owner column exists to **coordinate and drive**, never turning team accountability into one person doing everything.

### 8.2. Policies for an Improvement Backlog

Teams can agree:

- Each action needs **a clear problem and one next step**.
- Active trials follow **a sensible WIP limit**, avoiding starting too many.
- At cycle start, inspect **open and blocked actions**.
- Out-of-scope actions record **supporters and escalation paths**.
- When trials finish, log **evidence and decisions**, never just "Done."
- Dropped ideas record **stop reasons** so future Sprints don't blindly retry them.
- Periodically retire old items **via explicit decisions**, never deleting history just for neatness.

These policies are **adjustable suggestions**, not rigid corporate mandates unless needed.

### 8.3. A Very Short Tracking Rhythm Can Suffice

No lengthy "improvement committee" meeting is needed. Teams can use:

- End of Retrospective: pick few key actions, check feasibility.
- Mid-Sprint: check status as needed alongside Increment work.
- Before next Retrospective: bring **evidence of execution and results**.
- Next Retrospective: decide **keep – adapt – stop**, instead of only listing fresh ideas.

**Add a new meeting only when it truly improves decision flow**, never to satisfy ceremony.

## 9. Owner, Shared Accountability, and Execution Capacity

Named owners help actions finish more reliably than vague group wishes, yet **the owner is never solely accountable for improvement**.

### 9.1. Owner Role

The owner/driver can:

1. Know the trial's current state and next step.
2. Pull in the right collaborators without doing everything solo.
3. Prompt the team on blocked dependencies.
4. Gather evidence and propose decisions.
5. Flag capacity or authority gaps early.

An owner **does not automatically gain authority to assign tasks to other Developers** or reorder the Product Backlog outside granted scope.

### 9.2. Who Owns What in Scrum?

| Scrum Accountability | Improvement Contribution | Common Misattribution |
|---|---|---|
| **Product Owner** | Clarifies value, Product Backlog order, and priority trade-offs when improvement needs product capacity. | Does not dictate every engineering choice or lower DoD. |
| **Developers** | Self-manage creating Increments; propose, execute, and verify practice, engineering, and quality improvements. | Not passive task-takers waiting for the Scrum Master to fix everything. |
| **Scrum Master** | Helps Scrum Team raise effectiveness, understand Scrum, remove impediments, and foster experimentation. | Not a Project Manager assigning tasks, nor sole owner of Retrospective actions. |

**Sprint Retrospective** plans ways to raise quality and effectiveness. Impactful improvements are addressed **as soon as possible** and may enter the next Sprint Backlog when appropriate; **the Scrum Guide never requires exactly three actions or a separate board every Sprint**.

### 9.3. Execution Capacity Is a Real Trade-Off

If 100% of capacity is booked for new features and you tack on "automate regression suite" without adjusting plans, improvements silently drop.

Clarify:

- How much capacity/which skills are needed for the first trial step?
- Which work can **shift order or trim scope** while protecting goals?
- Can the improvement live inside **how PBIs are built** rather than as a separate task?
- Does it impact **Definition of Done**, quality, or other dependencies?
- If external decisions are needed, who talks to whom and when?

There is no Scrum rule saying "always reserve 20% for improvement." Teams choose investment based on system health and goals, ensuring quality is never quietly sacrificed.

## 10. Prioritizing Actions and Managing Improvement WIP

If Retrospective yields 15 ideas and the team starts all 15, the improvement list itself becomes **overloaded WIP**.

### 10.1. Choosing by Impact and Learning Value

Discussion guide:

| Question | Purpose |
|---|---|
| How does this impact **value, quality, flow, or people**? | Separate minor annoyances from critical failures. |
| Frequent occurrence or rare with severe consequences? | Severe authz/data bugs never wait for repetition. |
| Solid evidence on causes? | Avoid knee-jerk habit solutions. |
| What is the smallest trial step? | Cut risk and feedback wait. |
| Who holds authority and capacity to act? | Avoid impossible commitments. |
| If the trial fails, is the system protected? | Guardrails and recovery readiness. |
| Can changes be measured or observed? | Avoid endless guesswork. |

### 10.2. Example: Picking One Action Over Five

A team proposes:

1. Replace Jira with a new tool.
2. Add another status-sync meeting.
3. Cap WIP and help integration testing before pulling new work.
4. Inflate story points so plans look faster.
5. Build a dashboard tracking blocked PBI age.

If data shows **PBIs stall for days in testing**, option (3) directly probes a causal hypothesis and (5) aids visibility. Option (1) looks unrelated, (2) adds ceremony cost, and (4) distorts data.

Trial **(3) with a lightweight view of (5)**, then evaluate. Avoid changing multiple things at once if you cannot tell which fixed the issue.

### 10.3. Do Not Turn WIP Limits into a Numbers Game

Suppose a team sets WIP ≤ 3 yet:

- Parks extra PBIs in "Ready for Testing" uncounted toward WIP.
- Creates off-board "subtasks" to stay under the cap.
- Moves blocked PBIs back to Backlog to keep numbers pretty.
- Works on unlogged PBIs.

That is **WIP limits on paper only**. In Kanban, teams need clear **Definition of Workflow (DoW), Start/Finish boundaries, and realistic WIP policies**. WIP management works only when **pulling and finishing behaviors genuinely change**.

## 11. Measuring Improvement Results: Metrics Do Not Replace Understanding

An improvement trial can use three measurement classes:

1. **Adoption / behavior:** did the team actually follow the new practice?
2. **Outcome:** did the targeted problem shrink?
3. **Balancing / guardrails:** did the new practice cause side effects?

### 11.1. Signal Selection Table

| Improvement Goal | Behavior Signal | Outcome Signal | Guardrails |
|---|---|---|---|
| Cut testing waits | PBIs get early API tests; WIP managed. | Waiting-for-test PBI age, cycle time, rework. | Severe bugs, test quality. |
| Cut regressions | Regression suite runs regularly in CI. | Recurring functional bugs and post-release bugs. | CI flakiness and excessive runtime. |
| Strengthen refinement | Key business cases clarified pre-start. | Items bounced back over acceptance misunderstandings. | Meeting overhead and shared understanding. |
| Reduce interruptions | Urgent triage and pull rules used. | Normal-work completion time, interrupted items. | Severe incident response time. |
| Improve releases | Observability/rollback ready early. | Rollout errors, mitigation and recovery times. | Data risks and access controls. |
| Raise discussion safety | Members raise risks without punitive pushback. | Early issue surfacing, decision quality. | Never rank members by comment counts. |

### 11.2. Core Workflow Metrics

**WIP** counts started items not yet Done.

**Work item age** measures how long unfinished items have been in the workflow.

**Cycle time** measures how long finished items took from Start to Finish.

Adding **throughput** tracks how many work units reached Done in an interval.

These inspect flow—**they never prove the product is useful**. Quality and user feedback must still be checked.

### 11.3. Before–After Interpretation Pitfalls

Suppose:

- Pre-trial median cycle time was 10 calendar days.
- Post-trial median cycle time fell to 7 days.
- Yet the post period had smaller PBIs, an extra tester, and fewer incidents.

You can say **"signs suggest flow improved,"** yet lack basis to declare **"WIP limits alone cut cycle time 30%."**

Interpret responsibly:

- Keep Start/Finish rules identical.
- Check item counts, work types, distributions, and exceptions.
- Verify scope and Done rules stayed steady.
- Watch quality and team-capacity side effects.
- Explicitly note **unknowns** and next tests.

### 11.4. Avoid Optimizing KPIs at the Expense of Goals

If teams are rewarded by **Done tickets**, they slice PBIs tiny or defer testing to next Sprint to pad Done counts.

Numbers rise while **value, quality, and predictability may fall**.

Safer measurement habits:

- Choose the **improvement goal** before the metric.
- Never tie KPIs to punishing honesty when surfacing issues.
- Monitor **protective signals**: DoD, severe defects, user data, quality.
- Use charts to **ask questions and decide**, not to prove upfront a change must succeed.

## 12. End-to-End Case: Testing Always Bunches at Sprint End

### 12.1. Context

A Java learning-platform team builds features for:

- Free-course enrollment.
- Role-gated lesson opening.
- Progress saving.
- Resuming unfinished lessons.

Sprints are two weeks. The goal is delivering **Increments meeting DoD** with useful journeys and protected permissions/data.

For three Sprints, Retrospectives wrote "test earlier," yet nothing changed in how work was organized.

### 12.2. Hypothetical Baseline Data

| Signal | Sprint S1 | Sprint S2 | Sprint S3 |
|---|---:|---:|---:|
| PBIs selected at Sprint start | 9 | 10 | 9 |
| PBIs meeting DoD at Sprint end | 4 | 5 | 4 |
| Peak observed WIP | 7 | 8 | 7 |
| PBIs waiting >3 days for testing at a point in Sprint | 5 | 6 | 5 |
| Severe post-release authz/progress bugs in period | 2 | 1 | 2 |

These are **simulated numbers**, not benchmarks for Scrum Teams. "Selected PBIs" and "Done PBIs" vary with item sizing; never use that ratio to compare team performance. "Waiting >3 days" needs crisp clock boundaries and sampling rules in real execution.

The team spots three linked issues:

1. **Many PBIs start together** while few reach DoD.
2. Items **queue for testing** after dev finishes.
3. Permission and data bugs occasionally escape past release.

### 12.3. Performative Improvements Tried Previously

**S1:** renamed `Testing` column to `Quality Gate`.

**S2:** added a 20-minute weekly status meeting.

**S3:** wrote 8 action items including "test earlier," "be proactive," "communicate better," with zero capacity or check rules.

None of these **fixed** the testing queue. Adding a status meeting without altering pull rules may actually lengthen waits.

### 12.4. Improvement Hypothesis

The team agrees on one trial:

> **"If we cap in-development PBIs, involve testing expertise early in example alignment, and prioritize finishing integration tests on PBIs near Done, then testing-queue PBI age will fall while access-control and progress quality do not decline."**

They pick **a small enough scope** to evaluate—e.g., the next two Sprints on enrollment and progress PBIs.

**Trial policy** (agreed and tuned by Developers around real capacity):

- Do not pull new PBIs merely to keep everyone busy with many tasks.
- Trial an **in-progress WIP limit of 3 items** within scope.
- When a PBI stalls in testing, inspect **swarming/pairing** first to finish it.
- For authorization PBIs, clarify **Given–When–Then** examples and prepare fitting API tests before heavy coding.
- Never mark PBIs Done without meeting DoD.
- If a severe incident strikes, follow **incident policy immediately** without waiting for Retro; record breaches and why.

**WIP = 3 is purely illustrative**, not a universal Kanban or Scrum rule.

### 12.5. Sample Action with Owner, Capacity, and Check Point

| Field | Illustrative Value |
|---|---|
| **Problem** | Coded PBIs wait days for integration testing. |
| **Baseline** | S1–S3: peak WIP 7–8; 4–5 PBIs Done; multiple PBIs waiting >3 days. |
| **Hypothesis** | Lower WIP and early testing shrink queues and prevent late bugs. |
| **Trial** | WIP trial 3, swarm near Done, early business examples and API tests. |
| **Coordinating owner** | Volunteer Developer + testing specialist; all Developers stay accountable for Done. |
| **Capacity** | Adjust Sprint pull/selection; do not stack full old feature load on top. |
| **Review point** | Check-in after S4; keep/adjust/stop decision after S5. |
| **Metrics** | WIP, testing wait age, cycle time, PBIs meeting DoD, severe bugs. |
| **Guardrails** | Keep DoD intact; never skip authz tests or leak data bugs for throughput. |
| **Decision** | Evidence-based: continue if helpful and sustainable; change if bottlenecks merely shifted. |

Such an action **can actually be executed and evaluated**, unlike promising "everyone be proactive."

### 12.6. Post-Trial Data (Hypothetical)

| Signal | S3 Pre-Trial | S4 Trial | S5 Trial |
|---|---:|---:|---:|
| PBIs pulled at Sprint start | 9 | 8 | 7 |
| PBIs meeting DoD at Sprint end | 4 | 6 | 6 |
| Peak WIP | 7 | 4 | 3 |
| PBIs waiting >3 days for testing | 5 | 2 | 1 |
| Severe post-release authz/progress bugs | 2 | 1 | 0 |

**Cautious reading:**

- WIP and test waits **appear to decline** in illustrative data.
- Done PBIs rose, yet **productivity cannot be declared proportionally higher** since PBI sizes may differ.
- Severe bugs dropped during the window, yet **sample size is tiny**, insufficient to prove risk vanished.
- S4 hit peak WIP 4, **above the trial cap of 3**: ask whether that was a policy breach, justified exception, or unclear counting—never hide facts to polish charts.
- Inspect **unfinished PBIs' flow**, Sprint Goal impact, and **learner outcomes**.

### 12.7. Decision After S5 Must Not Rest on Pretty Tables Alone

Minutes reflecting true learning spirit:

> "Capping WIP and collaborating early on tests show signs of reducing PBIs waiting for test. Two trial Sprints are not enough to prove causation or claim bugs are eliminated. We will keep the trial policy for verified PBI classes, keep watching cycle-time spread and regressions, inspect why S4 exceeded WIP 3, and adapt if data shifts."

Writing **"100% Success – Quality Improved"** risks sliding right back into **performative improvement**, only dressed in prettier numbers.

## 13. From Retrospective to Action Without Adding Ceremony

An effective Retrospective does not need extra bureaucracy. It helps the Scrum Team **inspect quality/effectiveness and plan improvements**.

### 13.1. Open Sessions with Prior Action Progress

Before gathering fresh ideas:

- Which actions ran? **What evidence exists?**
- Which did not? **Causes, barriers, priorities, capacity?**
- Must any trial **stop or adjust**?
- Which issues keep recurring? Are they **the same cause** or merely similar symptoms?
- Were users and product quality affected?

Skip this step and idea lists grow infinitely while learning stalls.

### 13.2. Gather Observations Without Assuming Bad Motives

Instead of:

> "Testing is always slow."

Describe:

> "In the last three authorization PBIs, API tests ran for the first time days after coding finished; two cases uncovered wrong rules requiring rework."

The second version **can be verified and solved collaboratively**. It neither assumes testers are slow nor ignores Developers', Product Owner's, or environment roles.

### 13.3. Pick Few High-Impact Problems

Question guide:

1. What makes achieving **the Sprint Goal or quality** hardest?
2. What helped the team ship strong Increments?
3. Is there one key issue the team **can influence** next cycle?
4. If outside team authority, who can support and how do we connect?
5. Which small experiment gives the fastest evidence?

The Scrum Guide never mandates dot-voting or any single facilitation tool.

### 13.4. Close with Verifiable Criteria

Only end Retrospective with "we have an improvement plan" when the team can state:

- **What will change** in how we work?
- **Who collaborates and follows up**?
- **Where this work lives and how it is prioritized**?
- **When we review it**?
- **What evidence shows whether it helped or harmed**?

If data is too thin to pick an intervention, a sensible action is **bounded investigative observation**, never forcing a giant solution prematurely.

## 14. Improvement Happens Outside Sprint Retrospective Too

Agile emphasizes continual learning. Teams should never wait until Sprint end to address severe defects or obvious bottlenecks.

### 14.1. Where Improvements Occur

| Activity | Improvement Opportunity | What to Avoid |
|---|---|---|
| **Daily Scrum** | Developers adapt plans upon spotting Sprint Goal risks, blockers, and WIP. | Turning into personal status reports for bosses. |
| **Product Backlog refinement** | Surface assumptions, spot misunderstandings, refine PBI slicing. | Demanding every PBI be flawless before Sprint entry. |
| **Sprint Review** | Learn from Increment, context shifts, stakeholder feedback. | Showing progress slides while dodging working software. |
| **Sprint Retrospective** | Inspect Scrum Team quality and effectiveness; plan improvements. | Logging many actions without execution or verification. |
| **Kanban flow review** | Inspect WIP, age, cycle time, pull rules, bottlenecks. | Renaming columns without changing real workflow. |
| **Pairing / code review / CI** | Catch design, test, or integration issues immediately. | Storing risk until a distant "tech-debt Sprint." |
| **After production incidents** | Learn from failures, observability, and recovery. | Blaming individuals; skipping recurrence prevention. |
| **User feedback** | Check value hypotheses; adjust Product Backlog. | Boosting Done feature counts while ignoring outcomes. |

Do not build **separate improvement bureaucracies for every row**. Feed signals from these touchpoints into **real decisions and work**, not reminders.

### 14.2. Example Immediate Technical Improvement

If CI reveals authorization tests flaking endlessly and losing trust, Developers can pause pulling extra work as needed, diagnose causes, and restore pipeline health under quality policy. They **do not need Retrospective permission** to protect the Increment.

Retrospective can then examine **why flaky tests went unaddressed earlier** and adjust long-term policies.

## 15. When Impediments Sit Outside Team Control

Not every problem yields to a Scrum Team action item.

Examples:

- Org requires four approval levels for test environments.
- Dependency on an overloaded operations team.
- Budgeting blocks test-automation investment.
- Valid security rules lack usable tooling/patterns.
- Multiple teams share a database with unclear boundary owners.

### 15.1. Classifying by Scope of Control

| Problem Class | What Can Be Done? | When External Alignment Needed? |
|---|---|---|
| **Within team authority** | Adjust pull habits, pairing, test rigor, interactions. | If touching product commitments or org policy. |
| **Direct dependency** | Clarify contacts, interfaces, sync schedules, wait evidence. | When outsiders own needed resources or permissions. |
| **Organizational policy** | Propose options with cost–risk evidence. | Need authority to alter rules. |
| **Legal / safety risk** | Surface blocker; design better compliant paths. | Never unilaterally drop mandatory controls. |

### 15.2. Escalation Is Not a Failure of Self-Management

Self-management never grants Scrum Teams **power to ignore regulations** or solo-fix external constraints. Engaging the right authorities with impact evidence and reasoned options is part of **effective collaboration**.

A strong support request states:

- What is blocked?
- How many items or users are affected?
- What has the team already tried?
- Which exact decision or permission is needed?
- By when is feedback needed?
- Are there safer lower-risk workarounds?

If the recipient has not replied, status must stay **blocked/waiting with an active follower**, never "Done because we sent an email."

## 16. Psychological Safety and Honest Feedback

Continuous improvement stalls if members expect raising problems brings **personal judgment, punishment, or dismissal**.

### 16.1. Signs of an Unsafe Environment

- People only say "try harder," avoiding technical flaws or bad priorities.
- A few voices dominate while others stay silent.
- Whoever reports a bug gets singled out publicly.
- Data gets cherry-picked to avoid missing KPIs.
- Problems repeat yet nobody dares propose policy shifts.
- An inconclusive trial gets labeled a personal failure.

### 16.2. Enabling Honest Dialogue

- Start from **observations and examples**, not assumed motives.
- Separate **behavior, system, and person**; keep accountability without baseless blame.
- Give quieter members suitable ways to contribute.
- Never demand public sharing of sensitive issues beyond the room's safety level.
- Record clear decisions, supporting authorities, and verification tasks.
- For severe defects, maintain **trusted escalation channels** beyond a single meeting.

No retrospective game creates psychological safety by itself. Safety grows from **how the organization reacts to candid feedback**, especially when unwelcome.

### 16.3. Never Use "Blameless" to Dodge Accountability

**Blameless postmortems / retrospectives** bring facts to light. That never means:

- Nobody decides.
- Nobody checks who holds execution authority.
- Harmful behaviors or rules go uncorrected.
- Safety violations or defined obligations go unanswered.

Improvement accountability means **exposing truth and fixing the system**, never dodging hard issues.

## 17. Evaluating and Closing an Improvement Experiment

An experiment should not run forever just because the team invested effort in it.

### 17.1. Four Possible Decisions

| Decision | When Appropriate? | What to Record? |
|---|---|---|
| **Adopt / Keep** | Credible evidence change helps, sustains, and avoids severe side effects. | New policy, maintainer, periodic check method. |
| **Adapt** | Partially effective yet limits or new issues emerged. | What changes, refined hypothesis, next check milestone. |
| **Stop** | Negligible gain, harmful, or no longer fits. | Evidence/rationale; rollback steps to prior policy if needed. |
| **Investigate** | Insufficient data or competing explanations. | Missing data, next probe scope, stop criteria. |

**Stopping a valueless experiment is a sound improvement decision.** Keeping it to save face is performative improvement.

### 17.2. Action-Item "Done" Has at Least Two Layers

For improvements, separate:

- **Implementation complete:** intended change was put in place.
- **Evaluation complete:** data inspected and keep/adapt/stop decided.

For instance, `CI-01` "Trial WIP limit on authz PBIs" may have **deployed the policy**, yet evaluation data arrives only at the check milestone. If using one Done label, clarify **which Done applies** so learning is never lost.

This is an **optional improvement-tracking convention**, not Scrum's official Increment Definition of Done. Never blur **internal improvement trials** with **product Increments meeting DoD**.

## 18. Common Misconceptions

### 18.1. "More Action Items After Retrospective Is Better"

False. Too many unresourced actions become WIP and rot. **One key experiment executed and learned thoroughly** beats ten slogans.

### 18.2. "Just Assign the Action to One Person and It's Solved"

Insufficient. Owners need driving authority, capacity, collaborators, check dates, and outcome metrics. Never dump systemic problems onto one person merely by typing a name.

### 18.3. "Every Recurring Problem Means the Team Lacks Ownership"

Not necessarily. Priority rules or external dependencies may remain unchanged. Use **data and constraint analysis**, not motive guessing.

### 18.4. "Improvement Failed If the Trial Missed Its Target"

False when designed to learn, protect quality, and capture evidence. **Learning nothing and making no next decision** is the real failure.

### 18.5. "Good Retrospectives Must Keep Everyone Happy"

Camaraderie matters, yet an upbeat session dodging real pain becomes theater. Teams must **surface and resolve tough problems respectfully**.

### 18.6. "Switching Tools Fixes the Process"

Unlikely. If WIP, collaboration, and DoD stay intact, changing boards simply moves old pain into a shiny interface.

### 18.7. "The Scrum Guide Requires Three Actions and an Improvement Backlog"

False. The Scrum Guide defines Sprint Retrospective and its purpose, never action counts or specific tools. High-impact improvements happen promptly and **may** enter the next Sprint Backlog.

### 18.8. "Higher Velocity Proves Improvement"

Insufficient. Velocity depends on internal point scales and shifts with estimation habits. Watch **flow, quality, and value**, never using points to rank people.

### 18.9. "Skipping Tests to Cut Cycle Time Is Lean"

False if it increases defects or risk. **Cutting waste** never means deleting mandatory quality safeguards.

### 18.10. "Every Improvement Must Finish Next Sprint"

Not always. Big issues need phased steps, dependencies, and decision authorities. Still keep **next steps and review points** crystal clear.

### 18.11. "No Measurement Needed If Everyone Feels Better"

Feelings matter yet carry bias. Start with clear qualitative evidence when appropriate, while major shifts deserve **fitting verification evidence**.

### 18.12. "One Better Sprint Proves Causation"

Insufficient. Watch variance, sample size, scope, staffing, work mix, and side effects; avoid firm causal claims from one before–after pair.

### 18.13. "Dropping Old Actions While Listing New Ideas Still Shows Progress"

Adding ideas leaves systems unchanged. Know whether old actions were **done, blocked, deferred, stopped, or learned**.

### 18.14. "Having an Improvement Board Means Continuous Improvement"

Boards are just tools. Without **prioritization, capacity, active owners, and evaluation loops**, they become storage bins for neglected tasks.

## 19. Practice Exercises

### Exercise A — Spotting Performative Improvement

A team reports:

> "This Sprint we held two workshops, created 17 action items, migrated boards to a new tool, cut Daily Scrum to 10 minutes, and boosted velocity 15%."

Answer:

1. Which items describe **activities/outputs** rather than outcomes?
2. What must we learn about **Increment quality, flow, and user feedback**?
3. What besides genuine improvement could explain velocity rising?
4. Ask three questions to verify **one concrete problem actually improved**.
5. Rewrite the report to make **knowns and unknowns transparent**.

**Guidance:** do not declare zero improvement solely from missing data; ask for behavior-change and outcome evidence.

### Exercise B — Fixing Vague Action Items

Convert four phrases into **experiments with concrete steps, owners/collaborators, check dates, and signals**:

1. "Improve communication."
2. "Fewer bugs."
3. "Speed up testing."
4. "Focus better on Sprint Goal."

Use the template:

| Problem | Small Change to Trial | Coordinator | Review Point | Outcome Signal | Guardrails |
|---|---|---|---|---|---|
| ... | ... | ... | ... | ... | ... |

**Hint:** pick concrete scenarios like authz bugs, PBIs waiting for tests, or missing acceptance examples. Avoid replacing one slogan with another.

### Exercise C — Analyzing Neglected Actions

After three Sprints, "automate API tests" remains untouched. Developers cite production firefights; the Product Owner says "all technical chores happen after hours"; CI lacks permission to create test DBs.

Tasks:

1. Identify barriers in **capacity, priority, permissions, and engineering**.
2. Propose **one verifiable first step**.
3. Who must decide priority and environment adjustments?
4. How to track blockers, owner, and escalation timing?
5. When should you actively **defer or stop** instead of letting actions hang forever?

**Guidance:** never label a Developer "lacking initiative"; still name a driver and decisions required.

### Exercise D — Building PDCA for a Testing Bottleneck

Context: learning-platform PBIs wait 4–6 days for integration testing; authz bugs surface late.

Write:

- **Plan:** hypothesis, baseline, WIP/early-testing trial, guardrails.
- **Do:** trial scope, coordinator, exception logging.
- **Check/Study:** PBI age, cycle time, defects, sentiment.
- **Act:** criteria to keep, adjust, stop, or investigate further.

**Requirement:** avoid inventing numeric caps without baseline data; if using an illustrative WIP cap, mark it explicitly as experimental.

### Exercise E — Reading Data Without Jumping to Conclusions

Using the table in Section 12 (S1–S5):

1. Which signals suggest **collaboration may** have improved?
2. Why avoid directly comparing **Done PBI counts** if size and work type vary?
3. Why does S4 hitting peak WIP 4 during a limit-3 trial warrant review?
4. Is data sufficient to declare product bugs eliminated?
5. How should **Product Goal and learner experience impact** be checked?
6. If data is still thin, what trial status should the team record?

**Guidance:** strong conclusions note signals, data limits, and learning decisions without inventing causes.

### Exercise F — Handling Out-of-Scope Issues

A team wants faster test-environment provisioning. Requests sat unanswered with operations for days.

Propose:

1. How to frame **impact on Sprint Goal, DoD, and waiting**.
2. Whom to contact or escalate to?
3. One temporary workaround **preserving security controls**.
4. Review point and follower.
5. Honest **blocked** status reporting.
6. One metric tracking whether **environment-provisioning wait time** later drops.

### Exercise G — Designing Non-Stale Retrospectives

A team holds Retrospectives regularly, yet attendance energy keeps dropping. Outline a session that:

1. Opens with **prior action evidence**.
2. Gathers **concrete work observations** without blame.
3. Clarifies one high-impact problem.
4. Analyzes plausible causes, flagging **unverified** items.
5. Picks **one small trial**, assigning owner and capacity.
6. Sets review point with outcome/guardrail.
7. Defines how to react if blocked or no longer worthwhile.

**Success criterion:** the team states clearly **what they will do differently and how they will learn**, not just generating more sticky notes.

### Exercise H — Writing a Stakeholder Update

A team trialed WIP policy for two Sprints. Data shows test-wait age fell, Done PBIs shifted, and one severe post-release bug happened. Write **5–8 sentences** to stakeholders:

- State original problem and what was trialed.
- Distinguish new behavior from observed outcomes.
- Stress **no absolute causation proven yet**.
- Do not hide the severe bug or claim "complete success."
- State next decision and quality-protection accountability.

**Opening example:** "The team trialed WIP caps and early API checks because PBIs waited long for integration. Early data suggests test-wait item age dropped, though we must check work mix and quality impact before concluding..."

### Exercise I — Classifying Improvement Backlog Items

Classify each as **Trialing, Blocked, Implemented awaiting evaluation, Reasoned deferral, Grounded stop, or Unclear**:

- "Communicate better."
- "Enabled API checks in CI; haven't inspected regression trend yet."
- "Awaiting test-DB creation rights; request sent with response ETA."
- "Stopped trialing new daily report because it wasted time without catching blockers."
- "Paused tool migration to address severe access-control bug."
- "Trialing WIP limit on progress PBIs through Sprint end."

**Hint:** what matters is not neat tags, but **next step, follower, and evidence** behind each state.

### Self-Assessment Table

| Question | Sign of Sound Understanding |
|---|---|
| What is performative improvement? | Distinguishes rituals/outputs from behavior shifts and outcomes. |
| Neglected action vs. reasoned deferral? | Presence/absence of explicit decision, rationale, owner, and review point. |
| Why can an owned action still fail? | Missing capacity, authority, dependencies, or verification. |
| How does PDCA/PDSA help? | Turns issues into hypotheses, experiments, learning, and decisions. |
| Is an improvement backlog required in Scrum? | No; optional tool—other tracking methods work fine. |
| How should WIP/age/cycle time be used? | Inspect flow and queues, never grade individuals. |
| When stop an experiment? | When unhelpful, harmful, or misfit; record lessons. |
| What about blockers beyond team reach? | Log impact, escalate proactively, track check dates. |
| Can before–after prove results? | Must inspect data, variance, confounders, and guardrails. |
| How does improvement relate to value? | Ultimately serves usable Increments and user outcomes. |

## 20. Core Takeaways

1. **Holding regular Retrospectives does not prove improvement.** Value comes from changing practices, verifying outcomes, and adapting as you learn.
2. **Performative improvement** shows up as recurring issues, vague action slogans, tool edits without policy change, metric gaming, and unreviewed trials.
3. **Neglected actions** usually stem from missing priority/capacity, driving ownership, authority, small scope, baselines, or safe dialogue—inspect the system before blaming people.
4. **A useful experiment** needs a clear problem, hypothesis, bounded step, coordinator, capacity, outcome signals, guardrails, and a decision milestone.
5. **PDCA/PDSA** keeps the loop **hypothesize → trial → check evidence → keep/adapt/stop** alive; it is not a mandatory Scrum form.
6. **Improvement backlogs are optional tools**; if used, manage WIP and true states—especially blocked, deferred, and unverified items.
7. **Scrum Retrospectives** plan quality and effectiveness gains; impactful improvements run promptly and may enter the Sprint Backlog, yet the Scrum Guide dictates no fixed action counts.
8. **Kanban** aids workflow control and flow measurement; **XP** brings testing, refactoring, CI, and engineering improvements; **Lean** drives value, waste cutting, and grounded progress.
9. **Measure behavior, outcomes, and side effects together.** WIP, work item age, cycle time, and post-release bugs are signals, never substitutes for user feedback and quality.
10. **Do not try to execute every idea.** Reasoned deferrals or stops are also improvement; real trouble is actions vanishing silently.
11. **Improvement is not confined to end-of-Sprint meetings**; it happens whenever Developers, Product Owner, Scrum Master, and stakeholders use evidence to refine how value is built.
12. **The ultimate goal is shipping useful, safe software and learning faster**, not workshop counts, action counts, or pretty KPI charts.

Before ending a Retrospective, ask:

> **"In the next work cycle, what will genuinely be different, who helps make it happen, where does capacity come from, and what evidence tells us the change deserves to stay?"**

## References

- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — Sprint Retrospective purpose, improving quality/effectiveness, Scrum Team accountabilities, and Sprint Backlog.
- [Manifesto for Agile Software Development](https://agilemanifesto.org/) and [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — Agile values and the principle of regular reflection and adjustment.
- [The Kanban Guide](https://kanbanguides.org/the-kanban-guide/) — Definition of Workflow, WIP, flow metrics, and data-driven improvement.
- [Kanban University](https://kanban.university/) — Kanban Method, evolutionary improvement from existing workflows.
- W. Edwards Deming, *The New Economics for Industry, Government, Education* (1993), MIT Press — system learning and improvement; PDSA cycle reference.
- Mike Rother, *Toyota Kata: Managing People for Improvement, Adaptiveness and Superior Results* (2009), McGraw-Hill — improvement habits and experimentation from current conditions.
- Kent Beck and Cynthia Andres, *Extreme Programming Explained: Embrace Change*, 2nd ed. (2004), Addison-Wesley — feedback, collaboration, simple design, and engineering practices for safe change.
- [Scrum.org — Evidence-Based Management Guide](https://www.scrum.org/resources/evidence-based-management-guide) — using evidence and value outcomes to guide improvement.
