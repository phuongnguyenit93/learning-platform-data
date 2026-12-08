# Turning the Daily Scrum into a Status Report for Managers

## 1. A Daily Scrum That Looks by-the-Book Yet Fails to Move the Team Forward

At 08:45 AM, a Scrum Team building an online learning platform starts its 15-minute meeting. Ten people stand in front of the work board. The Scrum Master calls each person in turn:

> “What did you do yesterday? What will you do today? Do you have any blockers?”

One Developer replies: “Yesterday I fixed the API, today I’ll keep fixing it.” A tester replies: “I wrote tests, no blockers.” The Product Owner listens, and the manager logs closed task counts. By the final turn, time runs out. Nobody mentioned the **Sprint Goal**, even though an authorization bug in the API prevents the “Resume Learning” feature from meeting the Definition of Done. Two pull requests awaiting review since yesterday still have no reviewer. The meeting wraps up with: “Thanks, try to finish on time.”

At Sprint end, the team produces no usable Increment, even though every Daily Scrum ran on schedule with all three answers given.

This is a widespread mistake: **turning the Daily Scrum into an individual progress report for the Scrum Master, Product Owner, or manager**, instead of using it for **Developers to inspect progress toward the Sprint Goal and adapt the Sprint Backlog**. The problem is not that every status question is wrong; the problem is that **the meeting’s purpose has been replaced**.

In the **AGILE_DEVELOPMENT** module, the Daily Scrum supports transparency, inspection-adaptation, and incremental delivery via early feedback. When reduced to reporting, a team accumulates data on individual activity while missing **shared decisions to deliver a DoD-compliant Increment to users**.

> **Key message:** A Daily Scrum succeeds not when everyone has “finished reporting,” but when Developers clearly understand **where the Sprint Goal stands, what threatens it, and what in the action plan must change immediately**.

## 2. What Is the Daily Scrum’s Purpose According to the Scrum Guide?

According to the 2020 Scrum Guide, the **Daily Scrum** is an event for the **Developers of the Scrum Team**, held every working day of the Sprint, **timeboxed to 15 minutes**, at the same time and place to reduce complexity in coordination.

Its purpose is to:

- **Inspect progress toward the Sprint Goal**.
- **Adapt the Sprint Backlog as necessary**, adjusting upcoming planned work.
- Produce an **actionable plan for the next day of work**.

Developers may select **whatever structure and techniques** they want for the Daily Scrum, provided it focuses on progress toward the Sprint Goal and yields an actionable plan. The Scrum Guide does not require standing up, answering three fixed questions, taking roll call in turn, or reporting to a facilitator.

### Four Easy-to-Misunderstand Points

| Statement | Assessment | Explanation |
| --- | --- | --- |
| “Daily Scrum is a daily report meeting for the Scrum Master” | **False** | Developers use the event to inspect and adapt their plan, not to report upward to the Scrum Master |
| “The three questions yesterday–today–blockers are mandatory” | **False** | That is an optional technique, not a mandatory structure in the 2020 Scrum Guide |
| “Daily Scrum must last exactly 15 minutes” | **Inaccurate** | 15 minutes is a **maximum timebox**, not a minimum duration |
| “Every technical issue must be solved inside Daily Scrum” | **False** | Issues and collaborators can be identified, then discussed in depth immediately afterward |
| “The Sprint Backlog cannot change during a Sprint” | **False** | Developers adapt the Sprint Backlog as they learn, protecting the Sprint Goal and negotiating scope with the PO if needed |
| “Daily Scrum is the only moment Developers may adjust plans” | **False** | Developers can meet and adapt plans anytime during the Sprint |
| “If a manager listens in, it automatically stops being a Daily Scrum” | **Oversimplified** | Check whether attendees distort the purpose, impose reporting, or hinder self-management |

### Who Actually Participates?

The Daily Scrum is an event for **Developers**. If the Product Owner or Scrum Master is actively working on items in the Sprint Backlog, they **participate as Developers**. If they are not doing that work, they are not default report recipients, nor should they use the Daily Scrum to assign tasks or evaluate individuals.

An organization may have reasonable norms for observers, coordination, or updates, yet those norms **must not turn the event into an individual-oversight meeting**. The Scrum Master supports understanding and practicing Scrum well; accountability for running the Daily Scrum belongs to the Developers.

### Concrete Outcomes to Look For

After 15 minutes or less, Developers should know:

1. **Is the Sprint Goal still achievable, and what is the evidence?**
2. **Which work matters most to advance the goal**, not merely one’s own tasks?
3. **What needs changing immediately in the plan**: order, pairing, reviews, testing, unblocking?
4. **Who will do what next with whom**, especially for work one person cannot finish alone?

No lengthy minutes are needed if the plan and board are already transparent.

## 3. Distinguishing Daily Scrum from a Status Meeting

A status meeting can be valid for a separate governance purpose. The mistake occurs when it **replaces the Daily Scrum**, leaving Developers with no space to inspect and adapt.

| Criterion | Daily Scrum Serving Developers | Status / Reporting Meeting |
| --- | --- | --- |
| **Central question** | What must we adjust to meet the Sprint Goal? | Who did what, and what is individual progress? |
| **Primary beneficiaries** | Developers building the Increment | Managers / report requesters |
| **Object inspected** | Shared goal, Sprint Backlog, quality, dependencies | Individual activity lists and completion rates |
| **How people speak** | “Access PR is blocking two PBIs; who can help review/test?” | “I finished three tasks; I’m working on the fourth” |
| **Decision authority** | Developers self-coordinate and adapt the plan | Listeners assign work, approve, or grade progress |
| **Data viewed** | Sprint Goal, board, work item age, DoD, blockers | Staffing reports, deadlines, task counts |
| **Output** | Actionable plan for the coming day | Situation update |
| **Risk if misused** | Loses empiricism if unfocused | Creates micromanagement if overtaking Daily Scrum |

### Same Situation, Two Ways to Express It

**Individual-reporting style:**

> “Yesterday I wrote two unit tests. Today I’ll fix the controller. No blockers.”

**Sprint Goal–oriented style:**

> “The Sprint Goal requires PENDING learners not to open lessons. The authorization API lacks integration tests, so the story isn’t Done. Today a tester and I will reproduce the direct request; we need a Developer to review the policy before merging.”

The second version **links work to outcomes and coordination needs**. It does not demand more talking; it reveals **consequences for the shared plan**.

### Reporting Is Not Bad, Just Put It in the Right Place

Managers may need budget, release date, dependency, and risk information. Those should come from a **transparent Sprint Backlog, Increments, Sprint Review, risk updates, and suitable discussions**. Never force every Developer to **recite task histories** in front of the group so an outsider can update a spreadsheet.

## 4. Why Do “Three Questions” Easily Degenerate into Roll Call?

Asking:

1. What did I do yesterday?
2. What will I do today?
3. Do I have any impediments?

can work when used to **connect work to the Sprint Goal and adapt plans**. Yet in many teams, it becomes an **administrative script**: each person recites tasks, others wait their turn, and no joint decision emerges.

### Four Signals the Questions Have Drifted Off-Purpose

- People **look at the manager** while answering instead of talking to teammates.
- After each turn, a facilitator merely says “OK, next,” even when a major blocker surfaced.
- Items awaiting review or testing **get no handoff support** because everyone discusses only their own task.
- The meeting ends when **everyone has spoken**, not when adjustments toward the Sprint Goal are agreed.

### The Three Questions Are a Tool, Not a Sin

There is no need to ban the format outright. A newer team might use it to practice surfacing blockers. What must be added is:

> “How does what we just heard **affect the Sprint Goal**? Do we need to **change today’s plan**?”

If that closing question goes unasked, the Daily Scrum often remains **consecutive monologues**.

### When “No Blockers” Does Not Mean Work Is Flowing

A Developer may have no blocker on their own coding task while a shared PBI waits for their review. Saying “no blockers” can be individually true even while **the Sprint Goal is blocked at the flow level**.

Watch waiting items, near-Done items, and cross-team dependencies—not merely each individual’s subjective feeling.

## 5. Organizational Causes Turning Daily Scrum Into Status Reporting

Drift rarely comes solely from “the Scrum Master asking the wrong questions.” Often it reflects **management mechanisms, culture, and missing system transparency**.

| Potential Cause | Symptom | How to Verify |
| --- | --- | --- |
| **No substantive Sprint Goal** | Meeting shrinks to separate task lists | Check if Sprint Goal states value and guides decisions |
| **Leadership demands per-person reports** | Members recite tasks for evaluation | Inspect appraisal policies, forms, and management authority |
| **Board lags reality** | Manager asks verbally due to stale statuses | Compare tickets against PRs, CI, blockers, and DoD |
| **Scrum Master treated as project manager** | SM assigns work and asks “is it done yet?” | Review accountabilities and decision rights in Scrum Team |
| **Low psychological safety** | Workers fear reporting flaws, always claim “on track” | Interview, observe reactions when warnings arise |
| **High WIP and individualized tasks** | Everyone busy while PBIs miss Done | Inspect WIP, aging, review/test queues |
| **Lack of self-management authority** | Developers cannot reorder or reassign | Check who actually decides how to meet the Sprint Goal |
| **External dependencies** | Members only report “still waiting” daily | Check owners, wait duration, escalation paths |
| **Schedule serves boss over team** | Daily Scrum shifts around manager calendar | Ask who uses the output and who can reschedule |

### Diagnose Before Fixing the Ritual

If managers demand verbal reports because current dashboards are untrustworthy, simply declaring “managers are banned” can breed **opacity and distrust**. Solutions may include:

- Updating the board immediately as work status truly changes.
- Defining Review, Test, Done, and availability clearly.
- Providing risk communication channels suited to governance needs.
- Coaching to distinguish Product Owner, Developer, and Scrum Master accountabilities.
- Empowering Developers to **actually adapt plans**, not merely speak.

### Do Not Blame Quiet Members

If a remote tester hesitates to mention an authorization bug while a manager listens, do not conclude they “won’t speak up.” Check **what happened last time they reported a bug** and whether they have a safe channel to raise issues.

## 6. Consequences for Value Flow and Adaptability

A Daily Scrum turned into reporting creates an **illusion of control** without improving Increment delivery.

### 6.1. Late Awareness of Sprint Goal Drift

Everyone reports “my task is on schedule,” while a critical acceptance condition lacks any way to test. Goal drift surfaces too late, leaving Sprint Review as the moment everyone discovers the Increment is unusable.

### 6.2. Optimizing Individual Work Over Shared Outcomes

A Developer opens another PBI because “my task is done” even while the review queue overflows. WIP climbs, wait times stretch, yet individual activity logs look spotless.

### 6.3. Blockers Become Passive Status Notes

“I’m waiting on the Identity team” repeats for five straight days. Without deciding **who contacts whom, escalation timing, or safe interim steps**, Daily Scrum merely logs waiting.

### 6.4. Eroding Psychological Safety

When managers use daily remarks for public criticism or productivity scoring, members avoid saying:

- “I don’t understand the PENDING/ACTIVE rule.”
- “I introduced a bug and need help verifying.”
- “The Sprint Goal is at risk.”
- “Our original plan no longer fits.”

Without honest signals, Scrum loses **inspection and adaptation**.

### 6.5. Quality Pushed to the End

Teams cite many “code complete” tasks while neglecting integration tests, DoD, and reviews. Percentage-complete reports **mask** the gap from code to usable Increment.

### 6.6. Late Feedback, Rising Rework

Faulty business assumptions or API contracts are not raised early for alignment. Discovered late in the Sprint or post-release, the team must rework supposedly finished parts.

**Note:** A good Daily Scrum does not single-handedly cut lead time or defects. It is **one coordination mechanism** needing a clear Product Backlog, sound engineering, decision rights, and user feedback.

## 7. Observable Signals in a Real Daily Scrum

Do not merely ask “are they using the three questions?” Observe **who receives information and what decisions the meeting produces**.

| Signal | Daily Scrum Pulled Toward Reporting | Daily Scrum Serving Self-Management |
| --- | --- | --- |
| **Eye contact / focus** | Everyone faces one moderator | Developers speak to teammates they coordinate with |
| **Opening line** | “Your turn to report, A” | “Where does the Sprint Goal stand?” |
| **Attention target** | Individual tasks and hours spent | PBIs, blockers, review/test, risks to Done |
| **How issues are framed** | “I’m blocked, awaiting orders” | “Who can help and when do we decide?” |
| **Ending** | “Everyone has reported” | “Today’s plan has been adapted” |
| **Board** | Wallpaper or people-tracking tool | Shows real work, WIP, age, and dependencies |
| **DoD** | Absent from discussion | Quality obstacles identified and handled |
| **SM/PO behavior** | Grading, assigning tasks, demanding reports | Supporting transparency, clearing impediments within scope |

### One Quick Post-Meeting Check

Ask a Developer:

> “After Daily Scrum, what changed in our plan toward the Sprint Goal compared to before the meeting?”

Large task reordering is unnecessary every single day; sometimes the current plan still holds. Yet if for consecutive days **nobody knows what the shared plan is**, re-examine meeting quality.

### Do Not Use Checklists to Rank People

These signals inform improving **collaboration mechanisms**, never scoring “Developer A scored 8/10 at Daily Scrum.”

## 8. Separating Legitimate Transparency from Micromanagement

Managers are not wrong to ask whether products meet commitments, face risks, or exceed budgets. The mistake is **using the Daily Scrum as a personal status feed**, stripping Developers of space to make decisions.

### Information Stakeholders Legitimately Need

- Sprint Goal status and risks to achieving it.
- Which Increments truly meet DoD and are usable.
- How feedback reshaped the Product Backlog.
- Dependencies, out-of-scope decisions, or release risks needing support.
- Any threatened security, data, budget, or quality guardrails.
- Conditional forecasts on when value will land.

### Where Should That Information Come From?

| Need | Suitable Channel | Why |
| --- | --- | --- |
| Tracking Sprint Goal | Sprint Backlog/board, dialogue with Scrum Team | Shows shared plan and progress |
| Inspecting Increments & product direction | Sprint Review, Product Backlog | Inspects results and gathers feedback |
| Risks needing immediate decisions | Incident/escalation paths and authorized owners | Doesn’t wait for Daily Scrum or Sprint Review |
| Persistent cross-team dependencies | Dependency/decision logs, owner-to-owner alignment | Establishes owners and decision dates |
| Capacity, cost, and timelines | Contextual forecasts and governance reporting | Avoids equating task count with value |
| Effectiveness of ways of working | Sprint Retrospective, flow/quality metrics | Focuses on systemic improvement |

### Separate Reporting Without Heavy Overhead

A reliable dashboard or concise risk summary often replaces multiple roll-call meetings. Yet **never create parallel paperwork** forcing Developers to re-enter identical data across three tools.

### When Mandatory Governance Reports Exist

Some organizations require contractual, security, or regulatory reporting. Teams should **fulfill them via proper processes**, clarifying owners, required fields, and access rights. That **does not require turning the Daily Scrum into a reporting handover**.

## 9. Who Is Accountable for What When the Daily Scrum Drifts?

### Developers

Developers are **accountable for conducting the Daily Scrum**, inspecting progress toward the Sprint Goal, and adapting the Sprint Backlog. They also need to:

- Be transparent about difficulties, quality, and uncertainties.
- Offer help to move PBIs to Done rather than guarding solo tasks.
- Form an actionable plan for the next work period.
- Adjust work on new facts and engage the Product Owner on scope when needed.

### Scrum Master

The Scrum Master is accountable for helping the Scrum Team and organization understand and apply Scrum effectively. When Daily Scrum becomes reporting, the Scrum Master can:

- Help the team distinguish event purpose from status updates.
- Coach Developers to self-facilitate.
- Help leadership gain transparent reporting through proper channels.
- Help remove impediments beyond Developers’ reach.
- Watch WIP trends, feedback quality, and Retrospectives to drive improvement.

**The Scrum Master is not a mandatory chair** and has no authority to turn the Daily Scrum into task assignment. Nor does the Scrum Master need to hear “everyone’s personal status” to support the team.

### Product Owner

The Product Owner is accountable for maximizing value and managing the Product Backlog effectively. The PO helps Developers by:

- Clarifying the Sprint Goal and value objectives.
- Confirming business rules, backlog order, and scope trade-offs.
- Responding promptly if needs or risks shift.

The PO does not need the Daily Scrum to **assign daily tasks** or quiz every Developer on activities.

### Managers and Stakeholders

Managers can:

- Clarify organizational goals, budgets, and constraints.
- Provide capacity and help clear cross-team dependencies beyond team authority.
- Receive risk updates through appropriate channels.
- Avoid using Daily Scrum remarks to criticize or rank individuals.

If managers want higher predictability, clarify **goals, Definition of Done, flow, and dependencies**, rather than assuming frequent individual check-ins accelerate delivery.

### A Nuanced Case

A PO or Scrum Master may simultaneously serve as a Developer on a small Scrum Team when they **actively work on Sprint Backlog PBIs**. Then they join the Daily Scrum **in their Developer accountability**, without using another title to twist the meeting into reporting.

## 10. Preparing Before Daily Scrum: Data Must Support Decisions

Daily Scrum should not spend 15 minutes **trying to recall every task** because the Sprint Backlog sat stale. Work transparency must be continuous, not reserved for meeting time.

### What Should Be Readily Visible

| Data | Question It Supports |
| --- | --- |
| **Sprint Goal prominently placed** | Why do these PBIs matter? |
| **Current Sprint Backlog** | What plan did Developers pick, and what shifted? |
| **PBI and DoD status** | What is truly Done vs. merely code-complete? |
| **Blocked flag + reason** | Which items await decisions or environments? |
| **PR/review/test/CI** | What cannot integrate or lacks quality yet? |
| **Work Item Age and WIP** | Are items aging, or are too many open at once? |
| **Dependencies and owners** | Who needs help, and what sits outside team control? |
| **Risks to verify** | What could stop the Sprint Goal from being met? |

### The Board Is Not an Individual Trophy Case

Work cards should reflect **true value and quality state**. If a story fails DoD for lacking API authorization tests, never mark it Done just because the controller author committed code.

### States Must Have Explicit Definitions

Example:

~~~text
To Do: Not started per team policy
In Progress: Actively worked on with ownership toward Increment
Review: Change ready for peer inspection
Test/Integration: Verifying against DoD
Blocked: Halted by a specific condition with an assigned owner
Done: Meets current Definition of Done
~~~

If a board uses different state names, that is fine; what matters is **clear, consistent policies**, not having exactly five columns.

### Automated Data Should Aid, Not Replace, Dialogue

CI can flag red pipelines and pull requests can show wait times, yet Developers still need to decide **what matters most for the Sprint Goal** instead of reading log lines aloud.

## 11. A 15-Minute Daily Scrum Structure Focused on the Sprint Goal

The Scrum Guide leaves **structure choice** to Developers. Below is a reference option when a team is being pulled back toward status reporting.

| Sample Window | Question | Expected Output |
| --- | --- | --- |
| **Minutes 0–2** | What is the Sprint Goal, and is it still achievable? | Shared awareness of direction and overall risk |
| **Minutes 2–7** | Which PBI is nearest Done; what blocks review/test/integration? | Prioritize finishing, avoid adding WIP |
| **Minutes 7–11** | What blockers, dependencies, or discoveries impact the plan? | Assigned owners and concrete next steps |
| **Minutes 11–14** | What changes today: pairing, pulling, ordering, verification? | Actionable plan for the coming hours |
| **Minutes 14–15** | Which deep topics move right after the meeting? | Participants and follow-up goals |

This is a **reference allocation**, not a mandatory script. Three Developers might finish in five minutes; a dependency-heavy team might use another board-first flow within 15 minutes.

### Avoid Turning It Into a Deep Technical-Design Session

If an API needs 20 minutes to analyze a race condition, do not keep the whole team listening inside the timebox. Instead:

1. Identify the **Sprint Goal risk**.
2. Pick **collaborators** and follow-up timing.
3. Update the **Sprint Backlog or blocker** clearly.
4. Keep only relevant people after Daily Scrum for deep analysis.

### Do Not Force a “Closing Ritual”

Nobody needs to chant “Scrum!” or recite an individual pledge. A meeting ends well when the team **shares understanding of the plan and support duties**, then returns to delivery.

## 12. Walk the Work Instead of Calling Roll

A frequently helpful technique is **walk the board**: inspect work from closest-to-completion back toward newly started, prioritizing items threatening the Sprint Goal.

### Sample Sprint Board

~~~text
SPRINT GOAL:
ACTIVE learners in linear courses can "Resume Learning" to the right lesson,
with proper authorization and DoD met for the agreed pilot cohort.

DONE:
  ST-01: Next-lesson selection rule (integrated and tested)

TEST / INTEGRATION:
  ST-02: Lesson-access permission API — missing direct PENDING request test

REVIEW:
  ST-03: Completion status UI — PR waiting review 2 days

IN PROGRESS:
  ST-04: Web session progress sync — awaiting conflict resolution rule

TO DO:
  ST-05: Measure share of cohort opening right lesson
~~~

Instead of asking sequentially “who did what yesterday?”, Developers can start:

> “ST-02 blocks a DoD condition and touches access security. Who can pair with our tester today to verify direct requests? ST-03 has sat in review for two days; who can pick that up before opening ST-05?”

### An Effective Work-Inspection Pass

- **Done:** note only what meets standards; skip recapping finished work.
- **Test/Review:** ask what is needed to finish and who can help.
- **In Progress:** check dependencies, risks, and completion outlook.
- **To Do:** pull more only if it serves the Sprint Goal and **real capacity allows**.

This borrows from flow/Kanban thinking. Scrum imposes no mandate to read boards right-to-left.

### When the Board Has Many Cards

No need to read every PBI. Focus on **items threatening the Sprint Goal, stalled long, nearest Done, or carrying immediate dependencies**.

## 13. Focus on the Sprint Goal Rather Than Closing as Many Tasks as Possible

A Sprint may contain multiple PBIs while needing one **unifying Sprint Goal**. If everyone only protects their own tasks, Daily Scrum fails to guide trade-offs under limited capacity.

### Real Trade-Off Example

Mid-Sprint on “Resume Learning,” Developers have three choices today:

1. Start a new button-color story because it finishes easily.
2. Co-review and test the authorization API blocking Done.
3. Prototype an AI recommendation engine for next quarter.

If the **Sprint Goal hinges on the authorization API**, choice 2 likely holds highest value today, even if **individual closed task count** is lower.

### A Sprint Goal Clarifies Decision Order

**Weak Sprint Goal:** “Finish 10 user stories.”

**Value-oriented Sprint Goal:** “Eligible learners can safely and verifiably continue linear courses from the next lesson.”

With the second goal, teams naturally ask **which stories must finish for value**, rather than who has unchecked tasks.

### Sprint Goal Is No License to Drop DoD

If “Resume Learning” opens the next lesson yet PENDING users can access restricted content, the Increment violates safety conditions. Developers must not report “goal achieved” off a UI happy path. **Verify backend permissions, data, and acceptance criteria.**

### What If the Sprint Goal Becomes Unachievable?

Daily Scrum surfaces risks early. Developers collaborate with the Product Owner to **renegotiate Sprint scope** without unilaterally changing shared value. If the Sprint Goal turns obsolete, **the Product Owner has the authority to cancel the Sprint** in Scrum—never a unilateral decision by one Developer or a listening manager.

## 14. Blockers Need Action, Not Just a “Waiting” Note

A logged blocker with no owner becomes **coordination debt**.

### A Useful Blocker Template

~~~text
PBI: ST-04 – Multi-session progress sync
Impact: Cannot verify Done condition for consistent progress
Waiting on: Learning team confirmation of semantics when two devices conflict
Tracker: Developer A
Needed from: Learning rep and Product Owner if business rules change
Next step: Send request/response examples + specific questions
Reply needed by: Before planned integration testing begins
Option within team control: Can we finish the confirmed online-only slice?
Escalation: Via agreed dependency channel if waiting passes deadline
~~~

### Better Questions When Blocked

Beyond “Do you have blockers?”, ask:

- **What exactly is blocked?** A PBI, DoD, Sprint Goal, or minor task?
- **Is the cause verified or guessed?**
- **What can we solve ourselves?**
- **Who holds decision or support authority?**
- **If no answer arrives today, how must the plan adapt?**

### External Blockers Are Not Personal Failures

A Developer cannot unilaterally rewrite another team’s API contract. The tracker’s job is to **clarify the ask, decision-maker, and support milestone**, not promise to fix everything solo.

### Urgent Risks Do Not Wait for Daily Scrum

Discovered an API leaking another learner’s data? Trigger **security/incident procedures immediately**, mitigate within authority, notify proper owners, and verify the fix. Never wait until 08:45 tomorrow to “report a blocker.”

## 15. Protecting Time: 15 Minutes to Coordinate, Deep Dives Afterward

Daily Scrum sometimes drags because people solve detailed engineering issues in front of the entire group. The remedy is not **silencing critical risks**, but separating **coordination decisions** from **in-depth analysis**.

### Example

Developer A: “The API rejects PENDING normally, yet two concurrent requests can trigger a wrong ACTIVE state.”

That is severe. Daily Scrum must quickly clarify:

- Which PBIs are impacted and fail DoD?
- Who will reproduce and inspect transaction design?
- Must merges/rollouts halt or immediate risk response start?
- What updates on the Sprint Backlog?

Then only the relevant people dive into concurrency and integration tests afterward—never turning 15 minutes into all-hands debugging.

### “Parking Lot” Prevents Dropping Follow-Ups

~~~text
POST-DAILY SCRUM FOLLOW-UP

09:05 – A + tester: reproduce PENDING/concurrency API bug
09:20 – B + C: review ST-03 PR
Before 11:00 – D contacts Learning on progress contract
Once results land – update Sprint Backlog and alert PO if scope shifts
~~~

Times are **illustrative**. Follow-ups need **owners and actions**, not a “later” list that fades away.

### Do Not Force Everything to Wait Until After the Meeting

If a hazard requires halting a release immediately, act via emergency channels. The Daily Scrum timebox **never outranks user safety**.

## 16. Before and After Adjusting Daily Scrum Habits

### 16.1. Before: 15 Minutes Reporting to a Lead

~~~text
Manager: Everyone report yesterday's work in turn.
A: I coded the controller, continuing today.
B: I reviewed a PR, starting a new task this afternoon.
Tester: I ran tests, nothing new.
Manager: Who owns yesterday's permission bug?
A: I'm looking into it.
Manager: Finish before Friday. Next person.
...
Manager: Thanks, got everyone's status.
~~~

What this meeting **failed to answer**:

- Does the permission bug block the Sprint Goal?
- Should merges or releases pause or narrow?
- Does the tester need help reproducing?
- With reviews waiting, should WIP drop to help finish?
- Did Developers adapt the Sprint Backlog?

### 16.2. After: Developers Inspect Progress and Self-Coordinate

~~~text
Developer A: Sprint Goal is "Authorized Resume Learning."
             ST-02 isn't Done because PENDING tests remain red.

Tester: I have a direct request reproducing the content leak.
        Today I need A to verify in the service and B to check policy.

Developer B: ST-03 awaits my review. I'll finish that review
             before pulling a new PBI to avoid raising WIP.

Developer C: ST-04 awaits Learning's contract answer.
             I sent two conflict examples and requested a brief sync.

Developer A: So today's plan prioritizes securing permissions,
             reviewing ST-03, and tracking ST-04's contract.
             Let's update blockers; anyone needed for deep dives stay after.
~~~

This is **not a script to act out**. It shows shifting the **conversation’s center from solo reports to shared plans**.

### 16.3. How Outputs Differ

| Before | After |
| --- | --- |
| Everyone answered questions | Team shares prioritized joint action |
| Manager heard a few active tasks | Developers see risks to Sprint Goal |
| Blockers noted yet untouched | Blockers have owners, next steps, reply dates |
| Unclear who helps test/review | Collaborators pair immediately after event |
| DoD stayed outside discussion | Quality drives Done status |

## 17. Realistic Scenario: Daily Scrum Surfaces Needed Sprint Plan Changes

### 17.1. Context

A learning-platform Scrum Team’s Sprint Goal:

> “For learners with ACTIVE enrollment in linear courses, ‘Resume Learning’ opens the right next lesson, enforces API authorization, and meets DoD for pilot-cohort use.”

Seven working days remain in the Sprint. PBIs:

| PBI | Value | Status | Risk |
| --- | --- | --- | --- |
| **ST-01** | Select next lesson from progress | Done | No major known risk |
| **ST-02** | API authorization check before serving content | Test/Integration | Direct PENDING calls still retrieve content |
| **ST-03** | Completion display and navigation UI | Review | PR waiting two days, may change with API |
| **ST-04** | Multi-device progress sync | In Progress | Waiting on conflict contract from Learning |
| **ST-05** | Instrumentation measuring cohort outcomes | To Do | Needs data protection and event definitions |

### 17.2. What Would a Status-Style Daily Scrum Hide?

A says coding is nearly done. B says PR is “over 80%.” Tester says UI tests ran. C says waiting on another team. Without **connecting pieces to the Sprint Goal**, the team might assume the Sprint looks healthy.

In reality:

- ST-02 **cannot be Done** while access control fails.
- ST-03 faces rework if UI assumes incorrect permissions.
- ST-04 consumes WIP without business/contract answers.
- ST-05 remains unstarted, yet outcome instrumentation may need early prep to evaluate the pilot.

### 17.3. Inspecting Against the Sprint Goal

The team discusses three questions:

1. **What blocks a safe Increment?** ST-02 is the priority risk.
2. **What changes today?** Two Developers help reproduce/fix/test ST-02, one reviews ST-03, another follows up ST-04’s contract.
3. **Should the PO confirm a scope trade-off?** If multi-device sync cannot meet DoD in time, PO and Developers discuss a viable value slice preserving Sprint Goal and guardrails—without dropping tests.

### 17.4. Adapting the Sprint Backlog

~~~mermaid
flowchart TD
    A["Daily Scrum: inspect Sprint Goal and DoD"] --> B{"Top risk?"}
    B -->|"Auth API broken"| C["Prioritize reproducing, fixing, testing ST-02"]
    B -->|"PR waiting"| D["Pair reviewer to finish ST-03"]
    B -->|"Contract unclear"| E["Confirm owner, send examples and deadline for ST-04"]
    C --> F["Update Sprint Backlog"]
    D --> F
    E --> F
    F --> G["Track DoD and progress toward Sprint Goal"]
    G --> H{"Scope negotiation needed?"}
    H -->|"Yes"| I["Align with Product Owner, keep guardrails"]
    H -->|"No"| J["Continue adapted plan"]
~~~

### 17.5. Never Use Daily Scrum to Excuse Authorization Bugs

If anyone suggests turning off permission checks for a clean demo, that **violates safety guardrails** in this lesson’s context. Never “drop DoD for the Sprint Goal.” Narrow allowed scope, defer unsafe parts, or follow appropriate risk processes.

### 17.6. What to Inspect Two Days Later?

Not just “how much more did A code?” Check:

- Do executable server tests confirm PENDING rejection?
- Was ST-03 reviewed, integrated, and brought to DoD?
- Did someone confirm ST-04’s contract, or is it still hanging?
- Did WIP fall, or did the team open extra stories to feel busy?
- With integrated changes in place, what still blocks the Sprint Goal?

The Daily Scrum **repeats every working day of the Sprint** precisely to catch shifts and adapt plans early, not just count closed tasks.

## 18. How Work Item Age, WIP, and Kanban Complement the Daily Scrum

You do not need to turn Scrum into pure Kanban to use **flow thinking**. A Scrum Team can bring workflow signals directly into Sprint Backlog inspection.

### Signals Worth Asking About

| Signal | Question in Daily Scrum | Candidate Action |
| --- | --- | --- |
| **High WIP** | Why are many PBIs open while few reach Done? | Curb pulling new work, help finish |
| **Rising Work Item Age** | Which item has gone longest without meaningful progress? | Clarify blockers, reduce dependencies |
| **Large Review queue** | Who can review before opening a new task? | Swarm or prioritize review |
| **Large Test queue** | Are test data/environments/capacity missing? | Pair, automate, or adjust pull |
| **High Blocked time** | Which decisions require people outside the team? | Escalate with owner and deadline |
| **Persistent red CI** | Which Increment is blocked by quality? | Focus on restoring technical feedback |

### WIP Limits Are Not Automatic Formulas

A team might trial limiting Review/Test to two PBIs, yet numbers must match actual flow. There is no “universal optimal WIP for every Scrum Team.” The goal is **reducing split attention and finishing at quality**, never turning WIP into a punitive tool.

### Work Item Age Differs from Cycle Time

- **Work Item Age:** how long an **unfinished** item has been in flow since its defined start point.
- **Cycle time:** duration of a finished item from start point to finish point under policy.

Watching only cycle time of Done stories makes a story stuck 12 days in Review **vanish from dashboards**. Daily Scrum needs visibility into aging work.

### Daily Scrum Need Not Compute Percentiles Daily

Median/P85 cycle time and SLE help trend improvement, yet 15 minutes should not be spent reading complex charts. Bring only **signals relevant to today’s plan** into Daily Scrum; save deeper analysis for Retrospectives or flow workshops.

## 19. DoD, XP, and Technical Feedback Inside Short Meetings

One sign Daily Scrum became status reporting is talking heavily about % code complete while ignoring **Definition of Done**.

### Linking Engineering to the Increment

For the learning-access story:

- **Unit tests** verify pure state and rule logic.
- **API/security integration tests** verify PENDING users cannot fetch content directly.
- **Contract tests** verify compatibility with related services.
- **CI** gives early alerts when changes break behavior.
- **Refactoring/TDD/pairing** improve change safety where risk and cost justify them.

These practices link to XP and continuous quality. Daily Scrum is not for debating every test line, yet it must help Developers **spot when technical feedback invalidates the plan**.

### “Green Unit Tests” Does Not Mean “Done”

An API with passing unit tests can still leak data if request-layer or transaction checks are missing. If DoD requires relevant integration/security tests, the PBI is not Done without them.

### Helpful Technical-Risk Update Format

~~~text
Affected goal:
  Authorized "Resume Learning" Increment.

New evidence:
  API test for direct PENDING request is failing.

Impact:
  ST-02 misses DoD; cohort release is unsafe.

Plan adjustment:
  Two people prioritize reproducing/fixing/testing;
  defer starting PBIs less tied to Sprint Goal.

Dependency:
  Need business confirmation on edge exceptions if rules are ambiguous.
~~~

This is not a verbose log of every test run. It is **just enough information to self-manage and protect value**.

## 20. Daily Scrum for Distributed and Multi-Timezone Teams

Distributed teams struggle with limited overlap hours and async chat. Turning the three questions into a roll-call bot **does not automatically fulfill the Daily Scrum’s purpose**.

### What Must Be Protected

- Developers have a **way to inspect the Sprint Goal and adapt plans together**.
- Sprint Backlog, blockers, and decisions stay updated where the whole team can access them.
- Remote members have a channel to flag risks **before hard-to-reverse choices lock in**.
- Sync schedules do not force one region into chronic out-of-hours work.
- Urgent issues follow separate channels without waiting for Daily Scrum timing.

### Async Can Support, Not Swap Purposes

A short async update before syncing lets everyone read context instead of reciting tasks. However, **merely posting three answers in chat with nobody inspecting or adjusting plans together** is status updating, not proof of fulfilling Scrum’s Daily Scrum purpose.

If using Scrum, **ensure a 15-minute Daily Scrum matching the cadence and purpose in the Scrum Guide**, or state transparently that a different method is used instead of claiming proper Scrum via a bot.

### Practical Coordination Example

~~~text
Before Daily Scrum:
  Developers update the board when work status genuinely shifts.
  Other-timezone members leave clear blockers with impact, owner, and questions.

During Daily Scrum:
  Developers in the sync window inspect the Sprint Goal,
  pick priorities, collaborators, and needed follow-ups.

After Daily Scrum:
  Conclusions are logged on the Sprint Backlog/decision log.
  Members absent for valid constraints catch up and respond.
  Topics needing specialists are tackled in focused breakouts.
~~~

### Do Not Treat Webcams as Proof of Contribution

Someone off-camera may contribute via tests, PR reviews, and unblocking teammates. Never treat online time or message counts as Daily Scrum KPIs. What counts is **transparency, coordination capability, and progress toward goals**.

## 21. When a Manager Demands Individual Reporting in Daily Scrum

This happens often in practice. Simply saying “managers are banned” rarely addresses why they want visibility. **Negotiate purpose and transparent channels.**

### Solution-Focused Conversation Script

~~~text
We understand you need Sprint progress and risk visibility to
make timely decisions.

Daily Scrum is 15 minutes for Developers to inspect the Sprint Goal
and adapt the Sprint Backlog; using it for individual reporting costs us
our chance to coordinate and clear blockers immediately.

Proposal:
  - Sprint Goal, board, DoD, and blockers remain continuously updated.
  - Risks exceeding team authority escalate immediately via our risk channel.
  - We can share a concise summary on an agreed cadence focusing on
    Increments, uncertainties, and support decisions needed.
  - After one or two Sprints, let's check whether visibility feels sufficient.
~~~

### Shifting from “Who Did What” to “Is Work Flowing?”

| Typical Manager Question | Decision-Friendly Version |
| --- | --- |
| “How many tasks did A do yesterday?” | “Which key PBIs moved closer to Done and what remains waiting?” |
| “Is B free?” | “Where do we need added capacity to shrink queues?” |
| “Why isn’t C finished yet?” | “What is raising work item age, and who can help?” |
| “What % of the Sprint is done?” | “How much of the Sprint Goal is backed by DoD Increments?” |
| “Will it definitely finish Friday?” | “What assumptions, dependencies, and risks sit in our forecast?” |

### When the Manager Actually Resolves Real Blockers

If the team needs environment access or budget approval held by a manager, they play a **real supporting role**. Clarify the blocker and concrete ask, either right after Daily Scrum or through an agreed channel. **Clearing impediments differs from making every Developer report to that person.**

## 22. Coaching a Team from Status Meetings to Valuable Daily Scrums

Changing questions for one day rarely suffices if culture and decision rights stay untouched. Trial **one small improvement with a review checkpoint**.

### Two-Sprint Trial Plan

| Step | Action | Evidence or Signal |
| --- | --- | --- |
| **Observe baseline** | Watch a few Daily Scrums to inspect practice, not grade people | How many plan-adjustment decisions emerge? |
| **Clarify Sprint Goal** | Display Goal and DoD prominently on board | Developers articulate the goal and risks |
| **Update Sprint Backlog continuously** | Flag blocked items and true review/test state | Less verbal reading of info already on board |
| **Trial walk-the-board** | Focus on near-Done PBIs and top risks | Collaborators step up and waits drop |
| **Split follow-ups** | Deep technical topics move after 15 minutes | Context preserved, timebox stays useful |
| **Align with management** | Establish suitable risk/Increment channels | Transparency improves without hijacking Daily Scrum |
| **Inspect in Retrospective** | Ask if Developers self-manage and help each other better | Decide to keep, tune, or stop trial |

### Do Not Set a KPI “Three Decisions Per Daily Scrum”

Some days the Sprint runs smoothly and needs no major changes. Forcing a quota of actions creates **fake actions**. What matters is **maintaining the capacity to inspect and adapt whenever facts call for it**.

### A Useful Retrospective Question

> “Over the last two Sprints, which impediment did Daily Scrum help us spot and solve early? Which issues repeated in reports without ever triggering a decision?”

This teaches from real behavior far better than asking “do you like the new meeting format?”

### Acknowledge Constructive Leadership Behavior

If a manager removes an unneeded approval gate, grants a test environment, or backs a cross-team API owner, document the outcome. Successful change is not just **Developers talking differently**, but the organization genuinely lowering friction.

## 23. Measuring Whether Daily Scrum Helps Delivery

Effectiveness cannot be proven from meeting duration or one-week satisfaction scores. Pick **a few signals reflecting goals and outcomes**, avoiding turning observation into personal surveillance.

### Three Evidence Categories

| Category | Suggested Tracking | Limitations |
| --- | --- | --- |
| **Meeting practice** | Do Developers start from Sprint Goal? Are action plans and blocker owners clear? | Avoid rigid grading or counting utterances |
| **Flow & coordination** | Work Item Age, WIP, review/test wait times, persistent blockers | Many factors outside Daily Scrum also affect these |
| **Outcomes & quality** | PBIs meeting DoD, Increments, Sprint Goal, regressions, auth/data | Affected by scope, incidents, and shifting demand |

### Illustrative Numeric Example

Suppose before the trial, a team measured review wait from PR **Ready for Review** to first actionable feedback across **20 standard PRs**:

~~~text
Before trial:
  Median review wait = 2.0 calendar days
  PRs in sample      = 20

After walk-the-board + review swarming:
  Median review wait = 1.2 calendar days
  PRs in sample      = 18

Median difference   = 2.0 - 1.2 = 0.8 days
Relative reduction  = 0.8 / 2.0 × 100% = 40%
~~~

This data is **purely hypothetical**. It hints queues may have shrunk, yet **does not prove** Daily Scrum caused the entire drop: PR sizes, incident rates, reviewer count, and complexity may have changed.

### Do Not Measure Only Finished PRs

Check PRs still lacking feedback and **their ages**. If post-trial only easy PRs get fast reviews while hard ones wait longer, completed-PR medians create false optimism.

### Important Guardrails

- No increase in security/authorization defects.
- No diluting DoD or skipping integration tests to raise Done count.
- No shifting waits from Review into Test/Release.
- No pressuring out-of-hours presence for prettier numbers.
- No using Daily Scrum data to grade individual performance.

### What Can Be Concluded?

An accurate statement: **“After clarifying the Sprint Goal and prioritizing reviews in Daily Scrum, observed review wait fell; we will keep monitoring side effects and comparable conditions before attributing the change to one cause.”**

## 24. Daily Scrum Works Alongside Other Scrum Events, Not Instead of Them

A misunderstanding feeding status reporting is trying to pack **every governance and product concern** into the Daily Scrum.

### Sprint Planning

The Scrum Team defines **why the Sprint is valuable**, suitable PBIs, and an initial plan. If the Sprint Goal is vague, Daily Scrum lacks an anchor; fixing it solely at daily meetings will not suffice.

### Daily Scrum

Developers inspect progress toward the Sprint Goal and adapt the Sprint Backlog, producing a fit action plan for the next day.

### Sprint Review

The Scrum Team and stakeholders inspect **Sprint outcomes**, environment conditions, and important shifts, deciding next adaptations together. It is not an approval gate validating non-DoD Increments.

### Sprint Retrospective

The Scrum Team inspects practices, people, collaboration, processes, tools, and quality to **plan effectiveness improvements**. If Daily Scrum feels like roll call, Retrospective should uncover what drives that habit and pick one owned small change.

### Product Backlog and Product Goal

The Product Owner keeps value focus. When Developers discover the Sprint Backlog must change from new facts, **engage the Product Owner whenever product scope or priority is affected**; never turn Daily Scrum into reprioritizing the whole Product Backlog for an outside requester.

### Events Do Not Replace Daily Work

Developers collaborate, pair, debug, review code, and adjust plans outside Daily Scrum. **Scrum does not restrict helping each other to 15 minutes a day.**

## 25. Common Anti-Patterns and Fixes

| Anti-Pattern | Harm | Change to Trial |
| --- | --- | --- |
| **Scrum Master calls names and logs individual tasks** | Meeting depends on one person, no self-management | Developers look at Sprint Goal and board themselves |
| **Manager demands daily individual reports** | Turns attention upward, creates pressure | Provide transparency via Sprint Backlog and risk reports |
| **Reading three questions as a mandatory script** | Monologues, few decisions | Add Sprint Goal and shared-plan questions |
| **No clear Sprint Goal** | Everyone optimizes solo tasks | Craft clear Goal in Planning and keep it visible |
| **Everyone just says “no blockers”** | Flow-level blockers stay hidden | Inspect aging PBIs, review/test queues, dependencies |
| **Daily Scrum runs 45 minutes to debug** | Wastes full team’s time, breaks timebox | Pick follow-up collaborators, deep-dive separately |
| **Recurring blockers go unaddressed** | Meeting logs waiting without adapting | Assign owners, deadlines, escalation |
| **Story marked Done at code complete** | Hides quality, unusable Increment | Check DoD and required test layers |
| **Reporting gut-feel “80% done”** | Conceals remaining risk | Inspect acceptance criteria and real Done |
| **Opening more work so everyone stays busy** | Rising WIP, long lead time | Prioritize finishing before starting |
| **PO assigns tasks during Daily Scrum** | Misaligned accountability, lower self-management | PO clarifies goals/order; Developers choose how |
| **Stakeholder alters scope directly in meeting** | Disrupts Sprint Goal and plan | Route through Product Backlog/PO and Sprint Goal |
| **SM must attend for meeting to happen** | Facilitator dependency | Developers own the event; SM supports as needed |
| **Banning non-Developers from speaking ever** | Risks missing vital facts | Keep event serving Developers, coordinate in context |
| **Measuring only meeting duration** | Short yet useless meetings | Inspect plans, blockers, flow, and quality |
| **Measuring only post-meeting action count** | Generates performative actions | Observe real problems resolved |
| **Turning Daily Scrum into performance appraisal** | People hide flaws and report rosy numbers | Separate reporting/evaluation from inspect–adapt |
| **Calling a 3-question bot full Scrum** | Lacks shared inspection and adaptation | Use async as supplement, preserve Scrum intent |
| **Waiting for Daily Scrum to report severe bugs** | Slows user protection | Trigger incident/security workflow immediately |
| **Never recording post-meeting decisions** | Absentees miss context, blockers repeat | Keep Sprint Backlog/decision log updated concisely |
| **Dropping quality guardrails to hit Sprint Goal** | Broken permissions, bad data, high rework | Protect DoD, negotiate safe scope |
| **Regular meetings on an unordered backlog** | Daily Scrum cannot fix product confusion | PO clarifies Product Goal and backlog order |

## 26. Practice Exercise: Turning a Status Daily Scrum Into Inspect-and-Adapt

### 26.1. Context

A Scrum Team has seven Developers, one Product Owner, and one Scrum Master. Sprint Goal:

> “Eligible learners in linear courses can use ‘Resume Learning’ to open the right lesson, including completed-course cases, and cannot open lessons while pending approval.”

In today’s Daily Scrum:

1. Developer A says “controller is 90% done,” yet direct access-permission tests remain unwritten.
2. Developer B has a PR waiting in Review for three days, yet wants to start a new story.
3. Tester C discovered PENDING users can fetch lesson content via the API.
4. Developer D waits on the Learning team to confirm progress-update semantics.
5. The Product Owner wants to insert an AI course-recommendation feature into the Sprint immediately.
6. A manager joins demanding everyone report finished task counts and commit to completion dates.
7. The Scrum Master plans to spend all 15 minutes calling each person in turn.

### 26.2. Tasks

1. Identify **at least five signs** the meeting risks drifting off-purpose.
2. Explain **who the Daily Scrum is for** and who owns facilitating it.
3. Write **two opening questions** focused on the Sprint Goal instead of roll call.
4. Order the top three issues to clarify inside 15 minutes, with rationale.
5. Propose an **action plan for the next day** with collaborators and follow-ups.
6. For the PENDING bug, identify the **urgent handling path** and non-negotiable condition.
7. Should B open a new story while the PR waits three days; what else do you need to check?
8. When the PO proposes AI mid-Sprint, how should Developers respond and collaborate?
9. Propose how to satisfy the manager’s need for transparency **without turning Daily Scrum into reporting**.
10. Write a short sample Daily Scrum exchange **staying within the 15-minute purpose**.
11. Select **two flow/quality metrics** to verify whether improvements help.
12. If after two Sprints the meeting is shorter yet still produces zero unblocking actions, what would you adjust?

### 26.3. Reference Answers – Diagnosis

**Risk signs:** reporting controller % without DoD; stale PR unprioritized; permission test risk not framed as a Sprint Goal blocker; dependency lacks escalation; PO risking Sprint focus; manager demanding individual status; SM planning full-time roll call.

**Purpose and ownership:** Developers inspect progress toward the Sprint Goal and adapt the Sprint Backlog. Scrum Master supports Scrum understanding and effectiveness, not serving as mandatory chair or status receiver. PO engages to clarify value and scope as needed, not assign tasks in Daily Scrum.

**Two opening questions:**

> “Our Sprint Goal is authorized Resume Learning. Which PBIs currently block us from a DoD-compliant Increment?”
>
> “What new facts from tests, reviews, or dependencies require adapting today’s plan?”

### 26.4. Reference Answers – Prioritization

1. **API leaking content to PENDING:** access-security risk, requires policy-compliant immediate response upon discovery and DoD protection.
2. **Three-day PR in Review:** potential bottleneck preventing a PBI reaching Done; ask who can help and why it waits.
3. **Learning contract dependency:** log clear questions, contact owner, and response deadline; check impact on Sprint Goal.

This is a reference order. If unauthorized access affects production right now, **mitigation takes immediate priority** without waiting for the 15-minute slot.

**Do not automatically pull a new story** while Review is jammed. B must inspect which critical PBI the PR serves, review/test capacity, real WIP, and Sprint Goal needs. If valid grounds exist to start new work, decide transparently; WIP limits are not blind rules.

### 26.5. Reference Answers – Plan

~~~text
Goal: Authorized "Resume Learning" meeting DoD

Upon discovery:
  - Tester C and Developer A pair to reproduce PENDING API call.
  - Trigger security/incident process if live impact risk exists.
  - Never mark story Done or release while permission checks fail.

During the day:
  - Developer B prioritizes reviewing the waiting PR with a qualified peer.
  - Developer D sends contract examples to Learning with a reply milestone.
  - Team updates Sprint Backlog, blocked flags, and plan.

After Daily Scrum:
  - A + C analyze technical root cause and add integration tests.
  - PO and Developers discuss the AI proposal separately regarding
    impact on Sprint Goal and Product Backlog.
  - External supporters notified via escalation channel.
~~~

### 26.6. Reference Answers – Transparency and Measurement

**For the manager:** share the Sprint Goal, DoD-compliant Increments, true board state, out-of-team blockers, conditional forecasts, and release risks. If formal reporting is required, establish an appropriate channel—**never force Developers to recite tasks in Daily Scrum**.

**Candidate metrics:** median/P85 Review wait time (with clear boundary rules), Work Item Age of open PBIs, authorization defects across appropriate environments, and DoD-compliant PBI rate. Never infer causality from one number; watch WIP and guardrails too.

**If short meetings still fail to clear blockers:** inspect Sprint Goal clarity, board honesty, Developers’ authority to adjust, who resolves external dependencies, and lingering micromanagement. Try **walk-the-board and blocker owners**, then inspect in Retrospective. Shortening meetings **is not the end goal**.

### 26.7. Sample Improved Dialogue

~~~text
Developer A: Sprint Goal is threatened because PENDING API fails DoD.
Tester C: I have a test reproducing the direct request. A, let's tackle this now.
Developer B: I'll prioritize the PR in Review and hold opening new stories.
Developer D: I'm reaching out to Learning on the contract with a reply deadline.
Developer A: Updating Sprint Backlog with these actions.
             Anyone needed for deep analysis stays after Daily Scrum.
~~~

The short exchange works because **it changes the plan**, not because of polished phrasing or three scripted questions.

## 27. Ready-to-Use Developer Guide Template

A team stuck in reporting habits can place this guide beside the Sprint Backlog and refine it over Sprints.

~~~text
DAILY SCRUM – STARTER GUIDE (15 minutes max)

1. What is the Sprint Goal? Are we moving closer to or further from it?
2. Which PBI is nearest Done? What help is needed to finish meeting DoD?
3. Are there new risks from tests, reviews, CI, data, or users?
4. Which work item is blocked or oldest? Who can help immediately?
5. What should we stop, start, pair on, or reorder today?
6. Which deep topics need post-meeting follow-up with the right people?

DONE WHEN:
  - Developers understand the actionable plan for the next working day.
  - Sprint Backlog and blockers match reality.
  - Urgent issues move immediately to proper channels.
  - No task is called Done before meeting DoD.

NOT USED FOR:
  - Grading individual productivity.
  - Asking managers for hourly task orders.
  - Debugging every detail in front of the entire group.
  - Replacing Sprint Planning, Review, Retrospective, or incident response.
~~~

### Many Ways to Start

One day a team may ask **“What risks our Sprint Goal?”** Another day they open the board and inspect PBIs waiting in review. A small team may use the three questions if it still yields a shared plan. **Structure must serve purpose, never become a new ritual.**

## 28. Checklist: Is Daily Scrum Still Inspect-and-Adapt or Has It Become Reporting?

- [ ] Is the Sprint Goal referenced when **making decisions**, not just hung as a slogan?
- [ ] Do Developers genuinely **own the Daily Scrum** and how it runs?
- [ ] Do people talk to each other about shared work rather than answering one manager?
- [ ] Is the main question **what must change in the plan** to meet the Sprint Goal?
- [ ] Does Daily Scrum stay within its **15-minute timebox**, without padding to hit 15 minutes?
- [ ] Are the traditional three questions treated as **one option**, not a mechanical mandate?
- [ ] Are near-Done PBIs, reviews/tests, CI, and real dependencies visible?
- [ ] Are stories missing DoD **never reported Done** merely because coding finished?
- [ ] Do blockers carry clear impact, owner, next step, and response deadline?
- [ ] Are deep technical discussions **moved after the event** with the right people?
- [ ] Are severe security/data risks **escalated immediately**, never held for Daily Scrum?
- [ ] Do Developers have authority to self-coordinate, reorder, and adapt the Sprint Backlog within bounds?
- [ ] When scope affects goals or Product Backlog, is the Product Owner engaged properly?
- [ ] Does the Scrum Master support Scrum effectiveness instead of turning Daily Scrum into roll call?
- [ ] Do managers have **appropriate transparency channels** without distorting the event?
- [ ] Are remarks or task counts kept out of **individual productivity evaluations**?
- [ ] Do remote members have equal access to information and effective feedback paths?
- [ ] Are webcams, message counts, and online hours avoided as proxies for contribution?
- [ ] Are Work Item Age and WIP checked when items stall or too many sit open?
- [ ] Is **finishing value** prioritized over opening new tasks just to look busy?
- [ ] When CI/tests fail, does the plan adjust to **protect quality and permissions**?
- [ ] Does Daily Scrum surface Sprint Goal drift **well before Sprint end**?
- [ ] Does Sprint Review inspect Increments and feedback rather than becoming another status report?
- [ ] Does Retrospective inspect whether improvement actions **were executed and had real effect**?
- [ ] Are flow/outcome/quality tracked without pressuring teams to game metrics?
- [ ] When Daily Scrum stops helping, can the team **try another format and evaluate with evidence**?

**Remember:** The Daily Scrum **is not an individual status-report meeting for managers**. It is a short event for **Developers to inspect progress toward the Sprint Goal and adapt the Sprint Backlog**, creating an actionable plan for the next working day. The three questions, Kanban boards, status reports, and remote tools are only media. Only when a team centers on **DoD-compliant Increments, collaborative unblocking, lower WIP, early technical feedback, and shared goals** does the Daily Scrum uphold Agile values: transparency, learning, incremental value delivery, and continuous improvement.
