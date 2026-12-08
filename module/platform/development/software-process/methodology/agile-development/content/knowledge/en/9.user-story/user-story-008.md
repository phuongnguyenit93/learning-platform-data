# Crafting Acceptance Criteria with Concrete Examples

## Learning Objectives

After this lesson, you will be able to:

1. Explain the role of **acceptance criteria** for a **user story**, distinguishing them from the Definition of Done and technical test steps.
2. Collaborate with product leads, developers, testers, and users to clarify business rules using **concrete examples** before and during development.
3. Write clear, observable, verifiable acceptance criteria covering main flows, boundary cases, critical failures, and safety constraints.
4. Apply example tables, **Given–When–Then (Gherkin)**, and **Example Mapping** appropriately to turn shared understanding into tests.
5. Spot criteria that are vague, overly tied to implementation, or too broad; adapt stories and the backlog for incremental delivery and early feedback.

## 1. Why Is a User Story Sentence Not Enough?

In Agile, a **user story** expresses a useful need or outcome from the user's viewpoint. A familiar phrasing is:

> **As a** learner, **I want to** resume my paused lesson **so that** I do not have to hunt for my progress after logging in on another device.

This story states **who**, **what they want**, and **why**. Yet team members can still interpret it differently:

- Does "resume" open the **course**, the **lesson**, or the **exact second watched**?
- What happens if the learner has not started any lesson yet?
- If two devices update progress simultaneously, which progress wins?
- If the user's access expires, can they still open old content?
- How do we know the system satisfies the requirement?

If a team starts coding before answering questions that directly shape outcomes, software may work exactly as a developer imagined while missing what the Product Owner or users expected.

**Acceptance criteria** state conditions that must hold for an item to satisfy the agreed need. **Concrete examples** illustrate how those conditions play out in specific scenarios. Together they align everyone on what right behavior looks like.

### The 3C Model of a User Story

A helpful framing is **Card – Conversation – Confirmation**:

- **Card:** short title or description of the need, reminding the team what to discuss.
- **Conversation:** stakeholders align on intent, rules, exceptions, risks, and scope.
- **Confirmation:** testable criteria and examples confirming whether the story satisfies what was agreed.

A user story is not a "one-sentence contract." Its value lies in **sparking and sustaining dialogue**, then establishing a shared way to confirm results.

## 2. What Acceptance Criteria Are—and Are Not

Acceptance criteria describe **observable behavior or outcomes** a story must meet. They are scoped to a specific item, defining pass/fail from a user or business viewpoint while guiding implementation and testing.

Example for "Resume paused lesson":

1. When a learner has valid progress, the homepage displays their most recently saved lesson.
2. Selecting "Resume learning" opens that matching lesson.
3. When no progress exists, the system never shows a placeholder lesson or link to nonexistent content.
4. One account cannot view or open another account's private progress.
5. When saving progress fails, the UI never displays "Saved" as if it succeeded.

These criteria are clear enough to discuss, yet still benefit from **examples** and a few business decisions before testing complex cases.

### Distinguishing Three Layers of Requirements

| Element | Question Answered | Scope | Example |
| --- | --- | --- | --- |
| **User story** | Who needs what, and why? | One slice of value | "As a learner, I want to resume my paused lesson for seamless study." |
| **Acceptance criteria** | Which story-specific conditions must hold? | Behavior and exceptions of that story | "Never show another account's progress." |
| **Definition of Done (DoD)** | What shared quality standard makes an increment complete? | Items/increments per Scrum Team, product, or org agreement | "Changes reviewed, required tests pass, integrated, meets applicable security standards." |

In **Scrum**, Definition of Done is a commitment of the Increment artifact. A Product Backlog Item that fails DoD does not count as part of a completed Increment. Acceptance criteria verify story-specific behavior, yet **never replace DoD**.

Additionally, a **test case** is one way to verify one or more criteria. Test cases may detail test data, execution steps, and expected results; acceptance criteria do not need to spell out every click or technical command.

### Traits of Strong Criteria

| Trait | Self-Check Question |
| --- | --- |
| **Unambiguous** | Do product, dev, and test understand it identically? Which terms need defining? |
| **Observable / verifiable** | Are there inputs, events, and outcomes clearly proving pass or fail? |
| **Tied to value and scope** | Do criteria reflect what the story promises users? |
| **Covers significant risks** | Did we miss permissions, bad data, network errors, or edge cases affecting core outcomes? |
| **Implementation-agnostic unless required** | Do criteria describe behavior rather than dictating a specific class, framework, or DB table? |
| **Adaptable when learning** | If an assumption fails, can the team revisit scope and update criteria transparently? |

There is no rule saying "three criteria per story" or "more is always better." Right count depends on **story complexity, risk, and scope**.

## 3. Writing Acceptance Criteria from a Shared Conversation

An effective refinement discussion usually blends at least three perspectives:

- **Product / business:** What outcome do users need, and which rules are valuable or mandatory?
- **Development:** What is feasible, and what limits do current data and systems impose?
- **Testing / quality:** How do we prove behavior works, and what edge cases are easily missed?

The **Three Amigos** format gathers these three perspectives in a focused chat. It is a **collaborative practice**, not a mandatory Scrum event; actual attendees may include UX, ops, security, or customer representatives when helpful.

### Suggested Workflow

1. **State user goal:** "Learners switch devices without hunting for their lesson."
2. **Bound the slice:** This version only opens the **latest lesson**, without promising second-by-second video sync yet.
3. **Identify core rules:** Which account owns the progress? What defines "latest lesson"?
4. **Provide examples:** One typical case, one empty-data case, one critical exception.
5. **Surface open questions:** If two devices update together, which wins?
6. **Write observable criteria:** Tie each criterion to concrete verification or evidence.
7. **Record decisions and open questions:** Who confirms, by when, and what is blocked?

Do not force consensus on every distant future scenario. Questions **blocking correctness or safety of the active slice** must be resolved; out-of-scope ideas go into the Product Backlog for later.

### Sample Dialogue

> **Product Owner:** "Learners need to see the lesson they studied most recently."
>
> **Developer:** "What if their course access was revoked?"
>
> **Tester:** "Suppose Account A studied Course X, then lost access. Does the new version still show a button leading to X?"
>
> **Product Owner:** "No. Only show lessons they still have access to; if none qualify, prompt picking a course."
>
> **Whole team:** Records the rule, example, and access-control acceptance criterion.

Within a few questions, the team uncovered a major risk invisible in the original one-line user story.

## 4. Using Concrete Examples to Uncover Hidden Rules

Words like "latest," "valid," "fast," "successful," "eligible," or "duplicate order" hide complex business rules. Replace vague phrasing with **concrete data and expected outcomes**.

### From General Statement to Examples

Suppose the requirement reads:

> "The system selects the learner's most recently updated lesson."

Example 1:

| Learner | Lesson | Server Confirmation Time | Current Access | Expected Outcome |
| --- | --- | --- | --- | --- |
| A | Lesson 2, Course X | 09:15 | Yes | Show unless a newer valid record exists |
| A | Lesson 4, Course Y | 10:30 | Yes | **Show Lesson 4, Course Y** |

Example 2:

| Learner | Lesson | Server Confirmation Time | Current Access | Expected Outcome |
| --- | --- | --- | --- | --- |
| A | Lesson 2, Course X | 09:15 | Yes | **Show Lesson 2, Course X** |
| A | Lesson 4, Course Y | 10:30 | No | Must not direct learner to restricted Course Y |

Example 3 surfaces an unresolved question:

| Data | Question to Decide |
| --- | --- |
| Desktop and phone both send progress updates; desktop request arrives second | Does "most recent" mean server arrival time, sequence version, or client action time? |

The first two examples confirm the rule **filter by active access before picking**, while the third reveals a concurrency question. Using server time here is an **illustrative assumption**, not a universal rule for every system.

### Three Benefits of Concrete Examples

- **Expose vague language:** "Most recent" needs a defined timestamp and condition.
- **Anchor discussion:** Everyone can talk about "when A has two records..." instead of arguing abstractions.
- **Feed testing directly:** Once rules are agreed, the same examples inform tests at suitable levels.

Strong examples also spot oversized stories. If every example exposes an independent rule spanning different subsystems, split into smaller valuable slices.

## 5. Example Mapping: Rules – Examples – Questions

**Example Mapping** structures conversations so everyone sees what is understood versus what remains open. One common layout:

| Card Type | Content | Example |
| --- | --- | --- |
| **Story** | Target goal and value | Learner resumes latest lesson on another device |
| **Rule** | Required behavior or condition | Can only view progress of own account and accessible courses |
| **Example** | Concrete scenario proving or clarifying a rule | A has progress in X and Y; Y lost access; system picks X |
| **Question** | Ambiguity needing a decision or investigation | How are nearly simultaneous updates from two devices ordered? |

### Grouping Visual

~~~text
STORY: Learner resumes most recent lesson
|
+-- RULE: Only view progress belonging to the logged-in account
|   +-- EXAMPLE: A logs in and sees A's Lesson 4, never B's data
|   +-- EXAMPLE: B uses the same device after A logs out, sees none of A's progress
|
+-- RULE: Never open courses whose access was revoked
|   +-- EXAMPLE: Latest lesson belongs to revoked course -> pick previous valid lesson
|   +-- QUESTION: If no valid lessons remain, what should display?
|
+-- RULE: Direct learner to most recently saved lesson
    +-- EXAMPLE: Lesson X at 09:15, Lesson Y at 10:30 -> pick Y
    +-- QUESTION: Two devices update nearly at once -> which record wins?
~~~

**Running a short Example Mapping session:**

1. Pick **one story** approaching implementation.
2. Note known rules, then add examples illustrating each rule.
3. Capture open questions separately rather than silently treating guesses as settled rules.
4. If too many rules emerge, try splitting the story; if too many high-risk questions appear, consult domain decision makers or run discovery.
5. End with decisions, question owners, and when to reconvene.

Example Mapping **does not require** specific tools or colored index cards. Its purpose is building shared understanding quickly and exposing gaps inside the delivery scope.

## 6. Writing Criteria with Given–When–Then

A structured way to phrase examples is:

- **Given:** Preconditions and required state.
- **When:** Triggering action or event.
- **Then:** Observable, verifiable outcome.

This format is often written in **Gherkin** by teams practicing Behavior-Driven Development (BDD). It keeps product, dev, and test reading the same language; **not every acceptance criterion needs Gherkin**, and not every example must be automated.

### Basic Scenario Template

~~~gherkin
Feature: Resume most recent lesson

  Scenario: Learner opens saved lesson on another device
    Given learner A is logged in and has access to course X
    And A's latest valid progress is lesson 4 in course X
    When A selects "Resume learning" on the homepage
    Then the system opens lesson 4 in course X
    And displays no progress data from other users
~~~

Another scenario:

~~~gherkin
Scenario: No valid saved lesson exists
  Given learner A has no valid learning progress
  When A opens the homepage
  Then the system does not show a "Resume learning" button pointing to a nonexistent lesson
  And A can choose a course to start
~~~

An error scenario:

~~~gherkin
Scenario: Do not claim saved when writing progress fails
  Given learner A is studying lesson 3 in course X
  And the progress storage service cannot currently confirm writes
  When A triggers saving current spot
  Then the system does not display "Saved successfully"
  And informs A that progress could not be saved yet
~~~

In practice, align on whether the app **queues locally, syncs later, or prompts retry** before coding. These examples clarify expected behavior rather than specifying the full recovery design.

### Choosing the Right Level of Detail in Gherkin

**Phrase at the business level:**

~~~gherkin
Given learner A no longer has access to course X
When A selects "Resume learning" for progress in course X
Then A cannot view lesson content from course X
~~~

**Avoid hardcoding irrelevant UI internals:**

~~~text
Given the app mounted React component ProgressCard
When the user clicks CSS selector "#resume-btn"
Then fetch("/api/v3/last-progress") is called exactly once
~~~

The second snippet locks in implementation details that could change freely without altering user value. Selector names, endpoint paths, or call counts belong in technical tests, not usually in business-level acceptance criteria.

## 7. Covering Happy Path, Boundary Cases, and Failures

Writing one "happy path" is rarely enough. Search for cases likely to give users wrong outcomes or create risk.

### Question Matrix for Finding Examples

| Example Category | Question | Case for "Resume Learning" |
| --- | --- | --- |
| **Happy path** | When all conditions hold, what must happen? | Learner has one valid latest lesson → opens right lesson. |
| **Empty data** | What if data is empty or missing? | New learner → never show fake placeholder lesson. |
| **Boundary cases** | What happens at limits or ties? | Two updates share identical timestamps; progress just deleted. |
| **Errors / outages** | What if network or service cannot confirm? | Network drops during save → never show fake success. |
| **Authorization** | Can users view or alter someone else's data? | B logs in on A's old device → never sees A's progress. |
| **Stale / changed state** | What if state changed between two steps? | Access revoked after homepage already loaded. |
| **Concurrency / retries** | Do dual devices or retries corrupt state? | Simultaneous updates; retried save requests. |
| **Accessibility / devices** | Can users operate it on target devices? | Button works via keyboard navigation and assistive tools. |
| **Performance / operability** | Under real load, does it meet service levels? | Opening lesson stays within agreed quality thresholds. |

You do not need the entire matrix for every story. Select examples by **impact, risk, and scope**; cases touching money, PII, authorization, or safety deserve early checks.

### Boundary Values Need Explicit Rules

Consider the criterion: "Unlock the quiz only when the learner scores 80 or above." Examples:

| Score | Expected Outcome |
| ---: | --- |
| 79 | Do not unlock next quiz |
| 80 | Allow opening |
| 81 | Allow opening |
| No score yet | Ineligible; show fitting message |

The **79–80–81** examples nail down the exact boundary. Still ask: can scores have decimals, what is the full scale, when is a score finalized, and who can edit scores? Without clarifying input rules, even a simple-looking criterion can fail.

## 8. Separating Business Rules from Technical Details

Acceptance criteria should express **what users or business actors observe**. Engineering still makes technical designs, tests, and implementation decisions at the right level.

| Vague or Over-Prescriptive Phrasing | Issue | Better Phrasing |
| --- | --- | --- |
| "Loads fast." | Lacks action, condition, and measurable threshold. | "Under agreed test config and load conditions, lesson-page load time meets product performance targets." |
| "System must look pretty and friendly." | Impossible to verify pass/fail objectively. | "Learners locate and reopen their latest lesson following the verified flow on target devices." |
| "Use Redis to store progress." | Forces technical implementation; hides value. | "Once a save is confirmed, A's progress can be read accurately after A logs in on another device." |
| "API returns HTTP 200." | 200 can still carry corrupt data. | "When authorized, learners open the right saved lesson; when unauthorized, receive zero private content." |
| "Zero bugs." | Impossible to prove absolutely. | Specify target flows, allowed defect severity, and quality gates required before Done. |
| "As many as possible." | Unbounded, untestable. | Pick target metric, measurement, and stop/fallback conditions. |

Never invent numbers like "99.99%" or "under 100 ms" merely to sound precise. Thresholds must come from **real needs, load profiles, target devices, baseline data, and product obligations**.

### Global Rules vs. Story-Specific Criteria

For example, "every action enforces authorization" may be a **product-wide security standard**. For the view-progress story, add specific examples showing **which records A can view and B cannot**. That clarifies story behavior without copy-pasting the entire security policy into every ticket.

## 9. Complete Example Set: Free Course Enrollment

To see how stories, rules, and examples fit together, consider another user story:

> **As a** logged-in learner, **I want to** enroll in an open free course **so that** I can start studying without going through payment checkout.

### Step 1 — Agree on Rules

Suppose the team and Product Owner confirm:

1. Only logged-in users can enroll.
2. The course must be open for enrollment and confirmed at price 0.
3. Each learner holds at most **one active enrollment** per course; repeated requests must not create duplicates.
4. If enrollment is closed, new requests must be rejected with a clear message.
5. On success, the course appears in that learner's active course list.

These are **hypothetical rules for study**. Real products may also involve prerequisites, seat caps, deadlines, permissions, or other rules requiring confirmation.

### Step 2 — Build an Example Table

| Logged In? | Course Open? | Price | Already Enrolled? | Expected Result |
| --- | --- | ---: | --- | --- |
| Yes | Yes | 0 | No | Enrollment succeeds; course appears in learning list |
| No | Yes | 0 | No | Prompt login; no enrollment created |
| Yes | No | 0 | No | Do not enroll; notify course is closed |
| Yes | Yes | > 0 | No | Do not use free-enrollment flow |
| Yes | Yes | 0 | Yes | No duplicate created; show existing enrollment status |

### Step 3 — Write Gherkin Scenarios

~~~gherkin
Feature: Free course enrollment

  Scenario: Eligible learner enrolls successfully
    Given learner A is logged in
    And course X is open for enrollment and priced at 0
    And A is not enrolled in X
    When A selects "Enroll" for course X
    Then the system records exactly one active enrollment for A in X
    And course X appears in A's learning list

  Scenario: Enrollment request is sent again
    Given learner A is logged in
    And course X is open for enrollment and priced at 0
    And A already has an active enrollment in X
    When an enrollment request for X is sent again
    Then the system creates no duplicate active enrollment for A and X
    And A sees consistent enrollment status

  Scenario: Course has closed enrollment
    Given learner A is logged in
    And course X is no longer accepting new enrollments
    When A selects "Enroll" for course X
    Then the system creates no new enrollment for A in X
    And A sees a notice that enrollment is currently closed
~~~

### Step 4 — Spot Open Questions Before Coding

- Does the course have a seat cap? How are concurrent requests for the final seat handled?
- Who is authorized to change open/closed status?
- If price changes from 0 to paid mid-click, where is price re-verified?
- Does "already enrolled" count active records only, canceled ones, or past completions?
- If the database write succeeds yet the network response drops, how does retry behave?

Questions affecting correctness must be answered before delivering that slice. Out-of-scope questions (like promo codes) become future stories.

### Step 5 — Check Scope Fit

This story is small enough if login, learning lists, and enrollment models already exist. If the team must simultaneously build payments, complex permissions, and approval portals, slice smaller or examine dependencies first.

## 10. From Examples to Acceptance Testing

An **acceptance test** verifies that the system satisfies one or more acceptance criteria. Agreed examples can feed:

- **Manual testing:** Testers or product reps walk through scenarios and confirm results.
- **Automated testing at the right layer:** API, service, integration, or UI, matching risk and desired feedback speed.
- **Exploratory testing:** Probing unforeseen cases through real usage.
- **User value validation:** Checking whether the feature genuinely solves users' needs beyond merely passing rule checks.

### Choosing the Right Test Layer

For enrollment:

| What to Verify | Viable Test Approach | Why |
| --- | --- | --- |
| No duplicate records on retry | Integration/API test with retry payload | Must check business behavior and data integrity |
| Unauthenticated users cannot enroll | Auth API test paired with suitable UI check | Never rely solely on hiding a UI button |
| Course appears in learning list after enrolling | Integration or focused E2E for main flow | Confirms outcome across connected components |
| Buttons and messages are clear on mobile | Usability or accessibility check | Hard to prove through API tests alone |

Not every Gherkin scenario belongs in a one-to-one **UI E2E test**. Heavy UI test suites run slowly and break easily. Choose the test layer yielding reliable proof at sustainable cost.

### Distinguishing "Passes Tests" from "Delivers Value"

A story can pass 100% of acceptance tests yet go unused by customers. Reason: criteria verify the **chosen solution**, not necessarily the **product hypothesis**. That is why Agile still needs Sprint Reviews, user feedback, outcome tracking, and Product Backlog adaptation.

## 11. Too Many Criteria? Check Story Size

A story carrying 30–40 rules across multiple systems and weeks of work likely bundles too many separate outcomes. Never solve that by endlessly expanding docs; ask how to **slice by value**.

Broad request example:

> "Learners resume across all devices, offline too, synced every second, never losing data."

Candidate slices:

1. Display the latest saved lesson on a new device while online.
2. Open the right lesson and agreed position under stable network conditions.
3. Clearly communicate sync status when connectivity drops.
4. Resolve sync conflicts between two devices.
5. Support offline access for one authorized content type, syncing on reconnect.

Each slice gets **its own acceptance criteria**, links clearly to user value, and meets mandatory quality standards when delivered. Slicing never permits "deferring" authorization or data corruption guards on released features.

### Pre-Split Checks

- Can users receive and test one useful behavior from this slice?
- Can behavior be verified through a real integrated flow?
- Are we falling into "DB-only," "backend-only," "UI-only" slices where nothing runs?
- Do remaining open questions block **the current slice** or belong to later slices?

A **technical spike** may be needed to answer technical risks; spikes yield knowledge rather than automatically delivering a user-valuable increment.

## 12. Clarifying and Changing Criteria in Scrum, Kanban, and XP

### Scrum: Refinement and the Sprint

In Scrum, **Product Backlog refinement** is an ongoing activity to clarify and split Product Backlog Items. It is not a separate mandatory timeboxed Scrum event. The Product Owner is accountable for the Product Backlog; Developers help clarify implementation and technical considerations.

Items picked in Sprint Planning need enough clarity to craft an initial plan toward the **Sprint Goal**. Once started, Developers keep refining details and negotiating scope with the Product Owner as new information emerges, provided the Sprint Goal is never endangered. Major new requests or questions adapt the Product Backlog for upcoming Sprints.

Some teams agree on a **Definition of Ready** to identify helpful preconditions before starting; it is **not a mandatory artifact or commitment in the Scrum Guide**. Never weaponize a "readiness checklist" to demand complete upfront specs or block controlled learning.

### Kanban: Pull Policies and Flow

In Kanban, teams can set **explicit policies** for moving an item from "Ideas" to "Ready"—such as having a clear goal, impact, minimal examples, and a business contact for questions. When blocked by missing info, the board visualizes the blocker, cause, and wait time.

**WIP limits** stop teams from pulling dozens of fuzzy tickets and thrashing. For urgent production incidents, exception policies allow immediate service restoration without waiting on forms.

### XP: Early Testing and Feedback

**Extreme Programming** practices like TDD, automated testing, continuous integration, pair programming, and refactoring let teams check behavior often and change code safely. In teams using BDD or Acceptance Test-Driven Development (ATDD), agreed acceptance examples can be authored before coding and turned into automated checks.

**Note:** TDD, BDD, and ATDD are not identical terms. TDD usually drives technical test–code–refactor loops; BDD emphasizes shared behavioral examples; ATDD uses testable acceptance criteria to guide development. Every approach still needs real business feedback, not just green test suites.

## 13. Managing Criteria Changes After Starting Work

Example: While building free enrollment, the team discovers a course might close at the exact moment a learner clicks Enroll.

Instead of silently hacking the code, the team should:

1. **Surface new info:** Risk of enrolling learners after course cutoff.
2. **Assess impact:** How badly does this affect correctness, data, and UX?
3. **Talk with decision makers:** Product Owner or domain lead confirms expected behavior; engineering proposes feasible fixes.
4. **Update criteria and examples:** Add scenarios for concurrent submission or state change mid-action.
5. **Update tests and plans:** Align on Sprint impact, dependencies, and forecasts.
6. **Verify results:** Inspect increment and feedback; adjust if assumptions still miss.

If the discovery expands into a separate capability unnecessary for current value, move it to the Product Backlog for later. If it affects **correctness, security, or mandatory obligations**, never ignore it just to hit a ticket-count target.

### Short Change Record Example

~~~text
Story: Enroll in a free course
New info: Course "open" status can change while request is in flight.
Risk: Creating enrollment after course closes.
Confirmed rule: Only create enrollment if eligibility still holds at authoritative processing point.
Added example: Course switches to "closed" before commit -> reject new enrollment.
Confirmed by: Product Owner with domain lead.
Verification: Integration test simulating near-concurrent status closure.
~~~

This is an illustrative record. "Authoritative processing point" is designed concretely by engineering; acceptance criteria state the business result rather than mandating storage internals.

## 14. Common Mistakes When Writing Acceptance Criteria

| Mistake | Example | Fix |
| --- | --- | --- |
| **Vague phrasing** | "System is easy to use and loads fast." | Name the task, user, context, and fitting measurement. |
| **Happy path only** | "Clicking enroll succeeds." | Add unauthenticated, closed course, duplicate, and critical failure cases. |
| **Missing business decisions** | "Handle dual-device updates sensibly." | Show conflict examples; have authorized owner decide the rule. |
| **Describing code instead of behavior** | "Must call Redis cache and API X." | State what must be true; put API/cache design in technical docs if needed. |
| **Copy-pasting DoD into every story** | "Code reviewed, CI green, zero critical bugs..." | Keep shared standards in DoD and product constraints; reserve story AC for specific behavior. |
| **Bundling unrelated criteria** | One story spans enrollment, payments, certificates, chat | Split into fitting value slices and prioritize backlog. |
| **Not updating after discoveries** | Tester finds edge case, code fixed, examples left stale | Record new rule, update criteria and tests. |
| **Writing scripts without conversation** | Long Gherkin files never reviewed by Product Owner | Run Conversation / Three Amigos, confirm rules, store decisions. |
| **Forcing every Gherkin line into UI E2E tests** | Hundreds of brittle UI tests for simple data rules | Pick fitting test layers; keep business examples readable. |
| **Fake precision** | "Every page under 100 ms" with zero baseline data | Align on context, measurement, obligations, and risks before setting numbers. |
| **Treating green tests as proof of value** | All criteria pass yet nobody uses the feature | Collect user feedback and track post-delivery outcomes. |

## 15. Pre-Implementation Checklist for a Story

This checklist is a contextual self-review tool, not a mandatory Definition of Ready rule:

- [ ] Are the user/role, need, and desired outcome understood?
- [ ] Is the story small enough to verify one slice of value?
- [ ] Are **core business rules** documented and confirmed by someone authorized?
- [ ] Is there at least one **happy-path example** with inputs and expected results?
- [ ] Have context-relevant boundary, exception, and risk cases been considered?
- [ ] Are criteria **observable and verifiable**, free of vague buzzwords?
- [ ] Are story-specific criteria separated from **Definition of Done** and global product rules?
- [ ] Are authorization, privacy, data integrity, performance, or compliance constraints clarified where applicable?
- [ ] Are open questions logged with an owner and target resolution time?
- [ ] Does the team agree on verification methods: manual, automated, integration, usability, or user feedback?
- [ ] Do criteria describe **what to achieve** rather than locking down unnecessary implementation details?
- [ ] When new info emerges, is it clear who decides on scope and backlog updates?

Not every item needs identical detail. High-severity security flaws or financial transactions require thorough clarity before release; minor tweaks may need only brief notes.

## 16. Practice Exercises

### Exercise 1 — Spot Vague Criteria

Story: "As a learner, I want a warning before quiz time runs out so that I do not submit late."

Current criteria:

1. System notifies promptly.
2. Notification looks nice.
3. Users will not forget to submit.

**Task:** Rewrite at least three verifiable criteria. List questions to ask about timing thresholds, time zones, devices, access permissions, dropped connections, or misleading states.

**Hint:** Ask how many minutes count as "about to run out" on which clock, what happens if the browser tab is backgrounded, and whether the quiz auto-submits at zero. Never guess all the answers yourself.

### Exercise 2 — Example Mapping for Promo Codes

Story: "As a learner, I want to apply a promo code when buying a course."

**Task:** Write at least three **Rules**, two **Examples** per rule, and three open **Questions**. Focus on expiration, usage caps, eligibility, negative prices, duplicate submissions, and status changes mid-checkout.

**Hint:** A question like "What happens if the code expires the exact second the user clicks pay?" can reshape rules; never invent handling without business confirmation.

### Exercise 3 — Write Given–When–Then

Story: "Learner enrolls in an open free course."

**Task:** Write at least four scenarios: success, unauthenticated, duplicate enrollment, closed course. Express Given, When, Then at the business level, avoiding framework internals or CSS selectors.

**Hint:** Check whether your "duplicate enrollment" scenario genuinely asserts **no extra active record is created**, rather than merely checking a success message appears.

### Exercise 4 — Distinguish Acceptance Criteria and DoD

Given statements:

A. "Learner A cannot view Account B's progress."

B. "Code changes have been reviewed per team standards."

C. "When an account has no progress, the homepage shows no fake lessons."

D. "Critical regression tests for the Increment pass."

**Task:** Classify which belong to story-specific criteria versus DoD. If a statement could appear at both levels, explain why and how to avoid mechanical duplication.

**Answer hint:** A and C are story-specific behaviors; B and D are general quality standards belonging in DoD. A broad security standard can sit in DoD while A specifies the concrete access-control scenario to verify for this story.

### Exercise 5 — Pick a Small Enough Scope

Broad request: "Learners watch all videos offline, sync every second, support every device, and never lose data."

**Task:** Split into at least three valuable slices; for slice one, write one story, three criteria, and two examples. Identify quality conditions that cannot be deferred despite narrow scope.

**Hint:** You could test offline demand with one authorized content type first, or build reviewing saved lessons online first. Still protect permissions and data integrity in whatever slice ships.

### Exercise 6 — Three Amigos Roleplay

In 20 minutes, split roles:

1. **Product Owner** presents the "Resume learning" need and decides business rules.
2. **Developer** asks about data, concurrency, dependencies, and feasibility.
3. **Tester** brings counterexamples, boundary cases, and verification plans.

Afterward, deliver: one story, 3–5 rules, at least six examples, at most three open questions **with assigned owners**, and a proposed slice for the next Sprint. Evaluate whether someone absent from the chat could understand expected behavior and verification.

## 17. Key Takeaways

- **User stories start the conversation; acceptance criteria define what must hold; concrete examples build shared understanding.**
- Criteria should be **clear, observable, value-linked, and scope-aligned**—avoiding implementation lock-in or ungrounded thresholds.
- Use **Three Amigos**, **Example Mapping**, and **Given–When–Then** whenever they expose rules, exceptions, and open questions. Never turn expression techniques into empty bureaucracy.
- Distinguish **acceptance criteria**, **acceptance tests**, and **Definition of Done**. A story passing behavioral checks still must meet shared quality standards to become a completed Increment.
- Pick high-value examples: happy path, empty states, boundaries, errors, concurrency, authorization, and operations matched to risk.
- Clarify just enough before the nearest decision, slice stories into valuable Increments, deliver incrementally, get early feedback, and adapt criteria as you learn.
- Scrum supports refinement and Increment inspection; Kanban clarifies policies and flow; XP/BDD/ATDD practices deliver fast technical feedback and protect changeability.

When looking at any user story, ask: **"If two people interpret 'success' differently, which concrete example would expose that gap—and what must we agree on before shipping this software?"**
