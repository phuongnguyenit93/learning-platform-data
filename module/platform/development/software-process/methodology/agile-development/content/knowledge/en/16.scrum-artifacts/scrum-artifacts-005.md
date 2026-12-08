# Updating the Sprint Backlog During Learning and Execution

During Sprint Planning, the Scrum Team agrees on a Sprint Goal and Developers select Product Backlog Items (PBIs) they can complete, then create a plan to build the Increment. Yet on day one of execution, the team may discover an unclear business rule, an API behaving differently than assumed, or that users actually need a simpler flow. If the Sprint Backlog is treated as a plan that cannot be changed, Developers are forced to choose between following an obsolete plan and hiding problems. Both run counter to the Agile mindset.

**The Sprint Backlog is a living plan, continuously updated by Developers as they learn new things**, to move toward the **Sprint Goal** while ensuring the Increment meets the **Definition of Done**. Updating does not mean changing the goal on a whim or absorbing every incoming request. Teams must distinguish which parts of the plan can adapt, who decides, what evidence triggers changes, and how to maintain transparency with the Product Owner, Scrum Master, and stakeholders.

This lesson belongs to the **Scrum Artifacts** chapter of the **AGILE_DEVELOPMENT** module. It puts Agile values into concrete practice: early feedback, incremental delivery, collaborating to clarify user stories and backlogs, combining Scrum with Kanban flow management and XP quality techniques, and continuously improving based on results.

## 1. Learning Outcomes

After this lesson, you can:

1. State the three **Why – What – How** components of the Sprint Backlog and the role of the Sprint Goal.
2. Distinguish changes to the **execution plan**, **PBI details/scope**, and **Sprint Goal**.
3. Explain how Developers update the Sprint Backlog, when to consult the Product Owner, and how the Scrum Master supports.
4. Recognize new information from testing, integration, users, dependencies, or operations, and turn it into inspectable decisions.
5. Update plans in ways that protect the Sprint Goal, Definition of Done, and ability to release valuable Increments.
6. Use work boards, WIP, work item age, cycle time, and technical feedback to spot blocked work without turning Scrum into individual surveillance.
7. Practice handling mid-Sprint surprises and communicating changes transparently and responsibly.

## 2. What Is the Sprint Backlog Really?

According to the *2020 Scrum Guide*, the Sprint Backlog is composed of three parts:

| Component | Question Answered | Example with "Resume Learning" Feature |
| --- | --- | --- |
| **Sprint Goal — Why** | Why is this Sprint valuable? | Logged-in learners can safely reopen the exact lesson they were taking from the course page |
| **Selected PBIs — What** | What capabilities does the Scrum Team expect to create? | PBI for resume-learning flow, no-progress case, and related behavior tracking if selected |
| **Actionable plan — How** | How will Developers create an Increment meeting Done? | Verify rules, build UI–API–data slice, integrate, test authorization, observe errors |

The Sprint Backlog is **a plan by and for the Developers**, presenting a highly visible, real-time picture of the work they plan to accomplish during the Sprint to achieve the Sprint Goal. Detail must be **sufficient to inspect progress at the Daily Scrum**, without mandating a specific tool or board template.

### Three Artifacts and Three Commitments in Scrum

| Scrum Artifact | Related Commitment | Accountability to Remember |
| --- | --- | --- |
| **Product Backlog** | **Product Goal** | Product Owner is accountable for effective Product Backlog management and maximizing value |
| **Sprint Backlog** | **Sprint Goal** | Developers create and adapt the plan, working with the Scrum Team toward the Sprint Goal |
| **Increment** | **Definition of Done** | Developers are accountable for creating a usable Increment meeting quality standards |

**The Sprint Backlog is not a shrunk-down, frozen Product Backlog.** The Product Backlog is an ordered list of what is needed to improve the product; the Sprint Backlog contains selected PBIs **plus** the Sprint Goal and execution plan maintained by Developers. The Increment is the Done product outcome; a board full of "done" task cards does not itself prove an Increment exists.

### What Is Stable, and What Can Change?

- **Sprint Goal** is the commitment guiding the Sprint. No changes are made that would endanger the Sprint Goal.
- **Detailed scope** may be clarified and renegotiated between Developers and the Product Owner as more is learned.
- **The How plan** is frequently modified by Developers during the Sprint as work progresses and new insights arise.
- **Quality does not decrease** during the Sprint to chase schedules or Done PBI counts.

Key point: **plan adaptability does not erase accountability for the goal and quality standards**.

## 3. Lifecycle of the Sprint Backlog

The Sprint Backlog takes shape in Sprint Planning, yet **learning does not stop** when that meeting ends.

~~~mermaid
flowchart TD
    A["Sprint Planning<br/>Sprint Goal + PBIs + plan"] --> B["Developers execute value slice"]
    B --> C["Receive new info<br/>from code, tests, users, dependencies"]
    C --> D["Inspect progress toward Sprint Goal<br/>and Done conditions"]
    D --> E{"What needs adjusting?"}
    E -->|Change execution method| F["Developers update How,<br/>tasks, pairing, and order"]
    E -->|Change/clarify scope| G["Developers talk with Product Owner<br/>to clarify or negotiate"]
    E -->|No significant change| H["Continue current plan"]
    F --> I["Update Sprint Backlog<br/>showing status and rationale"]
    G --> I
    H --> B
    I --> B
    B --> J["Increment meets Definition of Done"]
    J --> K["Sprint Review, feedback,<br/>and Product Backlog adapts further"]
~~~

The diagram illustrates activities that **can interleave**, not a rigid approval workflow forcing every change to wait for the Daily Scrum. When a critical defect or learning opportunity arises, the team can coordinate right away.

| Moment | What Should the Sprint Backlog Reflect? |
| --- | --- |
| **After Sprint Planning** | Sprint Goal, selected PBIs, plan sufficient to start, key risks and dependencies |
| **During development** | Tasks added or finished, coordination shifts, impediments, and next steps |
| **Upon learning domain rules** | Clarified acceptance criteria, potential PBI scope adjustment discussed with Product Owner |
| **During testing/integration** | Defects, remediation work needed for Done, sequence changes, forecast impact |
| **Upon product feedback** | Information affecting solution or priority; items linked to Sprint Goal handled appropriately, other ideas sent to Product Backlog |
| **Near Sprint end** | Truly Done parts, remaining risks, completable scope, and honest communication about undone parts |

**Transparency** requires updates to reflect real status. You do not need to log every keystroke, yet changes affecting the plan, Sprint Goal feasibility, and quality must remain visible to the team.

## 4. Types of New Information That Prompt Plan Adaptation

Not every change carries the same consequences. New information can be grouped by source and response.

| Signal | Example | Question the Team Must Answer | Typical Update |
| --- | --- | --- | --- |
| **Clarifying user behavior** | "Resume" must open the saved lesson, not just the course | Does original PBI scope reflect the true need? | Add examples/acceptance criteria, clarify with Product Owner |
| **Business rule** | Expired lessons must not open even if progress exists | Is this rule mandatory now or a future variant? | Update test plan, potentially negotiate PBI |
| **Technical risk** | Two active sessions can overwrite progress incorrectly | Is the current slice safe to ship? | Prioritize verification, fix design, add quality tasks |
| **Dependency** | Test environment lacks access permissions | What can reduce waiting time? | Log blocker, coordinate with owner, reorder tasks |
| **Actual capacity** | One Developer has to support an incident | How far is the Sprint Goal affected? | Developers adjust coordination and forecast; discuss scope if needed |
| **User feedback** | Learners cannot spot the button on mobile | Does this alter assumptions of the current flow? | Adjust design if aligned with goal; send other ideas to Product Backlog |
| **Market/organizational info** | New important request arrives with unclear urgency | Does it relate to the Sprint Goal or belong later? | Product Owner evaluates Product Backlog; adjust Sprint only if appropriate |
| **Workflow metrics** | Multiple items stuck in review/testing | Is a bottleneck harming ability to reach Done? | Lower WIP, focus on finishing, change coordination plan |

### "Learning" Is Not Just New Requests

Developers learn from failing tests, performance measurements, reading logs, code reviews, and observing users. The Product Owner learns about value and priority. The Scrum Master and Scrum Team learn how to collaborate better. The Sprint Backlog should translate Sprint-relevant insights into **clear actions**.

If new information does not affect the current goal, scope, or execution, the plan need not change. For instance, an idea for a future feature is captured in the Product Backlog rather than spawning tasks in the Sprint Backlog.

## 5. Who Updates and Who Needs to Be Involved in Decisions?

In Scrum, self-management is paired with accountability for transparency:

| Role | Responsibility During Adaptation | Examples |
| --- | --- | --- |
| **Developers** | Self-organize execution and update Sprint Backlog as they learn; accountable for Increment quality | Reorder integration, add tasks, pair on bugs, revise test plan |
| **Product Owner** | Maximize value and manage Product Backlog; collaborate with Developers when clarifying/negotiating Sprint scope | Clarify rules, weigh value between two PBIs, evaluate new requests |
| **Scrum Master** | Support effective Scrum adoption and help resolve impediments and transparency gaps | Help team distinguish Sprint Goal from task list, improve collaboration |
| **Invited stakeholders & specialists** | Supply information on users, safety, operations, or dependencies | Explain data policy or feedback from learner groups |

**Developers do not need Product Owner approval for every technical task.** Developers can change the How whenever needed. Yet modifying selected PBIs in ways that alter value, scope, or key priority order must be **clarified and negotiated with the Product Owner**.

Per the Scrum Guide, **no one else tells Developers how to turn Product Backlog Items into Increments**. That does not mean they can ignore organizational rules, security standards, or obligations to customers.

### A Proper Decision-Rights Scenario

Developers notice an API call is slow and decide to add tested caching with proper expiration: that is normally a **How** adjustment. If they want to drop the "Resume Learning" flow altogether to build reminder emails instead, that is no longer a routine technical change; it requires talking with the Product Owner and checking whether the choice still serves the Sprint Goal.

### Does the Scrum Master "Manage the Sprint Backlog"?

The Scrum Master ensures events and interactions work effectively, yet **does not own the task list to assign work**. If the board goes stale, the Scrum Master can ask questions helping Developers restore clarity and habits—never turn board updates into status reporting to a coordinator.

## 6. Protecting the Sprint Goal When Updating the Plan

The Sprint Goal is the **single objective of the Sprint**, creating focus and coherence. It enables flexibility in concrete tasks because as the team understands the problem better, they may find cheaper or safer ways to achieve the same result.

Example Sprint Goal:

> "Logged-in learners with active access can reopen their exact in-progress lesson from the course page on the same device, with personal progress protected."

The team learns the button's current placement is confusing. Changing the label and position, adding usability tests, or fixing progress lookup can **support the Sprint Goal**. Conversely, dropping this flow to build unvalidated notification emails typically **no longer fits** the Sprint objective.

### Three Questions to Stay Aligned

1. **Why change?** What new evidence, risk, or rule makes the old plan no longer sound?
2. **Does it still serve the Sprint Goal?** Will users still get the behavior or value the Scrum Team is pursuing?
3. **Is quality protected?** Will the final Increment meet the Definition of Done, avoid hiding bugs, and respect safety bounds?

| Proposed Change | Assessment | Handling |
| --- | --- | --- |
| Redesign "Resume Learning" button for discoverability | Usually preserves the goal | Developers adjust How and validate with UX/domain insight if needed |
| Add tests preventing exposure of others' progress data | Protects mandatory quality | Add to plan immediately; never defer because it "adds no feature" |
| Defer guidance for completed lessons, keep in-progress flow | May narrow advanced scope | Developers clarify/negotiate with Product Owner, check Goal and Done |
| Add full content recommendation engine mid-Sprint | Risks losing focus, does not serve Goal directly | Add to Product Backlog for Product Owner prioritization |
| Skip authentication to hit deadline | Lowers quality and introduces security risk | Must not be done |
| Rewrite entire Sprint Goal to match completed tasks | Not normal updating | If Sprint Goal is truly obsolete, Product Owner considers Sprint cancellation |

### The Sprint Goal Is Not a Slogan to Force Compliance at All Costs

If the Sprint Goal becomes unachievable at required quality, the team must surface risks transparently, explore reasonable scope options, and adjust forecasts. **Never pressure Developers into calling undone work complete** just to report a green goal. A clear goal enables responsible trade-offs, not a license to ignore reality.

## 7. Distinguishing How Updates from What Negotiations

These two change types are often conflated, causing friction over decision authority.

### 7.1. How Changes: Developers Act Proactively

Examples:

- Switching from building UI before API to building an early end-to-end slice.
- Two Developers pairing on an integration bug instead of continuing separate tasks.
- Adding tasks to test invalid legacy progress states.
- Reordering work to unblock an API holding up other parts.
- Automating a test, adding necessary logging, or refactoring to curb regression bugs.
- Removing a technical step no longer needed after choosing a simpler design.

These adjustments should appear in the Sprint Backlog when they affect the execution plan, without requiring a redo of Sprint Planning. Developers must still honor the Definition of Done and applicable product/organizational constraints.

### 7.2. Clarifying or Negotiating What: Developers Talk with the Product Owner

Examples:

- Splitting "sync across all devices" into a "single-device" slice first if it still fits the Sprint Goal and desired value.
- Discovering a mandatory business rule that enlarges a PBI and requires adjusting selected PBIs.
- Dropping an unneeded variant to preserve capacity for core behavior.
- Adding a genuinely essential PBI needed to build a usable Increment and meet the goal.
- Removing an idea that lost value from Sprint scope and updating the Product Backlog properly.

The Scrum Guide has no rule saying "every PBI tweak requires a one-hour meeting" or "requires a separate change request." What matters is **direct, evidence-based conversation preserving the Sprint Goal and transparency**.

### 7.3. Never Use "We Learned Something New" to Excuse Scope Creep

New discoveries can be important, yet adding any PBI into a Sprint consumes capacity. Ask:

1. Is this a **mandatory rule** for the selected part to work correctly, or an **optional extension**?
2. If added, what work must be removed or adjusted so the Sprint Goal is not harmed?
3. Do the Product Owner and Developers share the same view of value, risks, and limits?
4. Can this need go into the Product Backlog for a later Sprint instead of entering now?

Changing forecasts is not irresponsibility; **ignoring the cost of change and hiding new scope** destroys predictability.

## 8. Daily Scrum: Where Developers Inspect Progress and Adapt the Sprint Backlog

The **Daily Scrum** is a **15-minute event for Developers** to inspect progress toward the Sprint Goal and adapt the Sprint Backlog as necessary. The team chooses its own structure, as long as it focuses on the goal and yields an actionable plan for the next day of work.

One way to frame the discussion:

> "Where does the Sprint Goal stand today? What blocks our ability to create a Done Increment? What order, pairing, or scope clarifications do we need before our next inspection?"

### Example Daily Scrum Without Becoming Individual Status Reporting

**State before Daily Scrum:**

- Two Developers are building UI screens while the progress-saving API lacks a stable contract.
- The authorization test task is blocked for lack of test accounts.
- One item has sat in Doing for six days with no end-to-end flow.

**The inspection:**

> Developer A: "If we keep building two separate screens, we won't have a usable flow this week. I suggest Developer B and I finish the API contract and get one path working first."  
> Developer B: "Agreed. I'll pause the second UI branch to pair on integration."  
> Developer C: "Authorization tests need test accounts. I'll coordinate with the right owners for scoped credentials and safe test data."  
> Developers: "Update tasks, flag the blocker, and check back at end of day."

**After Daily Scrum:** the Sprint Backlog reflects the reordered work, pairing, blockers, and unblocking conditions. Those needing deeper technical discussion meet **after** the event rather than holding the whole group past the timebox.

Daily Scrum is a formal opportunity, yet **Developers can adapt their plan anytime during the day when new information arises**. Scrum does not require waiting until tomorrow's meeting to fix an urgent issue.

## 9. How to Represent an Adaptable Sprint Backlog

There is no mandatory format: physical boards, digital boards, documents, or work-tracking tools all work. Still, a useful representation shows **the goal, selected work, true status, dependencies, and next steps**.

### Example Sprint Backlog After Planning

~~~text
SPRINT GOAL (Why)
  Eligible learners can reopen their exact in-progress lesson
  from the course page on the same device.

SELECTED PBIs (What)
  PBI-21: "Resume learning" flow for unfinished lessons
  PBI-22: State when no progress exists (if selected at Planning)

PLAN (How) — Maintained by Developers
  [ ] Clarify lesson-resume and authorization rules
  [ ] Verify progress data contract
  [ ] Build early runnable UI + API slice
  [ ] Test valid account access and invalid data
  [ ] Run integration tests and Definition of Done check
  [ ] Prepare safe observability for resume behavior

RISKS / BLOCKERS
  Risk of updates from another device; waiting on test environment.
~~~

### Example of the Same Sprint Backlog After Learning More

~~~text
SPRINT GOAL (Why) — UNCHANGED
  Eligible learners can reopen their exact in-progress lesson
  from the course page on the same device.

SELECTED PBIs (What)
  PBI-21: "Resume learning" flow [in progress]
  PBI-22: Discuss with Product Owner to clarify scope
          as legacy data bug impacts Goal

PLAN (How) — ADAPTED
  [x] Clarify core rules and authorization
  [x] Verify data contract
  [ ] Developers pair to handle invalid legacy progress [prioritized]
  [ ] Complete end-to-end UI + API flow
  [ ] Test authorization and legacy data defects [added]
  [ ] Integration tests, Definition of Done, and error observability

RISKS / BLOCKERS
  Test data access [unblocked];
  legacy progress bug [owner and verification plan assigned].
~~~

**Note:** Both examples are simulations. If PBI-22 is genuinely removed from the Sprint or swapped for another PBI, that scope change must be negotiated with the Product Owner and reflected consistently in both the Sprint Backlog and Product Backlog. Saying "will review" is not yet a decision to drop a PBI.

### Minimal Useful Columns/Fields Table

| Field | What Question Does It Answer? | Tip |
| --- | --- | --- |
| Sprint Goal | Which goal guides every decision? | Keep it visible, never buried in docs |
| PBI / desired outcome | Which value flow was selected? | Link to acceptance criteria and Product Backlog |
| Execution tasks | What will Developers do next to reach Done? | Add/remove/split/merge freely as learning grows |
| Status | Started, waiting, or Done? | Use statuses reflecting truth |
| Blockers/dependencies | What prevents completion? | State needed action and who can help |
| Quality signals | What tests or critical risks remain? | Never mark PBI Done while standards are missing |
| Latest update | Why did the team change the plan? | Record only meaningful shifts; avoid bureaucracy |

## 10. End-to-End Scenario: Two Weeks Implementing "Resume Learning"

This is a **hypothetical learning scenario**, not a standard timeline or set of numbers for all Scrum Teams.

### 10.1. Sprint Planning — Initial State

**Product Goal:** Help new learners maintain their study path conveniently and reliably.

**Sprint Goal:** "Logged-in learners with active access can reopen their exact in-progress lesson from the course page on the same device."

**Selected PBIs:**

- **PBI-A:** From the course page, learners reopen their exact in-progress lesson using their own data.
- **PBI-B:** If the learner has no progress yet, the system suggests an eligible starting lesson; the team forecasted capacity for this branch.
- **PBI-C:** Record key signals to observe resume-learning behavior and access errors under required data policies.

**Initial How:** Clarify rules → build API–UI slice → integrate early → test security and edge cases → confirm Done → validate with suitable users.

Developers discussed capacity, the Definition of Done, risks, and dependencies before selecting PBIs. Nobody assumed every task would happen on an exact scheduled day.

### 10.2. Day 2 — Discovering the API Returns Stale Data

During integration testing, Developers discover the progress field can be cached from an old session when learners switch pages rapidly. Left unfixed, "Resume Learning" could send learners to the wrong lesson.

**Decision:** Developers prioritize analyzing and testing this defect before expanding UI screens. They add data-consistency test tasks and reorder execution. This is primarily a **How** change, since accurate progress behavior already sits inside the goal and quality bar.

**Sprint Backlog update:** flag risk; attach bug-fix tasks to PBI-A; pause non-essential work; define criteria verifying the bug is resolved.

### 10.3. Day 4 — Users Struggle with Button Labeling

Usability testing shows some learners misunderstand the label "Continue," yet find "Resume in-progress lesson" much more easily. This qualitative study cannot prove market-wide impact, yet helps refine design.

**Decision:** Developers, Product Owner, and designer clarify behavior/labels within the Sprint Goal, updating UI tasks and test examples. The team continues measuring/observing on the real slice once an Increment exists.

**Do not extrapolate:** "Three users liked the new label" does not prove retention increased; it is limited usability evidence, not a final verdict on business value.

### 10.4. Day 5 — PBI-B Is Broader Than Expected

While clarifying "no progress yet," the team uncovers multiple course types with different first-lesson policies. Implementing all of PBI-B would consume extra time while PBI-A still needs testing.

Developers propose to the Product Owner:

> "To protect the Sprint Goal and Definition of Done, we propose focusing on finishing PBI-A and critical checks, returning PBI-B's advanced rules to the Product Backlog. If capacity remains after PBI-A reaches Done, we can pull in a smaller clarified slice."

The Product Owner and Developers identify which cases are **mandatory** for the supported flow and which can be **safely deferred**. They negotiate PBI-B's scope and update the Sprint Backlog and Product Backlog accordingly. **Authorization and correctness in PBI-A cannot be deferred**, because they are required for a safe Increment.

### 10.5. Day 7 — New Request for Reminder Emails Arrives

A stakeholder asks to build an email system inside the Sprint because the business wants higher return rates.

**Decision:** The Product Owner assesses value and urgency, logging the proposal in the Product Backlog for ordering. The Scrum Team sees email is unnecessary for the current Sprint Goal and does not pull it into the Sprint Backlog. If a truly urgent obligation arises, the team must clarify consequences and decision rights rather than treating every new request as an instant command.

### 10.6. Day 9 — Quality Determines Done Status

The UI–API flow runs, yet testing reveals access permissions are not rechecked properly after a session expires. PBI-A **does not meet the Definition of Done**.

**Decision:** Developers fix and test the mandatory issue; update the Sprint Backlog transparently; inform the Product Owner and stakeholders of forecast impact. Do not release or present PBI-A as a Done Increment while quality conditions fail.

If little time remains, the team must not "temporarily disable tests" to close the ticket. The outcome may be incomplete work at Sprint end, which the Product Owner re-evaluates in the Product Backlog.

### 10.7. Sprint End — What Gets Reported?

Suppose PBI-A is fixed and meets Done before Sprint end, while PBI-B remains incomplete:

- The Sprint Review inspects the **Increment that genuinely reached Done** and feedback from users/stakeholders.
- Undone parts of PBI-B are made transparent and returned to the Product Backlog for the Product Owner to reconsider; **never automatically mark it done or force it intact into the next Sprint**.
- The Sprint Retrospective examines why PBI-B was hard to forecast: unclear rules, overly broad story slicing, or limited domain access?
- How the Sprint Backlog was updated during the Sprint is inspected as a team practice: were changes clear? Were impediments spotted early? Were scope decisions made with proper accountability?

If PBI-A were also not Done, the team must report that state honestly. **A Sprint ends when its timebox expires even if not every PBI finished**; never extend a Sprint arbitrarily to make the board look better.

## 11. Tracking Changes With Brief Decisions, Not Heavy Bureaucracy

When a major change affects scope or approach, a few-line note prevents repeated debates. No complex approval process is needed for routine tasks.

~~~text
Sprint Backlog Update — date/time:
Current Sprint Goal:
New signal / evidence:
New insight / remaining assumption:
Affected area: How / selected PBIs / dependencies / quality
Decision:
Who needs to coordinate or be notified:
Impact on achieving Sprint Goal:
Impact on Definition of Done / safety risk:
Next steps and verification condition:
Board status updated:
~~~

### Example of a Good Record

> **Day 5:** Inspection showed the "no progress" branch contains three different course policies. Developers and the Product Owner agreed to keep the in-progress learner flow as priority; optional variants return to the Product Backlog for refinement. Access-control test tasks remain in the Sprint Backlog. Sprint Goal unchanged; review PBI-A completion odds at next Daily Scrum.

This note captures **rationale, scope change, and action**, rather than merely "changed ticket for new request." It also lets absent teammates understand why today's board differs from yesterday's.

### When Is a Decision Record Unnecessary?

If Developers swap the order of two small tasks without affecting dependencies, value, Done, or forecasts, updating status on the board is usually enough. Transparency should serve coordination and learning, **not make reporting overhead exceed decision value**.

## 12. Updating the Sprint Backlog Using a Workflow View

A Sprint Backlog can pair with a workflow board so Developers spot waiting work. For instance:

~~~text
Selected PBI → Ready → In progress → Review/Test → Done
                  |            |
                WIP limited per team policy

Blocked is an impediment signal, not a parking lot to hide work indefinitely.
Sprint Goal stays visible at the top of the board.
~~~

### Signals Worth Watching, Not Just Column Counts

| Signal | What Does It Indicate? | Appropriate Response |
| --- | --- | --- |
| **WIP (Work in Progress)** rising steadily | More work started than capacity to finish | Stop starting new work; prioritize finishing or unblocking |
| **Work item age** growing large | Item drags compared to similar items | Ask why; should we pair or re-slice work? |
| **Cycle time** rising, especially long tails | Flow has high variation or waiting | Inspect measurement bounds and bottlenecks without blaming individuals |
| **Low throughput** despite many "nearly done" items | Possible issues with finishing, integration, or testing | Focus on moving a few items all the way to proper Done |
| **Stagnant blockers** | Unresolved dependency | Name who can help, target timing, and fallback options |
| **Critical test failures** | Quality bar not yet met | Plan remediation/verification before declaring Done |

These metrics come from **Kanban flow management** and can support a Scrum Team without replacing the Sprint Goal or Scrum events. They help ask "Where is the system stuck?" rather than "Who has the lowest ticket count?"

### Illustrative Metrics Example

In a two-week Sprint, on day six a team has:

- 7 items started, yet only 1 item Done.
- 3 items waiting for review, 2 waiting for a test environment.
- One item in Doing for five days with no end-to-end execution yet.

The sensible conclusion is not instantly "the team is lazy" or "work overtime." Developers can pair to clear reviews, request help provisioning the environment, lower WIP, and pick one slice to drive to Done. Then observe whether wait times drop. **These numbers are hypothetical, not universal KPI targets for every team.**

## 13. XP Helps Update Plans Without Losing Quality

When the Sprint Backlog shifts, code may need repeated edits. **Extreme Programming (XP)** practices keep the cost of change under control:

| Practice | Feedback Loop | Link to Sprint Backlog Updates |
| --- | --- | --- |
| **Test-Driven Development (TDD)** | Small test for new behavior, implement, refactor | When discovering a new rule, Developers add check examples and adjust code |
| **Continuous Integration (CI)** | Test/integrate early after changes | Surfaces bug-fix or integration tasks needing higher priority |
| **Refactoring** | Improve structure while preserving behavior | Supports technical pivots without spawning regression bugs |
| **Pair programming / review** | Peer feedback among Developers | Coordinate clearing bottlenecks; share knowledge to prevent single-person silos |
| **Small releases** | Small Increments reaching users when safe | Get early value feedback impacting Product Backlog and sometimes current Sprint plan |

### Example: A New Rule Is Discovered

Initially the team tested: "If an in-progress lesson exists, 'Resume' opens it." Later they uncover a rule: "If access to the lesson expired, never open content even if progress is saved."

Developers can:

1. Add test cases verifying access denial.
2. Clarify acceptance criteria with the Product Owner / domain expert.
3. Adjust API and UI flows; update tasks and dependencies in the Sprint Backlog.
4. Run CI, integration tests, and check against the Definition of Done.
5. Communicate transparently if the rule alters capacity for other PBIs.

Sprint Backlog adaptation and engineering discipline **reinforce each other**. If changes are only logged on a board without protective tests, the board can look "green" while the Increment is unreliable.

## 14. Learning From User Feedback: When to Fix Now vs. Put in Product Backlog?

In Agile, early feedback reduces the risk of building the wrong product. Yet not every user comment belongs in the active Sprint.

### Distinguishing Four Signal Types

| Signal | Example | How to Evaluate |
| --- | --- | --- |
| **Wrong promised behavior of PBI** | "Resume" button opens the wrong lesson | Fix inside current plan to meet acceptance criteria and Done |
| **Finding that clarifies the Sprint Goal** | Learners struggle to find button on small screens | Adjust solution to protect goal outcome; review scope impact |
| **Extension idea unneeded for goal** | Personalize reminder emails per learner | Product Owner logs and orders in Product Backlog |
| **Major strategic shift** | Research proves the core problem being solved no longer exists | Scrum Team inspects evidence; if Sprint Goal is obsolete, Product Owner considers canceling Sprint |

Qualitative feedback from a few users is a **clue about problems and hypotheses**, not automatic proof of market-wide behavior. Conversely, product metrics require examining definitions, scope, timeframe, and measurement. **Do not turn every isolated comment into the "new number-one priority" without context.**

### Output, Outcome, and Done Are Distinct Concepts

- **Output:** the "Resume" button is built and integrated.
- **Increment Done:** behavior meets the Definition of Done and works within promised scope.
- **Outcome:** learners actually locate the right lesson faster or continue learning more often over a suitable observation period.

A Done Increment is a prerequisite for reliable value delivery, yet does not automatically prove an outcome. The Sprint Backlog helps build the product right; outcome feedback guides the **Product Backlog** for future Sprints.

## 15. What Must Never Be Traded Off When Updating?

Adaptation never means arbitrarily lowering completion standards.

### Definition of Done Is the Quality Boundary

The Definition of Done is a formal description of the state of the Increment when it meets required quality standards. If a Product Backlog Item fails to meet the Definition of Done, it **cannot be considered part of an Increment**. Per the Scrum Guide, undone work cannot be released or presented at the Sprint Review as a completed Increment; it returns to the Product Backlog for future consideration.

For learner progress, permission checks and data integrity are critical safety conditions. If the team uncovers a data exposure risk, they must not push that check into "next Sprint's enhancement" while marking the current flow Done.

### Situations to Distinguish

| Situation | What Can Be Updated? | What Must Never Be Done |
| --- | --- | --- |
| Test fails due to invalid legacy data | Add tasks to handle legacy data, reorder work, review forecast impact | Delete tests or mark PBI Done while behavior is wrong |
| Dependent API not yet ready | Test with verified mocks, coordinate stakeholders, adjust integration approach | Use mocks then claim production feature works live without proof |
| Stakeholder wants unrelated new feature | Product Owner considers it in Product Backlog | Force it all into Sprint while pressuring to keep old promises |
| Team loses capacity due to incident | Developers adjust coordination, negotiate scope with Product Owner | Default to overtime and hide quality risks |
| One PBI has Done parts and undone parts | Clarify whether an independent usable slice meets Done, handle backlog transparently | Split tickets just to rename untested pieces "Done" |

**Quality does not decrease** is an operational rule inside the Sprint. When you cannot keep both full scope and Done quality, hold a conversation about scope, capacity, or forecasts—never legitimize shortcuts.

## 16. Near Sprint End: Transparency Over Chasing Charts

The final days of a Sprint often bring pressure to "close enough items for the points." That is when Sprint Backlog updates require the greatest honesty.

### End-of-Sprint Check Table

1. **Sprint Goal:** What outcomes exist, and what obstacles remain? Can achievements be verified via an Increment?
2. **Selected PBIs:** Which items genuinely meet the Definition of Done? Which still lack tests, reviews, or dependencies?
3. **How plan:** Which final steps are essential to deliver safely? Are any tasks obsolete after new learning?
4. **Scope:** Have Developers and the Product Owner clarified PBIs needing negotiation?
5. **Communication:** Have assumptions, risks, and changes affecting stakeholders been stated clearly?

### "Almost Done" Is Not Done

Suppose PBI-A has UI and API ready, yet lacks testing for expired-access cases. You cannot declare an Increment complete because "90% of tasks are ticked." When Developers realize time is insufficient, they report real status and evaluate options aligned with the Sprint Goal and quality.

If a PBI is not Done at Sprint end, it returns to the Product Backlog for the Product Owner to reconsider; **there is no Scrum rule that undone PBIs automatically become mandatory work in the next Sprint**. The Scrum Team must re-prioritize and plan around current value and fresh evidence.

### When the Sprint Goal Becomes Obsolete

Per the Scrum Guide, **only the Product Owner has the authority to cancel a Sprint if the Sprint Goal becomes obsolete**. This is not a routine board tweak nor a default response to a delayed task. Distinguish:

- **Execution difficulty:** the goal remains reachable by changing the How or negotiating scope.
- **Obsolete goal:** needs or context shifted so pursuing the Sprint Goal no longer makes sense.

This distinction stops teams from "changing the Goal" whenever work gets hard, while preserving agility when true strategic shifts occur.

## 17. Common Anti-Patterns When Managing the Sprint Backlog

### 17.1. Freezing the Entire Sprint Backlog After Planning

**Consequence:** New knowledge cannot turn into action; Developers have incentives to follow outdated tasks even when wrong.  
**Improvement:** Keep the Sprint Goal, let the How plan evolve, and negotiate scope with the Product Owner when needed.

### 17.2. No Clear Sprint Goal, Only a Ticket List

**Consequence:** When obstacles hit, nobody knows which PBI to prioritize for shared value.  
**Improvement:** Clarify the Why in Sprint Planning and keep the Goal visible on the board.

### 17.3. Updating the Board as a Status Report for Management

**Consequence:** People polish statuses instead of surfacing risks and coordinating.  
**Improvement:** Developers update the board to run their work and reach the Sprint Goal; Daily Scrum is not attendance checking.

### 17.4. Pulling Every New Request Directly Into the Sprint

**Consequence:** Scope creep, interruptions, rising WIP, lost Sprint Goal focus.  
**Improvement:** Product Owner manages new needs in the Product Backlog; discuss only changes genuinely required for the Sprint Goal.

### 17.5. Using "We Learned New Things" to Drop Quality

**Consequence:** Bugs, technical debt, security gaps, or data loss get disguised as "adaptation."  
**Improvement:** Protect the Definition of Done and quality rules; adjust scope/forecasts instead of lowering standards.

### 17.6. Keeping Overly Detailed Tasks From Start to Finish

**Consequence:** The plan turns into rigid documentation that falls behind reality.  
**Improvement:** Plan just enough to start, add detail just in time, delete obsolete tasks, and record major shifts.

### 17.7. Ranking Individuals by Tasks or Story Points

**Consequence:** Encourages artificial splitting, avoiding hard work, and reluctance to help teammates.  
**Improvement:** Use flow metrics and Done outcomes to learn about the system, never as decontextualized individual productivity scores.

### 17.8. Waiting Until Daily Scrum to Unblock Work

**Consequence:** Technical or operational issues sit idle nearly a full day when they could be resolved immediately.  
**Improvement:** Communicate, update plans, and coordinate as soon as information suffices; Daily Scrum is a formal cadence, not the only moment to adapt.

### 17.9. Closing Undone Work to Report a Successful Sprint

**Consequence:** Lost transparency, untrustworthy Increments, worse future forecasts.  
**Improvement:** Separate finished tasks from PBIs/Increments meeting Done; recognize undone work honestly and return it to the Product Backlog at Sprint end.

### 17.10. Logging Blockers Without Actions

**Consequence:** The board displays bottlenecks without reducing them.  
**Improvement:** Every impediment needs a proposed action, who can help, and a review checkpoint proportional to impact.

## 18. A Concise Daily Practice for Updating

Developers can use the cycle **Observe → Assess → Decide → Update → Verify**. This is a supporting technique, **not an extra mandatory Scrum event**.

| Step | Question | Output |
| --- | --- | --- |
| **Observe** | What just happened? What data is reliable? | Events, blockers, test outcomes, or feedback |
| **Assess** | How are the Sprint Goal and Definition of Done affected? | Distinguish technical, scope, quality, and priority issues |
| **Decide** | Do Developers adjust How alone or negotiate scope with the Product Owner? | Decision made under proper accountability |
| **Update** | What changes in tasks, PBI status, order, dependencies, and next steps? | Understandable Sprint Backlog reflecting reality |
| **Verify** | After changing, what signal proves risk dropped or Goal moved closer? | Test results, Done Increments, shorter waits, user feedback |

### Ready-to-Use Phrasing Template

> "Today the team found **[new evidence]**. This impacts **[PBI/How/Done]** and **[impact on Sprint Goal]**. We will **[change execution or negotiate scope]**, update the Sprint Backlog at **[location]**, and verify the outcome via **[concrete evidence]** by **[appropriate checkpoint]**."

This phrasing avoids both extremes: saying nothing until Sprint end, or building heavy paperwork for tiny adjustments.

## 19. Case Exercises

### Exercise A — Classifying Types of Change

Suppose the Sprint Goal is "Learners with active sessions reopen the exact lesson on the same device." Classify each change as **How**, **What needing Product Owner discussion**, **mandatory quality requirement**, or **idea for Product Backlog**, and explain:

1. Developers change order from building UI first to testing the API end-to-end.
2. The team discovers they must block unauthorized accounts from reading progress.
3. A stakeholder suggests adding a friend-referral program.
4. The PBI for the "completed lessons" screen is too broad; team wants to move advanced parts to next Sprint.
5. Two Developers pair on an integration defect instead of working on separate tasks.
6. The team proposes skipping authorization tests to finish on date.

**Hint:** (1) and (5) are mainly How; (2) is a mandatory quality condition; (3) goes to Product Backlog; (4) requires What negotiation with the Product Owner; (6) is unacceptable.

### Exercise B — Reading a Jammed Board

During a Sprint, the board shows:

| PBI | Status | Signal |
| --- | --- | --- |
| A — Resume exact lesson | In progress | API lacks a stable data contract |
| B — Suggest first lesson | In progress | UI nearly done, not yet integrated |
| C — Track progress errors | Review | Waiting for privacy rule confirmation |
| D — Sync two devices | In progress | Concurrent changes remain untested |

The team has completed very few PBIs. Write three Sprint Backlog updates that could help move closer to the Sprint Goal. Clarify which PBIs do not serve the Goal, which work is blocked, which Done conditions are unmet, and which scope should be discussed with the Product Owner.

**Hint:** Do not try to keep all four PBIs in Doing. The team can focus on finishing slice A, unblocking the data contract, clarifying C's privacy rules; bring unneeded or high-risk parts to a scope conversation with the Product Owner. Never consider a PBI Done merely because one technical layer finished.

### Exercise C — Deciding on a New Request

On day six, the business urgently demands a reminder-email feature for an upcoming campaign. Developers are fixing a progress-saving defect risking data loss.

Answer:

1. Does the email request relate to the current Sprint Goal?
2. Who is accountable for ordering the Product Backlog?
3. If it is a genuinely urgent business obligation, what facts must the team clarify before adjusting?
4. How can Developers adjust How to protect the Increment?
5. If not all requests can be met, how should trade-offs be communicated?

**Hint:** Separate new needs to prioritize in the Product Backlog from risks endangering the Sprint Goal and Definition of Done. Scope must not enter automatically simply because a senior person asked.

### Exercise D — Writing a Sprint Backlog Update

Based on the "Resume Learning" story, fill in the template:

~~~text
Sprint Goal:
Selected PBIs:
Initial state:
New learning (source and evidence limits):
Impact on Sprint Goal:
Impact on Definition of Done:
Proposed How adjustments:
Proposed What negotiation with Product Owner (if any):
New tasks and blockers:
How to verify the change helps:
Who needs to align and when:
~~~

A strong answer shows **what is known, what remains uncertain, decisions under proper accountability, and how quality is protected**.

### Exercise E — Evaluating at Sprint End

At Sprint end, PBI-A still lacks access-control tests; PBI-B met Done; PBI-C finished coding yet lacks integration tests.

1. Which PBI genuinely met the Definition of Done?
2. What can the Sprint Review inspect as a completed Increment?
3. How should undone PBIs be handled in the Product Backlog?
4. Which bottlenecks should Sprint Retrospective investigate?
5. May all undone work automatically roll into the next Sprint without reviewing priority?

**Hint:** Only PBI-B is assumed Done per the prompt. A and C are not Done. The Product Owner must review the Product Backlog based on value and new information; never roll incomplete work forward automatically as an immutable commitment.

## 20. Checklist Before and After Each Adjustment

- [ ] The Sprint Goal remains clear, visible, and used to evaluate proposed changes.
- [ ] Developers distinguish **How** updates from **What** clarifications/negotiations.
- [ ] The Product Owner is consulted when PBI scope adjustments affect value or priority.
- [ ] The Scrum Master supports transparency and removes impediments without assigning tasks for Developers.
- [ ] Clear evidence or rationale backs changes, avoiding chasing the latest opinion.
- [ ] The board reflects real status of PBIs, tasks, dependencies, and blocked work.
- [ ] Work in Progress does not balloon unchecked; the team prioritizes driving value slices to Done.
- [ ] Newly discovered authorization, data, quality, and security cases receive mandatory rigor.
- [ ] Definition of Done is never skipped or faked to protect schedules.
- [ ] Ideas unnecessary for the Sprint Goal go to the Product Backlog for Product Owner evaluation.
- [ ] The team knows which changes require stakeholder communication and forecast updates.
- [ ] The plan stays actionable for the coming day, not merely a status list.
- [ ] Near Sprint end, only PBIs meeting Done count as completed Increments.
- [ ] Undone work is made transparent and returns to the Product Backlog, never automatically committed to next Sprint.
- [ ] The team learns from technical, product, and workflow feedback to improve continuously.

## 21. References and Key Takeaways

Foundational sources worth reading directly:

- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html): definitions of Sprint Backlog, the three Why–What–How elements, Sprint Goal, Developers' self-management, Daily Scrum, and Definition of Done.
- [Manifesto for Agile Software Development](https://agilemanifesto.org/): values prioritizing individuals and interactions, working software, customer collaboration, and responding to change.
- [The Kanban Guide](https://kanbanguides.org/): workflow management, WIP, throughput, cycle time, and work item age — techniques usable to improve progress transparency.
- Kent Beck and Cynthia Andres, *Extreme Programming Explained: Embrace Change*, 2nd edition (2004): TDD, frequent integration, refactoring, technical feedback, and small releases.

**Conclusion:** The Sprint Backlog is not a promise that "every task from Planning stays frozen and will definitely finish." It is **a living plan owned by Developers**, always anchored to the **Sprint Goal**, **selected PBIs**, and **how to build an Increment meeting the Definition of Done**. As the team learns new things, it updates execution methods, negotiates scope under proper accountability, and keeps risks transparent. That disciplined adaptability enables a Scrum Team to deliver incremental value, gather early feedback, and continuously improve without sacrificing quality.
