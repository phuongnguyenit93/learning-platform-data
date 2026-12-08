# Developers Self-Managing Execution Plans and Adapting Daily

## 1. The big picture: self-management is not working arbitrarily

In Scrum, **Developers** are the Scrum Team members committed to creating any aspect of a **usable Increment** each Sprint. The term "Developers" in Scrum is not restricted to programmers: depending on the product, the group may include designers, testers, analysts, integrators, data specialists, or other needed disciplines. They share accountability for producing the Sprint's outcome rather than optimizing each individual title's output.

Two central ideas define this topic:

- **Self-managing the execution plan:** Developers decide *how* to turn selected Product Backlog Items (PBIs) into an Increment meeting quality standards; they organize work themselves, coordinate skills, and continuously update the **Sprint Backlog**.
- **Adapting daily:** Developers observe progress toward the **Sprint Goal**, detect new information, impediments, and risks, and adjust upcoming steps without waiting for a manager to reassign work.

This **does not mean** Developers may ignore product priorities, silently alter commitments, or lower quality standards. The Scrum Team shares a Sprint Goal; the Product Owner is accountable for value and effective Product Backlog management; Developers create and carry out the plan; the Scrum Master supports Scrum effectiveness.

For instance, a team building an online learning platform has a Sprint Goal: "learners can enroll in a free course and know for certain their enrollment succeeded." If the API is written yet UI and integration tests remain blocked, Developers work together to finish the value flow instead of everyone opening new tasks just to report "my part is done."

This mindset aligns with the **AGILE_DEVELOPMENT** module goals: incremental delivery, early feedback, stakeholder collaboration, and continuous improvement. User stories, backlogs, Scrum, Kanban, and XP engineering practices help Developers work adaptively; yet **Scrum does not mandate one specific task-breakdown method or tracking tool**.

## 2. What are Developers formally accountable for?

Per the Scrum Guide, Developers are always accountable for four areas:

1. **Creating a plan for the Sprint, the Sprint Backlog.**
2. **Instilling quality by adhering to a Definition of Done.**
3. **Adapting their plan each day toward the Sprint Goal.**
4. **Holding each other accountable as professionals.**

| Accountability | Observable behavior | What not to infer |
| --- | --- | --- |
| Creating the Sprint Backlog | Jointly reviewing selected work, deciding approach, splitting tasks when useful, surfacing dependencies | A manager assigning individual tasks to each person |
| Ensuring DoD | Testing, reviewing, integrating, and verifying the Increment per quality standards | "Coding done" equals "Done" while integration bugs remain |
| Adapting daily | Inspecting progress toward the Sprint Goal and adjusting order and collaboration | Waiting until the final day of the Sprint to acknowledge risk |
| Mutual professional accountability | Making progress transparent, swarming blockers, raising risks, giving evidence-based technical challenge | Using individual metrics for blame or competition |

**Self-management** in Scrum means the Scrum Team internally decides **who does what, when, and how** within its area of accountability. Developers are specifically accountable for crafting the detailed execution plan and turning it into an Increment. The team still operates within safety, legal, contractual, and organizational standards; self-management does not grant authority to override those constraints.

### 2.1. Self-managing teams vs. task-assigned squads

| Task-assigned squad | Self-managing Developers in Scrum |
| --- | --- |
| A manager statically assigns "An writes API, Binh tests," regardless of bottlenecks | Developers discuss allocation and rebalance to finish the goal together |
| Progress tracked by hours each person is busy | Progress inspected via Sprint Goal, Increment, and quality |
| When a task blocks, the assignee waits for orders | The person surfaces the blocker clearly and the team picks the next action |
| Every technical tweak waits for managerial approval | Developers adjust plans proactively within their authority and agreements |
| "My part is done" counts as fulfilling contribution | Everyone cares whether the item meets DoD and delivers value |

No single individual has to excel at every specialty. **Team-level self-management** requires sufficient combined capability and practical coordination: knowing when to involve testing experts, domain specialists, security reviewers, or environment owners.

## 3. Distinguishing Developers, Product Owner, and Scrum Master accountabilities

Scrum defines **one Scrum Team** consisting of **one Product Owner, one Scrum Master, and Developers**. There are no formal hierarchies or sub-teams *within a Scrum Team* as defined by Scrum, even though an organization may maintain separate job titles and HR reporting lines.

| Area | Developers | Product Owner | Scrum Master |
| --- | --- | --- | --- |
| **Product value and Product Backlog** | Contribute technical insight, risks, slicing options | Accountable for maximizing value and effective Product Backlog management, including ordering | Support understanding and applying Scrum for effective backlog management |
| **Sprint Goal** | Collaborate with the Scrum Team to craft a realistic Sprint Goal | Collaborate with the Scrum Team to clarify why the Sprint is valuable | Support effective events and collaboration |
| **Selecting PBIs for the Sprint** | Select in discussion with the Product Owner based on capacity and understanding | Discuss priorities, goals, and clarify PBIs | Support an effective Sprint Planning event |
| **Execution approach** | Decide technical plan, collaboration, and task order within the Sprint | Provide product insight without assigning tasks to Developers | Coach and support self-management without running daily tasks |
| **Daily adjustments** | Inspect Sprint Goal progress and update Sprint Backlog | Clarify needs and negotiate scope when required | Support impediment removal and Scrum effectiveness |
| **Increment quality** | Adhere to Definition of Done and share Increment accountability | Care about impact on product value and needs | Support proper Scrum use and improvement |

**Never confuse "Product Owner decides product priority" with "Product Owner dictates every detail of Developer work."** The Product Owner provides value direction and manages the Product Backlog; Developers choose PBIs they can complete in the Sprint and craft their execution plan. Both collaborate whenever new insights emerge.

**The Scrum Master is not a daily status collector handing out next tasks.** The Scrum Master helps the team and organization understand Scrum, build self-management, remove impediments, and keep events valuable. If the Scrum Master or Product Owner is actively working on items in the Sprint Backlog, they join the Daily Scrum **as Developers for that work**, not to supervise others.

## 4. The Sprint Backlog: a plan created and updated by Developers

The **Sprint Backlog** is a Scrum artifact composed of three parts:

| Component | Question | Who primarily shapes it? |
| --- | --- | --- |
| **Sprint Goal** | **Why** is this Sprint valuable? | Whole Scrum Team collaborates in Sprint Planning |
| **Selected Product Backlog Items** | **What** will we do toward the goal? | Developers select in discussion with the Product Owner |
| **Actionable plan** | **How** will the Increment be delivered? | Developers create, evolve, and adapt it |

The Sprint Backlog is **a plan by and for the Developers**. It provides a highly visible, real-time picture of the work Developers plan to accomplish to achieve the Sprint Goal. As the team learns more, the plan is updated throughout the Sprint.

### 4.1. Sprint Backlog example for an online learning platform

**Illustrative Sprint Goal:**

> "Logged-in learners can enroll in a free course, receive accurate confirmation, and see the course in their learning list."

**PBIs selected after discussion with the Product Owner:**

1. Learners enroll in a free course under clarified business rules.
2. Learners receive accurate confirmation status, including when requests fail.
3. Learners see the newly enrolled course in their course list.

**Initial plan proposed by Developers:**

| Slice or activity | Target outcome | Dependencies / questions to check |
| --- | --- | --- |
| Align on valid and invalid enrollment examples | Testable acceptance criteria | Duplicate-enrollment rules and course status |
| Build enrollment slice from UI to service and database | Real enrollment persistence, not fake UI | Access control, duplicate-click handling |
| Integrate confirmation and error handling | Never display false success when service fails | Data state, network errors, and retries |
| Display course in learning list | Learner sees enrollment result | Data sync and account-level permissions |
| Review, test, integrate, and verify DoD | Usable Increment | CI, regression, security, and quality standards |

Plans do not have to be chopped into rigid per-role tasks. Developers can pair, work by vertical slices, or pivot together to clear review queues. **Splitting UI, API, and database into three isolated tracks does not automatically produce usable value.**

### 4.2. The Sprint Backlog is not a contract frozen at Sprint start

Scrum relies on **inspection and adaptation**. During the Sprint:

- No changes are made that would endanger the Sprint Goal.
- Quality does not decrease.
- The Product Backlog is refined as needed.
- Scope may be clarified and renegotiated with the Product Owner as more is learned.

For example, Developers initially planned to send a confirmation email immediately upon enrollment. During integration, they discover the email service is unstable and email is not essential for learners to **know for sure** their enrollment succeeded inside the app. Developers talk with the Product Owner about prioritizing clear in-app confirmation, ensuring accurate data, and moving email to a later item **if compatible with the Sprint Goal and product agreements**.

If email is a mandatory commitment for this release or tied to an external obligation, it cannot simply be dropped. Decision rights and change impacts must be clarified explicitly.

## 5. Daily Scrum: the Developers' inspect-and-adapt checkpoint

The **Daily Scrum** is an event for the Developers of the Scrum Team, **timeboxed to 15 minutes**, held at **the same time and place every working day of the Sprint** to reduce coordination complexity.

The purpose of the Daily Scrum is:

> **Inspect progress toward the Sprint Goal and adapt the Sprint Backlog as necessary, adjusting the upcoming planned work.**

The Daily Scrum is not a roll call or individual reporting session for managers. Developers can select whatever **structure and techniques** they want, so long as their Daily Scrum focuses on progress toward the Sprint Goal and produces an actionable plan for the next day of work.

### 5.1. What should be inspected in the Daily Scrum

1. **How viable is the Sprint Goal?** Which outcomes are verified, and what is still missing for users to receive value?
2. **Which work is closest to Done?** Can we prioritize finishing, reviewing, testing, or integrating before starting new items?
3. **Are there new impediments or shifting assumptions?** E.g., test environment down, unclear business rule, new security requirement.
4. **How must today's plan adapt?** Who pairs with whom, new work order, how to clear bottlenecks, or questions for the Product Owner.
5. **What needs to be transparent on the Sprint Backlog?** New tasks, blocked items, risks, and plan adjustments.

### 5.2. The traditional three questions are not a mandatory rule

Many teams know the three questions:

1. What did I do yesterday?
2. What will I do today?
3. Do I have any blockers?

These questions can help in certain contexts, yet **the Scrum Guide does not mandate a three-question script**. If everyone simply recites past activity without checking Sprint Goal impact or adapting the plan, the meeting misses its purpose.

An alternative, work-focused discussion:

> "To achieve the Sprint Goal, which items are still missing? Which item should we finish together first? What is blocked? How should our plan for the next 24 working hours differ from yesterday?"

Distributed teams can inspect the live Sprint Backlog or update item notes beforehand so the 15 minutes go toward **making decisions** rather than reading status aloud. Even so, async updates do not automatically replace the Daily Scrum when practicing Scrum.

### 5.3. Example of a goal-focused Daily Scrum

**Sprint Goal:** Learners enroll in a free course and see accurate confirmation.

**Context before the meeting:**

- Enrollment API is integrated with the database and passes unit tests.
- End-to-end UI testing found double-clicking Enroll can create duplicate records.
- A course-list UI PBI is waiting for review.
- One member plans to start a new search feature barely connected to the current Sprint Goal.

**Illustrative discussion:**

> **Developer A:** "Enrollment doesn't meet DoD yet because retries create duplicates. If we don't fix this, the Sprint Goal fails."  
> **Developer B:** "I was about to start search, but I can help test duplicate clicks and review the enrollment changes instead."  
> **Developer C:** "I'll fix consistency in the service; I need someone to test with integrated data and mobile."  
> **Developer D:** "I'll finish the course-list review, then help with end-to-end testing."  
> **Whole group:** "Today's priority is getting enrollment to Done; hold off on search. Update Sprint Backlog with the bug-fix and test steps."

**Desired outcome:** Clear actions and collaborators, updated plan. The meeting does not turn into a 45-minute debugging session; Developers can schedule detailed follow-up work right afterward with whoever needs to join.

### 5.4. The Daily Scrum is not the only time plans can adapt

If a critical security bug surfaces at 2:00 p.m., Developers do not wait until next morning's Daily Scrum to react. During the Sprint, they frequently coordinate further to adapt to new information and adjust plans throughout the day.

Distinctions to keep clear:

- **Daily Scrum:** Timeboxed daily event to inspect and adapt the plan.
- **Follow-up work after Daily Scrum:** Technical deep dives, bug fixing, reviews, design, or clarifying rules with relevant people.
- **Sprint Retrospective:** Inspecting and improving *how the team works* between Sprints, distinct from daily execution adjustments.
- **Sprint Review:** Inspecting outcomes and adapting product direction with stakeholders, not a replacement for the Daily Scrum.

## 6. A practical daily adaptation cycle

Developers can follow this loop to keep work anchored to the Sprint Goal:

~~~mermaid
flowchart TD
    A["Check Sprint Goal and current Sprint Backlog"]
    B["Inspect Increment, progress, and real evidence"]
    C["Spot blocked work, risks, and changes"]
    D["Choose action advancing the Sprint Goal"]
    E["Update Sprint Backlog and coordinate execution"]
    F["Review, test, and integrate per DoD"]
    A --> B --> C --> D --> E --> F
    F -->|"Feedback or new info"| A
~~~

### Step 1 — Check the goal before looking at task lists

Ask: "If every individual task currently open finished right now, could a learner actually enroll?" If the answer is no, identify the missing **value slice** rather than counting tasks.

### Step 2 — Inspect real evidence

What actually passed tests? Does any Increment truly meet DoD? Is an integration bug blocking the main flow? How fast is work finishing? Avoid relying solely on self-reported completion percentages.

### Step 3 — State impediments alongside their impact

Instead of saying "I'm blocked," state:

> "Enrollment tests cannot run in staging because we lack a service account. This blocks verifying the main flow and DoD. We need access or an approved alternate environment."

Specific facts tell others what action to take.

### Step 4 — Choose a small-enough adjustment

Developers might shift someone to unblock reviews, split an oversized PBI together, add integration tests earlier, reorder tasks, or schedule a quick call with a business expert. If PBI scope needs changing, partner with the Product Owner.

### Step 5 — Update the Sprint Backlog

Record the adjusted plan just enough to stay clear: added/dropped tasks, active pairs, blockers, risks, and next steps. The Sprint Backlog does not require a heavy ticketing tool; physical boards, digital boards, or simple trackers all work as long as they stay **transparent and easy to update**.

### Step 6 — Verify the Increment, not just activity

Execute and check results: is code integrated, did required tests pass, are acceptance criteria met, is DoD satisfied? If not, keep adapting the plan.

## 7. Making decisions when work drifts off plan

### 7.1. A PBI turns out larger than expected

Suppose the "Course enrollment" story grows due to complex duplicate-handling rules. Developers can:

- Split it into smaller vertical slices that deliver value and can be verified.
- Explore the simplest solution satisfying mandatory rules.
- Ask the Product Owner to clarify value and scope priorities.
- Adjust pairing or shift focus to the bottleneck by deferring lower-priority work.

**Never** mark UI "coding complete" as Done while critical data-protection work remains unfinished. If part of a feature must be dropped, discuss it with the Product Owner while protecting the Sprint Goal, DoD, and external commitments.

### 7.2. A business change appears mid-Sprint

Pilot users say they want in-app enrollment confirmation rather than email alone. Developers should ask:

1. Does this change help or alter the meaning of the Sprint Goal?
2. Which core rules must be confirmed with the Product Owner and authorized owners?
3. What fits inside remaining capacity without compromising DoD?
4. If pulled in, what existing work gets impacted?
5. Can we deliver a small valuable piece, gather feedback, and continue next Sprint?

Scrum discourages quietly shifting the Sprint Goal for every new request. Yet it also never demands freezing every PBI detail as teams learn. **Scope may be clarified and renegotiated with the Product Owner**, as long as the Sprint Goal is not endangered and quality does not drop.

### 7.3. A team member is unexpectedly absent

A self-managing team does not automatically force the absent member to work overtime later. Developers update realistic capacity, redistribute feasible work, transfer essential context, and assess impact on the Sprint Goal. If selected scope is no longer achievable, talk with the Product Owner early.

This illustrates why **knowledge should never sit inside one person's head**, though it does not require everyone to know everything. Pairing, reviews, concise documentation, and cross-training reduce that risk over time.

### 7.4. Urgent production incident

The team may have to handle a severe incident under approved response policies. Developers determine capacity consumed, impact on the Sprint Goal, work in progress, and coordination with the Product Owner or operations. Never treat incident response as "free work" compensated by mandatory overtime.

### 7.5. The Sprint Goal genuinely becomes obsolete

If the Sprint Goal becomes **obsolete**, Scrum permits **cancelling the Sprint**, and only the **Product Owner** has the authority to cancel it. This differs completely from a slow task or a PBI needing splitting; Developers do not declare a Sprint cancelled merely because progress got tough.

## 8. Protecting the Definition of Done while adapting

In Scrum, the **Definition of Done** is a formal description of the state of the Increment when it meets the quality measures required for the product. If a Product Backlog Item does not meet DoD, **it cannot be considered part of an Increment**.

For the course-enrollment story, illustrative checks might be:

| Area | What to verify | Common pitfall |
| --- | --- | --- |
| Primary behavior | Learner enrolls successfully and sees course in list | Testing only the button click |
| Error handling | No duplicate records, no false success messages | Using happy path to hide critical edge errors |
| Access control | Users modify only their own authorized enrollments | Hiding a UI button without checking backend service |
| Integration | UI, API, database, and confirmation work together | Components run separately while real end-to-end fails |
| Testing and quality | Applicable checks, reviews, and quality bars pass | Pushing mandatory tests to next Sprint |
| Operations | Error observability and required deployment steps ready per standard | Only runs on a developer laptop |

These are **examples**, not a universal DoD imposed by Scrum. If the organization enforces a DoD standard, the Scrum Team must meet it; if not, the Scrum Team creates an appropriate DoD for the product. When multiple Scrum Teams work on one product, they must mutually define and comply with one shared Definition of Done.

**Responsible adaptation** typically means:

- Reducing or adjusting **scope** when needed, never lowering **quality standards**.
- Finishing one useful slice instead of opening multiple unfinished ones.
- Testing and integrating throughout the Sprint, not treating them as last-day tasks.
- Surfacing real technical debt or risk, clarifying when to address it and its impact on plans.

If a PBI misses DoD, it cannot be presented as part of a finished Increment or released/claimed Done simply because the Sprint ended. The team reports true status, clarifies remaining work, and adjusts the backlog accordingly.

## 9. What data helps Developers adapt daily?

A useful Sprint Backlog keeps real progress transparent. Alongside direct conversation, Developers can watch these signals:

| Signal | Question it helps answer | Limits to remember |
| --- | --- | --- |
| **PBIs meeting DoD** | Do we have a quality Increment supporting the Sprint Goal? | Not all PBIs carry equal value or size |
| **Work in Progress (WIP)** | Have we opened too many items concurrently? | Requires consistent workflow-state boundaries |
| **Work item age** | Where is active work sitting unusually long? | High age prompts investigation, not blaming people |
| **Cycle time** | How long does an item take from start to Done? | Historical averages do not guarantee an individual story's duration |
| **Blocked work** | What is stopping items from moving toward Done? | Must record impact and who can help |
| **Review / testing queues** | Can we shift capacity to finish near-Done items? | Optimizing closed ticket counts can distort goals |
| **CI health & integration failures** | Are quality issues blocking the Increment? | Green builds do not prove business value |
| **User or PO feedback** | Did new insights change ordering or approach? | Must assess impact on Sprint Goal and decision authority |

**Burndown charts, burnup charts, Kanban boards, or story points** can help if the team finds them useful, yet Scrum mandates no single progress chart. Metrics are observation aids, never substitutes for technical collaboration and inspecting real Increments.

### 9.1. Example of spotting risk early

Suppose a Sprint runs 10 working days. On day six, the team observes:

- Three PBIs are Done, yet do not form a **complete enrollment flow**.
- Two PBIs sit in progress waiting for review and integration testing.
- One new item was just opened with little direct link to the Sprint Goal.

Reporting "3/6 PBIs complete" sounds like 50%, yet **is insufficient to conclude the Sprint Goal is 50% complete**. Developers should examine whether the Done pieces combine into the needed user outcome, then adapt their plan to finish the missing flow.

### 9.2. Avoid using velocity as an individual measure

In Scrum, **velocity and story points are not mandatory**. If used for forecasting, never turn them into individual reward/punishment KPIs. Developers need incentives to help one another finish, share knowledge, and raise real risks; comparing individuals by closed points encourages hiding trouble or gaming task splits.

## 10. Self-management across a hypothetical Sprint

Follow a two-week Sprint of a Scrum Team building course enrollment. Four Developers bring UI, service, testing, and integration skills; the Product Owner regularly clarifies business rules; the Scrum Master supports practices and impediments.

**Sprint Goal:** "Logged-in learners enroll in a free course and receive reliable confirmation."

### Day 1 — Initial planning

Developers select feasible PBIs in discussion with the Product Owner. The whole Scrum Team crafts the Sprint Goal; Developers sketch verifiable slices and plan reviews, integration, and testing.

**Risk:** Rules for re-enrolling in a previously taken course are unclear. Developers log the question and schedule a chat with the Product Owner rather than guessing product rules themselves.

### Days 2–3 — Early technical feedback

UI and service connect for a thin slice; tests uncover a potential duplicate-record issue. Developers add tests and fix handling in the service layer. The Sprint Backlog updates tasks and impacts.

**Self-managing decision:** Hold off starting a low-urgency UI story; two members pair to fix the enrollment flow.

### Day 4 — Business dependency surfaces

The Product Owner clarifies that a learner may re-enroll after cancellation under specific rules. Developers ask for main and edge examples and check impact on acceptance criteria and tests.

**Collaborative decision:** Product Owner confirms rules; Developers pick implementation and update the Sprint Backlog. If scope expands, both discuss trade-offs rather than assuming new work comes free.

### Days 5–6 — Review queue grows

Two pull requests waiting for review block integration testing. Daily Scrum flags this as a Sprint Goal risk. Developers shift capacity to reviews, lower WIP, and finish slices closest to Done.

**Expected outcome:** Less work in progress and an enrollment flow verified in staging.

### Day 7 — Environment failure

The test environment cannot reach the enrollment service. Developers note impact, try valid workarounds, and reach out to authorized owners. The Scrum Master helps clear organizational blockers as needed.

**What not to do:** Mark stories Done before mandatory tests actually run.

### Days 8–9 — Finishing the core slice

The team verifies enrollment, duplicate clicks, and permissions. A side idea ("send study reminder email") has not met DoD and is non-essential for the Sprint Goal; the team and Product Owner decide to handle it appropriately in the backlog.

**Evidence:** A usable Increment meeting DoD for the core behavior.

### Day 10 — Review and Retrospective

At Sprint Review, the Scrum Team and stakeholders inspect outcomes and discuss enrollment feedback. At Sprint Retrospective, the team examines why reviews stalled and why staging proved unstable, picking an improvement for next Sprint.

**Lesson:** The plan changed several times not because the team "couldn't plan," but because they **adapted based on learning**, stayed focused on the Sprint Goal, and protected quality.

## 11. How do Scrum, Kanban, and XP support one another?

These approaches are not mutually exclusive. Scrum defines accountabilities, events, and artifacts; Kanban offers ways to visualize and improve flow; XP emphasizes rapid feedback and engineering discipline.

| Practice | How it supports Developer self-management | Distinction to keep |
| --- | --- | --- |
| **Scrum: Sprint Backlog** | Keeps Developer plan transparent and updated toward Sprint Goal | Scrum artifact, not a manager's assigned task list |
| **Scrum: Daily Scrum** | Daily cadence to inspect and adapt plans | Not a status meeting for PO/managers |
| **Kanban: WIP limit** | Encourages finishing open work and shrinking queues | No universal fixed WIP limit mandated across Scrum Teams |
| **Kanban: Work item age, cycle time** | Highlights aging items or slow steps | Keep boundaries consistent; never blame individuals |
| **XP: Pair programming** | Supports collaboration, knowledge sharing, hard problems | Not mandatory for every single task |
| **XP: TDD and automated tests** | Gives fast feedback on edits and lowers regressions | Does not replace acceptance criteria and DoD |
| **XP: CI, refactoring, small releases** | Cuts integration risk, makes plan changes safer | Must fit system architecture and release policies |

A team can use a Kanban board to display the Sprint Backlog, limit WIP, and leverage automated testing inside Scrum. **Adopting complementary practices does not alter Scrum's formal accountabilities**, provided they strengthen rather than undermine core elements.

## 12. Self-management in distributed or multi-specialty teams

A Scrum Team working remotely, across time zones, or sharing environments with other teams can still self-manage, provided they clarify:

- **Visible goals and status:** Sprint Goal and Sprint Backlog are easy to reach, and key decisions are recorded.
- **Coordination rhythm:** Daily Scrum happens at an agreed consistent time and place; work updates are not saved exclusively for the call.
- **Impediments:** Clear channel to log blockers, helpers, and escalation paths for issues exceeding team authority.
- **Focus time:** Never assume every message demands instant off-hours replies.
- **Shared quality:** All specialties collaborate toward Increments meeting DoD, avoiding throwing "code done" over the wall to testing.
- **Decision rights:** Developers decide how to work; Product Owner clarifies value/scope; security, contractual, or ops issues exceeding authority route to proper owners.

### Example: asynchronous decisions without misalignment

When two Developers sit in different time zones, one posts to the Sprint Backlog:

> "Enrollment confirmation is blocked because the service returns inconsistent statuses. I propose writing reproduction tests and handling statuses in the service layer first. Need whoever works with the integration system to confirm when staging is ready. This affects the enrollment PBI and Sprint Goal."

The teammate in the other time zone sees the context, prepares tests, and responds during their workday. Whenever business decisions are affected, the team explicitly marks what needs Product Owner clarification instead of guessing from silence.

Self-management is not "figuring everything out alone." It requires proactively **asking for help, deciding within proper authority, and escalating transparently when needed**.

## 13. Common misconceptions

**1. "Developers means only programmers."** In Scrum, Developers is the accountability for creating the Increment; it can include any other specialty needed to build product outcomes.

**2. "Self-managing means we don't need a Product Owner."** Developers still need clarity on product value, Product Backlog order, and business rules from the accountable role.

**3. "The Product Owner assigns tasks daily to ensure progress."** Scrum gives execution organization and planning to Developers; the Product Owner manages the Product Backlog and maximizes value.

**4. "Daily Scrum is a status report to the Scrum Master."** The event is for Developers to inspect progress toward the Sprint Goal and adapt the Sprint Backlog; the Scrum Master supports, not collects status.

**5. "You must answer yesterday/today/blockers."** That is just one optional technique. Scrum prescribes no single format.

**6. "Once set, the Sprint Backlog cannot change."** Developers update the plan as they learn; scope changes coordinate with the Product Owner while protecting the Sprint Goal and DoD.

**7. "Everyone just finishes their own ticket."** Scrum aims for a usable Increment; clearing review, testing, and integration queues is Developers' shared responsibility.

**8. "Higher task % complete means the Sprint Goal is safe."** Task counts cannot substitute for assessing value and Increments meeting DoD.

**9. "Quality can be trimmed to hit Sprint end."** In Scrum, quality never decreases during a Sprint; unfinished work missing DoD is not part of a completed Increment.

**10. "Every problem must wait for the Daily Scrum."** Developers can collaborate, adapt plans, and handle incidents whenever needed during the day, not only during one event.

**11. "The Scrum Master is responsible for fixing every technical bug."** The Scrum Master supports Scrum effectiveness and impediment removal; Developers organize technical work and seek proper help when needed.

**12. "If the Sprint Goal looks hard, Developers cancel the Sprint."** Only the Product Owner has authority to cancel a Sprint when the Sprint Goal becomes obsolete. Tough progress first calls for inspection, adaptation, and proper communication.

**13. "Velocity is a KPI for grading individual Developers."** Velocity is not required by Scrum and never measures personal value; pressuring with it distorts teamwork.

**14. "Scrum forbids Kanban or XP."** Teams can adopt complementary flow and engineering practices so long as they do not break Scrum's accountabilities, events, artifacts, and commitments.

## 14. Case exercise: Daily Scrum turning into a status meeting

A Scrum Team building online learning features has four Developers, one Product Owner, and one Scrum Master. The two-week **Sprint Goal** is:

> "Logged-in learners can complete a short quiz and view accurate results."

On working day six:

- Developer A finished coding the grading API but has not run integration tests with the UI.
- Developer B finished the quiz-submission UI and found the returned payload differs from the agreed format.
- Developer C is building extra advanced analytics reports not essential to the Sprint Goal.
- Developer D is preparing tests but waiting on environment access and test data.
- A manager facilitates the Daily Scrum asking "How many hours did each of you work yesterday? Which task must each do today?", while the Scrum Master simply writes down who is behind.

### Questions

1. Which signs show the Daily Scrum has lost its purpose?
2. How should Developers adapt today's plan to boost chances of meeting the Sprint Goal?
3. Who holds authority to decide **how the API integrates with the UI**? Who helps clarify **score meaning and grading rules**?
4. What must be verified before the quiz story counts as Done?
5. If a new request to "email score reports" arrives mid-Sprint, how should the team handle it?
6. Write a brief Sprint Backlog update with concrete actions for the next day.

### Suggested solution

**Question 1:** The discussion focuses on individual hours and managerial task assignment rather than inspecting progress toward the Sprint Goal and crafting an actionable Developer plan. Integration and testing risks are not converted into shared actions.

**Question 2:** Developers can pause the non-essential analytics work, align on the API format together, and fix and test the "take quiz → submit → grade → view result" flow. Two members pair on test data and environment access; WIP and blocked work are updated.

**Question 3:** Developers decide technical integration approaches within system standards. The Product Owner or appropriate business representative clarifies grading rules and what learners must see. If special approval authority applies, engage the right owner.

**Question 4:** Check acceptance criteria for main and error scenarios, verify accurate scoring, access permissions, and resubmission behavior, pass integration tests, and meet all Definition of Done requirements. "API runs" and "UI renders" separately are not enough.

**Question 5:** Discuss value and urgency with the Product Owner, checking impact on the Sprint Goal, capacity, and DoD. Put it on the backlog or renegotiate selected scope if appropriate. Do not absorb it and assume overtime or skipped tests.

**Question 6 — Sample update:**

| Item | Updated status | Next step coordinated by Developers |
| --- | --- | --- |
| Grading API | Integrating | A and B align on payload format and run end-to-end flow |
| Quiz submission UI | Verifying | B updates error response handling; A assists data checks |
| Grading tests | Partially blocked | D and C prepare test data, clarify environment access |
| Advanced analytics report | Deferred | C helps clear test bottleneck; discuss priority with Product Owner |
| Sprint Goal | At risk, active focus | Re-check complete flow and DoD at next sync |

This table reflects real actions; **it is not a mandatory Sprint Backlog format**. Decisions must be agreed by Developers and updated as new information arrives.

## 15. Self-practice exercise: running a 15-minute Daily Scrum

Suppose your team uses a board:

~~~text
To Do:       Add study reminder emails
In Progress: Create enrollment | Show confirmation | Course list
Review:      Check access permissions
Blocked:     Test enrollment flow due to missing sample data
Done:        Basic enrollment record creation
~~~

The Sprint Goal is "learners enroll in a course and know the enrollment result reliably."

Within **15 minutes**, try doing:

1. State in one sentence the user outcome still missing to meet the Sprint Goal.
2. Identify two items in progress to prioritize finishing before pulling new work.
3. Pick one major blocker and state its impact, helper, and unblocking step.
4. State one concrete plan change: who pairs with whom, to verify what result.
5. Note how the team verifies **Done**, beyond moving cards across columns.

**Example answer:** Enrollment creates a basic record yet lacks reliable confirmation and verified permissions. The team prioritizes integrating confirmation display, finishing the permissions review, and preparing test data for the enrollment flow; study reminder emails stay untouched. Two Developers pair to test UI-to-database flow; someone with environment access helps prepare data; results are checked against acceptance criteria and DoD before marking Done.

## 16. Daily checklist for Developers

Before wrapping up a Daily Scrum or plan adjustment, ask:

1. **Is the Sprint Goal still clear and valuable?** Do members understand the shared purpose?
2. **What is genuinely Done?** Is there an Increment meeting DoD, or only isolated technical pieces?
3. **What is today's biggest risk?** Is any dependency, incident, environment issue, or business question blocking the goal?
4. **Is WIP too high?** Should we swarm items near Done before starting new work?
5. **How must today's plan differ from yesterday's?** Are actions, collaborators, and verification steps concrete?
6. **Is the Sprint Backlog updated?** Can an absent teammate see true status and new decisions?
7. **Do we need to talk with the Product Owner?** Do any changes affect value, scope, or priority order?
8. **Are there impediments needing the Scrum Master or others?** Has the team clearly stated impact and needed support?
9. **Is quality protected?** Are we skipping tests, integration, permissions, or DoD to make progress look good?
10. **Are we still learning from feedback?** Have incremental slices created chances for user validation and next improvements?

**Remember:** Developers in Scrum do more than "take tasks and report status." They **create and update the Sprint Backlog, adhere to the Definition of Done, inspect progress toward the Sprint Goal daily, and hold each other professionally accountable**. The Daily Scrum helps them adapt plans themselves; collaborating with the Product Owner and Scrum Master keeps boundaries clear across value, execution, and impediments. Effective self-management means **deciding how to work within your accountability, keeping uncertainty transparent, prioritizing finished value, and protecting quality** — enabling incremental delivery and continuous adaptation.
