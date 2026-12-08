# User Stories: Structuring User, Need, and Benefit in Story Descriptions

A **user story** helps a development team understand **who needs a capability, what they want to do, and why that is useful**. For example, "build a workshop registration screen" describes a piece of work to build without explaining what difficulty users are facing. When expressed from the user's perspective, the team has a basis to discuss options, choose solutions, break work into small pieces, deliver early, and verify results.

In the **AGILE_DEVELOPMENT** module, writing user stories is a practice that supports Agile thinking: delivering valuable software incrementally, getting early feedback, and continuously improving. User stories can work alongside a Product Backlog, Scrum, Kanban, XP engineering practices, and workflow metrics. However, **a grammatically correct sentence template does not guarantee the right need**. Value comes from asking questions, talking with stakeholders, and using real evidence to adapt.

This lesson focuses on the **user – need – benefit** structure, how to write each element, and how to check consistency across them. Examples use a hypothetical product: a workshop registration system for learners and organizers.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the meaning of the three elements **Who**, **What**, and **Why**.
2. Choose a sufficiently specific user role, distinguishing direct users, operators, and decision makers.
3. Write a need as an observable behavior or outcome, avoiding premature implementation details.
4. State a meaningful benefit, distinguishing user benefit from business goals and unverified hypotheses.
5. Spot stories that are vague, role-mismatched, lacking value, or bundling multiple behaviors, and ask questions to fix them.
6. Use a story as the foundation for **Conversation**, **Confirmation**, acceptance criteria, splitting, and INVEST review.
7. Connect the promise in the Why clause to post-delivery evidence in order to adapt the Product Backlog.

## 2. The Who – What – Why Template

A common template:

> **As a** [user or role], **I want** [need or capability], **so that** [benefit or purpose].

English template: *As a [type of user], I want [some goal], so that [some benefit]*. This is a **popular mnemonic**, not a mandatory syntax in Agile or Scrum.

Example:

> **As a first-time workshop learner**, I want to **see sessions with open seats and submit a registration request online**, so that **I can proactively choose a fitting schedule without messaging the organizers**.

| Element | Key Question | In the Example | Purpose |
| --- | --- | --- | --- |
| **Who – User** | Who has the need? In what context? | First-time workshop learner | Chooses the perspective, who to talk to, and how to test |
| **What – Need** | What do they want to be able to do? | See available sessions and submit a request | States a user-observable behavior |
| **Why – Benefit** | How do they benefit once they can do it? | Proactively pick a time, reduce manual inquiries | Guides prioritization and result evaluation |

The three parts must be **causally connected**: the chosen user genuinely has that need; the behavior solves one of their problems; and the benefit explains why the behavior is worth doing. If you change Who to "accountant" while What remains self-registering for a workshop, the story has likely picked the wrong perspective. If Why merely repeats What, the team does not yet know where the value lies.

### 2.1. A Short Story Does Not Mean Ignoring Important Details

The Who–What–Why template captures the core idea on a Product Backlog card. During execution, the team still needs to discuss business rules, access permissions, exceptions, testing, Definition of Done, and how to measure the benefit. Do not cram every detail into a single sentence that makes the story hard to read.

Not every backlog item has to start with "As a...". A natural phrasing like "Learners can view their registration status so they do not have to message organizers again" can still be a useful story if the team understands the three elements and holds a thorough conversation.

## 3. Who: Identifying the User and Context

### 3.1. "Users" Can Hold Multiple Roles

A product may serve:

- **Direct users:** learners searching for sessions and registering.
- **Operators:** coordinators reviewing requests, managing seat capacity, and handling cancellations.
- **Buyers or decision makers:** organization representatives concerned with cost, experience, and outcomes.
- **Affected parties:** instructors receiving attendee lists and preparing content.

One person may wear different hats in different situations. **A role in a story describes a perspective toward a goal**, which does not have to match a job title or a coded permission role.

| How Who Is Written | Common Issue | How to Clarify |
| --- | --- | --- |
| "As a user..." | Unclear whom to ask or in what context to test | "As a learner picking their first workshop..." |
| "As an admin..." | Names an account permission rather than the actual job | "As a coordinator responsible for confirming registrations..." |
| "As a customer..." | Could be the payer, end user, or another stakeholder | Identify who actually performs the action in What |
| "As a mobile learner..." | Useful when device constraints affect the need | Mention the device only when it genuinely matters |
| "As the system..." | Easily hides who actually benefits | See if a human/consuming service benefits, or use a technical backlog item |

Do not over-specify without evidence: a story rarely needs someone's exact age, phone model, and address to define the need. Keep only traits that affect the goal, constraints, or verification.

### 3.2. Role, Persona, and Segment

A **role** is a purpose or responsibility during use, such as learner or coordinator.

A **persona** is a representative profile of a user group capturing goals, behaviors, obstacles, and context. Personas are valuable when grounded in research; an invented persona is a **hypothesis to test**, not a fact about all users.

**Segments** distinguish groups with relevant behavioral differences, such as first-time registrants versus repeat attendees. Both share the learner role, yet their needs may differ:

- First-timers need to understand how **"request received"** differs from **"seat confirmed."**
- Frequent attendees may want to quickly check previously submitted registrations.

Only split into separate stories when the difference creates distinct behaviors, rules, or benefits to verify. Never create one card per persona simply because multiple user profiles exist.

### 3.3. Questions for Choosing Who

1. **Who** faces the problem or directly benefits from the stated capability?
2. **When** do they encounter that problem?
3. Is there another role with significantly different permissions or goals?
4. Whom can the team **observe or interview** to verify the need?
5. Does choosing this role clarify access-control and data-privacy requirements?

For example, "view the full registrant list" belongs to a coordinator; "view my registration status" belongs to a learner. Merging both into "users view registration data" obscures permission boundaries and distorts the goal.

**Sign of a strong Who:** the team knows whom to ask, the usage scenario, the relevant role, and who can confirm the problem truly exists.

## 4. What: Expressing the Need Rather Than Implementation Tasks

### 4.1. User Behavior and Implementation Are Two Different Layers

The What clause should state **a capability the user wants**. Technology details are usually the team's chosen way to build that capability.

| Initial What | Why It Is Weak | Need-Focused What |
| --- | --- | --- |
| "Create a registrations database table" | Only a development step | "Submit and persist a session registration request" |
| "Write a POST registration API" | Users do not interact directly with HTTP methods | "Register for a session with open seats" |
| "Make a prominent orange button" | Locks in a UI solution before understanding the problem | "Notice the registration action on the session details page" |
| "Build a modern dashboard" | Does not say what the user needs to know | "See confirmed and pending seat counts per session" |
| "Support workshop CRUD" | Technical jargon hides actual behavior | "Coordinator updates schedules and closes registration when a session is full" |

Technical solutions do not always need to be hidden. If users genuinely need CSV export to work with a confirmed external tool, CSV format can appear in the need or acceptance criteria. What matters is that **the reason for choosing the solution is clear**, not merely technical habit.

### 4.2. The Need Must Be Small Enough to Understand and Verify

Overly broad story:

> As a learner, I want to manage my entire workshop experience, so that it is convenient.

"Manage entire" could encompass search, registration, payment, cancellation, notifications, and reviews. The team cannot easily tell when it is done or get early feedback on any single behavior.

Smaller behaviors:

1. View workshops with open seats on desired dates.
2. Submit a registration request for a workshop.
3. View the status of a submitted registration.
4. Cancel a registration before the allowed deadline.
5. View attendance instructions once confirmed.

Each behavior can carry its own benefit, though business dependencies must be clarified. For instance, if the system accepts a request **without returning a clear status or confirmation**, learners may still have to message organizers. Thus, the first slice may need "submit a request **and receive a clear outcome**."

### 4.3. Write with Observable Verbs and Outcomes

Verbs like **view, search, select, submit, receive, edit, cancel, compare, confirm** usually enable better testing than vague words like "improve," "enhance," or "better manage" without a concrete object.

Ask:

- Once What is built, **what can the user do**?
- Can we give a **concrete example of success**?
- What error or edge situations directly affect this behavior?
- Does this clause still bundle multiple independent behaviors?

For example, "view registration status" requires clarifying what statuses exist, who can see which requests, and what details tell the user their next step. Those questions become refinement discussion material.

**Sign of a strong What:** users can recognize the new capability, the team can provide verification examples, and scope is clear enough to split if large.

## 5. Why: Articulating the Value of the Need

### 5.1. Why Explains Why the Story Is Worth Doing

The Why clause connects the behavior to **a problem, goal, or useful change**.

> As a learner, I want to see remaining seat counts, so that I avoid wasting time filling out forms for a session that is already full.

This benefit is clearer than "for convenience" and yields a verifiable question: do learners still try registering for full sessions?

| Why in Story | Issue | Better Phrasing |
| --- | --- | --- |
| "So that there is a registration feature" | Repeats What | "So that I can submit a request without private messaging" |
| "So that the experience is better" | Unclear which part of the experience | "So that I know my request was received and what happens next" |
| "So that revenue grows 200%" | Unsubstantiated quantitative claim | "So that fewer learners abandon registration due to unclear seat availability" |
| "So that the system uses modern tech" | Confuses technical choice with value | "So that users do not wait long when opening large lists," if backed by evidence |
| "So that coordinators do not re-enter data" | Specific operational benefit | Keep if that is genuinely an observed problem |

Why does not require a number, yet it should be specific enough for the team to know **what should improve** and ask for evidence. If unverified, call it a **value hypothesis** rather than presenting it as a measured fact.

### 5.2. The User and the Beneficiary May Differ

Example:

> As a coordinator, I want to see duplicate registration requests, so that I avoid overbooking seats and causing learners to lose their spots.

The operator is the coordinator; both the coordinator and learners are protected. The story still makes sense if the team can explain the causal link and confirm the workflow. However, if What belongs to accounting permissions while Who is a learner, that signals the wrong role was chosen.

Benefits can exist at multiple levels:

- **User:** proactively choose sessions and understand their status.
- **Operations:** coordinators reduce manual entry and double-booking errors.
- **Business:** organizers serve attendees more effectively or lower support overhead.

These three levels may relate, yet do not automatically follow one another. For instance, a feature might speed up form submission while support inquiries stay flat because status messages remain confusing.

### 5.3. Why Helps the Team Negotiate the Solution

Suppose a requester says, "We need a dedicated mobile app so learners know if a workshop room changes." Asking "why?" reveals the real goal is **ensuring attendees see updates before class starts**. An agreed notification channel combined with an updated info page may deliver the same value at far lower cost. The team has the right to compare solutions based on effectiveness, safety, and usage evidence.

**Sign of a strong Why:** it aligns with Who and What, addresses a worthwhile problem, and identifies a signal to check whether the benefit actually materialized.

## 6. Checking Consistency Across the Three Elements

### 6.1. Typical Mistakes

**Role mismatch:**

> As a learner, I want to view revenue reports for all classes, so that I can close the monthly books.

Shift the perspective to the **reconciliation/finance staff** and define proper data permissions.

**Need–benefit mismatch:**

> As a learner, I want to change my profile avatar, so that I do not forget my workshop schedule.

Changing an avatar does not directly solve scheduling. The team should ask why learners forget schedules and whether reminders are actually needed.

**Empty benefit:**

> As a user, I want to register, so that I can register.

Why should clarify self-selecting seats, avoiding manual messages, or receiving clear confirmation.

**Premature design lock-in:**

> As a learner, I want a big green button, so that it is easy to register.

Investigate whether users actually fail to notice the registration action, then describe the need to recognize the primary action and test UI options.

### 6.2. Quick Three-Question Check

1. **Who:** Does that user genuinely face this problem in the stated situation?
2. **What:** Once completed, what behavior can they perform that they could not before?
3. **Why:** What benefit can that behavior produce, and what evidence checks it?

If any answer is vague, ask users or domain experts before estimating work. If all three are clear but scope is large, split the story; if all three are clear and small, proceed to acceptance criteria and quality conditions.

### 6.3. Before-and-After Story Examples

| Before | Issue | After |
| --- | --- | --- |
| "As a user, I want search, so that it's convenient." | Role and benefit are too generic | "As a learner with a busy schedule, I want to filter sessions by date, so that I find a workshop that fits." |
| "As an admin, I want workshop CRUD, so that I can manage them." | Technical jargon replaces behavior | "As a coordinator, I want to close registration on full sessions, so that we stop receiving unfulfillable requests." |
| "As a learner, I want to log in, so that I am logged in." | Why repeats What | "As a registered learner, I want to securely access my requests, so that I can check status without exposing other people's data." |
| "As staff, I want SQL optimization, so that the page is fast." | Locks in solution | "As a coordinator, I want the registration list to load reliably when volume spikes, so that confirming seats is not disrupted." |
| "As a learner, I want constant reminders." | Missing benefit and risks spamming | "As a confirmed learner, I want to receive a reminder via my chosen channel before class, so that I prepare and arrive on time." |

The "After" statements remain hypotheses to discuss, not proof that users always have that exact need.

## 7. Building a Story from a Real Problem

### Step 1 — Find the Problem and Evidence

Illustrative scenario: learners currently register for workshops via chat messages. They frequently ask "are seats still left?" and "am I confirmed yet?" Coordinators enter data manually, risking double-booking.

The team should investigate:

- How did the most recent learner registrations unfold?
- At which step did they have to ask questions, and what information was missing?
- How do coordinators verify capacity?
- Does "registration successful" mean **request submitted** or **seat confirmed**?
- Are there mandatory rules regarding payment, access permissions, or cancellation deadlines?

Record initial findings clearly as **observations** or **assumptions** to avoid picking solutions based on isolated anecdotes.

### Step 2 — Choose the User

If the aim is reducing learner follow-up questions, choose Who as **a learner preparing to register for a workshop**. If the aim is reducing manual data entry, choose Who as **a coordinator** and describe their work. Both perspectives connect, yet may produce different stories.

### Step 3 — State the Behavior

Example What: **view sessions with open seats, submit a request, and receive a clear outcome**. If the initial version includes manual approval, What must not promise an instant reserved seat upon submission.

### Step 4 — State the Benefit

Example Why: **proactively pick a time and know the request was recorded without messaging again**. The team can track submission completion rates and how often learners contact organizers to check status.

### Step 5 — Write the Story

> As a learner wanting to join a workshop, I want to view sessions with open seats, submit a registration request, and see my current status, so that I can pick a suitable session and avoid asking organizers whether my request was received.

If the sentence grows long because it bundles too many actions, the team can split into **view sessions**, **submit request and see result**, and **look up submitted request**, while keeping the first flow meaningful to use.

### Step 6 — Walk the Story Through a Concrete Scenario

Mai selects a workshop with one seat left, provides a valid email, and submits a request. The system records the request and returns a reference code with status **pending confirmation** if organizers still approve manually. If seats are full, the system does not promise a spot. From this example, the team can ask further questions about duplicate submissions, concurrent requests for the last seat, data privacy, and confirmation workflows.

## 8. 3C: Card, Conversation, Confirmation

A common way to understand user stories is **3C**:

- **Card:** concisely captures the need so the team remembers and tracks it.
- **Conversation:** developers, domain experts, and users discuss goals, conditions, exceptions, and solutions.
- **Confirmation:** agrees on examples and criteria to verify behavior.

The Card is only **an invitation to converse**. Passing a pre-written sentence between departments without discussing its meaning leads teams to follow the letter while missing expectations. Confirmation ensures everyone understands the same thing, though it must still be backed by testing, quality standards, and post-delivery feedback.

### 8.1. Sample Acceptance Criteria for a Story

For submitting a registration request, the team might agree on scenarios like:

~~~gherkin
Feature: Submit workshop registration request

  Scenario: Session has open seats and input is valid
    Given a workshop is open for registration and has seats available
    When a learner submits a request with valid details
    Then the system records exactly one registration request
    And displays a request ID along with the current status

  Scenario: Session is full
    Given the workshop has reached capacity according to business rules
    When a learner attempts to register
    Then the system does not confirm seats beyond capacity
    And clearly explains that the session is full

  Scenario: System fails to persist the request
    Given saving the request encounters an error
    When the learner submits registration details
    Then the system does not falsely report registration succeeded
    And provides an appropriate next action
~~~

These are illustrative examples; real implementation requires clarifying duplicate rules, required fields, concurrency handling, and pending-approval states. Those details cannot be deduced from a single Who–What–Why line.

### 8.2. Acceptance Criteria vs. Definition of Done

| Concept | Purpose | Example |
| --- | --- | --- |
| **Acceptance criteria** | Describe right behavior for a specific story | Full sessions must not confirm additional seats |
| **Definition of Done (DoD)** | Shared quality standard for an Increment to be considered complete | Code integrated, required tests pass, reviewed per team convention, usable |

A story running on a developer's laptop may satisfy several functional criteria yet **not meet DoD**. Software must reach the agreed quality bar for its intended scope before the team considers it a completed Increment.

## 9. Reviewing Stories with INVEST

**INVEST** is a set of quality guidelines commonly used when preparing stories:

| Letter | Meaning | Question |
| --- | --- | --- |
| **I – Independent** | Relatively independent | Can we deliver a slice of value without being blocked by too many other stories? |
| **N – Negotiable** | Open to negotiation | Can we discuss and adjust how we solve this to reach the goal? |
| **V – Valuable** | Valuable | Who benefits and what is the value? |
| **E – Estimable** | Roughly estimable | Does the team understand the need, scope, and risks well enough to plan? |
| **S – Small** | Small enough | Can it be completed and feedback gathered within an appropriate work cadence? |
| **T – Testable** | Verifiable | Are there examples or criteria to determine correct behavior? |

**Valuable** ties directly to **Why**. **Testable** relies on **What** in the context of **Who**. **Negotiable** reminds us not to lock down design choices too early. The remaining letters help spot stories that are too big, under-understood, or overly coupled.

INVEST is not a rigid pass/fail grading system. Stories can have valid business dependencies; trying to force "complete independence" sometimes destroys useful behavior. If an item cannot be estimated because rules are unclear, converse or run a small experiment before estimating, rather than guessing numbers.

## 10. Splitting Large Stories into Valuable Slices

A weak split is **database → API → UI → testing**, because users can only try the whole thing at the very end. Technical layers still need to be built, but they should be organized into **vertical slices** spanning the parts needed to create one complete, usable behavior.

Example workshop registration backlog:

| Small Story | Who | What | Why |
| --- | --- | --- | --- |
| Browse sessions | Learner picking a date | View sessions with open seats by date | Find a fitting session before filling out details |
| Submit request | Learner who picked a session | Submit request and see clear status | Avoid private messages asking if it was received |
| Check status | Learner who submitted | View status of their own registration | Know whether confirmed or pending |
| Confirm seats | Coordinator | Review and process requests within capacity | Avoid missing applicants or overbooking |
| Cancel | Learner unable to attend | Cancel per policy | Free up seats and reduce manual coordination |

This is a **reference sequence**, not a default plan. If coordinators must approve requests to control capacity, receiving requests and basic coordinator handling may both need to appear in the first trial. Splitting small never means shipping unsafe software or a half-baked misleading experience.

### 10.1. How to Choose the First Slice

Ask:

1. What can a user actually **accomplish** after this slice?
2. Who can try it in an appropriate environment?
3. Which safety and quality conditions are mandatory?
4. What result will confirm or refute Why?
5. How will new evidence affect backlog ordering?

A small slice keeps enough UI, business rules, persistence, and testing for that behavior. Other parts move into subsequent rounds based on value and risk, instead of waiting until the entire "workshop management system" is built before testing for the first time.

## 11. Using Story Structure in Scrum, Kanban, and XP

### 11.1. Product Backlog and Refinement

Whoever manages backlog priority needs to understand **Who** and **Why** to weigh value; Developers need to clarify **What**, scope, and risks to plan implementation. Refinement is an opportunity for domain experts and builders to clarify criteria, split stories, spot dependencies, and reorder as new information emerges.

Far-future items do not need the same depth of analysis right away. Upcoming stories need more clarity; uncertain items can remain as hypotheses and be adjusted once feedback arrives.

### 11.2. Scrum

Scrum **does not mandate** writing Product Backlog items as user stories. When a team uses stories, the three elements help select items serving a shared **Sprint Goal**.

Example Sprint Goal: **"Learners can submit a registration for an available session and understand the outcome in the test environment."** Stories contributing to this goal must reach an **Increment meeting DoD**. In Sprint Review, the team can invite stakeholders to try the real flow and discuss feedback to adapt the backlog, rather than presenting a list of finished tasks.

### 11.3. Kanban

In Kanban, a story is a work item flowing through stages under team policies. Oversized or underspecified stories often create high WIP, long waits, extended cycle time, and poor predictability. Watching **work item age**, **cycle time**, **throughput**, and blocker reasons helps teams decide when to clarify or split.

Flow metrics tell you how work moves; they **do not by themselves prove** the benefit in Why. Finishing many stories means little if learners still have to message organizers because they cannot understand their registration status.

### 11.4. XP and Technical Feedback

XP practices such as **pair programming**, **test-driven development**, **continuous integration**, and **refactoring** turn agreed scenarios into working, safely changeable behavior.

For example, while building registration submission, two people analyze what happens if a user clicks submit twice on a slow network, write tests ensuring duplicate requests are not created under agreed rules, implement the code, integrate, and review. **Functional tests** verify behavior; **user feedback** evaluates the value in Why.

## 12. Measuring Whether the Benefit in Why Actually Appears

A user story usually embeds a **value hypothesis**: if users can perform What, they will achieve Why. After delivery, the team should verify rather than assume the hypothesis holds.

| Level | Example | What Is Actually Proven |
| --- | --- | --- |
| **Activity** | Writing code, reviewing, running tests | The team did work |
| **Output** | A working registration submission flow exists | The product gained a capability |
| **Outcome** | Users finish registering and ask fewer follow-up questions | Behavior or benefit shows signs of change |
| **Impact** | Organizers spend less time coordinating and serve better | Broader value, requiring longer observation |

For the Why "without asking organizers whether the request was received," the team can observe completion rates, status inquiry counts, duplicate errors, and how learners interpret notifications.

**Illustrative data:** out of 20 trial users, 17 successfully submitted a request, yet 8 still asked organizers whether they had a seat. The team observes **17/20 = 85%** submission completion and **8/20 = 40%** follow-up inquiries in this sample. You cannot conclude from this small sample that all future users share the exact same rates or that button design is the sole cause. The team should interview users to understand confusion between "request received" and "seat confirmed," and may prioritize improving messaging before adding more features.

That is how **Why drives improvement**: if software works properly yet users do not receive the benefit, the team has reason to revise the story, acceptance criteria, or backlog order.

## 13. When Not to Force Work into the User Story Template

A backlog may hold items such as patching vulnerabilities, upgrading library dependencies, researching architecture, improving CI, or running recovery drills. These items can be vital for quality and delivery speed, yet **have no direct end-user behavior**.

Do not write a fake sentence like "As a learner, I want to upgrade the framework version" when learners have no such need. Use a technical item instead:

> **Goal:** eliminate duplicate registrations when two requests arrive close together. **Value/Risk:** prevent overbooking capacity or corrupting data. **Completion Check:** concurrency tests pass and data invariants hold under agreed rules.

You still must explain **why** the work matters, its scope, and how to verify it; you just do not need to force the Who–What–Why template mechanically.

## 14. Practice Exercise: Analyzing, Writing, and Verifying Stories

### 14.1. Context

A workshop organizer accepts registrations via chat messages and tracks them in a spreadsheet. Learners sometimes do not know if seats remain or if they are confirmed; coordinators sometimes enter duplicates; instructors need a reliable attendee list to prepare. This is a **hypothetical context** for practice.

### 14.2. Task A – Analyze Four Statements (15 minutes)

Given the statements:

1. "As a user, I want a register button, so that the app has full features."
2. "As an admin, I want a new database, so that data is managed."
3. "As a learner, I want to view revenue of all workshops, so that accounting can close the books."
4. "As a learner who submitted a request, I want to know whether it is pending or confirmed, so that I can plan my schedule."

Identify Who, What, and Why in each statement. For 1–3, point out the mismatch and rewrite them. For 4, list at least **two clarifying questions**, such as how the viewer is authenticated and what each status means. Even a relatively good story still needs Conversation and Confirmation.

### 14.3. Task B – Write Stories for Different Roles (20 minutes)

Write at least **three stories** for different roles or situations. Each story must include:

- A specific Who representing the true beneficiary or direct actor.
- An observable behavior for What.
- A reasoned benefit for Why.
- Two business-clarification questions.
- One behavioral test scenario.

Example:

> As a workshop coordinator, I want to view pending registration requests per session, so that I confirm seats accurately without overlooking applicants.

Two questions: **What counts as pending status?** **Who is authorized to confirm?** Test scenario: an authorized coordinator sees only the pending list within their scope and cannot access data outside their responsibility.

### 14.4. Task C – Choose a Slice (20 minutes)

Pick one story from Task B:

1. Split it if it contains multiple independent behaviors.
2. Write one passing acceptance criterion and one boundary case.
3. State the minimum quality standards needed before trial use.
4. Pick feedback or a metric directly tied to Why.
5. Explain why the chosen slice enables early feedback.

For the view-status story, an important boundary case is a user attempting to view someone else's registration. **Knowing a request ID** must not automatically grant permission to read private info; define proper access-control rules.

### 14.5. Task D – Adapt from Data (15 minutes)

In a hypothetical trial with ten learners:

| Observation | Result |
| --- | ---: |
| Completed request submission | 8/10 |
| Correctly understood "received" is not yet "seat confirmed" | 4/10 |
| Still contacted organizers after submitting | 6/10 |

Answer: Does **What** show signs of working? Has **Why** been confirmed? What other causes might exist? What should the team ask users, and how should backlog priority change?

**Hint:** in this sample, 80% completed submission, yet only 40% understood the message and 60% still asked organizers. That signals the status communication needs review; there is not yet enough evidence to blame a button's color or placement alone.

## 15. Self-Assessment Rubric

| Criterion | Unclear | Satisfactory | Strong |
| --- | --- | --- | --- |
| **Who** | Generic role, no context | Knows who needs it and when | Distinguishes roles, permissions, and impact |
| **What** | Technical task only or mixed goals | Contains a testable behavior | Selects small slices, handles dependencies and exceptions |
| **Why** | Repeats What or uses slogans | Explains desired value | States a hypothesis and signals to verify value |
| **Consistency** | Three parts feel disconnected | Who–What–Why support each other | Explains trade-offs when context or solution changes |
| **Conversation** | One-line request only | Includes questions, examples, acceptance criteria | Verifiable with users and boundary cases |
| **Incremental Delivery** | Can only test after building whole system | Slice is small enough and meets quality | Delivers early, learns from feedback, updates backlog with evidence |

If Who, What, or Why falls short, clarify the problem before estimating. If all three are sound but too large, split into slices. If the right functionality shipped yet users still see no benefit, re-examine the Why hypothesis.

## 16. Pre-Work Checklist for a Story

- [ ] User or role is specified concretely in the right context.
- [ ] The team knows whom to ask to verify the need.
- [ ] What describes an observable behavior or outcome.
- [ ] What does not impose an unverified technical solution.
- [ ] Why is a real benefit, not a repetition of What.
- [ ] The three parts connect logically and do not conflict with permissions or business rules.
- [ ] Success examples and exception cases can be stated.
- [ ] Stakeholders have been consulted and acceptance criteria recorded.
- [ ] Story scope is right-sized or has a plan to split into valuable slices.
- [ ] Safety, quality requirements, and Definition of Done are clearly understood.
- [ ] Suitable signals exist to evaluate the benefit in Why after delivery.
- [ ] The Product Backlog can be adjusted when new feedback arrives.

**A useful user story connects three questions:** **Who needs this?** – **What do they want to do?** – **What benefit does it bring them?** When the team shares an understanding of all three answers, they have a foundation to build working software, test behavior with the right users, and adapt based on evidence. The story sentence is only the beginning of the dialogue; Agile capability shows in **turning expectations into testable outcomes, delivering early, and learning continuously**.
