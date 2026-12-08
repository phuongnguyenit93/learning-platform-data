# System Metaphor and Shared Language to Guide Design

## Learning Objectives

After this lesson, you can:

- Explain **System Metaphor** in Extreme Programming (XP): an understandable story or comparison that helps the entire team visualize how the system works and discuss design.
- Distinguish **metaphor, domain model, shared language, architecture diagrams, and business rules**; understand that metaphor supports thinking without replacing verification.
- Align product specialists, Developers, testers, and operations on terminology across a user journey, from user story to source code and tests.
- Use metaphor to suggest **responsibility boundaries, naming, where behavior lives, and how to slice changes**, without forcing every software class to mimic physical objects in the comparison.
- Practice via an **online learning platform** example: building a shared language around courses, enrollments, lessons, progress, and access control.
- Spot when a metaphor becomes misleading and know how to revise or discard it using **feedback, tests, and refactoring**.
- Connect this technique with XP practices such as **simple design, pair programming, collective ownership, TDD, and continuous integration**, while applying it in Scrum/Kanban when fitting.

## 1. A Team Can Write Clean Code Yet Misunderstand the Same Word

Suppose a team building a Java learning platform speaks in three ways:

- Product Owner: "Once a learner **completes a lesson**, unlock the next lesson."
- Developer: "Completing a lesson means they **watched the full video**."
- Tester: "I thought they had to **pass the end-of-lesson quiz**."
- UX Designer: "I only meant marking the lesson **viewed**, not completed."

Everyone uses the exact same phrase while picturing **different states**. If the team jumps straight to coding, they may build APIs, UIs, and tests around three incompatible rules.

That is one problem XP targets through **direct dialogue, fast feedback, and a shared story about the system**.

A simple metaphor for the learning experience might be:

> "Learners travel along a **learning path** made of **learning stages**. The system remembers where the learner is and what conditions let them move forward."

This story gets everyone asking the same kinds of questions:

- "Does one **stage** map to a lesson or an entire chapter?"
- "Must this path be followed strictly in order?"
- "Does **passing** a stage mean viewing content, doing exercises, or earning a score?"
- "If someone is on two paths, how is progress stored?"
- "Is enrollment like a pass granting **access**, and can that pass expire?"

**A good metaphor opens the right questions.** It does not answer them automatically. The team still must agree on **concrete business rules** and verify them with examples.

Key point: XP does not use metaphors to turn programming into poetry. The goal is **shrinking the comprehension gap between people describing needs and people building software**, creating a clear enough design direction for everyone to improve together.

## 2. What Is System Metaphor in XP?

In classic XP accounts, **System Metaphor** is a practice that creates a **simple story the whole team can tell** about how the system operates. That story guides concepts, naming, and shared intuition about where major responsibilities sit.

A metaphor can borrow familiar imagery like a **library, stream, assembly line, journey, or transit hub**. It can also be a **direct domain description**, not necessarily a literary analogy.

Examples:

- "A learning management system works like a **library lending access passes**": prompts thinking about catalogs, authorized viewers, and expiration.
- "Learners follow a **learning path**": prompts thinking about lessons, progress, and step transitions.
- "Support requests move along a **workflow stream**": prompts thinking about statuses, queues, handlers, and completion points.

Each image helps only in **certain aspects**. "Library" might falsely suggest every access expires; "path" might mislead listeners into thinking every course enforces sequential locking. Those assumptions must be **questioned, never coded blindly**.

### 2.1. What Makes a System Metaphor Useful?

1. **Short, easy to retell:** both domain experts and coders can explain it in a few sentences.
2. **Tied to key behaviors:** helps listeners connect to what the system genuinely does.
3. **Suggests responsibilities and names:** helps picture core concepts and where behavior belongs.
4. **Sufficiently consistent:** avoids using one word for two distinct rules without differentiation.
5. **Clear boundaries:** states explicitly where the comparison **breaks down**.
6. **Easy to adjust:** when users or software expose misunderstandings, the team readily renames, revises models, or drops the metaphor.
7. **Never replaces evidence:** still requires user stories, examples, tests, and feedback to confirm.

A metaphor can be memorable yet **offer zero design guidance**. In that case it carries little practical value.

### 2.2. System Metaphor Is Not a Fixed Blueprint

A metaphor **does not dictate** programming language, database, microservice count, framework, or package layout. Saying "learning journey" does not mean creating `Train`, `Station`, `Ticket`, and `Conductor` classes in a learning platform.

It guides questions and vocabulary; **concrete design** must rest on needs, data, interactions, quality, and technical feedback.

A helpful reminder:

> **A metaphor helps the team picture the same landscape; models and source code must accurately describe the real product domain.**

## 3. Distinguishing Metaphor, Shared Language, and Domain Model

These concepts relate closely yet are not identical:

| Concept | Purpose | Example in Learning Platform |
|---|---|---|
| **System Metaphor** | Story/image helping visualize the system, communicate, and suggest design direction. | "Learners travel along a path and the system remembers stages passed." |
| **Shared language** | Vocabulary with agreed meaning whenever people communicate. | "Enrollment," "access," "lesson started," "lesson completed." |
| **Domain model** | Represents real concepts, states, relationships, and business rules. | `Enrollment`, `Course`, `LessonProgress`, completion status rules. |
| **User story & acceptance criteria** | States who needs what outcome, with verifiable behaviors. | In-progress learner opens latest lesson per agreed rules. |
| **Software architecture** | Organizes technical components, data, and communication for quality needs. | Enrollment service, progress store, access guard, learning UI. |
| **Design and source code** | Implements behaviors, constraints, and interactions in software. | Code handling `EnrollmentStatus.ACTIVE`, access-control tests. |

**Shared language** aligns closely with *ubiquitous language* in Domain-Driven Design (DDD): domain terms used consistently across conversations and models. However, **DDD and XP are not the same method**; never claim all DDD concepts are mandatory in XP or vice versa.

### 3.1. When Direct Domain Terms Suffice Without a Metaphor

If a team already has clear domain mastery of **orders, invoices, payments, and refunds**, those exact terms may form the best shared language. Adding imagery of "train tracks" or "warehouses" could create confusion.

Do not hunt for a metaphor merely to "follow the rulebook." In modern XP practice, teams achieve System Metaphor's communication goal through a **clear system story and shared domain model**, even without colorful analogies.

### 3.2. Same Words Do Not Guarantee Same Meaning

Both sides may say "progress," yet:

- Product Owner means **percentage of chapters completed**.
- Developer means **latest video playback timestamp**.
- Instructor means **quiz pass rate**.

Picking one shared word is not enough. Clarify:

1. Concrete definition.
2. Associated entities.
3. Calculation or state-transition rules.
4. Non-applicable cases.
5. Examples exposing differing interpretations.

Shared language must be **verified in dialogue and software behavior**, not sit passively in a glossary.

## 4. Why Does XP Value a Shared Story?

XP focuses on changing software at **low feedback cost**. When everyone shares a mental picture of the system, they coordinate more smoothly across XP practices.

### 4.1. Whole Team and Direct Dialogue

Product specialists, Developers, and testers can jointly ask: "What happens when a learner loses access mid-course?" Instead of translating through layers of docs and departments, they use **shared terms** to settle the rule.

Metaphor aids communication yet **never replaces domain experts**. Important rules must be confirmed by authorized stakeholders.

### 4.2. Simple Design

A shared language keeps teams from inventing unneeded classes or abstractions. If the product only tracks completed lessons, the team can start with a clean `LessonProgress` model rather than building an "all-purpose journey orchestrator" with dozens of unrequested states.

Simplicity does not mean ignoring risks or quality. It means **accurate enough for current needs, easy to understand, easy to change**, without upfront bets on hypothetical capabilities.

### 4.3. Pair Programming and Collective Code Ownership

When two people work on code together, consistent terminology clarifies class responsibilities, method names, and implemented rules. The team can improve one another's code without relying on "the only person who understands this module."

**Collective code ownership** in XP removes single-owner code silos. Still, it demands solid tests, communication, and design standards—never reckless edits bypassing needed verification.

### 4.4. Test-Driven Development (TDD) and Behavioral Tests

When rules use shared language, test names and examples express domain intent naturally:

- "Enrolled learners can open lessons."
- "Unenrolled users cannot view private lessons."
- "Completing a lesson per agreed rules updates progress."

TDD is a technical practice shaping test–code–refactor loops. **Metaphor does not replace tests**, yet helps teams name behaviors and spot abstractions obscuring the domain.

### 4.5. Refactoring and Continuous Integration

When shared models evolve, the team needs safety to **rename, split responsibilities, or drop old abstractions**. Automated tests and frequent integration catch the ripple effects of updating language in code.

A metaphor turned into rigid architecture contradicts XP's spirit of feedback and change. **A metaphor is a revisable design hypothesis**, never an excuse to refuse refactoring.

## 5. Choosing a Metaphor for an Online Learning Platform

Let us trace an end-to-end example:

**Primary user:** self-paced Java fundamentals learner.

**Goal:** find a suitable course, enroll, open lessons, return to an unfinished lesson, and see progress under clear rules.

**Proposed metaphor:**

> "Each course forms a **learning path**. Learners enter the path with a **valid enrollment**; they study lessons along the path while the system keeps **progress milestones** so they can continue."

This metaphor helps because it raises three clusters of questions:

- **Access:** who may enter which path?
- **Structure:** which lessons make up the path; are there sequences or branches?
- **Progress:** how do we know someone started, is in progress, or finished?

### 5.1. Drawing an Easy-to-Tell Picture

```mermaid
flowchart LR
    A["Learner"] --> B["Valid enrollment"]
    B --> C["Course / learning path"]
    C --> D["Lesson"]
    D --> E["Lesson in progress"]
    E --> F["Rule-based progress"]
    F --> G["Continue or complete"]
```

The diagram shows a **high-level story**, not a claim that every product follows an identical flow. Conditions like mandatory ordering, time limits, quizzes, and payments must come from actual product rules.

### 5.2. Separating Metaphor Words from Real Concepts

| Story Imagery | Question Raised by Metaphor | Domain Term to Use in System | Metaphor Limitation |
|---|---|---|---|
| **Learning path** | How do learners want to structure study? | `Course` or `LearningPath`, per product policy. | A course does not guarantee one linear route. |
| **Stage** | What is the smallest trackable content unit? | `Lesson`, `Module`, `Unit` per agreed definition. | A stage is not automatically one lesson. |
| **Entry pass** | When may a learner open content? | `Enrollment`, `AccessPolicy`, or explicit permission concept. | Enrollment does not imply payment. |
| **Milestone** | Which state needs persisting? | `LessonProgress`, `CompletionRecord`. | Latest viewed position does not equal completion. |
| **Moving onward** | Are there rules to unlock subsequent items? | `CompletionRule`, `Prerequisite`, `NextLessonPolicy` if needed. | Never lock next lessons by default unless required. |
| **End of journey** | When is a course considered complete? | `CourseCompletion` and corresponding rules. | May not require certificates or final exams. |

**Design should not contain `Station` and `Ticket` classes merely for the analogy.** Source-code names should reflect domain terms stakeholders understand accurately.

### 5.3. Initial Shared Language Glossary

A working glossary might start like this:

| Term | Working Definition | Concrete Example | Open Question |
|---|---|---|---|
| **Course** | Training content collection offered with its own structure and rules. | "Java Fundamentals." | Are courses versioned? |
| **Enrollment** | Relationship between learner and course under agreed states. | Lan has an `ACTIVE` enrollment in Java. | On cancellation, what happens to progress? |
| **Access** | Rule determining who may open content at request time. | Lan holds valid enrollment, so private lessons open. | Is enrollment alone sufficient for access? |
| **Lesson** | Content unit within course structure with stable ID. | "Variables and Data Types." | Can one lesson belong to multiple courses? |
| **In progress** | Lesson started yet not meeting completion criteria. | Lan opened lesson 3 without finishing. | Does "started" trigger on page load or an action? |
| **Lesson completed** | State recorded when learner satisfies lesson completion rules. | Passed quiz, if quiz passing is required. | Do some lessons only require reading/watching? |
| **Course completed** | Satisfies defined course completion conditions. | All mandatory lessons finished and final exam passed, if applicable. | Are there external offline conditions? |
| **Resume learning** | Routes learner to appropriate step based on access and progress. | Reopens exact unfinished lesson per policy. | If multiple lessons are unfinished, which wins? |

These are **hypothetical definitions for practice**, not universal LMS standards. Any term may change when users or domain specialists confirm different rules.

## 6. Where Is Shared Language Used?

A genuinely useful vocabulary flows across communication and software layers, not just workshop whiteboards.

### 6.1. In User Stories and Product Backlog

Vague description:

> "Add a continue button for learners."

Clearer description:

> "As an active learner, I want to **resume my most recently accessed incomplete lesson** so I do not have to hunt for content when returning."

The phrase **"most recently accessed incomplete"** needs a rule when multiple lessons are in progress. The "milestones along a path" metaphor reminds the team to ask that question, yet **does not decide on the product owner's behalf**.

### 6.2. In Model and Code Names

Favor names reflecting agreed terms:

- `Course`, `Lesson`, `Enrollment`.
- `LessonProgress`, `ProgressStatus`.
- `LessonAccessPolicy` or names matching real permission modeling.
- `findLastIncompleteLesson` if that matches the rule.
- `isEligibleToOpenLesson` if domain checks eligibility.

Avoid **generic** names like `DataManager`, `Handler2`, `ProcessThing` for everything; they obscure responsibilities and rules.

Also avoid **overly literal metaphor names** that distort meaning, such as `buyTicketToStation` for enrolling in a free course.

### 6.3. In Tests and Error Reports

Helpful test names:

```text
givenActiveEnrollment_whenOpeningPrivateLesson_thenAccessAllowed
givenCancelledEnrollment_whenOpeningPrivateLesson_thenAccessDenied
givenIncompleteLesson_whenReturningToCourse_thenContinueLinkTargetsThatLesson
```

These names expose **business behavior** to readers, yet must align with true rules: for example, does `Cancelled` revoke access immediately or allow a grace period? If policy is unsettled, do not guess in code.

### 6.4. In UI and Support Documentation

If the UI shows **"Completed"**, the API stores `watched`, and reports label it `passed`, users and support teams misread outcomes.

A vocabulary map should document:

- User-facing label.
- Internal domain term.
- API/field name if different for technical or compatibility reasons.
- Mapping rules when supporting multiple versions or languages.

**UI copy and English code identifiers need not be character-identical**; they must **express the exact same concept** with clear translation rules.

## 7. Java Design Example: Naming After the Domain, Not Metaphor Props

Suppose the team agrees on one minimal rule for **enrolled-only** lessons:

> "A learner may open a course's private lesson when holding an `ACTIVE` enrollment for that exact course and account."

The Java snippet below illustrates domain naming in design. It **does not represent a complete access-control policy** for a production platform.

```java
import java.util.Objects;

enum EnrollmentStatus {
    ACTIVE,
    CANCELLED
}

record Enrollment(
        String learnerId,
        String courseId,
        EnrollmentStatus status) {
}

record Lesson(
        String lessonId,
        String courseId,
        boolean privateContent) {
}

final class LessonAccessPolicy {

    boolean canOpenPrivateLesson(
            String requestingLearnerId,
            Enrollment enrollment,
            Lesson lesson) {

        Objects.requireNonNull(requestingLearnerId);
        Objects.requireNonNull(lesson);

        if (!lesson.privateContent()) {
            // Public content policy must be clarified separately.
            return false;
        }

        return enrollment != null
                && enrollment.status() == EnrollmentStatus.ACTIVE
                && requestingLearnerId.equals(enrollment.learnerId())
                && lesson.courseId().equals(enrollment.courseId());
    }
}
```

**Explaining the example's boundaries:**

- The method is named `canOpenPrivateLesson`, so for public lessons it returns `false`; the code **does not define public-lesson access policy**.
- Rules for expired courses, administrators, paid courses, prerequisites, or temporary access are **not yet covered**.
- `requestingLearnerId` must come from a **trusted authentication context**, not an arbitrary spoofable client parameter; this snippet omits authentication.
- A real system must validate data, state consistency, and related risks before production use.

### 7.1. What Did the Metaphor Contribute Here?

The **"entering the path"** metaphor prompted the team to ask about permission to step onto the path. Yet the rule itself uses **real domain language**: `Enrollment`, `Lesson`, `LessonAccessPolicy`—not `Ticket` or `Gatekeeper`.

At the same time, the code prompts questions to bring back to product experts:

- Does `CANCELLED` always revoke access immediately?
- Do public lessons require enrollment?
- If a learner holds a valid enrollment yet the course closes, can they still view old lessons?
- If a course has multiple content versions, which version does access bind to?

A **valuable model** raises useful questions and stays easy to adjust when answers change.

### 7.2. Behavioral Tests Built from Shared Language

```gherkin
Feature: Private lesson access

  Scenario: Learner with valid enrollment
    Given Lan is signed into her account
    And Lan has an ACTIVE enrollment for "Java Fundamentals"
    And lesson "Variables and Data Types" is private content in that course
    When Lan requests to open the lesson
    Then Lan is allowed to view the lesson content

  Scenario: Requester is another account
    Given Lan has an ACTIVE enrollment for "Java Fundamentals"
    And Nam is signed into Nam's account
    When Nam requests to open the private lesson using Lan's enrollment info
    Then Nam is not allowed to view the private lesson content

  Scenario: Enrollment has been cancelled
    Given Lan has a CANCELLED enrollment for "Java Fundamentals"
    And lesson "Variables and Data Types" is private content in that course
    When Lan requests to open the lesson
    Then the system denies access per agreed rules
```

These are **business examples needing confirmation by authorized roles**. If cancelled enrollments retain access until month-end, scenario three must be updated before building and testing the new rule.

There is a chain from metaphor to tests:

```text
Shared story → business questions → defined terms
             → acceptance criteria → model/code
             → tests and feedback
```

When conflicts arise, revisit **understanding and examples**, rather than defending the initial analogy.

## 8. Using Metaphor to Guide Responsibilities and Design Boundaries

A common mistake is turning a metaphor into a **one-to-one class diagram**. Far more helpful is using it to ask which **responsibilities the system should separate clearly**.

In the learning-path example:

| Question from Story | Potential Domain Responsibility | Design Risk to Weigh |
|---|---|---|
| Who may step onto the path? | Verify course and lesson access permissions. | Never conflate payment, enrollment, and access control. |
| Which stages form the path? | Manage course/chapter/lesson structure and versions. | Lessons might be reused or reordered. |
| Where is the learner right now? | Save and read progress and active lessons. | Does lesson progress differ from video playback timestamp? |
| When may they advance? | Completion rules and prerequisites. | Do not assume strict sequence if free-navigation courses exist. |
| What if they return next month? | Restore state against current permissions and content. | Courses may change or retire; old progress needs consistent handling. |
| What if they study on two devices? | Handle concurrent updates and sync. | Data loss if one device overwrites newer state. |

Proper usage does not mean spinning up six microservices immediately. A small product can express those responsibilities inside one cleanly modularized application. **Technical component count is a separate architectural decision** grounded in complexity, operational needs, and team capability.

### 8.1. Simple Design: Avoid Building Too Early

Suppose release one only needs:

1. Learner finds a free course.
2. Enrolls validly.
3. Opens first lesson.
4. Sees basic progress.

If the team immediately designs for **ten stage types, parallel tracks, conditional station-skipping, AI recommendations, and a global map**, most of it is speculation from the metaphor.

A more XP-aligned path:

- Pick a **small vertical value slice**.
- Clarify rules needed right now.
- Write appropriate tests.
- Implement a simple, changeable design.
- Refactor when new evidence warrants a different abstraction.

Metaphor guides **thinking**, not a promise that the product will mirror every detail of the real-world object used for comparison.

### 8.2. Naming Reflects Responsibility, Not Hiding It

Compare:

| Confusing or Misleading Name | Clearer Domain Name | Why? |
|---|---|---|
| `JourneyManager` handles everything | `EnrollmentService`, `ProgressService` if responsibilities truly split so | An all-purpose "Manager" collects unrelated logic. |
| `Ticket` used for both payment and enrollment | `Payment`, `Enrollment`, `AccessGrant` if domain distinguishes them | Payment success, enrollment, and access are distinct events/relations. |
| `StationReached` | `LessonCompleted` when that is the real event | Ties directly to the business condition needing verification. |
| `isDone` with no context | `hasCompletedLesson`, `hasPassedAssessment` | "Done" can mean multiple states. |
| `goNext` | `findNextRequiredLesson` if mandatory-order rules exist | Name reveals policy, not just navigation UI. |

You do not always need a separate service class per table row; the table illustrates **naming and responsibility separation**. Never invent abstractions just to match rows in a table.

## 9. When Metaphor Becomes Dangerous by Being Taken Literally

A metaphor that helped early communication can turn harmful as a product grows complex.

### 9.1. "Path" Does Not Mean Strictly Sequential

Some courses allow studying any lesson; others require finishing prior chapters. If the "consecutive stages" metaphor causes the team to **lock all subsequent lessons by default**, they imposed an unconfirmed rule.

**Fix:** distinguish `LessonOrder` (display order) from `PrerequisitePolicy` (unlock conditions), if the domain genuinely has both.

### 9.2. "Ticket" Does Not Mean Paid

Free courses may still require enrollment; paid courses may have trials, scholarships, or institutional licenses. Calling every `Enrollment` a `TicketPurchase` tangles access permissions with financial transactions.

**Fix:** model `Enrollment`, `Payment`, and `AccessPolicy` according to confirmed business relationships.

### 9.3. "Checking Off a Stage" Does Not Mean Learning Mastery

Finishing a video does not automatically mean **passing a quiz** or **qualifying for a certificate**. The system needs clearly defined states and rules.

**Fix:** avoid a single generic `completed=true` flag if the domain separates **viewed**, **requirements completed**, and **assessment passed**.

### 9.4. "One Journey" Does Not Mean One Active Course

Learners can enroll in multiple courses concurrently, and one lesson may even appear across tracks. A model forcing one global `currentCourse` per learner cripples the product.

**Fix:** scope progress to **learner–course–lesson** or whichever entity matches real rules.

### 9.5. Signs a Metaphor Needs Revision or Retirement

- Business stakeholders constantly explain "don't take that word literally."
- Code names clash with UI labels and product docs.
- The team creates classes purely to "stay faithful to the imagery" despite having no real behavior.
- Small changes force edits across unrelated components.
- The metaphor causes the team to overlook key edge cases around permissions, data, or user value.
- Real feedback shows the story no longer matches actual user journeys.

When these signs appear, **never cling to a metaphor just because diagrams already exist**. Update the vocabulary, refactor the model, or switch to direct domain language.

## 10. Workshop: Building a Metaphor and Shared Language Together

A working session can fit the team's schedule; **XP mandates no fixed workshop script or timebox** for System Metaphor. What matters is including people who understand product goals, engineering, and verification.

### Step 1 — Pick One Clear User Goal

Example: "Enrolled learners return to their unfinished lesson and continue with valid access."

Starting with "let's design the grand LMS architecture for the next five years" invites unneeded guesses. Picking a **concrete journey** keeps the shared story testable.

### Step 2 — Let Everyone Tell the Journey in Their Own Words

Ask product experts: "What does the learner do first? When does it count as success? When is it forbidden?"

Capture existing words **without prematurely standardizing**. Differences like "learned" vs. "viewed" are valuable signals.

### Step 3 — Propose One or Two Simple Images

Examples:

- Learning path and progress milestones.
- Course catalog, access passes, and study log.

Pick imagery that raises useful questions, not the cleverest pun. If no good analogy fits, use a **direct domain story**.

### Step 4 — Build a Vocabulary Table: Definitions and Counterexamples

For each key term, record:

- A one-sentence definition.
- One **valid** example.
- One **invalid** counterexample.
- Open questions.
- Who can confirm the rule.

Example for "lesson completed":

> Valid: learner satisfied the completion rule configured for that lesson.  
> Insufficient: learner merely opened the page for one second, if completion requires more than opening.

### Step 5 — Connect to Flows and Software Responsibilities

Map main user steps, data, and decision points. Mark:

- Business rules.
- Permission checks.
- States and transitions.
- External integrations or data.
- Spots prone to drift between language and code.

No massive UML diagram needed. Start with concepts sufficient for upcoming stories.

### Step 6 — Test Against Boundary Examples

Walk through scenarios together:

- Two lessons are both unfinished—which resumes?
- What if the learner switches devices while saving progress?
- What if the learner paid, yet enrollment is not active yet?
- For self-directed free-navigation courses, does the "stage" metaphor still hold?
- What if access expired while historical progress remains?

These examples expose **metaphor boundaries** and sharpen shared language.

### Step 7 — Embed Terms into Working Artifacts

Carry agreed terms into:

- Product Backlog Items and acceptance criteria.
- Class/method/domain-event names where appropriate.
- Automated tests and key logs.
- UI copy, support guides, and reports.
- Short diagrams and shared glossaries.

No need to rename the whole codebase overnight. Use test-backed refactoring and **manage API/data compatibility** when renaming public concepts.

### Step 8 — Review After Delivering a Value Slice

After a trial, observe whether learners actually follow the assumed journey. If terms or models miss the mark, document what was learned and update them.

**A successful workshop is not measured by diagram count, but by helping the team make better decisions in the next iteration.**

## 11. Three-Perspective Conversation Example to Catch Divergent Meanings

Scenario: Product Owner asks for **"resume active lesson."**

**Business expert:** "When a learner returns, take them to the latest lesson they haven't finished."

**Developer:** "If Lan opened lesson 5 and then revisited lesson 2 to review, does 'latest' mean by access time or by course order?"

**Tester:** "If lesson 5 is complete while lesson 4 is unfinished, which does the system pick? If Lan's enrollment was cancelled, can she reopen lessons?"

**Business expert:** "Pick the most recently accessed incomplete lesson, only while the learner still holds course access. If none are in progress, show 'Start learning' per course rules."

**Developer:** "We need reliable access timestamps and completion states per learner–lesson. I'll check what data our system already tracks."

**Tester:** "I'll write examples for multiple unfinished lessons, zero unfinished lessons, and expired access. We also need to lock how concurrent updates from two devices behave."

Outcomes of the conversation:

1. Shared agreement on **"most recently accessed incomplete lesson."**
2. Several rules confirmed and remaining open questions identified.
3. Examples ready to become **acceptance criteria**.
4. Clearer direction for data design and test strategy.
5. The "milestones along a path" metaphor still aids explanation without replacing those rules.

This reflects Agile's **collaboration and early feedback** spirit. Writing "smart learning journey" on a whiteboard alone would never achieve this.

## 12. Linking Metaphor to User Stories, Backlog, and Release Slices

A system metaphor helps the team spot **connections between user stories**, without replacing ordering and scope choices.

Suppose the Product Goal is helping learners **self-start and continue studying**.

| Journey Step | Candidate PBI | Link to Shared Language | Candidate Slice |
|---|---|---|---|
| Discovery | View course description. | `Course`, entry conditions. | Slice 1 — find and pick course. |
| Enrollment | Enroll in open free course. | `Enrollment`, enrollment status. | Slice 1 — start studying. |
| Access | Open first lesson with valid permission. | `LessonAccessPolicy`, `Lesson`. | Slice 1 — start studying. |
| Return | Resume most recent incomplete lesson. | `LessonProgress`, selection rule. | Slice 2 — sustain learning. |
| Assessment | Complete end-of-chapter quiz. | `Assessment`, pass criteria. | Later slice based on value evidence. |
| Completion | Confirm course completion. | `CourseCompletion`, study rules. | Later slice per goals. |

Slices are **product selection examples**, not a mandatory order. The Product Owner or priority owner decides based on value, risk, necessity, and feedback.

A metaphor can reveal a **gap in the journey**: if "enroll" and "resume" exist without defining "who may open lessons," the team may add an access-control PBI to slice one. It also helps break big into small: instead of "build the entire learning path," the team ships one verifiable **end-to-end value flow**.

## 13. Combining System Metaphor with Scrum and Kanban

System Metaphor is an XP-associated practice. Teams can apply it **alongside Scrum, Kanban, or existing processes** without claiming Scrum or Kanban mandates System Metaphor.

### 13.1. With Scrum

- In **Product Backlog refinement**, a shared story and domain language help the Product Owner and Developers clarify Product Backlog Items.
- In **Sprint Planning**, Developers use shared understanding to plan implementation and split tasks; the **Sprint Goal** remains the Sprint commitment.
- In **Daily Scrum**, when multiple items depend on a "valid enrollment" rule, shared language exposes and resolves bottlenecks faster.
- In **Sprint Review**, the team inspects working software and speaks in terms users understand rather than merely showing technical modules.
- In **Sprint Retrospective**, the team fixes terminology or model confusion that caused rework.

**System Metaphor does not replace Product Goal, Sprint Goal, Increment, or Definition of Done.** Even if everyone tells the exact same story, an item failing DoD is not a finished Increment.

### 13.2. With Kanban

A team managing workflow with Kanban can align shared terms for work types, states, and completion rules:

- What does "Started" mean?
- How does "Waiting for Test" differ from "In Test"?
- Does "Done" mean coding finished or integrated and verified software?
- Which PBI types need special handling policies?

Kanban's **Definition of Workflow** and XP's **System Metaphor** are distinct concepts. DoW governs how work flows across the board; metaphor clarifies **the product itself and its core domain concepts**. Both boost transparency without being interchangeable.

## 14. When Is a Metaphor Unhelpful or Time to Retire?

Not every team needs a prominent metaphor. Weigh the cost of introducing extra imagery against the clarity it brings.

| Signal | Response |
|---|---|
| Domain language is already clear and direct. | Keep direct domain terms; avoid unnecessary analogies. |
| Disciplines interpret the same concept differently. | Discuss examples and align definitions; a metaphor may help. |
| Product has complex states and dependencies hard to narrate. | Use journey maps, state tables, or domain models alongside a brief story. |
| Metaphor misleads users or team on rules. | Revise or drop the misleading part; favor confirmed business terms. |
| A class named after the metaphor grows bloated. | Refactor by real responsibilities with before/after tests. |
| Public API names already have wide consumers. | Plan compatibility/migration; never rename arbitrarily for model purity. |
| Org groups use identical words with different meanings. | Define context boundaries; avoid forcing one definition across truly distinct domains. |

### 14.1. Shared Language Need Not Be Uniform Company-Wide

For example, "registered" could mean:

- Enrolled in a course.
- Created a platform account.
- Booked a seat in a live session.

The team must state **context**: `Enrollment` differs from `AccountRegistration` and `SessionBooking`. This aligns with bounded-context thinking in DDD, yet does not mean every XP team must adopt all DDD machinery.

### 14.2. Never Treat a Metaphor as Proof

An analogy can sound convincing yet remain untested. Saying "learners follow a sequential path so they obviously want next lessons locked" is **speculation**. Observe real behavior, interview users, run tests, or confirm product rules.

If data shows learners need free navigation across lessons, adapt the design—even if doing so spoils the elegance of the original metaphor.

## 15. Common Mistakes When Using System Metaphor

### Mistake 1 — Picking an Overly Alien Metaphor

**Symptom:** the team spends ages learning the analogy before discussing actual business rules.

**Adjustment:** pick a story **close to users' real work** or use direct domain language.

### Mistake 2 — Forcing a One-to-One Mapping from Metaphor to Classes

**Symptom:** every prop in the analogy gets its own class.

**Adjustment:** model concepts only when real behavior or data exists. Name after business rules rather than imaginary props.

### Mistake 3 — Everyone Uses One Word Without Agreeing on Rules

**Symptom:** everyone says "lesson completed" while one means "watched" and another means "passed quiz."

**Adjustment:** write concrete examples, counterexamples, and acceptance criteria for ambiguous spots.

### Mistake 4 — Freezing the Day-One Metaphor

**Symptom:** even after parallel tracks and multiple lesson types appear, everything is forced onto "one railway track."

**Adjustment:** treat the metaphor as a hypothesis **updated alongside new learning**; use refactoring and tests to evolve safely.

### Mistake 5 — Substituting Metaphor for Testing or Design

**Symptom:** "Since we have a checkpoint guard, there cannot be access bugs."

**Adjustment:** authorization policies must be specified and verified through behavior, data, and real tests.

### Mistake 6 — Creating Engineer-Only Vocabulary

**Symptom:** the Product Owner cannot understand class names; testers constantly translate back to business terms.

**Adjustment:** co-develop shared language with user-facing roles. Code identifiers can be in English while faithfully reflecting confirmed concepts.

### Mistake 7 — Renaming Everything Overnight

**Symptom:** the team renames APIs, tables, logs, and UI simultaneously to match a new metaphor, breaking integrations.

**Adjustment:** favor small steps with regression tests and compatibility plans; rename what actually causes confusion or maintenance cost.

### Mistake 8 — Judging Workshops by Diagram Count

**Symptom:** pretty drawings abound, yet user stories stay vague and business bugs still escape.

**Adjustment:** measure practical signs: fewer repeat questions, fewer AC misunderstandings, less language-driven rework, and faster risk discovery.

## 16. Practice Exercises

### Exercise A — Finding the Limits of a Metaphor

A team says: "Our learning platform is a **train ride**; learners travel from the first lesson station to the final station."

Answer:

1. Name **three useful questions** this metaphor raises about the learning journey.
2. Name **three false assumptions** it might cause regarding sequential locking, enrollment, or completion.
3. Which domain terms should replace `Train`, `Station`, and `Ticket` in code?
4. When should a metaphor stay in conversation yet **stay out of code identifiers**?
5. Rewrite a brief metaphor accurate enough for a product allowing free-order study.

**Hint:** the metaphor helps ask about sequence, entry points, and progress; yet it cannot decide sequential locking, payments, or certificates.

### Exercise B — Building Shared Language for a Java Learning Platform

The team uses: **sign up, enroll, start, viewed, completed, passed, access, resume learning**.

Build a table with:

| Term | Definition | Valid Example | Counterexample | Question to Confirm |
|---|---|---|---|---|
| Enroll | ... | ... | ... | ... |
| Complete lesson | ... | ... | ... | ... |
| Resume learning | ... | ... | ... | ... |

Additional tasks:

1. Distinguish **"account registration" from "course enrollment."**
2. Separate **"watched video"** from **"passed quiz"** if the product needs both.
3. Write two acceptance criteria for returning to an unfinished lesson.
4. State one scenario requiring access-control testing.
5. Propose three class/method names reflecting the agreed vocabulary.

### Exercise C — Design Review and Renaming

A team design includes:

```text
TicketManager
  - buyTicket(userId, courseId)
  - openStation(userId, lessonId)
  - goNext(userId)
  - checkDone(userId)

DataManager
  - saveData(anything)
```

However, the product supports free courses and non-sequential learning.

Analyze:

- Which names impose nonexistent rules?
- Which responsibilities are **lumped** into the same class?
- Which domain names would you propose instead?
- What **business details** are needed before splitting the design?
- How can you refactor step-by-step with tests to avoid breaking behavior?

**Hint:** `buyTicket` misrepresents free enrollment; `goNext` hides unspecified rules; `DataManager` reveals no responsibility. Do not spin up dozens of classes before grasping real domain relationships.

### Exercise D — Cross-Role Workshop

Split into four roles: Product Owner, Developer, tester, UX designer. Scenario:

> "Learners want to resume from where they stopped."

During the discussion:

1. Each person writes their own interpretation of "where they stopped."
2. Agree on **one shared story** and mark where the story breaks down.
3. Draft glossary entries for `LessonProgress`, `InProgress`, `Completed`, `AccessAllowed` if suitable.
4. Write at least **three Given–When–Then examples**: unfinished lesson, zero started lessons, expired access.
5. Identify one risk when **two devices update concurrently**.
6. Propose a **small implementation slice** verifiable quickly.
7. State when the metaphor should be re-evaluated after user feedback.

**Success criteria:** roles can retell the same story, agree on examples, and surface unanswered questions—not inventing the cleverest analogy.

### Exercise E — XP and Existing Agile Processes

A Scrum Team uses Kanban to monitor WIP, yet repeatedly suffers business bugs because two people interpret "course completed" differently.

Propose how to combine:

- **System Metaphor / shared language** to align the story and terms.
- **User story + acceptance criteria** to turn understanding into examples.
- **TDD / automated tests** to preserve accurate behavior.
- **Pair programming + collective ownership** to spread insight and fix the model.
- **Refactoring + CI** to update names and structure safely.
- **Sprint Review or continuous feedback loops** to validate with users while tracking defects and workflow.

Explicitly identify **what belongs to Scrum, what is Kanban practice, and what links to XP**, and why they complement rather than replace each other.

### Self-Assessment Table

| Question | Sign of Mastery |
|---|---|
| What does System Metaphor help with? | Explains shared story, communication, and guiding names and responsibilities. |
| Must a metaphor become class names? | Answers no; favors accurate domain language. |
| Is shared language complete once words are picked? | Answers no; needs definitions, examples, counterexamples, and verification. |
| When must a metaphor change? | When it diverges from user behavior, misleads, or obstructs design. |
| How does XP evolve language/code? | Connects pair programming, tests, refactoring, and CI. |
| Can it work with Scrum/Kanban? | Yes, without calling System Metaphor a Scrum/Kanban mandate. |
| What signals real value? | Fewer misunderstandings, easier changes, quality usable slices, faster feedback. |

## 17. Summary

- **System Metaphor in XP** is a simple story or comparison helping everyone visualize and discuss the system, guiding design and naming.
- **A metaphor is not a technical blueprint.** It must surface the right questions rather than forcing classes, rules, or architecture into analogy props.
- **Shared language** requires more than matching words: it needs definitions, context, valid/invalid examples, and verification.
- **Domain models and source code** should reflect accurate business concepts. When metaphor and reality clash, update the metaphor or model based on evidence.
- **Simple design, pair programming, collective ownership, TDD, refactoring, and continuous integration** turn shared understanding into software that stays safe to change.
- **Scrum and Kanban work cleanly alongside XP practices**, each retaining its distinct framework, accountabilities, and purpose.
- Effective Agile work flows as **shared story → example verification → small slices → validation → improvement**. Never let a pretty metaphor justify ignoring risks or resisting change.

Before adding a new concept to the system, ask: **"Would product experts call it this, which exact rule does it describe, and which test proves our understanding is right?"**

## References

- Kent Beck, *Extreme Programming Explained: Embrace Change*, 1st ed. (1999), Addison-Wesley — classic XP practices, including **System Metaphor**.
- Kent Beck and Cynthia Andres, *Extreme Programming Explained: Embrace Change*, 2nd ed. (2004), Addison-Wesley — XP framed around values, principles, and adaptive practices.
- [Agile Alliance — Extreme Programming](https://agilealliance.org/glossary/xp/) — concepts and reference resources on XP.
- Eric Evans, *Domain-Driven Design: Tackling Complexity in the Heart of Software* (2003), Addison-Wesley — ubiquitous language and domain modeling; **supplementary DDD reading, not an XP rulebook**.
- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — Product Goal, Sprint Goal, Increment, Definition of Done when pairing XP engineering with Scrum.
- [The Kanban Guide](https://kanbanguides.org/the-kanban-guide/) — Definition of Workflow, WIP, and flow metrics for managing work.
- [Manifesto for Agile Software Development](https://agilemanifesto.org/) and [12 Agile Principles](https://agilemanifesto.org/principles.html) — collaboration, working software, welcoming change, and continuous improvement.
- [Cucumber — Gherkin Reference](https://cucumber.io/docs/gherkin/reference/) — expressing behavior through Given–When–Then examples.
