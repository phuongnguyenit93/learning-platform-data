# Handling Changes, Unfinished Work, and Sprint Cancellation Conditions

Just days into a Sprint, users report a critical bug, a partner alters an API contract, and a stakeholder asks for a new feature. By Sprint end, two Product Backlog Items remain unfinished. Such situations are common in software development; clinging to the initial plan at all costs ignores new information. Yet changing the Sprint Goal, skipping testing, or cancelling the Sprint on every shift destroys a stable working cadence.

**Scrum establishes a fixed time window to focus on a goal and learn, rather than turning planned items into an immutable contract.** During a Sprint, teams can clarify and negotiate scope as more is learned, but must never make changes that endanger the Sprint Goal or let quality decrease. When the Sprint ends, work not meeting the Definition of Done must be represented accurately and never counted as a completed Increment. In one exceptional case, **only the Product Owner has authority to cancel the Sprint if the Sprint Goal becomes obsolete**.

This lesson belongs to the **Scrum Events** chapter in the **AGILE_DEVELOPMENT** module. It connects Agile adaptability from early feedback, incremental delivery, and continuous improvement with the Product Backlog, user stories, Scrum accountabilities, Kanban workflow management, and XP quality practices. The goal is handling change transparently and responsibly, not merely memorizing rules.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish the **Sprint Goal**, **Sprint scope**, and **delivery plan**.
2. Explain which changes are allowed during a Sprint and the mandatory boundaries that must hold.
3. Handle new requests, urgent work, and surprises without arbitrarily breaking the Sprint Goal.
4. Decide how to handle Product Backlog Items that miss the Definition of Done when a Sprint ends.
5. Recognize accurately when a **Sprint Goal becomes obsolete** and who holds Sprint cancellation authority.
6. Describe the accountabilities of the Product Owner, Developers, and Scrum Master in those scenarios.
7. Communicate impact, forecasts, and risks to stakeholders based on evidence.
8. Apply these principles through a workshop-registration feature scenario.

## 2. Foundation: Sprints as a Cadence of Focus, Inspection, and Adaptation

According to the [2020 Scrum Guide](https://scrumguides.org/scrum-guide.html), the **Sprint** is the container for all other Scrum events, lasting **one month or less**. A new Sprint starts immediately after the conclusion of the previous Sprint. Sprints keep horizons short enough to bound risk, inspect progress toward the Product Goal, and adapt direction frequently.

Three elements to separate right from the start:

| Element | Question it answers | Workshop registration example | Degree of changeability |
| --- | --- | --- | --- |
| **Sprint Goal** | Why is this Sprint valuable? What shared outcome is the team aiming at? | Eligible learners register for an open workshop and receive accurate status | The Sprint's focus objective; never changed impulsively just to match a new task list |
| **Selected Product Backlog Items** | Which items were selected to advance toward the goal? | Workshop list, seat booking, confirmation status, notifications | Scope can be clarified and negotiated with the Product Owner as more is learned |
| **Plan in the Sprint Backlog** | How will Developers do the work and adjust as they go? | Integration order, storage design, concurrency tests, pairing | Developers adapt continuously based on progress and new discoveries |

The **Sprint Backlog** comprises the Sprint Goal, selected Product Backlog Items, and the Developers' actionable delivery plan. Developers are accountable for creating, updating, and self-managing the Sprint Backlog during the Sprint. The **Product Backlog** continues evolving and is ordered under the Product Owner's accountability.

### 2.1. Rules Keeping the Sprint Meaningful

During the Sprint:

- **No changes are made that would endanger the Sprint Goal.**
- **Quality does not decrease.**
- **The Product Backlog is refined as needed.**
- **Scope may be clarified and renegotiated with the Product Owner as more is learned.**

These rules coexist. Scrum neither forbids **changing a single line of the plan** nor grants **permission to cut quality whenever change arrives**.

### 2.2. The Sprint Goal Is Not the Sum of Every Item

Suppose the Sprint Goal is:

> **Eligible learners can register for an open workshop and receive reliable status.**

The team selected displaying workshops, booking a seat, updating status, and sending confirmation emails. After a few days, email integration proves far more complex than expected. If the system still meets the Sprint Goal through **in-app status** and email is not a mandatory condition of the goal, the team can discuss deferring email without violating commitments.

Conversely, **they cannot drop overbooking checks** and still claim to meet the Sprint Goal, because status would no longer be reliable. Distinguish:

- **Means and optional scope:** Can change while preserving the goal and quality.
- **Core conditions giving the goal meaning:** Cannot be dropped to inflate completion counts.

## 3. What Counts as Change During a Sprint?

Not every change shares the same nature or calls for the same response.

| Type of change | Example | Appropriate response |
| --- | --- | --- |
| **Requirement clarification** | Learners may cancel only before the roster cutoff | Clarify acceptance criteria; Developers update plan and consult Product Owner |
| **Discovered necessary technical work** | Need concurrency lock when one seat remains | Add to implementation to uphold quality; review scope and capacity |
| **Solution shift** | Switch from synchronous call to a queue after testing | Developers choose within architecture boundaries, consulting affected parties |
| **New feature proposal** | Business wants promo codes added | Product Owner weighs value and orders in Product Backlog; do not slip into Sprint automatically |
| **Critical bug or incident** | A learner can view another learner's registration | Follow incident response; surface risk and Sprint Goal impact immediately |
| **Changed dependency** | External notification provider alters its API | Verify impact, pick fitting option, and negotiate scope if needed |
| **Product objective invalidated** | Organization shuts down the entire workshop service | Product Owner assesses whether Sprint Goal is obsolete and needs cancellation |

A new request **does not automatically enter the active Sprint**. Nor is it blindly rejected: the Product Owner and team analyze urgency and impact, then decide within their respective accountabilities.

### 3.1. Distinguishing "New" from "Urgent"

A stakeholder may submit a request today and label it "urgent" simply because they just thought of it. Genuine urgency rests on evidence: users suffer real harm, a regulatory deadline approaches, delay carries heavy cost, or a time-bound window is closing.

When asked to add work, ask:

1. **Who is affected and how severely?**
2. **What happens if handled after this Sprint?**
3. **How does it relate to the Product Goal and Sprint Goal?**
4. **Is there a smaller or temporary safe alternative?**
5. **If we pull this in, what other work shifts out or what risk rises?**
6. **Who holds authority over priority decisions and related constraints?**

These questions avoid both extremes: rejecting every request under a "Sprint is locked" slogan, or pulling everything in without examining consequences.

## 4. Process for Handling Change When the Sprint Goal Remains Valuable

If the Sprint Goal remains useful and reachable, **adapt scope or execution before thinking about Sprint cancellation**.

### Step 1. Capture and Understand the New Information

Separate observed facts from assumptions. Example:

- **Fact:** Two concurrent booking requests can generate two confirmations for one last seat.
- **Assumption:** The bug only happens under heavy load.
- **What to check:** Under what conditions does it trigger, does it corrupt real data, and does fixing it require architectural change?

For security risks, data loss, or live incidents, **never wait until the next Daily Scrum to raise them**; use the proper incident-response channel immediately.

### Step 2. Check Against the Sprint Goal and Definition of Done

Ask:

> **Does this information change how we reach the Sprint Goal, or make the Sprint Goal itself no longer worth pursuing?**

If only execution changes, revisit design and task order. If a vital quality requirement is missing, fix it to satisfy the DoD. If the Sprint Goal has lost value in the current product context, bring it to the Product Owner to weigh **Sprint cancellation**.

### Step 3. Assess Impact on Capacity and Dependencies

Developers evaluate:

- Work in progress and unstarted items.
- Extra tasks needed to satisfy the DoD.
- Remaining Sprint capacity, including support and incidents.
- Dependencies on external people or services.
- Options to slice smaller while preserving value.
- Risks of keeping the plan unchanged.

Never use a hasty new estimate as an ironclad promise; state unknowns and confidence transparently.

### Step 4. Negotiate Scope Within Proper Accountabilities

Developers and the Product Owner explore options:

- Clarify or narrow one PBI's scope while still meeting the Sprint Goal.
- Defer non-essential enhancements.
- Split a large idea into a slice verifiable within the Sprint.
- Add mandatory technical work needed for quality.
- If an urgent item truly must enter, name explicitly what gets pushed out or deferred.

**Developers manage the plan in the Sprint Backlog; the Product Owner is accountable for Product Backlog ordering and collaborates on value/scope.** The Scrum Master supports transparency, Scrum understanding, and removing impediments — never rewriting the Sprint Goal unilaterally or assigning tasks.

### Step 5. Update Status and Communicate Decisions

Changes must appear in the Sprint Backlog and relevant artifacts, not merely in side chats with one person. If release forecasts or committed stakeholder expectations shift, the Product Owner and team communicate early with reasoning and options.

### Step 6. Continue Inspecting and Adapting

The Daily Scrum helps Developers inspect progress toward the Sprint Goal and adapt the plan. Deeper technical discussions happen outside the 15-minute event as needed. The goal is **catching risks early and bringing items genuinely to Done**.

~~~mermaid
flowchart TD
    A["New info or request mid-Sprint"] --> B{"Incident needing immediate action?"}
    B -->|"Yes"| C["Protect users, follow incident process; report impact"]
    B -->|"No"| D["Clarify need, risk, and evidence"]
    C --> D
    D --> E{"Sprint Goal still valid and valuable?"}
    E -->|"Yes"| F["Developers assess impact; negotiate scope with Product Owner"]
    F --> G["Adapt Sprint Backlog within authority; uphold DoD and Sprint Goal"]
    G --> H["Execute, verify, update forecast"]
    E -->|"No"| I["Product Owner evaluates cancelling Sprint"]
    I --> J{"Product Owner decides to cancel?"}
    J -->|"No"| F
    J -->|"Yes"| K["End cancelled Sprint, keep status transparent, plan next"]
~~~

This flowchart is a thinking aid, **not a formal procedure added onto the Scrum Guide**. For real incidents, protecting users and data is never delayed just because a Sprint is underway.

## 5. Changing Scope Is Not Changing the Sprint Goal

This is the single most critical distinction when handling change.

### 5.1. The Sprint Goal Is Shared Direction

The Sprint Goal gives the Scrum Team flexibility in how it works while staying **focused on one outcome**. If a team only holds 12 disconnected tasks without a goal, one blocked task makes the whole Sprint feel broken; nobody knows what to protect.

Example:

> **Sprint Goal:** Eligible learners self-register for an open workshop and receive accurate status.

The team can change **how status is displayed**, **how transactions are persisted**, or **implementation order** as long as the goal and quality hold. Replacing the entire goal with "build an executive dashboard" because a new manager asks for it is not a minor plan adjustment.

### 5.2. Three Contrasting Cases

| Scenario | Is the Sprint Goal still valuable? | How to handle |
| --- | --- | --- |
| Confirmation emails take longer than planned, yet in-app registration status satisfies the agreed core need | **Likely yes** | Negotiate deferring email if not mandatory for the goal |
| Testing catches an overbooking defect past capacity | **Yes**; implementation falls short | Fix and verify; defer optional polish rather than cutting quality |
| Organization formally shuts down the entire workshop service due to a strategy shift; registration will never be used | **Likely obsolete** | Product Owner evaluates Sprint cancellation, decides, and communicates |

**Never jump to conclusions from one isolated detail.** A confirmation email might be legally or operationally mandatory; in that case it cannot simply be dropped. Minimum viable scope always depends on the Product Goal, Sprint Goal, and verified constraints.

### 5.3. Do Not Use the Sprint Goal as an Excuse to Hide Bad News

If the Sprint Goal remains valid yet capacity falls too short to finish inside the timebox, **be transparent about forecasts and risks**, adjust scope where possible, and strive for quality Increments. Never extend a Sprint arbitrarily, and never declare the goal achieved when essential conditions remain unfinished.

Missing a goal forecast **does not automatically make the goal obsolete**. There is a clear line between **a valuable goal that proved hard to reach** and **a goal no longer worth pursuing**.

## 6. Handling Unplanned Urgent Work

Production outages, security vulnerabilities, or data loss can demand immediate action regardless of active Sprints. Scrum is never a reason to neglect users or bypass incident response.

### 6.1. Product-Protection First Flow

Suppose the workshop registration API accidentally lets users view someone else's booking:

1. **Assess and contain impact immediately** per incident protocol: verify, restrict access, or apply safe mitigations within authority.
2. **Notify accountable owners** in security, operations, product, and affected stakeholders.
3. **Clarify workload and impacted capacity**: who handles remediation, and which Sprint PBIs face delays?
4. **Developers adapt their plan**, coordinating with the Product Owner on order, scope, and forecasts.
5. **Verify the fix and data state** without skipping the DoD or release checks.
6. **Learn systemic root causes** in the proper incident review and improvement channels.

This integrates urgent work **alongside Scrum**, rather than claiming "every incident must wait until the Product Owner adds a PBI next Sprint."

### 6.2. Urgent Work Does Not Automatically Trigger Sprint Cancellation

A severe bug can drain remaining capacity and threaten reaching the Sprint Goal, yet **Scrum's criterion for cancelling a Sprint is not "a severe bug happened."** The question remains whether the Sprint Goal **became obsolete**. If the goal stays valuable, the Scrum Team responds to the incident, updates the Sprint Backlog, and keeps forecasts transparent.

### 6.3. Boosting Change Resilience with Kanban and XP

Teams can combine:

- **Expedite / urgent-work policy:** When normal flow may be interrupted, who approves, and how work in progress adjusts.
- **WIP limits:** Avoid opening more work while critical bugs remain unresolved.
- **Work item age and cycle time:** Spot items stalled too long.
- **Automated testing and continuous integration from XP:** Fix bugs, pivot approaches, and verify faster without sacrificing quality.

These complementary practices leave Scrum's core roles and rules intact while helping teams **run Scrum effectively under real pressure**.

## 7. Unfinished Work: What Does "Done" Mean?

In Scrum, a Product Backlog Item contributes to an **Increment** only when it meets the **Definition of Done (DoD)**. This is the commitment of the Increment, defining the required quality state.

**Code complete, merged, demoed on a laptop, or "90% done" does not automatically mean Done.** Everything hinges on meeting the agreed and enforced quality standard.

### 7.1. Distinguishing Real Completion States

| State at Sprint end | Counts as completed Increment? | How to handle |
| --- | --- | --- |
| Behavior finished, integrated, and verified per DoD | **Yes** | Part of Increment; releasable when relevant conditions fit |
| Code written yet missing required integration tests | **No** | Keep status transparent; continue work if still valuable |
| Functional behavior works yet security defect violates DoD | **No** | Do not mark Done; prioritize fix by risk |
| Part of a story is usable yet full PBI misses DoD | **Not for original PBI** | Check if a genuine standalone slice met DoD; never retroactively legitimize unverified parts |
| Needs post-release user feedback yet Increment met DoD | **Yes**, if all DoD rules satisfied | Plan measurement and adapt backlog once data arrives |
| PBI stopped because value vanished before completion | **No** for unfinished part | Keep stop transparent; remove or revise item in Product Backlog |

**The Sprint Review does not turn unfinished work into Done.** Per the Scrum Guide, work not meeting the Definition of Done cannot be released or even presented at the Sprint Review as part of an Increment. Teams can candidly discuss issues, remaining work, and risks, yet must never create the impression unfinished work meets product quality.

### 7.2. Why the Done Rule Matters So Much

If a team calls "code complete" Done for three Sprints and waits until Sprint four to test, reported velocity looks high while the product remains unsafe to ship. Unfinished work turns into a **hidden queue**, breaking forecasts and delaying value.

Conversely, counting Done only at a clear standard may yield lower counts yet reflects **true Increment-building capability**. In Agile, working software and real feedback outweigh unverified completion percentages.

## 8. What Happens to Undone PBIs When the Sprint Ends?

Sprints have fixed timeboxes. **Never extend a Sprint by two days just to finish planned tasks**, because doing so breaks Scrum's inspection-and-adaptation cadence.

Per the Scrum Guide, work failing to meet the DoD **returns to the Product Backlog for future consideration**, rather than becoming an Increment. Specific tool mechanics vary, yet core principles stay constant:

1. **State status honestly:** What met DoD, what did not, and what remains open.
2. **Separate work-in-progress from Increments:** Do not add unfinished items to Sprint completion totals.
3. **Return unfinished work to the Product Backlog for consideration:** The Product Owner owns ordering; Developers inform remaining effort and feasibility.
4. **Refine as needed:** Keep, split, rewrite, re-evaluate, or drop items no longer valuable.
5. **Plan the next Sprint from current priorities and capacity:** Never assume every unfinished item **must** automatically roll straight into the next Sprint.
6. **Learn from causes:** Inspect whether PBIs were too big, blocked by dependencies, misunderstood, short on quality, or slowed by excessive WIP.

### 8.1. Example: Unfinished "Cancel Workshop Registration" Story

At Sprint end, Developers built the cancel API yet did not test concurrent cancellation requests; seat-count accuracy remains at risk.

**Wrong approach:** Mark it Done as "90% complete," demo cancellation as ready at Sprint Review, and file a minor bug for the remaining 10%.

**Right approach:** Record clearly that the PBI missed the DoD. Only other DoD-compliant Increments count as finished. The Product Owner and Developers inspect remaining work, priority, and slicing options for the next Sprint. At Sprint Review, stay transparent on achievements and limits without presenting incomplete cancellation as Done.

### 8.2. Can the Completed Part Become a Smaller PBI?

A team can **honestly restructure the backlog** when a genuinely independent, useful slice already meets the DoD. For instance, if an oversized PBI "view and cancel registration" held two independent behaviors and **viewing one's own registration** was integrated, tested, and met the DoD, the team and Product Owner can clarify capturing that finished value while cancellation returns to the Product Backlog.

However, **never artificially split work after the fact** just to legitimize unsafe parts or count work-in-progress as an Increment. Any restructuring must reflect true status, real behavior, and full quality standards.

### 8.3. Can Done Increments Still Be Released?

Scrum does not force waiting for Sprint Review to release an Increment. Once an Increment meets the DoD and fitting release conditions, it can ship earlier. Similarly, one unfinished PBI **does not invalidate** other PBIs that genuinely met the DoD.

Still, **meeting the DoD does not replace every organizational release obligation**, such as legal approvals or risk-appropriate operational checks. Distinguish Increment completeness from the release decision for specific users.

## 9. When Can a Sprint Be Cancelled?

The 2020 Scrum Guide states the central condition:

> **A Sprint could be cancelled if the Sprint Goal becomes obsolete. Only the Product Owner has the authority to cancel the Sprint.**

This differs fundamentally from a Sprint "feeling hard," "missing target points," "getting new requests," or "running behind."

### 9.1. What Does "Sprint Goal Becomes Obsolete" Mean?

**Obsolete** means the goal is **no longer relevant or worth pursuing in the product's current context**, even if Developers could still finish the technical work.

Examples:

- The organization formally discontinues the product or service line the Sprint Goal serves.
- A regulation or binding decision takes effect rendering the Sprint's intended purpose impermissible or meaningless.
- Credible market/user evidence convinces the Product Owner the Sprint Goal yields zero value and direction must pivot completely.
- A strategic dependency is terminated so Sprint output will never be used — not merely harder to integrate.

**Not every strategic shift or negative feedback forces Sprint cancellation.** The Product Owner weighs whether a valuable goal can still be reached within the timebox by adapting scope or approach.

### 9.2. Reasons That Do Not Automatically Justify Cancelling a Sprint

| Situation | Why it does not automatically mean obsolete | Responses to consider first |
| --- | --- | --- |
| A PBI proves larger than expected | User objective may remain valid | Split smaller, negotiate scope, address risks |
| Two days left with multiple PBIs unfinished | Schedule slip differs from valueless goal | Keep forecast transparent, focus on DoD Increments, end on timebox |
| Stakeholder proposes a new feature | New requests rarely render active goals useless | Product Owner evaluates backlog order and timing |
| Partner API is slow | Needed outcome can still hold value | Explore alternatives, align dependencies, adjust scope |
| Production incident requires immediate fix | Urgent work lowers capacity without necessarily invalidating the goal | Respond to incident, update plan, reassess feasibility |
| Developers disagree on technical design | Disagreement is an engineering choice, not a lost goal | Gather evidence, test small option, coach collaboration |
| Velocity drops below last Sprint | Numbers never prove a goal lost meaning | Inspect context, work, and blockers; stop chasing points |

**A hard-to-reach goal** and **a valueless goal** are two different questions. Practically, a Sprint may conclude without achieving the Sprint Goal; that provides vital learning, not a reason to cancel the Sprint at the last minute.

### 9.3. Who Holds Decision Authority?

**Only the Product Owner** has authority to cancel a Sprint. Stakeholders, Developers, Scrum Master, and managers can supply evidence, discuss impacts, and recommend options, yet cannot **unilaterally declare cancellation** under Scrum.

The Scrum Master helps everyone understand cancellation criteria and facilitates transparent dialogue; Developers clarify work status, risks, and DoD-compliant Increments. Where organizational constraints like cost, legal, communications, or operations exist, the Product Owner coordinates with appropriate authorities to manage real-world impacts.

### 9.4. Sprint Cancellation Is Not a Daily Management Tool

Cancelling a Sprint disrupts cadence and focus, forces reviewing unfinished work, shifts coordination plans, and resets stakeholder expectations. Thus the Scrum Guide treats it as a response when the **Sprint Goal becomes obsolete**, not a "reset button" whenever delivery gets tough.

If an organization routinely cancels Sprints due to constantly shifting priorities, examine the Product Goal, Product Backlog governance, decision authority, and feedback cadence rather than treating cancellation counts as a badge of agility.

## 10. Handling Cancellation Transparently When the Product Owner Decides to Cancel

The Scrum Guide **prescribes no mandatory "cancellation ceremony."** The steps below are **practical guidance for managing consequences**, not new official Scrum events.

### Step 1. Communicate the Decision and Why the Goal Is Obsolete

The Product Owner explains:

- Which Sprint Goal is no longer worth pursuing?
- What information or decision invalidated the goal's value?
- What changes in product direction?
- Which stakeholders and dependent teams must be informed?

Clearly distinguish **goal obsolescence** from unrelated excuses like "ran out of time," "manager got frustrated," or "need to add more tasks."

### Step 2. Inspect What Genuinely Finished

Developers identify what met the DoD and can form a usable Increment, and what remains incomplete, defective, or operationally risky. Never erase work history simply because the Sprint was cancelled.

If an Increment is Done and remains valuable in the new direction, the team and Product Owner decide how to use or release it. Cancelling a Sprint **does not automatically make a DoD-compliant Increment unfinished**.

### Step 3. Review All Unfinished Work

Undone PBIs do not count as Increments; they are reconsidered in the Product Backlog. The Product Owner updates ordering around the new objective — keeping, editing, merging, splitting, or removing items rather than copying everything blindly into the next Sprint.

### Step 4. Secure Dependencies, Data, and Operations

If the team was mid-way through data migrations, config edits, or external integrations:

- Ensure system state remains safe and consistent.
- Identify changes already deployed or live.
- Decide whether to halt, roll back, or finish minimal technical safeguards to protect data.
- Inform dependent teams and operational owners.
- Document decisions and unresolved boundaries.

**Sprint cancellation must never excuse leaving a system in an unsafe state.** If a live incident exists, incident response still runs to completion.

### Step 5. Update the Product Backlog and Start the Next Planning Cadence

The Product Owner clarifies the Product Goal or new direction; the Scrum Team uses Sprint Planning to plan the next Sprint around a meaningful Sprint Goal. A cancelled Sprint ends early; **never drag it out or convert it into a goalless Sprint**.

### Step 6. Learn from the Decision

The team can briefly reflect on early warning signals, data quality behind product priorities, and how changes were communicated. This improvement check is helpful, yet **do not invent a rigid ceremony** forcing heavy bureaucracy onto cancellations.

## 11. Decision Table: Adapt, Let Finish, or Cancel Sprint?

| Question | Condition | Reasonable action |
| --- | --- | --- |
| Is the Sprint Goal still useful? | **Yes** | Continue Sprint; inspect adaptation options |
| Can work change while keeping Sprint Goal and DoD? | **Yes** | Developers adapt plan, negotiate scope with Product Owner |
| Is there an incident causing immediate harm? | **Yes** | Execute incident response, protect users; make Sprint impact transparent |
| Are some PBIs at risk of missing DoD before timebox? | **Yes**, goal still valuable | Focus on finishing vital items, never cut DoD; update forecast |
| Has the Sprint reached its end date with PBIs still undone? | **Yes** | End at timebox; undone work returns to Product Backlog for review |
| Is the Sprint Goal no longer worth pursuing? | **With evidence** | Product Owner weighs cancellation; other roles provide info |
| Did the Product Owner decide to cancel? | **Yes** | End early, inventory Done Increments and unfinished work, update backlog, plan next |

### A Contrasting Example

A team builds workshop registration and receives two updates:

1. **The email service goes down for three days.** Reliable registration remains useful; in-app status can serve users, email can follow later, and DoD holds. This is primarily a **scope and dependency adaptation** issue.
2. **The organization formally shuts down all workshops permanently.** Helping learners register for workshops has zero target users or expected value left. This **may satisfy Sprint cancellation conditions**, and the Product Owner holds authority to decide.

Both are "big changes," yet only the second clearly demonstrates **a potentially obsolete goal**.

## 12. Roles of Product Owner, Developers, and Scrum Master During Change

Scrum's three accountabilities collaborate on change without usurping one another's authority.

| Situation | Product Owner | Developers | Scrum Master |
| --- | --- | --- | --- |
| New request | Assesses value, orders Product Backlog, communicates constraints and expectations | Assesses feasibility, technical impact, capacity | Supports transparent dialogue and proper Scrum usage |
| Need scope change mid-Sprint | Discusses and negotiates scope to preserve Sprint Goal | Self-manages Sprint Backlog, adapts execution | Coaches self-management, helps clear impediments |
| Bug / necessary work found for DoD | Clarifies value and priority by impact; supports scope decisions | Verifies, fixes, never marks Done below standard | Protects transparency, helps remove impediments |
| Undone PBIs at Sprint end | Reorders Product Backlog for future | Reports status, risks, remainder, splitting options | Supports cause analysis and improvement |
| Sprint Goal risks obsolescence | Evaluates product objective and evidence | Supplies Increment status, capacity, technical cost | Helps everyone understand cancellation criteria and dialogue |
| Decision to cancel Sprint | **Sole authority to cancel** | Keeps Done vs. undone clear; secures safe system state | Supports communication, learning, and proper application |
| Planning next Sprint | Clarifies goal and ordered Product Backlog | Selects work, builds Sprint Backlog and plan | Keeps Sprint Planning effective and within timebox |

### 12.1. Avoid Turning the Scrum Master into the Change Boss

The Scrum Master is accountable for Scrum being understood and applied effectively, yet **neither decides value and cancellations instead of the Product Owner nor commands Developers on designs or task splits**.

A Scrum Master might ask:

- "Does this request genuinely make the Sprint Goal obsolete, or merely make execution harder?"
- "Which parts already met DoD, and which remain work in progress?"
- "Who holds authority to finalize this call and what evidence do they need?"
- "While keeping the Sprint Goal, what scope can we negotiate?"
- "What improvement prevents this from recurring next Sprint?"

That **supports decision capability** rather than turning the Scrum Master into an approver for every change.

## 13. End-to-End Scenario: Workshop Registration Sprint

A Scrum Team runs a two-week Sprint. The Product Goal is helping learners **find, register for, and manage workshops reliably**, cutting manual support load.

**Sprint Goal:** Eligible learners can register for an open workshop and receive accurate status.

Product Backlog Items selected in Sprint Planning:

| PBI | Desired value | Key condition |
| --- | --- | --- |
| A. Display open workshops | Learners see valid options | Seat availability accurate within supported scope |
| B. Register and confirm seat | Learners self-register | Never overbook capacity; enforce authorization |
| C. View own registration status | Learners know outcome | Cannot view other users' registrations |
| D. Send confirmation email | Cuts manual re-checking | Never send wrong status; depends on email service |

### Day 3: A UI Assumption Is Disproven

Early testers report they do not need a monthly calendar grid; they simply want a clear list of open slots on mobile.

**How to handle:** Product Owner weighs value; Developers simplify the UI slice. The Sprint Goal stays valuable. No reason to cancel a Sprint over a shifted UI assumption.

### Day 5: Last-Seat Race Condition Discovered

Testing shows two concurrent requests can confirm the exact same last seat. PBI B **fails a core quality condition**.

**How to handle:** Developers prioritize fixing consistency and verify concurrency scenarios. The team negotiates deferring part D if doing so preserves the Sprint Goal and complies with business obligations. Never mark PBI B Done while the bug exists.

### Day 7: Email Partner Announces API Change

Email integration will take extra time; the Product Owner and Developers review relying on in-app status and adding email later if core goal conditions are already met.

**How to handle:** Adapt the plan, record impact on PBI D and forecasts. **Scope adaptation** beats cancelling the Sprint while reliable registration remains valuable.

### Day 9: A Stakeholder Wants to Swap in an Admin Dashboard

A new request seeks a marketing analytics dashboard before next week's executive call. It may be useful, yet does not prove the current Sprint Goal became obsolete.

**How to handle:** Product Owner evaluates value and Product Backlog order; Developers state impact; Scrum Master facilitates dialogue. Do not replace the Sprint Goal with a dashboard merely because a senior stakeholder asked.

### Day 10: Sprint Ends with PBI D Still Missing DoD

Suppose A, B, and C meet the DoD; D has not passed email-failure handling tests.

**How to handle:**

- A, B, and C qualify as part of the Increment.
- D **is not counted Done or presented as a finished Increment**.
- D returns to the Product Backlog at an appropriate order; never forced blindly into next Sprint.
- The Sprint ends at its timebox. The team inspects outcomes at Sprint Review and improves at Retrospective.

### Alternative Scenario: Product Owner Learns Workshops Are Discontinued

If on day six the organization officially **terminates the entire workshop product**, leaving zero target users or future plan for registration, the Product Owner has grounds to view the Sprint Goal as obsolete.

Here, the Product Owner may **cancel the Sprint**. Developers inventory what is Done and secure system state; the Product Owner updates the Product Backlog for the new direction, while the Scrum Master helps everyone understand the call and maintain transparency. This differs **in kind** from a slow email API.

## 14. Sprint Ends: What Do Sprint Review and Sprint Retrospective Help Learn?

A Sprint is not judged solely by "did every PBI finish?". Scrum also inspects **achieved Increments, delivered value, reasons for variance, and next steps**.

### 14.1. Sprint Review: Inspect Outcomes and Adapt the Product Backlog

In Sprint Review, the Scrum Team and stakeholders discuss Sprint results and progress toward the Product Goal. Useful questions:

- Which Increments met the DoD and are usable?
- What new or improved capability do real outcomes give users?
- What changed in the environment?
- Which PBIs remain unfinished, carry risk, or lost value?
- Do the Product Backlog and priorities need updates?

**Sprint Review is not a mandatory release gate**, nor a meeting to "sign off" unfinished work missing the DoD. Teams can note incomplete items openly to share context, yet must never pitch them as finished Increments.

### 14.2. Sprint Retrospective: Improve Effectiveness and Quality

When unfinished PBIs recur across Sprints, inspect data and causes:

| Signal | Question to ask | Small improvement experiment |
| --- | --- | --- |
| Oversized PBIs | Is there a smaller user slice retaining full quality? | Slice smaller before Sprint Planning or during refinement |
| Review/testing bunched at end | Why doesn't verification happen alongside coding? | Integrate early; test slice by slice |
| High WIP, many items half-done | Are we opening new work instead of finishing old items? | Limit WIP and swarm on near-Done items |
| Unplanned requests cutting in without clear decisions | Do we lack an urgent-work policy and clear PO role? | Align on change triage and communicate impact |
| Cross-team dependencies causing waits | Who owns the dependency, and what signals/SLAs are needed? | Engage early; align integration policies and forecasts |
| Premature Done labels | Is DoD unclear or is volume pressure distorting behavior? | Clarify criteria, inspect quality data, ease wrong pressure |

A good Retrospective picks at least one actionable, verifiable improvement instead of writing "try harder next time."

### 14.3. Do Not Turn Undone Work into "Automatic Carryover Debt"

Rolling unfinished items into the next Sprint automatically obscures true backlog order and breeds false commitments. The Product Owner must re-evaluate **value, risk, and timing**; Developers assess **remaining work, slicing options, and capacity**. Sometimes the item keeps high priority; sometimes a newer option deserves priority first.

## 15. Managing Forecasts and Communication When Plans Shift

When changes strike, stakeholders usually ask "When will it finish?" and "What is affected?". Strong answers include **outcomes, known facts, impact, options, and next check-in time**, not an unconditional date promise.

### 15.1. Scope-Change Communication Template

~~~text
SPRINT GOAL:
NEW INFORMATION / EVIDENCE:
AFFECTED SCOPE OR RISKS:
PARTS MEETING DEFINITION OF DONE:
PARTS NOT YET MET:

OPTIONS:
- Keep goal, adapt implementation approach:
- Keep goal, negotiate deferring secondary item:
- Non-negotiable conditions or obligations:

DECISION AND ACCOUNTABLE OWNER:
CONDITIONAL FORECAST:
OPEN RISKS / DEPENDENCIES:
NEXT CHECKPOINT / CHANNEL:
~~~

This template is solely a suggestion, **not a mandatory Scrum artifact**. For minor shifts, updating the Sprint Backlog and talking directly may suffice. For incidents, legal rules, or partner commitments, use appropriate formal channels.

### 15.2. Concise Communication Example

> "Our Sprint Goal for reliable workshop registration remains valuable. Testing on day five caught a last-seat race condition, so the team is prioritizing fixing and verifying that path. Email confirmation risks missing the DoD this Sprint; the Product Owner and Developers agreed to consider deferring email if no mandatory commitment is broken. We will share test results and final completed scope at Sprint Review without claiming email is Done until verified."

This message shows **grounded decisions and quality accountability**, not excuses for a slipped plan.

### 15.3. Measure Without Chasing Raw Counts

Helpful measures:

- **Work item age** of active PBIs to spot stalled work.
- **Cycle time and throughput** under a consistent Done definition to watch flow.
- **Post-release defects and rework** to evaluate quality.
- **DoD completion rate** and non-completion reasons to sharpen slicing.
- **User outcomes** to verify whether Increments create value.
- **Dependency wait time and interruption frequency** to surface systemic barriers.

Never use story points, velocity, or completed PBI counts as individual bonus/penalty targets. Those metrics push teams toward unverified Done marks, artificial splitting, and hiding risks. Metrics must **power inspection and adaptation**, not replace the Sprint Goal and quality.

## 16. Common Misconceptions and Mistakes

| Misconception | Consequence | Accurate understanding |
| --- | --- | --- |
| "Once a Sprint starts, zero change is allowed" | Team ignores new insight, reacts slowly | Scope can be clarified and negotiated as more is learned, keeping Sprint Goal and quality intact |
| "Any stakeholder request must enter the Sprint immediately" | Sprint Goal loses focus, WIP spikes | Product Owner evaluates value and order; Developers assess impact |
| "Sprint Goal means completing 100% of selected PBIs" | Confuses goal with task list | Sprint Goal states a focused outcome; scope is a means toward it |
| "Missing planned points requires cancelling the Sprint" | Uses cancellation to hide forecast variance | Cancel only when Sprint Goal becomes obsolete, decided by Product Owner |
| "Scrum Master or department head can cancel a Sprint" | Violates Scrum authority | Only the Product Owner holds authority to cancel a Sprint |
| "To hit dates, skip testing" | Increments lack quality; user bugs rise | Quality must not decrease; clarify or defer optional scope |
| "90% coded equals 90% Done" | Misrepresents value delivery | A PBI contributes to an Increment only when meeting the DoD |
| "Unfinished Sprint means extending by a few days" | Destroys timebox and inspection rhythm | End Sprint on schedule; handle unfinished work transparently |
| "Undone PBIs auto-roll to the next Sprint" | Creates stale priorities and fake commitments | Return to Product Backlog for Product Owner and team review |
| "Sprint Review is signing off whatever was coded" | Hides incomplete work; misses feedback | Review inspects Increments and adapts direction; never replaces DoD |
| "Any incident forces Sprint cancellation" | Confuses capacity hit with obsolete goal | Respond to incident; weigh cancellation only if Sprint Goal truly turned obsolete |
| "Cancelling a Sprint deletes all code and forgets old work" | Wastes finished value; risks data | Inventory DoD Increments, secure system state, revisit backlog |
| "Change the Sprint Goal constantly to always report success" | Destroys focus and credible commitments | Protect direction inside Sprint; if obsolete, Product Owner weighs cancellation |
| "Demo half-baked work and ask stakeholders to approve" | Presents non-DoD work as an Increment | Keep incomplete status clear without calling it finished product |
| "More cancelled Sprints means more Agile" | Unstable rhythm, high coordination loss | Adapt from evidence; cancel only when conditions truly apply, never as a goal |

## 17. Short Response Protocol for Scrum Teams

To remember easily, apply **six questions** whenever change hits or work stays unfinished:

1. **What is the new fact?** Separate evidence from guesses.
2. **Is the Sprint Goal still valuable?** Never confuse hard-to-reach with obsolete.
3. **What must hold true to meet DoD and stay safe?** Never trade quality for schedule.
4. **Who holds authority over each decision?** Product Owner for value, backlog order, and Sprint cancellation; Developers for Sprint plan; Scrum Master for Scrum effectiveness.
5. **What scope, dependencies, and forecasts need updating?** Negotiate clearly and inform early.
6. **What evidence will we re-check and when?** Use Increments, feedback, and workflow data to adapt.

### Action-Selection Checklist

~~~text
[ ] Clarified new information and user impact
[ ] Confirmed whether Sprint Goal remains valuable or turned obsolete
[ ] Identified security, quality, and DoD constraints to uphold
[ ] Developers inspected Sprint Backlog and remaining work
[ ] Product Owner engaged where scope or priority negotiation is needed
[ ] Urgent risks handled under appropriate incident protocol
[ ] Undone work excluded from Increment claims
[ ] If Sprint ended, undone work returned to Product Backlog for review
[ ] Only Product Owner decided cancellation if Sprint Goal became obsolete
[ ] Affected parties received transparent updates and conditional forecasts
[ ] Set check-in point and opportunity to improve ways of working
~~~

The checklist is a **memory aid**, not an extra Scrum rule. Actions should fit actual risk and context.

## 18. Practice Exercise: Decisions Inside a Sprint

A Scrum Team runs a two-week Sprint for a learning platform. **Sprint Goal:** "Learners finishing a lesson can move to the appropriate next lesson with progress saved reliably."

Selected PBIs:

| ID | PBI | Status on day seven |
| --- | --- | --- |
| A | "Next Lesson" button | Integrated and verified per DoD |
| B | Save progress during network drops | Fixing duplicate-state bug |
| C | Daily study reminder notification | Coded, missing privacy checks |
| D | Progress analytics dashboard | Not started |

On day seven, four items surface:

1. A stakeholder wants to prioritize a learner leaderboard ahead of everything remaining.
2. Test data shows B's progress-loss bug impacts learners significantly.
3. The organization announces it will **discontinue the current learning platform**, migrating all users to another product, leaving progress saving on the old platform unused.
4. A manager suggests "skipping privacy tests on C to hit the deadline."

### Tasks

For each item, answer:

1. Does the Sprint Goal remain valuable? What additional evidence do you need?
2. Is this a scope adjustment, a quality risk, or a candidate for Sprint cancellation?
3. What do the Product Owner, Developers, and Scrum Master do, and who makes the final call?
4. Which PBIs already qualify as Increments and which are not Done?
5. If the Sprint ends normally on day ten with B, C, and D still short of DoD, how are they handled?
6. If the Product Owner cancels the Sprint due to an obsolete goal, what happens to A, B, C, D, and already-modified data?
7. How would you brief stakeholders to stay transparent without creating false commitments?

### Suggested Approach

**Item 1:** The leaderboard request does not automatically make the Sprint Goal obsolete. The Product Owner weighs value and Product Backlog order; Developers state Sprint Goal impact. Deferring it for later consideration makes sense unless genuinely urgent.

**Item 2:** Bug B directly threatens the Sprint Goal ("progress saved reliably"). Prioritize verifying and fixing it; consider deferring D or C if optional and free of core obligations.

**Item 3:** If the formal decision strips all value from the goal on the legacy platform, this is a **legitimate candidate for Sprint cancellation**. The Product Owner holds decision authority after confirming context and impacts — never act on unverified rumor alone.

**Item 4:** Never relax quality or privacy requirements. C **misses the DoD**; adapt scope or timing instead of pretending C is finished.

**If the Sprint finishes normally:** A counts as finished if it satisfied the DoD. B, C, and D remain undone, form no Increment, and return to the Product Backlog for reconsideration with no rule forcing them into the next Sprint.

**If the Sprint is cancelled:** The Product Owner communicates why the goal became obsolete. Developers keep A's Done status clear and leave ongoing B/C work in a safe state; the Product Owner re-evaluates all items under the new product direction. Data handling and privacy obligations still hold even when a Sprint is cancelled.

A strong response explains **why**, **who is accountable**, **what met DoD**, and **which facts drive the decision**, rather than simply picking "cancel" or "don't cancel."

## 19. Takeaways and Self-Check

Three principles to remember:

1. **Changes during a Sprint are handled through transparency and adaptation:** Developers can adjust their plan, and clarify or negotiate scope with the Product Owner as more is learned, as long as the Sprint Goal is not endangered and quality does not decrease.
2. **Work missing the Definition of Done is not a finished Increment:** At Sprint end, undone work is reconsidered in the Product Backlog rather than counted as results or automatically pushed into the next Sprint.
3. **Only the Product Owner holds authority to cancel a Sprint, centered on an obsolete Sprint Goal:** Schedule delays, oversized PBIs, or new requests do not by themselves justify cancellation.

Self-check:

1. How does the Sprint Goal differ from selected PBIs and the delivery plan in the Sprint Backlog?
2. Which changes are permitted during a Sprint, and what two core boundaries must hold?
3. Who is accountable for managing the Sprint Backlog? Who is accountable for Product Backlog ordering?
4. If an urgent security flaw surfaces mid-Sprint, must the team wait until next Sprint Planning to fix it?
5. Why does "coding finished, missing mandatory tests" fail to count as Done?
6. What happens to unfinished PBIs when a Sprint reaches its timebox?
7. Why should undone work not roll blindly into the next Sprint?
8. Distinguish a "hard Sprint Goal" from an "obsolete Sprint Goal" with an example.
9. Who has authority to cancel a Sprint, and what role does the Scrum Master play in that decision?
10. Does an Increment meeting the DoD lose its completed state simply because a Sprint gets cancelled?
11. What do Sprint Review and Sprint Retrospective help a team learn from changes and unfinished work?
12. How do you inform stakeholders when deferring scope while protecting quality and the goal?

Before deciding **to hold the plan, adapt scope, handle unfinished work, or cancel a Sprint**, ask: **"Does the Sprint Goal still create value, what software genuinely meets the Definition of Done, and who holds authority over the next decision?"** Those three questions help a Scrum Team adapt to change while staying reliable, focused, and accountable to users.
