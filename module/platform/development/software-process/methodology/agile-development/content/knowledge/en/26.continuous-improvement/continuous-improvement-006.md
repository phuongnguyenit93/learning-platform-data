# Tracking Improvement Actions in Real Work

## 1. Why Does Continuous Improvement Often Stop at Meetings?

A Scrum Team is developing an online learning platform. During Sprint Retrospective, members agree on three issues: user stories often need follow-up business clarification, pull requests wait long for review, and integration tests are unstable. Everyone proposes "communicate earlier," "review faster," and "improve CI." The meeting ends on an upbeat note.

Two Sprints later, the team faces the exact same issues. The reason is rarely lack of goodwill. Those initial ideas **never became executable actions with supporters, review points, and outcome evidence**. Nobody knows:

- Who will carry out which specific step?
- When will the action enter real work alongside Product Backlog Items?
- What shows the action was actually implemented?
- What shows **the new way truly solved the problem**?
- If the hypothesis is wrong or side effects appear, who decides how to adjust?
- Once a trial works, how does it become a sustainable habit?

**Tracking improvement actions** is the process of turning observations into intentional changes in how work happens, **clarifying ownership and evidence**, checking results in short cycles, and deciding whether to **keep, adjust, or stop**.

In the **AGILE_DEVELOPMENT** module, this practice aligns with adapting through early feedback and incremental delivery. Scrum provides the inspect-and-adapt cadence; Kanban makes workflow visible; XP offers engineering practices for safe change; Lean/Kaizen fosters continuous system improvement. None of those replace **actually following through and completing an improvement action**.

> **Core message:** A Retrospective proposal does not automatically become an improvement. Value emerges when the team **trials a change in real work, observes consequences, and adapts ways of working based on evidence**.

## 2. From Problem to Improvement: What Concepts Must Be Separated?

In daily conversation, teams easily mix up "problem," "idea," "action item," and "result." Separating them enables tracking without turning work into busywork checklists.

| Component | Question to Answer | Example in Development Team |
|---|---|---|
| **Observation** | What happened, and from which evidence source? | 7 of 12 recently finished stories had to re-ask rule questions after starting |
| **Problem / impact** | Why does that hinder value, quality, or collaboration? | Stories sit waiting for answers; lead time stretches |
| **Hypothesis** | What change is expected to improve what, and why? | Clarifying business examples before pulling stories will cut wait times |
| **Action / experiment** | Who will do what, within which scope, and when? | Trial 20-minute Three Amigos sessions on the next 5 stories |
| **Action output** | Is there evidence the action was carried out? | Held 5 clarification sessions; acceptance criteria updated |
| **Improvement outcome** | Did workflow or user capability move in the desired direction? | Fewer stories blocked by business questions |
| **Guardrail** | What important thing must not worsen? | No excessive prep overhead or rise in production bugs |
| **Learning decision** | Keep, change, expand, or drop the trial? | Continue for high-business-risk stories; do not force on every bug |
| **Standardize** | If effective, how is it sustained? | Add short refinement policy to the team's working norms |

### Completing an Activity Does Not Equal Creating Improvement

"Held four discussion sessions" only proves **an activity took place**. If those sessions failed to make stories clearer or shorten waits, effectiveness is unproven.

Likewise, "wrote 50 more unit tests" does not prove production bugs fell. You must know **which behaviors tests guard, whether they catch real deviations, and whether CI cost stays acceptable**.

### Not Everything Needs a Statistical Experiment

A severe authorization bug demands immediate fixing per mandatory standards, not an A/B test. "Evidence-based improvement" includes **quality compliance checks, bug reproduction, regression runs, and safety verification**, not just randomized trials. Match evidence type to **decision nature and risk level**.

## 3. Where Do Improvement Inputs Come From?

Retrospective is an important source, yet not the only one. Improvements can arise whenever the team spots a gap between **current practices** and **desired outcomes**.

| Source | Example Signal | Candidate Improvement Action |
|---|---|---|
| **Sprint Retrospective** | Many stories blocked due to late clarification | Adjust story readiness and acceptance-criteria refinement |
| **Daily Scrum and daily work** | An API sits long awaiting review | Set policy prioritizing finishing over pulling new work |
| **Sprint Review / stakeholder feedback** | Learners struggle to understand enrollment states | Bring business examples and user feedback into refinement |
| **Kanban board / flow metrics** | Work item age rises in Testing column | Analyze queues, environments, and WIP policy |
| **CI/CD and testing** | Flaky pipeline hides which commit broke things | Isolate test data; improve signal clarity and feedback speed |
| **Production / customer support** | Cross-device progress bug escapes to production | Add multi-session integration tests, observability, and rollout checks |
| **Incidents and postmortems** | Slow recovery due to missing runbooks | Build runbook and practice safe recovery drills |
| **Onboarding / cross-team work** | New joiners spend days hunting authorization rules | Create a shared source of truth, business examples, and escalation paths |
| **Discovery and product data** | New feature sees low learner adoption | Improve assumption validation before heavy investment |

### Improvement Aims to Solve Problems, Not Hit an "Action Quota"

Counting action items per Retrospective pushes teams to invent trivial tasks that leave the system unchanged. One **small, focused, verified** improvement action beats ten unresourced promises.

### Protect Hard-to-Voice Feedback Sources

In a low-safety team, practitioners may hesitate to mention slow code reviews, cross-team API flaws, or near-miss incidents. Facilitators should encourage **concrete observations, non-accusatory language, and systemic discussion**, while keeping accountability and data sensitivity clear.

## 4. Define the Problem Before Picking a Solution

A Retrospective concluding "We must adopt tool X" before clarifying causes often yields performative improvements. Start with **a testable problem statement**.

### Problem Statement Template

~~~text
Within <work scope / observation window>,
we observe <what happens / evidence>,
affecting <users / flow / quality> in <impact>.
What we do not yet know is <assumption or cause question>.
~~~

Example:

> Over the past three Sprints, 9/18 started user stories were blocked at least once due to missing enrollment-state handling examples. Waiting for confirmation stretches cycle time; we don't yet know whether pulling stories too early or domain-expert availability is the main driver.

This improves on "The Product Owner didn't prepare enough" because **it states scope, evidence, and an investigative question**, without blaming one individual beforehand.

### Look for Contributing Causes Instead of Jumping to Conclusions

Useful techniques include:

- **5 Whys:** keep asking why when backed by evidence, without assuming five questions always suffice.
- **Fishbone / cause-and-effect:** inspect multiple categories such as process, engineering, data, dependencies, and environment.
- **Value Stream Mapping:** locate where work waits or gets reworked across the value stream.
- **Work item age / blocked-time analysis:** spot which items stall and where.
- **Comparing story & acceptance-criteria samples:** contrast clear vs. unclear cases.
- **Interviewing practitioners / domain experts:** understand real conditions delaying decisions.

No technique automatically spits out the right cause. For example, "stories wait because the PO is unavailable" may oversimplify; the real issue might be **unempowered decision makers, inconsistent glossaries, cross-team dependencies, or excessive WIP**.

## 5. Turning an Idea into a Trackable Improvement Action

A solid action does not merely express intent—it specifies **who does what, when, in what scope, and how success is checked**.

| Vague Action | Trackable Action |
|---|---|
| "Communicate better" | "For two weeks, run a 20-minute business–dev–test session for 5 complex-rule stories before pulling to In Progress; log open questions and decision makers" |
| "Review faster" | "Trial prioritizing small PR reviews at start of workday, cap review WIP, and track wait times for three weeks" |
| "Increase coverage" | "Add integration tests for two concurrent enrollment requests; test must catch creation of two active enrollments" |
| "Fewer meetings" | "Trial async decision records for simple issues over two cycles; keep live syncs for high-risk decisions" |
| "Fix the pipeline" | "Identify two frequently failing flaky tests, isolate test data, and track rerun rates" |
| "Cut lead time" | "Shrink Review/Test queue for standard stories by pausing new pulls when review hits WIP limit; inspect cycle time distribution and bugs" |

### SMART Is Only a Phrasing Aid

**Specific, Measurable, Achievable, Relevant, Time-bound** criteria can sharpen actions. Yet avoid forcing every uncertain hypothesis into a rigid number upfront. For high uncertainty, measure **evidence learned** or risk elimination rather than promising "lead time will drop 40%."

A solid improvement target can read:

> "Over the next two cycles, trial the small-change review policy. At review time, compare review wait times, cycle time distribution, and regressions against baseline; decide whether to keep the policy."

It defines scope, deadline, metrics, and decision. **Desired percentage gains** belong only where grounded and unlikely to incentivize metric gaming.

### Separating Action from Outcome

**Action:** execute something the team controls, like configuring a pipeline to run contract tests.

**Outcome:** result affected by multiple factors, such as fewer API contract bugs reaching production. The action owner is accountable for **executing and bringing back evidence**, never promising guaranteed outcomes before hypotheses are tested.

## 6. What Fields Does an Improvement Action Card Need?

No heavy form is needed for every suggestion. Yet to track without relying on memory, a basic card should capture:

| Field | Purpose | Example |
|---|---|---|
| **ID and title** | Stable tracking object | IMP-014 – Cut review wait for standard stories |
| **Source / observation** | Why this improvement was chosen | Sprint Retrospective; 8/14 stories waited >2 days for review |
| **Problem / impact** | Maintain link to value | Stories miss Done cadence; hard to verify early |
| **Hypothesis** | Expected improvement mechanism | Small PRs and review priority shrink queues |
| **Concrete action** | Executors know what to do | Cap Review/Test WIP; review before starting new stories |
| **Owner / DRI** | One focal point tracking and unblocking | One Developer designated by the team |
| **Collaborators** | Shows who must participate | Developers, testers, dependent teams |
| **Trial scope** | Prevents overreach or wrong item types | Standard stories only for three weeks |
| **Start and review dates** | Puts improvement on the real calendar | Start next Sprint; review at next Retrospective |
| **Baseline** | Reference for comparison | Median review wait 1.8 days in prior window |
| **Action-completion evidence** | Confirms change actually ran | Policy published, work cards, review history |
| **Outcome / guardrails** | Checks impact and side effects | Review wait drops; production bugs do not rise |
| **Status / decision** | Transparent stopping point | Trialing → Evaluating → Keep/Adjust/Stop |
| **Evidence links** | Traceable audit trail | Dashboard, CI logs, PRs, team decisions |

### Owner Is a Focal Point, Not a Scapegoat

A **Directly Responsible Individual (DRI)** or action focal point prevents "everyone owns it so nobody tracks it." The owner is accountable for **coordinating, updating blockers, and bringing evidence to review**; team-wide changes still demand collective collaboration.

For example, a Developer may own trialing a review policy without having authority to force overtime or skip quality checks. **Policy-change authority** must be agreed by the team and accountable roles.

### Deadlines Must Lead to a Decision

"Done by Friday" may fit a small coding task. Improvement trials also need **an outcome-review date**. An action might deploy today while lacking enough data until next week. Never stamp "improvement succeeded" the moment a process changes.

## 7. Tracking States: Never Use Only "To Do – Done"

If an action gets marked Done as soon as an activity finishes, the team loses the question "did it work?". Use a simple flow instead:

~~~mermaid
flowchart LR
    A["Logged / proposed"] --> B["Selected + owner"]
    B --> C["In progress / trialing"]
    C --> D["Implemented, awaiting evidence"]
    D --> E["Evaluating results"]
    E --> F["Keep / standardize"]
    E --> G["Adjust / retest"]
    E --> H["Stop / ineffective"]
    G --> C
~~~

### An Example State-Transition Policy

| State | Entry Criteria | Exit Criteria |
|---|---|---|
| **Proposed** | Observation or idea exists; not yet committed | Prioritized or declined based on value and capacity |
| **Selected** | Has hypothesis, owner, scope, and trial timing | Owner and collaborators ready to begin |
| **In Progress** | Concrete execution underway | Action output evidenced, or needs adjustment |
| **Evidence Pending** | New practice running; awaiting more data | Reached observation date or early signal warrants review |
| **Review** | Team compares data and discusses impact | Clear keep/adapt/stop decision made |
| **Adopted / Standardized** | Enough evidence; integrated into regular work | Maintenance plan and reviewer set if needed |
| **Adjusted / Stopped** | Hypothesis wrong, harmful side effects, or low value | Lessons logged; never leave ticket hanging forever |

This is a **suggested team policy**, not mandatory Scrum/Kanban states. Very small teams can merge columns so long as **work done** stays distinct from **effectiveness verified**.

### Avoid an Endless "Experiment Queue"

If an action sits in Evidence Pending for months because nobody checks metrics, it becomes **unfinished work**. Put **review milestones** on the calendar and decide with real evidence: keep provisionally, fix measurement, stop, or extend collection with clear rationale.

Do not demand statistical significance for small improvements when waiting costs exceed value. Equally, never treat two favorable days as universal proof.

## 8. Integrating Improvements into Real Work Instead of a Side List

Improvement actions fail when buried in meeting minutes with **no capacity, sync plan, or visible tracker**.

### Three Ways to Bring Actions into Flow

1. **Part of upcoming feature work:** e.g., when building enrollment stories, add duplicate-preventing integration tests within DoD—no separate improvement project needed.
2. **Standalone engineering or team work:** e.g., fixing CI, preparing test data, or building a work-item-age view—prioritized, owned, and tracked transparently.
3. **New working policy:** e.g., frequent small-PR reviews, WIP limits, or Three Amigos for risky stories—tested in daily work, not just written in docs.

### When Using Scrum

Sprint Retrospective helps the Scrum Team **plan ways to increase quality and effectiveness**. The most impactful changes are addressed as soon as possible and **may enter the Sprint Backlog** when appropriate. That **does not mean** Scrum mandates a special "improvement" ticket type or exactly one action after each Retrospective.

Developers adapt the Sprint Backlog toward the Sprint Goal; the Product Owner manages the Product Backlog effectively; the Scrum Master aids team effectiveness and impediment removal. Coordinate so **improvement investment never becomes invisible work**.

### When Using Kanban

Show actions on the same board with clear classes of service, or on a linked improvement board tied to product flow. **WIP limits** keep the team from starting too many improvements and finishing none. Avoid maintaining a massive secondary board if nobody uses it to decide.

### Protect Capacity Realistically

Never pledge "finish 10 improvements every Sprint" regardless of complexity. Account for **capacity across delivery, maintenance, incident response, and improvement**, picking few executable actions. When urgent incidents strike, adjust priorities and scope transparently.

## 9. Prioritizing Improvement Actions When Problems Pile Up

Not all issues carry equal weight. Choose by **impact, frequency, risk, urgency, testability, and cost**.

### Quick Prioritization Questions

- Left unsolved, what harm hits **users or quality**?
- Does it recur often or represent an outlier?
- Does it touch **security, data loss, or mandatory obligations**?
- Does the action address a **system bottleneck** or one narrow corner?
- Does the team hold **authority and capacity**, or need outside coordination?
- Is there a small, reasonably fast way to test and gather evidence?
- Which action is a **prerequisite** for another?

### Example Action-Selection Table

| Proposal | Impact / Risk | Early-Test Feasibility | Illustrative Decision |
|---|---|---|---|
| Fix authz rule allowing unauthorized access | Very high, product safety | Immediate action required | Trigger incident response; don't wait for retro |
| Add contract tests for cross-team enrollment API | High, recurring compatibility bugs | Can trial on one contract | High priority |
| Lower Review/Test WIP for standard stories | Recurring queue | Trial policy for two weeks | Select as one small action |
| Replace entire project-management tool | Unproven gain, huge switching cost | Hard to trial; disruptive | Defer; gather problem evidence first |
| Change ticket card colors for readability | Small impact | Easy to do | Do only if real need without crowding vital work |

**Exact priority scores are unnecessary** when data is fuzzy. Tables mainly stop decisions from bowing to the loudest voice. Severe issues follow safety/remediation policy immediately rather than queuing behind routine trials.

### Pick Few, See Them Through

A team may decide to trial **one or two core changes** per cycle while keeping other ideas in Proposed. That is a **capacity-based choice**, not a Scrum quota. If verification time is unavailable, do not mark Selected just to pad commitments.

## 10. Measuring Baselines Before Changing

A **baseline** describes the current state for later comparison. Not every baseline needs heavy research, yet it needs clarity on **definition, timeframe, work type, and data source**.

Suppose the team wants to cut code-review wait times:

| Field | Illustrative Example |
|---|---|
| Question | "How long do standard stories wait for review?" |
| Unit | Elapsed calendar days with complete timestamps |
| Start point | PR marked ready for review per team policy |
| End point | Review with first actionable decision/feedback |
| Observation window | Standard-story PRs completed over four pre-trial weeks |
| Sample size | 24 PRs; excludes urgent hotfixes |
| Median wait time | 1.8 days, **hypothetical** |
| P85 percentile | 3.6 days under agreed calculation rule, **hypothetical** |
| Guardrails | No rise in regressions; do not shift review waits downstream |

### Why Define Timestamps?

If one person counts review wait from PR creation while another counts from "Ready for Review," numbers diverge because **draft PRs are not yet in the review queue**. Name milestones clearly and hold definitions steady before and after.

### Baselines Can Be Qualitative Observations

For "learners misunderstand pending-approval status," a baseline may comprise **usability task observations, sanitized interview excerpts, support ticket counts, and task outcomes**. Avoid fabricating fake precision numbers when telemetry does not yet exist.

### Never Turn Baselines into Punishment Tools

Data on blocked stories, aging PRs, or test bugs should expose **which policies and dependencies create friction**. Using it to rank individuals drives people to hide blockers or mark Done prematurely.

## 11. Tracking Effectiveness: Output, Outcome, and Guardrails Together

After trialing a new practice, teams need **two separate types of evidence**:

1. **Execution:** was the action applied properly within scope?
2. **Effectiveness:** did the targeted problem shrink while controlling risks and side effects?

### Example Review-Policy Trial

| Question | Signal | Limits to Remember |
|---|---|---|
| Was action executed? | Review policy exists and PR history followed it | Documentation alone doesn't prove practice |
| Did wait times drop? | Before/after median and P85 review wait | Needs comparable PR types and consistent measurement |
| Did workflow speed up? | Story cycle time from start to Done | Shifting waits to Test leaves total flow unchanged |
| Did quality hold? | Regressions, incidents, DoD compliance | Low bug counts don't prove zero hidden bugs |
| Any side effects? | Interruptions, re-review rates, workload stress | Faster speed fails if it causes burnout |
| Is the gain durable? | Monitor extra cycles post-standardization | Two days rarely confirm sustained trends |

### Illustrative Comparison Example

Suppose two periods each contain **24 comparable PRs** under identical definitions:

~~~text
Before trial:
  Median waiting for first actionable review = 1.8 days
  P85 waiting = 3.6 days

After trial:
  Median waiting for first actionable review = 0.9 days
  P85 waiting = 2.4 days

Relative median reduction = (1.8 - 0.9) / 1.8 × 100% = 50%
Relative P85 reduction    = (3.6 - 2.4) / 3.6 × 100% ≈ 33.3%
~~~

These figures are **purely illustrative**. They represent early signals, **not proof** the policy caused the shift. More reviewers, smaller stories, fewer emergencies, or altered tracking could coincide. Inspect context and guardrails before expanding.

### Leading vs. Lagging Indicators

A **leading indicator** like "share of PRs getting feedback within one day" gives early signals on policy adoption. A **lagging indicator** like "post-release regressions" or "end-to-end lead time" shows delayed impact. Never evaluate by one metric alone lest optimization skew elsewhere.

## 12. PDCA / PDSA Cycles to Test – Learn – Adapt

**Plan – Do – Check – Act (PDCA)** or **Plan – Do – Study – Act (PDSA)** offers a lightweight frame for evidenced improvement.

| Step | Question | Useful Output |
|---|---|---|
| **Plan** | Which problem, hypothesis, scope, metrics, and guardrails? | Action card with owner, baseline, review point |
| **Do** | How is the change tested in the chosen scope? | Evidence of execution, anomalies logged |
| **Check / Study** | What shifted; does data support the hypothesis? | Outcomes, uncertainty, side effects |
| **Act** | Keep, standardize, adjust, or stop? | Decision and next step with clear accountability |

~~~mermaid
flowchart LR
    A["PLAN: Problem + hypothesis + metrics"] --> B["DO: Small-scope trial"]
    B --> C["STUDY: Compare evidence + guardrails"]
    C --> D{"Decision"}
    D -->|"Helpful"| E["ADOPT: Conditional standardization"]
    D -->|"Unclear"| F["ADJUST: Revise hypothesis/measurement"]
    D -->|"Ineffective"| G["STOP: Record lessons learned"]
    E --> A
    F --> A
    G --> A
~~~

### Small Trials Never Mean Reckless Trials

Trialing a new Review/Test policy on standard stories is safe. Disabling access checks for a slice of real learners "to see if it goes faster" is **unacceptable**, because safety guardrails are non-negotiable.

### "Ineffective" Outcomes Still Generate Learning

If daily Three Amigos sessions inflate meeting time without reducing late questions, the team can **stop or restrict sessions to high-risk PBIs**. Marking an action "Stopped – hypothesis unsupported" with evidence **beats keeping a useless ritual** out of fear of looking wrong.

## 13. Checking Actions in Scrum and Daily Work

No new Scrum event is needed just to track improvements. Use existing rhythms aligned with decision timing.

| Cadence / Opportunity | What to Ask? | What Not to Become |
|---|---|---|
| **During daily work** | Any action blockers? Need immediate help or scope tweak? | Hourly check-ups on the action owner |
| **Daily Scrum** | Does the active improvement affect progress toward Sprint Goal? How do Developers coordinate? | Status report up the hierarchy |
| **Sprint Planning** | Does key improvement work belong in the Sprint plan with capacity and goal alignment? | Stuffing every old action into the Sprint |
| **Sprint Review** | Did practice changes lift Increment/value or stakeholder feedback? | Long technical postmortem for every action |
| **Sprint Retrospective** | Did prior actions run, what does data say, keep/adapt/stop? | Generating a new list while forgetting the old list |
| **Periodic improvement review** | How are long-horizon or cross-team actions progressing? | Extra meeting layer making no decisions |

### How to Open a Useful Retrospective

Before picking new ideas, spend a few minutes checking **one or two key actions from last time**:

- Executed within planned scope?
- Any new evidence, including unexpected outcomes?
- Anything blocking progress needing immediate help?
- What is the next decision, and who follows up?

Only then discuss new issues. This creates **a continuous learning loop** instead of disconnected standalone meetings.

### Improvements Can Enter Sprint Backlog Without Replacing Sprint Goal

Work like fixing CI pipelines or extracting shared logic may need explicit engineering effort. The Scrum Team weighs impact on Sprint Goal, quality, and capacity. Never treat improvement actions as **"spare-time work" nobody budgets**, nor use them to dodge vital Product Backlog Items silently.

## 14. Kanban: Viewing Improvement Actions as a Workflow

Teams using Kanban for delivery can apply the same **visibility, WIP limits, and item-age management** to improvements.

### Compact Improvement Board Example

~~~text
PROPOSED          SELECTED (WIP <= 2)     IN PROGRESS (WIP <= 2)
IMP-018           IMP-014                 IMP-011
IMP-019           IMP-016
IMP-020

EVIDENCE PENDING (WIP <= 2)                REVIEW / DECISION
IMP-009                                   IMP-006

ADOPTED / ADJUSTED / STOPPED
IMP-002 (Adopted)
IMP-004 (Stopped; cause learned)
~~~

Limits of 2 are **purely examples**, not Kanban or Scrum mandates. Teams can share one board with product work as long as **it stays clear who is working on what and what awaits evidence**.

### Two Metrics Beyond "How Many Actions Closed"

**Work item age:** how long has an improvement action been flowing without reaching a decision? If IMP-009 sits in Evidence Pending too long, ask which check date or data source is missing.

**Throughput of decided actions:** how many trials reached **evidence-backed keep/adjust/stop** in a period? This differs from ticking technical tasks Done and should never become a "close as many as possible" target.

### Avoid Creating Uncontrolled Improvement WIP

An enthusiastic team might launch five new tools, two review workflows, and three dashboards simultaneously. Concurrent changes make it **impossible to isolate what helped**, scatter attention, and hurt delivery quality. Capping concurrent trials raises **completion and learning clarity**.

## 15. XP, Lean, and Evidence-Backed Engineering Improvements

Some improvements are deeply technical: missing TDD, slow CI, flaky tests, risky refactors, or escaped defects.

### With XP

Practices like **TDD, Continuous Integration, refactoring, pair programming, and frequent integration** can be trialed for concrete issues:

- If simple rule bugs recur, trial TDD on one pure-logic module; watch test quality and regressions.
- If huge PRs cause integration errors, trial smaller integrations; watch lead time and defect rates.
- If tests flake, target one suite eroding CI trust; track non-deterministic failure rates.

No need to "install all of XP in one Sprint." Start with **hypotheses matching causes and realistic capability**.

### With Lean / Kaizen

**Kaizen** drives small, regular improvements rooted in actual work. **Lean** focuses on the whole value stream—cutting waiting, unfinished work, and rework. So if the goal is delivering features to learners sooner, **never optimize lines of code per day**; watch queues, dependencies, and end-to-end quality.

### Connecting Engineering to User Outcomes

An action "add contract tests for learning-permissions API" can be verified by catching contract mismatches pre-merge. Longer-term gains—**fewer release authorization bugs and less compatibility rework**—require observation over fitting timeframes and risks. One passing test **does not prove learners learn better**, yet helps deliver value safely.

## 16. Case Study: Continuous Improvement on the "Resume Learning" Flow

### 16.1. Context and Baseline

A learning-platform team hears learners report the "Resume Learning" feature arrives slower than expected. Over six weeks, many stories finished late awaiting domain rule confirmation and cross-team reviews.

**Purely illustrative** data:

| Signal | Hypothetical Baseline | Notes |
|---|---:|---|
| Standard user stories finished in window | 18 | Same start and Done rules |
| Stories blocked due to missing business rules | 9/18 | Blocker records exist |
| Median cycle time | 12 calendar days | From Work Started to DoD |
| Median review wait time | 2.2 calendar days | From Ready for Review to first useful comment |
| Authz/progress defects escaping to production | 2 confirmed defects | Too few to infer long-term trends |

Rather than jumping to "add another refinement day," the team picks **two well-scoped hypotheses**, since both late business decisions and review queues look involved.

### 16.2. Two Selected Improvement Actions

| ID | Hypothesis | Trial Action | Coordinating Owner | Evaluation Method |
|---|---|---|---|---|
| **IMP-021** | Clarifying acceptance examples close to execution cuts business blockers | Trial short Three Amigos on up to 6 high-risk stories before In Progress | Empowered domain rep with Developers/tester | Late-question blocks, prep time, feedback |
| **IMP-022** | Reviewing small changes via pull policy cuts waiting | Cap Review/Test WIP; help waiting PRs before starting new stories | One Developer focal point with whole team | Median/P85 waiting, cycle time, regressions |

Note: assigned coordinators **own tracking and surfacing evidence**, never personal blame if metrics fail to move. The team must hold authority to adjust review policies and business-decision channels.

### 16.3. Illustrative Action Timeline

| Relative Time | IMP-021 | IMP-022 |
|---|---|---|
| **Retrospective N** | Pick hypothesis and owner | Pick trial policy and guardrails |
| **Week 1** | Run first clarification session; spot unaligned term "completed" | Set WIP limit; start logging review wait timestamps |
| **Week 2** | Refine acceptance-criteria template; avoid forcing simple stories into long calls | Shrink PR sizes; log blocked review cases |
| **Retrospective N+1** | Inspect business blockers and clarification effort | Inspect waiting/cycle time distributions and bugs |
| **Post-decision** | Standardize sessions by story type if helpful | Keep/tune WIP limit and update review policy |

**Crucial:** actions close as **"decision verified"** only after enough evidence supports keeping, adjusting, or stopping; running a meeting or tweaking board columns **is never enough to claim improvement**.

### 16.4. Hypothetical Post-Trial Results

Suppose the team observes 16 more comparable standard stories under consistent metrics:

| Signal | Pre-Trial | Post-Trial | Observation |
|---|---:|---:|---|
| Stories hitting business blockers | 9/18 = 50% | 4/16 = 25% | Down 25 percentage points in observed data |
| Median cycle time | 12 days | 9 days | Down 25% relative |
| Median review wait | 2.2 days | 1.2 days | Down ~45.5% relative |
| Production authz/progress bugs | 2 | 1 | Too few to conclude reliable trend |
| Average clarification effort | No solid baseline | Logged during trial | Insufficient to know net prep-cost change |

**Never conclude** the two actions caused the full drop from before/after numbers: samples are small, story difficulty may vary, and staffing or arrival rates may differ. Examine **work mix, confounders, guardrails, and user feedback** before deciding to expand or adjust.

### 16.5. Grounded Improvement Decisions

Reasonable decisions look like:

- **IMP-021 – Adopt with refinement:** keep short Three Amigos for high-business-risk stories; do not force every PBI into long meetings.
- **IMP-022 – Continue experiment:** keep review policy one more cycle under the same metrics since early signals are positive, yet check P85 and side effects before standardizing.
- **Guardrails:** keep watching authz bugs, progress data, interruption levels, and Sprint Goal disruptions.

Deciding "continue trialing because evidence is insufficient" **is also a valid decision**, provided timeframe, follower, and review conditions are explicit.

## 17. Following an Action from Production Bug Feedback to Prevention

Suppose a learner sends two concurrent enrollment requests and gets **two active enrollments** for one course. The team restores data, fixes the bug, and confirms duplicates stopped. Stopping at closing the bug leaves gaps in testing and data rules.

### Separating Immediate Response from Improvement Actions

**Mandatory incident response / bug fix:**

- Stop the system from creating bad data and assess affected scope.
- Fix invariants at storage/transaction or proper layer.
- Recover data under controls; verify learning access.
- Communicate and coordinate per ops/security policy.

**Post-incident preventive actions:**

- Add **concurrency integration tests** reproducing two simultaneous requests.
- Review acceptance criteria for retries and idempotency.
- Add telemetry catching duplicate-enrollment invariant breaches.
- Update review practices for changes touching transactions/data.
- Trial small rollouts when changing high-risk enrollment paths.

The first group **mitigates live risk**; the second **improves the system's ability to detect and prevent recurrence**. Never delay urgent incident fixes waiting for an improvement-selection meeting.

### Concrete Improvement Card Example

~~~text
ID: IMP-030
Source: Duplicate-enrollment postmortem
Observation: Two concurrent requests created two ACTIVE enrollments
Hypothesis: Integration tests plus DB invariant will catch this
            deviation before release
Action: Add test firing two concurrent requests, assert
        exactly one ACTIVE enrollment, integrate into CI
Owner: Focal Developer coordinating with testing specialist
Action completion criteria:
  - Test runs steadily on target DB/environment
  - Test fails reliably when bug mechanism is simulated in test env
  - CI runs test per agreed policy
Guardrails:
  - Grant no improper permissions
  - Never delete valid enrollment/progress records
Review point: After CI evidence and an appropriate monitoring cycle
Decision: Pending — awaiting evidence comparison
~~~

### Do Not Turn Defect Feedback into an Endless Checklist

After a major incident, teams may suggest dozens of actions. **Group causes, pick high-leverage defense layers, and prioritize by risk**, rather than slapping a massive checklist on every change. One integration test guarding the **single-active-enrollment invariant** has far higher reuse value than ten UI tests repeating the happy path.

## 18. Cross-Team Improvements: Who Owns Execution, Who Holds Decision Rights?

One team struggles to cut lead time when code review or integration environments depend on other teams. System-wide improvements need **clear tracking ownership, collaborators, and policy-change authority**.

### Three-Team Dependency Example

In the learning platform:

- **Identity** handles authentication and access rights.
- **Learning** handles learning progress.
- **Experience** builds lesson-display journeys.

If contract bugs between Learning and Experience keep appearing near release, an improvement action might be **agreeing on contract tests run in both teams' CI**.

| Decision Needed | Participants | Required Evidence |
|---|---|---|
| Which API contracts stay stable? | Provider and consumer Developers | Request/response examples and versioning policy |
| When are contracts checked? | CI maintainers across teams | Pipelines run matching tests on relevant edits |
| Who owns the overall action? | One focal owner agreed across teams | Clear action record, blockers, and status |
| What if breaking changes arise? | Consumer/provider teams and product authorities | Coordination flow and transition options |
| How is effectiveness evaluated? | Team reps, quality reviewers | Contract bugs, fix duration, pipeline reliability |

### "Who Owns It?" Is Not Enough

An action owned by Experience Developers **cannot unilaterally edit Identity's pipeline**. Explicitly record:

- Decisions and dependencies beyond the owner's authority.
- Who holds approval or support rights.
- Decision deadlines so actions don't hang.
- Escalation paths if coordination stalls.

**An owner is not failing** when cross-team blockers remain unresolved—what matters is spotting and escalating transparently on time.

## 19. Reporting Improvements to Support Decisions Without Fake KPIs

Effective reporting is not about adding columns. A concise summary answers:

1. **Which problem matters?**
2. **Which action was chosen and why?**
3. **How far has execution progressed?**
4. **What does evidence show changed?**
5. **Which risks or guardrails need watching?**
6. **What is the next decision and who owns it?**

### Example Compact Update

| ID | Goal | Status | Current Evidence | Next Decision |
|---|---|---|---|---|
| IMP-021 | Cut business blockers | Review | Blocked story share fell in sample; check prep cost | Keep for high-risk stories |
| IMP-022 | Cut review wait | Evidence Pending | Median fell; P85 needs more data | Trial one more cycle |
| IMP-030 | Prevent duplicate enroll | In Progress | Concurrency test written, unstable in CI | Fix test env and re-verify |
| IMP-017 | Replace work-tracking tool | Stopped | No evidence tool caused wait; high switch cost | Keep current tool; focus on flow policy |

### Metrics You Can Watch, Provided You Read Them Right

| Improvement Metric | Useful Value | Common Pitfall |
|---|---|---|
| **Action aging** | Spots actions stuck open or awaiting decisions | Blaming every aging action on the owner |
| **Action decision rate** | Checks whether learning loops actually close | Rushing closures just to inflate rate |
| **Adoption rate** | Shows how many trials proved helpful by team criteria | Treating trials stopped due to counter-evidence as failures |
| **Core work cycle/lead time** | Checks if improvements affect value flow | Using incomparable shifts to prove causation |
| **Defects and quality** | Checks guardrails | Counting bugs while ignoring severity |
| **User outcomes** | Connects improvements to product value | Assuming technical output equals user outcome without data |

Specifically, **an action stopped because evidence proved it unhelpful** can be a great outcome: the team avoids paying ongoing costs for an ineffective habit. Never set a KPI like "100% of actions must be Adopted," forcing every trial to claim victory.

## 20. Anti-Patterns Causing Improvement Actions to Be Forgotten or Backfire

| Anti-Pattern | Consequence | Fix |
|---|---|---|
| **Every Retro creates 10 actions** | High WIP; few reach conclusions | Pick few, impactful, feasible actions |
| **No clear owner** | Everyone assumes someone else acts | Name focal coordinator plus collaborators and authority |
| **Action is slogan "communicate better"** | Unclear what to do or verify | Specify action, scope, timing, and evidence |
| **Due date with no outcome review** | Activity finishes, effectiveness forgotten | Set post-trial evaluation milestone |
| **Marking Done on config change** | Unknown whether change helped | Separate implemented from evaluated/adopted |
| **No baseline or changing metric rules** | Before/after numbers incomparable | Lock boundaries and data sources at selection |
| **Tracking only ticket closures** | Optimizes output, hides value and quality | Use flow, quality, and outcome evidence |
| **Using metrics to penalize individuals** | People hide blockers and game numbers | Inspect system-level data, dependencies, and policies |
| **Testing too many changes at once** | Hard to tell what worked | Trial narrow scopes; log concurrent shifts |
| **Picking solutions before understanding problems** | Tools change while bottlenecks remain | State observations and cause hypotheses first |
| **Dropping guardrails for speed** | Data/security flaws or burnout | Protect DoD and mandatory quality rules |
| **Turning Retrospective into blame court** | Chills reporting of issues and near misses | Investigate systems with evidence-based language |
| **Waiting for Retro to fix urgent incidents** | Increases harm | Trigger incident response immediately per policy |
| **Pushing every action to Product Owner** | Blurs authority and weakens technical ownership | Separate product choices from practice/design improvements |
| **Improvements outside real plans and capacity** | Continuously postponed by feature work | Pull into workflow with real WIP and sync time |
| **Testing only on one trivial item** | Hard to generalize to normal flow | Record item types and applicability |
| **Computing percentages from tiny samples** | Creates false certainty | Report sample size, uncertainty, and context |
| **Failing to standardize after success** | Gains vanish when champions leave | Document policy, maintainer, and re-check cadence |
| **Failing to stop useless trials** | New ceremonies add cost without value | Make transparent Stop/Adjust decisions |
| **Overbuilt complex dashboards** | Maintenance exceeds decision value | Start from action cards and a few actionable signals |

## 21. Practice Exercise: Turning Retrospective into a Real Improvement Loop

### 21.1. Context

A learning-platform team completed three Sprints. Retrospective surfaces:

1. **8 of 14 recent user stories** stalled waiting on business examples.
2. Median code-review wait is **2.4 calendar days**, though P85 is not tracked.
3. An authorization bug escaped to production after an API edit; QA tested only UI and unit tests.
4. One Developer wants to replace the entire work-tracking tool.
5. Learners report "Resume Learning" sometimes opens the wrong lesson across devices.
6. The prior Retrospective decided "meet more often," yet nobody remembers whether it happened.

Capacity is tight; shipping new courses remains important. The Product Owner joins clarifications as needed, Developers own review policies and test practices, and some CI edits require platform-team collaboration.

### 21.2. Tasks

1. Write **two evidence-backed problem statements**, avoiding personal blame.
2. Pick **at most two improvement actions** to trial first, stating priority criteria.
3. For each action, specify **owner, collaborators, hypothesis, scope, review date, and execution evidence**.
4. Pick **a baseline, one outcome, and at least one guardrail** per action.
5. Sketch or describe the state flow from **Proposed to final decision**, distinguishing Implemented from Adopted.
6. Identify which work **must not wait for the next Retrospective**.
7. Explain why switching work-tracking tools **may not** cut cycle time.
8. Propose how Scrum events and Kanban boards **keep actions visible in real work**.
9. If metrics improve yet production bugs climb, what must the team do?
10. If an action misses its target after two cycles, how do you close it while keeping lessons?

### 21.3. Suggested Solution: Picking Problems

**Problem A – missing rules upfront:** "In 14 recent stories, 8 stalled needing business-example confirmation after starting. This disrupts execution flow and likely lengthens cycle time; unclear whether story readiness or domain-expert availability is the main driver."

**Problem B – review waits:** "During the past observation window, median wait from PR ready-for-review to useful feedback was 2.4 calendar days. We lack P85 and do not yet know whether PR size or high WIP drives the most delay."

**Problem C – improper authorization** is a mandatory risk requiring impact-based handling, never queued behind routine improvement voting. Likewise, investigate cross-device progress mismatches if data corruption or broad impact is possible.

### 21.4. Two Sample Action Cards

| Field | IMP-A: Early Clarification | IMP-B: Cut Review Wait |
|---|---|---|
| **Owner** | Refinement focal Developer with domain rep | Review focal Developer |
| **Hypothesis** | Examples before pulling work cut business blockers | Frequent small-WIP reviews cut waiting |
| **Action** | Trial short Three Amigos on 5 high-risk-rule stories | Trial small-PR review policy; pause pulling when review full |
| **Scope** | New stories with heavy business exceptions | Standard-story PRs; exclude urgent incidents |
| **Review point** | Next cycle's Retrospective | After two weeks and one Retrospective |
| **Execution evidence** | Acceptance examples, questions, and decision makers logged | Board with WIP, review history, and decisions |
| **Baseline** | 8/14 stories blocked; align blocker definition | Median 2.4 days; gather full distribution |
| **Desired outcome** | Fewer late-clarification waits at reasonable prep cost | Shorter review wait/cycle time with maintainable PRs |
| **Guardrails** | Avoid excessive ceremony or missing authz risks | No rise in regressions; no DoD erosion |
| **Final decision** | Keep/adjust/stop once evidence arrives | Keep/adjust/stop once evidence arrives |

These are **trial proposals**, not guaranteed outcomes. While severe authz bugs remain active, prioritize fixes and safeguards ahead of speed-optimization trials.

### 21.5. Post-Trial Decision Template

~~~text
Action: IMP-A
Executed within trial scope? Yes, 5 high-risk stories
Observed evidence:
  - Questions on PENDING/ACTIVE states clarified early
  - 1 of 5 trial stories still stalled awaiting cross-team decision
  - Prep time rose, yet solid baseline comparison was missing
Guardrails:
  - No adverse authz impact detected in trial set
  - Too early to observe long-term post-release bugs
Conclusion limits:
  - Small sample, varying story difficulty; no causation proven
Decision: Adjust
Next step: Trial one more cycle on stories with cross-team dependencies,
           naming decision authorities before starting
Owner & review date: Agreed in review session
~~~

Marking **Adjusted** here is not "missing a KPI." The team gained a concrete insight: besides business examples, they need **named decision makers for cross-team dependencies**.

### 21.6. Dangerous Case: Pretty Speed, Worse Quality

Suppose after a fast-review policy, median review wait drops 50% while production authorization bugs rise. Never declare victory from wait time alone. **Investigate and address quality risks**: check if reviews got rubber-stamped, tests skipped, story complexity shifted, or concurrent edits landed. Stop the trial, adjust policy, restore controls, and re-measure.

## 22. Checklist for Tracking Improvement Actions

- [ ] Observation stated with **events/evidence**, not personal blame?
- [ ] Problem tied to **user value, quality, or flow**?
- [ ] Separated **observation, hypothesis, action, output, outcome, and guardrail**?
- [ ] Decision authorities / domain reps involved when rules are ambiguous?
- [ ] Action concrete enough to know **what to do, in what scope, and when**?
- [ ] Has **one clear tracking owner**, plus collaborators and dependencies?
- [ ] Owner has authority/capacity or **escalation path for out-of-scope blockers**?
- [ ] Baseline uses consistent **measurement boundaries, work types, timeframe, and data sources**?
- [ ] **Action implemented** separated from **effectiveness verified**?
- [ ] Has outcome metric or learning evidence fitting the action type?
- [ ] Guardrails on **DoD, security, data, operations, and sustainable pace** preserved?
- [ ] Action embedded in **real work / Sprint Backlog / workflow policy**, not just meeting notes?
- [ ] Concurrent active improvements fit **team capacity and WIP**?
- [ ] Urgent incident/safety actions **not delayed for Retrospective**?
- [ ] Has review milestone, evidence source, and decision maker?
- [ ] Work item age of open actions visible so none linger unnoticed?
- [ ] At every review, team picks **Adopt, Adjust, Continue with a date, or Stop**, never "leave it"?
- [ ] When results miss, team captures **what was learned** instead of faking success?
- [ ] If effective, mechanism exists to **standardize and sustain in daily work**?
- [ ] Closed action counts, story points, or improvement metrics never used to rank individuals?
- [ ] Impact evidence evaluated alongside **user feedback and product quality**?
- [ ] Improvements revisited when context, architecture, or product needs shift?

**Remember:** **Continuous improvement is not a string of meeting ideas—it is a chain of decisions and changes executed, measured, and learned in real work.** A useful action needs **a clear problem, owner, trial scope, review date, execution evidence, outcome, and guardrails**. When teams keep, adapt, or stop based on evidence, Scrum, Kanban, XP, and Lean practices truly enable **incremental delivery, waste reduction, quality protection, and adaptation through early feedback**.
