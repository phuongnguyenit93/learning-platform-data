# Orientation: Learning Path from Foundational Mindset to Team Practice

Agile is an adaptive product development approach for contexts where user needs, technical solutions, or business conditions still evolve. Rather than trying to specify every requirement upfront and inspecting only at the end, the team regularly creates a usable piece of the product, gathers feedback, learns from results, and adjusts upcoming work.

In the **AGILE_DEVELOPMENT** module, the learning path progresses from **Agile values and principles** to **user stories, backlogs, Scrum, Kanban, XP, and workflow measurement**. The aim is to understand why each practice exists, select a combination suited to your context, and work with a small team to deliver increments, obtain early feedback, and improve continuously.

This lesson lays out that learning sequence alongside an end-to-end scenario so you can turn knowledge into action rather than memorizing isolated terms.

## 1. Learning Goal and Sequencing Principles

By the end of this path, you should be able to:

1. Explain the four Agile values and connect them to everyday software team decisions.
2. Turn a user problem into a product goal, user stories with acceptance criteria, and a prioritized Product Backlog.
3. Break work into verifiable small slices, and choose and practice Scrum, Kanban, or XP techniques based on real needs.
4. Collaborate with teammates to plan short horizons, make progress visible, deliver usable software, and collect feedback.
5. Read product-value and workflow signals to propose a concrete improvement and verify whether it worked.

Follow the sequence **mindset → user value → small slices → team coordination → technical quality → measurement and improvement**. Learning a board tool before understanding goals often creates nothing more than a neat task list; learning Scrum before knowing how to slice requirements easily leaves Sprints bloated with unfinished work.

```mermaid
flowchart LR
    A[Understand Agile values] --> B[Discover needs]
    B --> C[Write stories and order backlog]
    C --> D[Coordinate with Scrum or Kanban]
    D --> E[Deliver software with XP practices]
    E --> F[Gather feedback and measure workflow]
    F -->|Adjust assumptions and priorities| B
```

This is an **iterative learning loop**, not a one-pass sequence of steps. For example, when metrics show items stalling in testing, the team can revisit story slicing, WIP policies, or test automation.

## 2. End-to-End Scenario: Workshop Registration System

Suppose a three-person team is building an app for learners to register for workshops. Today, attendees message organizers; rosters are entered manually, leading to double-bookings and difficulty telling which sessions still have seats. The team does not yet know whether users need online payment, automated emails, or simply a straightforward registration form.

**Initial hypothesis:** if learners can view the schedule, see remaining seats, and self-register, organizer data-entry effort will drop and registration will feel smoother. This is a hypothesis to test, not an established fact.

To test it, the team can deliver a first slice: view workshops with open seats, pick a session, enter an email, and see immediate on-page confirmation. Next, the team observes pilot users, checks registration data, and decides what to build next. This scenario threads through the learning stages below.

## 3. Stage 1 — Understand the Agile Mindset and Values

### 3.1. Start with the Problem to Solve

Software development holds many unknowns: whether users truly want a feature, which implementation works, whether requirements shift, and how much work the team can ship at acceptable quality. Agile shortens the distance between **decision** and **evidence** through cycles of planning, building, inspecting, and adapting.

The four values of the Agile Manifesto are:

| Prioritized value | Meaning in practice |
| --- | --- |
| Individuals and interactions over processes and tools | Communicate proactively to unblock issues; tools serve coordination. |
| Working software over comprehensive documentation | Prove progress with running, tested, and tryable results. |
| Customer collaboration over contract negotiation | Frequently validate needs, value, and feedback with stakeholders. |
| Responding to change over following a plan | Update priorities when reliable new information arrives. |

The items on the right **still carry value**; Agile emphasizes the left side when weighing how to generate value under uncertainty. For example, teams still write necessary API docs and operational runbooks, yet never treat page counts as a substitute for a tested feature.

The twelve Agile principles can be learned in practical clusters:

- **Deliver value early and frequently:** put useful software in users' hands and welcome changes that help customers meet their goals.
- **Collaborate directly:** business experts and builders work together, favoring clear conversation and supporting self-organizing teams.
- **Maintain quality and a sustainable pace:** care about solid engineering, clean design, steady rhythm, and long-term maintainability.
- **Keep it simple, learn, and self-adjust:** avoid unnecessary work, inspect working software, and regularly refine how the team collaborates.

**Individual exercise:** for the workshop app, write down two assumptions that might be wrong and how to test each within one week. For example, "Users need confirmation emails" can be checked using an on-screen confirmation plus a brief post-signup question. Crucially, define **what evidence** would make you keep or change the assumption.

**Sign of mastery:** you can explain why shipping early and gathering feedback lower risk, without mistaking Agile for "no planning, documentation, or engineering discipline."

## 4. Stage 2 — From Needs to Verifiable User Stories

### 4.1. Distinguish Outputs from Outcomes

"Completing the registration screen" is an **output**; "learners self-register successfully without organizers typing entries" is the **desired outcome**. Teams need both: outputs to create capability and outcome signals to verify that capability helps.

For the workshop scenario, you might set an experimental target: *in a pilot with five learners, at least four finish registering without assistance*. The numbers and participant count here are **illustrative targets**, not empirical data or universal standards.

### 4.2. Write Stories from the User's Perspective

A concise template:

> As a **[role]**, I want **[capability]**, so that **[benefit]**.

Example:

> As a learner, I want to pick an open workshop session and register with my email so that I can reserve a seat without messaging organizers.

A story starts a conversation rather than acting as a full specification. Clarify happy paths, error cases, and quality expectations. You can capture **acceptance criteria** for the story like this:

```gherkin
Scenario: Registering for an open session
  Given the workshop session has at least one seat available
  When the learner provides a valid email and confirms registration
  Then the system saves the registration for that session
  And displays a registration success message

Scenario: Registering when full
  Given the workshop session is already at capacity
  When the learner requests registration
  Then the system does not create a new registration
  And explains that the session is full
```

These two criteria help the team and stakeholders align on the meaning of "done." In real implementation, also settle duplicate signups, network errors, and concurrent last-seat requests.

### 4.3. Slice Small to Deliver Value

A story like "Build the entire workshop management system" is too big to test early. Split along observable user behaviors instead:

1. View schedule and remaining seats per session.
2. Register for a session by email and see confirmation.
3. Check existing registration status.
4. Receive a confirmation email if pilot tests show users need it.
5. Cancel registration under organizer rules.

Each slice should pass through UI, business logic, storage, and testing to form **complete behavior**. Splitting sequentially into "build database," "build API," and "build UI" can assist technical tasking, yet each layer alone proves no benefit to learners.

**Exercise:** write three user stories, each with a clear benefit and at least two acceptance criteria. Have someone playing a user read them and point out ambiguities.

**Sign of mastery:** someone else can use your acceptance criteria to decide whether a story works properly.

## 5. Stage 3 — Build and Prioritize a Product Backlog

The **Product Backlog** is an ordered, continuously updated list of what is needed to improve the product. It is not a binding promise that every initial idea will be built. Whoever owns prioritization weighs value, urgency, risk, dependencies, and recent user learning.

An illustrative backlog for the workshop product:

| Current rank | Item | Why placed here? | How to verify |
| --- | --- | --- | --- |
| 1 | View sessions and remaining seats | Needed so learners know what they can pick | Pilot users locate a fitting session |
| 2 | Register via email | Tests the product's core value proposition | Registration is saved and confirmed accurately |
| 3 | Block full or duplicate registrations | Prevents bad data and builds trust | Edge cases are rejected cleanly |
| 4 | View registration status | Cuts down inquiries to organizers | Users can look up status themselves |
| 5 | Send confirmation email | Helpful, though can await evidence | Users receive and understand the email |
| 6 | Advanced analytics reports | Not needed for the initial pilot | Organizers confirm concrete reporting needs |

This list represents only **one prioritization snapshot in time**. If pilot tests reveal organizers must verify email addresses before locking a seat, the team must revisit item order and scope.

During **backlog refinement**, the team clarifies value, acceptance criteria, splits oversized items, and surfaces dependencies. Not every item needs equal depth: near-term work needs more clarity than distant ideas. If estimates are used, use them to spark conversation around complexity and risk rather than treating point estimates as exact hour counts.

**Team exercise:** spend 20 minutes ordering the six items above. Each member contributes one rationale, one risk, and one open question. Record your decisions and what conditions would reverse the order.

**Sign of mastery:** the team selects the smallest valuable slice to test with users and explains why remaining items wait.

## 6. Stage 4 — Coordinate as a Team Using Scrum, Kanban, and XP

These three approaches serve distinct roles. **Scrum** is a framework for working in Sprints and inspecting and adapting regularly. **Kanban** visualizes, manages, and improves workflow, especially when work arrives continuously. **Extreme Programming (XP)** emphasizes engineering practices keeping software safely changeable. Teams can apply XP techniques while running Scrum or Kanban.

| Learning focus | Scrum | Kanban | XP |
| --- | --- | --- | --- |
| Focus | Product goals, Sprint Goals, Sprint-based feedback | Flow from start to finish and steady delivery | Code quality, rapid technical feedback, changeability |
| Typical coordination | Sprint Planning, Daily Scrum, Sprint Review, Sprint Retrospective | Visualized work, WIP limits, managing blocked items, improving flow | Pair programming, test-driven development, continuous integration, refactoring |
| Easy starting fit | Product teams able to align around shared short-term goals | Maintenance or support teams handling frequent unplanned requests | Teams needing fast feature delivery while protecting safe editability |
| Key question | "What value does this Sprint create?" | "What is stuck and how do we finish it?" | "How do we know today's change didn't break yesterday's feature?" |

### 6.1. Scrum: Learn from a Full Sprint Cycle

A Scrum Team consists of **Product Owner**, **Scrum Master**, and **Developers**; these are collaborative accountabilities rather than a management hierarchy. The Product Owner maximizes product value and manages the Product Backlog; the Scrum Master helps Scrum be understood and applied effectively; Developers build an Increment meeting quality standards.

Within each **Sprint** (one month or less), the team practices:

1. **Sprint Planning:** align on why the Sprint is valuable, what can be done, and how to do it; outputs include the Sprint Goal and Sprint Backlog.
2. **Daily Scrum:** Developers inspect progress toward the Sprint Goal and adjust daily plans; capped at 15 minutes, not a status report to management.
3. **Continuous development and testing:** create a usable Increment meeting the agreed **Definition of Done (DoD)**; never wait until Sprint end to integrate.
4. **Sprint Review:** inspect outcomes with stakeholders, discuss what changed, and adapt the Product Backlog as needed.
5. **Sprint Retrospective:** review ways of working and identify improvements to raise quality and effectiveness next Sprint.

The three commitments of Scrum artifacts are **Product Goal** for Product Backlog, **Sprint Goal** for Sprint Backlog, and **Definition of Done** for Increment. Understanding these links prevents reducing Scrum to merely attending meetings.

### 6.2. Kanban: Observe Workflow and Curb Unfinished Work

An initial Kanban board might look like:

```text
Backlog → Ready → In Progress (max WIP 2)
                         ↓
                   Verify (max WIP 1) → Done
```

**WIP (work in progress)** is the count of items started yet unfinished within a defined boundary. If "Verify" is full, the team should prioritize finishing and unblocking items there before pulling new work. Policies must be explicit: when work can be pulled, when cards move columns, what counts as blocked, and what defines done. The WIP numbers above are merely starter examples, not universal mandates.

Kanban pays off when teams monitor processing time, aging of active items, and wait causes, then improve the process together. Moving cards on a board is step one; the real goal is work **reaching completion** steadily.

### 6.3. XP: Protect the Ability to Change

For workshop registration, try these XP practices:

- **Test-driven development (TDD):** write a small test for desired behavior, watch it fail, write minimal code to pass, then improve structure.
- **Pair programming:** two engineers tackle a problem together, reviewing assumptions and bugs while swapping roles regularly.
- **Continuous integration:** integrate changes frequently and run automated tests to catch defects early.
- **Refactoring:** refine internal design while preserving observable behavior, backed by tests for confidence.
- **Simple design and sustainable pace:** favor solutions good enough for verified needs and avoid building technical debt through constant rushing.

**Exercise:** compare a product team working in Sprints with a support team handling ad-hoc requests. Pick Scrum or Kanban as the primary coordination method for each, then select two shared XP practices. Justify choices via workflow nature, risks, and desired feedback.

**Sign of mastery:** you know which practice solves which problem, never equate Agile with Scrum, and do not view a Kanban board as merely a status tracker.

## 7. Stage 5 — Run a Realistic Cycle with a Small Team

Suppose the workshop team has three developers and one user representative giving feedback. To learn, the team picks a **one-week Sprint**. This duration is an exercise choice, not a general Scrum rule. In an operations context with continuous arrivals, run the same exercise using Kanban and periodic review checkpoints.

### 7.1. Before Starting

The team aligns on:

- **Provisional product goal:** attendees self-register for workshop seats without manual organizer entry.
- **Sample Sprint Goal:** a learner can find an open session and complete registration in a pilot environment.
- **Completable items:** workshop list; registration form; result message; minimal handling when full.
- **Sample DoD:** code reviewed or paired; key tests passing; merged into shared branch; zero known critical defects in delivered behavior; users can try it in the agreed environment.

DoD defines overall quality for the Increment. **Acceptance criteria** define behavior for individual stories. A story passing a few acceptance criteria yet untested and unintegrated is not done under the sample DoD.

### 7.2. Flow of a Learning Sprint

| Moment | Activity | Expected evidence or output |
| --- | --- | --- |
| Start of week | Sprint Planning, slice items small, clarify acceptance criteria | Sprint Goal, Sprint Backlog, and verification approach |
| Daily | Daily Scrum, check board, unblock, coordinate build | Daily plan adjusted to reality |
| Mid-week | Pair programming or code reviews, testing, frequent integration | Functional slices progressively meeting DoD |
| End of week | Sprint Review with learner stand-in and organizers | Live demo of working software, logged feedback, priority updates |
| After Review | Sprint Retrospective | One concrete improvement with owner, metric, and follow-up date |

**Example feedback:** users register successfully yet remain unsure whether their submission went through because the confirmation message is too faint. The team captures this observation and raises confirmation clarity to high priority. When such feedback surfaces at Sprint Review, it informs upcoming work; there is no need to pretend the initial plan was flawless.

**Example Retrospective improvement:** several stories waited for review until week's end. The team tries a policy: "dedicate a shared daily window to review pending changes," then checks review wait time next Sprint. This is a measurable improvement hypothesis, not a vague pledge to "collaborate better."

### 7.3. If Learning with Kanban Instead of Sprints

Keep the same backlog and DoD, yet manage work via a board with WIP limits, pulling new work only when capacity permits and checking blocked items daily. Schedule regular product feedback and workflow improvement sessions. Either way, clarify **when users can test results** and **who holds priority decision authority**.

## 8. Stage 6 — Measure to Learn and Improve

Never judge Agile by meeting counts, tickets created, or busyness. Track two dimensions: **value to users** and **ability for work to reach completion**.

### 8.1. Signals from Users

For the workshop app, track pilot registration completion rates, organizer assistance requests, duplicate booking errors, or feedback on confirmation clarity. Specify cohort, timeframe, and collection method to avoid generalizing isolated opinions.

### 8.2. Signals from Workflow

| Metric | Practical meaning | Improvement question |
| --- | --- | --- |
| **WIP** | Number of items currently in progress and unfinished | Is the team starting too much at once? |
| **Cycle time** | Time from when an item actively starts until completion, within agreed boundaries | Which step makes work drag or fluctuate? |
| **Lead time** | Time from request intake at a defined point to completion | How long do requesters wait? |
| **Throughput** | Number of items completed within a time window | How many quality items does the team deliver over time? |
| **Work item age** | Elapsed time an active item has spent unfinished | Which item needs immediate attention and unblocking? |

Hypothetical example: in one week a team finishes four stories with cycle times of **1, 2, 4, and 5 days**. Mean cycle time in this tiny sample is **(1 + 2 + 4 + 5) / 4 = 3 days/story**, and throughput is **4 stories/week**. These numbers only illustrate calculation; they are insufficient to guarantee four stories next week. Observe trends, spread, and causes of waiting.

If the "workshop registration" story takes five days because of test-environment waits, improving environments and integration helps more than telling people to type faster. If many stories run unusually long, examine story slicing and dependencies.

**Velocity** (if using story points) can aid planning within the same team across Sprints. Never compare velocity across teams or turn story points into individual quotas: estimation styles and story sizes vary, quickly encouraging point gaming over value.

A solid improvement cycle runs: **Observe → Hypothesize root cause → Test one change → Remeasure → Keep or adjust**. Keep definitions consistent when measuring and avoid changing too many variables simultaneously so lessons stay clear.

**Sign of mastery:** you spot a bottleneck from the board and metrics, propose a testable improvement, and connect it to delivery quality and user experience.

## 9. Six-Week Practice Roadmap for a Learning Cohort

The schedule below is a suggestion for beginners and can be shortened or extended as needed. Each week should conclude with an observable **learning artifact** others can inspect.

| Week | Focus | Practice task | Completion evidence |
| --- | --- | --- | --- |
| 1 | Agile mindset, four values, feedback and adaptability | Analyze one user need, identify two risky assumptions | Problem summary, goal, assumption tests |
| 2 | User stories, acceptance criteria, value slices | Interview someone playing a learner, write and split stories | Three stories with verification examples, sketched pilot flow |
| 3 | Product Backlog, prioritization, refinement | Order workshop backlog, negotiate first release scope | Prioritized backlog with rationale, Sprint Goal or short-term delivery target |
| 4 | Scrum, Kanban, and working agreements | Simulate Planning, Daily, Kanban board, WIP limits | Transparent board, clear roles and completion policies |
| 5 | XP, integration, testing, Increment delivery | Jointly implement one slice with tests and review | Working slice meeting DoD, testable by users |
| 6 | Review, Retrospective, flow metrics, improvement | Gather feedback, review lead/cycle time, test an improvement | Brief report: lessons learned, backlog shifts, experiment outcome |

You do not need mastery of TDD, Scrum, or flow forecasting in exactly six weeks. The objective is completing **one closed loop** from identifying a need to adapting practices based on evidence, then repeating with harder scenarios.

## 10. Self-Assessment and Common Learning Pitfalls

### 10.1. Integrated Assessment Exercise

Run a 60–90 minute team workshop on the prompt: *"Organizers want learners to register and cancel workshops without manual messaging."* Deliver:

1. A brief description of target users, the problem, and signals showing the solution helps.
2. A prioritized backlog with at least three user stories with acceptance criteria and one slice small enough to test.
3. A choice of Scrum or Kanban with rationale; roles, workflow policy or Sprint Goal, and Definition of Done.
4. A demo script for the first increment, feedback plan, and engineering practices safeguarding quality.
5. One user-value metric, two workflow metrics, and one testable improvement hypothesis.

Grade each output across three levels: **unclear** (merely recites buzzwords), **competent** (provides sound decisions and evidence), **strong** (explains trade-offs, conditions to reverse decisions, and verification). Consider the team ready for group projects only when all five deliverables reach at least "competent."

### 10.2. Misconceptions to Spot Early

| Misconception | Practical correction |
| --- | --- |
| Agile means no planning | Plan short horizons with clear goals and update when new evidence arrives. |
| Holding all Scrum meetings means being Agile | Judge by Done Increments, genuine feedback, and improvements that show results. |
| More items "In Progress" means faster work | Limit WIP; finish active items before pulling new ones. |
| Stories are technical task lists | Write around user behavior and benefit; nest technical subtasks under the story if needed. |
| Sprint Review is just a demo for management | Inspect outcomes, market changes, and product next steps together with stakeholders. |
| Move fast now, test later | Build quality directly into each cycle through tests, integration, and DoD. |
| High story points equal high productivity | Cross-check against value, quality, workflow, and predictability; avoid point races. |
| Retrospective is a venting session | Lock in one small change with an owner and verify its effect next cycle. |

## 11. Adapting the Sequence to Context

Beginners should follow the suggested sequence above to grasp connections. Once foundations are solid, teams can shift emphasis:

- **Building a new product with unclear needs:** spend extra cycles on user discovery, small stories, and Sprint Reviews to avoid prematurely investing in unwanted features.
- **Continuous operations, bug fixes, and support:** emphasize Kanban boards, work-class policies, WIP limits, work item age, and response times.
- **High-reliability systems:** invest more time learning automated testing, CI, reviews, safe change practices, and DoD while still delivering small slices for frequent verification.
- **Teams distributed across time zones:** keep backlog transparent, document decisions, response windows, and async updates; preserve direct conversations when untangling complex problems.

A mature team does not need to "pick sides" between Scrum, Kanban, and XP. What matters is identifying **the problem at hand, non-negotiable principles, practices that solve the problem, and evidence proving those practices work**.

## 12. Readiness Checklist Before Group Practice

Before stepping into larger group exercises, check yourself:

- [ ] I can distinguish Agile values from individual ceremonies or tools.
- [ ] I can state clearly who the user is, what their problem is, and which outcome to observe.
- [ ] I can write a small story with acceptance criteria and prioritization rationale.
- [ ] I understand how the Product Backlog updates as new information arrives.
- [ ] I can explain Sprint Goal, Increment, Definition of Done, and the purpose of Review and Retrospective.
- [ ] I know how to read a Kanban board, limit WIP, and spot blocked items.
- [ ] I can select several XP practices to preserve quality when changing fast.
- [ ] I use user feedback alongside workflow metrics to propose an improvement experiment.

Once a team can **state hypotheses, deliver working software, observe outcomes, and make new evidence-based decisions**, the journey from Agile mindset to team collaboration has turned into real capability. Subsequent cycles will stabilize and deepen that capability.
