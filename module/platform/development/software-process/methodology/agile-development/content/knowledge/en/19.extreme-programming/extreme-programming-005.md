# Simple Design Based on Currently Understood Needs

## Learning Objectives

After this lesson, you can:

1. Explain the meaning of **Simple Design** in **Extreme Programming (XP)**: building the simplest solution that **meets currently understood requirements and mandatory quality constraints**.
2. Distinguish **simple** from **sloppy**, and distinguish the **YAGNI** principle from ignoring risks that must be addressed immediately.
3. Apply the four rules of simple design commonly expressed in XP thinking: passes tests, reveals intention, avoids knowledge duplication, and keeps no unnecessary elements.
4. Combine **test-first/TDD, refactoring, continuous integration, and early feedback** to evolve code structure as requirements become clearer.
5. Make sound decisions when weighing abstractions, interfaces, frameworks, performance tuning, future architecture, and hard-to-reverse dependencies.
6. Build a valuable feature slice designed simply enough to verify while preserving data safety, security, and operability.

## 1. The Problem: Designing Too Much Before Knowing What Is Actually Needed

Suppose a team building an online learning platform receives a user story:

> **As a** signed-in learner, **I want** to reopen my latest valid lesson **so that** I do not have to search for where I stopped.

One approach is spending weeks designing a generic **Learning Progress Orchestration Platform** for every content type, multiple storage providers, offline sync, AI lesson recommendations, and dozens of conflict-resolution policies. Those capabilities might be useful someday, yet **no evidence exists** that they are needed for the current story.

Another approach is asking:

- For the slice about to ship, **which behaviors** must truly be right?
- What do existing data, APIs, and access permissions allow?
- What is **already clear**, and what is merely an **assumption**?
- Are there quality or architectural risks **hard to fix later** that should be handled now?
- What is the **smallest, clearest, most verifiable and changeable** design meeting those conditions?

That is the spirit of **Simple Design** in XP: **do well enough for today while keeping the ability to change for tomorrow**.

> Simple design does not mean writing the fewest lines of code at all costs. It means not adding extra structure, behavior, and complexity **without a real reason**, while still meeting known needs and quality.

Done right, the team delivers a usable Increment, gets early feedback, and grows the system from what it learns. Done wrong as "just hack it for now," the team piles up bugs, rigid coupling, and technical debt.

## 2. Where Simple Design Fits in Extreme Programming

**Extreme Programming (XP)** is an Agile approach emphasizing fast feedback and engineering practices that make software safe to change. XP is commonly associated with the values **communication, simplicity, feedback, courage, and respect**.

Simple Design does not work in isolation:

| XP Practice | How Does It Support Simple Design? | Illustrative Situation |
|---|---|---|
| **Small releases / incremental delivery** | Ships small slices to validate assumptions early, avoiding designing for unused options. | First open latest lesson while online, before solving full offline mode. |
| **Test-Driven Development (TDD)** | Starts from expected behavior, writes only code needed to pass tests, then refactors. | Write tests for the rule "pick latest lesson still having access." |
| **Refactoring** | Improves structure without intentionally changing observable behavior. | Extract permission filtering into a clear helper once tests guard it. |
| **Continuous Integration (CI)** | Catches mismatches when small changes are integrated frequently. | Every change to progress flow runs related tests. |
| **Pair programming** | Two people examine assumptions, naming, edge cases, and design together. | One suggests a new interface; the other asks if any real variant needs it. |
| **Collective code ownership** | Team shares responsibility for improving code, reducing "only one person dares edit" barriers. | Someone spotting duplicated rules can safely refactor alongside tests. |
| **Customer collaboration and feedback** | Clarifies what users actually need, avoiding engineering for personal preference. | Product Owner confirms "latest" means latest valid recorded progress. |
| **Sustainable pace** | Prevents rushed hacks without tests caused by chronic overwork. | Maintains steady rhythm of refactoring, testing, and incremental delivery. |

These practices reinforce each other. Merely repeating "YAGNI" without tests, frequent integration, and space to refactor makes changing direction expensive.

### Relationship with Scrum and Kanban

- **Scrum** focuses the team on Product Goal, Sprint Goal, and an Increment meeting Definition of Done. Simple Design helps Developers produce a fitting Increment without carrying unneeded structure.
- **Kanban** makes WIP, wait time, cycle time, and recurring defects visible. Simple design, good tests, and small changes can reduce review/integration time, though impact should be measured rather than assumed.
- **XP** supplies engineering and collaborative practices for changing software reliably.

You do not have to use Scrum, Kanban, and XP simultaneously. What matters is choosing mechanisms suited to the work type, feedback style, and risk level.

## 3. What Does "Understood Needs" Mean?

"Understood" **does not mean** every future requirement has been specified. It means the team has enough confirmed basis **to make design decisions for the current slice**.

For example, with "Resume Learning":

| Level of Understanding | Content | Appropriate Action |
|---|---|---|
| **Confirmed** | Learners see only their own account's progress and open only permitted content. | Design and test authorization immediately. |
| **Confirmed** | First slice needs the **latest lesson**, not per-second video timestamps. | Focus on lesson identity; defer building a playback-time sync engine. |
| **Assumption to verify** | Existing API returns progress records in stable order. | Run a contract/integration test or short spike. |
| **Open business question** | If two records share the exact same confirmation timestamp, which wins? | Bring examples so the Product Owner or authority locks the rule. |
| **Distant idea** | Offline viewing across devices, syncing notes and videos. | Keep in backlog/discovery; do not turn into a mandatory framework for slice one. |
| **Known constraint** | Changes must not leak data or corrupt existing progress. | Build into design, tests, and applicable Definition of Done. |

### Needs Are Not Just Features

What is known also includes **non-functional requirements**:

- Access control, personal data protection, auditability.
- Consistency when writing data or handling retried requests.
- Performance limits for target devices, user counts, and verified load.
- Accessibility for users needing assistive support.
- Recovery from failed deployments and safe data migrations.
- Contractual, compliance, or partner API obligations.

These cannot be omitted from design merely because they "do not appear in a one-sentence user story." **Simplicity means meeting what actually needs to be met**, not only the happy path.

## 4. Where Does Simple Design Differ from Sloppy Design?

| Intentional Simple Design | Sloppy or Careless Design |
|---|---|
| Meets **confirmed** requirements and constraints. | Solves only one happy example and skips vital edge cases. |
| Backed by tests and evidence that needed behaviors work. | "I clicked through manually and it worked," skipping regressions. |
| Small structure, clear names, easy to understand and change. | Crams multiple rules into one cryptic function to save lines. |
| Avoids creating abstractions with no real users. | Refuses to split even when two independent responsibilities make edits painful. |
| Protects data, authorization, and essential quality from the start. | Defers access control or data checks until "next Sprint." |
| Evolves through small changes and safe refactoring. | Piles patches on top without ever paying down design issues. |
| Records assumptions, risks, and review checkpoints. | Nobody knows why code was written that way. |

A **very short class with tangled conditions, vague variable names, and zero tests** is not truly simple. Conversely, a component adding authorization checks, logging, and tests may be longer yet still be the **simplest design meeting real quality**.

## 5. YAGNI: If You Don't Need It Yet, Don't Build It

**YAGNI** stands for **You Aren't Gonna Need It**: do not implement capabilities solely because you think **someday they might be needed**. In XP, this prevents premature investment in error-prone guesses.

### Example of Premature Overengineering

The current story only needs opening the latest lesson. A proposed architecture includes:

~~~text
LearningProgressEngine
  +-- ProgressProviderFactory
  +-- MultiCloudProgressStrategyRegistry
  +-- OfflineConflictPolicyPlugin
  +-- VideoSecondLevelSyncAdapter
  +-- FutureContentTypeResolver
  +-- ProgressWorkflowDSL
  +-- ResumeRecommendationOptimizer
~~~

Without real requirements for multiple providers, content types, or offline sync, these classes increase:

- Concepts developers and testers must understand.
- Branches, configurations, and cases needing tests.
- Integration and debugging costs.
- Risk of choosing the wrong abstraction before real variants appear.
- Cost of maintaining internal APIs purely for a prediction.

A simpler design might be:

~~~text
ResumeController
  -> ResumeService
       -> Existing ProgressRepository
       -> Check course access via existing service
       -> Select latest valid progress
~~~

**This is also just an illustrative sketch.** If a suitable service already exists, do not add three new wrapper classes. If confirmed transaction or complex integration constraints exist, represent them in the design.

### YAGNI Does Not Mean...

- Skipping security or authorization design because "there is no UI requirement yet."
- Skipping tests or dropping Definition of Done to code faster.
- Delaying a known hard-to-reverse migration change.
- Rejecting all abstractions, interfaces, or optimizations when real need and evidence exist.
- Failing to record key open questions and assumptions.
- Always picking today's fastest hack regardless of total cost of change.

### Decision Question

Before adding a "future-proofing" component, ask:

> "**Right now**, is there any confirmed behavior, risk, or decision forcing us to need this component? If not, what does adding it later cost, and is changing it later truly hard?"

If adding it later is cheap, reversible, and adds zero current value, YAGNI usually favors **waiting**. If a decision involves data encryption, partner contracts, or hard-to-migrate schemas, early investigation may make sense.

## 6. Four Rules of Simple Design as a Review Tool

A familiar expression of the **four rules of simple design** in XP tradition is:

1. **Necessary tests pass** (*passes tests*).
2. **Code clearly reveals intention** (*reveals intention*).
3. **No unnecessary duplication** (*no duplication*).
4. **No more elements than necessary** (*fewest elements*).

Wording and ordering vary across books and teams; these are **thinking heuristics**, not a precise scoring algorithm.

### 6.1. Passes Tests: Right Behavior First

The team maintains tests reflecting critical behaviors and risks. Passing tests give **bounded evidence** that tested parts meet expectations—they do not prove the system has zero bugs.

For "Resume Learning," cases to consider include:

- One valid lesson: opens the right lesson.
- Multiple lessons: picks the latest valid one per agreed rules.
- Lesson belonging to another account: must not leak data.
- Expired course access: must not open restricted content.
- No data: displays appropriate state.
- Service failure or conflicting data: handles per confirmed policy.

### 6.2. Reveals Intention: Names and Structure Explain "Why"

Compare:

~~~java
// Hard to understand: names hide the rule
boolean ok(Progress p, String a, Set<String> s) {
    return p.accountId().equals(a) && s.contains(p.courseId());
}
~~~

With:

~~~java
// Clearer meaning in the progress-filtering context
boolean belongsToCurrentAccountAndAccessibleCourse(
        Progress progress,
        String currentAccountId,
        Set<String> accessibleCourseIds) {
    return progress.accountId().equals(currentAccountId)
            && accessibleCourseIds.contains(progress.courseId());
}
~~~

Not every expression needs a long method like that; sometimes a well-named predicate, type, or tiny helper suffices. The goal is letting readers grasp the **business rule** without tracing through a chain of classes.

### 6.3. No Duplication: Eliminate Duplicated Knowledge

Two syntactically similar code blocks do not necessarily hold **the same rule**. For instance, two screens might have similar-looking validation under two distinct business policies: merging them prematurely into one generic function creates **wrong coupling**.

Conversely, if three places enforce the exact same rule **"only the signed-in account views its own progress,"** consider placing that policy in an authoritative spot and reusing it properly instead of copy-pasting three expressions that can drift apart.

**Avoid both extremes:**

- Duplicating mandatory rules so places behave inconsistently.
- Prematurely abstracting merely because two snippets look alike syntactically.

### 6.4. Fewest Elements: Do Not Add Unneeded Concepts

There is no reason to create a **ProviderFactory**, **StrategyRegistry**, and **AbstractResumeManager** for a single fixed data source if doing so brings no current benefit.

Yet an interface can make sense when:

- There are **two real implementations** needing selection or verification.
- A contract between two systems/teams already exists, needing a stable boundary.
- A confirmed testing or external-dependency substitution need exists.
- An architectural boundary genuinely shields a vital module from external volatility.

The rule is **fewest necessary elements**, not "fewest possible classes." Stuffing everything into a God Class cuts class count while raising real complexity.

## 7. Simple Design Workflow Starting from a User Story

A workflow usable for each slice:

1. **Understand user outcome:** Who needs what, and why?
2. **Clarify with examples:** Success path, boundaries, empty data, critical errors.
3. **Separate certainty from assumptions:** APIs, data, permissions, consistency, dependencies.
4. **Identify quality constraints:** Security, evidence-backed performance, DoD, ops, rollback capability.
5. **Choose the smallest sufficient design:** Reuse existing components; skip unrequested future options.
6. **Write tests and implement behavior bit by bit:** Use TDD where suitable; integrate frequently.
7. **Refactor while tests guard behavior:** Improve names, separate responsibilities, eliminate knowledge duplication.
8. **Deliver Increment and gather feedback:** Check if users achieve the outcome; update backlog.
9. **Evolve design when new needs arise:** Never cling to old structure at all costs.

~~~mermaid
flowchart TD
    A["User story + desired outcome"] --> B["Examples + acceptance criteria"]
    B --> C["Check risks, constraints, and assumptions"]
    C --> D{"Enough clarity to design slice?"}
    D -- "Not yet" --> E["Discuss or run timeboxed spike"]
    E --> C
    D -- "Yes" --> F["Smallest design meeting current needs"]
    F --> G["Test-first / small code / refactor"]
    G --> H["CI + integration checks + DoD"]
    H --> I{"Meets needs and quality?"}
    I -- "Not yet" --> G
    I -- "Yes" --> J["Increment + feedback"]
    J --> K["New confirmed need"]
    K --> B
~~~

This is a **practical cycle**, not an XP rule mandating separate meetings or docs for every arrow. For small bugs with clear behavior, the loop runs fast; for sensitive data or partner contracts, extra evidence and controls apply.

## 8. End-to-End Example: Picking the Latest Lesson with Simple Design

### 8.1. Locking the First Scope

Story:

> **As a** signed-in learner, **I want** to open the latest valid lesson **so that** I can resume without manually searching.

Suppose the Product Owner and team confirm rules **for this learning example**:

1. Count only progress belonging to the signed-in account.
2. Count only lessons from courses the account **currently has access to**.
3. Pick the record with the **most recent** server-confirmed save timestamp among valid records.
4. If no valid record exists, return **no lesson to resume**.
5. If two records share the same timestamp, the tie-breaker rule is **not yet decided**; raise examples and clarify before shipping that edge case.

In a real product, authentication and course access must be enforced at an **authoritative boundary**; the selection code below illustrates only one piece of business logic and cannot replace service-level security.

### 8.2. Understandable Design Before Generalizing

We can model a progress record and a selector:

~~~java
import java.time.Instant;
import java.util.Comparator;
import java.util.List;
import java.util.Optional;
import java.util.Set;

record Progress(
        String accountId,
        String courseId,
        String lessonId,
        Instant savedAt) {
}

final class ResumeSelector {
    Optional<Progress> latestAccessible(
            String currentAccountId,
            Set<String> accessibleCourseIds,
            List<Progress> progressRecords) {

        return progressRecords.stream()
                .filter(p -> p.accountId().equals(currentAccountId))
                .filter(p -> accessibleCourseIds.contains(p.courseId()))
                .max(Comparator.comparing(Progress::savedAt));
    }
}
~~~

**Why is this a simple starting point?**

- Current behavior reads concisely: filter by account owner, filter by access, pick latest timestamp.
- No **StrategyFactory**, **PolicyRegistry**, or unneeded offline scaffolding.
- Returns **Optional** to represent having no eligible record.
- Pure logic can be unit-tested without booting the entire application.

**Limitations that must be stated clearly:**

- **currentAccountId** must come from server-side authentication context, never trusting an arbitrary client-supplied account parameter.
- **accessibleCourseIds** must be supplied by an authoritative permission source and checked at the right moment; this logic alone does not protect endpoints from unauthorized queries.
- The example assumes non-null fields and normalized data. Invalid data requires explicit handling policy.
- If two records share the exact **savedAt**, **max** with this comparator does not enforce an explicit business tie-breaker; add one once confirmed.
- At large data scale, filtering/querying may need to happen in the storage layer to avoid loading all progress into memory; that is an **evidence-based load and architectural decision**.

What matters is not claiming this code sample is "optimal," but that **every structure has a reason grounded in known needs**.

### 8.3. Testing Core Behaviors

JUnit 5 example, assuming **Progress** and **ResumeSelector** have suitable package/visibility access:

~~~java
import org.junit.jupiter.api.Test;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.Set;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ResumeSelectorTest {
    private final ResumeSelector selector = new ResumeSelector();

    @Test
    void choosesLatestAccessibleProgressForCurrentAccount() {
        var older = new Progress(
                "A", "X", "lesson-2", Instant.parse("2026-01-01T09:00:00Z"));
        var newer = new Progress(
                "A", "X", "lesson-4", Instant.parse("2026-01-01T10:00:00Z"));
        var otherAccount = new Progress(
                "B", "X", "lesson-9", Instant.parse("2026-01-01T11:00:00Z"));

        assertEquals(
                Optional.of(newer),
                selector.latestAccessible(
                        "A", Set.of("X"),
                        List.of(older, newer, otherAccount)));
    }

    @Test
    void excludesCoursesWithoutCurrentAccess() {
        var accessible = new Progress(
                "A", "X", "lesson-2", Instant.parse("2026-01-01T09:00:00Z"));
        var restricted = new Progress(
                "A", "Y", "lesson-9", Instant.parse("2026-01-01T11:00:00Z"));

        assertEquals(
                Optional.of(accessible),
                selector.latestAccessible(
                        "A", Set.of("X"), List.of(accessible, restricted)));
    }

    @Test
    void returnsEmptyWhenNoProgressIsEligible() {
        assertEquals(
                Optional.empty(),
                selector.latestAccessible("A", Set.of("X"), List.of()));
    }
}
~~~

Three tests verify **part** of behavior, not whole-product quality. API, session, server-side authorization, storage error, performance, and real integration tests are still needed per risk and Definition of Done.

### 8.4. Why Not Create an Interface Yet?

If there is currently one selection approach and one data source, there is no compelling reason to create:

~~~text
IResumeSelector
  -> AbstractResumeSelector
      -> DefaultResumeSelector
          -> ProgressPolicyFactory
~~~

A clear **ResumeSelector** class can suffice. Only when real needs arrive—like "recommend unstarted lessons" or "multi-device version sync"—does the team evaluate **points of variation** and where an abstraction belongs.

### 8.5. Do Not Cling Rigidly to the Initial Simple Design

If user trials later confirm:

- Video lessons need playback position synced.
- PDFs only need last-read page recorded.
- Progress updates arrive from two devices and require versioning.

Then **real domain differences** exist. The team can separate confirmed policies, introduce meaningful classes or interfaces, and refactor protected by tests guarding old behavior. YAGNI **is not a ban on evolving architecture**.

## 9. TDD Drives Design from Behavior Instead of Speculation

**Test-Driven Development (TDD)** is commonly practiced via the cycle:

1. **Red:** Write a small test for desired behavior; see it fail because the behavior does not exist yet.
2. **Green:** Write minimal **accurate and sufficient** code to pass the test.
3. **Refactor:** Improve structure while keeping behavior intact; re-run tests.

~~~mermaid
flowchart LR
    R["RED: one small behavior test fails"] --> G["GREEN: simple code to pass test"]
    G --> F["REFACTOR: clarify, remove duplication, keep behavior"]
    F --> N["Verify and pick next example"]
    N --> R
~~~

### Step-by-Step Example

For **ResumeSelector**:

**Cycle 1:** Test "returns empty when there is no progress." Code might simply return **Optional.empty()**. That is the first tiny behavior, not yet the full requirement.

**Cycle 2:** Test "returns the single valid record." Add basic filtering logic.

**Cycle 3:** Test "given two valid records at different times, picks the newer one." Add **savedAt** comparison.

**Cycle 4:** Test "newer record from account B does not affect A." Add account filter.

**Cycle 5:** Test "expired-access course is excluded." Add access condition.

**Cycle 6:** Refactor method names, group predicates cleanly, eliminate duplication, re-run tests.

This is an illustrative sequence. In real projects, test ordering should reflect risk; rules like **never leaking another account's data** deserve early verification, not waiting until Sprint end.

### TDD Does Not Mean "Unit Tests Are All We Need"

TDD improves the design of a slice of logic, yet:

- Does not automatically confirm user needs are right.
- Does not automatically verify API-layer authorization or data policies.
- Does not prove performance under heavy load.
- Does not replace integration, exploratory, usability, or security testing.

Therefore, pair TDD with **acceptance criteria, DoD, and feedback from real Increments**.

## 10. Refactoring: Improving Structure When Evidence Warrants

**Refactoring** is changing internal code structure without **intentionally changing observable behavior**. It is essential to keep simple design from turning into an accumulation of patches.

### When to Refactor?

- A method or variable name no longer expresses true business meaning.
- Two places carry **the same rule** and start drifting apart.
- One method carries multiple independent responsibilities.
- Deeply nested branches make testing hard.
- External dependencies make code hard to alter or verify.
- Adding a real requirement reveals the current structure is unclear.

### How to Refactor Safely

1. Ensure you understand **current behavior**; add characterization tests if legacy code lacks coverage.
2. Pick one small step such as **rename**, **extract method**, or separating responsibilities.
3. Run related tests and appropriate integration checks after the change.
4. Keep commits small, review intent clearly, and integrate early.
5. If a business behavior change is spotted, **separate it from pure refactoring** and confirm requirements.

### Examples Distinguishing Refactoring from Behavioral Change

| Operation | Pure Refactoring? | Explanation |
|---|---|---|
| Rename **getLatest** to **latestAccessible** and update callers; behavior unchanged | Potentially yes | Improves intention clarity. |
| Extract permission filter into a shared helper using the exact same policy | Potentially yes | Needs tests proving behavior stays identical. |
| Change rule from "latest by savedAt" to "highest lessonId" | No | Alters lesson-selection rule. |
| Add version-based sync conflict resolution | Not pure | Introduces new business behavior/conditions. |
| Remove access check to make code shorter | No and unsafe | Changes behavior and raises data-leak risk. |

### Continuous Refactoring Does Not Mean Rewriting Everything

Teams must weigh cost and risk. Slightly verbose yet stable code may stay untouched if it impedes nothing; conversely, duplicated authorization logic prone to severe bugs deserves early cleanup.

## 11. "Simplest" Is Not "Fewest Lines of Code"

Newcomers to XP sometimes compress all logic into a one-liner or one giant class. That optimizes **character count**, not understandability or changeability.

### Example of Short but Hard-to-Maintain Code

~~~java
return all.stream().filter(p -> p.accountId().equals(a) &&
        c.contains(p.courseId()) && p.savedAt() != null)
        .max(Comparator.comparing(Progress::savedAt));
~~~

This looks compact yet packs multiple rules into one expression, and some conditions may require distinct error handling. When requirements and tests are still evolving, terseness adds zero correctness.

As logic grows, the team can extract a **well-named business method or policy object** for confirmed rules—without jumping straight to a full Rule Engine.

### Mindset for Evaluating Structure

Ask:

1. Can someone else understand behavior without decoding variable names?
2. Must edits happen in multiple places because one rule was copy-pasted?
3. Do classes/interfaces merely forward calls without guarding a boundary or expressing a real role?
4. Does changing one currently known requirement touch dozens of files?
5. Can the team unit-test logic independently and verify the integrated system?

Simplicity means **low cognitive load and few unneeded dependencies** while behavior stays accurate—not shortest code.

## 12. Deciding When an Abstraction Is Needed

**Abstraction** helps when capturing a shared meaning or a confirmed boundary of change. It becomes pure overhead when built solely on speculation.

### Case 1 — Only One Real Implementation

The team uses an existing **ProgressRepository** and one selection policy. If current design is clear, adding **ProgressRepositoryProviderFactory** and **SelectorStrategyFactory** adds little value.

**Preferred direction:** Use existing parts, name clearly, maintain tests.

### Case 2 — Two Real Sources Must Be Supported

The product must read progress from both a legacy system and a new system during migration. This is a real need with clear conditions.

**Consider** an interface defining unified progress reading with two adapters. Design data conversion, contract tests, and rollback strategies—do not just add an interface for architectural aesthetics.

### Case 3 — Two Rules Look Similar Yet Mean Different Things

One rule picks **most recently viewed lesson**; another picks **recommended next lesson**. Both filter and sort records, yet serve different goals.

**Avoid** rushing them into a "GenericProgressSelectionEngine" with 20 optional flags. Keep two clearly named methods until genuinely shared domain knowledge emerges.

### Case 4 — Hard-to-Reverse Architectural Boundary

If the app will handle personal data across distinct organizations, **confirmed** access boundaries, auditing, and tenant isolation are mandatory. An adapter or service boundary here can be **immediately necessary design**, not overengineering.

### Quick Decision Table

| Question | Leans Toward Keeping Simple | Leans Toward Purposeful Abstraction |
|---|---|---|
| Are multiple real variants present? | Only one case; variants are still ideas | At least two confirmed variants needing policy selection |
| Do variants share **business meaning**? | Only syntactic similarity; different goals | Same behavioral contract |
| Do protective tests exist before splitting? | Not yet; specify and verify behavior first | Meaningful tests cover contract and variants |
| Is the boundary hard to change later? | Easy to add when demand arrives | High-risk data, external systems, obligations, or migrations |
| Is current benefit concrete? | Only "for future extensibility" | Cuts coupling, improves testing, or meets an active need |

## 13. Simple Design and Hard-to-Reverse Architectural Choices

YAGNI shines for **easily reversible decisions**, yet warrants care when choices carry long-term impact on data, operations, or inter-system contracts.

### Decision Classification

| Decision | Typical Reversibility | Approach |
|---|---|---|
| Renaming a method or splitting an internal tested module | Relatively easy | Keep simple; refactor when needed. |
| Picking button placement via a UI experiment | Usually easy | Build a small slice and gather fast feedback. |
| Changing storage technology for critical data | Potentially hard and costly | Investigate migration, backups, rollback, and risks early. |
| Publishing a public API to many partners | Hard to change due to external consumers | Clarify contracts, compatibility, and versioning. |
| Choosing authorization model or sensitive-data storage | High risk | Bake security, compliance, and tests into design from the start. |
| Extracting all logic into a future library with zero consumers | Often deferrable | Apply YAGNI; wait for real consumers and variation points. |

### Decision Thinking Diagram

~~~mermaid
flowchart TD
    A["Proposal to add new layer/type/capability"] --> B{"Confirmed need or constraint exists?"}
    B -- "Yes" --> C["Pick smallest design meeting that condition"]
    B -- "No" --> D{"If deferred, is changing later hard to reverse or risky?"}
    D -- "No" --> E["Defer, log assumption, keep design lean"]
    D -- "Yes" --> F["Explore risks and evidence before deciding"]
    F --> C
    C --> G["Test, integrate, inspect quality and feedback"]
    E --> G
~~~

Not every choice falls cleanly into "yes/no." Under high uncertainty, a **timeboxed spike** or safe prototype beats opinion debates.

## 14. Simple Design Tied to Quality Controls

Some teams confuse "simple" with "skipping process and tests." In real products, necessary controls keep design changeable without creating unmanageable risk.

### 14.1. Security and Authorization

For learning progress:

- Account identity must come from an **authoritative authentication mechanism**.
- Authorization must never rely solely on hiding a UI button.
- Queries must prevent leaking data across accounts or tenants.
- Account-switching on a shared device must also be verified.

**Simplicity** means having a clear permission policy and trustworthy tests—not omitting them from slice one.

### 14.2. Data Integrity and Retried Requests

When a user story actually writes progress or syncs state, ask:

- If a request retries due to network loss, does it cause duplicate writes?
- If two devices update simultaneously, how are conflicts resolved?
- Does "Saved" mean server-confirmed or only sitting in client memory?
- Is there recovery after a failed write?

You need not build a conflict engine for every future scenario, yet **never pretend data is safe** if current flows risk corrupting writes.

### 14.3. Performance and Scalability

**Not optimizing prematurely** differs from **ignoring known performance realities**. Filtering a progress list in memory works for a small example; with millions of rows, measure load and design storage queries, indexes, or pagination accordingly.

Do not invent arbitrary thresholds like "every API under 50 ms" without requirements, measurement methods, and baselines. Yet when SLOs, contracts, or usability needs are confirmed, address them right in design and testing.

### 14.4. Operability and Safe Change

Even a small solution deserves sound operational hygiene:

- Enough error signals to diagnose issues without logging sensitive data against policy.
- Deployment or rollback paths matched to risk.
- Key integration and regression tests running on change.
- Updated docs/contracts whenever external boundaries shift.

**Definition of Done** in Scrum or the team's quality policy sets the practical bar. Never invoke simplicity as an excuse to mark unsafe software Done.

## 15. Follow-Up Example: When a Real New Requirement Arrives

After the "Resume Learning" slice goes live, the team gets new feedback:

> "Learners on phones want to resume at the exact **video timestamp** where they paused, even when they watched on a laptop."

### 15.1. Do Not Rush to Expand the Entire Architecture

First ask:

- Which content types have playback positions: video, podcasts, readings?
- Which devices fall inside priority scope?
- How are timestamps confirmed, and what precision is needed?
- When two devices update simultaneously, what do users expect?
- What copyright and data requirements are known?

The first slice might support only **video across two confirmed device types**, without offline mode or every content format yet.

### 15.2. Evolving When Real Variants Appear

Initially, **ResumeSelector** picked a **lesson**. The new request needs a policy for **position within a video**. The team can:

1. Add tests for confirmed video playback position.
2. Verify the video player's API contract.
3. Build minimal position storage and retrieval logic.
4. Keep non-video lessons working intact.
5. Once two genuinely distinct flows exist, consider separating policies by **progress type** rather than cramming endless conditionals into one method.

If over several changes three **real** implementations emerge sharing one contract, that provides concrete evidence for an appropriate abstraction.

### 15.3. The Principle of "Reworking at the Right Time"

Never cling to an old design merely because "we chose simple." Simple design based on known needs **must evolve** as needs change. Tests and refactoring enable controlled evolution so technical debt never ossifies into code nobody dares touch.

## 16. Cost Discussion: Design Upfront or Pay Later?

There is no rule that **all upfront design is waste** or **all deferral is cheap**. Decisions should weigh likelihood of use, consequence of being wrong, and ease of change.

### A Qualitative Thinking Matrix

| Future Need | Cost of Changing Later | Usually Sensible Approach |
|---|---|---|
| Unconfirmed | Easy to add later, low data impact | **YAGNI:** do not implement yet; record assumption. |
| Confirmed | Easy to change | Build small slice at the right moment; skip generic frameworks. |
| Uncertain yet high-consequence if wrong | Hard to reverse | **Explore early:** spike, verify, prepare safeguards; need not build everything. |
| Contractually/compliance mandatory | Hard or costly to change | Design and test constraints from the start. |

### Two Opposite Extremes

**Over-designed:** Building **OfflineConflictResolutionStrategyFactory** before any offline users exist, merely for an "elegant" architecture.

**Under-designed:** Letting every progress request trust a **client-supplied accountId** and planning authorization for next Sprint. That is a security flaw, not YAGNI.

**Balanced:** Build only the latest-lesson flow while verifying authoritative identity and permissions, testing key cases, and keeping data boundaries clean enough to grow safely.

## 17. "Design Smells" to Watch For

Signs suggesting code may be more complex than needed:

| Signal | Question to Ask | Action to Try |
|---|---|---|
| Many interfaces with one implementation and no real boundary | Why is this interface needed **right now**? | Remove middle layers adding no value if contracts allow. |
| Factory creating one fixed object | Are there real configuration variants? | Instantiate directly or use existing DI cleanly. |
| Multiple boolean flags steering one method | Are distinct business rules bundled together? | Split functions/names by confirmed meanings. |
| Same authorization logic copied in two places | Risk of policy drift and data bugs? | Consolidate into authoritative place and add tests. |
| One method queries DB, checks permissions, computes score, emails, and renders UI | Multiple unrelated reasons to change? | Separate responsibilities with tests and clean boundaries. |
| Internal API has dozens of unused options | Do options have real consumers? | Narrow current contract; check compatibility before removing. |
| "Refactoring" alters user behavior | Are product decisions and new acceptance tests needed? | Separate refactoring from feature changes. |
| Very short code that is cryptic | Do names, functions, and types reveal intent? | Optimize readability, not character count. |
| Few tests, frequent hotfixes | Is there a safety net for evolving design? | Add characterization/integration tests, then refactor gradually. |

A **code smell** is an investigative cue, not guaranteed proof of bad design. An interface may still be justified by compatibility obligations or security boundaries; check context before deleting.

## 18. Real-World Scenario: Two Ways to Implement the Same Story

### Context

A Scrum Team has a Sprint Goal:

> "Learners can reopen their latest valid accessible lesson from the home page on their usual device."

Currently understood requirements: authenticated account, progress supplied by an existing service, course access checked, UI handles empty state and read errors.

### Option A — Over-Speculative Upfront Design

The team spends most of the Sprint designing:

- A pluggable progress-provider selector.
- A progress rules engine for video, PDF, quizzes, offline content, and future formats.
- A multi-level generic data-mapping hierarchy.
- Configuration schemas for twenty nonexistent variants.

At Sprint end, classes are coded and unit-tested individually, yet **no integrated user flow meets DoD**. The team can only present architecture diagrams.

**Problem:** Work failed to produce a usable Increment serving the Sprint Goal. The design might also prove wrong once real users respond.

### Option B — Simple Design for Known Needs

The team:

1. Clarifies three core business examples, authorization cases, and key errors.
2. Verifies the existing progress API contract.
3. Builds small valid-lesson selection logic, testing rules first.
4. Integrates UI–API–data with server-side permission checks.
5. Runs regression tests, checks error messages, meets DoD.
6. Lets a cohort try it and observes lesson-finding ease.

Result: **an early usable Increment**. When feedback later shows learners want video timestamps, the team clarifies and expands exactly what is needed.

### Fair Assessment

One cannot claim Option B is **always** better if a real environment already has a binding contract for multiple content types or an irreversible migration inside the Sprint. Given the stated context—**zero evidence for distant variants**—Option B fits Agile and XP intent far better.

| Criterion | Option A | Option B |
|---|---|---|
| Meets currently confirmed needs | No integrated flow yet | Focused on delivering usable flow |
| Opportunity for feedback | Late, mainly from diagrams | Early, from working software |
| Cost of unproven structure | High | Lower |
| Security & quality control | Risks deferral without integration | Built into slice and DoD |
| Future growth potential | Many extension points, uncertain fit | Tests and refactoring support evolution as needs clarify |

**Key lesson:** "Designing for change" can mean **keeping code clear, small, and safe to edit**, without guessing every future variant upfront.

## 19. Collaboration Among Product, Developers, and Testers

Simple Design requires **accurate information** about needs, not just coding skill. A short conversation across **Product Owner/business – Developer – Tester** perspectives prevents flawed design upfront.

### Dialogue Example

> **Product Owner:** "We want learners to reopen their latest lesson."
>
> **Developer:** "What if the latest lesson belongs to a course whose access expired?"
>
> **Tester:** "Let's check an example: account A has course X at 9 AM with access and course Y at 10 AM expired. What should happen?"
>
> **Product Owner:** "Only route A to a lesson A still has access to. If none are valid, show a prompt to start a course."
>
> **Developer:** "Then this slice needs no recommendation engine or offline sync, yet must verify permissions in the service and test the two-course scenario."

Useful outputs are **agreed rules, verifiable examples, and scope limits**. This cuts both overengineering and under-design from misunderstood domain rules.

### When Must We Ask Further?

Questions directly impacting correctness must be settled before completion:

- If two records share a timestamp, how is priority broken?
- If access was revoked right after the home page loaded, how is it re-checked on opening the lesson?
- Which API supplies trustworthy identity and permissions?
- When progress cannot be read, what should the UI show?
- How must personal data be handled and logged per policy?

Questions about offline sync across multiple formats can wait while out of current scope.

## 20. Practicing in Short Loops Inside a Sprint

An illustrative practice flow:

| Milestone | Activity | Evidence Needed |
|---|---|---|
| Start | Confirm user story, acceptance criteria, risks, out-of-scope bounds | Business examples and clear decisions |
| Before heavy coding | Contract-test API and sketch one end-to-end path | No overlooked critical dependencies |
| Short loops | Red–Green–Refactor per rule; pair where helpful | Tests pass, code clear, no unneeded layers |
| Mid-Sprint | Small merges, CI, API/UI and permission tests | Integrated Increment breaks nothing old |
| Before calling Done | Review Definition of Done and quality constraints | Usable software with accurate behavior |
| After Increment | Demo / gather early feedback; check Product Goal and Sprint Goal | Decision to expand or adjust backlog |
| Retrospective | Inspect review waits, integration bugs, hard edits, wrong assumptions | One technical/collaboration improvement to try next |

### Metrics to Watch Sober-Mindedly

- **Cycle time:** How long from start to Done? Are items waiting on review or test?
- **Work item age:** Which items age because requirements are unclear or code is hard to change?
- **Regressions and escaped bugs:** Are design and tests keeping changes safe?
- **Time from idea to user feedback:** Are we validating the right need early enough?
- **Rework rounds from misunderstood requirements:** Are dialogues and examples helping?

Never use **fewer classes**, **fewer lines of code**, or **higher story points** as automatic proof of good design. Those are technical numbers needing context; **real value and quality** are what matter.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| **"Fewer lines means simpler."** | Hard-to-read, hard-to-test code with hidden branches. | Prioritize revealing intent, small structure, clear responsibilities. |
| **"YAGNI means skipping edge cases."** | Data leaks, lost progress, broken transactions. | Enforce known safety and quality rules in every slice. |
| **"Every class needs an interface."** | Proliferates unused types and configuration. | Introduce boundaries only for active contracts, variants, or risks. |
| **"No refactoring needed because we picked Simple Design."** | Clean initial structure decays into patches after changes. | Refactor incrementally with tests as understanding grows. |
| **"Two similar lines demand a shared library."** | Merges unrelated rules and creates bad coupling. | Remove duplication of **knowledge**, not mere syntax. |
| **"Green unit tests mean Done."** | Misses integration, authorization, and user behavior. | Combine acceptance criteria, integration tests, and DoD. |
| **"Design every content type today."** | Wastes time and builds unvalidated structure. | Ship slices, test demand, then expand. |
| **"Known future ideas must be implemented now."** | Turns product into a bloated configuration engine. | Record assumptions; explore early only if hard to reverse. |
| **"Refactoring is the time to tweak business rules."** | Hard to tell regressions from intended changes. | Separate behavioral changes and verify new criteria independently. |
| **"Simple design means zero documentation."** | Key decisions and dependencies grow opaque. | Document boundaries, assumptions, contracts, and non-obvious rationale briefly. |
| **"Wait for user complaints before thinking about security."** | Data damage can be irreversible. | Address security and compliance constraints from the start. |
| **"Simple Design means freezing the initial structure."** | Team clings to outdated design even after new needs clarify. | Evolve design with tests, refactoring, and feedback. |

## 22. Hands-On Exercises

### Exercise 1 — Pick the Simpler Design

Story: "Signed-in learners can open their latest valid accessible lesson."

Two proposals:

- **A:** Build a plugin framework for multiple progress providers, offline video, lesson recommendations, and AI.
- **B:** Use the existing API, enforce server-side authorization, select the latest valid lesson, and test confirmed cases.

**Task:** Choose the initial option fitting known facts, and explain when A—or part of A—could become justified.

**Hint:** Weigh current needs and hard-to-reverse risks, not just class count.

### Exercise 2 — Spot YAGNI vs. Un-Deferrable Risks

Classify each proposal into **needed now**, **verify upfront**, or **can defer**:

1. Verify the signed-in account has permission to read progress.
2. Support offline sync for five content types with no users yet.
3. Check how the existing API handles duplicate records.
4. Build a factory picking among seven unused databases.
5. Add tests ensuring another account's data cannot leak.
6. Investigate migration for a production schema change already mandated by contract.

**Hint:** (1), (5) belong to current safety conditions; (3), (6) may warrant early verification; (2), (4) can usually wait without real constraints.

### Exercise 3 — Apply the Four Rules of Simple Design

Suppose a 150-line Java method:

- Calls an API for progress, checks permissions, sorts, builds notifications, and writes logs.
- Has two similar permission blocks, one missing a tenant check.
- Uses variables named **a**, **b**, **x**.
- Uses three single-implementation interfaces with no real variants.
- Has tests covering only one happy path.

**Task:** Propose a controlled improvement sequence following **passes tests, reveals intention, avoids duplication, removes unneeded structure**. Identify which edits are pure refactorings and which require business/security confirmation.

**Hint:** Fix the tenant risk and add tests first; never perform large restructurings without behavioral verification.

### Exercise 4 — Write TDD Tests First

For **ResumeSelector** in this lesson, write at least three additional tests covering:

- Newer progress belonging to a different account.
- Latest course whose access expired.
- Empty record list.

**Advanced task:** Provide an example of two records **at the exact same timestamp** and describe the **business question to clarify** before picking a tie-breaker. Never invent an arbitrary rule and call it required.

### Exercise 5 — Distinguish Refactoring from Behavioral Change

Given operations:

A. Rename a method to reveal intent, logic unchanged.

B. Switch from picking by **savedAt** to picking by **lessonId**.

C. Extract permission filter into a shared helper, with tests keeping behavior unchanged.

D. Add two-device conflict resolution under a new policy.

E. Delete an unused interface, ensuring callers keep identical behavior.

**Task:** Classify each as refactoring or functional change and state needed tests.

**Hint:** A, C, E can be refactorings; B, D are behavioral changes. "Can be" depends on not accidentally altering contracts or security policy.

### Exercise 6 — Design for Tomorrow Without Over-Speculating

The system currently supports only video lessons. The organization **already signed a contract** to launch PDFs and podcasts next phase, though progress-tracking rules per format remain unclear.

**Task:** Propose what to research now, which architectural boundaries deserve prep, and what should wait for business examples. Name at least one **hard-to-reverse** decision and how to verify it.

**Hint:** Checking content-type schemas and contracts may matter now, yet building a full rule engine before knowing policies does not. Timebox spikes instead of building an open-ended "future framework."

### Exercise 7 — Verify Through a Real Increment

Two teams implement "Resume Learning":

- Team A has 12 abstraction classes and 30 unit tests yet no integrated UI–API–data flow.
- Team B has fewer classes, business tests, authorization tests, green CI, and an integrated flow meeting DoD.

**Task:** State what can and **cannot yet** be concluded about the two teams' long-term designs. Propose user feedback to gather and technical signals to monitor.

**Hint:** A usable DoD-compliant Increment proves current value. Class counts or test counts alone cannot predict full long-term extensibility.

## 23. Pre-Design Decision Checklist

Before introducing a new class, interface, or capability, the team can ask:

- [ ] Do we understand **what outcome users need** and why?
- [ ] Are examples of main flow, edge cases, and key risks confirmed?
- [ ] Did we separate **current requirements** from **future ideas** and assumptions?
- [ ] Can existing components be reused instead of adding new layers?
- [ ] Does every proposed abstraction/interface have a clear **present reason**?
- [ ] Do names and structure help others read intent?
- [ ] Is there **business-rule duplication** worth eliminating?
- [ ] Are we avoiding merging rules that look **syntactically similar yet differ in meaning**?
- [ ] Can the design be verified with tests and an integrated Increment?
- [ ] Are security, privacy, data integrity, performance, or operational constraints respected?
- [ ] Must any hard-to-reverse decision be explored before coding?
- [ ] Is there a safe path to refactor when new needs are confirmed?
- [ ] Are TDD, CI, code review, and user feedback applied appropriately?
- [ ] Does the design avoid adding unused options or extension points?
- [ ] Are we picking the **smallest solution meeting current needs**, not merely fewest characters?
- [ ] When changes arrive, can the team explain why and update structure instead of piling on patches?

This checklist is a discussion aid, not a mandatory formal approval gate. Tiny changes need no architecture dossier; major data migrations require detailed evidence and safety plans.

## 24. Summary

- **Simple Design in XP** means a small, clear design faithful to **currently understood needs, risks, and quality**, while staying adaptable as new insight arrives.
- **YAGNI** opposes building speculative features or abstractions for the future—**never** security, tests, accurate data, or current mandatory constraints.
- **Four useful thinking rules:** necessary tests pass; code reveals intention; eliminate knowledge duplication; avoid redundant elements.
- **TDD and refactoring** grow code from confirmed behaviors in small steps; CI and integration tests protect the whole Increment.
- **Avoid both overengineering and underengineering:** Neither an unused giant framework nor a short snippet that leaks data is good simple design.
- **Design by value slices:** Build a usable flow meeting DoD, gather early feedback, then expand when demand actually materializes.
- **Evaluate hard-to-reverse decisions early**, especially schemas, security, privacy, public APIs, and compliance obligations.
- **A design's worth shows in safe changeability and useful shipped software**, not class counts, line counts, or how often someone says "YAGNI."

When choosing between a generic architecture for dozens of hypothetical futures and a small design for the active slice, ask: **"What is confirmed, what remains unknown, and which design carries the least complexity while still delivering value safely and staying changeable as we learn more?"**
