# Managing Technical Debt and the Accumulated Cost of Change

A team developing an online learning platform builds a **"Continue unfinished lesson"** feature. At launch, they store progress in one simple table and write access checks directly inside each API. That helps deliver a value slice quickly. Six months later, the product supports multiple courses, subscription tiers, and multi-device sync. Each new rule forces Developers to hunt down and edit the same condition across three services. Minor bugs surface only when learners switch accounts or lose access. Integration tests are hard to run, and deployments wait on one person who understands legacy data.

From the backlog perspective, the team still has plenty of features to build. From an engineering perspective, **the cost to change a feature is rising**. This is the core problem of **technical debt** and the **accumulated cost of change**.

**Evolutionary design** does not demand designing the entire future from day one. It encourages building solutions good enough for current needs, **preserving adaptability**, gathering early feedback, and improving structure as understanding grows. Leaving a technical trade-off in place can sometimes be reasonable; what matters is **knowing what you traded off, which risks are growing, when to address it, and how to repay it safely in steps**.

This lesson belongs to the **Evolutionary Design** chapter of the **AGILE_DEVELOPMENT** module. It connects technical debt management with user stories, the Product Backlog, Scrum, Kanban, XP practices such as TDD, refactoring, Continuous Integration, and workflow measurement to deliver software incrementally, adapt through feedback, and continuously improve.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain **technical debt** as a metaphor for design trade-offs and future cost, distinguishing it from bugs, unbuilt features, operational work, and personal style preferences.
- Identify **principal**, **interest**, risk, and **repayment timing** without treating them as financial loans governed by exact formulas.
- Distinguish **deliberate/inadvertent** and **prudent/reckless** technical debt using the *Technical Debt Quadrant*.
- Analyze mechanisms driving up change costs: **coupling, duplication, missing tests, rigid architecture, single-expert dependency, integration waits, and legacy data**.
- Build a **debt register** transparent enough for decision-making, tying debt items to blast radius and upcoming work.
- Assess **when to fix immediately, when to address incrementally, when to defer intentionally, and when no investment is warranted**.
- Select repayment strategies using **incremental refactoring, characterization tests, seams, CI, compatible transitions, and vertical slicing**, avoiding unnecessary big-bang rewrites.
- Bring technical debt into **Product Backlog, Sprint Planning, Retrospective, and Kanban flow management** without equating every engineering task with a user story.
- Track improvements via **wait times, cycle time, work item age, regressions, change failures, CI reliability, and user outcomes**.
- Present technical investment decisions to the Product Owner and stakeholders using **risk, value delivery capability, cost of delay, and evidence**.

## 2. Evolutionary Design Does Not Mean "Sloppy Design"

### 2.1. Designing Just Enough for What Is Known

In complex software development, many realities emerge only once users interact with the product: actual usage, exceptions, traffic patterns, component interactions, and operational risks.

Two extremes typically cause trouble:

1. **Over-designing prematurely for every imaginable future.** The team builds multi-layer extensible platforms, services, and configuration hooks before evidence shows the product needs them.
2. **Investing nothing in adaptability.** The team keeps adding quick conditionals, skips tests, and copies logic; every new requirement makes edits harder.

**Evolutionary design** takes a middle path: build simple parts satisfying current needs, keep key boundaries clear, verify continuously, and refactor when evidence clarifies change directions.

That does not mean "code first, think later." Teams must still weigh **quality, security, data, testability, and irreversible risks** from the start.

### 2.2. Distinguishing "Not Building the Future Yet" from "Taking On Technical Debt"

Examples:

- Not building **multi-device sync** because users currently only resume on one device: likely a **sound scope limit**, not debt.
- Not building a configuration framework for 20 course types when only two exist: likely **applying YAGNI (*You Aren't Gonna Need It*)**.
- Copying authorization rules into four endpoints despite knowing they change often, with no protective tests: likely creates **trackable technical debt**.
- Temporarily using a simple data structure to validate value while recording migration risks for larger scale: likely an **intentional trade-off** needing a review trigger.

**Lacking unneeded abstractions is not automatically debt.** Debt arises when a current choice is **expected to make reasonable future changes require more effort, move slower, or carry higher risk** than an appropriate design alternative.

### 2.3. The Goal Is a Sustainable Cost of Change

A healthy team does not necessarily have **perfect code**. They can:

- Deliver small, usable, quality-compliant Increments.
- Understand the impact of a change.
- Write checks before or alongside behavior changes.
- Integrate and release within controlled risk.
- Respond to user feedback without editing many unrelated areas.
- Surface uncertain work and prioritize by value.

**Velocity in Sprint 1 cannot measure design quality.** Watch whether the team can still change code at reasonable cost after multiple feedback loops.

## 3. What Is Technical Debt?

### 3.1. Ward Cunningham's Metaphor

Ward Cunningham introduced the **technical debt** metaphor to describe how an implementation choice not yet reflecting full understanding or ideal design may help ship faster initially, yet creates ongoing cost during continued development.

In the metaphor:

- **Principal:** the effort required to improve the obstructing design choice to an adequate state—such as consolidating duplicated rules or building reliable tests.
- **Interest:** the extra effort or risk incurred every time the team works in or around that choice—such as hunting multiple edit sites, manual regression testing, or fixing regressions.
- **Repayment:** modifying code, tests, structure, dependencies, or practices to lower future cost and risk.
- **Debt horizon:** if code will soon be replaced or rarely changes, the value of repaying it differs from core code undergoing weekly expansion.

This is a **decision-making metaphor**, not a literal loan with fixed interest rates, exact balances, or an obligation to repay everything at all costs.

### 3.2. Example of Principal and Interest

A team has three copies of the same course access rule.

- **Illustrative principal:** clarify the access contract, write API tests, move the rule into one clear policy, and update three call sites.
- **Illustrative interest:** every subscription tier change forces three edits; Developers easily miss one, PR reviews drag, and integration testing takes longer.
- **Risk:** one stale copy might grant learners access to content they no longer hold rights to.
- **When to address:** before adding several new subscription plans or sensitive access paths, prioritizing early may beat waiting until quarter-end.

Interest **does not accrue evenly every day**. Untouched code may add near-zero cost for months; once the product expands into a new flow, cost can jump abruptly.

### 3.3. Technical Debt Must Be Described as an Explainable Impact

Saying "this module is ugly" does not establish debt. A more useful framing:

> "Course access rules are duplicated across four endpoints. The last two subscription additions required updating all four places, and one missed a check. Next Sprint has three PBIs touching access control; without unifying the rule and tests, integration time and regression risk will rise."

This description states **cost mechanisms, evidence, and decision context**, rather than aesthetic taste.

## 4. Distinguishing Technical Debt from Other Types of Work

Not everything a team wants to fix qualifies as technical debt.

| Phenomenon | Automatically technical debt? | Better way to view it |
| --- | --- | --- |
| **Bug breaking user behavior** | **Not automatically** | Defect to address by impact; missing tests/structure causing repeat bugs may be related debt. |
| **Unbuilt features** | **No** | Product scope or backlog opportunities, not necessarily design debt. |
| **No infrastructure for 100x load** | **Not automatically** | Without current demand, likely avoiding premature build; evaluate forecast risks. |
| **Business rule copied everywhere** | **Often yes** | Every edit hits multiple spots, raising drift risk. |
| **Flaky CI tests failing randomly** | **Likely yes** | Creates wait times and erodes trust in quality signals. |
| **Missing docstrings on every method** | **Not automatically** | Debt only if the gap regularly obstructs decisions, edits, or operations. |
| **End-of-life library with vulnerabilities** | **May carry debt, primarily a security risk** | Handle by severity and security obligations, not a discretionary debt budget. |
| **Over-layered design beyond need** | **Likely yes** | Overengineering also drives up change costs. |
| **Architectural choice with clear trade-offs** | **Not automatically** | Reasonable trade-off if suited to current goals with review triggers. |
| **Single-person deployment knowledge** | **Can be knowledge/process debt** | Bus-factor risk and slow incident recovery. |
| **Outdated project status reports** | **Not necessarily code debt** | Governance or transparency issue needing separate handling. |

**Never use the label "technical debt" to downplay an active security vulnerability.** Urgent risks must follow user protection and organizational policies regardless of legacy origins.

### 4.1. Technical Debt Is Not Identical to a Work Backlog

A bug-fix PBI, version upgrade task, or refactoring proposal can sit in the backlog. Yet **the backlog manages work choices**, while technical debt is **a type of trade-off and future cost**. Do not dump every technical chore into one list and call all of it debt.

### 4.2. Code Smells Are Signals, Not Verdicts

Cryptic names, long methods, dependency cycles, long parameter lists, duplicated code, or multi-responsibility classes can be **code smells**. They signal areas worth inspecting, yet **do not automatically prove cost magnitude or repayment priority**.

A long, stable, rarely modified, well-tested function may be far less urgent than an access check duplicated across four APIs modified weekly.

## 5. Deliberate, Inadvertent, Prudent, and Reckless Debt

Martin Fowler's **Technical Debt Quadrant** combines two dimensions:

- **Deliberate / Inadvertent:** debt accepted consciously versus discovered only later.
- **Prudent / Reckless:** decisions weighing expertise and risk versus careless shortcuts.

| Category | Illustrative scenario | What to do |
| --- | --- | --- |
| **Prudent, deliberate** | Keeping a bounded simple storage model to validate demand early, knowing limits and setting review triggers | Record assumptions, risks, triggers, and expected replacement cost. |
| **Reckless, deliberate** | Skipping mandatory checks knowingly just to "close the ticket" | Never treat as valid Agile trade-off; fix and address quality accountability. |
| **Prudent, inadvertent** | Once users adopt the product, the team learns the initial simple structure no longer fits new variants | Update understanding and evolve design; do not blame the earlier choice simply because new learning arrived. |
| **Reckless, inadvertent** | Team lacks transaction or data modeling knowledge and creates severe coupling unknowingly | Build capability, improve reviews, strengthen tests, and fix structure appropriately. |

**Never use the quadrant to assign moral blame to individuals.** Classification illuminates decision mechanics and ways to improve team conditions.

### 5.1. Example of a Potentially Reasonable Trade-Off

The team needs to trial "Continue unfinished lesson" on one device, with no multi-device sync requirement yet. They store viewing position simply, while ensuring:

- Explicit assumption: "one device, one valid progress row."
- Lesson-selection rule kept in one clear place.
- Server-side authorization checks and tests exist.
- No private data leaks via APIs.
- A migration path exists if multi-device records arrive later.
- Review scheduled when the Product Backlog prioritizes sync.

This is **good-enough design with intentional extensibility**, not inherently bad debt.

### 5.2. When "Temporary" Becomes Permanent

A temporary workaround easily hardens into intractable debt when:

1. No one records why it was chosen or its applicability limits.
2. There is no review trigger.
3. No tests exist to swap it safely.
4. New features begin depending on temporary details.
5. The team keeps extending it long after initial assumptions broke.

**Debt is not scary when taken deliberately; debt turns dangerous when its costs and exit conditions slip out of sight.**

## 6. How Does the Accumulated Cost of Change Form?

A feature never lives in isolation. Changes ripple through modules, data, tests, infrastructure, and team collaboration.

### 6.1. Coupling Forces One Change to Touch Many Places

**Coupling** measures how strongly system parts depend on each other. If an "expired course access" rule lives in frontend, API, scheduler, and reports, changing it requires editing all four.

Consequences:

- More parts to understand.
- More variants to verify.
- Higher risk of missing a spot.
- Longer reviews and integration.
- Stronger dependencies across people/teams.

Splitting modules does not always reduce coupling; splitting into separate services can add network contracts, coordinated deploys, and monitoring overhead. **Measure real behavioral coupling, not class or repository counts.**

### 6.2. Duplication Causes Rules to Drift

Two similar snippets may represent distinct business cases; not every duplication should merge. Yet when **one shared rule** is copied everywhere, copies drift out of sync.

Example:

- API A grants access if status is `ACTIVE`.
- API B grants access if `ACTIVE` or `TRIAL`.
- Scheduler C also checks expiration timestamps.
- Mobile app D relies on stale cached data.

When the Product Owner updates subscription policies, the team must track down every place encoding **that same business decision** and update them consistently.

### 6.3. Missing Tests Turn Every Edit into Manual Re-Verification

When a code area lacks trustworthy verification, Developers do more than code the edit. They also have to:

- Recreate test datasets manually.
- Ask someone familiar with manual steps to verify.
- Check impacts on neighboring features.
- Wait on shared integration or release environments.
- Fix defects discovered late.

This is **recurring interest** that targeted risk-based testing can reduce.

### 6.4. Unreliable Feedback Infrastructure Creates Wait Costs

If a 40-minute CI pipeline regularly fails due to flaky tests, PRs get re-run and stalled. Teams lose trust in results and begin ignoring warnings. Technical cost now includes **waiting, context switching, and risk of merging defects into mainline**.

### 6.5. Legacy Data and Contracts Create Hard-to-Reverse Costs

Identifying learners by an assumed immutable code becomes debt when the product later supports account merging, deletion, or sync. Changing real data usually requires migration plans, cross-version compatibility, recovery options, and permission checks.

**You cannot refactor a production database like renaming a local variable.** Hard-to-reverse decisions deserve earlier attention, even when future product needs seem distant.

### 6.6. Knowledge Debt and Organizational Dependencies

If only one Developer knows how to deploy, minor technical edits stall for days. Repeated approval gates or unclear ownership also impose costs.

These factors are often called **knowledge debt, process debt, or architectural debt** in practice, though no single universal taxonomy exists. What matters is identifying **mechanisms hindering adaptability**.

## 7. Debt Interest Does Not Grow by a Fixed Formula

### 7.1. A Conditional Illustrative Calculation

Suppose a module has duplicated rules. Each comparable change currently takes about **2 extra hours** to locate copies, edit, and verify compared to well-structured code.

The team expects **12 similar changes** over the next few months. Refactoring and adding tests is estimated at **16 hours**.

```text
Expected extra cost (simplified scenario):
12 changes × 2 hours/change = 24 hours

One-time improvement cost: ~16 hours

Assumed effort difference:
24 hours - 16 hours = 8 hours potentially avoided
```

This is a **thinking exercise**, not a guaranteed savings pledge. Actual outcomes vary with task size, review time, migration risks, bugs, shifting demand, or misestimation.

What matters is **examining touch frequency and extra cost per touch**, rather than ranking code purely by ugliness.

### 7.2. Same Debt, Different Decision by Horizon

If the module will be retired after **two minor edits**, investing 16 hours to save 4 hours makes little sense—unless the debt also carries security or major incident risks.

If the module is core code edited **weekly**, repaying earlier may offer high value and speed up many upcoming PBIs.

A rarely edited area carrying **high hazard** may still require immediate fixes. **Change frequency must never excuse ignoring severe risks.**

### 7.3. Avoid Claiming Costs Always Grow Exponentially

Change costs can grow linearly, in step changes, plateau, or even fall after unrelated improvements. No universal law says every system with technical debt suffers "monthly compounding interest."

A more realistic model:

> **The cost of change is shaped by current structure, requirement type, edit frequency, verification quality, coordination overhead, and data risk.**

Track **comparable changes over time** rather than inferring causality from one slow Sprint.

## 8. Identifying Technical Debt via Verifiable Signals

### 8.1. Signals in Code and Architecture

- One business rule requires edits across multiple modules every time it changes.
- Unrelated code areas frequently change together.
- Circular dependencies prevent independent testing or release.
- Small feature tweaks require huge PRs.
- A module accumulates many special cases with poorly documented behavior.
- Migrations or new APIs force maintaining multiple compatibility branches too long.
- Nobody dares touch an old area because it lacks protective tests.
- Simple changes pass through multiple technical approval gates.

These signals **invite investigation**, not an automatic verdict to rewrite the module.

### 8.2. Signals in Workflow

- PBIs show high work item age whenever touching a specific code area.
- PRs queue behind a single reviewer or operator.
- Builds/tests fail frequently and require repeated re-runs.
- PBIs fail Definition of Done at Sprint end due to late integration.
- The same category of regression bug recurs after every policy change.
- Multiple "half-done" items stay open concurrently, causing context switching.
- Urgent ops/hotfixes continually consume team capacity.

Flow signals reflect multiple causes. Slow PBIs might stem from **unclear requirements or legal dependencies**, not necessarily code.

### 8.3. Watch "Hotspots" Instead of Reading Random Files

A **hotspot** can be pictured as a code area that is both:

1. **Changed frequently**, or sitting in the path of many PBIs.
2. **Hard to understand, bug-prone, tightly coupled, or costly to modify**.

When both traits coincide, improvements yield repeated returns. A highly complex file untouched for years is less urgent than a complex file edited every Sprint.

Analyzing commit history, bugs, and workflow can help, provided you weigh **product context and data reliability**. Never judge an individual poorly simply because their name appears in many bug-fix commits.

## 9. Building a Good-Enough "Debt Register"

A **debt register** logs noteworthy debt items. It can live inside the backlog, an issue tracker, or a compact table; Scrum mandates no artifact by this name.

### 9.1. Seven Questions Every Debt Entry Should Answer

1. **Where is the obstacle?** Module, business flow, data, or process.
2. **What is the actual condition?** Which design reality exists today?
3. **What is the concrete impact?** Extra edit time, defects, review queues, or quality risks.
4. **What is the evidence?** Recent two PRs, incidents, wait times, multi-spot edit examples.
5. **What if unaddressed?** How and how severely upcoming work is affected.
6. **What options exist?** Fix now, fix incrementally, mitigate risk temporarily, or leave as is.
7. **When to revisit?** Before related PBIs, at scale thresholds, before releases, or at a scheduled review.

### 9.2. Example Debt Register

| ID | Debt item / mechanism | Evidence and impact | Handling direction | When to re-evaluate |
| --- | --- | --- | --- | --- |
| **TD-01** | Course access rule copied across four APIs | One tier addition missed an endpoint; elevated data risk | Write API tests, unify policy, migrate endpoint by endpoint | Before PBI adding subscription tier |
| **TD-02** | Unstable CI tests for learning progress | Multiple PRs re-run; review waits rising | Stabilize clocks/data, investigate race conditions, track flake rate | Next Sprint |
| **TD-03** | Only one person knows progress data migrations | Releases depend on one member's schedule | Pairing, runbook, dry runs with test data, backup permissions | Before schema changes |
| **TD-04** | UI duplicates lesson-selection logic from backend | Course completion edge cases give divergent results | Move business decision behind proper contract, add integration tests | During PBI improving continue-learning |

These IDs and events are **purely illustrative**. Do not log hundreds of items for every lint warning. Pick debts with clear enough impact to drive decisions.

### 9.3. Who "Owns" Debt?

You may assign one person to **track updates and prompt reviews**, yet resolution is collaborative:

- **Developers** bring expertise to analyze structure, risks, and options.
- **Product Owner** in Scrum is accountable for maximizing product value and ordering the Product Backlog.
- **Scrum Master** supports Scrum Team effectiveness and helps remove systemic impediments.
- **Operations, security, and data specialists** engage where risks require.
- **Stakeholders** need impact and trade-off visibility, not necessarily code-level walkthroughs.

**Never pin debt on "whoever wrote the old code" as blame.** Old decisions may have been sound given old information.

## 10. Which Debt Should Be Prioritized?

### 10.1. Place Debt Alongside Product Value and Risk

Prioritize a debt item when it:

- **Blocks or slows multiple high-value PBIs** arriving soon.
- **Raises likelihood of severe defects** involving money, data, permissions, or safety.
- **Creates recurring queues** due to a single person or tool bottleneck.
- **Makes changes unpredictable**, stopping the team from delivering small Increments.
- **Causes recurring operational incidents** or slow recovery.
- **Makes risk verification unreliable**, such as flaky mandatory suites.
- Has a **relatively small fix cost** compared to expected recurring costs.

Conversely, an awkward class name in a rarely changed, understandable, bug-free module outside near-term roadmaps can be **deferred or cleaned when touched**.

### 10.2. Practical Decision Matrix

| Impact / likelihood of surfacing | Low | High |
| --- | --- | --- |
| **Low risk** | Monitor or fix when touched | Improve incrementally to cut waits and rework |
| **High risk** | Mitigate with controls; check mandatory rules | Prioritize resolution; establish safe path before expanding |

The matrix only sparks conversation. **Severe security risks may require immediate fixes even with unknown probability**, as consequences or compliance obligations forbid waiting for mechanical scoring.

### 10.3. Questions About Repayment Timing

- Do any **Now/Next** PBIs touch this code area soon?
- If repaid after that PBI, will we rework what we just built?
- Does paying upfront benefit multiple upcoming items?
- Can we build a small safety check first and pay down gradually?
- Is the system slated for retirement/replacement?
- Are there legal, security, or partner deadlines?
- Does repayment introduce major migration or outage risk?
- Is there a smaller, safer change cheaper than a full rewrite?

### 10.4. No Rule Requires "Dedicating X% of Every Sprint to Debt"

Some teams experiment with reserving steady capacity for technical improvements; that is a **team experiment policy**, not a mandatory quota in Scrum, XP, or Lean.

One Sprint facing a severe vulnerability may dedicate most capacity to quality. Another Sprint may need almost no separate debt items because improvements happen directly inside PBIs.

What matters is having a **mechanism making debt visible and decidable**, rather than letting feature-count KPIs bury it permanently.

## 11. Three Strategies: Pay Now, Pay When Touched, Controlled Acceptance

### 11.1. Pay Now When Risk or Upcoming Cost Is High

Appropriate when:

- Users face serious risk.
- A debt item blocks several upcoming items.
- Building further on the current structure makes migration drastically harder.
- One small improvement sharply reduces defects or wait times.

**"Pay now" never bypasses release decisions or required approvals.** Design a safe, recoverable plan.

### 11.2. Pay When Touched (*Opportunistic Refactoring*)

When a new PBI modifies a debt-ridden area:

1. Clarify the new requirement and existing contract.
2. Add reliable checks for behavior that must hold.
3. Refactor one small step to make the edit easier.
4. Implement the new behavior.
5. Run tests and integrate early.
6. Note remaining debt if needed.

This avoids endless "cleanup projects." Still guard against **scope creep**: do not refactor the entire codebase while trying to ship one small PBI.

### 11.3. Controlled Acceptance

Sometimes deferring is sensible:

- The code area is stable and rarely touched.
- The corresponding product capability is being retired.
- Migration costs exceed risk costs over the relevant horizon.
- Reliable mitigations and a clear watcher are in place.

Document **rationale, accepted risks, triggers demanding re-review, and an appropriate time horizon**. Never label an unaddressed active security breach "accepted debt."

### 11.4. Decisions Are Not Made Once Forever

Low-priority debt today can become urgent when the backlog shifts, user volume grows, or an incident strikes. Decisions must be **inspected and adapted** alongside the product, true to Agile.

## 12. Refactoring: Repaying Debt Without Unintended Behavior Changes

### 12.1. What Is Refactoring?

As popularized in Martin Fowler's *Refactoring*, **refactoring** changes internal code structure **without altering defined external behavior**.

Examples:

- Renaming a method to express intent.
- Extracting a duplicated rule into a shared helper/policy.
- Decoupling modules through a meaningful interface.
- Moving business logic out of UI layers into proper domain boundaries.
- Eliminating unneeded shared state.

**Adding a new security rule** is a behavior change, not pure refactoring. They can occur in the same effort, yet should be distinguished for proper review and testing.

### 12.2. Safe Path

```mermaid
flowchart TD
    A["Identify debt area and needed change"] --> B["Clarify existing contracts"]
    B --> C["Add characterization / unit / integration tests"]
    C --> D["Make small, reviewable structural change"]
    D --> E["Run CI and appropriate checks"]
    E --> F{"Behavior intact and risk controlled?"}
    F -->|No| G["Stop, revert, or adjust"]
    G --> C
    F -->|Yes| H["Integrate change"]
    H --> I["Deliver next slice and observe"]
    I --> J["Review remaining debt / update backlog"]
```

This diagram is a **thinking flow**, not a rigid process adding new meetings. Teams combine or split steps based on risk and tooling.

### 12.3. Characterization Tests for Legacy Code

When inheriting an undocumented module, **characterization tests** capture how code currently behaves to help understand and preserve behavior during structural edits.

However:

- Tests may capture **existing bugs**.
- Distinguish behavior to preserve from defects needing fixes.
- Risks like authorization require **confirmed intended behavior** from trusted sources.
- Never let tests describing legacy quirks block fixing confirmed bugs.

**Characterization tests map the current state; they are not automatically business truth.**

## 13. Java Example: Consolidating Duplicated Access Rules

Suppose the app currently has two APIs repeating a condition:

```java
// View lesson API
if (enrollment != null && "ACTIVE".equals(enrollment.status())) {
    return lessonService.loadLesson(lessonId);
}

// Resume lesson API
if (enrollment != null && "ACTIVE".equals(enrollment.status())) {
    return progressService.resume(courseId);
}
```

Both snippets are **abbreviated examples**. They omit identity authentication and other security checks, so never copy them into production as complete authorization code. Still, you can see **a duplicated subscription-status rule**. Once the product adds `TRIAL` or date bounds, the two copies easily drift.

### 13.1. Extract a Pure Policy, State Assumptions

Suppose business rules are clarified:

- Only learners with usable active enrollments may access corresponding content.
- `accessEndsAt == null` means the enrollment currently has no expiration date.
- If an expiration exists, access stops **at** that instant.
- Verifying **the enrollment truly belongs to the authenticated account and requested course** happens at an appropriate boundary outside this snippet.

A small policy in Java 17+:

```java
import java.time.Instant;
import java.util.Objects;

record CourseEnrollment(boolean active, Instant accessEndsAt) {}

public final class CourseAccessPolicy {

    public boolean isUsable(CourseEnrollment enrollment, Instant now) {
        Objects.requireNonNull(now, "now");

        if (enrollment == null || !enrollment.active()) {
            return false;
        }

        Instant endsAt = enrollment.accessEndsAt();
        return endsAt == null || now.isBefore(endsAt);
    }
}
```

The team can have both APIs invoke this shared policy after **verifying how enrollment is fetched from trusted sources**. Extracting a rule does not automatically secure the system if clients can still pass another account's enrollment.

### 13.2. Unit Tests Clarify Boundaries

Example using **JUnit Jupiter**:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Instant;
import org.junit.jupiter.api.Test;

class CourseAccessPolicyTest {
    private final CourseAccessPolicy policy = new CourseAccessPolicy();
    private final Instant now = Instant.parse("2026-01-01T12:00:00Z");

    @Test
    void activeEnrollmentWithoutExpiryIsUsable() {
        assertTrue(policy.isUsable(new CourseEnrollment(true, null), now));
    }

    @Test
    void expiredEnrollmentIsNotUsableAtBoundary() {
        assertFalse(policy.isUsable(
                new CourseEnrollment(true, now), now));
    }

    @Test
    void inactiveEnrollmentIsNotUsable() {
        assertFalse(policy.isUsable(
                new CourseEnrollment(false, now.plusSeconds(3600)), now));
    }

    @Test
    void missingEnrollmentIsNotUsable() {
        assertFalse(policy.isUsable(null, now));
    }
}
```

These tests verify the **pure rule** in the example. The team still needs:

- API tests confirming account B **cannot access A's data**.
- Tests verifying the enrollment matches the target course.
- Consistent outcomes verified across all entry points.
- Checks on historical data and migrations if applicable.
- Compliance with Definition of Done and security policies.

### 13.3. Why Is This Useful Debt Repayment?

Before unifying, changing a rule meant editing multiple places. With **one test-backed shared policy**, rule edits are isolated with fast feedback. Yet the improvement yields real benefits only once **both APIs actually use the policy, legacy cases remain intact, and no stray access path bypasses it**.

Do not build a new authorization framework with dozens of classes when current needs require only one small policy and a clear contract.

## 14. Architectural Techniques to Lower Change Costs

### 14.1. Build Stable Change Boundaries

A clean boundary lets one decision change with minimal ripple elsewhere. For example:

- APIs expose only contracts callers need.
- Key business rules sit in clear, testable locations.
- Data read/write logic is not duplicated across unrelated modules.
- Internal representation changes do not force immediate edits across all clients.
- External integration points have contract tests.
- Module structure mirrors **reasons to change** rather than pure tech layers.

Never turn this goal into "maximize abstractions." **Abstractions without clear demand also add learning and maintenance costs.**

### 14.2. Seam: A Spot Where One Part Changes Without Breaking the Whole

A *seam* is a point where behavior can be swapped or altered without editing many other components simultaneously. Examples:

- Data-access interfaces allowing rule tests with test doubles before swapping implementations.
- Partner API adapters isolating external formats/timeouts.
- Controlled feature flags enabling verified slices for selected cohorts.
- Compatibility translation layers keeping old/new APIs running during migrations.

Do not add seams purely "for the future" without evidence. Place seams at **boundaries likely to change or carrying major risk**.

### 14.3. Incremental Replacement Instead of Full Rewrites

When part of a system truly needs replacement, use **incremental strangler-style migration**:

1. Identify a small user flow/behavior to move.
2. Place a clear, verified routing seam or adapter.
3. Run old/new paths in parallel within safe limits if needed.
4. Migrate one verified slice.
5. Monitor errors, data, performance, and real results.
6. Remove the legacy path once zero dependents remain.

**This does not mean running two parallel systems indefinitely.** Maintaining dual paths long-term creates new debt; set removal plans and completion criteria.

### 14.4. Data Migrations Usually Need Special Handling

For learning progress data:

- Identify authoritative data sources and schema versions.
- Inspect legacy records for missing fields or rule violations.
- Plan compatible read/write handling during transitions.
- Test on safe representative copies without exposing real personal data.
- Verify record counts, consistency, permissions, and error cases.
- Prepare rollback or recovery paths suited to feasibility.
- Decide when to retire legacy compatibility code.

**Never invoke "incremental refactoring" to ignore irreversible risks.** High-volume or financial migrations may require deep reviews and dry runs before live execution.

## 15. How Testing, CI, and Feedback Tools Affect Debt "Interest"

### 15.1. Missing Tests Turn Every Edit into a Fresh Investigation

Without API authorization tests, every account-related PBI might force manual runs of A/B logins, expired plans, and legacy records—slow and error-prone.

A balanced suite:

- **Unit tests** for pure rules.
- **Integration/API tests** for authentication and data access.
- **Contract tests** for component interfaces.
- **Selective E2E tests** for critical journeys.
- **Post-release observability** to spot side effects.

Never chase raw line coverage. **Tests help only when they guard the right behaviors or risks.**

### 15.2. CI Cuts Interest Only When Feedback Is Trustworthy

A healthy pipeline quickly reveals whether edits broke any contracts. When automated checks run reliably, teams avoid manual re-verification on every PR.

Yet a slow, flaky, or ignored CI pipeline becomes its own source of debt:

- PRs stall waiting on builds.
- Developers re-run jobs repeatedly hoping for "green."
- Reviewers lose faith and substitute gut feel for evidence.
- Long-lived branches worsen merge conflicts.

Track **run duration, wait times, flake rates, and failure causes**, not merely pass percentages.

### 15.3. Refactoring and TDD Reinforce Each Other

In XP, the **Red–Green–Refactor** cycle helps:

1. Express a behavior as a check.
2. Make the minimal change to satisfy it.
3. Improve structure while tests guard boundaries.
4. Integrate and gather further feedback.

Apply **TDD** to suitable business rules, remembering unit tests alone cannot solve every debt. Data or permission debts need checks at higher layers.

### 15.4. Avoid Turning Tests into Another Form of Debt

Test suites impose costs when they:

- Lock onto implementation details and break on valid refactors.
- Depend on wall-clock time, live networks, or execution order.
- Duplicate assertions without catching new bugs.
- Mock out the very behavior under test.
- Lack clear data and naming, baffling readers.
- Run for hours while missing critical risks.

**Maintaining test-suite quality is also managing adaptability.**

## 16. Integrating Technical Debt into Scrum, Kanban, and the Backlog

### 16.1. In Scrum: Debt Is Information Affecting Value

Per the *Scrum Guide 2020*:

- The **Product Backlog** is an emergent, ordered list of what is needed to improve the product.
- The **Product Owner** is accountable for maximizing value and effective Product Backlog management.
- **Developers** are accountable for creating Increments and adhering to the **Definition of Done**.
- The **Scrum Master** is accountable for establishing Scrum and Scrum Team effectiveness, supporting self-management and impediment removal.
- The **Sprint Backlog** is the Developers' plan adjusted as understanding evolves.

A technical debt PBI might be framed as:

> "Reduce unauthorized access risk and cut edit locations when adding course plans by unifying access policies with API tests and migrating existing endpoints."

You do not have to force fake user stories like "As a user, I want to refactor…" The goal is **clearly communicating impact, benefit, and risk**.

### 16.2. Never Alter DoD to Hide Debt

If DoD mandates security or integration checks, a PBI missing them **is not part of a Done Increment**. Hard-to-test legacy code explains an obstacle—it does not erase quality obligations.

The team can:

- Negotiate **scope** with the PO as new facts emerge.
- Carve a smaller slice that genuinely passes DoD.
- Invest more in tests and structure to finish safely.
- Return unfinished items to the Product Backlog per the Scrum Guide.

**Technical debt never legitimizes substandard quality.**

### 16.3. Sprint Planning and Real Capacity

When a PBI enters a debt-heavy area, Developers should speak openly:

- Which checks are still missing?
- Is a pre-expansion refactoring step needed?
- Are specialist reviews or environments required?
- Are migrations or contract shifts involved?
- What is realistic capacity for delivering a Done slice?

The Product Owner weighs ordering by value and risk. **Never hide verification costs by estimating only typing time.**

### 16.4. Sprint Retrospective: Improving Debt-Creating Habits

Retrospectives are ideal for examining:

- Why do reviews pile up at Sprint end?
- Which rules keep getting copy-pasted under rush?
- Which flaky tests erode pipeline trust?
- Why does only one person dare edit a module?
- Which PBI-slicing habits create isolated code hard to integrate?

Good outcomes are **one or two verifiable experiments**, not vague pledges to "write cleaner code."

### 16.5. In Kanban: Manage Debt as Flow-Impacting Work

A Kanban team can:

- Make significant debt items visible alongside other work types.
- Limit WIP so teams avoid starting new PBIs while review/testing queues choke.
- Set clear policies for urgent remediation items.
- Monitor work item age, cycle time, and blocked time to locate bottlenecks.
- Check whether technical improvements actually speed up subsequent items.

Kanban **does not decide product value on its own**. Teams still evaluate product impact, risk, and user needs.

## 17. Balancing Product Priorities and System Health

### 17.1. "Features or Refactoring?" Is the Wrong Question

If refactoring lets the team ship three high-value features safely, technical work **does not compete with value** in a zero-sum way. It protects and enables value delivery.

A helpful conversation:

> "Our next three PBIs all modify course access rules. On current code, each PBI requires editing four APIs plus manual testing. We propose one step to unify the rule and add automated checks before building the first PBI. That costs extra upfront effort yet cuts the risk of missed checks across all three PBIs."

Avoid saying:

> "Developers need two Sprints to clean up code; the Product Owner doesn't need to understand because it's technical."

**Decision language should speak in options, impact, horizons, risk, and evidence.**

### 17.2. Options to Compare

| Option | Immediate benefit | Future risk/cost |
| --- | --- | --- |
| **Build new PBI directly on old structure** | Ships earlier if edit is tiny | May worsen duplication and regressions |
| **Refactor one step before PBI** | De-risks upcoming changes | Upfront verification effort before new behavior |
| **Build PBI and refactor touched parts together** | Balances value and improvement | Risk of scope creep if unbounded |
| **Defer PBI for major architectural rework** | Can resolve deep structural roots | Delays value; adds migration and rewrite risk |
| **Defer debt with guardrails** | Preserves capacity for urgent priorities | Requires watching triggers; unfit for unacceptable risks |

**No universal choice fits all cases.** Decide based on impact and verifiability.

### 17.3. Harder-to-Reverse Decisions Demand Stronger Evidence

Renaming a method is easy to undo; changing production primary keys or splitting databases across services is much harder. For hard-to-reverse choices, weigh early:

- Existing data and integrity.
- Cross-version compatibility.
- Recoverability and observability.
- Legal, security, and operational constraints.
- Dependencies on other teams or partners.
- Decommissioning plans for legacy paths.

Evolutionary thinking **does not mean every decision can be cheaply fixed later**.

## 18. End-to-End Scenario: From Single-Device Progress to Multi-Device Sync

All figures below are **hypothetical learning scenarios**, not real product telemetry.

### 18.1. Early Stage: Good-Enough Design

The platform only supports resuming lessons on one device. The Product Goal focuses on helping learners return to study easily. The team builds:

- One progress table keyed by account and course.
- One API returning the unfinished lesson.
- Basic server-side access checks.
- Tests for lesson-selection rules and critical permission scenarios.
- A clear "Continue" button in the UI.

**This is not automatically debt.** The team skipped multi-device sync because demand lacked evidence, yet still verified correctness and permissions.

### 18.2. Growth Stage: Warning Signs Emerge

Over several Sprints, the team adds:

- Time-limited organizational plans.
- Role-based hidden lessons.
- Auto-completion and next-lesson recommendations.
- A new mobile release.
- Shared-device switching across accounts.

Because earlier PBIs were rushed, each component grew its own eligibility check. CI lacks A/B account tests; several PRs stall waiting on one progress-data specialist.

The team records:

| Hypothetical observation | Possible debt mechanism | What to verify |
| --- | --- | --- |
| Plan change requires editing four endpoints | Duplicated business rule | Do all four places genuinely share one rule? |
| Two PRs waited days on data specialist | Knowledge and process debt | Blocked by permissions, missing tests, or missing backup? |
| Permission bug found during late-Sprint testing | Weak boundary checks | Are A/B API tests and legacy data fixtures present? |
| CI requires frequent re-runs | Flaky tests or unstable environment | Which tests fail, how often, and why? |
| Team wants to rewrite entire progress service | Overbroad proposed solution | Can seams be extracted to migrate incrementally? |

### 18.3. Logging the Key Debt Item

The team logs TD-01:

> **Mechanism:** Course access rules are copied across four API paths with incompatible variations.
>
> **Impact:** higher edit cost, risk of missing an endpoint on policy edits, hard to verify plan permissions.
>
> **Evidence:** one defect surfaced when adding org plans; upcoming PBIs keep touching this rule.
>
> **Plan:** define server-side permission contract, add API tests, and migrate endpoints one by one to the shared policy.
>
> **Guardrails:** never reduce security checks or relax DoD to report completion.
>
> **Review point:** after migrating the first endpoint and during retrospective.

### 18.4. Deciding Not to Rewrite Everything Immediately

Developers see existing progress storage still works for most flows. The core issues are **scattered permission rules** and incomplete API tests.

They weigh three options:

| Option | Assessment |
| --- | --- |
| Keep patching each endpoint separately | Fast short-term, repeats risk on next PBIs |
| Rewrite entire progress system | Huge scope, risky data/deploy changes; lacks justification now |
| Unify access policy and migrate endpoints one by one | Targets root cause, verifiable per slice, keeps Increments small |

The team selects **the third option**, while scheduling a data-structure review once multi-device sync becomes a real priority.

### 18.5. Sprint 1 — Building Guardrails and Migrating the Critical Path

Illustrative Sprint Goal:

> "Learners resume unfinished lessons under accurate access permissions through one end-to-end verified flow."

Developers:

1. Clarify expired plans, hidden lessons, and A/B accounts with the PO.
2. Add API integration tests for access control.
3. Extract a small shared policy.
4. Switch the first "Continue" endpoint to the policy.
5. Ensure behavior and tests integrate per Definition of Done.
6. Monitor errors when deployed to appropriate environments.

Remaining endpoints **are not claimed migrated yet**. Done scope is reported honestly.

### 18.6. Sprint 2 — Expanding and Cutting Repetition Cost

New PBIs require adjusting plan policies. The team:

- Adopts the shared policy across remaining endpoints.
- Tracks how many places change per rule edit.
- Reviews consistency of error responses.
- Pairs to spread module knowledge to unfamiliar teammates.
- Cuts CI wait queues by fixing the highest-impact flaky tests.

Whenever two endpoints prove **not to share the exact same rule**, the team avoids forcing a wrong merge solely to drop copy counts and models differences explicitly.

### 18.7. Sprint 3 — Sync Demand Arrives

Usage data shows a segment switching frequently between phone and laptop. The Product Owner prioritizes sync. New challenges surface:

- Two devices can write progress concurrently.
- Legacy records hold only "current position," lacking history to resolve conflicts.
- Business rules must state when newest wins versus prompting users.
- Migrations affect real data.

**This is new information.** Never blindly label omitting sync on day one "bad-decision debt." Now assess **current change cost**, data risks, and evolutionary paths.

### 18.8. Signals to Inspect After Improvements

| Dimension | Signal |
| --- | --- |
| **Rule change cost** | Edit points per policy change, PR turnaround for comparable edits |
| **Quality** | Permission bugs and regressions, API verification completeness |
| **Feedback reliability** | CI duration, re-run counts, flaky test rates |
| **Workflow** | Work item age in Review, cycle time for comparable PBIs, specialist blockers |
| **Learning capability** | More teammates able to understand and edit the module; clear documented decisions |
| **Product value** | Learners resume the right lesson faster and safer with less lost progress |

Never claim success merely because **class counts fell or commit counts rose**. What matters is **lowering change costs while delivering value and protecting quality**.

## 19. Measuring Change Costs Without Turning Metrics into Bad Targets

### 19.1. Signals Available for Use

| Signal | Reading guidance | Limitations |
| --- | --- | --- |
| **Cycle time** | Elapsed time from start to Done per definition | Affected by PBI size, shifting needs, and WIP |
| **Work item age** | How long an unfinished item has sat in flow | Does not explain root causes without context |
| **Throughput** | Completed items per time window | Many tiny tickets do not equal high value |
| **WIP** | Concurrent active items | Cutting WIP won't fix architecture if bottleneck lies elsewhere |
| **PR/review wait time** | Queue waiting for integration | Separate active review from waiting on approvers |
| **CI duration and flake rate** | Latency/reliability of feedback loops | Fast pipelines skipping vital tests are bad signals |
| **Regressions** | Quality after changes | Counts depend on traffic and reporting habits |
| **Change blast radius** | Modules/contracts requiring review | Single-file counts miss actual difficulty |
| **Release/recovery stability** | Risk when shipping to users | Requires clear incident definitions in context |
| **User outcomes** | Does the product still deliver value post-change? | Cannot be inferred from technical metrics alone |

Some organizations track **DORA**-aligned indicators like lead time for changes, deployment frequency, change failure rate, and time to restore. These give **delivery-system signals**, yet do not measure specific debt items directly and must never rank individuals. Metric names and definitions should align with organizational standards.

### 19.2. Before–After Measurement Must Compare Comparable Work

Suppose average cycle time drops from 9 days to 6 days after refactoring. That **does not prove** refactoring was the sole cause. Ask:

- Were pre/post PBIs comparable in type and complexity?
- Were there fewer incidents or vacations?
- Did the Product Owner clarify requirements earlier?
- Did the team reduce WIP simultaneously?
- Did DoD quality standards stay constant?
- Are new undetected regressions hiding?
- Does the trend hold across multiple cycles?

**An improvement experiment should state hypotheses, observation criteria, and confounders**, not cherry-pick whichever metric rose.

### 19.3. Assessing the Value of Defect Prevention

When refactoring and tests **prevent incidents**, calculating exact "dollars saved" is rarely credible without knowing whether an incident would have occurred. You can:

- Document **risk categories** brought under control.
- Note previously uncovered bugs caught by new tests.
- Monitor comparable incidents over an appropriate window.
- Evaluate potential user impact if unmitigated.
- Avoid fabricating unsupported financial savings claims.

Intellectual honesty under uncertainty makes engineering proposals more credible.

## 20. Communicating Debt to the Product Owner and Stakeholders

### 20.1. Avoid Speaking Only in Source-Code Jargon

Statements like "we need to refactor the domain service due to abstraction leaks" may be technically accurate yet fail to explain priority.

Translate into:

> "Access policies are currently checked in four places. Adding new course tiers risks inconsistent updates and exposed content. Three upcoming backlog items touch this area. We propose consolidating the rule into one tested policy, migrating endpoint by endpoint, to reduce risk and make upcoming changes safer to finish."

Cover:

- **Risks to users or value delivery**.
- **Observed evidence**.
- **Options** and trade-offs.
- **Investment scope**, uncertainty, and review points.
- **Non-negotiable quality conditions**.
- **Impact on the backlog** and near-term plans.

### 20.2. Do Not Use Debt as a Shield Against Shipping Product

Developers must not turn stylistic disagreements into emergencies. Equally, Product Owners must not ban improvements claiming "customers don't see the code."

Both sides ask together:

> "If left unaddressed, which specific values or risks suffer, and over what timeframe? If addressed, can we define a small, verifiable improvement slice?"

This is a **product decision and change-capability problem**, not an adversarial debate of "features vs. engineering."

### 20.3. Be Transparent About Uncertainty Instead of Promising Guaranteed ROI

When only a few PRs provide evidence, say:

> "We estimate structural cleanup will noticeably cut repetitive effort on upcoming PBIs, though exact savings remain uncertain. We propose trialing it on one endpoint first, observing review time, tests, and side effects before expanding."

A small, bounded experiment with clear stopping rules is far easier to approve than "rewrite everything because current architecture is bad."

## 21. Misconceptions and How to Handle Them

| Misconception | Why it falls short | Better perspective |
| --- | --- | --- |
| "All ugly code is urgent debt." | Tastes vary; impact depends on usage/change frequency. | Describe cost mechanisms and risks with concrete examples. |
| "Unbuilt features are technical debt." | Deferring future scope can be wise. | Separate product scope from costs caused by current design. |
| "All debt must be repaid immediately." | Repayment cost may exceed near-term benefit. | Prioritize by risk, touch frequency, and value. |
| "Debt accrues interest daily at a fixed rate." | Costs depend on real edits and context. | Model scenarios with assumptions and watch triggers. |
| "Agile means code fast, fix later." | Technical quality sustains long-term adaptability. | Ship small slices, test, and refactor continuously. |
| "Evolutionary design means ignoring architecture." | Hard-to-reverse choices require early review. | Design just enough with clear boundaries and risks. |
| "Microservices automatically erase debt." | Distributed systems add contracts, ops, and coordination. | Pick architecture by real needs and change costs. |
| "Full rewrites are always cleaner than fixing old code." | Big-bang rewrites delay value and recreate old bugs. | Prefer incremental transition where feasible. |
| "High coverage means zero debt." | Tests may lack assertions, couple tightly, or rely on weak CI. | Verify test quality and actual adaptability. |
| "Green CI is enough to be Done." | Pipelines check only configured steps. | Uphold full DoD and remaining risk checks. |
| "Debt is the fault of whoever wrote the original code." | Past choices may have fit past information. | Improve systems and share ownership and knowledge. |
| "Only Developers decide when to repay debt." | Backlog ordering affects product value. | Developers supply evidence and options; PO orders Product Backlog in Scrum. |
| "PO wants speed, so skip security checks." | Quality obligations do not vanish under deadlines. | Trim scope or change approaches, never mandatory guardrails. |
| "Dedicating 20% every Sprint always suffices." | Needed investment varies with risk and context. | Use flexible, transparent policies reviewed periodically. |
| "Counting smells produces a priority list." | Impacts differ wildly across code areas. | Combine edit frequency, hotspots, incidents, and dependencies. |
| "Refactoring means fixing anything unsightly while nearby." | Breeds scope creep and risk. | Keep refactors small, purposeful, and test-backed. |
| "New bugs after refactoring prove we shouldn't refactor." | Often stems from missing safety nets or oversized scope. | Analyze root causes and improve process and verification. |
| "Higher throughput means debt fell." | Can reflect smaller tickets or lowered quality. | Read flow alongside defects, DoD, and outcomes. |

## 22. Quick Decision Process for a Debt Item

### 22.1. Six Questions Before Acting

1. **What is actually blocking us?** Behavior, structure, tests, dependencies, or a pending decision?
2. **Who is affected?** Users, dev team, operations, or multiple teams?
3. **What evidence exists?** Incidents, PRs, wait times, repeated edits, or product metrics?
4. **What happens if left unaddressed?** Risk and cost across the relevant timeframe?
5. **What is the smallest verifiable step?** Tests, refactoring, decoupling, pairing, or incremental migration?
6. **When will we review outcomes?** Which quality, flow, and outcome signals will we watch?

### 22.2. Selection Flowchart

```mermaid
flowchart TD
    A["Identify suspected debt item"] --> B["Gather evidence on risk and change cost"]
    B --> C{"Urgent safety/compliance risk?"}
    C -->|Yes| D["Prioritize user protection; act per policy"]
    C -->|No| E{"High-value changes hitting this area soon?"}
    E -->|Yes| F["Compare pay before / during PBI / defer with guardrails"]
    E -->|No| G{"High ongoing maintenance or current risk?"}
    G -->|Yes| F
    G -->|No| H["Log and set review triggers as needed"]
    F --> I["Pick small improvement slice + tests + CI"]
    D --> I
    I --> J["Inspect quality, flow, and side effects"]
    J --> K["Keep, expand, adjust, or stop"]
    H --> L["Update backlog as context shifts"]
    K --> L
```

This is a **heuristic**, not a replacement for professional judgment, incident procedures, or product decisions. Safety, sensitive data, and finance demand appropriate controls.

## 23. Practical Checklists

### 23.1. When Identifying Technical Debt

- [ ] Clearly name the code/process area and **cost mechanism**.
- [ ] Distinguish bugs, unbuilt scope, smells, and real debt.
- [ ] Cite one or two relevant change examples or incidents.
- [ ] Identify **user risks and mandatory standards**.
- [ ] Check whether near-term PBIs touch this area.
- [ ] Record assumptions and unknowns.

### 23.2. When Prioritizing

- [ ] Weigh failure likelihood and impact, not edit frequency alone.
- [ ] Compare repayment cost, cost of delay, and relevant timelines.
- [ ] Consider small slices, pay-when-touched, and intentional deferral.
- [ ] Communicate impact on Product Goal/Sprint Goal clearly in Scrum.
- [ ] Avoid enforcing rigid fixed capacity percentages across every Sprint.
- [ ] Never lower DoD standards to "make room" for features.
- [ ] Set review triggers on deferred items.

### 23.3. When Repaying Debt

- [ ] Understand existing contracts, data, and safety constraints.
- [ ] Add protective tests or checks before risky edits.
- [ ] Break scope into small, integratable steps.
- [ ] Separate behavior-preserving refactors from bug fixes/business changes.
- [ ] Review according to risk with domain-knowledgeable reviewers.
- [ ] Keep CI reliable; never re-run red tests to mask issues.
- [ ] Include compatibility and recovery plans for migrations.
- [ ] Never claim migrating one endpoint cleared debt system-wide.
- [ ] Spread knowledge rather than creating new single-expert silos.

### 23.4. After Improving

- [ ] Check whether subsequent change costs actually fell.
- [ ] Monitor regressions, security risks, and operability.
- [ ] Interpret flow metrics in proper context.
- [ ] Confirm Increments pass DoD and user outcomes do not degrade.
- [ ] Update the debt register and Product Backlog if ordering shifts.
- [ ] Keep, expand, or halt based on evidence.

This checklist is a **discussion aid**, not a bureaucratic approval gate forcing every edit through heavy ceremony.

## 24. Applied Exercises

### Exercise 1 — Technical Debt or Not?

Classify each situation as **potential technical debt, bug/risk requiring action, unbuilt scope, or good-enough design choice**, and explain why:

1. The platform lacks multi-device sync because demand is unproven.
2. Authorization rules are copy-pasted across five frequently changing APIs.
3. A bug lets one account read another learner's progress.
4. A module has class names a reviewer dislikes, yet rarely changes and has tests.
5. CI pipeline has three flaky tests forcing constant re-runs.
6. Only one person holds security clearance to run production migrations, with no backup.
7. The team has not built scaling infrastructure for one million users while testing with a small pilot group.

### Exercise 2 — Principal/Interest Metaphor

A debt item is estimated at **24 hours** to resolve. Each comparable change incurs roughly **3 extra hours**; the team expects **10 changes** over the relevant horizon.

Compute assumed extra cost, compare with fix cost, and name at least **five factors making the calculation uncertain**. If only two changes remain before retiring the module, does the decision change? What if the module carries severe data risk?

### Exercise 3 — Deliberate vs. Inadvertent Debt

One team deliberately uses a simple structure to ship a validated MVP and schedules a review when multi-device demand emerges. Another team skips all tests to hit a deadline without reviewing risks.

Analyze both via the **Technical Debt Quadrant**, naming assumptions to record and why not every technical delay counts as "prudent debt."

### Exercise 4 — Designing a Debt Register

Assume a system with:

- Flaky CI.
- Pricing logic duplicated across three modules.
- Only one team member able to deploy releases.
- A long function in a rarely edited code area.

Build a table listing **cost mechanism, evidence to gather, risk, handling option, review trigger, and preliminary priority**. Explain why line count alone fails.

### Exercise 5 — Protected Refactoring

Using the `CourseAccessPolicy` example, list:

1. Business tests needed before unifying endpoints.
2. API-layer tests needed with accounts A/B.
3. Why extracting one shared helper alone does not guarantee safety.
4. How to slice migrating four endpoints incrementally.
5. What to monitor after integrating each slice.

### Exercise 6 — Technical Investment Decision

The Product Owner wants two new course plan types next Sprint. Developers estimate copying logic again takes one day less, yet risks missing access checks. The alternative is adding a verification/consolidation step first.

Write a short proposal **without saying "ugly code,"** covering value, risk, both options, review point, and non-negotiable standards.

### Exercise 7 — Avoiding a Big-Bang Rewrite

A team proposes halting features for three months to rewrite the entire progress service. No baselines exist for defects, wait times, or edit friction.

Propose steps for **hotspot discovery, characterization tests, seam selection, and incremental slicing**, plus conditions under which a large replacement might actually make sense.

### Exercise 8 — Reading Flow Metrics Cautiously

Post-refactor, a team reports:

| Metric | Before | After |
| --- | ---: | ---: |
| Average cycle time | 10 days | 7 days |
| Average PR review wait | 3 days | 1 day |
| DoD-compliant PBIs per Sprint | 6 | 8 |
| Post-release regressions | 1 | 5 |

Analyze positive and negative signals, confounding factors, and next verification steps. Why can you not conclude "debt successfully repaid" from cycle time alone?

### Exercise 9 — Hard-to-Reverse Data Debt

The product wants to change the progress key from simple `courseId` to `learnerId`, `courseId`, and device. Many legacy records exist and multiple clients call the current API.

Outline a safe plan covering **schema/migration, compatibility, data tests, access control, rollback/recovery, and legacy removal criteria**. Why is this unlike renaming a variable?

### Exercise 10 — Retrospective on Cost of Change

Over the last three Sprints, PBIs piled up in Review at Sprint end and Developers repeatedly edited the same rule in three places. Propose **one or two experiments** for next Sprint, including:

- Hypothesis for lowering change cost.
- Small actionable step.
- Owner and collaborators.
- Before–after signals.
- Quality/DoD guardrails.
- Review point and stopping criteria.

## 25. Core Knowledge Summary

**Technical debt is a metaphor for design or process choices that make future changes costlier or riskier.** "Principal" is the effort to improve that choice; "interest" is the extra effort/risk incurred when continuing to build on it. Neither **grows by one universal formula** nor supports fabricated exact monetary figures without evidence.

**Evolutionary design** neither predicts every future requirement nor abandons architecture. It builds good-enough solutions, stays testable, spots rising change costs, and **improves incrementally alongside demand and data**. Debt may be taken deliberately and accepted sensibly, provided risks, review triggers, and mitigation plans remain transparent.

To manage debt, **distinguish engineering issues from bugs and unbuilt scope; articulate cost mechanisms; prioritize by risk, change frequency, and product goals; take small repayment slices; strengthen tests, CI, and safe refactoring; and monitor real outcomes**. Hard-to-reverse choices like data migrations and security demand extra care.

In **AGILE_DEVELOPMENT**, technical debt does not oppose value delivery. Managing debt well helps Scrum Teams and Kanban/XP teams **keep change costs low enough to respond early to users, deliver quality Increments, and continuously improve**. The goal is not a "spotless" codebase, but **sustainable, justified, and safe software changeability**.

## References

1. [Ward Cunningham — Technical Debt (C2 Wiki)](https://wiki.c2.com/?TechnicalDebt) — origin of the technical debt metaphor in software development.
2. [Martin Fowler — TechnicalDebt](https://martinfowler.com/bliki/TechnicalDebt.html) — understanding the debt metaphor and ongoing cost of change.
3. [Martin Fowler — TechnicalDebtQuadrant](https://martinfowler.com/bliki/TechnicalDebtQuadrant.html) — prudent/reckless and deliberate/inadvertent classification.
4. [Martin Fowler — DesignStaminaHypothesis](https://martinfowler.com/bliki/DesignStaminaHypothesis.html) — design investment and sustaining change velocity.
5. Martin Fowler, *Refactoring: Improving the Design of Existing Code*, 2nd edition (2018) — small structural change techniques with behavior verification.
6. Philippe Kruchten, Robert L. Nord & Ipek Ozkaya, *Managing Technical Debt: Reducing Friction in Software Development* (2019) — identifying, assessing, and managing technical debt organization-wide.
7. Adam Tornhill, *Software Design X-Rays: Fix Technical Debt with Behavioral Code Analysis* (2018) — using change history and hotspots to prioritize improvements.
8. Kent Beck & Cynthia Andres, *Extreme Programming Explained: Embrace Change*, 2nd edition (2004) — incremental design, refactoring, TDD, CI, and collaboration.
9. Mary & Tom Poppendieck, *Lean Software Development: An Agile Toolkit* (2003) — eliminating waste, delivering value, and keeping adaptability.
10. [The Scrum Guide](https://scrumguides.org/scrum-guide.html), November 2020 edition — Product Backlog, Sprint Backlog, Developers, Increment, and Definition of Done.
11. [Manifesto for Agile Software Development](https://agilemanifesto.org/) and [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — frequent delivery, attention to good design, and responding to change.
12. [Kanban Guide](https://kanbanguides.org/english/) — WIP, work item age, cycle time, throughput, and workflow improvement.
13. [DORA — DevOps Research and Assessment](https://dora.dev/) — research and guidance on software delivery performance, metrics, and improvement capability.
