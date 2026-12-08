# Sprint as a Cadence Containing Scrum Activities and Events

> **Chapter:** Scrum Events  
> **Module:** **AGILE_DEVELOPMENT** — explore Agile values and principles in adaptive software development through early feedback, incremental product delivery, and continuous improvement; practice user stories, backlog, Scrum, Kanban, XP, and measuring workflow fit for context.

A team can meet every morning, plan every two weeks, and demonstrate new features at the end of the period, yet still not use Scrum effectively. The core is not the number of meetings, but **a working cadence with a goal, creating a usable Increment, inspecting actual evidence, and adapting**.

In the **2020 Scrum Guide**, the **Sprint** is the "heartbeat" of Scrum, where ideas are turned into value. A Sprint is both **a timeboxed event** and **a container for the remaining Scrum events**: Sprint Planning, Daily Scrum, Sprint Review, and Sprint Retrospective. Product-building activities such as refinement, design, coding, testing, integration, and release also take place within a Sprint, but **do not automatically become official Scrum events**.

Understanding this structure helps teams answer very practical questions: When does a Sprint start and end? Why is a Sprint Goal needed? When should software be released? What should be done if a bug or new requirement is discovered mid-Sprint? Why is a Sprint Review different from a Sprint Retrospective? This lesson explains each part in turn and then connects everything into a two-week example.

## 1. Learning Outcomes

After studying, you can:

1. Explain the Sprint as a **container event** with a fixed duration of **one month or less** that runs consecutively.
2. Distinguish the **five official Scrum events** from technical, collaboration, and backlog-clarifying activities that happen inside a Sprint.
3. State accurately the purpose, core participants, timing, timebox, and expected outcomes of Sprint Planning, Daily Scrum, Sprint Review, and Sprint Retrospective.
4. Explain the relationships between **Product Backlog – Product Goal**, **Sprint Backlog – Sprint Goal**, and **Increment – Definition of Done**.
5. Apply the Sprint cadence to deliver software incrementally, gather early feedback, maintain quality, and adjust plans when new data emerges.
6. Design an illustrative Sprint schedule that accounts for real work rather than turning Scrum into a chain of meetings or rigid ticket-count commitments.

## 2. What Is a Sprint in Scrum?

### 2.1. A Regular Cadence to Turn Ideas into Value

A **Sprint** is an event with a **fixed timebox of one month or less**, used consistently to create cadence. When one Sprint ends, **the next Sprint starts immediately**, without requiring a separate phase to "wait for approval of the old Sprint" or "take a break between Sprints" as a mandatory process step.

During a Sprint, the Scrum Team performs all the work needed to move toward the Product Goal, from planning, development, inspection, and engaging stakeholders to improving how they work. The Sprint cadence creates continuous opportunities for **transparency – inspection – adaptation** rather than evaluating a project only when it is nearly finished.

A Sprint can last one week, two weeks, three weeks, or one month, depending on context. The Scrum Guide specifies only an **upper limit of one month** and does not require every team to use two weeks. A stable length helps create consistency; if the length needs to change, the team should examine the reason and the impact on inspection cadence rather than changing it frequently on impulse.

### 2.2. Why Is a Sprint More Than a "Deadline"?

If a Sprint is viewed merely as a time window to close tickets, teams easily fall into these behaviors:

- Taking on many items at the start of the period and marking them "almost done" at the end.
- Deferring testing, bug fixing, or integration to the next Sprint so the completed ticket count looks better.
- Demonstrating to stakeholders only when an entire large feature is finished.
- Stopping listening to feedback mid-Sprint because "the plan is locked."
- Treating the Sprint Review as an administrative sign-off session and the Retrospective as an optional meeting.

**A good Sprint must create learning opportunities and value.** It has a short-term goal, an adaptable plan, one or more Increments meeting the Definition of Done, and activities that inspect results to adjust the next step.

### 2.3. How Many Scrum Events Are There?

Scrum has **five events**: the **Sprint** and **four events inside the Sprint**. This is not "four meetings plus a block of time" under a loose interpretation, because the Sprint itself also has a clear purpose, boundaries, and rules.

| Event | Position in the cadence | Primary function |
| --- | --- | --- |
| **Sprint** | Encompasses the entire working cadence | Turn ideas into value within a short enough timebox to control risk. |
| **Sprint Planning** | Opens the Sprint | Answer why the Sprint is valuable, what can be done, and how the work will begin. |
| **Daily Scrum** | Every working day of the Sprint | Developers inspect progress toward the Sprint Goal and adapt the Sprint Backlog as necessary. |
| **Sprint Review** | Near the end of the Sprint | The Scrum Team and stakeholders inspect Sprint outcomes and determine how to adapt the product. |
| **Sprint Retrospective** | Concludes the Sprint | The Scrum Team inspects how it works and plans ways to increase quality and effectiveness. |

The order matters: **Sprint Review takes place before Sprint Retrospective**, and **Sprint Retrospective concludes the Sprint**. A new Sprint does not need to wait for signed meeting minutes from the Review.

## 3. Big Picture: What Happens Inside a Sprint

~~~mermaid
flowchart TD
    A["Product Goal and ordered Product Backlog"] --> B["Sprint begins"]
    B --> C["Sprint Planning: Why? What? How?"]
    C --> D["Sprint Goal and Sprint Backlog"]
    D --> E["Work toward the Sprint Goal"]
    E --> F["Daily Scrum: inspect and adapt"]
    F --> E
    E --> G["Increment meeting the Definition of Done"]
    G --> H["Value can be released during the Sprint"]
    G --> I["Sprint Review: inspect outcome and context"]
    I --> J["Sprint Retrospective: improve ways of working"]
    J --> K["Sprint ends"]
    K --> L["Next Sprint starts immediately"]
    L --> C
    I -. "Feedback, adjust ordering" .-> A
~~~

The diagram highlights the main flow, but it is **not a rule that an Increment may only be completed after the final Daily Scrum**. Developers can create an Increment whenever a Product Backlog Item meets the Definition of Done; the product can be released multiple times within the same Sprint. Refinement, testing, conversations with customers, and removing impediments happen in parallel with the work of creating an Increment.

### 3.1. Activities Inside a Sprint That Are Not Official Events

The following work is very important, yet the Scrum Guide **does not call them separate Scrum events**:

- **Product Backlog refinement:** breaking down, clarifying, and adding detail to backlog items; an ongoing activity as needed.
- **Discovery:** observing users, validating assumptions, and building bounded prototypes/experiments.
- **Design, coding, testing:** building complete vertical slices, handling edge cases, and addressing regressions.
- **Code review, pair programming, continuous integration, refactoring:** engineering practices applied according to context.
- **Short problem-solving huddles:** clarifying business rules, coordinating dependency resolution, and detailed technical planning.
- **Deployment, release, monitoring, operational support:** delivering value to users and observing real behavior.

These activities can occur multiple times or at different points during a Sprint. There is no need to call every 15-minute discussion a new Scrum event; at the same time, they must not be treated as "work outside the Sprint" and excluded from capacity.

### 3.2. Two Types of Feedback Coexist

**Short feedback at the technical level:** automated tests, CI, code review, log observation, and bug fixing help detect issues within minutes or hours.

**Feedback at the product and ways-of-working level:** Increments, usage data, Sprint Review, and Sprint Retrospective help examine whether the team is creating the right value and collaborating effectively.

The Sprint cadence is useful when it **connects those feedback loops**. Waiting until the Sprint Review to integrate code or check quality wastes opportunities to learn early.

## 4. Sprint Boundaries to Respect

The 2020 Scrum Guide states core constraints during a Sprint:

1. **No changes are made that would endanger the Sprint Goal.**
2. **Quality does not decrease.**
3. **The Product Backlog is refined as needed.**
4. **Scope may be clarified and renegotiated with the Product Owner as more is learned.**

These rules help the team adapt while keeping direction. They neither mean every story selected at the start is immutable, nor allow unlimited scope additions just because Agile welcomes change.

### 4.1. The Sprint Goal Is Protected, Scope Can Be Flexible

Suppose the Sprint Goal is:

> "Customers can book a valid consultation slot and receive a clear confirmation."

While working, the team discovers a network timeout scenario that could create duplicate bookings. What must be preserved is **valid booking**. Developers can clarify scope with the Product Owner, defer an ancillary item not needed for the goal, and add the necessary handling and tests.

Conversely, if a stakeholder wants to insert an unrelated revenue analytics feature, the Product Owner needs to review Product Backlog ordering and the impact on the goal. Scrum does not treat a new priority request as an automatic reason to break the Sprint Goal.

### 4.2. Quality Is Not a Buffer for Time

An Increment needs to meet the product's Definition of Done (DoD). If the DoD requires testing, security, integration, or relevant operational standards, the team cannot skip those parts just to mark a story "Done" before the Sprint ends.

Reducing scope **can** be a good decision. Delivering a correct, safe booking flow before adding advanced filters is an example. Skipping duplicate-booking safeguards in the storage layer to deliver early **is not** responsible slicing.

### 4.3. When Is a Sprint Cancelled?

A Sprint can be **cancelled if the Sprint Goal becomes obsolete**. According to the Scrum Guide, **only the Product Owner has the authority to cancel the Sprint**; that does not mean the Product Owner should do so whenever a new idea arises or a story is delayed.

For example, the team is building a feature based on an old regulation, and a new regulation renders the Sprint Goal valueless. The Product Owner can consider cancelling the Sprint and resetting direction. This is a decision with real cost and usually requires clear communication with stakeholders.

**A Sprint should not be cancelled** merely because an estimate was off, a story turned out more complex than expected, or work ordering needs to change while the Sprint Goal remains meaningful. Those situations should be handled through transparency, plan adaptation, and scope negotiation.

## 5. Sprint Planning — Opening the Sprint with Purpose and Plan

**Sprint Planning** initiates the Sprint by laying out the work to be performed for the entire Scrum Team. According to the Scrum Guide, the event addresses three topics:

1. **Why — Why is this Sprint valuable?**
2. **What — What can be Done this Sprint?**
3. **How — How will the chosen work get done?**

### 5.1. Who Participates and What Is the Outcome?

**The entire Scrum Team** participates: Product Owner, Scrum Master, and Developers. The team may invite other people to attend to provide advice. The Product Owner ensures attendees are prepared to discuss the most important Product Backlog Items and how they map to the Product Goal.

The result of Sprint Planning is the **Sprint Backlog**, consisting of:

- **Sprint Goal:** why the Sprint is valuable.
- **Selected Product Backlog Items:** what is expected to be built in the Sprint.
- **An actionable plan:** how Developers intend to start turning the items into an Increment.

The Scrum Team creates the Sprint Goal during Sprint Planning; **Developers** select how much work can be done and decide how to perform that work. The Sprint Backlog is created and updated by **Developers** throughout the Sprint; it is not an imposed management document that is locked down.

### 5.2. Timebox and Example

Sprint Planning is timeboxed to a **maximum of 8 hours for a one-month Sprint**; for shorter Sprints, the event is usually shorter. The 8-hour figure is an **upper limit**, not a mandatory duration that must be fully used.

**Two-week Sprint example:**

| Topic | Specific question | Expected outcome |
| --- | --- | --- |
| Why | What evidence shows users need clearer booking confirmation? | Sprint Goal tied to customer outcome. |
| What | Which UI–API–data slices are valuable enough? What is realistic capacity and what are dependencies? | Backlog Items selected for the goal, with a feasible forecast. |
| How | How do we test duplicate submissions? Who coordinates with the partner API? | Initial plan, quality verification approach, and key dependencies. |

**Anti-pattern:** Sprint Planning consists only of the Product Owner reading a list of 30 tickets, asking "who will take which?", and demanding everyone sign off on committing to a fixed story count. That weakens shared purpose, reduces Developers' self-management, and increases the incentive to hide impediments.

### 5.3. A Sprint Goal Is Not a List of Competing Objectives

A statement like "build search, payments, reports, change UI colors, and upgrade runtime" is a **task list**, not automatically a clear Sprint Goal.

A better goal:

> "Test users can complete a valid booking from the time-slot screen through confirmation without creating duplicate bookings."

The Sprint Goal creates alignment so the team can choose work and negotiate what can be deferred when new uncertainty arises. There is no rule that every Sprint Goal must be measured by a single KPI, but the team needs to know **what shared outcome is the central focus**.

## 6. During the Sprint — Doing Real Work, Creating Increments, and Inspecting Continuously

The span between Sprint Planning and Sprint Review **is not an empty gap containing only Daily Scrums**. It is when the team performs most of the development, collaboration, problem solving, and Increment creation.

### 6.1. A Vertical Slice Traversing Multiple Activities

To enable a user to book a slot, the team may need to:

1. Discuss the user story and acceptance criteria with someone who knows the domain.
2. Design the time-slot selection experience and confirmation states.
3. Implement the API and data constraints preventing duplicate bookings.
4. Write unit, integration, and concurrency tests.
5. Review code, integrate via CI, and verify in an appropriate environment.
6. Verify the item meets the DoD before calling it Done.
7. Release in a controlled way or bring the Increment to a releasable state according to product strategy.
8. Observe user feedback and update assumptions for next steps.

That is product-building work, not additional Scrum events. These activities can run in parallel or iterate depending on capability, dependencies, and WIP.

### 6.2. Increments Can Emerge Mid-Sprint

According to the Scrum Guide, an **Increment** is born the moment a Product Backlog Item meets the DoD and integrates with prior Increments; those Increments must work together. **Multiple Increments may be created within a Sprint.**

**The Sprint Review is not a release gate.** An Increment may be delivered to stakeholders before the Sprint ends if quality conditions and release processes have been met. For many products, CI/CD, limited rollouts, and monitoring help shorten the time from completion to feedback. However, Scrum **does not require** every team to deploy to production daily.

**Distinguishing four commonly confused milestones:**

| Milestone | Characteristic |
| --- | --- |
| **Completing a technical task** | Part of the code, design, or testing has been performed; does not yet prove the item is Done. |
| **Product Backlog Item meets DoD** | Behavior satisfies agreed quality and integration standards, contributing to an Increment. |
| **Deployment** | Software is placed into a given environment; does not guarantee it is open to users. |
| **Release** | Value is provided to target users under the necessary decisions and controls. |

Do not wait until the Sprint Review to run integration tests, and do not call a prototype that has not met the DoD a completed Increment.

## 7. Daily Scrum — A Short Inspection Point Every Working Day

The **Daily Scrum** is a **15-minute** event for the **Developers** of the Scrum Team, held **every working day of the Sprint**, usually at the same time and place to reduce complexity. Its purpose is **to inspect progress toward the Sprint Goal and adapt the Sprint Backlog as necessary**, producing an actionable plan for the next working day.

### 7.1. Daily Scrum Is Not a Status Report to Management

The core participants are **Developers**. If the Product Owner or Scrum Master is actively working on items in the Sprint Backlog, they participate as **Developers**. The Scrum Master is not required to facilitate or ask each person to recite three fixed questions.

The structure is chosen by Developers, as long as the event produces **progress toward the Sprint Goal**. The team may walk the board, start from items closest to Done, or focus on the biggest impediment.

### 7.2. Example of a Useful Daily Scrum

~~~text
Sprint Goal: Customers book a valid slot and receive a clear result.

Developer A: The confirmation flow is integrated, but the concurrent two-request test fails.
Developer B: I can help inspect the data transaction before pulling new work.
Developer C: The sandbox API is timing out; I am recording evidence and testing controlled retries.
Team:        Prioritize resolving the two blockers. Do not start the location filter yet.
             If the dependency continues to threaten the Sprint Goal, talk with the PO.
~~~

This is not a detailed solution-design meeting. The team can hold a technical discussion **after the Daily Scrum** with the right people involved. The Daily Scrum should stay short and focused on adapting the plan.

### 7.3. Signals That Help Make the Daily Scrum Useful

- Everyone understands the Sprint Goal and knows which work affects it.
- Work close to Done is prioritized to completion rather than starting many new items.
- Blocked items are surfaced early with steps to unblock them.
- The Sprint Backlog reflects the plan Developers are actually using.
- The level of detail is appropriate, avoiding turning the 15 minutes into a debugging session.

**Note:** The Daily Scrum is one of the opportunities for inspection and adaptation. Developers **are not restricted to adapting their plan only once a day**; they often collaborate and adjust work throughout the day as new information emerges.

## 8. Sprint Review — Inspecting Sprint Outcomes and Adapting Product Direction

The **Sprint Review** takes place near the end of the Sprint. Its main purpose is **to inspect the outcome of the Sprint and determine future adaptations**. The Scrum Team presents the results of their work to key stakeholders and discusses progress toward the Product Goal as well as changes in the environment.

### 8.1. Not Just a Demo or Acceptance Sign-Off

An effective Sprint Review should include:

1. **Real Increments** or results that have met the DoD, with verifiable behavior.
2. **Information about the Product Goal:** how do the new capabilities help users, and what results remain unclear?
3. **Feedback from stakeholders:** new needs, market behavior, obligations, and risks.
4. **Discussion of direction:** Product Backlog ordering, next experiments, and what should be stopped or adjusted.

A polished UI walkthrough **does not substitute** for software that is genuinely complete and meets the DoD. Work that has not met the DoD must have its status stated clearly rather than being presented as a Done Increment.

### 8.2. Timebox and Participants

The Sprint Review is timeboxed to a **maximum of 4 hours for a one-month Sprint**, and usually takes less time for shorter Sprints. It is a **working session** between the Scrum Team and stakeholders, not simply a one-way presentation.

Example: After watching a customer book on mobile, a support representative notes that users cannot tell the status on a slow network. The Product Owner and team review the feedback and consider prioritizing clearer confirmation messaging ahead of the location filter feature. This is a **product decision based on inspecting results**, not a vote grading team members.

### 8.3. Sprint Review Is Not a Release Gate

If an Increment meets the DoD on day three and can be released safely, Scrum does not require waiting until the last day of the Sprint to "pass Review before releasing." Conversely, if a piece of work has not met the DoD on the final day, holding a Review **does not turn it into Done**.

Release milestones may depend on legal, security, operational, or business conditions; those requirements must be handled transparently. The Sprint Review helps inspect results and direction rather than automatically replacing an organization's quality control policies.

## 9. Sprint Retrospective — Concluding the Sprint by Improving Ways of Working

The **Sprint Retrospective** is the event that concludes the Sprint, aiming **to plan ways to increase quality and effectiveness**. The Scrum Team inspects how the last Sprint went with regards to individuals, interactions, processes, tools, and their Definition of Done; discussing what went well, what problems were encountered, and how those problems were (or were not) solved.

### 9.1. Distinguishing Review and Retrospective

| Criterion | Sprint Review | Sprint Retrospective |
| --- | --- | --- |
| **Focus** | The product and progress toward the Product Goal. | How the Scrum Team creates the product and improves its system of work. |
| **Participants** | Scrum Team together with key stakeholders. | Scrum Team. |
| **Evidence** | Increment, user feedback, market changes, backlog. | Workflow, quality, collaboration, risks, and working experience. |
| **Output** | Adapted Product Backlog or direction where appropriate. | Actions to improve quality and effectiveness, which can enter the next Sprint immediately. |
| **Timing** | Near the end of the Sprint, before the Retrospective. | Concludes the Sprint. |

The Sprint Retrospective is timeboxed to a **maximum of 3 hours for a one-month Sprint**, usually shorter for shorter Sprints.

### 9.2. Example: Code Review Slowing Completion

The team notices many stories finish coding but wait three days for review, pushing integration and testing to the end of the Sprint.

A pragmatic retrospective might:

1. Look at WIP data, review wait times, and items that missed the DoD.
2. Ask why queues formed: is everyone opening too much work, or do too few people understand that area of the codebase?
3. Propose options: WIP limits, prioritizing reviews over starting new work, slicing stories smaller, pair programming.
4. Choose **one feasible experiment**, such as prioritizing reviews each morning and not pulling new work when the Review column is full.
5. Re-examine cycle time, completed items, and regression bugs in the next Sprint.

A Retrospective is not a hunt for who "delayed the Sprint." Honest discussion of real problems in a respectful tone is encouraged, while still maintaining accountability for carrying out changes and tracking results.

### 9.3. Connecting the Retrospective to the Next Sprint

Improvement actions can be added to the next Sprint Backlog where appropriate, or update shared working agreements. There is no need to create a separate "improvement Sprint" just to fix a process. Some technical improvements can become Product Backlog Items so the Product Owner and Developers can evaluate value, risk, and ordering.

**Anti-pattern:** Recording 20 improvement actions at the end of every Sprint while nobody acts on them, then repeating the exact same problems in the next Sprint. Focusing on a few high-impact actions with verifiable signals is usually better.

## 10. Two-Week Sprint Schedule: Visualizing the Full Cadence

Suppose a team uses a **two-week working Sprint**, from Monday of week one to Friday of week two. The table below is **an illustrative schedule**, not mandatory meeting hours from the Scrum Guide. Real schedules need to fit time zones, holidays, users, and product type.

| Time | Scrum Event | Parallel Activities | Key Output / Signal |
| --- | --- | --- | --- |
| **Day 1 (Monday, Week 1)** | Sprint starts; Sprint Planning | Review Product Goal, priorities, capacity, dependencies; may begin implementing the first slice. | Sprint Goal, initial Sprint Backlog. |
| **Day 2** | Daily Scrum | Light design, user story clarification, TDD, integrating first changes. | Plan adjusted around bottlenecks, first tests. |
| **Day 3** | Daily Scrum | Complete simple user case, code review, and CI. | First Increment may form if DoD is met. |
| **Day 4** | Daily Scrum | Test with users/partners, clarify acceptance criteria, fix defects. | Valid/invalid assumptions discovered, work updated. |
| **Day 5** | Daily Scrum | Integration, regression testing, Product Backlog refinement as needed. | Near-Done work prioritized to completion. |
| **Day 6 (Monday, Week 2)** | Daily Scrum | Continue critical slice, inspect test data and feedback. | Sprint Backlog reflects reality; Increment may be released. |
| **Day 7** | Daily Scrum | Resolve dependencies, concurrency testing, or flaky network cases. | Risks made visible, approach adjusted. |
| **Day 8** | Daily Scrum | Review and integrate work in progress, prepare evidence of outcomes. | Done items verified against DoD. |
| **Day 9** | Daily Scrum | Remaining valuable work, gather outcome signals; no "fake closing" of tickets. | Clear forecast of what is and is not complete. |
| **Day 10 (Friday, Week 2)** | Daily Scrum, Sprint Review, Sprint Retrospective | Consolidate data, inspect Increment, and select improvements; technical work may still occur if appropriate. | Backlog reviewed; improvement actions; Sprint ends. |
| **Start of next cadence** | New Sprint and Sprint Planning | Use new knowledge, new priorities, and actual capacity. | Next Sprint Goal; no artificial approval wait gap. |

Technical activities in the table **are not locked to specific days**. Testing, reviewing, refinement, releasing, or gathering feedback can happen on many days. The Daily Scrum takes place **every working day**, for at most **15 minutes**; how it is arranged alongside Day 1 Sprint Planning is a practical team decision, with no need to hold a formal status meeting immediately after finishing planning.

### 10.1. One Way to Allocate Event Durations

The Scrum Guide sets **maximum timeboxes** for a one-month Sprint: 8 hours for Sprint Planning, 4 hours for Sprint Review, 3 hours for Sprint Retrospective, and 15 minutes for Daily Scrum. For shorter Sprints, the remaining events are **usually shorter**.

For example, a team with a two-week Sprint might plan:

- Sprint Planning: **2 hours**, if the backlog is sufficiently clear.
- Daily Scrum: **15 minutes each working day**.
- Sprint Review: **60–90 minutes**, depending on the Increment and number of stakeholders.
- Sprint Retrospective: **45–60 minutes**, enough for analysis and improvement actions.

These are **not** fixed standards, and there is no rule that all two-week teams must use these numbers. If Sprint Planning takes longer due to complex dependencies, the team should inspect both refinement quality and preparation. The goal of a timebox is to keep discussions **focused, transparent, and not replacing value-creating work time**.

### 10.2. What to Do About Holidays, Leave, or Incidents?

The Sprint length is still chosen for a consistent cadence, but **actual capacity** must account for leave, on-call rotations, training, and dependencies. Never assume two weeks always provide ten full working days per member. If holidays affect event dates, the team needs to arrange them so inspection and adaptation purposes are still met.

If a production incident consumes substantial capacity, adjust the forecast and Sprint Backlog in line with the Sprint Goal, rather than treating every day off or support task as an individual's "commitment failure."

## 11. Three Artifacts and Commitments Forming the Backbone of a Sprint

Scrum includes **three artifacts**, each paired with a **commitment**:

| Artifact | Commitment | Key inspection question |
| --- | --- | --- |
| **Product Backlog** | **Product Goal** | What long-term value target is the product moving toward? |
| **Sprint Backlog** | **Sprint Goal** | What useful outcome does the team need to create this Sprint, and how is progress toward it going? |
| **Increment** | **Definition of Done** | Which part of the product is truly complete according to the agreed quality standard? |

Commitments provide criteria for inspection and adaptation; they are not merely mandatory fields in a task management tool.

### 11.1. Product Goal and Product Backlog

The **Product Goal** describes a future state of the product toward which the Scrum Team can plan; the rest of the Product Backlog emerges to define "what" will fulfill that goal. The Product Backlog is an ordered list of work needed to improve the product, refined as understanding grows.

**Example Product Goal:**

> "Customers book and manage consultation appointments online reliably, reducing the need to call support."

The Product Backlog may include booking features, notifications, duplicate-prevention fixes, performance improvements, technical debt, and API investigations. The Product Owner is accountable for maximizing value and effective Product Backlog management, including ordering items. Stakeholders and Developers provide input to improve decisions.

### 11.2. Sprint Goal and Sprint Backlog

The **Sprint Goal** is created during Sprint Planning. The **Sprint Backlog** is a plan by and for Developers, making visible the goal, selected Product Backlog Items, and actionable delivery plan. The Sprint Backlog can change throughout the Sprint as the team learns more, as long as it does not endanger the Sprint Goal or reduce quality.

**Example Sprint Goal:**

> "Customers can select an available time slot and receive a valid booking confirmation."

Relevant items might be the time-slot UI, booking creation API, duplicate-prevention checks, and integration tests. If a request arrives to change UI colors that does not serve the goal, the team should not automatically squeeze it into the Sprint.

### 11.3. Increment and Definition of Done

An **Increment** is a concrete stepping stone toward the Product Goal; it must be **usable**, integrate with prior Increments, and meet the **Definition of Done**. A Product Backlog Item only becomes part of an Increment when it meets the DoD.

**Illustrative DoD example for a booking system:**

- Behavior and acceptance scenarios have been verified.
- Changes are integrated and key regression tests pass.
- No duplicate bookings occur in identified concurrency scenarios.
- Access control and personal data are handled according to applicable standards.
- Relevant error observability and deployment/rollback options are in place where needed.

A specific DoD must follow product and organizational standards. The example above is not a mandatory Scrum Guide template. If the organization has quality standards, the Scrum Team must adhere to those minimums; otherwise, the Scrum Team creates a DoD appropriate for the product. An Increment meeting the DoD **does not necessarily have to be released immediately**, but is in a usable state and does not have to wait for the Sprint Review as an "acceptance gate."

### 11.4. Where Does Backlog Refinement Fit in the Cadence?

**Refinement** is the ongoing activity of breaking down and clarifying Product Backlog Items as needed. The team can discuss business examples, acceptance, complexity, and dependencies during the current Sprint to prepare work for upcoming Sprints. The Scrum Guide does not define a separate event called "Backlog Refinement" with a mandatory timebox.

A team can schedule recurring refinement if helpful, or discuss directly as soon as ambiguous requirements appear. Do not spend an entire final Sprint writing documents for the next Sprint without creating an Increment; nor skip refinement and turn Sprint Planning into a prolonged initial discovery session.

## 12. Scrum Team Accountabilities in the Sprint Cadence

A Scrum Team has three **accountabilities**: Product Owner, Scrum Master, and Developers. This is the Scrum Guide's division of accountability, not necessarily matching traditional management titles.

| Accountability | Role in the Sprint | What should not be misunderstood |
| --- | --- | --- |
| **Product Owner** | Maximize value, clarify the Product Goal, and effectively manage the Product Backlog; collaborate so scope decisions serve value. | Not someone who assigns every task or dictates all technical details. |
| **Developers** | Create the Sprint Backlog, plan toward the Sprint Goal, adapt daily, uphold quality, and create Increments. | Not only programmers; includes all skills needed to create an Increment, not "task takers who report status." |
| **Scrum Master** | Accountable for Scrum effectiveness, helping the team and organization understand and apply Scrum, removing impediments, and fostering improvement. | Not by default a project manager approving every ticket, chairing every Daily Scrum, or ordering the backlog instead of the Product Owner. |

### 12.1. Within One Sprint, Different Decisions Have Different Owners

**In Planning**, the Scrum Team collaboratively creates the Sprint Goal; the Product Owner brings the value perspective, while Developers assess feasibility and create the plan.

**In the Daily Scrum**, Developers inspect progress and adapt the Sprint Backlog. The Product Owner collaborates when scope needs negotiation; the Scrum Master helps ensure impediments get resolved without making daily work decisions on Developers' behalf.

**In the Review**, the Scrum Team and stakeholders inspect outcomes together; the Product Backlog may be adapted based on new information.

**In the Retrospective**, the Scrum Team inspects how it works and plans improvements. No single accountability "owns" all knowledge or is permitted to withhold important information from the others.

### 12.2. Five Scrum Values Give Events Substance

**Commitment, Focus, Openness, Respect, and Courage** form the behavioral foundation:

- Commitment to the shared goal, rather than signing off on a ticket list at all costs.
- Focus on finishing useful work, not chasing the number of open tasks.
- Openness about progress, wrong assumptions, and quality risks.
- Respect for expertise and differing viewpoints when challenging ideas.
- Courage to surface hard problems and protect users when the plan needs adjustment.

The five values are not an extra event, nor an individual productivity scorecard. They make the **transparency–inspection–adaptation** opportunities in a Sprint substantive.

## 13. End-to-End Example: Two-Week Booking Sprint

Suppose a Scrum Team is developing a **web consultation booking** feature. The Product Goal is to help customers book valid appointments themselves instead of calling support. The scenarios and figures below are **hypothetical for learning**, not metrics from a real product.

### 13.1. Before the Sprint: Partially Refined Backlog

The Product Owner has the following Product Backlog Items:

| ID | Description | Key value / risk |
| --- | --- | --- |
| **F1** | Customer views available time slots. | First step of the booking task. |
| **F2** | Customer submits request and receives confirmation code. | Completes the core task. |
| **Q1** | Prevent duplicate bookings on repeated submissions. | Correctness and reliability. |
| **F3** | Send SMS after booking. | Added convenience; cost needs evaluation. |
| **E1** | Test partner API under timeout scenarios. | Reduces integration uncertainty. |
| **F4** | Multi-location filter. | Potential value, but lacks high-priority evidence. |

Through refinement, the team knows F1, F2, Q1, and E1 are closely related. Until E1 has an answer, they cannot claim production integration is guaranteed to work.

### 13.2. Day One: Sprint Planning Sets the Goal

The chosen Sprint Goal:

> "Test users can select an available time slot, create exactly one valid booking, and receive a clear confirmation."

Developers plan a vertical slice across UI, API, and storage, and include duplicate-submission tests in the work required for DoD. F3 and F4 can stay in the Product Backlog when they are not needed for the Sprint Goal. The team does not view them as "failures" simply because they were not pulled into the Sprint.

### 13.3. Days 2–3: The First Increment Takes Shape

The team finishes displaying available slots with appropriate data and integration tests. Once the item meets the DoD and combines with the existing Increment, a new Increment has been formed. The team does not have to wait until Day 10 to call work that meets DoD "Done."

During the Daily Scrum, Developers notice API review work piling up on one person. They prioritize helping with reviews instead of starting F4, protecting workflow.

### 13.4. Days 4–5: A Wrong Integration Assumption

Spike E1 reveals the partner API can return a timeout after it has already saved the booking. This makes a "just retry the request" design unsafe.

The team needs to:

1. Record observations, test conditions, and remaining unknowns.
2. Discuss scope impact with the Product Owner while keeping the Sprint Goal.
3. Try idempotency, status lookup, or an intermediary mechanism matching the API contract.
4. Add test cases and handling for indeterminate states.
5. Defer non-essential parts to focus on the correctness of the booking flow.

**What not to do:** Close E1 as "research done" and ignore the findings to implement the old design anyway. The value of an investigation lies in **technical decisions and an adapted backlog**.

### 13.5. Days 6–8: Completing the Slice and Possible Limited Release

The team fixes duplicate-submission handling and adds concurrency and integration tests. Once the booking flow meets the DoD, they can expose it to a test group of users in an appropriate environment if safety procedures and release authority permit.

Even if a limited release happens on Day 8, **the Day 10 Sprint Review is still necessary** to inspect overall results and new context. The Review does not lose its purpose just because software reached users early.

### 13.6. Days 9–10: Review and Retrospective

**Sprint Review:** The Scrum Team presents the DoD-compliant Increment and early usage signals. Stakeholders observe that customers struggle to distinguish "submitting request" from "confirmed." The Product Owner considers moving status clarity improvements above F3/F4 in the Product Backlog.

**Sprint Retrospective:** The team notices the timeout bug was discovered late because API contract tests were not run early. They choose an improvement: as soon as an integration story starts, test high-risk timeout and retry scenarios and store results where every Developer can access them.

**Sprint End:** The team accurately records what is Done, what is not, and remaining risks. The next Sprint begins with an updated Product Backlog, without waiting a week to finish reports.

### 13.7. Learning Loop Across Two Sprints

~~~text
Sprint A
  Planning -> Goal: valid booking
  In Sprint -> F1/F2/Q1, API check, testing, and limited release
  Review -> customers need clearer confirmation status
  Retrospective -> timeout testing needs to happen early

Sprint B
  Planning -> Goal: improve clarity and reliability of confirmation
  In Sprint -> clarify statuses, apply contract tests from the start
  Review -> inspect user outcomes and stability
  Retrospective -> check whether the process change reduced late-discovered defects
~~~

In this example, **there is no "project planning phase" separated from a "project execution phase" where learning only happens at the end**. Each Sprint both delivers value and enriches understanding for the Product Backlog and engineering in the next Sprint.

## 14. Responding to Common Situations During a Sprint

### 14.1. A Stakeholder Requests a New Feature Mid-Sprint

**Situation:** The Product Owner receives a request to add SMS notifications, unrelated to the valid-booking Sprint Goal.

**How to handle:** Clarify value and urgency, and review Product Backlog ordering. If not genuinely urgent, hold it for future Sprints; do not insert it merely because the requester holds seniority. If it relates to the goal, Developers and the Product Owner can discuss scope adjustments without endangering the Sprint Goal.

**Related Scrum values:** Commitment to the goal, Focus, Openness about impact, Respect for backlog ordering accountability.

### 14.2. A Severe Production Bug Is Discovered

**Situation:** A duplicate-booking incident is causing real harm and requires urgent response.

**How to handle:** Those with authority trigger incident response, contain impact, and protect data. The Scrum Team makes visible the capacity consumed and the impact on the Sprint Goal and work in progress. Developers adapt the Sprint Backlog and collaborate with the Product Owner to negotiate scope as needed. Afterward, inspect root causes and improve testing and practices.

Do not use "Scrum does not take work mid-Sprint" as an excuse to ignore incidents. Nor automatically treat every request labeled "urgent" as a severe incident.

### 14.3. A Story Does Not Meet the DoD Before the Sprint Ends

**Situation:** The UI worked in a demo, but critical error cases were not tested and the story does not meet the DoD.

**How to handle:** Do not call the story Done and do not present it as a completed Increment. The unfinished item returns to the Product Backlog for the Product Owner to reconsider ordering; incomplete work is not automatically "rolled straight into" the next Sprint without reviewing value and the new plan. The team discusses causes in the Retrospective if needed.

**Important:** Do not lower the DoD to make Sprint metrics look good. Equally, do not automatically declare the entire Sprint a failure just because one planned story did not finish; inspect the Sprint Goal and actual Increments.

### 14.4. Not All Selected Product Backlog Items Are Finished

**Situation:** Five items were selected, but only three met the DoD; the Sprint Goal may still be met or missed.

**How to handle:** State the outcome and reasons clearly rather than "closing the books" by item count. If the goal was still achieved through a useful slice, the team has evidence of adaptability. If the goal was not met, analyze what blocked progress to choose improvements and adjust plans. **A Sprint has a fixed timebox**; never extend a Sprint indefinitely to finish the list.

### 14.5. A Partner API Is Blocked for an Extended Period

**Situation:** The team has no sandbox environment for an entire week.

**How to handle:** Make the blocker visible, find independent valuable work, use mocks or contract tests to clarify interfaces, but **do not treat mocks as proof of production integration**. Discuss the impact on the Sprint Goal with the Product Owner; if the goal is no longer feasible, clarify options and appropriate decision accountability. Do not pull excessive extra work just to keep the board full.

### 14.6. The Sprint Goal Becomes Truly Obsolete

**Situation:** A new policy means the target feature is no longer permitted to launch.

**How to handle:** The Product Owner evaluates cancelling the Sprint per the Scrum Guide and coordinates communication with stakeholders. Cancelling a Sprint is an exceptional case requiring clear justification; it is not a way to dodge a difficult Sprint Review or hide a Sprint Goal at risk of being missed.

### 14.7. The Team Wants to Release Before Review Day

**Situation:** An Increment meets the DoD on Day 4, can deliver early value, and the release process permits it.

**How to handle:** It can be released under product policy without waiting for the Sprint Review. Then monitor defects, feedback, and usage data, and bring that information to the Review. Releasing early does not remove the need for Sprint Review and Retrospective.

### 14.8. A New Member Joins the Team Mid-Sprint

**Situation:** The team receives an additional person, and management expects throughput to jump immediately.

**How to handle:** Account for onboarding, access permissions, product knowledge, and mentoring capacity. Do not assume the new person immediately adds full capacity or push existing Developers to cut code review time to maximize "coding hours." The team can use pair programming, small items, and knowledge sharing, adjusting forecasts if necessary.

## 15. Sprint Cadence, Continuous Delivery, and Kanban/XP Practices

Scrum is a **framework** for solving complex problems using empiricism, not a rigid software release pipeline. Teams can combine fitting practices:

| Need | Scrum contribution | How Kanban / XP can complement |
| --- | --- | --- |
| Focus on outcomes in short spans | Sprint Goal, Sprint Planning, Sprint Review | Smaller batch sizes, choosing thin slices. |
| Daily adjustment | Daily Scrum, transparent Sprint Backlog | Kanban: visualize workflow, WIP, wait times; XP: continuous integration. |
| Delivering safe Increments | Definition of Done, Increment inspection | XP: TDD, CI, refactoring, pair programming; policy-compliant deployment. |
| Handling dependencies and incidents | Scrum Team inspects impact and negotiates scope | Kanban: expedite policy, visualize blockers and workflow. |
| Improving the system of work | Sprint Retrospective | Kanban: track cycle time/throughput/WIP; XP: lower regressions, simple design. |

### 15.1. Sprint Cadence Is Not Identical to Release Cadence

**Sprint cadence** is Scrum's inspection and adaptation cycle. **Release cadence** is the rhythm of delivering the product to users; it may occur multiple times within one Sprint or on a controlled schedule. The two cadences do not have to match.

~~~text
Sprint 1:  |-------------------------|
Increment:    A(DoD)   B(DoD)    C(DoD)
Release:         R1       R2         R3
Review:                              [Review]
Retro:                               [Retro]

Sprint 2:                             |-------------------------|
~~~

The diagram only illustrates the ability to deliver multiple Increments in one Sprint. In a heavily regulated product, release timing may include specialist compliance checks; the Sprint still produces usable Increments meeting the DoD, and the Review still inspects actual outcomes.

### 15.2. Difference from Kanban Without Sprints

Kanban can manage continuous flow using a transparent workflow, WIP limits, pull-based work, and appropriate feedback loops; **Kanban does not require every team to use Sprints**. A Scrum team can use Kanban as a complementary practice to improve flow, but should not call a Kanban board "full Scrum" if it lacks a Sprint Goal, Scrum events, and corresponding accountabilities.

Conversely, using Scrum does not mean abandoning flow management. Observing cycle time and WIP can help Developers adjust plans daily and choose improvements in the Retrospective.

### 15.3. XP Helps Every Sprint Produce a Real Increment

If code is written in week one, tested in week two, and integrated at the end of Day 10, the odds of creating a useful Increment and getting early feedback are low. XP encourages:

- **TDD:** clarify behavior via tests and stay safe when requirements change.
- **Continuous integration:** detect integration issues early and often.
- **Refactoring:** keep structure simple enough for safe change.
- **Pair programming:** share knowledge and get fast technical feedback.
- **Small releases:** deliver small slices of value and gather early feedback when release criteria are met.

These practices are **not mandatory Scrum events**, yet they increase the chance of turning Sprints into a value-delivery cadence rather than a progress-reporting cadence.

## 16. Using Metrics to Know Whether the Sprint Cadence Helps

Scrum does not define a single metric proving Sprint effectiveness. **Completed story points** can assist internal forecasting in some teams, but do not directly measure user value or quality. Counting on-time meetings proves even less that a team is learning.

A balanced set of signals includes:

| Perspective | Suggested metric / signal | Decision question |
| --- | --- | --- |
| **Progress toward Sprint Goal** | Whether the goal was met, via which Increment, and what conditions were blocked. | Should ordering or scope change to make better progress? |
| **Product value** | Task completion rate, adoption, user feedback, reduction in support demand. | Did the delivered Increment solve a real problem? |
| **Quality / reliability** | Regression defects, production bugs, latency, recovery time, DoD compliance. | Is the team shifting risk onto users? |
| **Workflow** | Cycle time, lead time, throughput, WIP, review wait time. | Which queues are slowing feedback and completion? |
| **Adaptability** | Time to detect impediments, scope negotiation, justified backlog changes. | Is new information entering decisions promptly? |
| **Ways-of-working improvement** | Retrospective actions tried, before/after signals, and keep/change decisions. | Is the team changing its work system or just meeting and forgetting? |

### 16.1. An Example of Reading Signals Properly

Suppose a team finishes about 80% of planned tickets for three Sprints in a row. One should not immediately conclude "the team lacks commitment." Ask:

- Were the unfinished tickets mainly blocked by external APIs or sliced too large?
- Was the Sprint Goal threatened, or were secondary tickets sensibly deferred?
- Was the DoD upheld, or did regression defects rise?
- Did WIP and review wait time increase across Sprints?
- Did users receive value, or does the backlog hold low-value features?

Metrics are useful when they lead to concrete action, such as slicing user stories smaller, lowering WIP, integrating tests earlier, or refining the backlog before Planning.

### 16.2. Do Not Use Velocity to Rank Teams or Individuals

Velocity and story points depend on each team's estimation habits, slicing style, and context. Pressuring teams to increase points encourages point inflation or artificial ticket splitting. **Sprint Goals, DoD-compliant Increments, product outcomes, and learning ability** are what truly matter.

DORA metrics for delivery capability and stability can complement technical checks; they do not replace outcome signals or Scrum accountabilities.

## 17. Misconceptions About Sprints and Scrum Events

| Misconception | Why it is incorrect | Better understanding and practice |
| --- | --- | --- |
| "A Sprint is just two weeks to close tasks." | A Sprint is a timeboxed event containing opportunities to inspect and adapt. | Start with a Sprint Goal and build a usable Increment. |
| "Scrum has four events; a Sprint is not an event." | The Scrum Guide defines the Sprint as the event containing the four other events. | Recognize all five events and the purpose of each. |
| "Sprints must always be exactly two weeks." | Scrum allows fixed Sprints of one month or less. | Choose a stable duration suited to risk and feedback cadence. |
| "Meetings must use the entire timebox." | The timebox is an upper limit, not a minimum duration. | Finish once the purpose is achieved within the limit. |
| "Daily Scrum is a status report to the Scrum Master." | It is an event for Developers to inspect progress toward the Sprint Goal. | Developers choose a structure that produces a useful plan. |
| "Refinement is the sixth official Scrum event." | The Scrum Guide treats refinement as an ongoing activity with no mandatory event timebox. | Spend appropriate time clarifying the backlog when needed. |
| "Nothing may be released before Sprint Review." | An Increment can deliver value before the Review. | Release when the DoD and operational conditions are met. |
| "Review is a completion sign-off meeting." | Review is for inspecting results and adapting the Product Backlog. | Discuss value, context, and next options with stakeholders. |
| "Retrospective is just for complaining." | Its goal is to improve quality and effectiveness. | Pick a small action with owners and verification. |
| "If stories aren't finished, just extend the Sprint." | A Sprint has a timebox; the next Sprint starts right afterward. | Assess actual outcomes, update the backlog, and set a new goal. |
| "We can cut the DoD to hit the ticket count." | Quality must not decrease during a Sprint. | Reduce scope or adjust forecasts; uphold required standards. |
| "The Sprint Goal and the story list are the same thing." | The Sprint Goal explains why the Sprint is valuable, not a locked list. | Use the Sprint Goal to negotiate scope as more is learned. |
| "Just holding all the meetings means doing Scrum right." | Events only help when there is real transparency, inspection, adaptation, and value. | Look at Increments, goals, interactions, and improvements. |
| "Scrum forbids technical meetings outside the events." | Developers regularly need discussion, review, refinement, coordination, and incident handling. | Meet as needed with the right people, briefly and purposefully; avoid useless rituals. |

## 18. Scenario Exercises

### Scenario A — Starting a Sprint with a List Instead of a Goal

The Product Owner brings 15 tickets consisting of three large features, two bugs, four UI tweaks, and six technical tasks. The team assigns work by who is free and ends Sprint Planning.

**Questions:**

1. Which of Why – What – How is missing from Sprint Planning?
2. Why is a 15-ticket list insufficient for the Scrum Team to know what to prioritize when changes happen?
3. Write a Sprint Goal tied to a customer outcome.
4. What needs to be clarified regarding capacity and Definition of Done?

**Reference guidance:** The team needs to identify the Sprint's value and craft a Sprint Goal. Only then should they select feasible Product Backlog Items and plan implementation. An example goal: "Customers complete a valid booking with a clear confirmation." Do not equate commitment with rigidly completing all 15 tickets.

### Scenario B — An Urgent Bug Appears Mid-Sprint

Developers are focused on a notification feature. A production bug can create duplicate bookings affecting real customers. A manager says: "No taking work outside the Sprint; wait until next Sprint."

**Questions:**

1. What Sprint constraints need to be considered?
2. Who triggers incident response and who updates the Sprint plan?
3. How do you make visible what will be deferred while protecting a valuable goal?

**Reference guidance:** Severe incidents must be handled under authority and policy, protecting data. Developers adapt the Sprint Backlog and negotiate scope with the Product Owner if the Sprint Goal is affected. Do not use the Sprint as an excuse to ignore risk, nor silently take on extra work without trade-offs.

### Scenario C — Releasing Mid-Sprint

An Increment meets the DoD on Day 5. Business wants to open it to a pilot group immediately, but someone objects because "we must wait for Review on Day 10."

**Questions:**

1. Does Scrum require waiting for Sprint Review to release?
2. Is meeting the DoD by itself sufficient for every release condition of a specific product?
3. What remains to be done in the end-of-Sprint Review if it has already been released?

**Reference guidance:** Scrum does not treat Review as a release gate. An Increment meeting the DoD can be delivered early once applicable operational, safety, and release-authority conditions are met. Sprint Review still inspects outcomes, feedback, and Product Goal progress to adapt the Product Backlog.

### Scenario D — Daily Scrum Stretching to 50 Minutes

Each Developer reports every code change in detail; the Scrum Master records task completion on the board. The Review column is overloaded, yet nobody mentions it.

**Questions:**

1. What are the proper timebox and purpose of the Daily Scrum?
2. How can Developers change the structure of the conversation?
3. Where should detailed technical discussions continue?

**Reference guidance:** Daily Scrum is 15 minutes for Developers to inspect Sprint Goal progress and adapt the Sprint Backlog. The team should walk from bottlenecks and highest-priority items. Detailed technical discussions can happen right afterward with the relevant people.

### Scenario E — Review and Retrospective Merged into a "Wrap-Up Meeting"

On the final day of the Sprint, the team demos screens, stakeholders comment for five minutes, and then everyone analyzes who was slowest. The Product Backlog does not change, and process improvements have no owners.

**Questions:**

1. How do Review and Retrospective differ in purpose and participants?
2. What should appear in the Product Backlog after user feedback?
3. How do you pick an improvement action that is blameless and verifiable?

**Reference guidance:** Review is a working session with stakeholders to inspect outcomes and adapt product direction. Retrospective is the Scrum Team's opportunity to improve quality, effectiveness, and collaboration. Separate both purposes, record backlog adjustments where appropriate, and select an improvement action with a check-in point.

### Scenario F — A Story Not Done Yet "95% Complete"

At Sprint Review, a payment story has UI and API code but has not passed duplicate-transaction prevention tests. The owner wants to call it Done because "only 5% is left."

**Questions:**

1. When does a Product Backlog Item create an Increment according to the Scrum Guide?
2. Can the DoD be lowered to legitimize Done status?
3. How is unfinished work managed after the Sprint?

**Reference guidance:** Items not meeting the DoD do not create a Done Increment and must not be presented as finished. Unfinished work is reconsidered in the Product Backlog; the Product Owner orders it by value and risk. The team inspects why quality was pushed late and tests an improvement in the next Sprint.

## 19. Practice Lab: Designing a Scrum Cadence for a Hypothetical Team

A team consisting of a Product Owner, a Scrum Master, and five Developers is building an appointment management product. They choose a two-week Sprint, working Monday to Friday, with some remote members.

### Requirements

1. Write **one Product Goal** and **one Sprint Goal** with clear user value.
2. Design a schedule table covering Sprint Planning, Daily Scrum, Review, and Retrospective; stay within Scrum limits while choosing sensible hours for the team.
3. List at least three important activities that are **not official Scrum events**, such as refinement, CI, testing, or operational support.
4. Select three Product Backlog Items serving the Sprint Goal and state essential Done criteria.
5. Suppose the partner API is blocked for two days. Describe an adjustment plan that keeps the Sprint Goal if feasible.
6. Indicate when an Increment can be delivered to users and the remaining role of the Sprint Review.
7. Propose one improvement to try after the Retrospective and a signal to check in the next Sprint.

### Plan Template

| Element | Team notes |
| --- | --- |
| Product Goal | ... |
| Sprint length and why that length was chosen | ... |
| Sprint Goal | ... |
| Sprint Planning: timing, participants, outcome | ... |
| Daily Scrum: timing, how Sprint Goal is inspected | ... |
| Review: stakeholders, Increment, feedback questions | ... |
| Retrospective: impediments and how actions are locked | ... |
| Sprint activities outside the four inner events | ... |
| Applicable DoD and release conditions | ... |
| Where scope can adapt when new data appears | ... |
| Signals for value, quality, and flow | ... |

### Sample Reference Direction

**Product Goal:** "Users book appointments reliably without needing to call support for basic actions."

**Sprint Goal:** "Users can select an open slot, make exactly one valid booking, and receive a clear confirmation."

**Sprint Planning:** The Scrum Team clarifies Why – What – How together, selecting slices for UI, API, and duplicate-prevention tests.

**Daily Scrum:** Developers inspect goal progress, integration blockers, and test readiness; detailed discussions happen after the event if needed.

**In Sprint:** Refinement of upcoming items, TDD/CI, integration testing, limited release once DoD and safety conditions are met, and observing feedback.

**Sprint Review:** Scrum Team and stakeholders inspect the usable booking flow; adjust the Product Backlog based on actual needs.

**Retrospective:** The team notices code reviews piling up late; they try prioritizing reviews before pulling new work and re-measure wait time.

## 20. Checklist Before, During, and at the End of a Sprint

### At Sprint Start

- [ ] Sprint length is fixed and one month or less; everyone knows start and end times.
- [ ] The Scrum Team creates a Sprint Goal with clear value linked to the Product Goal.
- [ ] Developers have an actionable plan and select work matching real capacity and dependencies.
- [ ] Quality, security, and correctness cases are reflected in the DoD.
- [ ] The Sprint Backlog shows the Sprint Goal, selected items, and initial plan.

### During the Sprint

- [ ] Daily Scrum is 15 minutes for Developers to inspect Sprint Goal progress and adapt the plan.
- [ ] The team adjusts work as needed without waiting for the next meeting when risks arise.
- [ ] No changes endanger the Sprint Goal and quality does not decrease.
- [ ] Product Backlog refinement happens as needed without turning into an extra rigid gate.
- [ ] Work meeting the DoD forms Increments and can be released when conditions permit.

### At Sprint End

- [ ] Work not meeting Done is not presented as delivered; those accountable reconsider backlog ordering.
- [ ] Improvements are incorporated into how the next Sprint works, with signals for review.
- [ ] The next Sprint begins immediately on the chosen cadence, without waiting for an artificial sign-off gate.

## 21. Core Takeaways

**The Sprint is Scrum's enclosing cadence:** A fixed time period of at most one month where all work required to progress toward the Product Goal takes place. **Sprint Planning** creates the goal and plan; the **Daily Scrum** helps Developers inspect and adapt daily; the **Sprint Review** examines outcomes with stakeholders to adjust product direction; the **Sprint Retrospective** concludes the Sprint with improvements to quality and effectiveness.

Within that cadence, Developers **do more than attend events**: they collaborate with the Product Owner and Scrum Master to clarify needs, design, write code, test, integrate, manage risks, and deliver an Increment **meeting the Definition of Done**. Value can be delivered multiple times before the Sprint ends; the Sprint Review is not a release gate.

What makes the Sprint cadence useful is **a clear Sprint Goal, truthful information, the ability to adjust scope responsibly, and quality never sacrificed**. Scrum provides the cadence for inspection and adaptation; Kanban and XP practices can help the team control WIP, gain fast technical feedback, and deliver small, reliable slices.

### Foundational References

- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — official source on the Sprint, its four inner events, timeboxes, the Scrum Team, three artifacts, and three commitments.
- [Manifesto for Agile Software Development](https://agilemanifesto.org/) — four Agile values, including working software and responding to change.
- [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — frequent delivery of software, collaboration, quality, and continuous improvement.
- [The Kanban Guide](https://kanbanguides.org/) — managing workflow, WIP, and flow metrics when complementing Scrum.
- [DORA](https://dora.dev/) — reference for software delivery performance and operational stability.
