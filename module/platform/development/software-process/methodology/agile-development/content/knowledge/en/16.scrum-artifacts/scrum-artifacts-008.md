# Distinguishing Definition of Done From Item-Level Acceptance Criteria

## Learning Objectives

After this lesson, you can:

- Explain accurately that **Definition of Done (DoD)** is the commitment attached to the **Increment** in Scrum, whereas **acceptance criteria** typically describe required behavior for a **single Product Backlog Item (PBI)**.
- Distinguish **"Does this item do the right thing users need?"** from **"Does this product piece meet quality standards to be considered complete?"**.
- Read a user story example, write acceptance criteria covering normal, exception, and boundary cases, and identify suitable shared checks to place in the DoD.
- Handle cases where acceptance criteria pass while the DoD fails, or a DoD checklist appears satisfied while actual behavior remains wrong.
- Describe the roles of the **Product Owner, Developers, and Scrum Team** in clarifying requirements, establishing quality, inspecting Increments, and discussing outcomes.
- Identify differences among **DoD, acceptance criteria, Definition of Ready, acceptance testing, and release decisions**.
- Apply these concepts to an online learning platform and Agile collaboration via early feedback, incremental delivery, and continuous improvement.

## 1. Both Concepts Talk About "Finished," Yet Answer Two Different Questions

Suppose a team is building **free course enrollment** for an online learning platform.

The Product Owner states the need:

> "As a logged-in learner, I want to enroll in an open free course so that I can start learning immediately."

The team agrees on expected behavior:

- Unenrolled learner, course open with seats remaining → enrollment succeeds.
- Already-enrolled learner submits again → no duplicate enrollment record created.
- Unenrolled learner when course is full → no new enrollment created and reason displayed.

These items are examples of **acceptance criteria**: they specify **concrete behavior that must hold for the "Enroll" item**.

Yet the team also has to address:

- Is the code integrated into the shared product version?
- Did appropriate tests pass?
- Are access permissions and personal data protected as required?
- Did changes affect legacy enrollment or active courses?
- Is the software genuinely usable and verifiable?

Those questions belong to **shared quality standards and completion readiness**; such a set of standards is described in the **Definition of Done**.

| Perspective | Item-Level Acceptance Criteria | Definition of Done |
| --- | --- | --- |
| **Core question** | What behavior, rules, and outcomes must this item demonstrate? | What quality state must the product piece reach to be considered complete? |
| **Typical scope** | One specific PBI, user story, bug, or product capability. | Shared standard applied to the Increment and contributing work per established policy. |
| **Specificity** | Very concrete to the domain rule or scenario. | Shared across items, clear enough for everyone to apply one standard. |
| **Example** | "Duplicate enrollment creates no new record." | "Code integrated; required tests pass; appropriate access controls verified." |
| **Place in Scrum Guide** | Not mandated as an artifact, commitment, or required template. | Formal **commitment attached to the Increment** in the 2020 Scrum Guide. |
| **Who clarifies together?** | People who understand value, behavior, and verification; Product Owner and Developers usually collaborate. | Scrum Team establishes/complies per Scrum Guide rules, within organizational standards if present. |
| **Failure signal** | Item behavior fails agreed expectations. | Product piece fails quality standards to be considered a completed Increment. |

**Key point:** acceptance criteria clarify **what is right** for a specific item; the DoD clarifies **what level of completion quality** applies to the product built.

The two sets of conditions **can overlap**. For example, an authorization item has acceptance criteria about invalid access, while the shared DoD requires security verification for relevant changes. There is no need to force them into mutually exclusive boxes.

## 2. How Does the DoD Belong to Scrum?

According to the **2020 Scrum Guide**, Scrum has three artifacts and three corresponding commitments:

| Scrum Artifact | Commitment Attached to Artifact | Focus |
| --- | --- | --- |
| **Product Backlog** | **Product Goal** | Long-term objective guiding product improvement. |
| **Sprint Backlog** | **Sprint Goal** | Single objective the Scrum Team pursues together in the Sprint. |
| **Increment** | **Definition of Done** | Transparent quality bar for a product piece to be considered complete. |

In the Scrum Guide, the **Definition of Done** is a formal description of the state of the Increment when it meets the quality measures required for the product. The moment a Product Backlog Item meets the DoD, an Increment is born. Every Increment must satisfy the DoD and be verified to ensure all Increments work together.

This carries important consequences:

1. **The DoD is not a "nice-to-have" suggestion.** It is a structural Scrum commitment, distinct from optional checklists or tools a team adopts.
2. **The DoD does not merely check whether individuals finished their parts.** It protects creating an **integrated, usable product**.
3. **Work failing to meet the DoD cannot count as part of a completed Increment.** Per the Scrum Guide, it cannot be released or even presented at the Sprint Review as Done; it returns to the Product Backlog for future consideration.
4. **Quality does not decrease during the Sprint** to chase deadlines or polish progress charts.
5. **The DoD creates transparency:** when the team says "Done," stakeholders understand the exact same quality bar.

### 2.1. Who Defines and Complies With the DoD?

The Scrum Guide defines these cases:

- If the organization already has a **minimum DoD** for the product, **all Scrum Teams must follow it as a minimum**.
- If no organizational standard exists, the **Scrum Team must create a DoD appropriate for the product**.
- When **multiple Scrum Teams work together on a product**, they must **mutually define and comply with the same DoD**.

The Scrum Guide does not dictate a universal list for every product—such as "80% code coverage" or "every change signed by three people." Specific numbers and procedures, if needed, come from **product context and organizational policy**, not universal Scrum quotas.

**Developers** are accountable for instilling quality by adhering to the DoD. The **Product Owner** cannot simply say "I accept it" to turn non-DoD work into a completed Increment. The **Scrum Master** helps the team understand and apply Scrum effectively, including protecting quality transparency.

### 2.2. Where Does the DoD Apply in the Scrum Cycle?

```mermaid
flowchart TD
    A[Selected Product Backlog Item] --> B[Clarify behavior and acceptance criteria]
    B --> C[Developers design, implement, integrate, and verify]
    C --> D{Expected behavior right?}
    D -->|No| E[Continue clarifying and fixing gaps]
    E --> C
    D -->|Yes| F{Meets Definition of Done?}
    F -->|No| G[Finish missing quality requirements]
    G --> C
    F -->|Yes| H[Usable Increment]
    H --> I[Inspect, gather feedback, consider release]
```

This diagram is **a teaching model for checking both dimensions**, not a mandatory sequence requiring acceptance criteria checks before DoD checks. In practice, domain behavior and quality should be designed and verified **throughout implementation**.

## 3. What Are Item-Level Acceptance Criteria?

**Acceptance criteria** are concrete, observable or testable conditions agreed upon to define the **required behavior** when implementing a Product Backlog Item.

Consider a vague request:

> "Let learners resume an unfinished lesson."

Reading only that sentence, people can picture different behaviors:

- Is "unfinished lesson" the most recently opened lesson or the first incomplete lesson?
- If the learner has started no lesson yet, what shows up?
- If the learner loses access to the course, can they still open the unfinished lesson?
- If the learner uses two devices, which progress source wins?
- When progress fails to load, may the system pick an arbitrary lesson?

Acceptance criteria turn assumptions into concrete outcomes for discussion and verification.

### 3.1. Characteristics of Good Acceptance Criteria

A useful set of criteria typically:

- **Connects to item value and scope**: clarifies what users need without sneaking in unrelated features.
- **Is verifiable**: given a defined input state and action, anyone can observe the result.
- **Covers key scenarios**: normal paths, rejections, errors, edge cases, and high-impact risks.
- **Uses clear domain terms**: "enrolled," "seats open," and "lesson completed" need shared definitions.
- **Avoids locking into unneeded technical design**: "API must use class X" should become a constraint only if truly required.
- **Has business confirmation**: unclear assumptions must be discussed with the Product Owner or appropriate domain authority.

The Scrum Guide **does not prescribe a template for acceptance criteria**. Teams can use bullet lists, example tables, Given–When–Then, or other tools.

### 3.2. Relationship to the Product Backlog

The Product Backlog is an ordered list of what is needed to improve the product. Product Backlog Items are clarified during **refinement** as the Scrum Team learns more. Acceptance criteria can be part of the details refined there; they are **not a separate Scrum artifact**.

Criteria can also be updated when new knowledge emerges. Yet changing business scope must be communicated transparently; never silently drop key cases just to report an item Done.

## 4. Writing Acceptance Criteria Through Concrete Examples

Suppose the user story is:

> **As a logged-in learner, I want to enroll in an open free course so that I can start learning without support staff help.**

The team agrees on illustrative rules:

1. Accept a new enrollment only when the course is open and has seats remaining.
2. Someone with a confirmed enrollment does not create another enrollment if resubmitting.
3. Unenrolled users when the course is full receive an appropriate message without taking a seat.
4. Learner content access is granted only upon valid enrollment.
5. On failure, do not leave partial state where the learner counts as enrolled without needed access.

These are **rules chosen for a learning example**, not a default policy for every platform.

### 4.1. Expressing With Given–When–Then

```gherkin
Feature: Free course enrollment

  Scenario: Successful enrollment when seats remain
    Given Lan is logged in and not enrolled in "Intro to Java"
    And "Intro to Java" is open for enrollment and has seats remaining
    When Lan confirms course enrollment
    Then the system records exactly one valid enrollment
    And Lan sees an enrollment success message
    And Lan can open the first lesson

  Scenario: Resubmitting enrollment request
    Given Lan is logged in and already enrolled in "Intro to Java"
    When Lan resubmits an enrollment request for the course
    Then the system does not create an extra enrollment
    And Lan sees her already-enrolled status

  Scenario: Course is full
    Given Nam is logged in and not enrolled in "Intro to Java"
    And "Intro to Java" is full per business rules
    When Nam confirms enrollment
    Then the system does not create an enrollment for Nam
    And Nam sees a course-full notification

  Scenario: Unenrolled user cannot view private lessons
    Given Nam is logged in but not enrolled in "Intro to Java"
    When Nam requests to open a lesson restricted to enrolled learners
    Then the system denies access to the private lesson content
```

These scenarios can guide discussion and test design. **Gherkin text does not execute automatically**: it requires step definitions, test data, and environments if automated with tools like Cucumber.

### 4.2. Finding Edge Cases Before Locking Scope

An example table surfaces hidden assumptions:

| ID | Situation | Question to Align On | Illustrative Result |
| --- | --- | --- | --- |
| A1 | Course capacity 2, 1 confirmed. | How is "seats open" counted? | One new learner can enroll; confirmed total becomes 2. |
| A2 | Course capacity 2, 2 confirmed. | Waitlist or reject? | In this slice, reject and create no new enrollment. |
| A3 | Enrolled learner clicks again. | What status returns; write new data? | Create no new record; display "already enrolled." |
| A4 | Two learners request the last seat together. | Can both confirm? | Must not exceed capacity; only one request gets the last seat. |
| A5 | Learner is not logged in. | Anonymous enrollment allowed? | Require proper authentication; create no confirmed record. |
| A6 | Enrollment saves yet lesson access grant fails. | Is inconsistent state acceptable? | Consistency/recovery rule must be defined first; item cannot close yet. |

A6 highlights a critical point: **you cannot simply show success in the UI** and consider the requirement satisfied. If the user cannot perform the promised action and system data is wrong, acceptance behavior is still missing.

## 5. Building a Shared Definition of Done for the Product

A Scrum Team building an online learning platform needs a DoD applicable across **product Increments**, not just the enrollment item.

### 5.1. Illustrative DoD Example

A fitting DoD could be described as:

| Shared Standard Area | Illustrative Condition for Increment Completion | Why Is It Important? |
| --- | --- | --- |
| **Behavior and integration** | New part works with related product parts; agreed behaviors are verified. | Avoids "each module done yet users cannot use it." |
| **Code and design** | Code integrated, reviewed per team policy; no known severe defects block the goal. | Reduces bug risk and maintainability burden. |
| **Testing** | Required automated/manual tests proportional to risk pass; unresolved impactful defects assessed transparently. | Protects correctness and ability to change. |
| **Security / access control** | Changes verified against security, personal data, and applicable authorization standards. | Prevents broken features with data leaks. |
| **Usability** | Key behavior works end-to-end; relevant UX/accessibility standards are satisfied. | Increment must be usable, not just technically running. |
| **Deployment and ops** | Configs, data, logs/metrics, and risk-appropriate recovery are ready per policy. | Lowers risk when shipping changes to users. |
| **Required documentation** | Operational guides, API specs, or business policies updated if impacted. | Prevents knowledge from staying trapped in one author's head. |

**Note:** this is a **teaching standard for a team to consider**, not a mandatory Scrum Guide checklist. Abstract phrases like "adequate testing" must become **concrete policy in real context**; avoid long checklists where no one knows what passing means.

For example, a payment service may need stricter transaction, audit-log, and security policies, whereas a pure copy change may skip certain inapplicable checks. The DoD should make **conditions and valid exceptions explicit**, rather than letting individuals decide at will when quality is "good enough."

### 5.2. "Shared DoD" Does Not Mean Every PBI Has Identical Test Cases

The team agrees on **shared standards and controls**. Concrete verification checks still depend on the change.

For example:

- "Update course title" checks UI, content, and accessibility within scope.
- "Paid enrollment" checks transaction consistency, refunds/no double charges as required, access rights, and payment integration.
- "Save progress" checks data integrity and concurrent update behavior where risks apply.

The DoD may require "security verification proportional to risk"; acceptance criteria of **a specific authorization item** state precisely who can or cannot view content.

### 5.3. Why Is DoD Not Simply "QA Passed"?

If a tester is the last person inspecting insufficiently integrated software, stamping "QA passed" can create a false sense of Done. Quality in Scrum is the **collective accountability of Developers**, not a handover gate offloading responsibility onto one job title.

The DoD should help the team build quality early: jointly clarifying behavior, integrating frequently, testing at right layers, handling constraints, and observing results.

## 6. Two Layers of Conditions in One Concrete Item

Take the PBI **"Resume most recent unfinished lesson"**:

**Item-specific acceptance criteria:**

- If the learner has an unfinished lesson, the course page displays "Resume learning" leading to the exact lesson per agreed rules.
- If no lesson has started, the course page displays "Start learning."
- If the learner loses course access, private content will not open even via an old URL.
- If progress fails to load, the UI never pretends to open a lesson or overwrites data incorrectly.

**Shared DoD might require:**

- New capability is integrated with the existing product.
- Risk-based tests, including authorization and related regressions, pass.
- No known severe bugs block the selected user flow.
- Config/data changes, observability, and needed docs are ready per policy.
- Increment is usable and verified in an appropriate environment without leaving essential deployment steps pending.

These two layers fit in a decision matrix:

| PBI Criteria Met? | DoD Met? | Interpretation and Decision |
| --- | --- | --- |
| **Yes** | **Yes** | Item meets expected behavior and quality standards; can contribute to a usable Increment. |
| **Yes** | **No** | Not Done: behavior might run on a dev machine yet lack needed integration/tests. |
| **No** | **Yes on checklist** | **Cannot conclude Done.** Wrong behavior shows DoD application or content is flawed; fix software and review verification standards. |
| **No** | **No** | Not Done: continue clarifying, building, and ensuring quality. |

The third row is vital. Never declare "DoD met because all checkboxes are ticked" when the core behavior promised by the item **is wrong**. A definition of done that fails to reflect product correctness and usability **misses the purpose of the DoD**.

### 6.1. When Both Criteria Overlap

Suppose acceptance criteria state: "Other accounts cannot view Lan's private lessons." The shared DoD states: "Access-control constraints affected by the change must be verified."

This is **not wasteful duplication**:

- Acceptance criteria specify the **permission rule of that specific item**.
- The DoD states the **principle ensuring authorization is verified for every relevant Increment**.

The team can use one shared test or evidence set to satisfy both, provided the outcome stays clear. Do not double-run identical work just to check two boxes.

## 7. How Do DoD, Acceptance Criteria, Acceptance Testing, and DoR Differ?

These four terms frequently appear on Agile boards, yet serve distinct questions.

| Term | Question | Nature in Scrum | Example |
| --- | --- | --- | --- |
| **Acceptance criteria** | What outcome must a specific item exhibit? | PBI clarification practice; not a Scrum Guide commitment. | Duplicate enrollment creates no extra entry. |
| **Acceptance test** | How do we verify expected behavior? | Verification technique chosen by team. | Run API/UI scenario with enrolled learner. |
| **Definition of Done** | What shared quality bar must an Increment meet to be Done? | **Mandatory Scrum commitment**, tied to Increment. | Code integrated, relevant tests pass, data controls sound. |
| **Definition of Ready (DoR)** | Is an item clear enough to consider starting? | Optional convention, not a mandatory commitment/event. | Goal clear, main assumptions identified, initial examples ready. |

### 7.1. DoR Does Not Guarantee Done

A clearly written PBI selected into a Sprint can still finish incomplete due to integration or testing failures. DoR, if used, helps **reduce uncertainty before starting**. DoD verifies the **state of the product created**.

Never use DoR as a rigid gate blocking teams from learning inside a Sprint; nor use it to relax DoD requirements.

### 7.2. Acceptance Testing Differs From "Product Owner Sign-Off"

An acceptance test proves specific business scenarios behave properly. The Product Owner reviews behavior, gives feedback, and adapts the Product Backlog, yet the Scrum Guide **does not prescribe a separate story-by-story sign-off event**.

The Product Owner liking a demo screen **does not erase integration bugs, security flaws, or missing DoD items**. Conversely, an engineer saying "all tests are green" is insufficient if the product problem itself was misunderstood.

### 7.3. Done Differs From Released

- **Done:** product part meets the DoD and contributes to a usable Increment.
- **Released:** software is provided to users per appropriate release decisions and processes.

Scrum allows **multiple Increments in a Sprint**, and an Increment can reach stakeholders prior to Sprint end. **Sprint Review is not a mandatory release gate.**

An Increment meeting the DoD might not yet open to all users due to product strategy, comms timing, or rollout policy; that **does not mean the Increment is undone**. Conversely, shipping work lacking mandatory controls cannot be excused by "we are Agile."

## 8. When Must You Say "Not Done"?

A Scrum Team must avoid relabeling statuses to match a plan while misrepresenting product truth.

### Scenario A — "Passed Acceptance Criteria Yet Unintegrated"

Learners can enroll on a developer's local setup and normal examples pass. However, changes are not integrated with the product's authorization service and regression tests have not run.

**Conclusion:** fails the DoD if integration and related tests are mandatory. Do not mark the Increment complete; focus on finishing missing steps.

### Scenario B — "Every QA Step Ticked Yet Full Courses Still Allow Enrollment"

The quality list shows "green build, code review done, docs updated." Yet business testing reveals learners can still enroll when a course is full.

**Conclusion:** wrong behavior cannot be called complete just because a checklist is green. Developers fix the defect and inspect why verification missed a core rule violation.

### Scenario C — "Product Owner Says Accept Temporarily for Sprint Review"

The Product Owner likes the UI and wants to report Done even though lesson authorization fails. If authorization belongs in the DoD, the Product Owner **has no authority to lower the DoD that way**.

**Conclusion:** make finished work, missing DoD items, and impact transparent. Renegotiate future scope or continue fixing; never report a non-compliant Increment as Done.

### Scenario D — "Story Too Large to Finish in the Sprint"

A PBI for "offline study on all devices" still has too many error paths, data issues, and tests. The team built part of it yet lacks a usable Increment under agreed scope and DoD.

**Conclusion:** never count "80% Done" as an Increment. Undone parts return to the Product Backlog for reconsideration; the team can discuss with the Product Owner how to split **valuable, quality vertical slices** next time. Do not quietly drop tests to validate progress.

### Scenario E — "Completed Part Is Smaller Than Planned"

The team realizes the full feature spans many edge cases. After discussing with the Product Owner and checking the Sprint Goal, they pick a smaller slice that **still delivers usable, verifiable behavior meeting the DoD**.

**Conclusion:** this can be a valid adaptation. Slice scope is decided transparently; **quality standards stay unchanged**. Never call dropping essential user behavior "slicing" if the result loses real value.

## 9. Collaborative Accountability of Product Owner and Developers

The **Product Owner** is accountable for maximizing product value and effective Product Backlog management. **Developers** are accountable for creating any aspect of a usable Increment each Sprint and upholding quality by adhering to the DoD. The **Scrum Master** is accountable for establishing Scrum as defined and supporting Scrum Team effectiveness.

In practice, the three accountabilities reinforce one another:

| Activity | Healthy Collaboration Pattern |
| --- | --- |
| Defining PBI value | Product Owner discusses needs, goals, and priority order with Developers and stakeholders. |
| Clarifying acceptance criteria | Business, dev, and test views propose examples and counterexamples; Product Owner confirms product value/rule decisions. |
| Planning PBI work | Developers decide how to implement and verify, collaborating to reach the Sprint Goal. |
| Building and inspecting | Developers own Increment quality and DoD adherence; never dump "ensuring Done" onto one QA person. |
| Gathering feedback | Scrum Team and stakeholders inspect results, behavior, and changed context; Product Backlog adjusts when needed. |
| Handling unmet DoD | Developers surface gaps and collaborate to fix; Product Owner reassesses order and scope if needed. |
| Improving DoD / ways of working | Scrum Team examines escaped defects, quality-policy limits, and picks suitable improvements. |

**The DoD is not an exclusive "technical approval right" of the Scrum Master**, and acceptance criteria are not units for the Product Owner to assign micro-tasks to Developers. The aim is **shared understanding of required results and shared protection of quality**.

### 9.1. Three Perspectives Collaborating to Uncover Gaps

A brief conversation might include:

- **Business view:** "When an enrolled learner's account gets suspended, can they still open lessons?"
- **Development view:** "Is access rechecked on every request? What happens if status changes between two API calls?"
- **Testing view:** "I'll build a scenario where an account gets suspended after enrolling and verify content stays blocked."

The output may be a **new acceptance criterion** for access control. Meanwhile, the team checks whether the **DoD requires authorization tests on related changes**. Both condition types improve from two angles without competing.

## 10. Reading Sprint Status Through Acceptance Criteria and DoD

Suppose the Sprint Goal is:

> "Learners enrolled in a free course can open the first lesson with accurate access permissions."

Near Sprint end:

| PBI | Acceptance Criteria | Shared DoD | Actual Status |
| --- | --- | --- | --- |
| **P1 — Valid enrollment** | Passes all critical cases in agreed scope. | Integration, tests, and data standards pass. | **Done** — contributes to Increment. |
| **P2 — Open first lesson** | UI displays properly yet unenrolled learners occasionally slip past access checks. | Access control unmet. | **Not Done**. |
| **P3 — View my courses** | Behavior matches examples. | Mandatory regression tests not run and integration incomplete. | **Not Done**. |
| **P4 — Copy improvements** | Agreed behavior/display passes. | Integration, relevant tests, and DoD pass. | **Done** — contributes to Increment. |

At Sprint Review, the Scrum Team presents **what is genuinely completed**, inspects the product with stakeholders, and discusses next steps. P2/P3 can be discussed as **unfinished work, impediments, or risks**, yet **must not be presented as Done Increments**.

If the Sprint Goal is not achieved, the team must not rewrite the goal or fake Done labels. They clarify real status, gather feedback, and learn from root causes in the Sprint Retrospective.

### 10.1. "Delivering Many Stories" Does Not Mean "Good Increment"

You can have ten cards labeled "code finished" while zero cards meet the DoD. The result is **heavy unfinished work**, not ten pieces of usable value.

A better lens asks:

- Can users complete the target journey?
- Do Done parts work smoothly alongside the existing product?
- Which bugs remain, and what are their risks?
- Can quality standards be proven via tests and observability?
- What must the team change in collaboration to finish earlier and more steadily?

Teams may use Kanban, WIP limits, or XP practices like TDD, CI, and pairing to curb unfinished queues. These are **complementary practices**, not replacements for the DoD or Scrum artifacts.

## 11. Criteria Quality: Concrete Enough Without "Rewriting the Whole System"

Too few acceptance criteria leave people assuming different things; too many unnecessary details make items rigid.

### 11.1. Spotting Vague Criteria

| Unclear Criterion | Clarifying Question | More Concrete Version |
| --- | --- | --- |
| "Enrollment must be fast." | Fast for whom, under what load, measured from where? | "Under agreed test load, users receive responses within the team's established latency threshold." |
| "Eligible learners enter the lesson." | What grants eligibility? | "Accounts logged in with a valid enrollment may view matching course content." |
| "No bugs." | Which bug types, detected how? | "Critical authorization, duplicate-enrollment, and transaction-error cases have been verified." |
| "Progress is always right." | What when two devices update concurrently? | "Concurrency resolution rule confirmed; e.g., two devices do not lose completed status under that rule." |
| "Finish course, get certificate." | Is finishing viewing all lessons, passing the exam, or both? | "Learners meeting all agreed rules, including score threshold and rounding rules, receive a certificate." |

Even the "more concrete" entries in the table need **official thresholds or examples** when the product requires them. Never invent fake performance numbers merely to look testable.

### 11.2. When to Split a PBI

If a user story packs dozens of rules covering free courses, paid courses, refunds, waitlists, promo codes, and certificates, the team should consider **splitting into vertical value slices**.

Example:

1. Free-course enrollment with open seats.
2. Prerequisite checks.
3. Waitlist management when full.
4. Paid enrollment with proper transaction controls.

Each slice still needs **meaningful complete behavior** and **the same quality standards** within applicable scope. Splitting PBIs does not mean moving testing or security into a later "quality story" when the current part lacks mandatory protections.

## 12. Adapting DoD or Acceptance Criteria When New Knowledge Arrives

Agile encourages adapting to fresh evidence. However, **adjusting scope** and **lowering quality** are not the same thing.

### 12.1. Acceptance Criteria Can Be Refined

If the Product Owner and Developers learn from users that **duplicate enrollment should return current status instead of a generic error**, they can update the PBI's acceptance criteria and discuss impacts on plans and tests.

That is **learning more about desired behavior**.

### 12.2. DoD Can Be Improved, Never Lowered to Hide Bugs

If the team finds an authorization bug escaped after release, a sensible improvement is adding explicit authorization checks or guidance to the DoD, increasing automation, or shifting permission testing earlier.

Conversely, if time runs short at Sprint end, deleting critical test requirements from the DoD to move more stories to Done **violates transparency and the no-quality-loss rule**. Any DoD change must consider product policy, organizational standards, and Increment verifiability—never legitimizing unfinished work.

### 12.3. A Scenario Showing the Difference

- **Valid acceptance criteria change:** originally "learners see all enrolled courses"; after feedback, the team scopes the first slice to active courses only and clarifies edge cases.
- **Invalid quality cut:** "since slice one is small, skip cross-account authorization checks"; if privacy is mandatory, it cannot be cut.
- **Valid DoD improvement:** after several integration bugs, the team adds end-to-end checks for critical journeys and clearer applicability standards.

Healthy adaptation relies on **transparent agreement on value and scope**, while **preserving required quality**.

## 13. When Multiple Scrum Teams Work on One Product

A large online learning product may have one Scrum Team on enrollment and another on learning content. If each team holds a different meaning of "Done," the integrated Increment faces serious risk:

- The enrollment team calls Done when the API runs without authorization tests.
- The learning team calls Done only when full testing, observability, and operational readiness pass.
- Once integrated, learners cannot move consistently from enrolling to opening lessons.

The Scrum Guide states clearly: **multiple Scrum Teams working together on a product must mutually define and comply with one DoD**. That ensures all contributions meet one shared completion standard, preserving a unified Increment.

Acceptance criteria **still vary per PBI**:

| PBI / Feature Area | Item-Specific Acceptance Criteria | Shared DoD |
| --- | --- | --- |
| Course enrollment | No duplicates, no over-capacity, accurate access grant. | Integrated, quality-verified, secure, and operational per product standards. |
| Resume learning | Open right unfinished lesson, preserve progress data. | Same quality bar upheld by both Scrum Teams. |
| Issue certificate | Issue only when confirmed completion rules pass. | Same quality bar upheld by both Scrum Teams. |

Teams can add **risk-specific checks** as long as they do not contradict or weaken the shared DoD. What matters is **sharing one understanding of completion** and integrating into a usable product.

## 14. Practical Guide: Setting Up and Checking Both Condition Layers

A practical workflow for teams adopting Scrum:

### Step 1 — Define a Product Goal and a Small Valuable PBI

For example, Product Goal **"learners can start a course independently,"** and PBI **"Enroll in an available free course."**

### Step 2 — Clarify Acceptance Criteria With Examples

Invite product, development, and quality perspectives to discuss normal flows and counterexamples. Record agreed rules, open questions, and who holds decision authority.

### Step 3 — Check the Product's Shared DoD

Compare organizational mandates and team DoD against real risks. If a fitting DoD does not yet exist, the Scrum Team establishes one before considering work complete per Scrum.

### Step 4 — Plan Early Verification

Developers plan multi-layer tests, test data, environments, permissions, integration approaches, and coordination. Never push all verification to Sprint end.

### Step 5 — Implement Vertical Slice, Check Both Behavior and Quality

When a candidate Increment exists, check whether **PBI behavior is right**, **DoD requirements passed**, and **integration works**. Require real evidence, not empty checkboxes.

### Step 6 — Make Status Transparent

If mandatory conditions remain unmet, **do not mark the item Done**. State what is missing, impact on the Sprint Goal, and next steps. Developers adapt the plan; the Product Owner joins if scope/value needs negotiation.

### Step 7 — Learn From Feedback

Use Sprint Review and user validation to adapt the Product Backlog, acceptance examples, and priority order. Use Sprint Retrospective to improve quality, collaboration, testing approaches, and DoD contents when appropriate.

### Short Discussion Checklist

```text
PBI: [Item name and user value]

ACCEPTANCE CRITERIA
[ ] Normal behavior is concretely described.
[ ] Key exceptions and boundary cases are clarified.
[ ] Related access-control / data rules are verified.
[ ] Open questions are stated transparently.
[ ] Examples have observable outcomes confirmed by business authority.

DEFINITION OF DONE (per current product standard)
[ ] Changes are integrated with the product.
[ ] Required tests proportional to scope/risk pass.
[ ] Related security, data, and operational standards pass.
[ ] No mandatory DoD condition remains incomplete.
[ ] Increment is usable and works alongside existing parts.

DECISION
[ ] Mark Done only if the product meets full requirements.
[ ] If not Done, record gaps and handling plan.
```

This is an **illustrative template**, not a universal industry DoD or mandatory Scrum tool. Teams must apply their **product's official DoD**, rather than replacing it with this lesson's checklist.

## 15. Application Exercises

### Exercise A — Classify as DoD or Acceptance Criteria

For each statement, identify whether it fits best as **PBI acceptance criteria**, **shared DoD**, or **needs further clarification**:

| No. | Statement |
| ---: | --- |
| 1 | When an already-enrolled learner submits again, create no extra enrollment record. |
| 2 | All changes must integrate and pass mandatory checks per product standards. |
| 3 | Unauthenticated learners redirect to sign-in before enrolling. |
| 4 | Increment meets access-control and security requirements defined for the product. |
| 5 | Feature must run fast. |
| 6 | If a course has one seat left and two people enroll concurrently, never confirm past capacity. |
| 7 | Related API docs and operational guides are updated when needed per shared quality policy. |
| 8 | When a lesson is unfinished, "Resume learning" opens the exact lesson defined by business rules. |

**Guidance:** 1, 3, 6, 8 are PBI-level criteria; 2, 4, 7 illustrate shared DoD; 5 needs context and measurable thresholds. Some topics can appear at both levels if phrased appropriately without creating redundant duplicate checks.

### Exercise B — PBI Passes Acceptance Tests Yet Is Not Done

The "Enroll in Java Course" feature passes three acceptance tests in a private environment: seats available, course full, resubmission. Yet the build is not integrated into the product, lacks access-control testing, and has a confirmed data-corruption bug.

Answer:

1. Can the item be marked **Done**? Why?
2. Which parts belong to acceptance criteria, and which belong to the DoD?
3. What must Developers do before calling this a usable Increment?
4. Can the Product Owner "grant an exception" to skip security tests already in the DoD?
5. At Sprint Review, how should the team describe status without misleading stakeholders?

**Hint:** passing business tests never waives DoD conditions. The team must finish required checks and integration, or transparently report the item as not Done. No individual decision can turn substandard software into a completed Increment.

### Exercise C — Building Two Condition Layers for "Resume Learning"

User story:

> "As a learner taking the Java course, I want to return to my most recent unfinished lesson so that I can continue without searching from the start."

Write:

1. **Five acceptance criteria**: in-progress lesson, not started yet, expired access, multiple devices or progress load error, completed state.
2. **A sample shared DoD** with 5–7 standards applying to the online learning product, not written just for this user story.
3. Point out **two overlaps** between story rules and shared quality checks.
4. Describe one automatable scenario using Given–When–Then.
5. Explain **when the item counts as Done** and when unfinished parts must return to the Product Backlog.

### Exercise D — Resolving a Sprint-End Debate

Sprint Goal: "Learners enroll and open the first lesson." On the final day, the UI is complete yet unenrolled users can occasionally open private lessons. The Product Owner wants to demo it because "almost everything works"; Developers note it fails access-control criteria and the DoD.

Discuss:

- What can be presented at Sprint Review, and what **must not be called a Done Increment**?
- Who is accountable for fixing and protecting quality, and who decides product priority/scope?
- Could a smaller valuable slice meeting the DoD be selected?
- What improvements should Retrospective propose so permission bugs are not caught late?
- If two Scrum Teams build the product, how are conflicting understandings of DoD resolved?

### Knowledge Self-Check

| Question | Satisfactory Answer Covers... |
| --- | --- |
| Which artifact is DoD tied to? | **Increment** and its commitment in the Scrum Guide. |
| Are acceptance criteria mandated by the Scrum Guide? | Distinguishes PBI clarification practice from formal Scrum elements. |
| Can it be Done if behavior works yet DoD fails? | **No**, explaining the risks. |
| Can it be Done if checklist is green yet behavior is wrong? | **No**; must revisit correctness and quality. |
| Does DoD require one fixed industry technical template? | **No**; complies with org standard if any and product-appropriate DoD. |
| What when multiple Scrum Teams share a product? | They **mutually define and comply with one shared DoD**. |
| Does Done equal "released to production"? | Explains why the two concepts differ. |

## 16. Core Takeaways

- **Acceptance criteria** align stakeholders on **item-level behavior**; they typically vary per user story, bug, or specific PBI.
- **Definition of Done** is the **commitment of the Increment** in Scrum, describing the quality state required for work to count as complete. It is structural to Scrum, not an optional checklist.
- Both condition layers **complement and can overlap**: right behavior without quality is not Done; a "green" quality checklist with broken behavior also fails completion.
- **Developers hold accountability for Increment quality** and DoD adherence. The Product Owner clarifies value, scope, and Product Backlog; the Scrum Master supports understanding and effective Scrum use.
- **DoD is not DoR**, acceptance tests are not sign-off replacing quality, and **Done does not automatically mean Released**.
- When multiple Scrum Teams work on one product, they must **mutually define and comply with one shared DoD** so integrated product pieces hold real quality.
- Agile adapts by **clarifying rules, slicing value, verifying early, and continuously improving**—never by lowering quality so more cards move to Done.

When someone says "this story is finished," ask two questions: **"Does behavior match agreed needs?"** and **"Does the product genuinely meet our product's Definition of Done?"** Only with evidence-backed yeses to both is completion transparent enough to earn trust.

## References

- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — official source on Increment, Definition of Done, artifact commitments, and Developers' accountabilities.
- [Scrum Guides](https://scrumguides.org/) — official guides and translations for terminology cross-checking.
- [Manifesto for Agile Software Development](https://agilemanifesto.org/) — Agile values on working software, collaboration, and responding to change.
- [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — principles on frequent delivery, quality focus, and improvement.
- [Cucumber: Gherkin Reference](https://cucumber.io/docs/gherkin/reference/) — expressing acceptance examples in Given–When–Then format.
