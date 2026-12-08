# Individuals and Interactions over Processes and Tools

In a software development team, there may be a continuously updated task board, a complete approval process, and dozens of supporting tools. Even so, the product can still go in the wrong direction if business analysts, developers, testers, and users understand the problem in different ways. Conversely, a timely short conversation can clarify a critical assumption, helping the team avoid days of building and then reworking.

That is the spirit of the first Agile value:

> **Individuals and interactions over processes and tools**.

The Agile Manifesto emphasizes that the items on the right **still have value**, but the items on the left are valued more. Therefore, this value does not demand abandoning processes, documentation, management tools, or accountability. It guides the team to place people, shared understanding, and collaboration capability at the center when designing how they work.

This lesson belongs to the **Agile Values** section of the **AGILE_DEVELOPMENT** module. The overall goal of the module is to develop adaptable software through early feedback, incremental delivery, and continuous improvement. This value is the foundation for practices such as user stories, backlog management, Scrum, Kanban, and XP: practices are only effective when they help people understand one another and create outcomes together.

After this lesson, you will be able to:

- Explain accurately the priority in the first Agile value and state why processes and tools remain necessary.
- Distinguish between **exchanging information** and **creating shared understanding** to make decisions.
- Identify situations where direct interaction is appropriate, when written recording is needed, and how to combine both forms.
- Apply this value when clarifying user stories, collaborating in Scrum, managing Kanban flow, and practicing XP.
- Propose a small improvement, with verifiable criteria, for a situation where a team is working ineffectively.

## 1. Understanding Both Sides of the Value

### 1.1. "Individuals" Are People with Different Perspectives and Responsibilities

In a product team, each person brings distinct understanding:

- **Users and stakeholders** know the real goals, obstacles, and impact of the product.
- **The Product Owner or product manager** helps clarify value, priorities, and trade-offs that must be made.
- **Developers** understand design options, technical constraints, and how to build and operate the solution.
- **Testers, designers, security, and operations** add perspectives on experience, quality, and risk.

Role titles may differ by organization; one person may also hold multiple responsibilities. What matters is that no expert perspective should be completely replaced by the status of a work card or a form.

**Valuing individuals** does not mean glorifying a "hero" who can decide everything. The team needs clear division of responsibilities so many people can contribute safely, share knowledge, and avoid depending on a single person.

### 1.2. "Interactions" Mean Clarifying and Aligning Understanding Together

Quality interaction includes asking questions, listening, re-checking assumptions, discussing options, resolving disagreements, and agreeing on next steps. It can happen while reviewing a design together, trying a feature, pair programming, analyzing a defect, or evaluating user feedback.

Having many meetings does not automatically mean good interaction. A crowded meeting that fails to clarify the issue can be less effective than two people spending ten minutes discussing a concrete example. Conversely, when multiple parties understand a high-impact decision differently, leaving only a few short comments in a task management tool is usually not enough.

### 1.3. Processes and Tools Provide Structure for Coordination

**Processes** describe steps, responsibilities, quality criteria, and how work is handed off. **Tools** support storing, tracking, building, testing, and operating software. For example:

| Element | Practical Value | Limitation When Used Mechanically |
| --- | --- | --- |
| Backlog and task board | Clarifies what needs to be done, priority, assignee, and bottlenecks. | Cards are marked "in progress" while parties have not agreed on what the requirement means. |
| Code review process | Reduces risk, shares knowledge, and maintains quality standards. | Waiting days for approval because no one talks directly about points of disagreement. |
| Requirement form | Prompts requesters to provide important information. | Forces every complex requirement into a fixed template, missing context. |
| Chat, video call, wiki | Connects people across locations; records information and decisions. | Too many notifications; decisions become scattered across channels. |
| CI, automated testing | Provides early and repeatable technical feedback. | A green build is mistaken for users having a product that meets their needs. |

**Key takeaway:** Do not choose between "people" and "processes" in an exclusionary way. Design processes and choose tools **because they help people work better**; when a rule blocks understanding or necessary feedback, review that rule.

## 2. Why Does Software Development Need to Prioritize Interaction?

Software is built under conditions where information is often incomplete. Initial requirements may be ambiguous, dependencies between components may be hard to see, and customer needs may change after experiencing the product. In that context, many discrepancies do not stem from a lack of tools, but from each person solving a **different version of the problem**.

Consider the requirement: **"The system needs to save learning progress."**

- The requester imagines that learners can resume the exact video timestamp after closing the application.
- The UI designer assumes it only needs to display the completion percentage of the lesson.
- The developer plans to save state only when the learner clicks the "Complete" button.
- The tester is unclear about what happens if the network drops or multiple devices are used.

Everyone may "complete their assigned part," yet the final result still fails to meet the need. A conversation with concrete examples clarifies the question: **"What is saved, at what moment, for whom, and what counts as correct?"**

### The Shared Understanding and Feedback Loop

~~~mermaid
flowchart TD
    A["Need or situation is still ambiguous"] --> B["Parties share perspectives"]
    B --> C["Ask questions, clarify examples and risks"]
    C --> D["Agree on goal, decision, and acceptance criteria"]
    D --> E["Build a small verifiable product slice"]
    E --> F["Receive feedback from users and technical checks"]
    F --> G{"Is initial understanding still valid?"}
    G -->|Needs adjustment| B
    G -->|Fits| H["Continue and update shared understanding"]
    H --> E
~~~

Interaction helps the team **reduce the delay between discovering a problem and adjusting understanding**. Incremental product delivery creates real events to discuss, verify, and keep learning. As a result, adaptation is based on feedback rather than changing plans by gut feeling.

### How to Evaluate Whether an Interaction Was Useful

After a discussion, the team should be able to answer at least several of these questions:

1. Is the user problem we need to solve clearer now?
2. What assumptions or risks were just uncovered?
3. What concrete decisions were made, and who is accountable?
4. Do we need to update the user story, backlog order, or acceptance criteria?
5. What is the next step and how will we verify the outcome?

If people talk a lot without improving understanding or action, the team should review the goal, participants, and structure of the interaction.

## 3. Prioritizing Interaction Does Not Mean Eliminating Structure

There are three common misconceptions.

**Misconception 1: "Agile needs no documentation."** A team still needs clear information on expected behavior, business rules, architecture decisions, access permissions, operations, and other mandatory requirements. The difference is that the team creates just-enough documentation and updates it as new things are learned, rather than using page count as evidence in place of shared understanding.

**Misconception 2: "Every issue requires a meeting."** Meetings also carry context-switching costs and interrupt work. For clear, low-risk information, chat messages, ticket comments, or documents can work well. Ambiguous points, cross-party topics, or disagreements need synchronous discussion when that leads to faster decisions.

**Misconception 3: "Prioritizing individuals means everyone works their own way."** Shared goals, clear responsibility boundaries, quality standards, and working agreements help individuals perform at their best. Autonomy goes hand in hand with the responsibility to explain decisions and help others understand the work.

A useful practical principle is:

> **Discuss to understand and decide; record to remember and coordinate; use tools to execute and verify.**

These three actions complement one another. If you only talk verbally, information is easily lost or hard to hand over. If you only write documents, the team may fail to notice differing interpretations. If you only rely on tools, the team may be optimizing tool operations instead of outcomes.

## 4. End-to-End Example: Clarifying a User Story Together

A team building an online learning platform receives a request:

> "The app must automatically remember video progress for learners."

This is a good starting point for discussion, but not yet sufficient for implementation. The Product Owner, designer, developer, and tester examine the behavior across devices together and ask questions:

| Question to Discuss | Impact on Implementation |
| --- | --- |
| When learners return, do they need to resume the video at the exact second they paused, or only know whether the lesson is completed? | Determines data to store and UI design for resuming learning. |
| Must the feature work offline? | Requires local storage, sync mechanism, or status notification. |
| If two devices are opened, which position takes precedence? | Requires a progress conflict resolution rule. |
| How often is it appropriate to save? | Trade-off between accuracy, network traffic, and cost. |
| When does a lesson count as "completed"? | Defines business rules and learning progress reporting. |

After the discussion, the team can rewrite the user story:

> **As** a learner on mobile, **I want** to reopen a lesson at the most recent watched position, **so that** I can continue without having to search for where I stopped.

Instead of building full multi-device synchronization immediately, the team can agree on a **first increment**: saving the watch position on a single device while online, resuming from that position, and putting offline and multi-device cases into the backlog for further refinement.

Initial **acceptance criteria** might look like this:

~~~gherkin
Feature: Resume watching a lesson

Scenario: Reopen video on the same device
  Given the learner is logged in and has watched part of a lesson
  And progress has been saved successfully
  When the learner reopens the lesson on the same device
  Then the system allows resuming at the most recently saved position

Scenario: No saved progress exists
  Given the learner has never watched the lesson
  When the learner opens the video for the first time
  Then the video starts from the beginning and displays an appropriate status
~~~

This example illustrates how coordination works:

1. **Interaction** uncovers differences among initial interpretations and identifies a valuable outcome.
2. **The user story and acceptance criteria** capture shared understanding in a testable form.
3. **The backlog** holds options and cases not yet needed immediately, enabling priority adjustments based on feedback.
4. **Work management and testing tools** help track execution and catch defects.
5. **A small product release** allows learners to try it early, bringing real data back into subsequent discussions.

A well-written story does not end the conversation. When development uncovers new edge cases, the team still needs to discuss, adjust agreements, and evaluate the impact on the goal.

## 5. Organizing Effective Interaction in Daily Work

### 5.1. Clarify the Shared Goal Before Splitting Work

If each person optimizes only their individual goal, the team easily ends up with "my part is done" while the product is still unusable. Before starting work, team members should align on:

- Who benefits and what problem are they facing?
- What outcome will show that the work delivers value?
- What notable technical, quality, or operational constraints exist?
- When new information emerges, who needs to be involved in the decision?
- What conditions must be met for the whole team to consider the product piece complete?

The last question relates to the **Definition of Done** or an equivalent quality agreement. It helps maintain a consistent standard across individuals as work moves through multiple steps.

### 5.2. Encourage Questions and Evidence-Based Critique

A team receives feedback early when members can say "I do not understand yet," "This assumption needs checking," or "This option has risks" without being accused of being difficult. Critique targets hypotheses, data, and product impact—not the person who proposed the idea.

Some helpful phrasings include:

- "Which user problem are we trying to solve?"
- "Can you give an example where this feature behaves contrary to expectations?"
- "What would cause us to change this decision?"
- "What is the smallest thing we can test to see if this approach works?"
- "Who is missing information needed to continue working?"

Respecting participants does not mean every opinion is right. The team still needs to make decisions based on goals, evidence, and assigned accountability.

### 5.3. Communicate Immediately When a Coordination Bottleneck Occurs

A common scenario: a developer leaves a question on a ticket, waits two days with no reply, and then guesses how to implement it. The team can agree on a convention that questions directly blocking work progression tag the person who needs to answer, along with context and a reasonable response timeframe. If it cannot be resolved via a short comment, both parties proactively talk to agree on how to proceed.

This reduces wait time without demanding everyone respond instantaneously all day. Agreements need to account for focus hours, time zones, and urgency.

### 5.4. Combine Synchronous and Asynchronous Interaction

| When | Appropriate Format | How to Keep Information from Being Lost |
| --- | --- | --- |
| Clarifying a requirement with multiple interpretations | Short discussion with examples or reviewing a prototype together | Update the user story, examples, and acceptance criteria |
| Communicating a clear decision | Comment on a ticket or document | Record the decision-maker, rationale, and impact |
| Unblocking a hard-to-describe technical issue | Reviewing code together, pairing, or a short call | Record the approach, required changes, and test results |
| Sharing routine progress | Updating the task board, brief status note | Use meaningful statuses and link to outputs |
| Evaluating a solution with users | Demo, usability test, or interview | Record observed signals, hypotheses, and next steps |
| Handing over decisions to absent members | Brief decision doc, meeting notes | Place in an easy-to-find location, linked from related work |

A discussion is considered well concluded when **those affected know what was agreed, what remains unclear, and the next actions**.

## 6. How Do Scrum, Kanban, and XP Express This Value?

Specific Agile approaches have different mechanisms to improve coordination. They do not automatically create good interaction; quality depends on how the team practices them.

### Scrum: Interaction Serving Transparency, Inspection, and Adaptation

Scrum creates moments for everyone to observe the work, discuss outcomes, and adjust:

- **Sprint Planning:** The Scrum Team collaborates to clarify the Sprint's value, form the Sprint Goal, and create a suitable plan.
- **Daily Scrum:** Developers inspect progress toward the Sprint Goal and adjust the plan for the upcoming workday. It is not merely a status report to management.
- **Sprint Review:** The Scrum Team and stakeholders inspect outcomes, discuss what changed in the product context, and consider next directions.
- **Sprint Retrospective:** The Scrum Team analyzes collaboration, quality, and work effectiveness to identify improvements.
- **Backlog refinement:** Discussions that clarify and split Product Backlog Items help reduce differing interpretations before implementation.

If these events occur only to "check the process box," the team keeps the ceremony while losing the value of interaction. A Sprint Review where no one asks questions about the product can miss an important learning opportunity.

### Kanban: Visualizing Work So People Coordinate Around Flow

In Kanban, the task board shows workflow stages, work in progress, and blocked points. The board is a **tool to spark the right conversations**, not an end in itself.

For example, a "Waiting for Testing" column that is continuously full can prompt questions:

- Is too much work being started at the same time?
- Are testers involved in clarifying requirements early?
- Should we help each other finish waiting items before pulling new work?
- Are the criteria for moving from "In Development" to "Ready for Testing" clear?

**WIP (work in progress)** limits help the team focus on finishing work and make bottlenecks visible. WIP limits are meaningful when members collaborate to resolve obstacles rather than merely moving cards across columns.

### XP: Interaction Directly Tied to Technical Quality

**Extreme Programming (XP)** emphasizes short technical feedback loops and frequent communication. Illustrative practices include:

- **Pair programming:** two people solve a problem on one task together, sharing understanding and reviewing decisions as code is written.
- **Test-driven development (TDD):** concrete tests clarify expected behavior and provide fast feedback when design changes.
- **Continuous integration (CI):** frequent integration and verification help everyone detect conflicts early.
- **Refactoring:** improving code structure so the team can continue making changes at a reasonable cost.
- **Close interaction between business-domain and technical people:** questions about requirements are answered during execution rather than deferred to the end of the project.

Not every task requires pair programming, and not every team adopts every XP practice. The team chooses practices suited to its context and verifies whether they improve outcomes.

### Common Thread

**Scrum** provides a cadence for inspection and adaptation; **Kanban** makes workflow visible for coordination; **XP** brings technical feedback earlier. When practiced well, all three help people build shared understanding and deliver valuable product increments.

## 7. Comparison Scenario: "Following Process" vs. "Hitting the Goal"

A team receives a request to add a learning-results report export feature. The team lead splits the work into tickets; each ticket has an assignee, due date, and status.

**Approach A — chasing the tools only:**

1. The analyst creates the ticket "Export PDF Report."
2. The developer implements grade columns and completed lesson counts based on assumptions.
3. The tester confirms the PDF file downloads and matches the ticket description.
4. During the demo, teachers say they need to see **progress by individual skill**, not just aggregate scores.
5. The team has to rework data design, UI, and calculation logic.

All tickets may be "completed on time," yet the result does not solve the user's problem.

**Approach B — prioritizing shared understanding before building:**

1. The Product Owner invites a teacher, designer, developer, and tester for a brief discussion on how the report will be used.
2. The teacher brings the report template they currently use and explains the decisions they need to make from it.
3. The team clarifies: which skills must appear, where data comes from, who can view it, and when the report needs updating.
4. The team selects the first version: a per-student report showing three core skills, with agreed-upon data and access permissions.
5. The developer and tester jointly write acceptance criteria examples; after delivering the first slice, the teacher tests it and gives feedback.

Approach B still uses tickets, a backlog, access controls, code reviews, and testing. The difference is that these tools **record and support an already-clarified agreement**; they are not the sole source deciding what the product should do.

**Self-check question:** In Approach A, who "did it wrong"? Not necessarily any single individual. The larger failure lay in the team not creating an opportunity for perspectives to meet before committing to a solution.

## 8. Interaction in Remote or Multi-Time-Zone Teams

In-person work can make Q&A convenient, but in distributed teams, forcing every conversation onto a live call creates heavy overhead. Agile values **effective interaction**, not imposing a single communication channel for every situation.

A sustainable coordination approach includes:

1. **Make information easy to find by default:** place user stories, statuses, decisions, and links to working builds where everyone can access them.
2. **Frame questions with context:** state the problem, observed behavior, what has been tried, and the type of decision needed.
3. **Choose synchronous communication for high-uncertainty topics:** reviewing demos together, sketching diagrams, debugging issues, or resolving disagreements that are hard over text.
4. **Record conclusions:** summarize the decision, rationale, owner, and next steps so members who could not attend stay informed.
5. **Respect focus time:** agree on expected response windows, urgent channels, and meeting-free blocks.

For example, a team with developers in Vietnam and a Product Owner in Europe can clarify routine requirements via tickets with examples, hold a short session during overlapping hours for complex decisions, and then update acceptance criteria. This preserves necessary interaction without requiring everyone to be online simultaneously.

Interaction also requires accessibility: participants should have the opportunity to review materials beforehand, contribute in writing when needed, and understand decisions even without attending live meetings.

## 9. When Processes or Tools Become Obstacles

The following signs suggest a team is prioritizing mechanics over collaboration quality:

| Sign | Question to Ask | Possible Improvement to Try |
| --- | --- | --- |
| Tickets have every field filled, yet implementers interpret them differently | "Have the parties reviewed the same example of expected behavior?" | Try an example-based clarification session before high-uncertainty work. |
| Work stays blocked for a long time waiting for replies | "Does the blocker have a clear owner and escalation path?" | Agree on how blockers are flagged and appropriate response SLAs. |
| Code reviews drag on through fragmented comment debates | "Is there a design disagreement that needs a direct conversation?" | Review the code together for 15–20 minutes, then record the conclusion in the pull request. |
| Daily Scrum is only individual status reporting | "Is the conversation changing the plan to reach the Sprint Goal?" | Focus on progress toward the goal and what needs coordination today. |
| Many meetings with few clear decisions | "What decision does this session need, and who needs to attend?" | Send context ahead, limit attendees, and end with concrete actions. |
| Critical knowledge exists only in one person's spoken words | "If that person is away, can the team keep going?" | Share knowledge, document decisions, and practice working collaboratively. |

Do not try to solve a tool problem by immediately buying more tools. First observe how information is created, transmitted, and turned into decisions. Only then evaluate whether existing tools or processes need to change.

### Three Situations Where Strict Processes Must Be Kept

Prioritizing interaction does not eliminate mandatory requirements. Teams still need clear processes in cases such as:

- **Security and privacy:** access permissions, data handling, and change controls must be verified.
- **Critical system operations:** deployments, incident recovery, and post-deployment monitoring require reliable steps.
- **Compliance or auditing:** approval evidence and decision history must be preserved.

Here, Agile values help participants **understand why the process exists and collaborate to execute it properly**, while improving steps that add neither safety nor value.

## 10. Evaluating an Interaction Improvement

Simply counting messages or meetings does not tell you how well a team collaborates. More interaction can sometimes reduce focused work time. Measure a **specific problem** and the outcome after the improvement.

For example, a team notices that new requirements are frequently bounced back from testing due to differing initial interpretations. They run a two-week experiment: before starting unclear stories, the Product Owner, developer, and tester review a real example together, confirm acceptance criteria, and note open questions.

The team tracks:

| Dimension | How to Observe | Caution |
| --- | --- | --- |
| **Requirement clarity** | Number of items reworked due to misunderstood acceptance criteria. | Distinguish requirement errors from implementation bugs; do not blame individuals. |
| **Wait time** | Time an item stays blocked waiting for a decision. | Compare similar work types and complexity levels. |
| **Work flow** | Cycle time from start to completion; number of items in progress. | A single metric does not reflect the full context. |
| **Quality** | Defects found post-deployment or during acceptance testing. | Reducing time must not trade off skipping tests. |
| **Product outcome** | Can users complete the target task? | Cross-check qualitative feedback with appropriate usage data. |
| **Team experience** | Do members know who resolves bottlenecks and feel safe asking questions? | Collect safely; do not use for individual ranking. |

After two weeks, the team asks: "Did the new discussion approach reduce misunderstandings and wait time? How much extra time did it take? Should we keep, adjust, or stop it?" **Inspecting and then adjusting collaboration** is continuous improvement in the Agile spirit.

Note that before-and-after results can be influenced by task difficulty, requirement volume, staffing changes, or deployment conditions. The team should avoid inferring causation from just a few isolated numbers.

## 11. Applied Exercise

You are on a team developing an e-commerce application. In the last two Sprints, several stories were delayed because members disagreed on refund rules. The team lead proposes adding ten mandatory fields to the requirement form and holding a 45-minute daily status meeting.

**Tasks:**

1. Identify the team's primary problem: lack of data, lack of alignment, lack of decision authority, or lack of tools? What additional evidence do you need to tell them apart?
2. Propose a short interaction among the necessary roles; list three questions that must be clarified about refund rules.
3. Define the output of that interaction: business examples, acceptance criteria, a decision table, or backlog changes.
4. Propose one improvement to try over one Sprint, along with one or two metrics to know whether it worked.
5. Explain when a detailed form or approval process is still necessary in this scenario.

**Suggested solution approach:** The team should start from a real refund transaction, examining partial refunds, expired windows, or failed payments; invite the business owner, developer, and tester to clarify the rules. Then record shared examples and acceptance criteria, and track the number of stories bounced back due to misunderstanding along with decision wait time. If legal, accounting, or fraud-prevention obligations apply, the relevant approvals must still be executed and logged.

### Quick Self-Check

**Question 1:** A team has complete documentation and task management tools, yet members repeatedly understand deliverables differently. According to this Agile value, what is the first priority?

**Suggested answer:** Create an opportunity to clarify goals, examples, and acceptance criteria among stakeholders; then update documentation and tools to reflect the shared understanding.

**Question 2:** Does this value require dropping code review processes and automated testing?

**Answer:** No. Processes and tools have value, especially for quality and safety. They should help people collaborate, catch defects, and learn effectively.

**Question 3:** Does remote work contradict the value of "individuals and interactions"?

**Answer:** No. A team can collaborate synchronously and asynchronously, provided there are mechanisms to clarify issues, talk when needed, make decisions, and share information back.

**Question 4:** Why is an increase in meetings not enough to prove a team is more Agile?

**Answer:** Meetings are an activity; the outcomes to inspect are shared understanding, speed of unblocking issues, decision quality, and delivered product value.

## 12. Key Takeaways

- **"Individuals and interactions over processes and tools" is a prioritization, not an exclusion.** Processes and tools should serve the creation of value together.
- **The purpose of interaction is to create shared understanding and clear action.** Talking a lot does not equate to good collaboration.
- **Discuss to discover; record to retain; use tools to coordinate and verify.** These three should complement one another.
- **User stories, backlogs, Scrum, Kanban, and XP** provide useful structure for feedback and collaboration when used intentionally.
- **Continuous improvement** starts from an observed obstacle, a small change, and evidence of results—not from adding ceremonies simply because a methodology prescribes them.

When a team listens to users, clarifies disagreements, shares decisions, and takes collective responsibility for outcomes, it builds the foundation to **receive early feedback, deliver software incrementally, and adapt to change**. That is how the first Agile value becomes everyday behavior, rather than just a slogan on the wall.
