# Distinguishing Issues to Fix in the Current Change from Follow-Up Tracking

> **Chapter:** Review and Maintenance  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — learn to identify code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to detect responsibility and maintainability risks; verify with context, tests, and metrics, then choose appropriate refactoring techniques instead of fixing mechanically.

During code review, a reviewer may spot many issues at once: a branch mishandling a boundary, missing tests, a long method, unclear variable names, an old dependency, or code that could be refactored more cleanly. Demanding everything be fixed before merge can turn a small change into a massive cleanup project. Ignoring everything outside the diff can let serious bugs reach production.

The key skill is **distinguishing risks that must be resolved in the current change from issues that can be logged for later handling or monitoring**. Decisions must rest on impact, evidence, scope, and risk control. Never use "this is a code smell" as the sole reason to block a PR; nor use "old debt" to excuse bugs newly introduced by the change.

Practical principles:

- If the current change creates or worsens a flaw significantly affecting correctness, security, data, contracts, deployability, or rollback, require fixing it before merge or rollout.
- If an issue already existed, is not worsened, poses no urgent risk to this release, and can be clearly managed, record it as a follow-up with an owner, scope, trigger, and revisit date.
- If a risk is uncertain yet observable post-rollout, move to monitoring only when metrics, alerts, stop thresholds, and a responsible owner are defined.
- If it is merely personal preference or a minor polish without clear benefit, do not turn it into a mandatory requirement.

This lesson guides how to review changes with code smells while preserving development pace: classifying issues, setting severity, separating new bugs from existing debt, writing actionable comments, creating informative follow-ups, and establishing post-release tracking conditions.

After this lesson, you can:

- Distinguish blockers, non-blocking fix requests, questions, suggestions, and nits in reviews.
- Determine whether an issue is introduced, worsened, or merely exposed in a PR.
- Assess correctness, security, data integrity, API compatibility, testability, and operational risk.
- Decide which issues must be fixed before merge, before release, or monitored post-rollout.
- Avoid turning code smells or style preferences into blockers without concrete impact.
- Avoid pushing critical defects to the backlog just because they live in an old module.
- Write review comments stating location, evidence, impact, and required action.
- Create follow-up items with owners, acceptance criteria, and triggers.
- Define metrics, alerts, rollback conditions, and observation windows for tracked risks.
- Keep refactoring scope small and protect behavior with tests.

## 1. Review Is a Decision About Change Risk

A PR is not evaluated in a vacuum. Reviewers need to understand the diff, relevant contracts, and deployment context. However, not every issue in the touched area must be fixed immediately.

Separate three questions:

1. **Is the issue real?** Can it be reproduced, tied to a violated contract, or proven via code, tests, or logs?
2. **How does the issue relate to this change?** Did the PR introduce, worsen, expose, or merely pass by it?
3. **Is the risk acceptable for the next stage?** Are mitigations, monitoring, owners, and action plans clear enough?

A good comment answers all three at the appropriate level.

### 1.1. Four Relationships Between an Issue and a Diff

| Relationship | Meaning | Typical Handling |
| --- | --- | --- |
| **Introduced** | The diff creates a new issue | Fix in the PR if impact is significant |
| **Worsened** | The diff makes an existing issue more severe | Fix the added portion or mitigate risk before merge |
| **Exposed** | The diff exposes a pre-existing issue | Assess severity; may need immediate fix if this release depends on it |
| **Unrelated** | The issue is untouched by the diff | Log follow-up or leave outside PR |

Do not automatically assume old issues can be deferred. If a new PR starts calling an old function missing an authorization check, the flaw may have existed beforehand, yet this change exposes it on a new path. In terms of release risk, the issue is now relevant and must be addressed.

### 1.2. Review Scope Is Not Refactor Scope

Reviewers may read surrounding code to understand contracts and detect risks. That does not mean all surrounding code must be refactored.

For example, a PR adds a new branch to a 250-line `OrderService`. The reviewer needs to read old branches to check transaction ordering, yet may only ask to extract the new policy if it renders behavior untestable. Splitting the entire class into multiple services can be a separate follow-up.

## 2. Classifying Review Outcomes

Consistent terminology helps authors see what blocks merge versus what is merely a suggestion.

| Category | Meaning | Blocks Merge? | How to Respond |
| --- | --- | --- | --- |
| **Blocker / Must fix** | Unacceptable risk if merged or released | Yes | Fix and prove with tests/checks |
| **Follow-up / Non-blocking** | Real issue manageable separately | No, if stated conditions are met | Create an owned/triggered task |
| **Question** | Information needed to confirm contract or intent | Undecided | Author explains or provides evidence |
| **Suggestion** | A potentially better improvement direction | Not by default | Author weighs options |
| **Nit** | Minor, low-impact detail | No | Fix if convenient |

Label names may differ per team. What matters is **never leaving an ambiguous comment so the author does not know whether they can merge**.

### 2.1. A Blocker Does Not Mean the Reviewer Dislikes the Code

A blocker should tie to concrete consequences, such as:

- Data written incorrectly, lost, or unrecoverable.
- Authorization or tenant isolation bypassed.
- A new branch violating a business contract.
- A breaking API/event change lacking a compatibility plan.
- A migration incompatible with running versions.
- Wrong transactions or idempotency causing duplicate side effects.
- Critical tests failing or inability to verify new behavior.
- An unsafe rollback path on a high-risk change.

A Long Method, Large Class, or Duplicate Code alone is not a blocker. It becomes a blocker when it causes or hides a concrete risk introduced by the current change.

### 2.2. Follow-Ups Are Not a Dumping Ground for Dangerous Bugs

Do not write "file a ticket later" for a flaw that can leak data, miscalculate money, or break migrations right upon release. If a temporary mitigation is needed, clearly verify whether that mitigation protects the release.

A follow-up fits when:

- The issue is neither created nor worsened by the PR.
- Current risk is low or reliable guardrails exist.
- Scope and owner can be isolated.
- Fixing immediately would bloat the diff or raise risk beyond benefit.
- A concrete trigger ensures action before a dangerous scenario occurs.

### 2.3. Questions Keep Reviews Accurate

If you do not know whether a branch can receive `null`, ask about the contract rather than asserting a bug. If unsure whether a field has external consumers, ask the owner to confirm. Reviews need not pretend certainty when evidence is lacking.

## 3. Decision Framework: Fix Now or Track Later?

Evaluate across six dimensions. Numeric scoring is unnecessary; the goal is clarifying rationale.

| Dimension | Question |
| --- | --- |
| **Impact** | If the issue occurs, how severely does it affect users, data, money, security, or availability? |
| **Likelihood** | Can the error condition happen in real flows? |
| **Diff relationship** | Did the PR introduce, worsen, or merely expose the issue? |
| **Detectability** | Will tests, alerts, or reconciliation catch it before damage spreads? |
| **Reversibility** | Can code or data be safely rolled back or restored? |
| **Mitigation** | Are there reliable guardrails in the meantime? |

### 3.1. Impact Levels

- **Critical:** can cause unrecoverable data loss, data leaks, unauthorized access, wrong financial transactions, or severe outages.
- **High:** breaks key business flows, causes widespread failures, breaks compatibility, or makes rollback unsafe.
- **Medium:** affects a limited flow/user group, has a workaround, or is detectable and recoverable.
- **Low:** mainly affects readability, maintainability, or developer experience without clear operational harm.

These labels are examples. Teams should agree on definitions suited to their systems rather than treating them as universal scales.

### 3.2. High Impact with Low Likelihood

A rare authorization bug can still be a blocker because consequences are huge and hard to reverse. Conversely, a formatting issue appearing on every code read need not block a PR.

Judge not only by probability. Weigh consequences, detectability, blast radius, and recoverability.

### 3.3. Rollbackable Code Does Not Mean Safe to Merge Bugs

Rolling back code does not restore deleted data or undo externally sent side effects. If a change involves data migrations, payments, emails, events, or webhooks, evaluate the reversibility of **all effects**, not just the binary.

### 3.4. Passing Tests Do Not Eliminate All Risk

Tests may miss inputs, concurrency, production configs, or external consumers. Passing tests are strong evidence within the tested scope, not absolute proof.

## 4. Issues That Usually Must Be Fixed in the Current Change

### 4.1. New Behavior Violating Contracts

If a PR adds order cancellation logic yet allows cancellation after the deadline, that is a bug in the current change. Do not file a follow-up to fix it post-release.

```ts
type Order = Readonly<{
  status: "PENDING" | "PAID" | "CANCELLED";
  cancellationDeadlineMs: number;
}>;

// Bug in PR: boundary condition allows cancelling at exact deadline.
function canCancel(order: Order, nowMs: number): boolean {
  return order.status === "PENDING"
    && nowMs <= order.cancellationDeadlineMs;
}
```

If the contract states expiration occurs at `nowMs >= deadline`, the code must apply the matching condition and test that boundary:

```ts
function canCancel(order: Order, nowMs: number): boolean {
  return order.status === "PENDING"
    && nowMs < order.cancellationDeadlineMs;
}
```

```ts
it("rejects cancellation at the exact deadline", () => {
  const deadline = 2_000_000;

  expect(canCancel({
    status: "PENDING",
    cancellationDeadlineMs: deadline
  }, deadline)).toBe(false);
});
```

The reviewer can require the boundary test alongside the logic fix. This is new behavior directly affecting the contract.

### 4.2. Missing Authorization or Tenant Isolation

A new query filtering only by `orderId` without tenant filtering can return another tenant's data. If the PR introduces this access path, block it:

```ts
// Insufficient if orderId is not guaranteed globally authorized.
const order = await repository.findById(orderId);
```

A safer direction puts tenant scope into the repository contract and enforces authorization at the proper boundary:

```ts
const order = await repository.findByIdForTenant({
  orderId,
  tenantId: authenticatedTenant.id
});
```

Verify how the system protects tenants at the database/service layer; the snippet above does not replace security reviews or row-level security if required by the architecture.

### 4.3. Migrations Incompatible with Running Versions

If a PR drops an old column just as new code begins reading the new column, old workers can fail during a rolling deployment. This is a blocker whenever old versions may still be running. Require expand-and-contract or proof of atomic rollout and a complete consumer inventory.

### 4.4. Side Effects That Can Execute Twice

A new retry branch fires payment capture or emits an event twice due to missing idempotency. If the side effect has real consequences, resolve it in the PR or establish guaranteed pre-rollout mitigations.

### 4.5. Tests Not Protecting New Behavior

Not every change needs a fixed count of tests. Yet if a PR adds policy boundaries, transactions, authorization, or migrations without corresponding tests/checks, reviewers can require a safety net before merge.

### 4.6. Error Handling That Drops Information or Hides Failures

A new catch block swallowing exceptions and returning fake success lets callers proceed as if the operation succeeded. If new behavior masks critical failures, fix it before merge.

### 4.7. Broken API/Event Contracts

Removing fields, altering enums, or changing event semantics without versioning/compatibility plans can break existing consumers. This belongs to the current change even when consumers reside in other repositories.

## 5. Issues Suitable for Follow-Up Logging

### 5.1. Existing Code Smells Not Worsened

A class with multiple responsibilities may have existed for a long time. If the PR only adds an independent field mapping without increasing coupling, the Large Class can be logged as a follow-up instead of demanding immediate class splitting.

However, if the new change adds yet another responsibility to the class and introduces a bug, the portion creating new risk must be addressed.

### 5.2. Suboptimal Naming Without Misleading Meaning

A variable named `data` may be vague, yet if scope is small and the contract remains clear, reviewers can suggest renaming non-blockingly. If the name causes callers to confuse units or timezones, that is a correctness issue requiring resolution.

### 5.3. Broad Refactoring Unrelated to PR Goals

A PR fixes a bug in `OrderRepository`; the reviewer notices the whole repository could be split into multiple adapters. If the bug is safely fixed and splitting is unnecessary for the new contract, create a separate follow-up.

### 5.4. Technical Debt Already Mitigated

An old endpoint remains supported via an adapter with a deprecation date. Usage can be monitored and consumers migrated gradually. There is no need to block an additive change if it adds no risk and the migration plan has an owner.

### 5.5. Unproven Performance Optimizations

A method might be optimized via caching or a different data structure, yet no profile shows it is a bottleneck. Suggest measuring first rather than demanding intuition-based optimization. If the PR introduces an N+1 query or measured regression, that is a different matter and may need immediate fixing.

### 5.6. Test Helpers That Could Be Improved

A test fixture repeats a few lines while keeping each test easy to read—it can stay as-is. If a helper would align multiple tests on one invariant without obscuring scenarios, log a follow-up or improve in-PR if small in scope.

## 6. Issues Found in Old Code That Can Become Blockers

"Existed before the PR" does not automatically mean "save for later." Assess **the relationship to the release and new execution paths**.

### 6.1. PR Adds a New Caller to Buggy Legacy Code

An old method lacks a tenant check but was never exposed publicly. The new PR adds a route calling that method from external requests. The old flaw just became a new risk. Block or add a guard before opening the access path.

### 6.2. PR Expands the Input Domain

An old function accepted only positive integers; the new PR allows decimals or `null`. Old assumptions no longer hold. Re-check every affected branch.

### 6.3. PR Shifts Traffic to Untested Legacy Paths

A legacy implementation may remain unused. If the PR flips a feature flag routing traffic to it, the legacy path's behavior becomes part of the change. Require tests or controlled rollout limits.

### 6.4. PR Removes Error Detectability

An old metric is deleted or an error log is downgraded to debug during a migration rollout. Even without changing business logic, the change lowers detectability and recoverability. Assess whether the release retains sufficient observability.

## 7. Phased Decisions: Merge, Release, and Monitor

Not every condition must be satisfied at the same instant. Separating milestones prevents blocking merge over an operational step performed before release, while keeping risk out of production.

| Milestone | Typical Required Conditions |
| --- | --- |
| **Before merge** | Code satisfies contract, appropriate tests pass, no security/data/compatibility blockers, diff is reviewable |
| **Before deploy** | Migrations and configs ready, compatibility verified, rollback/stop conditions clear |
| **Before enabling traffic** | Backfill/verification complete, canary/flags/monitoring ready |
| **During rollout** | Monitor errors, fallbacks, business metrics, and consumer versions |
| **Before contract/drop** | No old consumers left, parity/backup confirmed, rollback implications accepted |
| **After release** | Follow-ups assigned owner, trigger, and review date |

A PR can merge once code and tests are safe, while deployment waits until migration finishes. Conversely, if pipelines auto-deploy on merge, release conditions must be satisfied before merge or via corresponding gates.

### 7.1. Never Say "We'll Monitor It" Without Monitoring Mechanisms

A risk can be shifted to monitoring only when you specify:

- Which metric/log/trace will detect it.
- Who watches and responds.
- Which threshold triggers pause/rollback.
- How long the observation window lasts.
- How affected users/records are identified.
- What action follows an alert.

Without these elements, "monitor later" is just wishful thinking.

## 8. How to Write Actionable Review Comments

A useful comment typically has four parts:

1. **Observation:** specific code location or behavior.
2. **Impact:** what could happen.
3. **Evidence/contract:** tests, inputs, logs, or rules supporting the point.
4. **Request:** what to fix or confirm.

### 8.1. Good Blocker Comment

> **Blocking:** This condition allows cancelling orders at the exact expiration timestamp. The cancellation policy contract specifies `now >= deadline` is expired. Please fix the boundary and add a test at the exact deadline before merge.

This comment has location, contract, consequence, and clear action.

### 8.2. Good Follow-Up Comment

> **Follow-up:** `OrderService` holds both persistence mapping and cancellation policy. This PR only adds a new mapping, so splitting the whole class is unnecessary now. Create a task to extract the policy to a domain service before the next cancellation change; owner: Order team.

The follow-up includes issue, scope, deferral rationale, trigger, and owner.

### 8.3. Good Monitoring Comment

> **Monitor before enabling the new reader:** During rollout, emit a metric counting fallbacks from `cancellation_deadline_ms` to the old field by app version. Enable 100% only when mismatches are 0 and no old writers remain over the agreed observation window. Order on-call is responsible for pausing rollout if mismatches appear.

Monitoring states metrics, gates, owner, and action.

### 8.4. Unclear Comments

- "This code is ugly."
- "Should clean up."
- "Could use a better pattern."
- "TODO later."
- "Needs more tests."
- "Don't like this naming."

Turn these into impact statements. For instance, "needs more tests" should specify which tests, which boundaries, and which unchecked risks.

### 8.5. Distinguishing Questions from Demands

If unsure whether `cancellationDeadlineMs` can be `null`:

> **Question:** Can `cancellationDeadlineMs` be `null` for orders without a cancellation deadline? If yes, the new caller must preserve those semantics; the mapper currently converts `null` to `0`.

If the contract confirms `null` is valid, the comment becomes a blocker with a concrete requirement. If not, the author can explain the invariant and add validation.

## 9. Tracking Code Smells Without Turning the Backlog into a Junkyard

A good follow-up must provide enough information for someone else to understand why later work is needed.

### 9.1. Minimum Information Fields

| Field | Content |
| --- | --- |
| Title | Specific issue, not just a smell name |
| Location | Relevant module/file/flow |
| Evidence | PR, test, incident, metric, or callers |
| Impact | Risk/cost if left unchanged |
| Scope | What needs fixing and what does not |
| Owner | Responsible team or person |
| Trigger | Feature, incident, threshold, or dependency change |
| Acceptance | Evidence proving resolution |
| Review date | Revisit date if no clear trigger exists |

### 9.2. Good Follow-Up Example

**Title:** Extract cancellation policy from `OrderService` before adding regional rules.

- **Location:** Order domain, API, and expiration worker.
- **Evidence:** The same policy is invoked via two adapters; current PR does not modify policy.
- **Impact:** When regional rules are added, the two callers risk diverging.
- **Scope:** Extract pure policy and migrate both callers; keep HTTP mapping in the API.
- **Owner:** Order team.
- **Trigger:** Cancellation-by-region feature enters sprint.
- **Acceptance:** One policy decides eligibility; API and worker use the same contract; boundary tests pass.
- **Review date:** Before starting the trigger feature.

### 9.3. Weak Follow-Up Example

> "Refactor `OrderService` for Large Class."

It hides which responsibilities are mixed, what consequences arise, who acts, and when it is needed. Such items are easily forgotten or turn into unbounded refactors.

### 9.4. Merging Duplicate Follow-Ups

If multiple PRs generate the same task, link them to one backlog item rather than creating duplicate tickets. Append new callers/incidents to the evidence. Never use follow-ups as a substitute for fixing newly introduced bugs.

## 10. Post-Release Monitoring: Conditions for Accepting Temporary Risk

Monitoring fits when behavior is observable and rollbackable/mitigable. It never replaces correctness tests or security controls.

### 10.1. Migration Tracking Example

A PR adds a new column and compatibility reader. It can merge once code/tests are safe, yet only enable the new reader when:
- Backfill is complete.
- Mismatch query returns 0.
- Old writers have drained.
- Fallback metric has a dashboard.
- On-call knows how to pause.
- Rollback path remains functional.

### 10.2. Performance Tracking Example

A new query may slightly increase latency. Given representative benchmarks and canary:
- Record p50/p95/p99 baselines.
- Track query counts and DB load.
- Define rollback thresholds before rollout.
- Monitor per endpoint/tenant, not just system-wide.
- Assign someone to respond if thresholds breach.

If a query risks full-table locks or severe timeouts, do not merge hoping production will tell you.

### 10.3. Old API Consumer Tracking Example

When adding a new field while keeping an old field, log usage by client version. Drop the old field only after the deprecation window, partner/mobile consumer confirmation, and checking periodic jobs.

### 10.4. Time-Bounded Monitoring

A fallback metric should not be watched forever without a decision. Record:
- Start date.
- Observation window.
- Completion criteria.
- Rollback criteria.
- Owner.
- Final decision: contract/drop, extend with justification, or address remaining consumers.

## 11. Applying This to Common Code Smells

### 11.1. Long Method

**Fix immediately when:**
- New branch alters transaction/authorization order.
- Method makes new behavior untestable and hides a bug.
- Added branch introduces uncontrolled side effects.
- A new block must be extracted to lock contracts or allow safe rollback.

**Track later when:**
- Long method pre-existed and PR does not make it harder to understand.
- Behavior is stable, tested, and no upcoming feature touches it.
- Splitting immediately creates an unnecessarily wide diff.

### 11.2. Large Class

**Fix immediately when:**
- PR adds a new responsibility altering a class such that it no longer protects invariants.
- A persistence change accidentally impacts policies or side effects.
- Unclear ownership leads to corrupt data writes.

**Track later when:**
- Class is large yet PR only modifies an isolated adapter.
- Splitting is unnecessary for current goals and may complicate the API graph.

### 11.3. Duplicate Code

**Fix immediately when:**
- PR creates another copy of a sensitive policy.
- Two copies were just edited yet produce differing results.
- A new copy omits validation or security checks.

**Track later when:**
- Old clones reside in two bounded contexts with separate contracts.
- Duplicated code is boilerplate/generated code managed at its source.
- Merging would create wrong coupling without a shared need.

### 11.4. Feature Envy

**Fix immediately when:**
- New logic accesses another object's data and bypasses invariants/authorization the owner should protect.
- Caller recomputes policy and can produce invalid states.

**Track later when:**
- A method uses many fields of another object as an intentional read-only projection.
- Moving the method would reverse dependencies or break module boundaries.

### 11.5. Shotgun Surgery

**Fix immediately when:**
- PR changes a policy while missing an active caller.
- A migration requires updating multiple writers/readers yet migrates only partially without compatibility.
- A change set reveals a new rule copied across many places.

**Track later when:**
- Multiple modules change together for a managed API version bump.
- Lacking evidence that the edits share a single business reason.
- A debt item can be logged to consolidate owner/contract on the next feature.

## 12. Complete Review Example: PR Adding a New Cancellation Deadline

Suppose a PR:
- Adds `cancellationDeadlineMs` to the domain model.
- Adds a new database column.
- Updates the API response.
- Keeps `cancelUntilMs` for old clients.
- Adds a new worker reading the new column.
- Does not drop the old column yet.

The reviewer identifies these items:

| Finding | Relation to PR | Impact | Decision |
| --- | --- | --- | --- |
| Backfill has not run yet new worker reads new column directly | Introduced | Worker ignores deadlines on existing rows | Blocker before enabling worker |
| New API response keeps old field and adds new field from same domain value | Matches goal | Compatible | Accept |
| `OrderService` was already a Large Class | Unrelated | Future maintenance cost | Follow-up |
| A test misses the exact-deadline case | Related to new behavior | Boundary unprotected | Must fix before merge |
| Dashboard lacks fallback metric | Missing rollout condition | Unknown if old path still used | Before enabling reader |
| Variable name `d` unclear | Local diff | Low impact | Suggestion/nit |
| Partner integration unconfirmed as migrated | External consumer | May need old field longer | Do not drop field; follow-up to confirm owner |

### 12.1. Sample Review Comments

**Blocker — data:**

> The new worker reads `cancellation_deadline_ms`, yet the PR does not ensure existing rows are backfilled and old writers are drained. The worker may read `NULL` for orders with active deadlines. Keep a compatible reader or gate the new worker until backfill/parity conditions are met.

**Must fix — behavior:**

> Add a test right at the deadline timestamp. Current policy rejects when `now >= deadline`; new tests only check before the deadline and leave the boundary unprotected.

**Follow-up — structure:**

> `OrderService` still holds mapping and orchestration from before this PR. The current change does not expand that responsibility; file a task to extract the persistence mapper before the next schema-changing feature.

**Monitor before rollout:**

> Before switching 100% of readers, add fallback/mismatch metrics by worker version and set pause conditions. No need to block merge if rollout gates prevent the new worker from taking traffic before data parity.

**Question — external consumer:**

> Do partner webhooks still read `cancelUntilMs`? Please confirm owner and deprecation window before planning to drop the old field.

### 12.2. Review Outcome

The PR can merge when:
- The new reader cannot run against unmigrated data.
- Boundary behavior has tests.
- The additive API contract remains compatible.
- Deploy/rollout conditions are clearly recorded.
- Follow-ups have owners and triggers.

The old column stays after merge. Removing it is a separate contract step, executed only after old consumers migrate.

## 13. Common Mistakes in Review and Maintenance

### 13.1. Blocking PRs for Every Code Smell

Demanding module-wide refactors inflates diffs, review effort, and regression risk. Block only when a smell ties to risk in the current change.

### 13.2. Ignoring Issues Because "It's Old Code"

If a PR widens access paths or exposes an old bug to new users, the issue is release-relevant. Assess by impact, not just history.

### 13.3. Comments Without Severity

"Please fix" leaves authors unsure whether it is a blocker or suggestion. Use consistent labels and state merge/deploy conditions.

### 13.4. Follow-Ups Without Owners

A task lacking an owner, trigger, or acceptance criteria rarely gets done. Record complete details and link to the PR.

### 13.5. Shifting to Monitoring Without Alerts

If nobody watches metrics, no stop threshold exists, and no rollback exists, monitoring is just a promise. Set up runbooks before rollout.

### 13.6. Demanding Unrelated Tests

Do not demand module-wide coverage bumps when only one branch changed. Point to the specific behaviors, boundaries, or failure paths that need locking down.

### 13.7. Mixing Refactoring with Behavior Changes

A PR changing policies, schemas, renames, and class splits at once makes regressions hard to isolate. Separate change axes or present clear tests/rollout per part.

### 13.8. Closing Reviews on Gut Feeling

"Looks fine" is insufficient for migrations or payments. Use tests, query verification, contract matrices, and rollout evidence proportional to risk.

### 13.9. Never Revisiting Follow-Ups

Follow-ups must be revisited when their trigger arrives. If the trigger feature has started yet the task remains unscheduled, re-evaluate risk rather than letting tickets sit forever.

## 14. Pre-Decision Review Checklist

### 14.1. Issue and Diff

- [ ] Identified whether the issue is introduced, worsened, exposed, or unrelated.
- [ ] Read related callers and contracts.
- [ ] Identified affected behaviors, data, and side effects.
- [ ] Separated real bugs from preferences or smells without consequences.

### 14.2. Impact and Recoverability

- [ ] Correctness and boundary cases.
- [ ] Security, authorization, and tenant isolation.
- [ ] Data integrity, migrations, and rollback.
- [ ] API/event compatibility.
- [ ] Concurrency, idempotency, and retries.
- [ ] Performance and operational behavior.
- [ ] Ability to detect failures before consequences spread.

### 14.3. Tests and Rollout

- [ ] New tests lock critical behavior.
- [ ] Failure paths and side effects tested as needed.
- [ ] Compatibility matrix exists if multiple versions run concurrently.
- [ ] Migration verification and stop conditions exist.
- [ ] Monitoring has metrics, owner, thresholds, and rollback actions.
- [ ] Follow-ups have owners, triggers, and acceptance criteria.

### 14.4. Scope and Communication

- [ ] Diff is the minimum needed to address risk.
- [ ] Unrelated cleanup is not bundled in.
- [ ] Comments state observation, impact, evidence, and request.
- [ ] Blocking vs. non-blocking status is explicit.
- [ ] Deferred issues are recorded in the right place.
- [ ] Accountable owners understand pre-merge/pre-deploy/pre-contract conditions.

## 15. Review Workflow from Detection to Decision

```mermaid
flowchart TD
    A["Spot issue in diff or surrounding code"] --> B["Verify via contracts, callers, tests, or data"]
    B --> C["Classify introduced / worsened / exposed / unrelated"]
    C --> D["Assess impact, likelihood, detectability, reversibility"]
    D --> E{"Is risk acceptable for the next milestone?"}
    E -- "No" --> F["Block: require fix/mitigation and tests"]
    E -- "Yes, with conditions" --> G["Owned/triggered follow-up or monitoring"]
    E -- "No significant benefit" --> H["Suggestion/nit or no action required"]
    F --> I["Re-verify behavior and rollout conditions"]
    G --> J["Create task/metric/alert and revisit date"]
    I --> K["Re-review diff and decide merge/deploy"]
    J --> L["Monitor, act on trigger, close or escalate"]
```

### Step 1 — Verify the Issue

Read enough functions, callers, and contracts. Reproduce via tests or point to the failing input/transition. If uncertain, ask a question.

### Step 2 — Determine Diff Relationship

Label the issue introduced, worsened, exposed, or unrelated. If an old issue affects a new path, assess it as current release risk.

### Step 3 — Assess Consequences

Examine impact, likelihood, detectability, reversibility, and mitigation. Use stricter thresholds for security/data loss.

### Step 4 — Choose Action Milestone

- Before merge if new code is unsafe.
- Before deploy if migrations/configs/rollback are needed.
- Before traffic enable if backfill/canary/monitoring is needed.
- Follow-up if risk is acceptable with owner/trigger.
- No request if purely a preference offering no clear benefit.

### Step 5 — Write Concrete Comments

State location, contract, impact, and action. Avoid making the author guess what the reviewer wants.

### Step 6 — Keep Fix Scope Reasonable

Fix the root cause of the risk. If broad refactoring is needed, split into an independent step or follow-up with acceptance criteria.

### Step 7 — Verify After Fixes

Re-read the diff, run relevant tests, check migration/compatibility, and verify comments were resolved with evidence.

### Step 8 — Set Up Follow-Ups/Monitoring

Assign owner, trigger, review date, metrics, and stop conditions. Track until the decision is closed.

## 16. Practice Exercises

### Exercise A — Legacy Long Method

A PR fixes a typo inside a 200-line method. The reviewer wants to split the whole method into six classes. How should this be decided?

*Hint:* If the typo is unrelated to structure and behavior is testable, do not expand scope automatically. Log a follow-up if the method demonstrably causes change cost with evidence.

### Exercise B — New Duplicate Code in Policy

A PR adds a copy of access-check logic in a new endpoint. Old and new endpoints may drift in policy. Should this be a follow-up?

*Hint:* If this is the same security policy and copies can diverge, require a shared guard/owner or proof of separate contracts before merge.

### Exercise C — Old Debt Becomes a New Access Path

An old function skips tenant checks, previously called only internally. A PR adds a public route calling it. Is this old debt or a blocker?

*Hint:* It has been placed on a new path. Require authorization guards and isolation tests before opening the route.

### Exercise D — Unclear Naming

A variable named `d` is used in a short local calculation. No bug or unit confusion exists. Should this block?

*Hint:* No. Offer a suggestion/nit if renaming aids clarity; avoid blocking merge over taste.

### Exercise E — Migration Without Parity Metric

A PR adds a new column and backfill, yet has no way to confirm mismatches. Can it merge?

*Hint:* Depends on deploy gates. If migration can run while the new reader stays off, additive code can merge; before enabling traffic, verification and stop conditions must exist. If merge auto-deploys/enables the reader, conditions must hold before merge.

### Exercise F — Tests Missing Failure Path

A PR adds dual-write across two columns in one transaction, yet only tests success. Database transactions guarantee rolling back both on mid-way failure. What should be tested?

*Hint:* Test failure on the second statement and confirm the transaction leaves no skewed state; check error propagation and retry semantics.

### Exercise G — Unmeasured Performance

A reviewer suspects a new loop could be slow, though no benchmark exists and real inputs are small. Demand optimization now?

*Hint:* Suggest measuring or logging a follow-up lacking regression evidence. If benchmarks/production metrics show latency breaching SLOs, re-evaluate as a blocker/release risk.

### Exercise H — Partner Has Not Migrated API

A PR adds a new field while keeping the old field. Partners have not confirmed migration dates. Can it merge?

*Hint:* Additive contracts can merge if the old field remains functional. Do not drop the old field; record owner, deprecation window, and usage measurement/partner confirmation before contracting.

### Exercise I — Monitoring Without an Owner

The author proposes "deploy and watch logs" for a change that can affect workers. What is missing?

*Hint:* Specific metrics, dashboards/alerts, on-call owner, thresholds, observation window, and pause/rollback actions. Do not enable traffic based on vague monitoring.

### Exercise J — Smell Tied to a New Bug

An old Large Class holds both persistence and policy. A PR adds a new branch that bypasses transaction boundaries and writes half-finished state. What should be done?

*Hint:* Fix the dangerous transaction/behavior in the PR. Extract the policy portion needed for testability; whole-class refactoring can be a follow-up.

### Exercise K — Old Bug with Upcoming Release

A reviewer discovers an old bug in a flow that the current release enables for all tenants. The PR did not create the bug yet widens rollout. Can it be a follow-up?

*Hint:* Re-assess exposure. If the release expands impact significantly, fix or mitigate before enabling traffic; age does not exempt current risk.

### Exercise L — Vague Comment

A reviewer writes "please add more tests." The author asks what to test. How to rewrite it?

*Hint:* Name the specific behavior/contract, boundary, or failure path and the consequence if untested—for example, exact deadline, retry after partial failure, or cross-tenant isolation.

### Review Decision Sheet

```text
PR/change:                    Goal and scope
Issue:                        Location, behavior, or smell
Relation to diff:             Introduced / worsened / exposed / unrelated
Evidence:                     Tests, contracts, callers, logs, queries, history
Impact:                       Correctness, security, data, API, operations
Likelihood/exposure:          Conditions and occurrence scope
Detectability:                Tests, metrics, alerts, reconciliation
Reversibility:                Rollback, restore, compensation
Decision:                     Block / before deploy / monitor / follow-up / nit
Required action:              Specific change or question to confirm
Acceptance:                   Tests or completion evidence
Owner:                        Responsible team/person
Trigger/review date:          Feature, incident, threshold, or date
Monitoring:                   Metric, threshold, on-call, rollback action
Merge condition:              Clear condition to proceed
Release condition:            Condition before enabling traffic
```

## Takeaways

**Fix in the current change when the diff creates or raises unacceptable risk; track later when the issue can be governed by clear owners, triggers, and guardrails.** Classify issues as introduced, worsened, exposed, or unrelated; evaluate impact, likelihood, detectability, reversibility, and mitigation. Correctness, security, data integrity, compatibility, and rollback must not be pushed to the backlog simply because code lives in an old module. Conversely, Long Method, Large Class, Duplicate Code, or suboptimal naming are not automatically blockers without relevant impact. Write comments with observation, impact, evidence, and request; create owned/accepted follow-ups; use monitoring only with metrics, thresholds, observation windows, and response actions. Good reviews keep **the current change safe, fix scope right-sized, and remaining issues owned until resolved**.
