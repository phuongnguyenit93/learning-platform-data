# The Challenges of Locking Solutions While Understanding Still Evolves

In software development, teams often have to decide **what to build** before knowing for sure **what users truly need**, **whether the solution works in a real environment**, and **what will change during execution**. When a design, feature list, or implementation plan is treated as unchangeable too early, new knowledge is easily viewed as a nuisance rather than an opportunity to make the product better.

That is a major reason **Agile** thinking emerged: developing software in verifiable steps, delivering value incrementally, gathering early feedback, and adjusting plans based on what has been learned. Agile does not ask teams to change on a whim; Agile helps teams **keep goals and necessary constraints steady while leaving decisions that lack evidence open**.

## 1. What Does “Locking a Solution” Mean?

Imagine a team building a mentoring scheduling feature for a learning platform. The initial request from a stakeholder is:

> “Build a monthly calendar interface where learners can drag and drop a mentoring session into an open time slot, and then send a confirmation email.”

This description sounds very specific, yet it mixes the **problem** with **how to solve the problem**. Perhaps the learner's real goal is simply to find a suitable mentoring session, know for certain it was booked, and not miss the appointment. A drag-and-drop monthly calendar is *one* option, and not necessarily the best option for users who mostly interact on mobile phones.

The request can be separated into three layers:

| Decision Layer | Example in the Scheduling Feature | How Should It Be Treated? |
| --- | --- | --- |
| **Desired goal/result** (*outcome*) | Learners book a suitable session, avoid double bookings, and clearly understand booking status | Clarify and measure; change only when the business goal truly changes |
| **Constraints to respect** (*constraint*) | Show only slots permitted by the mentor; protect personal data; handle time zones consistently | Confirm early, verify continuously; do not arbitrarily bypass |
| **Concrete solution/design** (*solution*) | Drag-and-drop monthly calendar, list of time slots, email, in-app notifications | Treat as options or hypotheses to validate before committing deeply |

**Locking a solution too early** means turning an unvalidated choice into a hard-to-reverse commitment: approving every screen upfront, specifying every flow in full detail, signing off a rigid feature-by-feature scope, architecting around that assumption, and then measuring success by whether the design was built exactly as drawn.

Not every early decision is wrong. Teams still need decisions to start working. The problem lies in **a level of commitment disproportionate to the level of understanding**, especially when a decision carries a high cost of change.

## 2. Why Does Understanding Keep Changing After a Project Starts?

Software requirements are not always a complete set of existing facts that the team merely writes down. Many needs only become clear when users see a prototype, try a workflow, or use the product in real circumstances.

| Source of New Knowledge | What Can Be Discovered | Impact on the Initial Solution |
| --- | --- | --- |
| **Users and actual behavior** | Learners mostly book on mobile phones and rarely use drag-and-drop | Switch to a tap-friendly, easy-to-read list of time slots |
| **Business problem** | “Fast booking” matters less than preventing two people from claiming the same slot | Prioritize data consistency controls and slot confirmation |
| **Feedback from prototypes or early releases** | Users cannot distinguish between “requested” and “confirmed” | Add clearer states, messages, and handling rules |
| **Integrations and technical limits** | An external calendar service returns data slowly or is temporarily unavailable | Design error handling, synchronization, and retries |
| **Operations** | Mentors frequently reschedule close to session time, forcing support staff to intervene manually | Revisit reschedule/cancel workflows and change logs |
| **Regulations or policies** | New requirements arise regarding data retention or display | Adjust the design within mandatory bounds |

Some changes come from the external environment; others come from the team **learning something it did not know before**. Both cases require revisiting assumptions. They do not necessarily indicate incompetence from the person who wrote the initial request: without hands-on experience, even domain experts struggle to foresee every scenario.

It is important to distinguish:

- **Goal changes:** For example, the product shifts from serving individual learners to serving enterprises; the team must re-evaluate priorities.
- **Improved understanding of the problem:** For example, the goal remains convenient booking, but the team learns that learners need mobile access and fear double bookings; the solution should be adjusted even though the goal has not changed.
- **Uncontrolled scope creep:** Someone asks to add features unrelated to goals or evidence; the team must evaluate it rather than blindly accepting it just by calling it “Agile.”

## 3. Six Difficulties When Locking a Solution Too Early

### 3.1. Completing the Right Feature Specification While Solving the Wrong Problem

A team can deliver a drag-and-drop calendar that matches the specification while learners still struggle to book sessions. This is the gap between **output** (screens, APIs, number of features built) and **outcome** (users achieve their goal, fewer errors, reduced task time).

When “matching the spec” becomes the sole standard, discovering a better approach may be rejected as “out of scope.” The product satisfies handover criteria on paper yet fails to create value.

### 3.2. Changes Trigger Rework Across Multiple Layers

An initial choice can propagate from wireframes to UI, APIs, data models, test suites, user guides, and operational workflows. When the root assumption is wrong, all dependent components must change together.

For instance, if the entire booking model is built around dragging between calendar cells, switching to picking individual time slots may require updating processing flows, APIs, and tests. **The cost of change increases with the dependencies already built**, though no single fixed multiplier applies to every project.

### 3.3. Feedback Arrives Too Late

If a team only lets users try the software after building every feature, core assumptions remain unvalidated for a long time. Feedback then does not just ask to tweak a single screen; it can force the team to revisit many interrelated decisions.

Late feedback also creates reluctance to share bad news: the team has already invested significant effort, faces delivery deadlines, and may perceive changing direction as “starting over from scratch.”

### 3.4. Plans Create an Illusion of Certainty

A detailed multi-month schedule can look precise even when built on untested assumptions. Completion dates, effort estimates, and feature order are easily treated as firm commitments. When reality diverges, the team spends energy explaining variances instead of addressing risks.

Plans remain useful for coordinating budgets, staffing, and dependencies. Difficulty arises when **the plan's level of detail exceeds the team's ability to predict** and is not updated with new evidence.

### 3.5. Quality and Safety Face Difficult Trade-offs

When a wrong assumption is discovered close to release, teams are easily forced to choose between delaying delivery, cutting testing, or shipping a poor experience. If the software's structure does not allow incremental modification, even a small edit poses a major regression risk.

Agile only adapts well when paired with technical capability: appropriate automated testing, frequent integration, sufficiently simple design, error observability, and code refactoring. **Changing quickly does not mean lowering quality standards.**

### 3.6. Past Decisions Trigger Conflict and Sunk Cost Thinking

The original requester may defend the old solution because they approved it; the development team may resist change because they already did a lot of work; users feel their needs remain unmet. Discussions easily turn into arguments over who was right rather than evaluating evidence.

This reflects the **sunk cost trap**: continuing to invest in an unsuitable option just because resources were already spent on it. Past costs should be acknowledged, but the next decision should be based on **future remaining value and cost**.

### Common Impact Chain

```mermaid
flowchart TD
    A[Unvalidated initial assumption] --> B[Early commitment to a detailed solution]
    B --> C[Design and multiple dependent components]
    C --> D[Users test late]
    D --> E{Does feedback confirm the assumption?}
    E -->|Yes| F[Continue and refine]
    E -->|No| G[Rework multiple parts, renegotiate scope]
    G --> H[Rising cost, delays, and tension]
```

This diagram illustrates a **common risk**, not an inevitable law that every project suffers from. A solution chosen early based on reliable evidence and built with a modifiable structure can still work effectively.

## 4. End-to-End Scenario: Mentoring Scheduling for Learners

Suppose a team receives the goal: “Help learners self-schedule suitable mentoring sessions without needing a coordinator.” The team does not yet know how learners prefer to view schedules or what the most frequent issues are.

### Approach A: Lock the Entire Solution Upfront

1. A stakeholder describes a drag-and-drop monthly calendar, confirmation emails, and multiple filters.
2. The team writes specifications for all screens and designs the system tightly coupled to this flow.
3. The team implements the full feature set before organizing user testing with learners.
4. Learners report that drag-and-drop is very difficult on mobile; many simply want to see the next three available slots and their booking status.
5. The team must choose between keeping a hard-to-use experience, reworking multiple components, or delaying the release.

The flaw in Approach A is **not having a plan**, but giving an unvalidated solution too much commitment before getting feedback.

### Approach B: Treat the Solution as a Hypothesis and Deliver Useful Slices

1. The team agrees on the desired outcome: learners find valid slots, submit a booking request, and clearly see the status.
2. The team identifies high-risk assumptions: is a monthly calendar truly necessary? Which devices do learners use? When two people pick the same slot, who gets confirmed?
3. Before building the full system, the team lets users test paper or interactive prototypes of **two time-selection options**: a monthly calendar and a slot list.
4. The team builds a minimal complete functional slice (*thin vertical slice*): display available slots, submit a request, prevent double confirmation, display the result; with tests covering critical rules.
5. After real users use it, the team checks task completion and errors. They adjust the backlog: prioritizing simple slot selection and rescheduling over advanced filters if evidence supports it.

Approach B is not always faster at every single step. It creates the opportunity to **detect mismatches early**, when changes are still relatively small, and focus effort on what demonstrates value.

| Evaluation Criterion | Locking the Solution Too Early | Adaptive Development via Feedback |
| --- | --- | --- |
| Unit of commitment | Feature list and detailed design | Goals, constraints, and step-by-step validation results |
| Handling of assumptions | Implicitly assumed true | Explicitly stated, prioritizing validation of high-risk assumptions |
| When working software appears | Often after much work | Early, as usable and testable functional slices |
| View of change | Deviation from the approved plan | Input for re-deciding, with impact assessment |
| Progress assessment | How many listed items are completed | Tracking work while validating value and quality |

The traits in the left column describe **rigid solution locking**, not every phased project. Agile also requires forecasting, risk management, and appropriate scope agreements.

## 5. How Does Agile Reduce This Risk?

A value of the [Agile Manifesto](https://agilemanifesto.org/) emphasizes **responding to change over following a plan**. “Over” means the latter still has value; when new information emerges, the team considers adjusting the plan to serve the goal better.

The principles closest to this situation are delivering valuable software frequently, continuous collaboration with business people, welcoming changing requirements, and regularly reflecting on how to work. They are realized through learning loops:

```mermaid
flowchart LR
    A[Identify needs and assumptions] --> B[Choose what to validate]
    B --> C[Build prototype or working software]
    C --> D[Observe, measure, and gather feedback]
    D --> E[Adjust backlog and design]
    E --> B
```

Not every loop requires a public release. Some loops only test a prototype or review a workflow; others deliver working software to a limited user group. What matters is that **each loop reduces a meaningful uncertainty**.

### Connection to Agile Practices

| Practice | How It Helps When Understanding Evolves | Limitations to Remember |
| --- | --- | --- |
| **User stories and acceptance criteria** | State who needs what and why; provide observable examples to verify behavior | A user story is only a prompt for conversation, not a substitute for shared understanding |
| **Product Backlog** | Reorder work based on value, risk, and new knowledge | Reprioritization needs rationale and discussion with stakeholders |
| **Scrum** | Sprints provide focused cadence; Sprint Review enables inspecting the Increment and adapting the Product Backlog | The Sprint Goal must be respected; work scope can be clarified or negotiated with the Product Owner when needed, rather than arbitrarily changing the Sprint Goal |
| **Kanban** | Visualize work, limit work in progress (*WIP*), and observe workflow to spot bottlenecks | WIP limits do not automatically guarantee the team is building the right product; user feedback is still needed |
| **Extreme Programming (XP)** | Testing, refactoring, continuous integration, and simple design make change safer | Technical discipline must be maintained; merely calling something XP does not create adaptability |

Agile supports **controlled change**. Teams still must manage dependencies, delivery capacity, budgets, committed obligations, and the consequences of each adjustment.

## 6. How to Make Decisions When You Do Not Yet Know Enough

### Step 1. Clearly State the Problem and Outcome Before Describing Screens

Instead of starting with “Build a drag-and-drop monthly calendar,” start with a user story:

> **As** a learner wanting to meet a mentor, **I want** to see bookable time slots and receive clear confirmation, **so that** I can proactively organize my learning schedule.

Then record observable outcomes: learners complete time selection, no two confirmations occur for a single slot, and learners clearly know whether their request was accepted. Specific measurement targets should be agreed upon in the real context rather than picking numbers just to appear precise.

### Step 2. Distinguish Facts, Assumptions, and Constraints

A simple assumption table helps everyone see what is known and what needs to be learned:

| Statement | Classification | How to Handle |
| --- | --- | --- |
| “Most learners prefer dragging and dropping on a monthly calendar” | Experience assumption | Test a prototype with representative users |
| “A time slot can only be confirmed up to its permitted capacity” | Business rule | Define clearly, enforce, and test in the system |
| “The email service always responds immediately” | Integration assumption | Test error behavior, delays, and retries; design appropriate states |
| “Scheduling data must be protected per organizational policy” | Constraint | Clarify exact requirements with responsible owners and include in testing |

### Step 3. Prioritize Learning What Carries High Cost of Failure

You do not need to validate every assumption at once. Prioritize assumptions that are both **uncertain** and **high-impact if wrong**, especially if the related decision is hard to reverse.

For example, the possibility of two people double-booking the same slot must be handled before opening to real users; whereas the color of a calendar filter button can usually wait for later feedback. Useful questions include: *If this assumption is wrong, what breaks? How expensive is it to fix later? Is there a smaller way to test it?*

### Step 4. Design the Smallest Useful Validation Test

Each validation test should have a hypothesis, evidence to gather, and a follow-up decision. **Illustrative** examples, not research figures:

| Hypothesis | Suitable Experiment | Observations to Record | Possible Decisions |
| --- | --- | --- | --- |
| Learners select slots more easily using a list | Have representative learners perform the same task on two prototypes | Completion rate, time, interaction errors, tester explanations | Pick the more convenient view or retest if results are unclear |
| Users understand booking request states correctly | Test a flow with “pending,” “confirmed,” and “unsuccessful” states | Ability to explain the state and next action | Revise labels, messages, or handling flow |
| Calendar service may return errors or respond slowly | Test integration under controlled error and latency scenarios | Data consistency, error messages, retries | Add error handling and tests before expanding |

Interviews and prototype tests help uncover *why* an interaction is difficult; usage data helps show *what* happens in practice. When the observed sample is small, do not interpret a few trials as definitive conclusions for all users.

### Step 5. Deliver a Complete Functional Slice and Maintain Quality

A good functional slice cuts through the necessary layers so users can accomplish something meaningful. For scheduling, that might be: **view valid slots → pick a time → system checks availability → receive confirmation status**. It is small in scope yet does not skip security, correctness, or necessary testing.

Do not equate “incremental delivery” with building the UI first and leaving all real logic until the end of the project. Prioritize a *working* user flow to obtain reliable feedback.

Example of testable acceptance criteria:

```gherkin
Feature: Dat lich mentoring
  Scenario: Hai hoc vien chon khung gio chi con mot cho
    Given khung gio A chi con 1 cho trong
    When hai hoc vien yeu cau dat khung gio A gan nhu dong thoi
    Then he thong chi xac nhan toi da 1 luot dat cho
    And hoc vien con lai nhan trang thai khong thanh cong ro rang
```

This scenario expresses the **desired business behavior**; specific locking mechanisms or concurrency handling are implementation decisions requiring dedicated design and testing. The text inside the code example is written without diacritics for compatibility with many BDD tools; business content should still be agreed upon clearly in plain language.

### Step 6. Use Feedback to Change the Backlog, Not Just Record Opinions

After each test or software delivery, the team can ask:

1. What was confirmed? What was disproved or still lacks sufficient data?
2. Is the user's goal being met better than before?
3. Which backlog item is now most worth doing? Are any items worth dropping?
4. How does changing direction affect cost, dependencies, commitments, and quality?

The conclusion may be to **continue**, **adjust**, **test further**, or **stop an option**. Stopping a non-value-adding feature early is also a valuable learning outcome.

### Step 7. Record Decisions and When to Revisit Them

For decisions with broad impact, write briefly: context, options considered, current evidence, rationale, consequences, and signals to trigger a review. An *Architecture Decision Record (ADR)* may suit architectural decisions; a line in the backlog or product log may suffice for a small experiment.

Recording decisions helps newcomers understand **why the team currently works this way**, rather than turning every past decision into an “immutable rule.”

## 7. What Should Be Stabilized and What Should Be Left Open?

Adaptability does not mean everything is temporary. Products need stable commitments so users can trust them and teams can coordinate.

| Should Clarify and Keep Consistent | Can Decide Gradually or Change with Evidence |
| --- | --- |
| Desired user value and outcomes | Screen layout and specific interactions |
| Defined security policies, access permissions, and legal obligations | Data presentation and code organization meeting those policies |
| Data invariants and critical business rules | Algorithm or architecture implementation details when multiple options exist |
| External integration interfaces with compatibility commitments | Internal details that can be refined after testing |
| Real budget, deadline, or capacity limits | Ordering of non-mandatory features, level of detail in distant plans |

For hard-to-reverse decisions such as choosing a data platform, integration contracts, or authorization structures, teams should invest more in risk exploration, technical spikes (*spike*), decision records, and migration options. For easy-to-change decisions like display labels or UI component order, a simple choice can usually be made and refined based on feedback.

A pragmatic principle is to **commit to the necessary degree, at the moment enough information is available, with reversibility proportional to risk**. Sometimes regulatory deadlines or release schedules force a choice before full evidence exists; in those cases, explicitly document open assumptions and manage the risk instead of declaring the choice guaranteed to be right.

## 8. Misconceptions to Avoid

- **“Agile means no planning.”** Agile still has goals, forecasts, and plans. The difference is that plans are updated as knowledge evolves.
- **“Whenever there's a change, just add it to the Sprint.”** In Scrum, the Sprint Goal provides focus. Work scope can be clarified or negotiated with the Product Owner as more is learned, but should not be changed uncontrollably in ways that break the Sprint Goal.
- **“Building a minimal version means accepting severe bugs.”** A small-scope release must still meet necessary safety, business, and quality requirements.
- **“Whatever the user asks for, build it immediately.”** Feedback is information for understanding needs. The team still has to verify context, assess impact, and prioritize against overall goals.
- **“Meeting frequently is enough to be adaptive.”** Without working software or prototypes to observe, usage data, and the authority to adjust decisions, meetings rarely create a real learning loop.
- **“Flexible design means no architecture is needed.”** Good architecture clarifies boundaries, invariants, and expected points of change, enabling controlled modification.

## 9. Thinking Exercise: Choosing What to Validate First

A stakeholder demands that the learning app have a **daily points leaderboard**, believing learners will study harder. The team has two weeks to propose an implementation direction.

Try answering before looking at the hints:

1. What is the real **goal**? Is “having a leaderboard” a goal or a solution?
2. Which **assumptions** are currently being treated as facts?
3. What **small experiment** could gather evidence without building the entire system?
4. Which **constraints** must be clarified immediately?
5. After the experiment, what signals would lead you to **continue**, **adjust**, or **drop** the leaderboard?

**Analysis hints:** The goal may be to increase study consistency or lesson completion rates. The assumption is that points-based competition helps and does not backfire for different learner groups. The team can research context, test a prototype with a small group, compare it against a personal progress feedback option, and observe behavior and sentiment. Privacy when publishing scores, cheating risks, and effects on beginners must be considered. If a leaderboard demotivates learners, the team should change approach even if they already have a polished design.

## 10. Key Takeaways and Self-Check

**Core takeaway:** When understanding is still evolving, freezing an unvalidated solution easily leads teams to build to the design while missing the need, receive late feedback, and pay high rework costs. Agile development reduces risk by clarifying desired outcomes, validating assumptions, delivering value in small pieces, maintaining technical quality, and updating choices based on evidence.

Self-check questions:

1. Why might a request describing a specific screen not reflect the underlying root need?
2. Give an example of a **stable goal** where the **solution needs to change**.
3. How should an uncertain assumption with a high cost of correction be handled?
4. Why do frequent releases without testing, observability, and code modifiability still fail to create sustainable adaptability?
5. When should a team decide early and record a clear commitment rather than deferring every decision?

Once you can answer these questions, you have the foundation to study Agile values and principles, user stories, backlogs, Scrum, Kanban, XP, and workflow metrics more deeply: each practice is a tool to **learn faster and make better decisions**, not an end in itself.
