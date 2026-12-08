# Evolutionary Design and the Ability to Change Based on New Understanding

## Learning Objectives

After this lesson, you will be able to:

- Explain **evolutionary design** as an approach where software design is formed, validated, and adjusted through learning loops, rather than treating the initial design as an immutable truth.
- Distinguish evolutionary design from **big design up front**, **uncontrolled ad-hoc coding**, and **patching bugs without refactoring**.
- Use **user feedback, acceptance criteria, automated testing, refactoring, continuous integration, and small deployments** to change design based on evidence.
- Identify **easily reversible decisions** and **hard-to-reverse decisions**, knowing when to defer an abstraction and when to design up front for security, data, or compatibility risks.
- Practice through an online learning platform Java example: evolving from free course enrollment to conditional access modes, without conflating business behavior changes with code structure changes.
- Explain how to evolve **APIs, databases, and architecture** when the system already has users and requires safe, observable transitions.
- Connect evolutionary design with **Agile, XP, Scrum, Kanban, and Lean**, and identify metrics that verify actual adaptability rather than just counting refactors.

## 1. Why Might a Design That Is "Right Today" Need to Change Tomorrow?

A team developing an online learning platform builds an enrollment feature. In the first version, all courses are free, and learners are allowed to open lessons after a valid enrollment.

The team might come up with a simple design:

> "If there is an active enrollment for the right course, allow viewing private lessons."

After delivering the product to learners, the team receives new evidence:

- Some courses only open **introductory lessons** to unenrolled users.
- Paid courses only grant access after **confirming a valid transaction**.
- Instructors can grant trial access for an allowed period.
- Learners whose enrollment is cancelled need to be handled according to an agreed **access retention rule**.
- Syncing progress across multiple devices surfaces data risks that the first version did not reveal.

If all access behaviors are scattered across controllers, frontend, batch jobs, and reports, each new rule can trigger edits in many places, easily introducing discrepancies. Conversely, if from the start the team builds a "universal authorization platform for all course types" when there are no requirements for it yet, they might spend weeks maintaining unused abstractions.

**Evolutionary design** finds a middle path:

1. Design **well enough and safely for known needs**.
2. Deliver a **useful, quality-compliant** slice of software.
3. Gather **new evidence** about users, business domain, and technology.
4. Change behavior when needed while **improving code structure** so the next change remains easy to make.
5. Repeat; do not try to guess every need from day one.

The key point is not "designing less," but **investing the right amount of design at the right time based on understanding and risk**.

## 2. What Evolutionary Design Is—and What It Is Not

**Evolutionary design** is an approach in which software structure is **continuously developed and adjusted** as the team learns more from feedback, testing, integration, operations, and changing needs. Every decision is treated as **a design hypothesis with a scope and conditions of applicability**, not something to be defended at all costs.

In Agile software development, this idea is closely tied to **incremental value delivery, technical excellence, simple design, early feedback, and continuous improvement**. XP particularly emphasizes combining testing, refactoring, frequent integration, and collaboration to lower the cost of change.

| Approach | Focus | Risk if applied to an extreme |
| --- | --- | --- |
| **Big Design Up Front** | Trying to finalize many architectural/design decisions before the software is used. | Relies heavily on assumptions, large investment in unneeded capabilities, hard to revise early choices. |
| **Evolutionary design** | Designing enough for the present, delivering small increments, validating, proactively improving structure as understanding grows. | Without testing and refactoring discipline, easily degrades into patchwork fixes. |
| **Ad-hoc coding** | Simply taking new requirements and patching quickly without protecting structure or quality. | Accumulates dependencies, duplicated logic, regression bugs, and rapidly rising code change costs. |
| **Internal refactoring only** | Improving code structure without necessarily learning from the product. | Code may be cleaner while the product still solves the wrong user problem. |
| **Risk-driven upfront design** | Early analysis of hard-to-reverse decisions or those with high consequences. | Useful if limited to real risks; easily overdone if every assumption is treated as mandatory. |

Good evolutionary design **does not reject architecture**. It deliberately invests effort in critical attributes such as security, data integrity, recoverability, and integration boundaries, while avoiding locking into uncertain predictions too early.

### 2.1. Quality Is Not Something Left Until the "End of the Project"

An easily misunderstood slogan is "just make it work, then fix it later." In Agile, software that **runs but violates access permissions, loses data, or fails the Definition of Done (DoD)** is not a good example of incremental delivery.

**Simple design** does not mean **sloppy design**. True simplicity means meeting real requirements and constraints, being easy to understand, verified, having few unnecessary components, and being able to evolve without breaking the product.

### 2.2. Not Every Change Proves the Old Design Was Wrong

An initial version that properly supports free courses, with validated assumptions and quality, can be a good choice even if the product later adds paid courses. The design needs to change because **context and goals changed**, not necessarily because the earlier team lacked competence.

Conversely, a bug caused by ignoring a known condition—such as checking access for an unenrolled user—is **not "new evidence" to justify a lack of testing**. We must distinguish **learning from the unknown** from **fixing mistakes caused by overlooking clear requirements**.

## 3. What Causes New Understanding to Emerge?

Software design changes because there is information the team initially **did not have, did not fully understand, or predicted incorrectly**.

| Source of understanding | Evidence that can be gathered | Design implications to consider |
| --- | --- | --- |
| **User interviews/observation** | Learners want to return to an unfinished lesson instead of searching the list. | Create an appropriate progress concept and clear navigation flow. |
| **Behavioral analytics** | Most users leave the page before completing enrollment. | Simplify the journey and reconsider backlog ordering. |
| **Clarified acceptance criteria** | "Completing a lesson" includes passing a quiz in some lessons, not just watching a video. | Separate viewed status from completion status according to rules. |
| **Testing and regression bugs** | Updating access permissions affects other lesson flows. | Consolidate permission rules in a clearly responsible place and increase tests. |
| **Real-world integration** | Partner API sometimes responds late and sends duplicate requests. | Add idempotency handling, retries, and consistent state where needed. |
| **Operations/incidents** | Concurrent transactions can overwrite learning progress. | Consider race conditions, data versioning, and merge strategies. |
| **Organizational/legal context** | Data retention rules or access permissions change. | Adjust policies, audit trails, and compatibility controls. |

Not all evidence is reliable enough to change the architecture. A single report may matter if it is a **severe incident**, but not every personal preference should become a generic abstraction. The team must weigh **impact, evidence quality, and decision cost**.

### 3.1. Four Questions Before Changing a Design

1. **What is known for certain?** Confirmed business rules, real logs, reproducible tests, or merely guesses?
2. **What remains unclear?** Missing data, edge cases, user behavior, operational capacity?
3. **What is the smallest change that produces useful evidence?** A spike, test, prototype, or product slice?
4. **Which choice is hardest to reverse?** Public data, partner APIs, access permissions, state migrations, or just an internal class name?

These questions prevent the team from confusing **adapting to feedback with chasing every new idea**. Evolutionary design is **disciplined learning**, not changing direction on a daily whim.

## 4. The Evolutionary Design Loop

A development cycle can be described as:

```mermaid
flowchart TD
    A["Current needs and hypotheses"] --> B["Clarify behavior, risks, and quality standards"]
    B --> C["Design the smallest reasonable slice"]
    C --> D["Test and implement"]
    D --> E["Refactor, integrate, and verify"]
    E --> F{"Meets requirements and quality?"}
    F -->|Not yet| D
    F -->|Yes| G["Usable Increment/release"]
    G --> H["User, data, and operational feedback"]
    H --> I["Update understanding and priorities"]
    I --> A
```

This diagram describes a **conceptual feedback loop**, not a mandatory procedure every team must execute strictly in sequence. Clarification, testing, and refactoring often **interleave** during a development day; discovery of needs can also happen while the team is implementing another slice.

### 4.1. Design Does Not Happen Only Before Writing Code

Design occurs every time the team decides:

- Which class owns a rule?
- Which data is the **source of truth**?
- Which edge cases need handling?
- What does the public interface look like, and what must remain compatible?
- Should a module be split because it has different responsibilities and rates of change?
- Can a choice be validated without deploying the whole system?

Some decisions need upfront discussion; many decisions are improved **while writing tests and code**. Discovery and implementation can inform each other.

### 4.2. Example of a Small Learning Loop

**Hypothesis:** Users want a "Continue learning" button on the course page.

- The team clarifies when to show the button, how to pick the unfinished lesson, and access permissions.
- Delivers a small slice using existing progress data.
- Tests cases with an unfinished lesson, no unfinished lesson, and revoked access.
- Observes button usage counts and navigation errors.
- Feedback shows learners study on two devices, and progress can differ between them.
- The team revisits **progress storage and synchronization rules**, instead of automatically expanding every screen of the product.

That is changing the design **based on new information**, not a fixed plan being "broken."

## 5. Principles That Help Design Evolve

### 5.1. YAGNI — Do Not Build Assumed Functionality Before It Is Needed

**YAGNI (You Aren't Gonna Need It)**, a principle associated with XP, encourages not implementing capabilities just because "we might need them someday."

For example, the first version only has free courses. Without a plan or evidence for multiple subscription types, the team does not need to build a **full-featured authorization expression engine** just "in case."

However, YAGNI **does not mean skipping security, testing, recoverability, or data preservation** needed today. Those are current requirements, not speculative features.

### 5.2. Simple Design — Structure Simple Enough to Read and Change

A simple design may have:

- Class and function names reflecting the **domain language**.
- Important behavior in one place with clear responsibility.
- Few unnecessary dependencies.
- No "just-in-case" abstraction layers with no real callers.
- Tests and run/integration setup easy enough for fast feedback.

Simple does not necessarily mean the fewest lines of code. Clear error handling and permission checks may be longer than a condensed one-liner, yet **easier to understand, safer, and easier to change**.

### 5.3. Separate Responsibilities by Real Reasons to Change

If enrollment rules and UI display rules change due to two different decision sources, consider **separating where the behaviors live** to avoid editing multiple places.

This principle aligns closely with **Separation of Concerns** and the **Single Responsibility Principle**, though having two nouns in a story does not automatically require two services. Only split when the boundary **makes sense for requirements, testing, and maintainability**.

### 5.4. Defer Abstraction Until the True Axis of Variation Is Known

Two pieces of code that look similar are not necessarily one shared rule. For instance, **instructor access conditions** and **learner access conditions** might currently both return true in one scenario, yet evolve differently later.

The team can accept **a small amount of temporary duplication** if merging them would create the wrong concept. Once there is evidence that two places truly represent the same rule, extract a clearly named abstraction.

> **DRY is not the goal of "never having two identical lines," but avoiding multiple sources of truth for the same established piece of knowledge.**

### 5.5. Change in Small Slices and Integrate Frequently

Changing a verifiable rule across a few small commits is usually easier to review, test, and revert than rewriting an entire module at once. This requires the team to keep pipelines, tests, and working habits disciplined.

A series of small changes is **not inherently safe**; each step must still protect current requirements, data, and compatibility. The value of small slices is **limiting the blast radius of mistakes and shortening feedback**.

## 6. Easily Reversible vs. Hard-to-Reverse Decisions

Not every design decision should be deferred. Reversibility and the impact if wrong are two factors to consider.

| Decision | Usually easy or hard to change? | Reasonable approach |
| --- | --- | --- |
| Internal function name not yet exposed in public API. | **Relatively easy**, with tests and refactoring tools. | Name well for now, rename when understanding deepens. |
| Organization of a small internal module. | **Reversible**, depending on dependencies. | Start simple, observe where splits are needed. |
| Public API contract already used by multiple partners. | **Harder** due to compatibility and cross-team coordination. | Requires versioning/migration and a clear change policy. |
| Data structure shared across multiple services. | **Harder** due to migration, consistency, and coexistence windows. | Design transition paths, data checks, and recovery plans. |
| Authorization rules and money handling. | **High impact** even if the code is short. | Assess risks, confirm business rules, test and secure early. |
| Splitting a system into multiple services with separate operational commitments. | **High reversal cost**. | Weigh operational needs, boundaries, team capability, and alternatives. |
| Choosing a UI library for one small screen. | **Depends on usage scope**; can be easy to change early on. | Bound the experiment, measure integration and maintenance cost. |

### 6.1. Learning and Risk Matrix

```text
                   Impact / Cost of Reversal
                    Low                      High
High evidence      Small implementation,      Lock in based on risk,
                   test and learn             document decision, add controls

Low evidence       Experiment or keep         Reduce uncertainty first,
                   a simple solution          spike/prototype, defer
                                              hard-to-reverse commitments
```

The matrix is a **discussion tool**, not an automated decision formula. A high-impact item that **must be solved immediately** still has to be handled with appropriate controls; it cannot be deferred indefinitely.

### 6.2. Pragmatic Rules

- **Cheap to reverse + insufficient information:** pick a simple path and validate quickly.
- **Expensive to reverse + insufficient information:** run a spike, analyze risks, keep options open where possible.
- **Known safety/data risks:** design and put controls in place early; do not cite YAGNI to skip them.
- **Strong evidence + clear need:** invest in a proportionately durable solution, avoiding unnecessary detours.

## 7. How Testing, Refactoring, and CI Reduce the Cost of Change

Evolutionary design does not succeed merely because a team **wants to change the design**. It needs **mechanisms to detect defects and preserve behavior** across every change.

### 7.1. Refactoring Differs from Adding Features or Fixing Bugs

**Refactoring** is changing the **internal structure of code** without intentionally changing the software's **observable behavior**.

Examples:

- Renaming `isAllowed` to `canAccessLesson` for clarity: can be refactoring.
- Extracting permission checks from a controller into `LessonAccessPolicy` while keeping behavior identical: is refactoring.
- Allowing learners with trial passes to open lessons: is a **business behavior change**, not merely refactoring.
- Fixing a bug where unenrolled users could enter private lessons: is **fixing incorrect behavior**, which may be assisted by refactoring.

When a change includes both structural edits and new behavior, try to **separate verification steps** so you know where any failure comes from.

### 7.2. Testing Layers of Protection

Verification layers that can be used depending on the system:

| Layer | What does it check? | Example |
| --- | --- | --- |
| **Unit test** | Small, isolated rules and edge cases. | A cancelled enrollment lacks permission to open a lesson. |
| **Integration test** | Interactions across components and data. | After enrollment, the API returns the right permissions from the database. |
| **Contract test** | Integrating parties interpret data interfaces consistently. | API returns status fields with agreed-upon values. |
| **End-to-end/acceptance test** | Critical user journeys work end to end. | Learner enrolls and can open the first lesson. |
| **Security/performance/reliability checks** | Relevant non-functional risks. | No unauthorized access; concurrent updates do not corrupt data. |

You do not necessarily have to automate **everything**. Choose tests proportionate to risk and maintenance cost; avoid building a brittle E2E suite that nobody trusts.

### 7.3. The Small XP-Style Loop

A commonly used workflow:

1. **Red:** write a test describing the needed behavior and observe it fail for the right reason.
2. **Green:** write just enough code to pass the test.
3. **Refactor:** improve structure while keeping tests green and ensuring no unintended behavior changes.
4. **Integrate:** integrate frequently, run relevant checks, and address failures early.

The Red–Green–Refactor loop belongs to **TDD**, a common XP practice. Evolutionary design **is not identical to forcing every team to use TDD on every line of code**; however, it requires a reliable feedback mechanism to change design safely.

### 7.4. Why CI Matters

If the whole team refactors for weeks and only merges at the end of the Sprint, each change might work in isolation yet **fail when combined**. CI surfaces conflicts early through frequent integration and necessary automated checks.

A green pipeline **does not prove the software is completely correct**. It only proves the executed checks passed under those conditions. When escaped defects occur, evaluate **risk coverage and test quality**, rather than just adding meaningless tests.

## 8. Java Example — Designing from Current Rules to Evidence-Based Extensibility

Consider a product slice: **a learner enrolls in a free course and views a private lesson**.

### 8.1. First Version: Clear and Small Business Rules

Confirmed assumptions:

- All courses in the first slice are free.
- The learner must be logged in and have an `ACTIVE` enrollment for that course.
- Lessons in the example are **private content**, with no public access.
- Learners cannot use someone else's enrollment.
- User authentication lives at a trusted application boundary; the example does not model full security infrastructure.

We can start with simple Java 17 code:

```java
import java.util.Objects;

enum EnrollmentStatus {
    ACTIVE, CANCELLED
}

record Enrollment(
        String learnerId,
        String courseId,
        EnrollmentStatus status) {
}

record Lesson(String id, String courseId) {
}

final class LessonAccessPolicy {

    boolean canOpenPrivateLesson(
            String authenticatedLearnerId,
            Lesson lesson,
            Enrollment enrollment) {

        Objects.requireNonNull(authenticatedLearnerId);
        Objects.requireNonNull(lesson);

        return enrollment != null
                && enrollment.status() == EnrollmentStatus.ACTIVE
                && authenticatedLearnerId.equals(enrollment.learnerId())
                && lesson.courseId().equals(enrollment.courseId());
    }
}
```

This is a **clearly scoped example**, not a production-ready authorization library. It does not yet handle multiple course types, course versions, revocation history, instructor roles, or operational risks. Within the agreed scope, the check behavior is easy to understand and testable.

### 8.2. Behavioral Tests for the First Slice

```gherkin
Feature: Permission to open private lessons in a free course

  Scenario: Active enrollment for the right account and course
    Given Lan is logged in
    And Lan has an ACTIVE enrollment for the course "Intro to Java"
    When Lan opens a private lesson in that course
    Then Lan is allowed to view the lesson

  Scenario: Using another person's enrollment
    Given Lan has an ACTIVE enrollment for the course "Intro to Java"
    And Nam is logged into Nam's account
    When Nam requests to open a private lesson using Lan's enrollment info
    Then the system denies access to private content

  Scenario: Cancelled enrollment
    Given Lan has a CANCELLED enrollment for the course "Intro to Java"
    When Lan requests to open a private lesson in the course
    Then the system denies access according to the agreed rule
```

Gherkin scenarios are **illustrative behavior examples**; they do not execute on their own without step definitions, test data, and environment setup. They also require confirmation from domain experts, especially rules for cancelled enrollments.

### 8.3. New Understanding: Paid Courses

After some time, the Product Owner introduces the need for **paid courses**. The team agrees:

- Free course enrollment continues working as before.
- Paid courses only allow opening private lessons when the learner has a valid enrollment **and** payment status is confirmed **from a trusted source**.
- Trial access or enterprise licensing is not tackled in this slice.

This is a **deliberate business behavior change**. We should not merely add a UI condition and omit server-side enforcement. Nor do we need to build a "general-purpose policy engine" when there are only two simple access modes.

### 8.4. Evolving the Model at the Right Point of Variation

We can add a clear domain concept for **course access mode**:

```java
import java.util.Objects;

enum AccessMode {
    FREE_ENROLLMENT,
    PAID_ENROLLMENT
}

record Course(String id, AccessMode accessMode) {
}

record AccessFacts(
        String authenticatedLearnerId,
        Course course,
        Enrollment enrollment,
        boolean confirmedPaymentFromTrustedSource) {
}

final class EvolvingLessonAccessPolicy {

    boolean canOpenPrivateLesson(AccessFacts facts) {
        Objects.requireNonNull(facts);
        Objects.requireNonNull(facts.authenticatedLearnerId());
        Objects.requireNonNull(facts.course());

        Enrollment enrollment = facts.enrollment();
        boolean enrolled = enrollment != null
                && enrollment.status() == EnrollmentStatus.ACTIVE
                && facts.authenticatedLearnerId().equals(enrollment.learnerId())
                && facts.course().id().equals(enrollment.courseId());

        if (!enrolled) {
            return false;
        }

        return switch (facts.course().accessMode()) {
            case FREE_ENROLLMENT -> true;
            case PAID_ENROLLMENT -> facts.confirmedPaymentFromTrustedSource();
        };
    }
}
```

**Notes to avoid misapplying the example:**

- The second snippet **reuses** `Enrollment` and `EnrollmentStatus` from the previous example; if separated into another file to run standalone, provide those types and verify the corresponding Java environment.
- `AccessFacts` must be constructed from **authentication info and trusted payment sources** in the application layer. Never trust a `confirmedPaymentFromTrustedSource` flag sent directly by the user.
- A real payment system must handle **reconciliation, refunds, late-arriving transactions, idempotency, and integration failures** per policy; the example does not model these.
- Before releasing to production, verify **unauthorized access, data integrity, required audit logs, and quality policies**.
- Because complex access modes are not yet required, `switch` is a readable choice. Only consider **Strategy/Policy Objects** when real variants and reasons to change make this structure hard to maintain.

**What evolved:** from a simple enrollment check to a model with **two confirmed access modes**. Existing behaviors must stay true; new behavior is added with tests and design grounded in known information.

### 8.5. Avoiding "What Ifs" That Bloat the Code

An overreaction might create:

```text
UniversalAccessPolicyEngine
  ├── GenericRuleLanguage
  ├── UnlimitedAccessGrantKinds
  ├── DynamicRuntimePluginRegistry
  ├── ExternalPolicyCompiler
  └── FutureCourseMonetizationAdapter
```

Without real users, rules, or constraints for those capabilities, this structure **increases comprehension, testing, and operational costs**. Supporting more future types does not automatically make a better design.

Yet we also should not write payment checks across five different controllers. A reasonable evolutionary path is **placing logic for the same rule in a well-understood, controlled place**, keeping boundaries adaptable when real needs emerge.

## 9. Step-by-Step Refactoring Before Extending Behavior

If the initial design scattered permission checks across multiple places, adding paid courses easily causes inconsistent bugs. The change can be broken into small steps:

1. **Capture existing behavior with tests** at key boundaries, especially valid and invalid access.
2. **Locate where permission decisions currently live**; if duplicated, compare them and confirm the true rule.
3. **Extract a clearly named function/policy** for the running rule without adding new access modes yet.
4. **Re-run tests and integrate**, ensuring old behavior is unchanged.
5. **Clarify new acceptance criteria** for paid courses and trusted payment confirmation.
6. **Add new behavior via a small change** backed by tests.
7. **Observe in an appropriate environment** and assess deployment risks.

```mermaid
flowchart LR
    A["Old code and behavior"] --> B["Tests protecting behavior"]
    B --> C["Behavior-preserving refactor"]
    C --> D["Verify no regressions"]
    D --> E["Add new behavior per acceptance criteria"]
    E --> F["Test and integrate"]
    F --> G["Controlled release and observation"]
```

### 9.1. Refactoring Must Not Rely on Tests of Broken Assumptions

If existing permission logic already contains a bug and the team only writes tests matching current behavior, refactoring may **preserve the bug**. When a conflict with business rules is found, **intentionally update tests and behavior** according to confirmed decisions.

Therefore, combine:

- **Characterization tests** to understand and protect existing behavior while changing structure.
- **Acceptance tests** to verify the correct behavior the product needs.
- **Risk-based security/integration tests** to check real interactions.

### 9.2. Small Refactors Are Easier to Reason About Than Full Rewrites

A "rewrite everything" effort can lose hidden knowledge in the legacy system, break compatibility, and concentrate risk into one moment. Incremental replacement is usually easier to verify, provided transition boundaries do not become overly complex.

This does not mean **never rewrite**. When the current architecture cannot satisfy a clear constraint and incremental changes are no longer effective, make an evidence-based decision with a migration plan and user safeguards.

## 10. Evolutionary Design at the Architectural Level: Keeping Reasonable Points of Change

**Evolutionary architecture** extends the evolutionary idea to architectural decisions: the system can grow with demand and preserve **important characteristics** by continuously verifying them.

Some examples of **architectural fitness functions** or equivalent checks:

- Services do not allow access to private lessons without sufficient permissions.
- Inter-module coupling stays within agreed organizational rules.
- Code passes mandatory quality, security, and API compatibility checks.
- Data changes do not lose valid progress records.
- Critical operations meet measured and agreed performance thresholds.

Not every check needs to be labeled a "fitness function." The useful idea is **turning key architectural conditions into repeatable evaluations**, rather than leaving them in stale documentation.

### 10.1. Design Around Meaningful Boundaries

For a learning platform, several responsibility domains may emerge:

| Responsibility group | Signs it needs distinction | Design questions |
| --- | --- | --- |
| **Catalog/Course** | Manages courses, chapters, lessons, content versions. | Can courses and lessons change structure without breaking old progress? |
| **Enrollment** | Enrollment and participation status. | Is enrollment independent of payment and access checks? |
| **Access** | Checks who can view content at request time. | Should rules be separated from UI and payment data? |
| **Learning Progress** | Records lesson started, completed, resume learning. | Are there concurrency and multi-device update risks? |
| **Assessment** | Grading and passing criteria. | Is "viewed" different from "passed" or "completed"? |

**This table does not mean you immediately need five microservices.** A monolith with **clear modules and boundaries** can be a good design when scale, team size, and operational needs do not yet require independent deployment.

### 10.2. Avoid Confusing "Evolution" with "Splitting into Microservices"

Microservices can benefit teams needing independent deployment and clear domain ownership, but they also increase network, distributed data, incident tracking, and operational costs.

Before splitting, ask:

1. Do the two parts truly have **different rates of change and deployment cycles**?
2. Is there sufficient observability, contract testing, network error handling, and operational capability?
3. Can data boundaries be separated without losing critical consistency?
4. Would a **modular monolith** meet current needs at lower cost?

Good evolutionary design does not try to "future-proof" architecture with trendy technology without evidence that it is needed.

## 11. Evolving Data and APIs Safely

Once software has users, design no longer lives only in code. **Data, APIs, events, and external contracts** are usually harder to change than internal class names.

### 11.1. Adding Progress Data Without Breaking Running Versions

Suppose the first version stored `completed` as a boolean. The new version wants to distinguish:

- `NOT_STARTED`: not started yet.
- `IN_PROGRESS`: currently in progress.
- `COMPLETED`: met completion criteria.

A controlled migration approach is **expand → migrate → contract**:

1. **Expand:** add new structures/fields so old versions keep working, checking code and schema compatibility.
2. **Migrate:** define how old data maps to new states, with reconciliation and handling for ambiguous records.
3. **Dual-read/dual-write only when genuinely needed:** use bounded, consistent transitions with a sunset plan; never treat conflicting data sources as normal.
4. **Switch:** move readers/writers to the new rules with verification, error monitoring, and data checks.
5. **Contract:** remove old fields/handling once confident no consumers still depend on them and a reasonable recovery plan exists.

```text
Old version              Compatibility phase                New version
  completed:boolean  →  completed + progress_status  →  progress_status
                                ↑
                     migration, reconciliation, monitoring
```

**Data warning:** from `completed=false` you **cannot automatically deduce** whether a user has not started or is in progress. When old data lacks enough information, **accept an unknown state, look for supplementary sources, or design an approved conversion rule**—do not fabricate progress history.

### 11.2. APIs Require Deliberate Compatibility

If old clients read `completed` and the server switches to `progressStatus`, immediately swapping and deleting the old field can break deployed applications.

Context-appropriate approaches include:

- Adding new fields in a **backward-compatible** manner if the contract permits.
- Providing API versions or temporary translation layers for legacy clients.
- Communicating deprecation timelines per policy and monitoring active consumers.
- Using **contract tests** and integration tests to catch incompatibilities early.
- Removing old contracts only when there is evidence migration is complete.

Evolutionary design **does not mean arbitrarily changing public contracts every Sprint**. Reversing decisions affecting external parties requires more coordination and control than internal module edits.

### 11.3. Recovery Plans Are Also a Design Decision

For data and access control, rolling back an application **does not automatically mean safe data rollback**. If the new version wrote states that the old version does not understand, reverting to old code can cause errors or data loss.

Therefore, design **coexistence compatibility, backup/restore, roll-forward options, and post-deployment checks** according to risk level. No single rollback recipe fits every schema change.

## 12. Feature Flags, Strangler, and Spikes: Using Each for Its Intended Purpose

### 12.1. Feature Flags Decouple Deployment from Feature Release

Feature flags can allow deploying new code early while enabling it only for selected users or scenarios. This helps reduce risk and gather feedback.

Keep in mind:

- **Flags do not replace server-side authorization checks** and do not expose sensitive content safely on their own.
- Multiple flags increase behavioral combinations; test critical combinations.
- Flags must have an **owner, removal criteria, and observability**.
- Do not leave stale flags forever once their value is gone, as they add complexity.

### 12.2. Strangler Fig Pattern for Replacing Legacy Systems

When a large module is hard to change, the team can gradually move well-bounded flows to a new component while keeping the rest running. This is often called the **Strangler Fig Pattern**.

Example: migrating **lesson access checks** from multiple legacy controllers into one component with a clear contract, one tested flow at a time, instead of rewriting the entire learning platform.

Pay special attention to:

- Never creating two **conflicting** places making permission decisions.
- Keeping routing and data boundaries clear.
- Measuring old/new behavior with a plan to decommission the old path.
- Avoiding a transition layer that lingers so long it becomes **new legacy**.

### 12.3. Spikes Reduce Uncertainty; They Are Not Finished Product Design

A **spike** is a time-limited exploration activity to answer an unclear technical or business question, such as:

> "Can the current database safely update progress when two devices write near-simultaneously?"

A good spike has:

- A **clear question** to answer.
- Agreed scope, data, and duration.
- Observed results: what was proven and what was not proven.
- Next decision direction.

A spike prototype is **not automatically safe or production-ready to release**. If spike code is reused, bring it through all verification and quality standards applied to the product.

## 13. Evolutionary Design Alongside Product Discovery and the Backlog

Changing code structure is not the end goal. Software must change around **validated value-creating needs**.

### 13.1. Example of Reprioritization

Initially the team wants to build **learning badges** believing users lack motivation. After interviews and behavioral analytics, they see many learners drop off simply because **they cannot find the lesson they were studying**.

The Product Owner can prioritize the **"Continue learning"** slice before badges. Developers adjust the progress design for this value slice. A polished design for the assumed badge system is no longer the priority, even though the team spent time discussing it.

This is **product-oriented evolutionary design**: changing what needs to be built, then adapting structure to serve what needs to be built—not just polishing a predetermined architecture.

### 13.2. Vertical Slicing Keeps Feedback Real

Compare two ways of slicing:

| Slicing approach | Risk | Better alternative when appropriate |
| --- | --- | --- |
| Sprint A only designs schema, Sprint B only builds API, Sprint C only builds UI, Sprint D finally tests. | Only at the end do you learn whether users can complete the journey. | Deliver a **vertical slice** from behavior, API, and data to UI and verification. |
| Slice 1 lets a group of learners enroll and open the first lesson, Slice 2 resumes unfinished lessons, Slice 3 adds assessment criteria. | Each slice delivers standalone value and surfaces risks earlier. | Maintain the same completion standard and prioritize by evidence. |

Layer-based separation is sometimes needed for **foundational work or risk reduction**, but it should not become the default pattern that delays all user feedback.

### 13.3. New Features Do Not Automatically Justify Every Structural Change

If a PBI only edits a button label, the team does not need to rewrite the entire data model. If a new rule touches many places and exposes broken responsibility boundaries, evidence-based refactoring reduces future costs.

Ask: **"Is there a smaller, safer design that still behaves correctly and keeps options open?"**

## 14. Evolutionary Design in Scrum, Kanban, XP, and Lean

Evolutionary design is a lens on **how to change software systems**. It is not a new Scrum event or a Kanban metric.

| Approach | How does it support evolutionary design? | What to distinguish |
| --- | --- | --- |
| **Agile** | Collaboration, early feedback, frequent delivery, adaptation, and focus on technical quality. | Does not mandate a single design toolset. |
| **XP** | Simple design, TDD, pair programming, refactoring, CI, small releases. | Technical practices work together; not just "arbitrary structural edits." |
| **Scrum** | Product Goal/Sprint Goal, Sprint Review, DoD-compliant Increment, and Sprint Retrospective create learning cadence. | The Scrum Guide does not mandate a specific architecture style, TDD, or separate design review. |
| **Kanban** | Visualizes workflow, limits WIP, tracks item age/cycle time, removes waiting. | Flow metrics do not automatically prove good code design. |
| **Lean** | Considers value, opportunity cost, and whole-flow waste; encourages evidence-based improvement. | Avoid local optimization by skipping testing and quality. |

### 14.1. In Scrum: Upholding Goals and Quality

Suppose the Sprint Goal is **"learners return to the exact lesson in progress."** Developers can adjust the progress design and Sprint plan as they uncover new data, provided it does not endanger the Sprint Goal or reduce quality.

If business scope must be negotiated, the team collaborates with the Product Owner. An Increment is only complete when it meets the **Definition of Done**. You cannot invoke "evolutionary" to label unverified functionality as Done.

### 14.2. In Kanban: Design and Workflow Affect Each Other

A team might notice many stories getting blocked when changing an authorization module. Investigation reveals **scattered permission logic requiring simultaneous edits in multiple places**. Refactoring into a clear single owner can reduce integration wait times.

However, a flow improvement might come from coordination policies or test automation rather than architectural restructuring. **Observe root causes before picking a solution**.

### 14.3. In XP: Change Enabled by Technical Discipline

With solid tests, expressive code, and frequent integration, the team can revise design as they learn. Without these, "refactor tomorrow" easily turns into **accumulated cost of change**.

Still, **TDD does not eliminate the need for business analysis**. A technically accurate test can still verify the **wrong product rule** if the team misunderstood user needs.

## 15. Measuring Evolvability: Observe Outcomes, Not Abstraction Counts

A team might claim "the code was refactored 30 times," yet that does not prove they deliver a better product.

Useful indicators and evidence:

| Signal group | Question to answer | Caution when using |
| --- | --- | --- |
| **Change delivery time** | How long does a comparable business change take from start to usable software? | Separate effort from wait time, work type, and capacity. |
| **Regressions and incidents** | After changes, do permission/data bugs or operational incidents rise? | Do not treat "zero reported bugs" as proof if observability is lacking. |
| **Testability** | Can important rules be reproduced and checked easily? | High code coverage does not guarantee testing the right risks. |
| **Change blast radius** | How many places and modules must change for one rule? | Fewer edited files is not always better if it hides tight coupling elsewhere. |
| **Bottlenecks and rework** | Do items bounce back due to misunderstood rules or integration issues? | Distinguish valuable learning from errors caused by ignoring known requirements. |
| **Deployability/recoverability** | Can small slices be released, observed, and fixed safely? | Do not substitute deployment speed for quality. |
| **User outcomes** | Does the design help solve the right needs and adapt to feedback? | Outcomes can be influenced by many factors beyond code changes. |

### 15.1. An Illustrative Comparison

The team measures two periods of developing roughly comparable items:

| Illustrative signal | Before improvement | After experiment |
| --- | ---: | ---: |
| Median cycle time of similar PBIs | 12 calendar days | 8 calendar days |
| Critical access bugs found post-release in the period | 3 | 1 |
| Times access logic had to change across >3 modules | 4 | 1 |
| Rate of learners resuming the right unfinished lesson | Insufficiently measured | Measured across user segments |

These **hypothetical** numbers are signals to investigate, **not automatic proof that refactoring caused the improvement**. Item difficulty or team capability may have differed. Compare measurement boundaries and appropriate data, and track real outcomes.

### 15.2. Good Engineering Is Not Measured by Lines of Code

Shorter code can be harder to read and more dangerous. A multi-layered architecture may be needed for real risks, or it may introduce unused abstractions.

Evaluate using **understandability, verifiability, cost of change, safety, and delivered value**.

## 16. Common Pitfalls

### 16.1. "Evolutionary design means no upfront design is needed"

False. Design enough for the present and **assess hard-to-reverse risks early**. You cannot wait for a data breach to start thinking about authorization or backups.

**Remedy:** separate easily reversible decisions from safety/data/partner constraints and invest proportionately.

### 16.2. "YAGNI means no tests are needed"

False. Appropriate quality testing is an **enabler of evolvability**. YAGNI argues against building unrequested features, not against protecting requested behavior.

**Remedy:** write tests reflecting real risks and avoid brittle unnecessary tests.

### 16.3. "Whenever two snippets look alike, extract immediately"

False. Syntactic duplication does not always mean duplicated **business rules**. Merging early often creates abstractions with convoluted conditionals and muddled responsibilities.

**Remedy:** verify whether both places truly change for the same reason before consolidating.

### 16.4. "Refactoring means changing behavior to make things more convenient"

Terminologically false. Refactoring preserves observable behavior. If new rules are added, it is a **functional change** requiring corresponding acceptance criteria and tests.

**Remedy:** separate structural edits from behavior additions whenever feasible.

### 16.5. "Rewriting everything will be cleaner"

A rewrite can reproduce the same bugs or discard hidden domain knowledge. It also risks data conversion and external contracts.

**Remedy:** prefer incremental replacement when possible, with tests, migration paths, and bounded risk; only rewrite with clear justification and a solid plan.

### 16.6. "A green CI pipeline guarantees we can release"

CI only confirms the conditions that were tested. If critical permission checks are missing, a green pipeline can still ship security bugs.

**Remedy:** choose risk-appropriate tests, integration, observability, DoD, and release policies.

### 16.7. "Microservices always evolve more easily than a monolith"

Not true. Distribution adds contract, data, network failure, and operational costs. A **modular monolith** can be easier to change when the team is small and boundaries are still settling.

**Remedy:** analyze independent deployment needs, operational readiness, and data ownership before splitting.

### 16.8. "After shipping the first slice, we don't need to think about legacy data"

False. Once real users exist, existing data and old clients become part of the system. Changing schemas or APIs without compatibility plans can break the product.

**Remedy:** use verified transitions, observability, rollback or roll-forward paths, and contract lifecycle management.

### 16.9. "Every new piece of feedback requires changing the design immediately"

Not all feedback has enough evidence or value. A new request may conflict with the Product Goal, security policy, or other user segments' needs.

**Remedy:** ask about evidence sources, impact, priority, and verifiability; align with product ownership.

### 16.10. "Quality debt can be paid back next Sprint"

Deferring an internal improvement can be a documented trade-off, but **deliberately lowering DoD or releasing broken permissions/data** cannot be justified simply by planning to fix it later.

**Remedy:** distinguish managed technical debt from mandatory quality baselines; make risks transparent and keep the Increment usable.

## 17. Practical Exercises

### Exercise A — Classifying Decisions

A Java learning platform team faces these proposals:

1. Rename an internal method for business clarity.
2. Change a public API contract used by five partners.
3. Build a generic promotion engine even though the product only has free courses.
4. Add access control tests for unenrolled users.
5. Split the system into seven microservices immediately because "it will grow later."
6. Run a spike testing concurrent progress updates from two devices.
7. Migrate learning completion status data currently used in production.

**Prompt:** For each proposal, identify:

- Is this an **easy-to-reverse or hard-to-reverse** decision, and why?
- Is there clear evidence or only speculation?
- Should we **implement, experiment, defer, or design a transition**?
- What checks are needed to avoid breaking current behavior?

**Guidance:** (1) is typically easy to change; (2) and (7) require compatibility/migration; (3) and (5) risk overengineering; (4) is a necessary risk control; (6) reduces uncertainty before a hard decision.

### Exercise B — Distinguishing Behavior Additions from Refactoring

The team has a controller method directly checking `EnrollmentStatus.ACTIVE`. Classify:

| Change | Refactoring or behavior change? | Why? |
| --- | --- | --- |
| Extract permission logic into `LessonAccessPolicy`, keeping old results. | ... | ... |
| Allow trial learners to open introductory lessons without enrollment. | ... | ... |
| Rename variable `x` to `enrollment` without changing logic. | ... | ... |
| Deny access for cancelled enrollments due to an old bug that allowed entry. | ... | ... |
| Split a large class into two classes with clear responsibilities, with old tests still passing. | ... | ... |

**Hint:** 1, 3, and 5 are generally refactoring if behavior is preserved; 2 is a new feature; 4 is **fixing buggy behavior**. One change can involve multiple work types, so verify step by step.

### Exercise C — Designing the First Slice and Extending by Evidence

Product Goal: **"Learners can enroll and start learning safely."**

**Step one:** only free courses exist, requiring `ACTIVE` enrollment for the right account and course. Sketch the minimal model and define at least **four tests** covering access permissions.

**Step two:** evidence shows the product needs paid courses. Please:

1. Write acceptance criteria for free and paid courses.
2. Identify where permission rules belong in Java.
3. Distinguish trusted authentication and payment confirmation data from user-supplied parameters.
4. Propose the smallest change, avoiding an overly generic policy engine.
5. State how to verify **old behavior has not regressed**.

**Step three:** add time-limited trials. When would you consider a new abstraction, and how would you know current branching has genuinely become hard to maintain?

### Exercise D — Progress Data Migration

The old system has `completed: boolean`; the new version requires `NOT_STARTED`, `IN_PROGRESS`, `COMPLETED`.

Explain:

1. Why `completed=false` is insufficient to infer the new states.
2. What additional data or policy is needed to convert records.
3. Describe each step of **expand–migrate–contract**.
4. How to support old clients still reading the `completed` field.
5. What tests are needed for correctness, compatibility, and recovery.
6. When there is sufficient basis to drop the old field.

**Guidance:** never fabricate nonexistent learner history. You need confirmed conversion rules, a compatibility phase, reconciliation, and real user observation.

### Exercise E — Choosing Between Refactoring and Rewriting

A learning progress module has 3,000 lines, duplicated logic, and external API dependencies. The team proposes rewriting the whole thing in one Sprint.

Discuss:

- What actually makes the module hard to change: size, tight coupling, data, tests, or decision authority?
- Which **characterization tests** can be created first?
- Which boundaries allow incremental extraction?
- When might a full rewrite be more reasonable than incremental replacement?
- How should errors, transition duration, and recovery plans be monitored?

**Guidance:** avoid concluding solely from line counts. Look at risks, new requirements, team capability, and the cost of each option.

### Exercise F — Using Outcomes to Evaluate Improvements

The team consolidates permission rules into one module and adds automated tests. After a few Sprints:

- Cycle time for similar items drops from 12 to 8 calendar days.
- Edits to the same rule across multiple places decrease.
- One severe permission bug still slips out.
- The Product Owner reports that the rate of learners returning to unfinished lessons has not clearly improved.

Answer:

1. Which signal suggests **adaptability** may have improved?
2. Is there enough basis to conclude refactoring **caused** the cycle time change?
3. What gap in verification, DoD, or operations does the permission bug reveal?
4. What might the unchanged outcome suggest about the **product value hypothesis**?
5. What next step should the team try and what data is needed to verify it?

**Guidance:** evaluate from multiple angles; do not treat one positive metric as complete proof of quality and value.

### Self-Assessment Checklist

| Question | Sign of solid understanding |
| --- | --- |
| Does evolutionary design mean no upfront design? | Answered no; still designs for risk, only avoiding excessive speculation. |
| Can you distinguish refactoring from adding features? | Refactoring preserves observable behavior; features/bug fixes intentionally alter behavior. |
| Do you know when to abstract? | Based on evidenced variation points, not merely two similar code snippets. |
| Are testing and quality protected? | Selects risk-appropriate checks; never sacrifices DoD or data integrity. |
| Do you evaluate decision reversibility? | Distinguishes internal class names from public APIs/data and security controls. |
| Do you know how to evolve APIs/schemas? | Describes compatibility, migration, reconciliation, and deprecation phases. |
| Is it connected to Agile? | Design evolves with user and technical knowledge to produce usable Increments. |
| Do you use data to evaluate? | Looks at flow, defects, cost of change, and outcomes, not just refactor counts. |

## 18. Summary

- **Evolutionary design** is designing and improving software structure **as understanding grows**, through small changes backed by reliable feedback.
- **Good enough design today** can be a reasonable foundation for tomorrow; avoid both extremes: building unconfirmed future capabilities and uncontrolled patching.
- **YAGNI, simple design, and refactoring** make sense when anchored in real requirements and risks—not as excuses to skip testing or avoid preparing for hard-to-reverse decisions.
- **Testing, CI, coordination, and safe releases** lower the cost of change; a green pipeline only proves what was checked, not that all risks are handled.
- **Refactoring preserves behavior**, whereas adding features or fixing bugs is an intentional behavior change that must be clarified and verified.
- **APIs, data, and external contracts** require evolutionary paths with compatibility and reconciliation; they cannot be edited freely like internal variable names.
- **Vertical value slices, Product Discovery, Sprint Review, and operational data** help choose the right things to change, rather than making the architecture increasingly ornate.
- **Scrum, Kanban, XP, and Lean** can support this process from complementary angles: goals and empiricism, workflow management, technical discipline, and whole-system value.
- **The outcome to measure** is the ability to deliver valuable changes **more safely, more easily, and with earlier feedback**—not class counts, microservice counts, or code renames.

A useful question when reviewing a design is:

> **"Given current evidence, is this the simplest structure safe enough to meet the need, while allowing us to learn and pivot at an acceptable cost?"**

## References

- [Manifesto for Agile Software Development](https://agilemanifesto.org/) and [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — Agile values, frequent software delivery, technical excellence, and adaptability.
- Kent Beck, *Extreme Programming Explained: Embrace Change* (1999), Addison-Wesley; Kent Beck and Cynthia Andres, 2nd edition (2004) — XP, simple design, feedback, and techniques for safe change.
- Martin Fowler, [Refactoring](https://refactoring.com/) — principles and techniques for improving internal design without changing observable behavior.
- Martin Fowler, [Evolutionary Database Design](https://martinfowler.com/articles/evodb.html) — evolving schemas alongside testing, integration, and controlled transitions.
- Neal Ford, Rebecca Parsons, and Patrick Kua, *Building Evolutionary Architectures* (2017), O'Reilly — evolutionary architecture thinking and architectural fitness functions.
- Martin Fowler, [Strangler Fig Application](https://martinfowler.com/bliki/StranglerFigApplication.html) — strategy for incrementally replacing parts of a legacy system rather than rewriting all at once.
- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — Product Goal, Sprint Goal, Increment, and Definition of Done.
- [The Kanban Guide](https://kanbanguides.org/the-kanban-guide/) — workflow management, WIP, cycle time, and improvement.
- [Cucumber — Gherkin Reference](https://cucumber.io/docs/gherkin/reference/) — describing behavior examples with Given–When–Then.
