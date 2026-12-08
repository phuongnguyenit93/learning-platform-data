# Sprint Backlog and the Sprint Goal Commitment

## 1. Why Does Scrum Need Both a Plan and a Shared Objective?

A Scrum Team building an online learning platform selects the following work for a Sprint: adding free course enrollment, displaying enrollment status, updating the list of enrolled courses, and handling errors when learners click enroll twice. Mid-Sprint, integration turns out to be harder than expected. Several initial tasks no longer fit, while the team discovers they must add tests to prevent duplicate enrollments.

If a Sprint is viewed purely as **a list of tasks that must be completed intact**, the team easily chases item counts or works overtime to preserve an outdated plan, even when real needs have shifted. Conversely, if there is only a slogan to "deliver value" without a transparent plan, the team struggles to coordinate, track progress, and spot risks early.

Scrum connects both through:

- **Sprint Goal:** The single objective for the Sprint, expressing *why the Sprint is valuable* and creating focus and coherence for the Scrum Team.
- **Sprint Backlog:** A plan by and for the Developers, consisting of the Sprint Goal, the selected Product Backlog Items, and an actionable plan for delivering the Increment.

In Scrum, the **Sprint Backlog is the artifact** and the **Sprint Goal is the commitment attached to it**. The Sprint Backlog is not frozen after Sprint Planning; Developers continue adapting it as they learn more. In contrast, the Sprint Goal provides relatively stable direction so those adjustments do not become arbitrary priority changes.

This topic belongs to the **Scrum Artifacts** chapter of the **AGILE_DEVELOPMENT** module. Understanding this relationship well helps teams use user stories and the product backlog to deliver incrementally, gather early feedback, maintain quality, and continuously improve. Certain Kanban or XP techniques can complement it without altering the official definition of Scrum.

## 2. What Is the Sprint Backlog?

According to Scrum, the Sprint Backlog consists of **three interconnected elements**:

| Element | Question | Function in the Sprint |
| --- | --- | --- |
| **Sprint Goal** | **Why?** | A single objective expressing the value the Scrum Team works toward together |
| **Selected Product Backlog Items (PBIs)** | **What?** | Items Developers forecast they can complete to support the objective |
| **Actionable plan** | **How?** | How Developers intend to create the Increment, coordinate, test, and integrate |

These three elements do not have to be stored as three separate documents in three places. A team can display them on a task board, shared document, or product management tool, as long as they remain **transparent enough for Developers and the Scrum Team to inspect progress toward the Sprint Goal**.

~~~mermaid
flowchart TD
    SB["Sprint Backlog"]
    SG["Sprint Goal: Why — objective and value"]
    PBI["Selected PBIs: What — forecasted scope"]
    PLAN["Actionable plan: How — how to build the Increment"]
    DONE["Increment meeting Definition of Done"]
    SB --> SG
    SB --> PBI
    SB --> PLAN
    PLAN --> DONE
    SG -. "Guides choices" .-> PLAN
~~~

### 2.1. "A Plan by and for the Developers"

The Sprint Backlog is created and updated by the **Developers**. They need to self-manage technical coordination, split work as needed, test, and integrate to create a usable Increment. The Product Owner and Scrum Master are not absent from Sprint Planning, yet **they do not write task lists on behalf of Developers like managers assigning tasks**.

A useful Sprint Backlog:

- Has a clearly visible and understandable Sprint Goal.
- Shows selected PBIs and details needed for development.
- Has a plan detailed enough to see what is close to Done, what is blocked, and what comes next.
- Is updated as understanding of requirements, risks, or implementation grows.
- Reflects **progress toward the goal**, not merely the percentage of individual tasks closed.

The Sprint Backlog does not have to be a burndown chart, digital Kanban board, or fixed spreadsheet. Scrum does not prescribe a single presentation tool.

### 2.2. Distinguishing Sprint Backlog from Product Backlog

| Criterion | Product Backlog | Sprint Backlog |
| --- | --- | --- |
| Scope | What is needed to improve the product, evolving continuously | Plan of work for the ongoing Sprint |
| Artifact commitment | **Product Goal** | **Sprint Goal** |
| Primary accountability | Product Owner is accountable for effective management, including ordering | Developers create and adapt the plan |
| Contents | Ordered PBIs; detail varies by need | Sprint Goal, selected PBIs, and plan to deliver an Increment |
| Changes | Clarified, added/removed, and reordered as learning grows | Adapted during the Sprint, guided by the Sprint Goal |

Never interpret this as the Product Owner "owning every Sprint task." The Product Owner manages Product Backlog order and maximizes value; Developers are accountable for creating the execution plan.

## 3. What Commitment Is the Sprint Goal?

**The Sprint Goal is the single objective for the Sprint.** It creates focus and coherence, encouraging the Scrum Team to work together rather than on separate initiatives. The Sprint Goal is created during **Sprint Planning**, finalized before the event ends, and added to the Sprint Backlog.

The Sprint Goal both **provides direction** and allows **flexibility regarding the exact work** needed to achieve it. When new information emerges, Developers can adapt their plan and negotiate scope with the Product Owner, as long as changes do not endanger the Sprint Goal and do not reduce quality.

### 3.1. "Commitment" Does Not Mean "Every PBI Is an Immutable Promise"

Scrum has three artifacts and three corresponding commitments:

| Artifact | Commitment | Meaning |
| --- | --- | --- |
| **Product Backlog** | **Product Goal** | Long-term product target guiding the changes to pursue |
| **Sprint Backlog** | **Sprint Goal** | Single objective of the Sprint, providing focus and flexibility in execution |
| **Increment** | **Definition of Done** | Quality standard determining when work is genuinely complete |

Committing to the Sprint Goal means the entire Scrum Team works toward that objective, inspecting and adapting work to achieve it. It **does not turn every PBI forecasted in Sprint Planning into an unchangeable contract**, nor does it guarantee zero risk.

Do not confuse this flexibility with arbitrarily changing the Sprint Goal every day. If the goal becomes obsolete, only the **Product Owner** has the authority to cancel the Sprint; there is no rule allowing Developers to unilaterally swap the goal to legitimize a delayed plan.

### 3.2. What Should a Good Sprint Goal Express?

A useful Sprint Goal typically:

1. **States a desired outcome or concrete value**, rather than listing technical tasks.
2. **Is focused enough** to guide priority choices when obstacles or changes arise.
3. **Can have its progress and achievement inspected** through product results or appropriate learning evidence.
4. **Fits realistic capacity and risks** within the Sprint length.
5. **Allows solution flexibility** so Developers can proactively find ways to reach the goal.
6. **Aligns with the Product Goal** or a meaningful product need, rather than unrelated chores.

A Sprint Goal does not need to follow a rigid linguistic formula or SMART template. Some Sprints focus on delivering user capability, while others reduce technical risk or explore an unknown problem. The common thread is **a meaningful objective for the Scrum Team to act on and inspect together**.

### 3.3. Distinguishing Strong vs. Weak Goals

| Phrasing | Issue or Strength |
| --- | --- |
| "Complete PBI-12, PBI-13, PBI-14, and PBI-15." | Merely lists items without stating why they share value |
| "Each Developer closes at least four tasks." | Focuses on individual output, not user outcomes |
| "Finish all estimated work." | Offers no trade-off guidance when new information emerges |
| "Build API, UI, database, and email service." | Lists technical activities, not user results |
| **"Logged-in learners can enroll in a free course and know with certainty that enrollment succeeded."** | States user outcome and guides scope trade-offs if needed |
| **"Prove that post-payment access provisioning works safely in the integration environment."** | Clear risk-reduction objective suitable for a technical discovery Sprint |

A good goal does not have to consist of only one user story. Multiple PBIs can support a single Sprint Goal. Conversely, **each PBI does not need its own separate Sprint Goal**.

## 4. Sprint Planning: From Objective to Plan

Sprint Planning lays the foundation for the Sprint and covers three topics: **Why, What, and How**. The entire Scrum Team collaborates, with clear accountability for each party.

### 4.1. Why — Why Is This Sprint Valuable?

The Product Owner proposes how the product could increase its value and utility in the Sprint. The whole Scrum Team collaborates to define a Sprint Goal that connects upcoming work to user needs and the Product Goal.

For example, the online learning platform's Product Goal is helping beginners start learning smoothly. This Sprint might focus on enrolling in a free course and seeing immediate confirmation in the account. The value rationale is clearer than simply saying "build three screens."

### 4.2. What — What Can Be Done This Sprint?

Developers select PBIs for the Sprint **through discussion with the Product Owner**. To forecast what can be completed, they consider:

- Understanding of contents, complexity, and dependencies.
- Available capacity, time off, operations, and potential incidents.
- Past delivery performance when data is comparable.
- Requirements of the **Definition of Done**.
- Ability to slice into small, verifiable value increments.

The key point is **selecting work based on the ability to build a quality Increment**, not merely taking whatever volume the Product Owner wishes. Developers should surface risks rather than treating a "Ready" label as a guarantee of completion.

### 4.3. How — How Will the Chosen Work Get Done?

Developers plan how to turn selected PBIs into an Increment meeting the DoD. They may decompose work into smaller units, often small enough to track within a day, and continue refining during the Sprint.

For example:

- Discuss acceptance examples for duplicate enrollments.
- Implement a slice from UI through API and data storage.
- Add error handling and confirmation statuses.
- Perform code reviews, access-control testing, regression testing, and integration.
- Prepare operational conditions required to meet the DoD.

Scrum **does not require** tasks to be permanently assigned to one person, nor does it require story points, burndown charts, or a specific planning tool. Those techniques can be helpful if they assist Developers in inspecting progress and adapting.

### 4.4. What Is Needed at the End of Sprint Planning?

The Scrum Team needs a **Sprint Goal** and a Sprint Backlog transparent enough to begin work. Developers have an actionable plan they can continue fleshing out as they work. There is no need to pretend every edge case is known upfront, but major risks that could block the DoD should be made explicit.

~~~mermaid
flowchart LR
    P["Product Goal and ordered Product Backlog"]
    W["Why: Scrum Team defines Sprint Goal"]
    T["What: Developers select PBIs with Product Owner"]
    H["How: Developers create plan to build Increment"]
    S["Transparent Sprint Backlog"]
    P --> W --> T --> H --> S
    S --> I["Execute, inspect, and adapt during the Sprint"]
~~~

## 5. End-to-End Example: A Sprint Building the Free Course Enrollment Flow

Suppose the online learning platform receives feedback: learners click "Enroll" but do not know whether the system recorded it, some click again and create duplicate requests, and they struggle to find the course they just joined.

### 5.1. Product Goal, Sprint Goal, and Initial Scope

**Example Product Goal:** New learners can find, select, and start an appropriate course with minimal friction.

**Example Sprint Goal:**

> "Logged-in learners can enroll in a free course and see reliable confirmation in their account."

**Selected PBIs for the Sprint (hypothetical example):**

| PBI | Value Related to Sprint Goal | Risks to Watch |
| --- | --- | --- |
| A — Free course enrollment | Learner gets a valid enrollment recorded | Duplicate requests, access permissions |
| B — Enrollment status confirmation | Learner knows whether the request succeeded or failed | Network loss, asynchronous responses |
| C — Enrolled courses list | Learner finds the course after enrolling | Data consistency between service and UI |
| D — Supplementary email notification | Learner gets an extra notification channel | Dependency on external email service |

Suppose email D is considered **supplementary value** rather than a legal condition or mandatory commitment of the enrollment flow. In that context, the team can prioritize A, B, and C first if D hits risk. If email were genuinely an essential confirmed requirement, the trade-off would differ.

### 5.2. The How Plan Proposed by Developers

| Work Slice | What Must Be Verified Toward Done | Suggested Collaboration |
| --- | --- | --- |
| Clarify valid, duplicate, and failed enrollment | Clear acceptance examples | Developers with Product Owner |
| Enroll across UI, service, and data | Accurately recorded for the account | Developers with relevant expertise |
| Display enrollment status | Never report false success | Developers and testing support |
| Enrolled courses list | Learner sees their enrolled course | Developers testing integrated flow together |
| Review, test, integrate per DoD | Usable Increment meeting quality standards | All Developers jointly accountable |

This table does not turn a tester into "the person receiving all work at the end of the Sprint." Developers share accountability for quality, collaborating continuously across skills and specialties.

### 5.3. Placing Acceptance Criteria and DoD in the Right Roles

Some acceptance criteria for PBIs A and B could be:

~~~gherkin
Feature: Free course enrollment

  Scenario: Successful enrollment
    Given An is logged in
    And the course "Intro to Java" allows free enrollment
    And An is not yet enrolled in this course
    When An chooses to enroll in "Intro to Java"
    Then the system confirms enrollment succeeded
    And "Intro to Java" appears in An's enrolled list

  Scenario: Resubmitting request does not create duplicate enrollment
    Given An is already enrolled in "Intro to Java"
    When An submits another enrollment request for the same course
    Then two identical active enrollments do not appear for An and that course

  Scenario: Enrollment service fails
    Given An is logged in
    And the service cannot confirm the enrollment
    When An requests enrollment
    Then the UI does not report enrollment succeeded
    And An receives appropriate information to retry or check status
~~~

These criteria describe the **behavior of specific PBIs**; they do not replace the product's overall DoD. The DoD may include integration, mandatory tests, security standards, code quality, and applicable operational conditions. Exact details must be established by the team and organization according to context.

## 6. How Does the Sprint Backlog Evolve During the Sprint?

The Sprint Backlog is a **highly visible, real-time picture of the work Developers plan to accomplish to achieve the Sprint Goal**. The team updates it as new understanding emerges, especially after inspecting the Increment, Daily Scrum, technical feedback, or discussions with the Product Owner.

### 6.1. An Illustrative Sequence of Changes

| Timing | What the Team Learned | Sprint Backlog Adaptation |
| --- | --- | --- |
| Day 1 | Basic enrollment flow clarified | Developers start a slice from UI to data and set up integration tests |
| Day 3 | Clicking enroll twice can create duplicate records | Add deduplication handling and repeat-click tests; prioritize finishing first |
| Day 5 | Email service is not ready | Clarify with Product Owner whether D is essential for the Sprint Goal |
| Day 6 | In-app confirmation satisfies the core agreed outcome | If valid, prioritize A–C and adjust D's scope in discussion with Product Owner |
| Day 8 | Review and integration test queue grows | Developers help review and clear bottlenecks instead of pulling new work |
| Day 10 | Flow A–C meets the DoD | Make Done status transparent; undone PBIs return to Product Backlog for reconsideration |

This is a **hypothetical scenario**. It does not mean dropping email always preserves the Sprint Goal, but illustrates how a team can preserve user intent while implementation details and scope evolve **within discussed and permitted boundaries**.

### 6.2. What Should a Sprint Backlog Update Clarify?

A brief note after a Daily Scrum might read:

> **Sprint Goal:** Enroll in a free course and see reliable confirmation.  
> **Done:** Save enrollment to account for the basic flow, integrated.  
> **In Progress:** Prevent duplicate records and show confirmation when service errors occur.  
> **Blocked:** Mobile integration tests because environment data is not ready.  
> **Adaptation:** Two Developers will prioritize creating test data and reviewing the enrollment flow; holding off on less related features.  
> **Need to discuss:** Product Owner to confirm value and necessity of notification email.

Notes like this help teammates and stakeholders understand **real risks** without needing a manager to ask individuals for status updates.

## 7. How Does the Daily Scrum Inspect and Adapt the Plan?

The **Daily Scrum** is a **15-minute** event for the Developers of the Scrum Team, held at the same time and place every working day of the Sprint to reduce complexity in coordination.

Its purpose is to **inspect progress toward the Sprint Goal and adapt the Sprint Backlog as necessary**, adjusting the upcoming planned work. Developers can select whatever structure and techniques they want, without being forced into "what did I do yesterday, what will I do today, any blockers."

### 7.1. Good Questions to Inspect the Sprint Backlog

- Has any Increment actually **met the DoD** and moved the team closer to the Sprint Goal?
- What is still missing for learners to achieve the outcome stated in the Sprint Goal?
- Which work is blocked or waiting in review, testing, or integration?
- Today, do we need to shift capacity to finish a slice rather than starting new work?
- Does new information require a scope conversation with the Product Owner?
- Which tasks, risks, or verification steps need updating in the Sprint Backlog?

The Daily Scrum is **not a status report to the Scrum Master or management**. People needing to work through detailed technical issues can meet separately after the event. Developers also do not need to wait until the next day's Daily Scrum to adapt when an urgent impediment appears.

### 7.2. Example of How Daily Scrum Produces Decisions

Suppose the team is waiting to test A and B, while one member intends to start a course-tagging feature that does not directly serve the Sprint Goal.

> **Developer 1:** "We still lack a reliable enrollment flow in the integration environment; even though the API is done, the Sprint Goal is at risk."  
> **Developer 2:** "I'll help prepare test data and review duplicate-enrollment handling instead of starting tagging."  
> **Developer 3:** "I'll verify the UI only indicates success after the service returns a valid result."  
> **Whole group:** "Prioritize finishing A and B today, update the two blocked items on the Sprint Backlog. We'll verify DoD before pulling more work."

This conversation created a **new plan serving the goal**, not just a round of status recitals.

## 8. What Can Change and What Must Be Protected?

During a Sprint, Scrum requires:

- **No changes are made that would endanger the Sprint Goal.**
- **Quality does not decrease.**
- The Product Backlog is refined as needed.
- Scope may be **clarified and renegotiated with the Product Owner** as more is learned.

A helpful decision table:

| Situation | What Can Developers Self-Adjust? | What Needs Coordination or Protection? |
| --- | --- | --- |
| Discover a better implementation approach | Change technical design, execution order, review/testing methods | Continue meeting the DoD and Sprint Goal |
| A task is blocked | Reassign support, prioritize unblocking, split technical work | If scope or value is affected, discuss with Product Owner |
| PBI turns out larger than expected | Decompose work, look for smaller slices, surface risks | Renegotiate PBI scope with Product Owner, keep Sprint Goal |
| Stakeholder proposes a new feature | Assess capacity and dependency impact | Product Owner manages Product Backlog; do not add work endangering the Goal |
| Major production incident | Handle per incident response; update capacity and plan | Follow organizational authority; make Sprint Goal impact transparent |
| A critical test fails | Fix defect, add tests, shift capacity to reach DoD | Never lower DoD to declare Done |
| Sprint Goal has genuinely become obsolete | Share evidence and discuss continuation | Only the Product Owner has authority to cancel a Sprint |

**Not every change needs a big meeting.** Developers have authority to self-manage how they work; only issues affecting value, scope, decision authority, or external constraints require coordinating with the right people. Conversely, when impact is large, teams must not use "self-management" as an excuse to quietly alter commitments.

### 8.1. When the Sprint Goal Becomes Obsolete

Suppose a new regulation prohibits the product from using its current access-granting method. The Sprint Goal "deploy legacy access mechanism" may lose meaning. Scrum allows **canceling a Sprint if the Sprint Goal becomes obsolete**, and **only the Product Owner has the authority to cancel the Sprint**.

This is an exception tied to the value of the objective, not a trick to start a fresh Sprint whenever a task slips or the team mis-estimated.

### 8.2. When the Sprint Goal Is at Risk

A plan facing risk does not mean the team should hide information or default to overtime. Developers should:

1. Identify the minimum missing value needed to reach the goal.
2. Check quality and critical dependencies.
3. Shift capacity reasonably toward work close to forming an Increment.
4. Discuss negotiable scope with the Product Owner.
5. Make Sprint Goal impact transparent to the Scrum Team and stakeholders.

If the Sprint ends without achieving the goal, the team must report the true state, inspect causes, and learn to plan better. **Never label work that misses the DoD as Done merely to report a successful Sprint.**

## 9. Sprint Goal, Acceptance Criteria, and Definition of Done

These concepts complement rather than replace one another:

| Concept | Question | Example |
| --- | --- | --- |
| **Sprint Goal** | What shared outcome makes the Sprint valuable? | Learners enroll in a free course and see reliable confirmation |
| **Acceptance criteria** | What specific behavior of a PBI must hold true? | No duplicate enrollments; failed saves never report success |
| **Definition of Done** | What quality standard must be met for work to become an Increment? | Required tests pass, integrated, meets applicable quality and security standards |

A PBI may satisfy business criteria yet **not be Done** because it lacks mandatory integration tests. An Increment may meet the DoD yet **not suffice to achieve the whole Sprint Goal** if a critical value slice is still missing.

If a PBI does not meet the DoD, that work **cannot be considered part of an Increment**. It must be handled transparently in the Product Backlog for reconsideration; it must not be presented as a completed Increment simply because Sprint time ran out.

### 9.1. Increment and Release Are Not Completely Identical

Scrum aims for a usable Increment meeting the Definition of Done. An Increment may be delivered to stakeholders or users before the Sprint ends if appropriate; the Sprint Review is not a mandatory release-approval gate.

Conversely, meeting the DoD does not automatically permit public release if operational, legal, or contractual processes remain. Thus, when a Sprint Goal refers to "users being able to use it," the team should distinguish clearly between the **Increment Done milestone** and the **actual release/availability milestone**.

### 9.2. Technical Outcomes and User Outcomes

A Sprint Goal can target a usable product capability or an important validation result. Do not equate it with long-term business metrics that the team cannot observe within one Sprint.

For example:

- **Increment:** Learners can enroll in a course and see accurate confirmation.
- **Short-term feedback:** During pilot sessions, learners clearly understand enrollment status.
- **Long-term outcome:** Reduced enrollment abandonment, higher rate of successfully starting study.

Long-term outcomes may require multiple Sprints and real-world data. The Sprint Goal should be clear enough to guide the team, without turning an uncertain business metric into an unverifiable promise inside a single Sprint's timebox.

## 10. How to Measure Progress Toward the Sprint Goal?

There is no mandatory chart for the Sprint Backlog. Scrum emphasizes transparency so teams can **inspect outcomes and adapt**. Developers can choose signals suited to the goal.

| Signal | Useful Question | Limitation to Note |
| --- | --- | --- |
| **Done Increments** | Which parts genuinely meet the DoD? | Count of Done PBIs alone does not prove overall value |
| **Ability to complete user flow** | Can learners complete the core journey? | Must verify real conditions, not just mocked demos |
| **In-progress and blocked PBIs** | What is preventing the team from creating results? | Avoid measuring progress by individual task counts |
| **WIP** | Is too much work opened simultaneously? | Counting boundaries must stay consistent |
| **Work item age / cycle time** | Which items have lingered in the flow? | Historical data does not guarantee duration of individual PBIs |
| **Review and test queues** | Can we prioritize finishing over starting new work? | Shifting work must consider skills and dependencies |
| **Integration tests and defects** | Which quality conditions still block Done? | A green pipeline alone does not prove business logic is right |
| **User feedback** | Does the Increment help users achieve their purpose? | Qualitative feedback needs proper contextual interpretation |

### 10.1. Why Can "50% of Tasks Done" Be Misleading?

Suppose a Sprint Backlog has ten tasks: five are Done, while the remaining five contain all integration tests and duplicate-enrollment handling. Saying 50% does not mean the Sprint Goal is halfway achieved. Certain "small" tasks are mandatory conditions for the feature to be safely usable.

Developers need to look at **completed value flows**, **DoD conditions**, and **risks to the goal** rather than just closed-task ratios.

### 10.2. Are Burndown, Burnup, and Velocity Mandatory?

No. Burndown, burnup, velocity, or story points are optional techniques that can support forecasting and observation. **Scrum does not require any specific chart, estimation scale, or velocity metric.**

If used, they must reflect real work and never encourage trading off quality or comparing individuals. For instance, inflating closed points by artificially splitting tasks does not make an Increment more useful.

## 11. Who Is Accountable for the Sprint Goal and Sprint Backlog?

Scrum defines one Scrum Team with three accountabilities: **Product Owner, Scrum Master, and Developers**. There is no "Project Manager" as a mandatory fourth Scrum accountability, though organizations may still use other management titles.

| Responsibility | Product Owner | Developers | Scrum Master |
| --- | --- | --- | --- |
| Value direction and Product Backlog order | Accountable for effective management and maximizing value | Provide technical insight and risk input | Support Scrum effectiveness and backlog practices |
| Creating the Sprint Goal | Collaborates with Scrum Team on value | Collaborates with Scrum Team on a feasible goal | Facilitates Sprint Planning and Scrum effectiveness |
| Selecting PBIs in Sprint Planning | Clarifies priority, value, and PBIs | Select PBIs through discussion with Product Owner | Supports collaboration and Scrum understanding |
| Creating the How plan | Discusses when clarifying needs | Accountable for creating and adapting the plan | Supports self-management and removes impediments |
| Daily progress inspection | Available to discuss scope and value | Conduct Daily Scrum, adapt Sprint Backlog | Helps team stay effective, does not collect task reports |
| When scope needs to change | Collaborates to negotiate scope, owns value | Surfaces impact, proposes options, protects DoD and Sprint Goal | Supports transparency, Scrum, and impediment removal |

**The Sprint Goal is a shared objective of the whole Scrum Team**, not an arbitrary command from the Product Owner. Nor should anyone claim Developers "only need to reach the Sprint Goal and can ignore PBIs at will": scope and value changes must be properly discussed, with quality protected.

### Professional Responsibility and Self-Management

Developers are accountable for creating the Sprint Backlog, upholding quality per the DoD, adapting their plan daily toward the Sprint Goal, and holding one another professionally accountable. The Scrum Team self-manages how to execute within its authority.

For example, when reviews bottleneck, Developers can shift people to assist with reviews and testing. They do not need the Product Owner to assign every task. However, if a product rule must change—such as who is eligible to enroll in free courses—they must consult the Product Owner or business authority rather than guessing.

## 12. How the Sprint Backlog Connects to Scrum Events

| Event | How Are Sprint Goal and Sprint Backlog Involved? |
| --- | --- |
| **Sprint Planning** | Scrum Team creates the Sprint Goal; Developers select PBIs and build an actionable plan, forming the Sprint Backlog |
| **Daily Scrum** | Developers inspect progress toward the Sprint Goal, adapt the Sprint Backlog, and produce an actionable plan for upcoming work |
| **Sprint Review** | Scrum Team and stakeholders inspect outcomes and product context, adapting the Product Backlog as needed |
| **Sprint Retrospective** | Scrum Team inspects ways of working, quality, and effectiveness; identifies improvements for upcoming Sprints |
| **Sprint** | Fixed-length container for events; the Sprint Goal provides continuous focus throughout |

The Sprint Backlog is created at Sprint Planning, yet **it is not updated only during events**. When a critical bug emerges midday or the team gets feedback needing immediate handling, Developers can collaborate and adjust the plan accordingly.

### Sprint Review Is Not a Task-by-Task Audit

At Sprint Review, the focus is **what was achieved, what changed, and how to adapt product direction**. It should not be run simply for individuals to read ticket statuses or to "sign off" on an Increment that fails the DoD.

### What Role Does Sprint Retrospective Play?

If multiple consecutive Sprints face the same issues—such as testing piled up at the end, oversized stories, or Daily Scrums turning into status reports—the team can adjust working agreements, PBI slicing, or integration practices. Those improvements shape future Sprint Backlogs and the team's ability to achieve Sprint Goals.

## 13. Combining Kanban and XP Without Distorting Scrum

Scrum defines the Sprint Backlog and Sprint Goal. Kanban and Extreme Programming (XP) offer practices that can support workflow management, fast feedback, and technical quality.

### 13.1. Kanban: Visualizing Flow, Limiting WIP, and Clearing Bottlenecks

A team can visualize Sprint Backlog PBIs and tasks on a board:

~~~text
Sprint Goal: Learners enroll in a free course and see reliable results

Ready               In Progress              Review / Testing         Done
------------------- ------------------------ ------------------------ ----------------
Supplementary email Network error status     Duplicate enroll check   Save basic enroll
                    Enrolled courses list    Account authorization
~~~

A board like this exposes testing queues and items close to Done. Teams can experiment with WIP limits, finishing work before pulling new items, and tracking work item age or cycle time.

Those techniques **do not turn the Sprint Goal into a Kanban metric**, nor do they erase Scrum accountabilities and events. No single WIP limit is mandated by the Scrum Guide for all teams.

### 13.2. XP: Keeping Every Increment at Sufficient Quality

Practices such as **test-driven development, pair programming, continuous integration, refactoring, and small releases** reduce risk when Developers must adjust their plan mid-Sprint.

For instance, if automated tests already specify duplicate-enrollment prevention behavior, Developers can alter the service implementation and receive rapid feedback on correctness. However, green unit tests **do not replace** business acceptance criteria or the DoD.

### 13.3. When to Try Complementary Techniques?

| Real Problem | Technique to Try | Expected Effect |
| --- | --- | --- |
| Many PBIs in progress, few Done | Limit WIP, swarm to finish | Reduce unfinished work, focus on Sprint Goal |
| Reviews bottleneck at Sprint end | Small pull requests, continuous review, pairing | Reduce waiting time to integrate |
| Fixing one part breaks another | TDD, automated regression tests, CI | Fast feedback on quality |
| Stories too large to reach goal | Vertical slicing by user value | Smaller, easier-to-verify Increments |
| Business requirements change | Conversations, acceptance examples, Product Owner collaboration | Evidence-based scope changes, value alignment |

## 14. Common Misconceptions

**1. "The Sprint Backlog is just the list of selected PBIs."** Without the Sprint Goal and actionable plan, it fails to reflect all three Why–What–How elements of the artifact.

**2. "The Product Owner must split tasks and assign them to each Developer."** Developers create and update the How plan; the Product Owner is accountable for Product Backlog management and value.

**3. "The Sprint Goal just means finishing 100% of PBIs."** The Sprint Goal is the single objective providing focus; selected PBIs are the forecasted scope supporting it, not the sole definition of the goal.

**4. "Each PBI needs its own Sprint Goal."** Scrum has one Sprint Goal per Sprint, though multiple PBIs may support that goal.

**5. "The Sprint Backlog must stay unchanged all Sprint."** Developers continuously clarify and update the plan as they learn; scope may be negotiated with the Product Owner within Scrum's boundaries.

**6. "Agile lets you change the Sprint Goal whenever you want."** Changes must not endanger the Sprint Goal. Only when the goal becomes obsolete does the Product Owner have authority to cancel the Sprint.

**7. "If you hit the Sprint Goal, you can skip the DoD."** The Sprint Goal concerns value direction; the DoD is the mandatory quality standard making work an Increment.

**8. "Daily Scrum is a daily report to the Scrum Master."** It is a Developers' event to inspect progress toward the Sprint Goal and adapt the Sprint Backlog.

**9. "The burndown chart proves the Sprint Goal was met."** A task chart does not itself prove an Increment is Done or desired user behavior works.

**10. "An undone story can go into the Increment to keep progress looking steady."** Work that does not meet the DoD is not part of an Increment.

**11. "Sprint Review is a mandatory release-approval gate."** Increments can be delivered before Sprint Review if appropriate; the event is for inspecting and adapting the product.

**12. "The Sprint Goal must be a long-term business metric."** The Sprint Goal must be meaningful and inspectable within Sprint context; business outcomes may require observation across multiple Sprints.

**13. "Scrum requires story points and burndowns."** Those are optional techniques, not mandatory Sprint Backlog components.

**14. "Self-management means no need to talk to the Product Owner."** Developers decide how to execute, yet must collaborate on value, scope, and product rules.

**15. "More Done items always means a successful Sprint."** Item counts can rise while core results are missing; look at the goal and quality.

## 15. Case Exercise: Sprint Goal Facing Scope Change

A Scrum Team building an online learning platform runs two-week Sprints. Sprint Goal:

> "Learners can complete a short quiz and view accurate, reliable results."

The team selects PBIs:

- **A:** Submit learner answers.
- **B:** Grade and return results.
- **C:** Save attempt history in the account.
- **D:** Send summary email of results.

By day six:

1. A already meets the DoD.
2. B runs locally, yet integration testing reveals it can score twice if the learner clicks submit again.
3. C is waiting for access-control and data-security review.
4. D has not started because the email service is experiencing an outage.
5. A stakeholder demands adding a "leaderboard" feature immediately inside this Sprint.
6. The Daily Scrum spends most of its time asking everyone "how many tasks did you close?"

### Questions

1. Identify **Why, What, and How** of the Sprint Backlog in this scenario.
2. Which issues directly threaten the Sprint Goal?
3. How should Developers change their plan today?
4. Can D be dropped or deferred? What conditions and discussions are needed before deciding?
5. How should the leaderboard request be handled under Scrum accountabilities?
6. If B still has the double-scoring bug and C has not met the DoD on the final day, can the team count them as completed Increments?
7. Write a brief update to stakeholders about genuine progress without using closed-task percentages.

### Suggested Solutions

**Question 1:** **Why** is the Sprint Goal that learners submit quizzes and view reliable results; **What** is selected PBIs A–D; **How** is the plan to integrate submission, handle grading, test repeat clicks, enforce permissions, save history, send notifications, and complete DoD activities. How continues to be refined by Developers.

**Question 2:** B's double-scoring makes results unreliable; C lacks data permission checks; both are direct risks. D can only be considered less essential if the Product Owner and team confirm email is not a mandatory requirement for the goal—never assume.

**Question 3:** Developers should prioritize fixing B together, write a test reproducing duplicate submission, complete C's authorization review, and test the end-to-end "submit → grade → view result" flow. Reduce WIP, defer starting unrelated work, and update the Sprint Backlog to reflect reality.

**Question 4:** Must discuss with the Product Owner the value and necessity of email, impact on the Sprint Goal, and any external constraints. If learner results are already reliable in-app and D is optional, the team can negotiate scope and prioritize D in the Product Backlog. If D is an non-negotiable condition, surface the risk or consider another appropriate option.

**Question 5:** The Product Owner manages the Product Backlog and ordering. Developers assess the leaderboard's impact on the Sprint Goal, capacity, and DoD; do not pull in new work that endangers the current goal. Discuss prioritizing it for a later Sprint or another suitable choice.

**Question 6:** No. PBIs that do not meet the DoD do not become part of an Increment. The team must make remaining work transparent and adapt the Product Backlog; never polish progress by calling "almost Done" Done.

**Question 7 — Example update:**

> "The team has completed the answer submission flow. Grading and saving results have not yet met completion standards due to a duplicate-submission defect and pending data-permission verification. Developers are prioritizing both risks to protect the Sprint Goal. The email service is facing an outage; the team will discuss reasonable scope with the Product Owner and update the plan and what can genuinely reach Done."

### Extension Exercise: Improving Sprint Goals

Rewrite the following Sprint Goals for clearer outcomes:

| Initial Goal | Suggested Rewrite Direction |
| --- | --- |
| "Complete 12 tasks in the Sprint." | "New learners can find a suitable course and understand prerequisites before enrolling." |
| "Code quiz API and UI." | "Learners can take a basic quiz and view accurately confirmed scores." |
| "Finish 30 story points." | "Prove the free-course enrollment flow operates reliably in the integration environment." |

## 16. Sprint Backlog and Sprint Goal Checklist

Before or right after Sprint Planning:

1. **Why:** Can the Scrum Team state a single, valuable, focused Sprint Goal?
2. **What:** Do selected PBIs genuinely support the goal and match capacity forecasts?
3. **Execution:** Do Developers have a plan to build the Increment, including necessary testing and integration?
4. **Quality:** Have the Definition of Done and mandatory constraints been accounted for?
5. **Dependencies:** Have domain questions, permissions, and environment risks threatening the goal been surfaced?

During the Sprint:

6. **Transparency:** Does the Sprint Backlog reflect the real plan, blocked items, and next steps?
7. **Inspection:** Does the Daily Scrum focus on progress toward the Sprint Goal rather than individual status reporting?
8. **Adaptation:** Do Developers adjust the How and swarm bottlenecks as new information appears?
9. **Scope:** Have changes requiring negotiation with the Product Owner been clearly discussed?
10. **DoD:** Does the team avoid calling incomplete work a Done Increment?
11. **Value:** Do completed parts form a result users actually need?
12. **Learning:** Is feedback from the Sprint and Sprint Review used to adapt the product plan appropriately?

After the Sprint:

13. **Honesty:** Are Sprint Goal achievement and truly Done Increments represented accurately?
14. **Improvement:** Did the Sprint Retrospective select practical changes to improve goal attainment in upcoming Sprints?

**Takeaway:** **Sprint Backlog = Sprint Goal (Why) + Selected PBIs (What) + Actionable Plan (How).** Developers create and update that plan to inspect and adapt daily. **The Sprint Goal is the commitment helping the whole Scrum Team focus on one valuable objective**, not an immutable commitment to every task. Changing the How and negotiating scope keep Scrum adaptive; the **Definition of Done** protects quality so results genuinely become an Increment. Combining these enables teams to deliver software incrementally, gather early feedback, and keep improving.
