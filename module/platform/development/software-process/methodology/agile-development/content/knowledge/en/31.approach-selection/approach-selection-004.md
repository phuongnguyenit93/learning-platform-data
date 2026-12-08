# Considering Kanban When Continuous Workflow Management Is Needed

A team responsible for an online learning platform receives work from multiple sources. The Product Owner wants to improve the **"Resume unfinished lesson"** feature; support forwards bugs where learners cannot see their progress; operations reports a failed data-sync batch job; the security team requests fixing an authorization risk; and a partner needs API contract confirmation before term start.

The team is trying to allocate all work into two-week Sprints. Whenever a major incident occurs, the Sprint plan gets disrupted; non-urgent items sit stuck in `In Progress`, while Developers open new tickets so they do not have to wait on reviews. At Sprint end, many tickets carry an "80% complete" label, yet few changes satisfy the **Definition of Done**. Some people propose dropping all schedules and "using Kanban," meaning creating a three-column board *To Do – Doing – Done* and working on whatever arrives first.

That understanding is **insufficient**. Kanban is not a colorful board, nor is it an excuse to abandon product goals or reduce testing. **Kanban is a way to manage and improve workflow by visualizing work, controlling the amount of work in progress, actively managing waiting items, and using feedback to adjust policies.** It can be especially useful when demand arrives **continuously, priorities can shift, and waiting between steps causes significant waste**.

However, simply having unplanned work or more than one team does not mean Kanban is better than Scrum. The choice must be based on the nature of the demand stream, goals, decision authority, urgency, quality risks, and the team's ability to self-adjust. **Scrum, Kanban, and XP engineering practices can complement each other**, depending on how work is actually organized.

This lesson belongs to the **Approach Selection** chapter of the **AGILE_DEVELOPMENT** module, aiming to understand Agile values and principles and practice user stories, backlogs, Scrum, Kanban, XP, and workflow measurement to develop software adaptively through early feedback, incremental delivery, and continuous improvement.

> **Core idea:** Do not adopt Kanban just to have fewer meetings or a three-column board. Choose Kanban when you need **flow control, clear policies, WIP limits, aging-work visibility, and probabilistic delivery expectations** for a continuous or fluctuating stream of work.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain **Kanban as a strategy for managing and improving value flow**, distinguishing it from a task board and a ticketing tool.
2. Recognize signs that a team has a **continuous stream of requests, uncertain arrival times, diverse work types, and queues**.
3. Distinguish problems suited for Kanban from problems caused by **vague product goals, component silos, skill gaps, or weak CI/DoD**.
4. Compare **Kanban, Scrum, and Scrum with Kanban** without turning them into opposite extremes.
5. Establish a **Definition of Workflow (DoW)** covering item scope, Start/Finish, states, pull policies, WIP, blocker handling, and service expectations.
6. Understand **pull systems**, **WIP limits**, prioritization policies, urgent work, and how to protect started work.
7. Use **Work in Progress, Throughput, Work Item Age, and Cycle Time** with consistent units, boundaries, and interpretations.
8. Create a grounded **Service Level Expectation (SLE)**, distinguishing it from contractual deadlines or SLAs.
9. Identify bottlenecks via **aging WIP, blocked time, cumulative flow diagrams (CFD)**, and actual workflow.
10. Discuss **Little's Law and throughput-based forecasting** conditionally, without promising certain completion dates.
11. Design suitable cadences for **replenishment, flow review, delivery review, retrospective, and product feedback**.
12. Choose how to handle **incidents, bugs, features, compliance, and technical debt** on one flow or multiple flows with distinct policies.
13. Ensure **Definition of Done, testing, CI, data permissions, and user value** are not traded away to make metrics look good.
14. Build a Kanban trial plan with baseline, hypothesis, explicit policies, guardrails, and review milestones.
15. Recognize pitfalls such as **pushing work onto everyone, hiding WIP, artificially splitting tickets, ranking individuals by Done counts, or abandoning all planning**.

## 2. What Problems Does Kanban Solve?

### 2.1. Inputs Do Not Arrive in Neat Batches

A product team can pre-select a batch of work for several weeks. Conversely, a team operating a live service must continuously absorb:

- Production incidents and user-reported defects.
- Security or compliance changes with firm deadlines.
- Requests to fix or adjust already-released features.
- CI, database, and dependency maintenance.
- Small improvements from user feedback.
- New feature demand that can be clarified gradually.

You cannot accurately predict **the exact order and arrival time of every request**. If every new item is started immediately, WIP rises, active work gets interrupted, old items age, and completion times become unpredictable.

**Kanban helps the team regulate how work is pulled in and finished**, without promising that every request will be handled the instant it arrives.

### 2.2. "Continuous Flow" Does Not Mean Working Without Stopping

Here, *continuous flow* means items can be **pulled into the system and completed per policy when capacity is available**, rather than only starting/closing work at a fixed timebox boundary. A team can still:

- Set quarterly Product Goals or outcomes.
- Hold regular replenishment sessions.
- Use objectives for an improvement period.
- Organize release windows according to policy.
- Hold retrospectives and stakeholder discussions.
- Stop pulling new work when the system is overloaded.

**Continuous refers to how flow is regulated**, not "never planning" or "being online 24/7."

### 2.3. Kanban Does Not Automatically Increase Speed

A Kanban board can reveal that Review is clogged, yet **does not create skilled reviewers on its own**. A WIP limit can stop opening more work, yet **does not fix security bugs or CI pipelines by itself**. An SLE can help communicate expectations, yet **does not guarantee any single item finishes before a deadline**.

Benefits emerge when the team uses signals to change **policies, support allocation, work structure, and engineering**.

## 3. Conditions That Typically Make Kanban Worth Considering

| Observed Signal | Why Kanban May Be Useful | Question to Verify |
|---|---|---|
| Work arrives daily and cannot all be chosen at period start | A pull system can intake work as capacity frees up | Does it truly need immediate handling or just intake policy? |
| Many small requests with variable handling times | Cycle time distribution and SLE help manage expectations | Are work items sliced fairly consistently? |
| Many items stall between coding, review, test, approval | Visualizes queues and limits WIP | Is the bottleneck capacity or policy? |
| Team maintains a long-lived service | Can manage a mix of features, bugs, support, and ops | Are service boundaries and priority rights clear? |
| Urgent requests cut into planned work | Class of service and WIP exception policies make impact transparent | What truly qualifies as incident/expedite? |
| Small features can reach Done independently | Items deliver upon completion without waiting for Sprint end | Are DoD and end-to-end verification reliable? |
| Need to forecast response times for customers | Historical-distribution SLE helps set expectations | Is data representative enough for this request type? |
| Multi-step process with shared-service dependencies | Can track blocked time, work item age, and real flow | Can handoffs be reduced rather than only tracked? |

**These signs only suggest fit, not a mandatory checklist.** A team with zero incidents can still choose Kanban. A team facing regular incidents can also use Scrum with flow management techniques if the Scrum Team maintains Scrum's goals and rules.

## 4. When Is Kanban Not Yet the Most Important Change?

### 4.1. When You Do Not Know Who You Are Creating Value For

If the Product Owner has not clarified target users and the backlog holds conflicting requests, switching from a Sprint board to a Kanban board **will not define product goals**. Clarify:

- User problems.
- Desired Product Goal or outcome.
- Who has ordering authority.
- Safety and quality conditions.
- How solutions will be verified.

Kanban helps **move work through the system better**, yet does not ensure the team picked the right work.

### 4.2. When the Team Lacks Capability to Finish a Slice

If every user story must wait sequentially on UI, backend, database, and QA groups, the problem may be **component-siloed organization** and missing cross-functional skills. A Kanban board exposes wait points; real improvement may require changing team composition, API contracts, testing, and collaboration.

### 4.3. When Software Quality Is Too Weak

If `Done` only means "code complete" without CI, security testing, or contract verification, higher throughput may ship bugs to users faster. Establish quality and verification standards **before optimizing completion speed**.

### 4.4. When a Real Deadline Requires Milestone Planning

A program with certification exam dates, final migrations, or legal obligations may need **milestone plans, risk management, phased releases, and cross-organization coordination**. Kanban can still manage internal flow, yet does not replace overall governance, contracts, and related decisions.

### 4.5. When the Issue Is Just a Directly Solvable Blocker

Two Developers wait for environment access because the approver is unclear. You may only need **updated access coordination, a runbook, and backup reviewers**. Do not build an elaborate Kanban system with new roles/ceremonies for a minor bottleneck.

## 5. Comparing Kanban, Scrum, and XP Practices

### 5.1. Comparison Table by Problem Addressed

| Dimension | Kanban | Scrum | XP |
|---|---|---|---|
| **Focus** | Managing and improving workflow | Empiricism framework to solve complex problems and create value | Engineering and collaboration for high-quality, adaptable software |
| **Work cadence** | Pull and finish by capacity, with appropriate feedback cadences | Timeboxed Sprints of one month or less | Short technical feedback loops, frequent integration/delivery |
| **Roles** | Kanban Guide does not prescribe Scrum-style roles | Product Owner, Scrum Master, Developers | Practices and roles in XP descriptions; does not auto-replace org authority |
| **Backlog/intake** | Selection queue and policy-driven replenishment | Product Backlog, Sprint Backlog | Customer stories/priorities in XP context |
| **Work limits** | WIP control is a core mechanism | Scrum does not mandate fixed WIP limits, though teams may apply them | Combines small batches and work limits |
| **Flow metrics** | WIP, throughput, work item age, cycle time | Flow metrics can be used; Scrum Guide does not mandate this set | Flow metrics can evaluate engineering improvements |
| **Quality** | Must have clear Finish policy and quality standards | Increment meets Definition of Done | TDD, CI, refactoring, pairing, and other quality practices |
| **Key strength** | Exposes queues, reduces WIP, supports flow forecasting | Sprint Goal, Product Goal, product inspection events | Safe code modification and early technical feedback |
| **Limit if used alone** | Does not by itself show what is most valuable or right architecture | Timeboxes do not auto-remove blockers, high WIP, or weak tests | Good engineering does not auto-clarify portfolio and business order |

**There is no valid dichotomy of "Scrum is planning, Kanban is no planning."** Both require selecting work, transparency, and feedback; they differ in structure and formal commitments.

### 5.2. Do Not Choose Kanban Merely Because "Scrum Gets Interrupted"

A Scrum Team can:

- Factor risk and likely unplanned work into Sprint Planning.
- Reduce Sprint Backlog scope while keeping the Sprint Goal clear.
- Apply WIP limits and manage aging work.
- Separate incident channels aligned with authority and quality.
- Renegotiate Sprint Backlog scope as conditions change.

If the team still sees the **Sprint Goal repeatedly lose meaning** because demand cannot reasonably be planned in timeboxes, considering Kanban or restructuring support/operations is justified.

### 5.3. Scrum Combined with Kanban

A team can **keep full Scrum** and use Kanban to improve how work flows inside Sprints:

- Sprint Goal remains the commitment of the Sprint Backlog.
- Scrum events keep their purpose.
- Product Owner stays accountable for the Product Backlog.
- Definition of Done continues applying to the Increment.
- Developers use pull/WIP policies and flow metrics to reduce unfinished work.

This is not "Scrum stripped of inconvenient parts." When claiming to use Scrum, preserve Scrum's official accountabilities, events, artifacts, and commitments.

### 5.4. When One Team Splits Two Work Streams

A product team may keep Sprints for major product changes while a support service uses Kanban for operational requests. Or the same team may use flow policies for everything. What must be clarified:

- Is one person **allocated at full capacity in both mechanisms**?
- Do incidents genuinely require preemption?
- Who decides ordering between product features and operations?
- Where is unplanned work recorded?
- Are quality and service levels maintained by risk?

Never hide capacity conflicts behind two disconnected boards.

## 6. Kanban as an Evolutionary Change Strategy Based on the Current System

### 6.1. Start with Actual Work

A key idea in the Kanban Method is to **start with how work is done now**, see it clearly, and evolve through intentional changes. This does not mean current processes are all good; it reduces the risk of imposing an ill-fitting ideal template.

A discovery step can ask:

1. Where does work enter from?
2. Who holds authority to accept work?
3. When has the team actually started working on something?
4. What steps are genuinely required to reach Done?
5. Who or what typically causes items to wait?
6. Which work types need different policies?
7. When does the requester actually receive the outcome?
8. How are quality and risk verified?

### 6.2. Distinguish Three Layers

- **Kanban method/strategy:** managing value flow via workflow transparency, WIP control, active item management, and improvement.
- **Kanban board:** way to visualize states and policies, on a digital tool or physical board.
- **Team/context:** people, accountabilities, product, and constraints using the system.

A drag-and-drop board **does not prove** you have a pull system, WIP control, or feedback loops.

### 6.3. Evolutionary Change Is Not a Permanent Compromise

For example, the board shows items consistently clogging at QA. The team might start by limiting WIP, pairing on tests, and joining refinement early. After several weeks, if the bottleneck stems from separated team structure, the team must discuss **deeper organizational change**.

Kanban does not force teams to keep old roles forever; it helps **change the system based on evidence**.

## 7. Establishing a Definition of Workflow (DoW)

### 7.1. DoW Answers Questions About the System Itself

In *The Kanban Guide*, the **Definition of Workflow** describes how work flows through a Kanban system. At minimum, clarify:

- **Work items:** what counts as work.
- **Start:** point when an item is considered started.
- **Finish:** point when an item is considered completed.
- **States:** steps work moves through between Start and Finish.
- **WIP control:** limits or active mechanisms controlling open work.
- **Explicit policies:** rules governing how work items move between states.
- **Service Level Expectation (SLE):** completion-time expectation backed by data or transparent assumptions.

**There is no single standard DoW for every team.** A `Review` state may suit a development team; a support team may use `Investigating`, `Waiting on Vendor`, or paths suited to its service.

### 7.2. Example DoW for the Learning Platform Team

| Component | Example Rule |
|---|---|
| **Item scope** | PBIs, bugs, security fixes, support improvements accepted into a service |
| **Start** | When an item is pulled from `Ready` to `In Progress` |
| **Finish** | When output meets relevant quality/DoD policy and is marked `Done` |
| **States** | `Ready → In Progress → Review → Verification → Done` |
| **WIP control** | Limits: In Progress = 3; Review = 2; total Start–Finish zone = 5 (trial) |
| **Pull criteria** | Free capacity; item has clear scope, recipient/support readiness, and risk |
| **Blocked policy** | Started items still count toward WIP; log reason, impact, and unblocking step |
| **Expedite policy** | Only one item meeting published urgent criteria may exceed limits per authority |
| **Finish policy** | Never mark Done if mandatory checks are missing; link evidence in ticket |
| **SLE** | Trial expectation: 85% of Standard items finish ≤ 8 calendar days, calibrated with history |
| **Feedback** | Inspect aging WIP every working day; replenishment and service review on appropriate schedule |

Values like 3, 2, 5, and 8 days are **hypothetical practice numbers**, not universal WIP/SLE levels. Check whether system-wide limits and column limits conflict operationally; this example intentionally caps **both columns and the whole system**.

### 7.3. DoW Differs from Definition of Done

- **DoW** describes *the workflow* and rules for moving across the board.
- **DoD** describes *the quality standard to meet* for an Increment in Scrum, or the corresponding standard in another model.

If a team uses Scrum with Kanban, **the DoW Finish point must not bypass DoD**. A separate release queue may exist after an Increment is Done; keep boundaries clear so development cycle time is not mixed with release wait time.

### 7.4. DoW Must Be Versioned and Understood

If Start moves from `In Progress` to `Ready`, cycle time increases even if execution speed stays unchanged because the boundary widened. Therefore:

- Record policy effective dates.
- Retain explanations for before–after reports.
- Clarify exceptions such as canceled/reopened/blocked items.
- Onboard new members using the real workflow, not guessing from column colors.
- Review DoW when work types or team structure change.

## 8. Designing a Kanban Board to See Real Flow

### 8.1. Minimal Board

```text
Options       Ready       In Progress       Review        Verify       Done
  many       bounded      [WIP <= 3]       [WIP <= 2]    [WIP <= 2]
                          |<--------- zone from Start to Finish -------->|
                       total system WIP limit: e.g. <= 5
```

This diagram is illustrative; the `<=` notation expresses limits, not a formal mandate. In real systems, states and limits must reflect **where work actually waits**, rather than copying a pretty template.

### 8.2. Do Not Create a Column for Every Micro-Step

If a board has 18 columns for actions taking a few minutes, people spend more time managing tickets than building product. Conversely, three generic columns can hide a week-long Review bottleneck.

**Principle:** create a separate column or policy when it aids a decision, exposes a queue, or clarifies accountability.

### 8.3. Surface Blocked Items

A blocked item should show:

- Objective reason: waiting on test environment, review, permissions, or API.
- Timestamp when blocking started.
- Person/team who can help.
- Next step and review checkpoint.
- Impact on outcome or deadline.

**Blocked still counts as WIP** if it has Started and not Finished. Do not move it back to Backlog or hide it from dashboards just to report lower WIP.

### 8.4. Swimlanes and Labels

You can visually separate:

- Standard work.
- Real production incidents.
- Fixed-date items.
- Security/compliance needing verification.

Yet there is no need for a separate row for every stakeholder or every Developer. Swimlanes help when **policies and flow management genuinely differ**.

### 8.5. Work Items Must Connect to Value or Risk

A card should carry sufficient context:

```text
ID: LP-214
Type: Bug / Standard
Goal: learners see the exact unfinished lesson
Impact: bug in courses with completed lessons
Acceptance criteria:
  - same account, valid course: exact next lesson
  - expired course: cannot open content
  - un-synced data: surface limitations honestly
Risk: authorization and data freshness
Blocker: needs contract with LMS (if applicable)
Done evidence: PR, tests, and appropriate verification
Links: docs, user feedback, and related incidents
```

Do not turn every chat message, commit, or variable rename into a "value PBI" just to inflate throughput.

## 9. Pull System: Pull When Capacity Exists, Do Not Push Just to Keep Everyone Busy

### 9.1. Push vs. Pull

In a **push** system, someone assigns another item to a Developer as soon as a request arrives, regardless of whether they already have three active items. Downstream steps receive big batches just when already overloaded.

In a **pull** system, the next step accepts work **when capacity exists per policy**, with clear enough information and suitable WIP limits.

Example:

> "Review has a WIP limit of 2 and already holds two PRs. The Developer does not push a third PR into an unmanaged queue; the team inspects the board, resolves open reviews, or approves an explicit exception with a reason."

In reality a PR may exist in Git, yet the board must show **the truth that work is waiting**. Do not abuse pull policies to make queues vanish in the tool.

### 9.2. "Pulling Work" Does Not Mean Cherry-Picking the Easiest Ticket

If everyone only pulls easy tickets to reach Done quickly, hard or high-value work ages indefinitely. Selection policies should weigh:

- User value.
- Risk and deadlines.
- Age of open work.
- Dependencies and capability.
- Cost of Delay where grounded.
- Incidents or obligations needing priority.

**Pull is the right and responsibility to take work under an explicit policy**, not free rein to pick whichever ticket is easiest.

### 9.3. You Can "Not Pull" and Still Create Value

When WIP is at its limit, a member without a new task can:

- Help write or fix tests for an item near Done.
- Pair on investigating a blocker.
- Review a waiting PR.
- Improve test data.
- Prepare targeted refinement.
- Coordinate resolving a dependency.
- Fix CI failures blocking the entire flow.

Never judge "someone who has not opened a new task" as unproductive if they are helping **the entire system finish faster at proper quality**.

## 10. Limiting WIP: Reducing Queues and Context Switching

### 10.1. What Is WIP?

**Work in Progress** is the number of work items started but not yet finished within the chosen boundary at a given point in time. A blocked item is still WIP if not Done.

A **WIP limit** is an active rule regulating how many items can be open in one state, a group of states, or the entire system.

### 10.2. Why Can High WIP Slow a System Down?

When too much runs in parallel:

- Reviewers split attention across many PRs.
- Developers context-switch constantly.
- Test environments face resource contention.
- Unresolved business questions pile up.
- Old work gets forgotten; returning requires rereading context.
- An integration bug appears after many other changes stacked on top of it.

There is no single "good WIP number for every team." Right limits depend on work type, skills, collaboration level, and step capacities.

### 10.3. How to Start Setting WIP Limits

A feasible experiment:

1. Observe actual current WIP and queues.
2. Pick a limit low enough to **expose bottlenecks** yet still allow necessary parallelism.
3. Agree that when WIP is full, **helping finish open work comes first**.
4. Define conditional urgent exception rules.
5. Watch impact on age, cycle time, throughput, and quality over several weeks.
6. Adjust using data rather than treating the initial limit as permanent law.

**Do not default to WIP limit = number of Developers.** One item may need multiple people, while one Developer can help finish someone else's item.

### 10.4. Example of Local Overload

A board shows:

| State | Current WIP | Limit |
|---|---:|---:|
| In Progress | 2 | 3 |
| Review | 3 | 2 |
| Verification | 1 | 2 |
| **Total** | **6** | **5** (system-wide limit) |

The team is exceeding **the Review limit and the system WIP limit**. If a Developer wants to start a new task, policy should prompt the team to **clear stuck work**, not automatically open more.

However, do not punish people for reporting limit breaches. **Seeing breaches reveals mismatched policies or real impediments.**

### 10.5. Low WIP Alone Does Not Prove Good Flow

Suppose WIP drops from 10 to 2 because the team pushed eight blocked items back to `Ready`. WIP numbers look great, yet users still wait and work item age gets falsified. That is **reporting optimization, not improvement**.

If real WIP drops while throughput also plunges due to missing review skills, fix the bottleneck; lowering WIP is not magic.

## 11. Replenishment: Deciding Which Work Enters Next

### 11.1. Do Not Confuse `Options` with WIP

A Kanban system may hold a large pool of options, yet only a subset is **committed for execution or started**. Teams must clarify commitment points if used, so they do not promise to deliver every pending request.

Example:

- `Options`: many proposals, not ordered for immediate pull.
- `Ready`: well-scoped items ready to pull when capacity exists.
- `In Progress`: Started, counts toward WIP.
- `Done`: Finished per policy.

**Having hundreds of options does not mean the team has hundreds of WIP items**, though managing backlog size and age still matters if backlog bloat causes product issues.

### 11.2. What Does Replenishment Ask?

When capacity opens or on cadence:

1. What creates the most value or reduces the most risk?
2. Which items are understood well enough to pull?
3. Are there real deadlines or incidents?
4. Is any work type starving for priority?
5. Are there dependencies to clarify first?
6. Is there capacity to complete per DoD?
7. Which items should be dropped from options because they no longer carry value?

**A Product Owner can still remain accountable for ordering the Product Backlog** if the team uses Scrum; replenishment does not automatically replace that accountability with majority voting.

### 11.3. Replenishment Cadence Need Not Be Sprint Planning Under Another Name

Options include:

- A 20-minute meeting twice a week to pick Ready items.
- Continuous pull whenever a slot opens according to clear ordering.
- Weekly demand review with stakeholders.
- Maintaining product goals over a longer horizon.

Which schedule fits depends on **arrival rate, volatility, and clarification time**, not a fixed cadence mandated by the name Kanban.

## 12. Prioritization Policies: Protecting Important Work Without Making Everything Urgent

### 12.1. Prioritization Is More Than One Queue Order

When weighing options, ask:

- Does it reduce risk of data loss or permission leaks?
- Which users are affected, with what consequences?
- Is there a confirmed contractual/compliance deadline?
- Is an item already in WIP near Done or aging abnormally?
- Does a dependency block multiple other items?
- What is the Cost of Delay?
- Can a small slice be split to learn early?

These questions drive **context-aware decisions**, rather than ungrounded scoring passed off as truth.

### 12.2. Classes of Service Are an Optional Practice

In the Kanban Method, some teams use **classes of service** such as:

| Illustrative Class | Situation | Policy Needed |
|---|---|---|
| **Standard** | Routine product improvements | Pull by priority order, apply appropriate SLE |
| **Expedite** | Genuine production outage, severe risk | Who may declare, WIP exception cap, escalation |
| **Fixed Date** | Change required before a real date with clear delay cost | Date, constraint source, early preparation |
| **Intangible** | Tech debt reduction, CI improvements with long-term value hard to monetize immediately | Prevent indefinite postponement; weigh system impact |

**Class names and counts are not mandated by the Kanban Guide**; this is a common option in the Kanban Method. A team may use fewer classes or group by product risk.

### 12.3. When Is Expedite Allowed?

An illustrative policy:

> "Expedite is used when a major production incident or approved-criteria data/security risk occurs. An authorized person declares it and records impact. At any time, the flow accepts at most one expedite item under trial policy; the team announces impacted Standard items. If incidents exceed capacity, trigger separate incident response."

**Never use expedite for every request from a senior stakeholder.** If every item is expedite, nothing is prioritized.

### 12.4. Fixed Date Does Not Mean "Deadline I Wish For"

An item needed for regulatory compliance on the 30th carries different delay risk than "I'd love a Friday demo." Distinguish:

- **Mandatory date:** source, consequences, and authority.
- **Target date:** priority agreement and uncertainty.
- **SLE:** historical probability of item completion time.
- **Response expectation:** service level and operational context.

Never relabel Standard to Fixed Date just to jump the queue.

## 13. Cost of Delay and Decision Accountability

### 13.1. Cost of Delay Is a Question-Framing Tool

*Cost of Delay* describes value lost or risk growing when delaying an option. For some requests, a one-week delay is negligible; for an active permission-leak fix, cost can be severe and require immediate action.

Yet delay cost is often **hard to quantify precisely**. State assumptions rather than turning uncertain scores into facts.

### 13.2. Example of Two Requests

**A — Improve course search:** learners spend extra time filtering courses; observations show room for improvement, with no hard deadline.

**B — Fix progress access permission bug:** evidence shows an account can read another person's progress.

The team must not treat B as a Standard ticket because "A arrived first." Trigger risk classification, security coordination, and incident response if criteria are met. **Never let a ranking formula override the duty to protect users.**

### 13.3. Who Decides Order?

Depending on the organization:

- Product Owner steers value and Product Backlog order in Scrum.
- On-call/incident lead holds authority to trigger incident paths per policy.
- Developers choose technical execution and build quality Increments.
- Security/data specialists own specialized risk controls.
- Stakeholders provide context and constraints.

**Kanban does not define its own role set or replace existing decision-rights structures.** What matters is **clear, consistent, and reviewable decision policies**.

## 14. Cadences: Feedback and Planning Are Still Needed Under Kanban

### 14.1. Distinguish Cadences from Mandatory Timeboxes

Kanban does not mandate Sprints, yet teams still need loops to:

- Inspect demand and select next work.
- Check current flow, blockers, age, and WIP.
- Review actual service levels for requesters.
- Review quality, releases, and incidents.
- Review product strategy and investment.
- Improve workflow policies/design.

Cadences described in the Kanban Method—replenishment, service delivery review, operations review, and strategy review—are **adaptable practices**, not mandatory meetings every team must add to its calendar.

### 14.2. An Illustrative Minimal Schedule

| Illustrative Cadence | Purpose | Needed Participants | Output |
|---|---|---|---|
| **Every working day** (10–15 min if helpful) | Inspect aging items, blockers, WIP; adjust coordination | People working the flow | Actions to clear bottlenecks, not individual status reports |
| **Twice a week** | Replenishment: select Ready items when capacity exists | Prioritization owner, Developers, relevant parties | Clear selection, fewer over-committed items |
| **Weekly** | Service delivery review: check cycle time/SLE and late items | Team and relevant stakeholders | Calibrated expectations, policies |
| **Biweekly** | Product feedback: review Increments, demand, outcomes | PO, users/stakeholders, team | Updated backlog and hypotheses |
| **Monthly** | Retrospective / flow improvement | People sharing the system | One or two improvement experiments |
| **As needed** | Incident / risk coordination | Authorized and skilled responders | User protection, incident containment |

This schedule is only an example. Some high-intake teams need daily replenishment; stable teams need only once a week. **Do not copy a schedule and turn a meeting-reduction tool into seven new meetings.**

### 14.3. Daily Flow Review Is Not Reporting Three Questions to a Manager

You can walk the board **from right to left**, prioritizing items closest to Done:

1. Which items in Verification can finish today?
2. Which reviews are blocked and who can help?
3. Which items are near or past SLE?
4. Are any WIP limits breached? Why?
5. Should we pause pulling new work?
6. Are there risks to communicate to requesters?
7. If an incident is active, who handles it and how is other work affected?

The focus is managing **the flow of items**, not checking whether each individual looks busy continuously.

### 14.4. Meetings Do Not Replace Policies and Tooling

If the board is stale, PRs lack evidence, and every decision stays verbal, adding a daily flow review will not solve the problem. You need **trustworthy data, clear policies, and authority to remove blockers**.

## 15. Minimum Signals of a Kanban System

### 15.1. Four Core Flow Metrics

*The Kanban Guide* specifies four flow metrics:

| Metric | Definition Within Chosen System | Question |
|---|---|---|
| **Work in Progress (WIP)** | Count of items Started and not yet Finished at a point in time | How much work is currently open? |
| **Throughput** | Count of items passing Finish per unit of time | How much finished this week? |
| **Work Item Age** | Elapsed time from Start to now for items **not yet Finished** | Which items are aging and need help? |
| **Cycle Time** | Elapsed time from Start to Finish for **Finished** items | How long does an item take to complete? |

Do not look only at three recently Done items while ignoring one blocked for 30 days. **Age of WIP is a real-time signal**, whereas cycle time describes already-finished items.

### 15.2. Units Must Be Explicit

- WIP: **items at a point in time**.
- Throughput: **items/period**, such as items/week.
- Work Item Age: **hours/calendar days or working days** since Start.
- Cycle Time: **hours/days**, per agreed time rules.

If measuring in working days, maintain consistent holiday calendars and counting rules. If Start/Finish are recorded at **the start of relative day Dn**, then D3 to D8 = **5 calendar days**, without double-counting boundary days.

### 15.3. Do Not Substitute Throughput for Outcomes

A team raising throughput by splitting one PBI into 15 tiny tickets does not prove learners finish courses faster. Combine with:

- User behavior and outcomes.
- Increment/DoD quality.
- Regressions, incidents, security.
- Volatility across work types.
- Release frequency and scope.
- Data freshness and validity.

**Flow metrics support decisions about the work system, not complete product performance.**

## 16. Sample Dataset: Observing a Continuous Kanban Flow

To see Kanban as a real system, examine **12 hypothetical work items** for the learning platform engineering and support team. Each timestamp `D1`, `D2`, ... represents **the start of a relative calendar day**, not a calendar date in a specific year. When an item Starts at the start of D3 and Finishes at the start of D8, cycle time by convention is **5 days**.

### 16.1. Start/Finish Data

| Item | Start | Finish | Cycle Time (days) | Illustrative Work |
|---|---|---|---:|---|
| K1 | D1 | D3 | 2 | Fix expired-course notice |
| K2 | D1 | D5 | 4 | Fix progress field from LMS |
| K3 | D2 | D6 | 4 | Fix lesson-opening URL bug |
| K4 | D3 | D7 | 4 | Add authorization tests |
| K5 | D4 | D9 | 5 | Improve course page |
| K6 | D6 | D10 | 4 | Fix delayed batch job |
| K7 | D7 | D11 | 4 | Fix lesson history bug |
| K8 | D8 | D14 | 6 | Add sync status |
| K9 | D9 | D13 | 4 | Fix API when progress is absent |
| K10 | D11 | D16 | 5 | Resume Lesson slice |
| K11 | D12 | D17 | 5 | Improve contract tests |
| K12 | D14 | D19 | 5 | Optimize timeout errors |

Data is fabricated for practice, **not an industry benchmark**, nor is there proof all 12 items share equal size or risk.

### 16.2. Computing Mean and Median Cycle Time

```text
Ordered list K1..K12:
2, 4, 4, 4, 5, 4, 4, 6, 4, 5, 5, 5

Sum = 2 + 4 + 4 + 4 + 5 + 4
    + 4 + 6 + 4 + 5 + 5 + 5
    = 52 item-days

Mean = 52 / 12
     = 4.333... days/item

Sorted ascending:
2, 4, 4, 4, 4, 4, 4, 5, 5, 5, 5, 6

Median = (6th value + 7th value) / 2
       = (4 + 4) / 2
       = 4 days
```

One item took **6 days** and most finished in 4–5 days. A mean of **4.33 days** does not mean "a new item will definitely reach Done in 4.33 days."

### 16.3. Computing WIP at the Start of D12

By point-in-time convention:

```text
WIP(t) = count of items with Start <= t < Finish
         (items Started but not yet Finished)

At start of D12:
K8:  D8  <= D12 < D14 -> in WIP
K9:  D9  <= D12 < D13 -> in WIP
K10: D11 <= D12 < D16 -> in WIP
K11: D12 <= D12 < D17 -> in WIP

K7 already Finished at start of D11.
K12 does not Start until start of D14.

WIP at start of D12 = 4 items: K8, K9, K10, K11.
```

Work item age at **start of D12**:

- K8: 12 − 8 = **4 days**.
- K9: 12 − 9 = **3 days**.
- K10: 12 − 11 = **1 day**.
- K11: 12 − 12 = **0 days**.

Sum of current ages **is not cycle time**; K8's age keeps rising until K8 Finishes.

### 16.4. Computing Throughput Across Three Periods

Pick three **non-overlapping** intervals:

- Period 1: from start of D1 to **before** start of D8.
- Period 2: from start of D8 to **before** start of D15.
- Period 3: from start of D15 to **before** start of D22.

| Period | Finish Within Interval | Items | Throughput |
|---|---|---|---:|
| D1 ≤ Finish < D8 | D3, D5, D6, D7 | K1, K2, K3, K4 | **4** |
| D8 ≤ Finish < D15 | D9, D10, D11, D13, D14 | K5, K6, K7, K9, K8 | **5** |
| D15 ≤ Finish < D22 | D16, D17, D19 | K10, K11, K12 | **3** |
| **Three periods** | | **12 items** | **12** |

Illustrative average throughput is **12/3 = 4 items/period**. Yet **a three-period sample is tiny**, and the last period has no new Starts after D14 in this dataset, so four items/week must not be treated as a guaranteed steady pace.

### 16.5. What to Discuss Beyond Calculating Numbers

1. Did K8 take **6 days** because of technical difficulty, waiting on environments, or both?
2. At D12 there are **4 WIP items**, but which steps are overloaded?
3. Was period 3 throughput lower due to fewer arrivals, blockers, or normal variation?
4. If K10 is huge while others are small, how should mixed items be forecast by item count?
5. Are there items **Started but not Finished** at report time that the Completed-items set ignores?
6. If the team changed `Done` from "merged code" to "meets DoD," are before–after measurements still directly comparable?

A useful dashboard must help **ask the right questions**, not just calculate numbers.

## 17. Work Item Age and Service Level Expectation

### 17.1. Elapsed Time Is an Early Signal

**Cycle Time** is only complete once an item Finishes. **Work Item Age** exists while an item is **still unfinished**. If a PBI sits blocked in Review on day 13, looking only at Done-item cycle time hides that problem.

A flow review should check:

- Which item has been open longest?
- Which items are near or past SLE?
- Are any blockers unowned?
- Can we **swarm/pair/review** to finish instead of starting new work?
- If a deadline is at risk, have requesters been proactively notified?

### 17.2. SLE Is a Probabilistic Expectation

A **Service Level Expectation (SLE)** is typically expressed as a duration and percentile:

> "Based on relevant data, we expect **85%** of Standard items of this type to finish within **8 calendar days or less** from Start."

These numbers are **examples**, not mandatory Kanban SLEs. An SLE should state:

- **Item type / system scope**.
- **Start and Finish points**.
- **Time unit**.
- **Percentile** and historical source/assumptions.
- When it is reviewed if workflow or work mix changes.

**SLE does not equal SLA** and is not a 100% guarantee that every item finishes on time.

### 17.3. Illustrative SLE from the 12-Item Dataset

From the 12 sorted cycle times:

```text
2, 4, 4, 4, 4, 4, 4, 5, 5, 5, 5, 6

Nearest-rank 85th percentile:
ceil(0.85 × 12) = ceil(10.2) = position 11
11th value = 5 days

11 / 12 items = roughly 91.7% completed <= 5 days.
```

You can say **"In this 12-item sample, about 91.7% finished within five days."** However, this is not strong enough evidence to commit an external SLE, because:

- Sample is very small.
- Items mix multiple types.
- Long-tail risks may not have appeared yet.
- Ticket slicing practices may shift.
- Data does not fully reflect canceled/reopened items.
- The observation window may not be representative.

If the team still wants to start, it can establish a **provisional SLE noting assumptions** and collect more data before making stakeholder commitments.

### 17.4. Managing Items Past SLE

An item aged **10 days** in a system with a provisional SLE of "85% ≤ 8 days" does not mean the Developer is "unproductive"; it means the item **needs help and expectation updates**. Investigate:

- Who or what is blocking it?
- Can implementation change while preserving quality?
- Can a genuine end-to-end slice be split out?
- Does new risk impact warrant higher priority?
- Should updated forecasts and explanations be sent to users?

**Never skip tests, lower DoD, or alter the Start date** just to push an item back inside SLE.

## 18. Cumulative Flow Diagram (CFD) and Queues

### 18.1. What Does a CFD Show?

A **Cumulative Flow Diagram** typically visualizes cumulative item counts across workflow states over time. It helps spot:

- Started line rising faster than Finished line → **WIP accumulating**.
- A `Review` band thickening → review queue likely growing.
- Flat Finished line → items not passing Finish for a period.
- Stable band gap between Started and Finished → WIP likely stabilizing.
- Changing completion slope → fluctuating throughput.

### 18.2. Conceptual Diagram

```text
Cumulative items
^
|                                Started   /------
|                           _____/        /
|                      ____/    WIP      /
|                 ____/                 /
|            ____/     Finished   _____/
|       ____/                  __/
|  ____/                    __/
|_/_______________________/___________________> Time

The vertical gap between Started and Finished is WIP within the boundary.
Real CFDs typically stack bands for intermediate states.
```

This diagram is illustrative only. **When interpreting a CFD, check how the tool counts items and state transitions.**

### 18.3. A CFD Does Not Automatically Identify Root Causes

A widening Verification band can stem from:

- Missing skills/test environments.
- Several large items arriving at verification together.
- Bad test data.
- Changing quality standards.
- Delayed status updates in the tool.
- External team dependencies.

**Inspect actual items and talk to the people doing the work** before concluding "QA is the bottleneck" or "Developers are too fast."

### 18.4. Reading CFD Together with Aging WIP

CFD views the whole system. Aging WIP lets the team **inspect individual unfinished items**. Both complement each other: a smooth CFD can still hide one outlier item stuck too long; one stuck item does not automatically mean the whole system is unstable.

## 19. Little's Law: Understand Average Relationships, Not as a Deadline

### 19.1. Formula

In a workflow system with consistent boundaries and appropriate stability conditions, **Little's Law** relates:

```text
Average WIP = Average throughput rate × Average cycle time

Average cycle time = Average WIP / Average throughput rate
```

Example of a **hypothetical relatively stable system**:

- Average WIP: **8 items**.
- Average throughput: **4 items/week**.

Corresponding average cycle time:

```text
8 items / (4 items/week) = 2 weeks
```

This is a relationship **about system averages**, not a promise that a specific PBI will Finish in exactly two weeks.

### 19.2. Check Conditions Before Applying

- WIP, throughput, and cycle time measure **the same boundary**.
- Flow is not growing an unbounded WIP backlog during observation.
- Entered/exited/canceled items follow transparent policies.
- Observation window is sufficiently representative.
- Item sizing and work mix did not shift abruptly.
- Do not treat a single WIP snapshot as long-term average WIP.
- Convert units consistently, e.g., days or weeks.
- Inputs and completions are not gamed to meet KPIs.

Little's Law is powerful when used rightly, yet **is not a substitute for inspecting individual item risks**.

### 19.3. Reducing WIP Can Reduce Cycle Time — Conditionally

Suppose throughput genuinely holds at 4 items/week while average WIP drops from 8 to 6; average cycle time under this relation drops from **2 weeks to 1.5 weeks**. However:

- If the limit hurts throughput, results may differ.
- If items become harder than before, cycle time fluctuates.
- If a new bottleneck emerges, the average law does not tell you how to fix it.
- If the team merely hides blocked items, data becomes untrustworthy.

Therefore, **experiment with WIP control and observe throughput, age, and quality together**, rather than managing by a single division.

## 20. Forecasting with Throughput: When Is It Useful?

### 20.1. A Forecast Is Not a Rigid Promise

A team has weekly throughput (hypothetical):

| Week | Items Finished |
|---|---:|
| 1 | 4 |
| 2 | 6 |
| 3 | 5 |
| 4 | 3 |
| 5 | 6 |
| 6 | 5 |
| 7 | 4 |
| 8 | 7 |
| **Total** | **40** |

Mean: **40 / 8 = 5 items/week**. Historical weeks range from **3–7 items**.

If **20 similar items** remain, a rough linear estimate is:

```text
20 items / 5 items/week = 4 weeks
```

Do not conclude "definitely four weeks," because demand shifts, item sizes vary, unseen work may appear, and throughput fluctuates.

### 20.2. Conditional Forecasting

A better way to communicate:

> "Assuming item sizing and work mix remain close to the past eight weeks, completing the remaining 20 items may take roughly several weeks; the average division suggests four weeks, though variability and blocked items must be watched. We will update as new data arrives."

Do not slap **85% certainty** onto a timeframe picked intuitively.

### 20.3. Monte Carlo Simulation

With suitable historical data, a team can:

1. Sample weekly throughput values from history.
2. Sum Finished items across each simulated scenario.
3. Count how many weeks it takes to reach the target item count.
4. Repeat across many scenarios to obtain a completion-time distribution.
5. State percentiles alongside assumptions on intake and item slicing.

Simulation helps when work volume is large enough and flow is relatively steady. However, **simulating over unrepresentative history yields wrong answers even after millions of runs**.

### 20.4. Distinguish Done Forecasts from Release Forecasts

If a work item Finishes when an Increment meets DoD, yet the organization releases in monthly windows, a forecast of 20 Done items **is not** a forecast of 20 items Released to all learners.

Consider:

- Release queues.
- Deployment and approval cadences.
- Feature flags/rollout.
- Compliance obligations.
- Data compatibility.
- Outcomes over real usage time.

## 21. Managing Unpredictable Work and Incidents

### 21.1. Continuous Queues Need Reliable Intake Sources

Intake sources may include:

- Product Backlog and user feedback.
- Support tickets with impact evidence.
- Confirmed CI or batch-job failures.
- Security and operational incidents.
- Deadline-bound compliance requests.
- Technical debt described by the mechanism causing cost of change.

Teams should not let every private chat message automatically become Started work. Establish **an explicit public intake channel and a person/policy deciding when items enter the system**.

### 21.2. Incidents Need Dedicated Mechanisms, Not Just a Red Tag

A severe production outage may require **incident response** immediately:

- Classify impact.
- Page authorized responders.
- Mitigate impact and protect data.
- Log decisions/timeline.
- Recover and run a post-incident review.

Creating an Expedite item on the board **exposes its impact on workflow**, yet does not replace runbooks, security duties, or emergency controls.

### 21.3. Urgent Work Carries Context-Switching Costs

Suppose a team has three Standard PBIs and must pause two to fix an authorization bug. Record:

- Which items paused and who is impacted.
- Which deadlines/SLEs are now at risk.
- Who will update requesters.
- Which items should resume once the incident stabilizes.
- Whether tests need improvement to prevent recurrence.

**Do not pretend throughput is unaffected by incidents** by logging hidden effort while keeping old forecasts unchanged.

### 21.4. If Every Day Has an "Emergency," Investigate the System

Possible causes include:

- Weak product quality.
- Missing prioritization authority.
- Stakeholder habit of marking items urgent.
- Under-investment in technical debt.
- Unstable partner systems.
- Insufficient support and on-call capacity.
- Releasing changes with unmitigated risk.

Kanban helps **see the imbalance**, yet reducing the sources requires investing in quality, accountability structure, and product health.

## 22. Engineering Quality and Definition of Done in Continuous Flow

### 22.1. Finish Definitions Must Protect Quality

For software development PBIs, finishing may require:

- Verified acceptance criteria.
- Risk-based automated tests.
- Appropriate code review.
- System integration.
- Critical permission and data checks.
- API contract compatibility.
- Necessary docs/observability updates.
- Satisfying the **Definition of Done** if using Scrum.

**Never redefine Finish as "Developer finished coding"** just to raise throughput. Engineering and product will pay later in rework or outages.

### 22.2. XP Helps Kanban Handle Continuous Intake

Practices such as **TDD, Pair Programming, Continuous Integration, Refactoring, and Collective Code Ownership** can:

- Shorten bug detection time.
- Reduce review queues through shared understanding.
- Keep PRs small and integrations frequent.
- Maintain quality as backlog order changes.
- Keep items small enough to hit Done without waiting for huge releases.

**Kanban does not replace TDD/CI**, and XP does not replace intake/WIP policies. The two practice sets reinforce each other.

### 22.3. Continuous Release Differs from Continuous Flow Management

A team can use Kanban while **only allowed to deploy to production in monthly windows**. They can still:

- Pull PBIs when capacity exists.
- Create Done Increments regularly.
- Run CI/contract tests on every change.
- Track a separate release-ready queue.
- Gather feedback from prototypes or authorized pilot groups.

**Continuous flow does not mandate Continuous Deployment.** Teams must separate development cadence, verification/validation cadence, and release cadence.

### 22.4. Do Not Sacrifice Data Controls During Expedite Handling

A learner access bug cannot be fixed by "skipping A/B tests to hit Done fast." Incidents and security may demand urgent action, yet **urgency never permits carelessness with sensitive data**. Narrow change scope, use safe modes or runbook mitigations; appropriate verification is still required.

## 23. Case Study: Choosing Kanban for a Mixed Product and Support Team

**All milestones, teams, and figures in this section are hypothetical learning scenarios**, not real project results.

### 23.1. Context

A six-person team owns:

- The web flow for learners returning to courses.
- Progress APIs and LMS integrations.
- Nightly data-sync batch jobs.
- Bug fixes and product-related operational support.
- Improving test and CI quality.

Every two weeks they plan roughly eight PBIs, yet incidents/bugs and data requests regularly appear. Many items sit "code complete" waiting days for review/testing. The Product Owner keeps the Product Goal "learners find the right lesson quickly and safely."

### 23.2. Observed Problems

Over four illustrative weeks:

| Signal | Baseline |
|---|---|
| Weekly peak WIP | 13 items |
| Average daily-snapshot WIP | 9 items |
| Median cycle time of Done items | 10 calendar days |
| Oldest open item | 18 days |
| Average throughput | 4 items/week |
| Median PR review wait | 3 days |
| Real incidents in period | 2 |
| Recorded regression bugs | 2 |

There are signals that **waiting and high WIP** hinder completion. Yet you cannot assume Kanban alone is the answer; investigate **review bottlenecks, DoD, skills, and ordering**.

### 23.3. Options Considered

**Option A — Keep Scrum and add flow practices:**

- Keep Sprint Goals and events.
- Apply WIP limits.
- Bring aging WIP into Daily Scrum.
- Triage incidents and reserve capacity.
- Slice PBIs smaller and improve CI.

**Option B — Use Kanban as the primary flow-management mechanism:**

- Do not use fixed Sprint batches as work-start boundaries.
- Replenish when capacity opens.
- Explicit DoW, WIP control, SLE, pull, and service policies.
- Maintain product review and retrospective cadences.
- Measure and improve flow under continuous demand.

**Option C — Split support and development flows:**

- Incident/support stream gets dedicated policies.
- Product development uses Scrum or Kanban as appropriate.
- Manage **shared people counted in both streams**, without double-allocating full capacity.

The team chooses **to trial Option B for six weeks** because continuous demand repeatedly prevented Sprint Goals from reflecting how work actually arrived. Still, they keep the Product Goal and stakeholder review cadence without dropping quality.

### 23.4. Trial DoW Setup

| Component | Team Policy (Hypothetical) |
|---|---|
| **Scope** | Bugs, small PBIs, and technical improvements for the learning service |
| **Start** | Move Ready → In Progress |
| **Finish** | Meets Done standard with tests/integration and permission checks if relevant |
| **WIP limits** | Total 5; In Progress 3, Review 2, Verification 2 |
| **Blocked** | Still WIP; record unblocking owner and next step |
| **Expedite** | Real incidents per on-call criteria; max one concurrent expedite item on trial |
| **Standard** | Pull by value, risk, and Ready readiness |
| **Fixed date** | Obligations with clear milestones; prepare early and watch age |
| **SLE** | Provisional target: 85% of Standard items ≤ 8 days, pending calibration |
| **Feedback** | Inspect aging WIP daily, replenishment twice weekly, product biweekly |

Total WIP limit **5** acts as an overarching cap; column limits 3 + 2 + 2 do not authorize opening seven items simultaneously. **System and local limits must both be respected or adjusted with rationale.**

### 23.5. Week 1: Face Reality Without Pressuring People

The team puts existing items onto the board:

- Three items waiting for review.
- Two items waiting on batch data.
- One PBI missing acceptance criteria.
- Two items Code Complete yet missing permission tests.
- Several ideas not Ready enough.

They agree to **mark blockers and preserve existing ages**. Incomplete items are not pushed to Done just to "clean up the board."

### 23.6. Week 2: Limit New Starts and Clear the Review Bottleneck

From the board, Developers see reviews concentrating on one person who knows authentication. They:

1. Pair to spread access-control rule knowledge.
2. Break big PRs into smaller tested changes.
3. Establish backup reviewers aligned with risk.
4. Automate formatting/linting so reviewers focus on behavior.
5. Swarm on older items before pulling new ones.

These steps support Kanban; **drawing columns did not create review capacity on its own**.

### 23.7. Week 3: A Real Incident Strikes

The LMS batch job fails, delaying progress data. The team triggers incident policy, assigns responders, notes paused Standard PBIs, and informs stakeholders of the risk.

After recovery, they create an improvement item for **batch monitoring and safe retries**. They do not use the outage to skip checks or report **"100% SLE met."**

### 23.8. Week 4: Inspect Signals and User Feedback

Product review focuses on:

- Which slices reached Done and are usable?
- Are learners opening the right lesson more easily?
- Does data lag still mislead users?
- Are there authorization bugs or wrong-course access?
- Is Standard work starving due to Incidents?
- Is the current SLE realistic across work types?

The Product Owner adjusts selection order. The team keeps measuring **flow and outcomes** instead of treating a canceled Sprint as "lack of discipline."

### 23.9. Weeks 5–6: Evaluating the Trial

Suppose illustrative metrics show:

| Signal | 4-Week Baseline | After 6-Week Trial |
|---|---:|---:|
| Weekly peak WIP | 13 | 7 |
| Average daily-snapshot WIP | 9 | 6 |
| Median cycle time of Done items | 10 days | 7 days |
| Oldest open item | 18 days | 11 days |
| Average throughput | 4 items/week | 5 items/week |
| Median PR review wait | 3 days | 1 day |
| Recorded regressions/period | 2 | 2 |
| Trial learners opening right lesson | 72% | 80% |

This is **not a causal controlled experiment**: PBI types, support volume, CI, reviewer skill, and user counts may all have shifted. Yet it provides **initial evidence** for the team to ask whether to keep pull/WIP policies, adjust the SLE, or invest further in specific engineering practices.

### 23.10. Post-Trial Decisions

Assuming the whole team notes less context switching and fewer forgotten items, they can:

- Keep the DoW and overall WIP cap after reviewing capacity.
- Refine the SLE using representative data per item type.
- Create an explicit priority tier for security incidents.
- Maintain biweekly product feedback reviews.
- Remove cards/columns that do not aid decisions.
- Keep DoD and tests unchanged.
- Reassess later if environments or incident volume shift.

**Success is not "we switched to Kanban," but a system delivering better value within quality limits and sustainable capacity.**

## 24. Choosing Kanban by Context: Five Contrasting Scenarios

### 24.1. Production Maintenance Team with Continuous Arrivals

**Context:** bugs, incidents, patches, customer support, and small improvements arrive daily. One Sprint Goal rarely covers all demand.

**Consideration:** Kanban often fits managing intake, WIP, urgent handling, aging, wait times, and SLEs. Separate incident policies, reliable engineering, and value feedback remain necessary.

### 24.2. Scrum Team Building a New Product with Clear Sprint Goals

**Context:** the team has meaningful Sprint Goals, builds Increments each Sprint, and has few interruptions. Main pain is PR/verification piling up at Sprint end.

**Consideration:** **no need to drop Scrum yet**. Apply WIP limits, swarming, Kanban metrics, and tests/CI inside Sprints. Check whether timeboxes still support focus and learning.

### 24.3. API Integration Team Serving Multiple Product Teams

**Context:** diverse requests serve different teams, priorities shift, and some work carries external SLAs.

**Consideration:** Kanban clarifies **services provided, request streams, classes of service, and SLEs**. Still, manage shared decision authority and technical decoupling; do not let a "shared service team" become an endless queue.

### 24.4. Heavily Constrained Migration Project with a Mandatory Date

**Context:** migrating hundreds of thousands of learner records with an approved outage window and non-negotiable checks.

**Consideration:** Kanban helps track work-item flow and risk burn-down, yet **migration plans, rehearsals, governance, dependency maps, and release plans** are still essential. Never invoke "continuous flow" to skip approvals or data checks.

### 24.5. One Large Team Serving Multiple Truly Independent Products

**Context:** one department serving three products with separate Product Goals.

**Consideration:** Before choosing Kanban, **delineate the products and priority rights**. One giant board can obscure distinct streams; separate DoWs/SLEs, stable sub-teams, or service-linked Kanban systems may be needed.

## 25. 30-Day Kanban Trial Roadmap

The roadmap below is **an adaptable example**, not a certification process or official Kanban Guide mandate.

### Week 1 — Observe and Baseline

- Observe incoming requests and real Start/Finish points.
- Classify incidents, bugs, features, security, and technical debt.
- Ask stakeholders about real service needs and deadlines.
- Map current workflow, including major wait points.
- Count current WIP, oldest item age, and throughput per period.
- Check whether DoD/quality standards and data are trustworthy.
- Write one clear **improvement hypothesis**; do not rush to set 20 KPIs.

**Output:** draft DoW and baseline with noted data limitations.

### Week 2 — Control WIP and Make Policies Explicit

- Pick trial WIP limits aligned with capacity.
- Agree on Ready, pull, Finish, blocked, cancel/reopen rules.
- Set criteria-based incident/expedite paths.
- Document Standard item selection rules.
- Start daily flow reviews focused on aging items.
- Do not unilaterally alter DoD to hit targets.

**Output:** board reflects real flow and everyone understands policies.

### Week 3 — Reduce One Evidence-Backed Bottleneck

- Spot where age/WIP accumulates.
- Pick one engineering or collaboration improvement: pairing reviews, contract tests, CI fixes, smaller PBIs.
- Trial within a concrete scope.
- Watch for unintended side effects.
- Keep urgent work on runbooks, without abusing expedite.

**Output:** a small change testable with data and team feedback.

### Week 4 — Review Service, Quality, and Outcomes

- Review throughput, cycle time distribution, and aging WIP.
- Review regressions, incidents, SLE, and sustainable workload.
- Check whether users/stakeholders got value matching needs.
- Identify measurement distortions from policy changes or missing data.
- Keep, adjust, or drop a policy.
- Pick the next experiment and review milestone.

**Output:** DoW v1.1 and an evidence-backed decision, not "Kanban implementation complete."

### 25.1. One Change to Prioritize When Technical Capability Is Weak

If Week 1 reveals no contract tests exist for learner permissions, **prioritize building quality guardrails before optimizing throughput**. Kanban can still make WIP visible, yet cannot substitute for data protection.

## 26. Governance and Accountability in a Pull System

### 26.1. A Product Owner Is Still Needed Under Scrum

When a Scrum Team uses Kanban, the Product Owner remains accountable for maximizing product value and managing the Product Backlog effectively. Do not shift accountability to "the Kanban board owner" because of a method name.

If the team **does not use Scrum**, it must still clearly specify who holds authority to:

- Decide service order and trade-offs.
- Accept requests into the system.
- Classify risk/incidents.
- Confirm deadlines or obligations.
- Approve releases per policy.
- Communicate SLEs/expectations to requesters.

### 26.2. Do Not Use Kanban to Bypass Real Controls

A team can deploy to production in approved windows, keep mandatory security reviews, and still use Kanban for development. It can:

- Prepare automated tests/evidence early.
- Place Done items into a dedicated release-ready queue.
- Monitor queue age and approval times.
- Clarify who holds release authority.
- Classify emergency changes per policy.
- Learn from releases and incidents to cut recurring overhead.

**A pull system is not permission to skip governance.**

### 26.3. Dependent Teams Must Make Waiting Visible

If the progress API depends on the LMS team or a partner:

- Record the dependency explicitly on the item.
- Identify contracts needing change and contacts.
- Set compatibility check milestones.
- Use contract tests and integration tests.
- Alert early when age risks exceeding SLE.
- Look to reduce dependencies via architecture or feature teams.

Never fake "clean WIP" by dumping blocked work onto another team's board and treating it as finished.

### 26.4. Service Capacity Needs Sustainable Limits

Kanban does not mean "handle every request immediately." Responsible service levels require:

- Real capacity and skills.
- Time for quality verification.
- Incident reserve where environments demand it.
- Suitable backup personnel.
- Agreed working hours and on-call policies.
- Volatility data for forecasting.
- Transparency when demand exceeds completion capacity.

**Optimizing 100% individual utilization** inflates queues and degrades incident response. Teams should optimize **steady value delivery**, not busyness.

## 27. Anti-Patterns When "Switching to Kanban"

| Anti-Pattern | Real Problem | Corrective Action |
|---|---|---|
| "Making a three-column board means using Kanban." | Missing Start/Finish, WIP control, and policies | Build DoW, manage age, and add feedback loops |
| "Kanban means no planning." | Without selection mechanisms, priority chaos ensues | Clear replenishment, goals, and ordering |
| "Whoever is free grabs a new ticket." | WIP rises; older items get neglected | Pull when capacity opens and check WIP policy |
| "Blocked items don't count toward WIP." | Hides queues and aging | Count all Started unfinished items; expose blockers |
| "WIP limit equals Developer count." | Ignores swarming, reviews, and dependencies | Experiment based on whole-system capacity |
| "Exceeding WIP is an individual fault." | Leads to gaming statuses | Investigate the system and adjust with rationale |
| "Everything is Expedite." | Destroys prioritization and predictability | Strict urgent criteria; log exceptions |
| "Senior titles jump the queue automatically." | Distorts cost of delay and risk | Transparent impact-based ordering policy |
| "Done means code is written." | Skips tests/integration, creating rework | Tie Finish to quality/DoD |
| "Drop CI to lower cycle time." | Pushes defects to production | Improve tests and pipelines; keep safety gates |
| "Higher throughput means higher value." | Can inflate via artificial ticket splitting | Track outcomes, DoD, and consistent item sizing |
| "SLE 85% in 8 days means every item finishes on day 8." | Mistaking probabilistic expectation for guarantee | Communicate distribution and forecast limits |
| "Low mean cycle time means nothing is stuck." | Completed items mask aging WIP | Inspect age of unfinished items |
| "Little's Law guarantees deadlines." | Average relation does not forecast single items | Check conditions and uncertainty |
| "Scrum and Kanban cannot coexist." | Misses chance to improve Sprint flow | Keep proper Scrum and add intentional Kanban practices |
| "Kanban has no roles so no Product Owner is needed." | Abandons value selection and decision ownership | Clarify authority; keep PO if using Scrum |
| "Good Kanban requires daily releases." | Confuses continuous flow with Continuous Deployment | Separate Done, release, and validation |
| "An incident is just a red Standard ticket." | Lacks escalation, authority, and recovery | Clear incident policy/runbook |
| "Swelling CFD proves QA is slow." | Insufficient evidence of root cause | Inspect items, variability, and boundaries |
| "Another team's WIP limits are standard." | Work types, skills, and capacity differ | Measure baseline, experiment, and review |
| "Every team with support work must drop Sprints." | Many teams run Scrum well alongside flow policies | Diagnose actual impact on Sprint Goal |
| "Rank Developers by Done items." | Rewards easy work, hides hard work | Use metrics for system learning, not punishment |
| "Kanban is the final destination." | Workflows keep evolving with demand | Evolutionary change, inspect and adapt |

## 28. Decision and Operations Checklist

### 28.1. Before Choosing Kanban

- [ ] Defined **users, services, and outcomes** for the team.
- [ ] Understand demand steadiness/volatility and true interruption level.
- [ ] Have evidence on WIP, blocked time, and work item age.
- [ ] Separated flow issues from Product Goal/architecture/DoD issues.
- [ ] Clear prioritization authority and incident accountability.
- [ ] Checked whether Scrum + Kanban practices already suffice.
- [ ] Did not choose a framework just by headcount or desire for fewer meetings.
- [ ] Know operational/legal constraints that cannot be skipped.

### 28.2. When Creating a Definition of Workflow

- [ ] Work items and types clearly defined.
- [ ] Start/Finish have verifiable milestones.
- [ ] States reflect real work steps and wait points.
- [ ] WIP control specifies scope and exception rules.
- [ ] Pull/Ready/blocked/expedite/cancel/reopen policies exist.
- [ ] Quality/DoD standard defined at Finish.
- [ ] SLE specifies percentile, duration, and data assumptions.
- [ ] Suitable replenishment and feedback cadences set.
- [ ] Everyone knows how to review/update DoW.

### 28.3. When Using Flow Metrics

- [ ] WIP includes Started blocked items not yet Finished.
- [ ] Cycle time counts only Finished items.
- [ ] Work item age applies to unfinished items.
- [ ] Throughput counts items passing Finish in consistent periods.
- [ ] Uses distributions/medians/percentiles and tail items, not only means.
- [ ] Segments items when work mix is heterogeneous.
- [ ] Never alters Start dates, Done, or splits tickets for KPIs.
- [ ] If applying Little's Law, verifies boundaries and stability.
- [ ] Forecasts state assumptions without claiming fake certainty.
- [ ] Monitors guardrails for tests, quality, and user impact.

### 28.4. When Reviewing and Improving

- [ ] Oldest items and blockers are discussed with concrete actions.
- [ ] Team prioritizes **finishing older work** when WIP is full.
- [ ] Engineering or collaboration improvements accompany board changes.
- [ ] Stakeholders give feedback on service levels and received value.
- [ ] Review/CI times and release queues are inspected separately if needed.
- [ ] Working hours and incident on-call agreements remain sustainable.
- [ ] Policy impact is evaluated on both throughput and quality.
- [ ] Decisions are made to keep, adjust, or drop agreements based on data.

## 29. Practice Exercises

### Exercise 1 — Identify Matching Contexts

A learning-app maintenance team gets 12 support tickets per week, two unpredictable urgent bugs, and three improvement user stories. Another team focuses on building a new product with clear Sprint Goals and little unplanned work.

Propose **Kanban, Scrum, or Scrum + Kanban practices** for each team. Explain at least four criteria and what missing data is needed before deciding.

### Exercise 2 — Draft a DoW

Design a **Definition of Workflow** for a service receiving bugs, security fixes, and feature improvements. Include:

- Work item types.
- Start/Finish.
- States and blocked policy.
- Whole-system and one or two column WIP limits.
- Pull and Ready criteria.
- Provisional SLE and data source.
- Expedite/cancel/reopen handling.
- Quality guardrails.
- Feedback cadences.

Explain one policy that should be reviewed after four weeks.

### Exercise 3 — Compute Cycle Time

Using the 12 items in Section 16:

1. Compute cycle time for K5, K8, K10, and K12.
2. Compute total cycle time.
3. Compute mean and median.
4. Why are the results insufficient to guarantee completion time for a new item?
5. If switching from calendar days to working days, what extra information is needed?

### Exercise 4 — WIP and Work Item Age

At **the start of D12** in Section 16's data:

1. Which items are in WIP?
2. What is the WIP count?
3. What is each item's work item age?
4. Are K7 and K12 in WIP, and why?
5. Why can't you sum current ages of open items and call it cycle time?

### Exercise 5 — Throughput by Period

Using three intervals `[D1, D8)`, `[D8, D15)`, `[D15, D22)`:

1. Identify Finished items in each interval.
2. Compute throughput and simple average.
3. If K8 Finished at the start of D15 instead of D14, which interval counts K8?
4. Why does item count not automatically measure value?
5. If the system usually gets extra incidents in period 3, how do forecasts change?

### Exercise 6 — WIP Limits and Pull

A board shows In Progress 2/3, Review 3/2, Verification 1/2, total WIP 6/5. A Developer wants to Start a new PBI.

Explain:

- Which limits are exceeded?
- Which items should be inspected first?
- Ways to help Review move forward?
- When is an expedite exception justified?
- Why not push blocked items back to Backlog just to lower WIP?

### Exercise 7 — SLE and Aging WIP

A set of 12 cycle times: **2, 4, 4, 4, 4, 4, 4, 5, 5, 5, 5, 6** days.

1. Compute nearest-rank P85.
2. How many items took ≤ 5 days?
3. Why is this sample insufficient to declare a 100% SLA?
4. How should an item aged 8 days be managed?
5. Write a clear SLE statement with its limitations.

### Exercise 8 — Little's Law

A hypothetical stable system has average WIP of 8 items and average throughput of 4 items/week.

1. Compute average cycle time.
2. If WIP drops to 6 while throughput stays constant, what is cycle time per Little's Law?
3. List five conditions to verify before inferring from the numbers.
4. Why cannot every PBI be promised Done in that exact time?

### Exercise 9 — Throughput Forecasting

Eight weeks of data: **4, 6, 5, 3, 6, 5, 4, 7** items; 20 items remain in the backlog.

1. Compute sum, mean, min/max.
2. Compute rough linear week estimate.
3. Write a conditional forecast.
4. When is Monte Carlo simulation useful?
5. Why is a Done forecast not a Released forecast if production only has monthly windows?

### Exercise 10 — Incidents and Standard Work

There is a UI color-mismatch bug, a request to add a learning chart, and an incident with evidence that account A can read B's progress.

- Which requires an incident/expedite mechanism?
- Who holds authority to classify severity?
- Which Standard items need impact communication?
- Which quality conditions must not be skipped?
- After the outage, how should preventive improvements be selected and tracked?

### Exercise 11 — Scrum Together with Kanban

A Scrum Team wants to adopt WIP limits, aging WIP, and pull during Sprints. One member proposes dropping Sprint Review and replacing the Sprint Goal with "throughput = 10."

Critique this, preserving core Scrum elements while stating **three ways Kanban supports Sprint quality**.

### Exercise 12 — Reading a CFD

A team's CFD shows the Review band thickening while the Started line climbs steadily and the Finished line stays nearly flat for a week.

1. State three hypotheses to check.
2. Pick two improvement experiments.
3. Define metrics/guardrails to track.
4. Why is there insufficient evidence to blame the reviewer?
5. If an unfinished item is 20 days old, which metric surfaces it immediately?

### Exercise 13 — Choosing for a Legacy System

A team supporting a legacy LMS gets continuous work but can only deploy to production in four-week windows. There are data-testing and access-permission constraints.

Propose a **Kanban DoW, release-ready queue, SLE, and quality controls**; distinguish Done/Deployed/Released/Validated. Why does continuous flow not mean bypassing change policy?

### Exercise 14 — 30-Day Kanban Trial

A team has average WIP 12, median cycle time 11 days, frequent review waits, and users complaining about progress bugs.

Design a 30-day plan:

1. Problem statement and improvement hypothesis.
2. Baseline and how Start/Finish are measured.
3. One WIP/pull policy change.
4. One CI, test, or pairing improvement.
5. How quality and outcomes are measured.
6. Review milestone and keep/adjust/drop decision.

### Exercise 15 — Countering Bad Optimization Behavior

A manager says: "This month every Developer must hit Done on 20 tickets; if short, split tickets into smaller parts or close them first and test later."

Explain why this proposal threatens flow, DoD, data, and users. Propose **a system-level set of signals** and how to use metrics for learning rather than individual ranking.

## 30. Selected Answers and Self-Check Questions

### 30.1. Calculations for the 12-Item Dataset

- **K5:** D4 → D9 = **5 days**.
- **K8:** D8 → D14 = **6 days**.
- **K10:** D11 → D16 = **5 days**.
- **K12:** D14 → D19 = **5 days**.
- Total cycle time: **52 item-days**.
- Mean: **52/12 ≈ 4.33 days/item**.
- Median: **4 days**.
- WIP at start of D12: **K8, K9, K10, K11 = 4 items**.
- Corresponding ages: **4, 3, 1, 0 days**.
- Three-period throughput: **4, 5, 3 items**.
- Nearest-rank P85: position **11**, value **5 days**.
- Items ≤ 5 days: **11/12 ≈ 91.7%**.

### 30.2. Little's Law

- Average WIP 8 / throughput 4 items/week = **2 weeks average cycle time**, provided applicability conditions hold.
- Average WIP 6 / throughput 4 items/week = **1.5 weeks**.
- Do not apply directly to an individual item's deadline; check boundaries, stability, work types, statistics, and quality.

### 30.3. Throughput Forecast

- Eight-week total: **40 items**.
- Mean: **5 items/week**.
- Observed min/max: **3/7 items/week**.
- Rough estimate for 20 similar items: **4 weeks**.
- Do not turn this division into a high-probability promise without checking data and uncertainty.

### 30.4. Self-Reflection Questions

1. When should I **try reducing WIP before changing ways of working**?
2. Can I specify the **Start, Finish, Work Items, and SLE** of a concrete service?
3. Do I know **which unfinished items are aging**, rather than looking only at Completed items?
4. Do I separate **real incidents** from requests stamped "urgent"?
5. Do I understand that **Kanban does not abandon Product Goals, quality, governance, or feedback**?
6. Can I state a **trade-off of using Kanban instead of Scrum** in my team's context?
7. Do I know how to **keep proper Scrum while adding WIP/flow practices**?
8. Can I explain why **continuous flow does not require daily releases**?
9. Do I have a plan to **measure effects and stop ineffective policies**?
10. Which metrics must combine to know **learners receive real value**?

## 31. Core Knowledge Summary

**Consider Kanban when a team must manage a continuous stream of incoming work that is hard to forecast accurately within timeboxes, with varied request types, queues, and blocked work.** Kanban's value lies in **making workflow transparent, controlling WIP, pulling work by capacity, watching work item age, improving flow, and learning from real signals**.

Choosing Kanban never means dropping product goals, planning, release governance, or quality standards. **Scrum and Kanban can combine**: a Scrum Team keeps Product Goal, Sprint Goal, Sprint events, and Definition of Done while using WIP control, pull, and flow metrics to reduce unfinished work. XP practices like TDD, CI, pairing, and refactoring keep engineering reliable enough for long-term improvement.

A Kanban system needs an explicit **Definition of Workflow** covering work items, Start/Finish, states, WIP, policies, and SLE. The four metrics **WIP, Throughput, Work Item Age, and Cycle Time** expose complementary views. **Little's Law and throughput forecasts** help when boundaries and conditions hold, yet create no absolute guarantees or substitute for risk evaluation.

Finally, **"Kanban fits" cannot be concluded from a three-column board or high Done ticket counts.** Start from **service, user, and queue pain points**, test a small change, watch **flow, quality, and outcomes** together, and keep/adjust/drop policies on evidence. That is how to manage continuous workflow while remaining faithful to **Agile's spirit of early feedback, incremental value delivery, and continuous improvement**.

## References

1. [The Kanban Guide](https://kanbanguides.org/english/) — Kanban as a strategy for optimizing flow, Definition of Workflow, WIP control, Service Level Expectation, WIP/throughput/work item age/cycle time.
2. [Kanban University — The Official Guide to the Kanban Method](https://kanban.university/kanban-guide/) — evolving from existing systems, limiting WIP, managing flow, feedback loops, and evolutionary improvement.
3. David J. Anderson, *Kanban: Successful Evolutionary Change for Your Technology Business* (2010) — pull systems, explicit policies, and organizational Kanban change.
4. Daniel S. Vacanti, *Actionable Agile Metrics for Predictability: An Introduction* (2015) — cycle time, throughput, Work Item Age, cumulative flow, and forecast analysis.
5. Daniel S. Vacanti, *When Will It Be Done? Lean-Agile Forecasting to Answer Your Customers' Most Important Question* (2017) — flow-based forecasting and managing uncertainty.
6. [The Scrum Guide](https://scrumguides.org/scrum-guide.html), November 2020 edition — Scrum Team, Sprint Goal, Product Backlog, Increment, Definition of Done, Scrum events.
7. [Scrum.org — Kanban Guide for Scrum Teams](https://www.scrum.org/resources/kanban-guide-scrum-teams) — adding flow practices and Kanban metrics while operating Scrum.
8. [Manifesto for Agile Software Development](https://agilemanifesto.org/) and [Principles](https://agilemanifesto.org/principles.html) — values, feedback, adaptability, and delivering working software.
9. Kent Beck & Cynthia Andres, *Extreme Programming Explained: Embrace Change*, 2nd ed. (2004) — TDD, Pair Programming, CI, and refactoring for rapid technical feedback.
10. John D. C. Little, "A Proof for the Queuing Formula: L = λW", *Operations Research* 9(3), 1961 — foundation of Little's Law.
11. Donald G. Reinertsen, *The Principles of Product Development Flow: Second Generation Lean Product Development* (2009) — queues, WIP, batch size, cost of delay, and product-development flow design.
12. [DORA — DevOps Research and Assessment](https://dora.dev/) — delivery performance metrics and research in the context of quality, reliability, and systemic improvement.
13. [Martin Fowler — Continuous Integration](https://martinfowler.com/articles/continuousIntegration.html) — frequent integration and automated verification to cut late integration defects.
