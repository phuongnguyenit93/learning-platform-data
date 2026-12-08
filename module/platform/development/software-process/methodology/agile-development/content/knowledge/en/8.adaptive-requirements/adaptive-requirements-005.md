# Using Concrete Examples to Uncover Different Interpretations

## Learning Objectives

After this lesson, you will be able to:

- Explain why a seemingly clear requirement statement can still be interpreted differently by customers, developers, and testers.
- Turn vague words like **“eligible,” “available,” “immediately,” and “completed”** into concrete examples with inputs, context, and expected outcomes.
- Organize **three-perspective discussions** (business, development, testing) to uncover unaligned assumptions before writing extensive code.
- Use **example tables, decision tables, and Given–When–Then** to describe business rules, exceptions, and boundary cases.
- Convert agreed examples into **acceptance criteria** and, where appropriate, automated tests.
- Update user stories and the product backlog when new interpretations surface, keeping feedback loops short in the spirit of Agile.

## 1. Why Concrete Examples Matter in Adaptive Requirements

In Agile software development, requirements are clarified progressively through discussion and feedback. A short **user story** usually states **who needs what and for what purpose**; it cannot replace the full conversation about business rules.

Consider a requirement on an online learning platform:

> “Learners can enroll in a course when spots are available.”

Everyone easily agrees with that sentence while picturing different behaviors:

| Participant | Possible Interpretation | Open Question |
| --- | --- | --- |
| Product owner | Only eligible learners can enroll, and capacity is never exceeded. | What counts as “eligible”? |
| Developer | Enrolled count must be less than published capacity. | Does it include pending requests or only confirmed ones? |
| Tester | Must check at exact capacity, full capacity, and simultaneous sign-ups. | If two requests arrive at once for the last spot, what happens? |
| Operations | Duplicate clicks from users must not corrupt data. | Does resubmitting create another record or take another spot? |
| Learner | Clicking “Enroll” immediately tells me whether I got in. | What message shows when enrollment fails? |

No side is lacking competence. The issue is that a phrase like **“spots are available”** hides conflicting assumptions. If each person implements their own interpretation, mismatches usually surface only during integration, testing, or post-release.

A **concrete example** is a scenario specific enough for everyone to answer the same question: *“Given this initial state, when this action happens, what observable result must follow?”*

Example:

> The course has capacity **2**. There is already **1 confirmed enrollment**. When unenrolled learner Lan submits a request during open registration, the system accepts Lan’s enrollment. Afterward the course has **2/2 confirmed spots**.

This sentence clarifies more than “when spots are available,” yet still leaves exceptions unresolved. The questions sparked by examples are precisely what help the team discover what it did not yet know.

### Examples, Rules, and Tests Are Distinct Concepts

- **Business rule:** a general statement of behavior that must hold, e.g., “never exceed course capacity.”
- **Example:** a case with specific numbers and context that illustrates or challenges a rule.
- **Acceptance criterion:** a condition for an item to be accepted by the product owner, expressible via rules and examples.
- **Test:** an activity or mechanism checking whether the system satisfies expected behavior. An example can become a manual or automated test where worthwhile.

One rule may need multiple examples; one example rarely covers every state. **Agreeing on examples creates shared understanding; automation is merely the next step if it adds value.**

## 2. From Vague Phrasing to Verifiable Scenarios

Hard-to-verify words in requirements are usually cues to ask deeper questions.

| Vague Statement | What Sides May Interpret Differently | Example or Info Needed |
| --- | --- | --- |
| “Fast enrollment” | Under 1 second, under 5 seconds, or same day? | Under what conditions and load, how fast does the learner get a result? |
| “Course has spots available” | Counted from confirmed enrollments, pending ones, or active attendees? | Course capacity 2, 1 confirmed, 1 pending: can a new user enroll? |
| “Learner passes” | Does exact threshold count? Are retakes allowed? | With threshold 80, what happens at scores 79, 80, 81? |
| “Send notification immediately” | Sent on queue start, on DB save, or delivered to recipient? | After enrollment succeeds, what notification state must exist? |
| “Only authorized users can view” | Permission by role, course, org, or record owner? | Can instructor A view learner data in instructor B’s course? |
| “Allow edits before deadline” | Allowed at the exact cutoff second? Which time zone? | Deadline 17:00 +07:00: what happens at 16:59:59 and 17:00:00? |
| “System handles heavy load” | 100, 1,000, or 10,000 concurrent users? | Under defined load and environment, what are latency/error criteria? |

**Move from adjectives to observable facts.** Never assume a threshold is “Agile standard.” Numbers and rules must be agreed upon by business owners for the real context.

A strong example usually has four parts:

1. **Context:** who is acting, what data and state already exist.
2. **Event/action:** what happens, and when.
3. **Expected outcome:** how the system changes or responds, and how it is observed.
4. **Relevant constraints:** access permissions, limits, exceptions, concurrency, timing, or sensitive data if they affect behavior.

Not every example needs to be long. Include only details that could alter the conclusion, avoiding decorative fluff that obscures the main rule.

## 3. Three Perspectives to Surface Differences Before Coding

A common practice is discussing from **three perspectives**, often called *Three Amigos*:

- **Business/product:** defines problem, value, rules, and exceptions; holds authority to make or confirm business decisions.
- **Development:** clarifies how the system can implement behavior, data/integration dependencies, and technical assumptions.
- **Testing/quality:** searches for counterexamples, boundary cases, risks, and ways to observe correct behavior.

“Three” refers to **three perspectives**, not strictly three people, three job titles, or a long meeting. In small teams, one person may represent multiple perspectives; for security or data risks, invite relevant specialists.

### Illustrative Conversation

**Topic:** “Allow enrollment only when spots are available.”

**Product owner:** “Spots means confirmed enrollments. Pending-approval requests do not hold a spot.”

**Developer:** “If a learner submits the same request twice, does it create two enrollments?”

**Product owner:** “No. If already enrolled, display the enrolled status.”

**Tester:** “What if only one spot remains and two learners submit at the exact same moment?”

**Developer:** “We must guarantee at most one gets confirmed; we cannot just check spot count in the UI.”

**Product owner:** “Right. The other person must see a course-full message, never a false enrollment success.”

**Tester:** “If registration closes at 17:00, is a request at exactly 17:00:00 accepted? And in which time zone?”

**Product owner:** “Closes starting at 17:00:00 Vietnam time. Let’s write that explicitly into the rule.”

Before the talk, participants might have assumed they already agreed. Afterward, they have **concrete decisions** and know what to test.

### Running an Effective Discussion

1. Start with **one specific user story or feature slice**, rather than expanding into the entire product.
2. Invite enough perspectives to decide; stay focused on behavior and outcomes.
3. Give a normal example first, then ask “when does this example stop holding true?”
4. Record **agreed rules, illustrative examples, and unanswered questions**.
5. Convert into acceptance criteria only after authorized business confirmation.
6. If a broader issue surfaces beyond the story scope, move it to the backlog or schedule follow-up rather than forcing under-informed decisions.

## 4. Example Mapping: Rules, Examples, and Questions

*Example Mapping* is a lightweight workshop technique splitting information into three main types: **rules**, **examples**, and **questions** (typically starting from a user story). These can be laid out on cards or a shared board.

| Info Type | Purpose | Enrollment Domain Example |
| --- | --- | --- |
| **User story** | States value to create. | “As a learner, I want to enroll in an open course so I can start learning.” |
| **Rules** | Express general behavior. | “Confirmed enrollments never exceed capacity.” |
| **Examples** | Illustrate or challenge rules with concrete data. | “Capacity 2, 1 confirmed; Lan enrolls, total becomes 2.” |
| **Questions** | Expose unknowns needing a decision. | “If two compete for the last spot, what are the result and message?” |

Illustrative initial map:

```text
USER STORY: Learner enrolls in an open course

RULE R1: Enroll only when spots are available
  - Example E1: capacity 2, 1 confirmed → accept new learner
  - Example E2: capacity 2, 2 confirmed → reject new learner
  - Question Q1: do pending requests reserve a spot?

RULE R2: No duplicate enrollments
  - Example E3: Lan already enrolled, resubmits → do not create another record
  - Question Q2: return existing record or show an error?

RULE R3: Enroll only within the allowed window
  - Example E4: 1 second before close → accepted
  - Question Q3: at exact closing second and in which time zone?
```

This map is **not yet a finished specification**. Questions Q1–Q3 need answers before everyone shares the same understanding and builds consistently. Answers may spawn new rules or revise existing examples.

### When the Map Grows Too Large

If one user story requires too many rules, examples, and questions for clear discussion, that usually signals **scope needs splitting or too much remains unknown**.

For instance, “enroll in any course” can be split into slices:

- Enroll in a **free, open course with no prerequisites**.
- Check course **prerequisites**.
- Handle **waitlists** when full.
- Enroll in **paid courses** and handle transaction states.

Each slice still needs end-to-end behavior and appropriate quality criteria. Splitting is not separating UI, API, and database into items with no independent value.

## 5. End-to-End Practice: Enrolling in a Course

This section illustrates turning discussed assumptions into a **consistent set of rules and examples**. All numbers are **hypothetical for learning**, not default policies for every platform.

### 5.1. Aligning Vocabulary

| Term | Definition Chosen for Examples |
| --- | --- |
| **Capacity** | Maximum number of **confirmed** enrollments for the course. |
| **Spots available** | Confirmed enrollment count is **less than** capacity. |
| **Duplicate enrollment** | Same learner submits another request for a course where they **already have a confirmed enrollment**. |
| **Pending approval** | Status not counted toward confirmed spots in this example. |
| **Open registration window** | From **08:00 on 01/12/2026** (inclusive) to **17:00 on 10/12/2026** (exclusive), **Asia/Ho_Chi_Minh** time zone. |
| **Accept enrollment** | Create one new confirmed record and increment confirmed count by one. |
| **Reject new enrollment** | Create no new confirmed record; learner sees an understandable reason. |

This specificity matters. For example, if business later decides **pending requests hold a spot**, the definition of “spots available” and several examples change accordingly. The team must update both rules and acceptance criteria rather than patching test assertions alone.

### 5.2. Agreed Rules for the Slice

**R1 — New enrollment eligibility:** an authenticated learner, when the course is open for registration, has spots available, and has no unmet prerequisites in this slice, can enroll.

**R2 — No duplicate enrollments:** if the learner already holds a confirmed enrollment for the same course, resubmitting creates no extra record or spot deduction; the system returns enrolled status.

**R3 — Never exceed capacity:** confirmed count after any request never exceeds capacity, even under concurrent requests.

**R4 — Explicit time bounds:** start boundary inclusive, end boundary exclusive; evaluated in the agreed timestamp and time zone.

**R5 — Appropriate feedback:** learners receive feedback for success, already enrolled, full, registration closed, or ineligible accordingly. Exact copy and UI are refined in UX criteria during implementation.

**Notable business precedence:** checking whether the learner already holds a confirmed enrollment happens before evaluating a *new enrollment*. Thus an already-enrolled learner clicking again after close still sees “already enrolled” rather than being rejected as seeking a new spot. This is an **illustrative agreed business choice**, not a universal rule across all systems.

### 5.3. Example Table Exposing Edge Cases

Assume course capacity is **2**. “Confirmed” is the count *before the action*. Each row evaluates an independent state.

| ID | State Before Action | Action | Expected Outcome |
| --- | --- | --- | --- |
| E1 | Within open window; 0/2 confirmed; Lan unenrolled. | Lan submits request. | Accepted; now 1/2. |
| E2 | Within open window; 1/2; Lan unenrolled. | Lan submits request. | Accepted; now 2/2. |
| E3 | Within open window; 2/2; Nam unenrolled. | Nam submits request. | Rejected as full; stays 2/2. |
| E4 | Within open window; 2/2; Lan already confirmed. | Lan resubmits request. | Returns already-enrolled status; no new record; stays 2/2. |
| E5 | 08:00:00 on 01/12/2026, Vietnam time; 1/2. | New learner enrolls. | Accepted because start boundary is inclusive. |
| E6 | 16:59:59 on 10/12/2026, Vietnam time; 1/2. | New learner enrolls. | Accepted if other conditions hold. |
| E7 | 17:00:00 on 10/12/2026, Vietnam time; 1/2. | New learner enrolls. | Rejected because window has closed. |
| E8 | Open window; 1/2; Lan and Nam both unenrolled. | Both submit near-simultaneously. | Only one confirmed; max 2/2 total; other receives course-full reason. |
| E9 | Open window; 1/2; requester not logged in. | Submits new enrollment request. | Request must be properly authenticated; no confirmed record created. |

E8 is especially illuminating: checking “spots available” per request without coordinating writes against shared data lets **both requests see one remaining spot**. The example catches a **concurrency** risk before release.

Technically, engineering may consider database constraints, transactions, appropriate locking, or atomic updates to enforce the rule. **Business examples define mandatory outcomes; technical mechanisms must be verified separately by the development team.**

### 5.4. Decision Table for Enrollment Rules

A *decision table* prevents missing combinations of conditions. Below is a compact table assuming authentication unless noted in the last row.

| Already Confirmed? | Within Window? | Spots Available? | Authenticated? | Outcome |
| --- | --- | --- | --- | --- |
| Yes | Any | Any | Yes | Return already-enrolled status; create no new record. |
| No | Yes | Yes | Yes | Accept new enrollment. |
| No | Yes | No | Yes | Reject: course full. |
| No | No | Any | Yes | Reject: outside registration window. |
| Any | Any | Any | No | Require login/authentication; create no record. |

“Any” means the condition does not affect the outcome on that row. In a real product, if **both expired and full**, the team must still decide message priority and avoid leaking unneeded information; the table above covers primary outcomes. Authentication checks typically run first to protect account data.

### 5.5. Expressing Examples in Given–When–Then

**Given–When–Then** separates context, action, and outcome cleanly. The scenarios below use Gherkin keywords and serve as **behavioral specifications for discussion**; running them automatically with a tool like Cucumber requires *step definitions*, test data, and an appropriate test environment.

```gherkin
Feature: Enroll in open free course

  Scenario: Successful enrollment when one spot remains
    Given course "Java Basics" has capacity 2
    And 1 enrollment is already confirmed
    And Lan is logged in and not enrolled in that course
    And current time is within the open registration window
    When Lan submits an enrollment request
    Then the system creates 1 confirmed enrollment for Lan
    And total confirmed enrollments for the course is 2
    And Lan sees an enrollment success message

  Scenario: Learner clicks enroll again
    Given course "Java Basics" has capacity 2 and 2 confirmed enrollments
    And Lan already holds a confirmed enrollment
    And Lan is logged in
    When Lan resubmits an enrollment request for that course
    Then the system creates no new enrollment
    And total confirmed enrollments remains 2
    And Lan sees the already-enrolled status

  Scenario: Reject new enrollment at exact closing time
    Given course "Java Basics" has capacity 2
    And 1 enrollment is confirmed
    And Nam is logged in and not enrolled in that course
    And current time is 17:00:00 on 10/12/2026 Vietnam time
    When Nam submits an enrollment request
    Then the system creates no new enrollment
    And Nam sees a message that registration has closed
```

Avoid phrasing steps like “click the green button in the top-right corner,” unless color/placement is essential to the behavior being verified. Business scenarios should survive UI tweaks that do not alter rules.

## 6. Testing Boundary Cases, Counterexamples, and Conflicts

One “happy path” example is rarely enough. To uncover differing interpretations, actively look for **counterexamples**: cases showing the current rule lacks detail, yields unexpected outcomes, or contradicts itself.

### 6.1. Categories of Gap-Finding Questions

| Category | Gap-Finding Questions |
| --- | --- |
| **Numeric boundaries** | If passing score is 80, how are **79, 80, 81** treated? Are decimals rounded? |
| **Time boundaries** | Before, exact, and after cutoff? Any time zones, daylight saving, or cross-system clock skew? |
| **States** | How do not-started, pending, succeeded, failed, and canceled behave differently? |
| **Duplicates / retries** | What if the user double-clicks, network retries, or events replay? |
| **Concurrency** | When two users compete for a finite resource, how is consistency preserved? |
| **Access permissions** | What if the user is logged out or lacks rights on this record? |
| **Invalid inputs** | Missing fields, bad format, overly long strings, or out-of-range values? |
| **Unavailable integrations** | External service errors or delays—what status does the user see? Risk of duplicate execution? |
| **State transitions** | On cancel, is the spot freed immediately or after confirmation? Do waitlisted users get it? |
| **Security & data** | Do error messages leak other accounts, private statuses, or sensitive details? |

Do not stuff **every combination** into one user story. Pick cases that could change decisions, carry high risk, or risk misinterpretation; split the rest into the backlog as appropriate.

### 6.2. Example: Exposing Misunderstanding with a Score Threshold

Requirement: “Learners earn a certificate upon scoring 80 or above.”

Two interpretations:

- **Option A:** unrounded score must be **greater than or equal to 80.0**.
- **Option B:** round score first, then compare to 80.

At **79.6**, A rejects while B may accept. A single example exposes a decision needing clarification. The team asks the business owner about **rounding rules, grading scale, data source, and calculation timing** before writing acceptance criteria.

This tiny example works far better than pages of generic text like “the system checks grades and issues certificates accurately.”

## 7. From Agreed Examples to Acceptance Criteria and Tests

Workshop examples have value only when they produce **shared understanding and next actions**.

### 7.1. Conversion Flow

```mermaid
flowchart TD
    A[User story / need] --> B[Provide normal examples]
    B --> C[Explore boundary cases and counterexamples]
    C --> D{Do all perspectives agree?}
    D -->|No| E[Log questions, verify, and decide]
    E --> C
    D -->|Yes| F[Record rules and acceptance criteria]
    F --> G[Implement small slice and test]
    G --> H[Demo / gather feedback]
    H --> I{New insights?}
    I -->|Yes| A
    I -->|No| J[Complete per quality criteria]
```

A practical workflow:

1. Write the user story with the desired value.
2. Bring needed perspectives together to create a few concrete-data examples.
3. Ask inverse, boundary, and exception cases to uncover assumptions.
4. Mark items **decided** vs. **needs clarification**; never turn unanswered questions into default behavior.
5. Write rules and acceptance criteria clearly enough for shared implementation.
6. Turn critical examples into manual or automated tests at the right level.
7. Once working software runs, verify with stakeholders; if feedback shifts understanding, update the backlog and examples.

### 7.2. Acceptance Criteria and Definition of Done

**Acceptance criteria** answer: *“How must this specific item behave?”* Example: “When a course has 2/2 confirmed spots, new enrollment requests create no record and show course full.”

**Definition of Done (DoD)** answers: *“What shared quality standards must be met for work to count as complete?”* Example: code integrated, appropriate tests passing, security and data rules met, needed documentation updated.

The two complement each other. A feature may pass business examples yet still fail DoD if critical integration tests or data safety checks are missing.

### 7.3. When to Automate Examples?

Consider automating examples that:

- Represent **critical business rules**, especially rules prone to breaking during code changes.
- Have **stable, deterministic outcomes**, minimally dependent on hard-to-control external data.
- Run frequently and provide reliable regression signals.
- Can be verified at the **lowest appropriate level** (unit, integration, API, contract, or end-to-end), avoiding slow, flaky UI-only checks.

Not every example card needs a long UI test. Some examples serve **discovery** or guide discussions and yield little value if automated. Count of Gherkin scenarios is also no measure of requirement quality.

If using Cucumber or similar tools, steps must bind to test code (*step definitions*), prepare data, and control environments. **A Given–When–Then document is just prose until backed by executable checks.**

## 8. How Examples Help Agile Stay Adaptive

Agile principles encourage **customer collaboration, early delivery, and welcoming change**, even late in development. Concrete examples enable all three at lower cost:

- **Before implementation:** surface differing interpretations, cutting rework from false assumptions.
- **During implementation:** provide shared criteria across design, engineering, and testing instead of multi-step handoff explanations.
- **During demos:** compare actual software behavior against agreed examples and invite users to spot uncovered scenarios.
- **After feedback:** convert new discoveries into rules or examples, reassess priority, and adapt the backlog.

### Where Do Scrum, Kanban, and XP Fit?

| Approach | Where Concrete Examples Apply | Key Reminder |
| --- | --- | --- |
| **Scrum** | Refining Product Backlog Items, Sprint Planning, collaborating mid-Sprint, and inspecting the Increment. | Scrum does not mandate Gherkin or Example Mapping. Examples support transparency and shared goals. |
| **Kanban** | Selecting ready items for pull, clarifying transition policies, and resolving blocked work. | Examples reduce bounce-backs for questions, while teams still track WIP, wait times, and flow outcomes. |
| **XP** | Writing tests, applying TDD, continuous integration, and refactoring. | Business examples clarify **what right means**; engineering practices keep it right as software changes. |

You can start with **one vague question and three clear examples**, without immediately adopting a multi-step process or buying tools.

## 9. Common Mistakes When Writing Examples

### Mistake 1: Writing Examples Only to Validate an Already-Chosen Solution

**Symptom:** developers finish coding, then pick cases already known to pass and call them specifications.

**Fix:** bring examples into discussion **before** locking design, actively hunting counterexamples. Post-release, use real user feedback to test hypotheses.

### Mistake 2: Using Abstract Wording Inside Examples

**Symptom:** “Given valid course, When eligible learner, Then enrolls properly.”

This leaves undefined what valid, eligible, or properly mean.

**Fix:** supply concrete data: capacity **2**, confirmed **1**, unenrolled user, time **before cutoff**, resulting count **2**. Where a term already has a shared definition, reference it rather than repeating every detail.

### Mistake 3: Mixing Business Rules with Technical Structure

**Symptom:** the user only wants “successful enrollment,” yet scenarios mandate calling a specific service class, querying a fixed table layout, or clicking a CSS selector.

**Fix:** phrase outcomes from a business perspective so engineering picks the right implementation and test layer. Put technical details into requirements only when they are genuine external constraints.

### Mistake 4: Leaving Unanswered Questions Unmarked

**Symptom:** team guesses cutoff rules, rounding, or duplicate handling, leading to arguments during testing.

**Fix:** track open questions, answer owners, and locked decisions. Never treat a coder’s guess as a business agreement.

### Mistake 5: Seeking Every Combination Before Having a Useful Slice

**Symptom:** a user story swells with dozens of speculative cases, leaving nothing demoable.

**Fix:** protect mandatory correctness, safety, and data rules; split remaining variations into value- and risk-ordered slices. Even a small slice must meet necessary quality standards.

### Mistake 6: Thinking Gherkin Guarantees Shared Understanding

**Symptom:** the team has many `Given–When–Then` scenarios, yet nobody talked together and expected outcomes were written by one person alone.

**Fix:** focus on **the conversation and jointly confirmed examples**. Gherkin is merely one way to record agreement.

## 10. Practice Exercises

### Exercise A: Uncovering Multiple Interpretations

User story:

> “As a learner, I want to receive a certificate after completing the course to prove my learning achievement.”

Initial requirement: **“Certificates are issued when the learner completes all lessons and passes required quizzes.”**

Write at least **three distinct interpretations** of “completes all lessons” and “passes quizzes,” then create **five concrete examples**: one success, one failure, one threshold boundary, one retake/restudy case, and one out-of-sync progress state.

Hint: if passing score is 80, test **79, 80, and 81**; if videos require 100% viewing, clarify rewatching, scrubbing to the end, and progress save timing. Do not invent rules not given in the prompt.

### Exercise B: Creating an Example Map

For the requirement “only enrolled learners can view private course materials,” create a table with:

- **Rules:** which conditions determine viewing access?
- **Examples:** enrolled learner, unenrolled learner, revoked learner, course instructor.
- **Questions:** how long does access last after course ends, can materials be shared externally?

Pick one open question, describe **two different business decisions**, and show at least one software outcome that differs under each decision.

### Exercise C: Writing a Verifiable Scenario

Pick one example from Exercise B and express it in **Given–When–Then**. Include context, action, and observable outcome. Note which checks fit API/integration level and which require user-facing inspection.

### Self-Evaluation Guide

A strong example lets an independent reader answer:

1. What is the state before the action?
2. What action is taken, and by whom?
3. What is the exact expected outcome?
4. What similar case would yield a different outcome?
5. Who confirmed the rule, and what questions stay open?

If two people can still give **two different answers both considered valid**, the example lacks clarity or the rule is not yet agreed.

## 11. Core Takeaways

- **Shared words do not guarantee shared understanding.** Terms like “eligible,” “available,” and “completed” need clarification through real scenarios.
- **Concrete examples** link user needs to observable behavior: context, action, outcome, and relevant constraints.
- **Three perspectives**—business, development, and testing—surface missing or conflicting assumptions while the cost of change is still low.
- **Example Mapping** separates rules, examples, and questions; **decision tables** and **Given–When–Then** express rules clearly enough to verify.
- **Acceptance criteria** specify item behavior; **Definition of Done** sets overall quality standards. Do not conflate them.
- Examples can become automated tests, yet **the primary goal is shared understanding and readiness to adapt to new information**.

Whenever a requirement seems obvious, ask: **“Give me a case with real or realistic data; what happens, and what case differing by just one detail must produce a different outcome?”** That single question often saves teams major rework before code is ever changed.

## References

- [Manifesto for Agile Software Development](https://agilemanifesto.org/) — values of individuals and interactions, collaboration, working software, and responding to change.
- [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — frequent delivery, daily collaboration, and welcoming change.
- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — Product Backlog, Increment, and Definition of Done in Scrum.
- [Cucumber: Behaviour-Driven Development](https://cucumber.io/docs/bdd/) — behavior collaboration through examples and behavior-driven development.
- [Cucumber: Gherkin Reference](https://cucumber.io/docs/gherkin/reference/) — Feature, Scenario, and Given, When, Then structure.
