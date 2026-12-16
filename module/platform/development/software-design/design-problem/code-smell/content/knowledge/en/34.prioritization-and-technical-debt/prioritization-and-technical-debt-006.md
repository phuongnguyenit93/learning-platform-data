# Planning Improvements in Verifiable Incremental Steps

## Learning Objectives

After this lesson, you will be able to:

- Turn a code smell or technical debt item into a **problem with concrete impact**, rather than merely dropping a smell name into the backlog.
- Distinguish signals, verified risks, maintenance costs, and hypotheses needing further investigation.
- Estimate priority based on business impact, likelihood, blast radius, change frequency, and evidence confidence.
- Weigh cost of delay, fix cost, technical dependencies, and timing for improvement.
- Choose among immediate refactoring, risk containment, monitoring, time-bounded acceptance, or retiring unused code.
- Break a large improvement into small steps with clear goals, scope, verification, and stop criteria.
- Plan safely with characterization tests, contract tests, feature flags, migrations, and rollbacks when appropriate.
- Measure before/after outcomes through behavior, defects, change fan-out, feedback time, and cost of change.
- Write a debt item with enough context so others understand why it matters, who owns it, and when to revisit it.
- Adjust plans when new evidence appears instead of blindly completing an outdated plan.

## 1. From a Code Smell to an Improvement Decision

A code smell is a signal that structure may make code hard to understand, test, or change. A technical debt item describes the cost and risk arising from an existing design, implementation, or process choice.

The two concepts relate, yet are not identical:

- Having a smell does not automatically create debt worth prioritizing now.
- Technical debt does not always surface as a clear smell inside one class.
- Ugly code that rarely changes, has narrow impact, and has good tests may not need refactoring yet.
- A fairly tidy boundary lacking contract tests or safe migration can still carry huge risk.

**Improvement planning does not start by ranking smell names.** Start by asking: if the status quo stays, what could happen, to whom, in which scenario, and what evidence shows it matters?

For example, instead of writing:

> Refactor Large Class in OrderService.

Write:

> Every time the discount rule changes, the team must edit both checkout and invoice. Twice they produced different totals because an exemption branch was missed. In recent edits, checkout tests had to spin up invoice persistence. We must verify discount policy ownership and reduce the risk of the two flows applying different rules.

The second description can be verified, estimated, and broken into work. It also allows the team to falsify the hypothesis if checkout and invoice genuinely have different policies.

## 2. Distinguishing Signals, Problems, Risks, and Debt

| Concept | Question | Example |
| --- | --- | --- |
| **Signal** | What do we observe? | A class has many methods and high fan-out |
| **Suspected smell** | Which structure might cause risk? | Large Class or mixed responsibilities |
| **Verified problem** | What evidence shows real friction? | Pricing tests must boot the email adapter and database |
| **Risk** | What could happen if left unaddressed? | Pricing edits might accidentally break invoice delivery |
| **Technical debt** | Which cost is being paid or will be paid? | Each policy change edits multiple places and requires manual reconciliation |
| **Action** | Which small step reduces risk? | Extract pure policy and protect contracts before migrating callers |

A metric crossing a threshold may be just a signal. A bug that occurred is evidence of consequences, yet root cause must be confirmed before picking a solution. Never log an unverified hypothesis as "confirmed debt."

### 2.1. Record Confidence Level

A simple three-level scale works well:

- **High:** reproduction, tests, or incidents plus code paths confirm the cause.
- **Medium:** multiple signals point the same way, yet consequences are not reproduced.
- **Low:** only a metric warning or review comment exists so far.

Confidence shapes the next step. A high-consequence risk with low evidence may warrant a short investigation task before refactoring. A moderate-consequence issue reproduced multiple times may be clear enough to schedule a fix.

## 3. Technical Debt: Current Cost and Compounding Cost

Technical debt can be pictured like a loan:

- **Principal:** the effort required to fix the structure or upgrade the platform.
- **Interest:** the recurring cost of working around current limits—extra test setup, multi-spot edits, bug handling, slow reviews, or delayed features.

This metaphor helps discussion, yet should not be turned into a fake-precision dollar figure. Some debt has large principal yet low interest because the area rarely changes. Small debt can have high interest if it sits on a payment path modified every week.

### 3.1. Common Types of Debt

| Debt Type | Example | Potential Cost |
| --- | --- | --- |
| Design and responsibility | Long Method, Large Class, Feature Envy | Hard to understand, hard to test, accidental behavior edits |
| Duplicated rules | Duplicate Code, Repeated Conditionals | Copies diverge after updates |
| Architecture and dependencies | Cycles, Inappropriate Intimacy, Shotgun Surgery | Cascading edits, hard to deploy independently |
| Testing | Missing characterization/contract tests, flaky tests | Slow feedback, hard-to-catch regressions |
| Data and migration | Schemas without compatibility path | Hard rollbacks, corrupted historical data |
| Dependencies and platform | Outdated libraries, end-of-life runtime | Vulnerabilities, rising upgrade costs |
| Operations | Missing observability, unsafe retries | Incidents hard to diagnose and recover |
| Process and knowledge | Unclear ownership, stale documentation | Slow decisions, single-person bottlenecks |

Not every unfinished task is technical debt. An unbuilt feature is product backlog. It becomes debt when current choices add future maintenance cost/risk or when missing technical groundwork makes later changes harder and riskier.

### 3.2. Intentional vs. Accidental Debt

**Intentional debt** can be accepted to meet a deadline or learn, provided the team understands the trade-off, bounds scope, and sets a revisit date/condition.

**Accidental debt** arises when teams miss consequences, lack domain understanding, or let workarounds pile up untracked.

Both require management. Intentional debt does not mean forgetting it; accidental debt does not mean rewriting the entire system overnight.

## 4. Bounding Prioritization Scope

Before scoring, describe the debt at a small enough scope to make decisions.

A good item typically specifies:

- Affected business flow or module.
- Suspected smell/risk.
- Concrete behavior or change exposing the problem.
- Users, systems, or teams bearing consequences.
- Evidence collected so far.
- Unknowns needing verification.
- Action capable of lowering risk.
- How outcomes will be verified.

Avoid overly broad items like "clean up legacy," "fix architecture," or "refactor all services." They lack clear starting points and rarely have completion criteria.

### 4.1. One Item Should Have One Primary Outcome

For example, if both checkout and invoice compute discounts:

- Item A: verify whether both flows share the same discount policy.
- Item B: protect current behavior with tests.
- Item C: extract an owned policy and migrate checkout.
- Item D: migrate invoice and remove the old implementation once no callers remain.

These can form an epic with multiple items. Splitting lets the team track progress and stop after any step if the two flows turn out to have different semantics.

## 5. Evaluating Priority Across Multiple Dimensions

No single prioritization formula fits every organization. A pragmatic approach examines these dimensions.

### 5.1. Business Impact

If a defect happens, what is affected?

- Money, data, access permissions, or integrity.
- User experience.
- SLAs, operations, or recoverability.
- Compliance, auditing, or reporting.
- Ability to ship key features.

### 5.2. Likelihood

- Has this issue happened before?
- Is the code path called frequently?
- Does the module change often?
- Are there race conditions or edge states?
- Can existing tests catch the defect?

### 5.3. Blast Radius

- One method, one class, or multiple modules?
- How many consumers/callers exist?
- Are historical data or public APIs involved?
- Can errors propagate via events, jobs, or external systems?

### 5.4. Change Frequency and Interest Cost

- How many times did the module change over a relevant window?
- Does each change require editing multiple places?
- Do test setup/reviews/debugging incur repeated effort?
- Do similar bugs keep returning?
- Is the debt blocking a concrete roadmap item or only a hypothetical scenario?

### 5.5. Fix Cost and Difficulty

- Is data migration required?
- Must APIs or event schemas change?
- Can it deploy compatibly in incremental steps?
- Are tests strong enough to protect behavior?
- Does it depend on other teams or releases?
- Does fixing introduce downtime or rollback risk?

### 5.6. Timing and Cost of Delay

Debt may not need action if no related changes are coming. Yet if the roadmap is about to touch that exact code, fixing before or during the feature can be cheaper.

Ask:

- Will any upcoming feature modify this area?
- Is there a legal or security deadline?
- Does an upcoming release/migration create a safe window?
- If deferred by one quarter, what is the recurring cost?
- If fixed right now, what product work gets pushed back?

## 6. Priority Matrices and How to Use Scores

Each dimension can be scored 1–5 to aid discussion. This is a team convention, not a scientific measurement.

| Score | Impact If Broken | Likelihood | Scope |
| ---: | --- | --- | --- |
| 1 | Minor, easy workaround | Rare, no signals | Single internal point |
| 2 | Inconvenience or small rework | Occasional | One class/feature |
| 3 | Affects one important flow | Repeating signals | Multiple classes in one module |
| 4 | Affects multiple flows or key data | Reproduced or occurred multiple times | Multiple modules/consumers |
| 5 | Risk of lost money, wrong data, permission breach, or outage | Ongoing or highly reproducible | System-wide / broad customer impact |

Add two separate fields:

- **Confidence:** low, medium, high.
- **Cost to fix:** low, medium, high; state assumptions clearly.

Do not multiply scores and sort the backlog as if 64 is strictly twice as dangerous as 32. Scores assist relative comparison, while real decisions require reading evidence and constraints.

### 6.1. Simple Risk Matrix

| Impact / Likelihood | Low | Medium | High |
| --- | --- | --- | --- |
| Low | Monitor | Schedule opportunistically | Small fix if cost is low |
| Medium | Time-bounded monitor | Plan for near term | Prioritize handling |
| High | Investigate early, mitigate | High priority | Handle now or apply containment |

Blast radius and confidence can alter the choice. A high-impact risk with unclear likelihood needs investigation or containment. A medium risk whose code an upcoming feature will edit anyway can fold into that feature.

### 6.2. Distinguish Priority from Urgency

- **Priority** reflects relative value compared to other work.
- **Urgency** reflects time windows or consequences of waiting.
- **Effort** reflects resources needed.
- **Confidence** reflects assessment reliability.

Small effort does not automatically make a task important. High impact does not automatically demand a full rewrite; containment can lower risk faster.

## 7. Comparing Debt Items in a Sample Backlog

Suppose the team has three candidates:

| Item | Evidence | Impact | Likelihood | Fix Cost | Confidence |
| --- | --- | ---: | ---: | --- | --- |
| A — Duplicated discount rules | Twice checkout and invoice produced different totals; code holds two policy copies | 4 | 4 | Medium | High |
| B — High-complexity parser | Many branches yet grammar tests exist, few bugs, rare changes | 2 | 1 | High | Medium |
| C — Flaky payment tests | Fails when run in parallel; shared state and external sandbox | 4 | 3 | Medium | Medium |

Interpretation:

- A has real defects and recurrence potential; protect behavior and clarify policy ownership.
- B has standout metrics yet no evidence of significant maintenance cost; keep and monitor.
- C has major impact yet mixes test isolation and external sandbox issues; reproduce to split into small actions.

You do not have to follow a rigid A-then-C order. If payment tests block a release, containment on C may come first while A is scheduled for refactoring. Release schedules and dependencies also shape the decision.

## 8. Choosing a Response: Refactor, Containment, Monitor, Accept, or Retire

Not every debt item calls for a refactoring project.

| Option | When Appropriate | Example |
| --- | --- | --- |
| **Refactor** | Verified structural issue with clear risk-reduction benefit | Extract duplicated discount policy |
| **Containment** | Risk must drop fast while full refactoring is unsafe | Add boundary validation/guards and alerts |
| **Monitor** | Signals exist yet evidence is thin or current cost is low | Track churn and defects in the parser |
| **Accept temporarily** | Intentional trade-off with clear deadline and owner | Keep temporary adapter for a migration |
| **Retire** | Code/feature is unused and safely removable | Remove legacy endpoint after confirming zero consumers |
| **Replace** | Current foundation no longer fits and upkeep exceeds replacement | Replace unsupported library |
| **Investigate** | High potential risk yet root cause unclear | Reproduce race condition before picking a fix |

### 8.1. When to Refactor Now?

- Recurring defects or confirmed data errors exist.
- An upcoming change forces edits to that code area.
- Interest cost is clearly climbing.
- Tests exist or a safety net can be built before editing.
- Scope can be bounded and rolled back safely.

### 8.2. When to Investigate First?

- Only metrics or general impressions exist.
- Copies might belong to different bounded contexts.
- Callers or API consumers are unknown.
- Transactions, historical data, or side effects are not understood.
- Fix cost could be huge if the hypothesis is wrong.

### 8.3. When to Keep As-Is?

- No evidence of consequences or recurring cost exists.
- Code is stable, adequately tested, and off the roadmap.
- Refactoring creates greater risk than current benefit.
- A revisit trigger can be recorded for later.

Keeping code as-is requires rationale and revisit conditions, not indefinite neglect.

## 9. End-to-End Example: Prioritizing Fixes for Scattered Discount Rules

A sales system has three modules:

- **checkout:** calculates displayed pricing before ordering.
- **invoice:** finalizes totals and persists invoices.
- **reporting:** aggregates revenue and discounts.

Suppose discount rules are implemented separately in checkout and invoice. Reporting reads finalized data, yet one legacy report recalculates discounts from order base amounts.

Over the past three months, the team recorded:

- Two bugs from checkout and invoice handling expired coupons differently.
- Every coupon condition edit forced changes and tests in both modules.
- Historical report numbers can shift when current logic updates.
- No test confirms finalized discount snapshots.
- A new loyalty feature next month is expected to reuse the same discount policy.

This is a priority candidate due to past bugs, repeated change fan-out, and an upcoming feature touching the same area. Still, the team must verify whether checkout and invoice truly share semantics—especially coupon lock timing and price snapshots.

### 9.1. Writing the Problem Statement

**Current state:** checkout and invoice have two nearly identical implementations for coupon eligibility and discount calculation. Reporting has a recalculation path for a legacy report.

**Impact:** the two flows can produce different totals; rule changes force multi-place updates; historical figures can be recomputed.

**Evidence:** two logged incidents, two code blocks sharing predicates, recent commits routinely touching both checkout and invoice.

**Unknowns:** coupon lock timestamp, promotion stacking order, rounding rules, and how the legacy report reads data.

**Goal:** one clear owner for policies applied to new transactions; invoice persists result snapshots; historical reports read finalized data.

### 9.2. Defining Success Criteria Before Editing

- Identical inputs and policy version produce identical results in checkout and invoice creation.
- Expired-coupon rules have boundary tests.
- Invoices store discount amounts and policy/version metadata needed to explain results.
- Historical reports do not recalculate using current policies.
- Consumers depend only on appropriate public contracts.
- No new dependency cycles appear.
- Payment/invoice-commit flows retain transaction and idempotency behavior.
- A new policy change has one owner and one core rule test suite.

These criteria define target outcomes. They do not demand that every future edit touch only one file.

## 10. Planning in Small, Verifiable Slices

### Step 1 — Bound Scope and Ownership

- List all coupon-rule implementations.
- Read callers, tests, configuration, and inputs.
- Determine which module owns the discount policy.
- Distinguish checkout quotes, invoice snapshots, and historical reports.
- Record unaligned semantics.

**Verification:** caller map and rule-comparison table reviewed; no unknowns hidden inside assumptions.

### Step 2 — Build a Safety Net for Current Behavior

- Write characterization tests for valid, expired, ineligible, and capped-discount coupons.
- Add tests for promotion order and rounding.
- Save representative fixtures for finalized invoices.
- Document current differences between checkout and invoice rather than forcing a single expected value prematurely.

**Verification:** tests reproduce legacy behavior; known differences are documented and have an owner deciding semantics.

### Step 3 — Lock the Policy Contract

Design meaningful inputs/outputs:

- Required customer eligibility or segment.
- Coupon and evaluation timestamp.
- Currency/amounts with explicit units.
- Policy version or config snapshot.
- Discount breakdown and calculated total.

Do not pass HTTP requests, repositories, or PDF renderers into the policy if rules do not need them.

**Verification:** consumers can invoke the contract with explicit data; policy holds no reverse dependencies on checkout, invoice, or reporting.

### Step 4 — Extract Policy While Preserving Behavior

- Create the policy implementation in the chosen owner.
- Keep existing semantics during the first structural step.
- Run parity tests between old and new implementations on representative fixtures.
- Do not change promotion order or rounding at the same time.
- If the two modules genuinely differ, stop merging and clarify bounded contexts.

**Verification:** identical inputs yield equivalent results per agreed rules; any remaining differences are explained.

### Step 5 — Migrate One Consumer

- Migrate checkout or invoice creation first, whichever has the stronger safety net.
- Use the new contract.
- Add controlled logs/metrics to compare outcomes if the system supports it.
- Keep a rollback path during observation.
- Avoid writing data twice or charging payments twice if running two paths in parallel.

**Verification:** migrated consumer passes tests, comparisons match expected behavior, and no duplicate side effects occur.

### Step 6 — Migrate Remaining Consumers and Snapshots

- Migrate the second consumer once the first step is stable.
- When an invoice finalizes, persist discount amounts/breakdowns and policy version.
- Enforce that historical reports read snapshots.
- Never use current policies to rewrite finalized transactions.

**Verification:** re-reading old invoices yields original results; historical reports stay unchanged when current policy updates.

### Step 7 — Remove Old Implementations

- Search callers, dependency-injection registrations, reflection, and scheduled jobs.
- Confirm zero remaining consumers of old calculators.
- Delete legacy code and redundant duplicate tests.
- Keep contract tests and necessary historical tests.

**Verification:** builds/tests pass; dependency graph holds no calls to old code; no duplicate rules remain active.

### Step 8 — Re-measure and Close the Item

Compare:

- Places owning discount rules.
- Modules edited per policy change.
- Bugs from checkout-vs-invoice mismatches.
- Test/feedback time and stability.
- Dependency direction and contract coverage.
- Any new operational/coordination cost.

**Verification:** initial success criteria met or exceptions explained; document results and residual risks.

## 11. Protecting Each Step with Tests and Deployment Mechanisms

A solid plan makes clear how each step is verified safe.

### 11.1. Characterization Tests

Use when current behavior is not fully understood. Tests record existing outputs so refactoring does not inadvertently alter semantics.

Never lock known bugs in as permanent behavior. If current output is wrong, separate two tasks:

1. Refactor structure while preserving behavior in a controlled step.
2. Fix behavior per business requirements and intentionally update tests.

If the bug needs immediate fixing, perform the behavior change first, clearly noting it is no longer a pure refactoring.

### 11.2. Contract and Integration Tests

Use contract tests when multiple consumers rely on a public API/event. Use integration tests to guard databases, transactions, serialization, or message brokers.

Do not swap integration tests for fakes when the goal is verifying real SQL or transactions.

### 11.3. Feature Flags and Rollout

Feature flags help roll out calculation or adapter changes by user cohort. Yet flags create extra state and code paths to manage.

Before using one, define:

- Which behavior the flag controls.
- Who has permission to toggle it.
- Activation criteria by tenant, percentage, or environment.
- Metrics to watch while enabling.
- Rollback conditions.
- When the flag and old code will be deleted.

Skip flags for small internal changes that deploy compatibly in one release without cohort rollout.

### 11.4. Shadow Comparison

In some systems, a new policy can run in observation-only mode to compare against the current policy, provided extra runs create zero side effects.

- Do not charge payments twice.
- Do not write invoices or emit events from the shadow path.
- Compare normalized outputs.
- Log mismatch categories and severity.
- Protect sensitive data in logs.

Shadow mode does not replace tests; it adds evidence from live data.

### 11.5. Rollback and Roll-Forward

Not every migration rolls back cleanly. Once new data is persisted or events emitted, rolling back code may not undo side effects.

Plans should distinguish:

- Binary/config rollback.
- Roll-forward via data-repair migrations.
- Reconciliation checks.
- Compensating actions for irreversible side effects.

Pick the strategy before deploying—never wait for an incident to decide.

## 12. Managing Dependencies Between Steps

Some tasks can only start after prerequisites finish.

Example:

| Task | Dependency | Parallelizable? |
| --- | --- | --- |
| Reproduce bugs and map rules | None | Can run alongside independent caller checks |
| Lock semantics and owner | Rule map | Should not be skipped |
| Write characterization tests | Understand current behavior | Parallelizable per consumer |
| Design policy contract | Semantics and owner | Reviewable alongside test design |
| Migrate checkout | Contract and safety net | Migrate consumers sequentially if sharing data |
| Migrate invoice | Contract and snapshot design | Can prep early, roll out after checkout |
| Migrate historical reports | Snapshot/read model | Depends on invoice snapshots existing |
| Delete old implementation | All callers migrated | Never do early |
| Measure outcomes | Rollout steps complete | Requires identical baseline scope |

Avoid splitting work into too many parallel branches editing the same contract or file. Merge conflicts and integration overhead can outweigh speed gains.

## 13. Definition of Done for an Improvement

Do not close an item just because a PR merged. Use criteria suited to its scope.

### 13.1. Behavior

- Critical behaviors have matching tests or evidence.
- Boundary cases and error paths are checked.
- No unapproved out-of-scope business changes slipped in.

### 13.2. Design

- Ownership and boundaries are clearly documented.
- Dependency direction introduces no new cycles.
- No remaining copies of the same rule in migrated spots.
- New abstractions have real contracts and callers.
- No new Middle Man or unowned `common` modules created.

### 13.3. Delivery and Operations

- Migration/backward compatibility verified.
- Required logs/metrics in place.
- Rollback or roll-forward defined.
- Old feature flags removed on schedule.
- Owners know how to operate and handle failures.

### 13.4. Evidence

- Before/after baselines saved.
- Test reports confirm tests were genuinely discovered and executed.
- Target metrics moved as intended or deviations explained.
- Residual risks recorded clearly.
- Decisions and trade-offs captured in debt items/ADRs when appropriate.

## 14. Measuring Results: Beyond Counting Lines Removed

Refactoring can raise LOC by adding types, tests, and contracts. That does not mean quality dropped.

Choose metrics tied to the original problem.

| Problem | Metrics/Outcomes to Observe |
| --- | --- |
| Long Method hurting comprehension | Named responsibilities/branches, testability, and review time |
| Large Class | Groups of reasons to change, dependencies per responsibility, test setup |
| Duplicate Code | Copies of the same rule, behavior-drift bugs, edit points |
| Feature Envy | Dependencies on another object's data, placement of behavior |
| Shotgun Surgery | Change fan-out per single-rule edit, co-change, and missed-update bugs |
| Flaky tests | Flaky rate, diagnosis time, rerun ratio |
| Missing safety net | Critical contract/branch tests, mutation survivors |
| Coupling | Dependency cycles, public contracts, and affected consumers |
| Performance issues | p95/p99, CPU, query counts, allocations under workload |
| Migration debt | Rollout duration, compatibility errors, reconciliation, and rollbacks |

### 14.1. Measure Under Comparable Conditions

For before/after comparison:

- Use the same revision scope or note scope changes clearly.
- Keep tool/version/config consistent when possible.
- Use comparable workloads and representative data for performance.
- Use equal time windows when comparing churn/co-change.
- Note other changes occurring during the measurement period.

When multiple changes happen concurrently, do not attribute the entire outcome to one refactoring.

### 14.2. Qualitative Outcomes Also Need Evidence

Statements like "code is easier to read" can be backed by:

- New reviewers explaining the flow without asking the author.
- Tests invoking the policy directly.
- Change requests editing only the designated owner.
- Callers no longer needing internal implementation knowledge.
- Debugging no longer comparing multiple rule copies.

Not every benefit needs a number, yet every claim needs concrete examples or observations.

## 15. Managing a Debt Backlog and Review Cadence

A debt register should be concise enough to maintain, yet detailed enough not to lose context.

Item template:

~~~text
ID: DEBT-042
Title: Align discount policy between checkout and invoice
Owner: Order domain team
Scope: checkout / invoice creation
Signal: two implementations have near-identical predicates and rounding
Evidence: 2 incidents, 3 change sets editing both modules together
Impact: displayed totals can diverge from invoices
Confidence: high
Fix options: characterize -> extract policy -> migrate consumers
Effort: medium, depends on invoice snapshot contract
Trigger: before implementing loyalty promotion
Review date: <date>
Acceptance: parity tests pass; invoice snapshot retained; old calculator unused
Residual risk: legacy report path needs separate check
Decision: planned
~~~

Do not store sensitive information or customer data in a debt register. Link to internal incidents/PRs per organizational policy if needed.

### 15.1. Owners and Accountability

Every item needs an owner responsible for updating status and making next decisions. The owner does not have to write all the code personally.

If an item spans multiple teams, name one coordinator and explicit dependencies. "Everyone owns quality" is not enough to ensure debt gets addressed.

### 15.2. Review Dates and Triggers

Deferred items need a revisit date or trigger:

- Before a specific feature.
- When bug count crosses an agreed threshold.
- When a dependency nears end-of-life.
- When a module gains another consumer.
- Before a major migration or release.

A review date does not automatically trigger refactoring. It triggers reviewing evidence and re-deciding.

### 15.3. Bounding the Backlog

An overgrown debt backlog loses value. Teams can:

- Merge items sharing a root cause.
- Retire obsolete items.
- Split oversized items.
- Extract investigation into separate items.
- Close intentionally accepted items with clear triggers.
- Prioritize by risk and roadmap, never item age alone.

Do not use backlog age as sole proof that debt is severe.

## 16. Integrating Improvements with Product Work

Several scheduling approaches exist:

### 16.1. Fix Before the Feature

Fits when debt blocks the feature, creates data risk, or forces the new feature to stack workarounds onto flawed structure.

### 16.2. Refactor Alongside the Feature

Fits when the feature already touches that area and work splits into a safe slice. Clearly separate structural edits from new behavior for easier review and rollback.

### 16.3. Allocate Periodic Capacity

Teams may reserve partial capacity for technical debt, though fixed quotas never replace risk-based prioritization. Some periods prioritize incidents/security; others prioritize feature delivery.

### 16.4. Do Not Turn Every PR into Cleanup

Expand scope only when cleanup serves the current goal and has a safety net. Unrelated refactoring makes PRs hard to review and raises release risk.

## 17. Common Planning Mistakes

1. **"Every smell must be fixed."** Prioritize only when risk or change cost is clear.
2. **"Fix highest metric first."** Weigh impact, likelihood, scope, confidence, and roadmap.
3. **"Longer debt backlogs mean higher transparency."** Items without owners, evidence, or triggers turn into forgotten lists.
4. **"Estimate effort precisely upfront."** Architectural debt carries unknowns; separate discovery/spikes from implementation.
5. **"Refactoring and changing behavior together is faster."** It complicates locating regression causes; split steps when feasible.
6. **"Delete old code as soon as the new implementation exists."** Verify every caller, job, reflection hook, and consumer.
7. **"Green tests are enough."** Verify contracts, data, transactions, and related side effects.
8. **"Feature flags are always safe."** Flags add state and need owners, metrics, rollback, and removal dates.
9. **"Shadow runs can trigger real side effects."** Run comparisons only without duplicate charges, writes, or events.
10. **"Rolling back code rolls back data."** Migrations and side effects may require roll-forward or reconciliation.
11. **"Splitting a class is the outcome."** The outcome is reduced risk and clearer responsibility.
12. **"A common module solves duplication."** It can create tight coupling and blurry ownership.
13. **"No incidents means debt is harmless."** Missing tests/observability may simply hide bugs.
14. **"An incident means we must rewrite."** Containment or a small refactoring may cut risk enough.
15. **"Priority scores are objective truth."** Scales support discussion; document assumptions and confidence.
16. **"Intentional debt needs no review."** Trade-offs need expiration dates or triggers.
17. **"All teams share responsibility, so no owner is needed."** Lack of a concrete owner usually leaves items unmaintained.
18. **"A plan cannot change mid-flight."** Update plans whenever new evidence alters hypotheses.
19. **"Refactoring must lower LOC."** LOC is irrelevant when contracts, testability, and responsibilities improve.
20. **"Merging the PR closes the debt."** Confirm behavioral, design, and operational criteria.
21. **"Clear all debt before building features."** That can stall product value without reducing proportional risk.
22. **"Pick easy items so the backlog looks active."** Priority must reflect impact, not merely low effort.
23. **"One post-refactoring measurement proves lasting gain."** Track across subsequent changes.
24. **"Accepting debt is failure."** Intentional acceptance with triggers can be sound economics.
25. **"Clean up whenever spare time appears."** Clear items, owners, and done criteria prevent uncontrolled edits.

## 18. Applied Exercises

### Scenario A — Large Class with Infrequent Changes

A 900-line class has many methods, yet changed only twice this year, has strong tests, and is off the roadmap.

Questions:

1. Is line count a signal or a verified problem?
2. Should responsibility groups and callers be checked?
3. What is the current cost of delay?
4. With what trigger could you log a monitoring item?
5. What would raise its priority?

### Scenario B — Duplicate Code Causing Money Errors

Checkout and invoice have two discount policy copies. Two incidents showed differing totals on expired coupons.

Questions:

1. What evidence confirms they share the same rule?
2. Which behaviors must be protected before refactoring?
3. Can characterization and behavior change be split into two steps?
4. What snapshot should invoices store?
5. Which criteria allow deleting old implementations?

### Scenario C — Flaky Tests and Imminent Release

Payment tests fail in parallel runs and a critical release is days away.

Questions:

1. What reproduction isolates shared state vs. sandbox issues?
2. Which containment lowers risk fastest?
3. Should the payment service be rewritten immediately?
4. What are rollback or roll-forward conditions?
5. When should full refactoring be scheduled?

### Scenario D — Dependency Nearing End-of-Life

An old logging library nears EOL, yet the module using it rarely changes.

Questions:

1. What are the security/operational impacts?
2. Upgrade directly or swap via an adapter?
3. Which compatibility tests exist?
4. What is the cost of delay past EOL?
5. Which owner and trigger should be recorded?

### Scenario E — Competing Debt Items

The team has 20 items and capacity for only three in an iteration.

Questions:

1. Which prioritization dimensions do you pick?
2. Which items need discovery first?
3. Should any items be merged or retired?
4. How does the feature roadmap affect ordering?
5. How do you explain deferred items and revisit dates?

### Scenario F — Refactoring Worsens Metrics

After splitting a service into classes, LOC rises 15%, fan-in increases, and test runtime drops.

Questions:

1. Which metrics tie to the original goal?
2. Is higher LOC a regression?
3. Does higher fan-in mean a stable contract or new coupling?
4. Should change fan-out and test setup be measured?
5. What evidence confirms the refactoring succeeded?

### Synthesis Exercise — Verifiable Improvement Plan

Pick a code smell or debt item in a hypothetical system and fill out:

| Field | What to Record |
| --- | --- |
| Problem statement | Specific behavior/risk, module, and affected parties |
| Signal | Metrics, bugs, test friction, or change history |
| Evidence | Reproduction, callers, tests, incidents, commits |
| Counter-evidence | Context that might explain the signal |
| Debt type | Design, test, architecture, data, dependency, or operations |
| Impact | Consequence if failure occurs |
| Likelihood | Frequency/change/triggering conditions |
| Scope | One class, module, consumer, or system |
| Confidence | Low, medium, high and rationale |
| Cost of delay | Recurring cost or time window |
| Cost to fix | Effort, migration, dependencies, rollback |
| Chosen response | Refactor, contain, investigate, monitor, accept, or retire |
| Owner | Person accountable for updates and coordination |
| Steps | Small slices ordered by dependencies |
| Safety net | Characterization, contract, integration, flag, or reconciliation |
| Verification | Behavioral/design/operational criteria |
| Baseline | Metrics and revision before change |
| Review trigger | Date or event requiring revisit |
| Residual risk | Risk remaining after completion |

Conclude with one of the following options:

- **PRIORITIZE NOW:** high consequence and likelihood, feasible risk-reduction path.
- **PLAN WITH ROADMAP:** confirmed issue whose timing depends on features/migrations.
- **INVESTIGATE FIRST:** potentially large impact yet insufficient evidence or semantics.
- **CONTAIN AND MONITOR:** reduce risk first, leave full refactoring for later.
- **ACCEPT TEMPORARILY:** trade-off recorded with owner and trigger.
- **KEEP AS-IS / RETIRE:** insufficient benefit or code no longer needed.

The plan must name at least one stop condition and one fact that would shift priority. Do not write only a task list; explain why each step is necessary and what evidence confirms completion.

## Key Takeaways

**Design improvement is a risk-management decision, not a contest to erase smells or shrink metrics.** Turn signals into evidence-backed problem statements; assess impact, likelihood, scope, cost of delay, effort, and confidence. Choose an appropriate response, then break work into small steps with a safety net, owner, done criteria, and re-measurement. Refactor slice by slice, protect contracts and data, and retire old code paths once all callers are verified. When evidence shifts, update the plan. **A good plan clarifies what to do first, why, which risk gets reduced, and how we know the improvement worked.**
