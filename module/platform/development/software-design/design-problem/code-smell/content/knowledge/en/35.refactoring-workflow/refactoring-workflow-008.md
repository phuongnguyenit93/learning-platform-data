# Reviewing Diffs to Catch Unintended Changes

A team refactors cancellation fee calculation. The goal is consolidating a duplicated formula into an internal policy while keeping existing APIs unchanged and business results identical. After editing, all tests are green. However, during pull request review, a reviewer notices an endpoint response renamed a field, an event changed its name, and the money rounding rule switched from rounding up to rounding down.

These changes can sit inside the same diff without necessarily failing existing tests. They still fall outside the agreed refactoring goal. **Diff review** is the process of reading and checking every change against goals, contracts, and risks to detect unintended effects.

Diff review is more than glancing at a file list or confirming green tests. Reviewers must understand why every edit exists, which behaviors must stay intact, which contracts may change, and what evidence proves edits stay within scope. Out-of-scope edits can be bugs, tool side effects, needed-but-unagreed changes, or valid improvements that belong in separate work items.

This lesson belongs to the **Refactoring Workflow** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module teaches identifying **Long Method, Large Class, Duplicate Code, Feature Envy,** and **Shotgun Surgery**, verifying with context, tests, and metrics, and selecting suitable refactorings. This lesson focuses on reviewing diffs to verify a refactor stays aligned with its goal, limits its scope, and does not silently alter behavior.

## 1. Which Questions Does Diff Review Answer?

When inspecting a diff, reviewers should be able to answer:

1. Which stated problem does this change solve?
2. Does every modified file/hunk have a rationale tied directly to the goal?
3. Which behaviors must stay unchanged? Which behaviors are allowed to change?
4. Did APIs, events, data, errors, side-effect order, or access permissions change?
5. Are supporting changes necessary and explained?
6. Are there unrelated, hard-to-verify, or non-safely-rollbackable edits?
7. Do tests verify the right contracts and critical edge cases?

A tiny diff can still contain dangerous edits, such as altering an authorization check. A large diff can be justified if it adds characterization tests, updates multiple callers, and updates necessary documentation. **Line count is a signal to investigate, not a verdict.**

### 1.1. A diff is evidence of changes, not a specification

A diff shows where before and after content differs. By itself, it does not state:

- Whether the change was requested.
- Which callers depend on old behavior.
- Which contracts were published.
- Which tests are missing.
- Whether a generated file needs to be committed.
- Whether a change was intentional or accidental.

Start from goals and acceptance criteria, then use the diff to verify. Never reverse-engineer the goal solely from what the author edited.

## 2. Define Scope Before Reading the Diff

Before reviewing, write a short **change brief**:

| Item | Example |
| --- | --- |
| **Problem** | Cancellation fee formula is duplicated across three adapters |
| **Goal** | Establish one internal policy as the single fee calculation source |
| **Behavior to preserve** | Formula, VND units, rounding, validation, and error ordering |
| **Contracts to preserve** | Routes, request/response DTOs, error codes, and event schemas |
| **Expected scope** | Policy, three adapters, unit/contract tests |
| **Out of scope** | Changing fee rates, changing APIs, changing schemas, or altering refund flows |
| **Completion evidence** | Behavior tests, contract tests, explained and reviewable diff |

A change brief separates edits required for refactoring from new improvements added alongside them. If a contract or behavior change is truly needed, record it explicitly as an additional goal with a matching decision.

### 2.1. Describe scope by behavior, not just filenames

Saying "only edit three files" can overlook generated files, migrations, or required tests. It is better to state:

- Fee calculation policy moves to one owner.
- Adapters switch to calling that policy.
- External callers keep receiving identical responses and error contracts.
- No changes to persistence, events, or side-effect ordering.

Filenames are a useful checklist, but **behavior and contracts are the real boundaries of a refactor**.

## 3. Read Diffs in Multiple Layers

A systematic review moves from broad scope down to details:

~~~text
Goals and acceptance criteria
             |
             v
File list and change types
             |
             v
Group by responsibility
             |
             v
Read each hunk and call flow
             |
             v
Cross-check behavior / contract / data
             |
             v
Verify tests and evidence
             |
             v
Conclusion: in scope, needs explanation,
            split out, or fix
~~~

**Layer 1 — Scope:** Which files were added, modified, deleted, renamed, or auto-generated?

**Layer 2 — Responsibility:** Do edits belong to policies, adapters, persistence, APIs, tests, or tooling?

**Layer 3 — Behavior:** Which conditions, return values, errors, processing orders, and side effects changed?

**Layer 4 — Contract:** What differences do consumers see across HTTP, events, SDKs, CLIs, or stored data?

**Layer 5 — Evidence:** Which tests, logs, schemas, call graphs, or owner reviews confirm the change is sound?

Layered reading prevents getting lost in individual lines while forgetting the core question: does this change still serve the agreed goal?

## 4. Start with Git Status and File Lists

The following commands illustrate a Git repository workflow:

~~~bash
git status --short --untracked-files=all
git diff --name-status
git diff --stat
git diff --numstat
git diff --check
~~~

Meanings:

- **status:** shows modified, added, deleted, renamed, and untracked files plus staged/unstaged state.
- **name-status:** shows change type per file.
- **stat:** summarizes file count and lines added/removed.
- **numstat:** exact lines added/removed per file, helpful for spotting unexpectedly bloated files.
- **check:** catches certain whitespace errors such as trailing spaces or conflict markers as supported by Git.

### 4.1. Inspect staged, unstaged, and untracked changes

Default `git diff` typically shows unstaged changes. Staged changes require separate flags:

~~~bash
git diff --cached --name-status
git diff --cached --stat
git diff --cached
~~~

Untracked files do not appear in standard diffs. Use status to spot and read new files within review scope. Looking only at `git diff` while ignoring staged or untracked files can miss parts of the change.

### 4.2. Do not assume every edit belongs to the current task

A working tree may contain edits from the user or other concurrent tasks. Compare against the initial state and task scope. **Never delete, reset, or overwrite edits with unclear ownership** just because they fall outside the expected diff. Ask the author or owner before deciding how to handle them.

## 5. Group Files to Spot Out-of-Scope Changes

| File group | Usually valid reasons | Questions to ask |
| --- | --- | --- |
| Production code | Moving policies, updating callers, adding adapters | Did behavior change unintentionally? |
| Unit tests | Protecting policies and branches | Do tests assert outcomes or only mock interactions? |
| Contract/integration tests | Protecting APIs and side effects | Do they test the real consumer contract? |
| Documentation | Updating usage or decision records | Does content reflect the real implementation? |
| Configuration | Dependency wiring, lint, or test setup | Does it alter runtime behavior? |
| Lockfile | Intentional dependency updates | Which packages changed and why? |
| Migration/schema | Requested data changes | Is it truly in scope with a rollback/forward plan? |
| Generated code | Emitted from schemas or generators | Did sources or generator versions change? |
| Snapshot/fixture | Observed outputs changed | Is it valid or just updating snapshots to pass tests? |
| Build output | Artifacts required by repository convention | Should it be committed per project rules? |

No file category is automatically right or wrong. What matters is that **every change has a traceable origin and rationale**.

## 6. Recognizing Out-of-Scope Signals

Warning signs requiring you to pause and ask:

- A file unrelated to the capability being refactored is edited.
- API responses, error codes, or event names change even though the change brief requires keeping them.
- Formulas, rounding, currency units, or validation order change.
- A production dependency is added without explanation.
- Migrations or config edits appear without being in the plan.
- Many files are reformatted wholesale, obscuring logic diffs.
- Snapshots are updated in bulk without behavioral explanations.
- Tests are deleted, assertions removed, or conditions loosened just to pass.
- New `catch` blocks swallow exceptions or turn specific errors into generic ones.
- Access checks, tenant filters, or authorization guards are removed.
- Side effects move, swap order, or fire multiple times.
- Dead code, TODOs, or new abstractions appear that do not serve the goal.

One signal is not final proof. For instance, a lockfile might change because of a needed test helper dependency; verify whether that dependency is genuinely needed and whether it impacts runtime.

## 7. Example: Refactoring Cancellation Fee Policy

Suppose the system has three adapters:

- Customer API returns field **cancellationFeeVnd**.
- Support API returns field **fee**.
- Partner API returns field **feeVnd**.

All adapters follow the same rule: cancellation fee depends on hours before dispatch. The confirmed current rule is:

| Remaining time | Cancellation fee |
| --- | ---: |
| 48 hours or more | 0% |
| From 24 to under 48 hours | 5% |
| Under 24 hours | 10% |

Amounts round **up** to whole VND. Adapters use different DTOs while sharing fee semantics. The goal is moving the formula into an internal policy while preserving DTOs, error codes, events, and persistence.

This example assumes input amounts are non-negative integer VND within JavaScript's safe integer range; rate basis points range from 0 to 10,000. The snippet uses `BigInt`, so the runtime and TypeScript config must target ES2020 or higher.

### 7.1. Before refactoring

~~~ts
type CancellationInput = Readonly<{
  paidAmountVnd: number;
  hoursBeforeDispatch: number;
}>;

function calculateFeeInCustomerApi(
  input: CancellationInput
): number {
  const rateBps = input.hoursBeforeDispatch >= 48
    ? 0
    : input.hoursBeforeDispatch >= 24 ? 500 : 1_000;

  return Number(
    (BigInt(input.paidAmountVnd) * BigInt(rateBps) + 9_999n)
    / 10_000n
  );
}
~~~

Support and Partner have equivalent formulas inside their respective adapters. This is a form of **Duplicate Code**: one business decision implemented in multiple places.

### 7.2. After an on-target refactor

~~~ts
export function calculateCancellationFeeVnd(
  input: CancellationInput
): number {
  const rateBps = input.hoursBeforeDispatch >= 48
    ? 0
    : input.hoursBeforeDispatch >= 24 ? 500 : 1_000;

  const fee = (
    BigInt(input.paidAmountVnd) * BigInt(rateBps) + 9_999n
  ) / 10_000n;

  return Number(fee);
}
~~~

Adapters call the new policy and map results to their own DTOs:

~~~ts
const feeVnd = calculateCancellationFeeVnd(input);

return {
  orderId: order.id,
  cancellationFeeVnd: feeVnd,
};
~~~

The Support adapter keeps returning **fee**, and Partner keeps returning **feeVnd**. The internal policy has a single source of truth; consumer contracts remain preserved.

## 8. Reading Hunks to Catch Behavior Changes

Suppose the diff contains these edits:

~~~diff
- const feeVnd = Math.ceil(amountVnd * rateBps / 10_000);
+ const feeVnd = Math.floor(amountVnd * rateBps / 10_000);
~~~

This changes rounding, not just code location. For non-divisible amounts, the fee drops by one VND. When the goal is a behavior-preserving refactor, this edit is out of scope and must be reverted or separated into a distinct business requirement.

Another hunk:

~~~diff
- return { orderId, cancellationFeeVnd: feeVnd };
+ return { orderId, feeVnd };
~~~

The response field name changed. Even if internal tests are updated to match the new name, existing consumers can break. This is a contract change requiring explicit versioning/migration decisions.

Another hunk:

~~~diff
- await repository.save(cancellation);
- await eventBus.publish(cancellationCompleted);
+ await eventBus.publish(cancellationCompleted);
+ await repository.save(cancellation);
~~~

Side-effect order changed. If publishing succeeds while saving fails, consumers receive an event for an unpersisted cancellation. This alters operational semantics and must be analyzed even if the function's final return value is unchanged.

## 9. Compare Before and After Using a Behavior Matrix

Instead of asking only "are tests green?", build a table of behaviors to preserve:

| Behavior | Before refactor | Post-refactor confirmation needed |
| --- | --- | --- |
| 48-hour threshold | 0% fee | Still 0% at exact 48 hours |
| 24-hour threshold | 5% fee | Still 5% at exact 24 hours |
| Under 24 hours | 10% fee | Still 10% |
| Rounding | Round up to whole VND | Unchanged |
| Input amount | Non-negative integer VND | Validation unchanged |
| Customer response | **cancellationFeeVnd** | Field name and type unchanged |
| Support response | **fee** | Field name and type unchanged |
| Partner response | **feeVnd** | Field name and type unchanged |
| Error contract | Published error codes | Unchanged unless otherwise scoped |
| Event | Name, payload, emit timing | Unchanged |
| Persistence | Save state before publishing per current flow | Order/transaction semantics unchanged |

A behavior matrix turns an abstract goal into checkable questions. It is especially helpful when refactoring multiple adapters, since each adapter may hold a distinct contract despite sharing one policy.

## 10. Cross-Check Changes Against Contracts

Contracts extend beyond TypeScript types. Check these layers:

| Contract | Example | Out-of-scope signal |
| --- | --- | --- |
| HTTP route | Method, path, status | Route or status code changed |
| Request DTO | Fields, optional/null, defaults | Fields removed or semantics changed |
| Response DTO | Names, types, formats | Fields renamed or units changed |
| Error contract | Error codes, types, mappings | Specific errors replaced by generic ones |
| Event | Name, schema, version | Renamed or dropped fields |
| Database | Columns, constraints, indexes | Unplanned migrations |
| Authorization | Tenants, actors, permissions | Checks removed or scopes changed |
| Timing/order | Write, publish, callback ordering | Side effects occur earlier/later |
| Idempotency | Keys and retry behavior | Retries cause duplicate side effects |
| CLI/file export | Flags, columns, formats | Consumer scripts broken |

If a contract must change, classify it as a **contract change**. Do not let it slip through under the label "internal refactor."

## 11. Inspect Test Diffs, Not Just Test Results

Tests can change in several ways:

- New tests add protection for previously uncovered behavior.
- Old assertions move into helpers while verifying the same condition.
- Fixtures change because domain structures were refactored.
- Snapshots change because outputs intentionally changed.
- Assertions are deleted or loosened.
- Tests are skipped or timeouts raised to dodge failures.
- Mocks are configured to return desired results without exercising real implementation.

### 11.1. Signs of weakened tests

~~~diff
- expect(result.cancellationFeeVnd).toBe(5000);
+ expect(result).toBeDefined();
~~~

The new assertion no longer protects the fee amount. The test passes even if the policy returns the wrong number.

~~~diff
- expect(publish).toHaveBeenCalledTimes(1);
+ // event assertion removed
~~~

If the event is part of the contract, removing the assertion weakens protection. You may replace it with an appropriate integration/contract test, but point out where the new coverage lives.

### 11.2. Check whether tests reflect the rules

- Are exact thresholds and immediate neighbors on both sides tested?
- Are fractional/rounding cases tested?
- Are error cases and invalid inputs tested?
- Are DTOs per adapter tested?
- Are events and side-effect ordering tested?
- Are retries/idempotency tested if required by the flow?
- Were any tests deleted without an equivalent replacement?

Green tests matter only when assertions stay strong and test the right contracts.

## 12. Split Out-of-Scope Changes into Separate Work Items

During diff review, an out-of-scope edit may still be a good improvement. For example, the author notices the Partner API uses inconsistent field naming and wants to standardize it. That can be reasonable, yet should not be mixed into a behavior-preserving refactor without consumer migration.

Classify findings:

| Finding type | Action |
| --- | --- |
| Bug from refactor unintentionally changing behavior | Fix within the same change |
| Unrelated, unnecessary edit | Remove from diff in agreement with owner |
| Valid improvement outside goal | Split into a separate PR/task |
| Contract change required to meet goal | Update scope, versioning, and acceptance criteria |
| Generated file updated because source changed | Verify generator and source; keep artifact if required by workflow |
| Change of unclear origin | Pause conclusions; ask author/owner |

Do not automatically revert every file outside an initial list. A test, adapter, or doc edit may be essential to protect the refactor. Ask for **rationale and a link to the goal**.

## 13. Distinguish Valid Supporting Changes from Scope Creep

Some supporting changes are routinely necessary:

- Adding tests for behavior before moving code.
- Adding test doubles or dependency wiring.
- Updating imports/exports after moving functions.
- Updating docs describing new module boundaries.
- Updating generated clients when source schemas changed in scope.
- Adding architecture tests blocking imports of private modules.

Some changes usually need splitting out:

- Renaming public APIs unnecessary for moving the policy.
- Altering fee rates or rounding rules.
- Modifying database schemas "while we're in here" during a refactor.
- Major framework upgrades or unrelated package bumps.
- Reformatting the entire repository when only one module needed edits.
- Deleting legacy behavior without owner sign-off.

**Test criterion:** if we remove that change, does the refactor still achieve its goal and keep contracts intact? If yes, it may be scope creep. If no, explain the dependency and check its risk.

## 14. Useful Git Tools During Review

### 14.1. Inspect changes by file and hunk

~~~bash
git diff --name-status
git diff --stat
git diff --unified=40
git diff --word-diff
git diff -- path/to/file.ts
~~~

- **unified=40** displays wider context around hunks to reveal surrounding conditions and callers.
- **word-diff** helps spot field renames, literal changes, or short expression edits.
- Filtering by path helps focus, though you still need to check the full file list afterward.

### 14.2. Compare staged and unstaged changes

~~~bash
git diff
git diff --cached
git status --short --untracked-files=all
~~~

Inspect both states to know exactly what will be committed and what edits remain. If untracked files exist, open and read them; they do not appear in diffs until staged.

### 14.3. Compare against the right base

When reviewing a branch, identify the base commit it branched from or the PR's target commit. For example:

~~~bash
git diff BASE...HEAD --stat
git diff BASE...HEAD
~~~

Substitute `BASE` with the actual commit or ref of the target branch. Triple dots compare the merge base against `HEAD`; other forms yield different scopes. Avoid guessing a ref if the repository base is unconfirmed.

### 14.4. Flags to use with caution

- **ignore-all-space** helps read logic amidst formatting-only diffs, yet never use it for final review because whitespace matters in YAML, Python, shell, and text formats.
- **find-renames** detects file moves/renames, yet you still must read changed contents.
- **binary** is useful when generating binary patches, not for making binary diffs readable.
- **check** catches some whitespace errors; it does not verify behavior.

## 15. Reading Generated Files, Lockfiles, and Snapshots

Auto-generated files can be huge. Do not skip them entirely just because they are hard to read:

1. Identify the source file and the command/generator producing the artifact.
2. Check generator version and related dependencies.
3. Inspect changes in the source schema/config first.
4. Confirm the artifact matches the source and whether repo conventions commit it.
5. Check whether generated files outside the target module changed.
6. For lockfiles, inspect which packages were added/removed/upgraded and whether those dependencies are relevant.
7. For snapshots, verify new outputs against behavior/contracts rather than rubber-stamping snapshot updates.

A generated file changing when its source did not can stem from tool versions, environment, or manual edits. Find the cause before accepting.

## 16. Step-by-Step Review Workflow

1. **Read goals and acceptance criteria.** Record behaviors to preserve and behaviors allowed to change.
2. **Capture scope status.** Inspect status, staged, unstaged, and untracked files.
3. **Read the file list.** Group by production, tests, contracts, config, generated artifacts, and docs.
4. **Scan the overall diff.** Spot unexpected files or hunks before diving deep.
5. **Trace call flows.** Check affected callers, owners, adapters, and consumers.
6. **Cross-check behavior matrix.** Inspect boundaries, errors, rounding, ordering, states, and side effects.
7. **Cross-check contracts.** APIs, events, schemas, CLIs, and authorization.
8. **Review test diffs.** Look for new assertions, deleted assertions, snapshots, and skipped tests.
9. **Check supporting files.** Lockfiles, migrations, generated code, configs, and formatting.
10. **Run or review appropriate test evidence.** Distinguish tests executed, tests added, and tests not run.
11. **Classify findings.** Bugs to fix, out-of-scope edits, improvements to split, or explained changes.
12. **Write actionable comments with location and impact.** Point out exact hunks, affected behavior, and verification steps.

### 16.1. Review in order of risk

If the diff is large, prioritize reading:

- Authentication, authorization, and tenant isolation.
- Money, rounding, currency, and transaction states.
- Database writes, migrations, and event publishing.
- Error handling, retries, and idempotency.
- Public APIs and consumer contracts.
- Business branches and test edits.

Then check formatting, renames, docs, and generated files. This ordering surfaces high-consequence changes early.

## 17. Writing Actionable Review Comments

A useful comment includes:

1. **Location:** exact file and section/hunk.
2. **Observation:** what the lines of code changed.
3. **Impact:** which behavior or contract may break.
4. **Link to goal:** why it is out of scope or needs a decision.
5. **Request:** fix, add tests, explain, or split out.

Example:

~~~text
In the Partner adapter, response field feeVnd was renamed to
cancellationFeeVnd. The change brief requires preserving the Partner contract.
Current consumers may fail to parse the new response. Please keep
the feeVnd field in the adapter or split versioning the contract into
a separate change with consumer migration and contract tests.
~~~

Avoid vague comments like "this diff looks too broad" without citing files, behaviors, or evidence. Also avoid dictating a single implementation if several options satisfy the contract; state the requirement and let the author choose.

### 17.1. Severity classification

| Severity | When to use | Example |
| --- | --- | --- |
| **Blocker** | Severe risk or breaks a core contract | Dropping tenant authorization, wrong money calculations |
| **Must fix** | Out-of-scope change or confirmed regression | Renaming response field in an API-preserving refactor |
| **Should fix** | Missing evidence/tests for important behavior | Not testing rounding thresholds |
| **Question** | Insufficient information to conclude | Config file edited without rationale |
| **Suggestion** | Optional improvement, can be split out | Clearer helper name |

Keep severity conventions consistent across the team. Do not mark style preferences as Blockers.

## 18. Practice Scenarios

### Scenario A — Rounding changed

The goal is moving a fee formula into a policy. The diff changes `Math.ceil` to `Math.floor`; all existing tests pass.

**Question:** Is this an out-of-scope change?

**Hint:** Yes, if old rounding was confirmed behavior and scope required preserving it. Add tests for non-divisible amounts; keep old rounding or open a separate business requirement.

### Scenario B — DTO field renamed

An adapter renames a response field from `fee` to `feeVnd` because the new name is more consistent.

**Question:** Is this acceptable since internal types compile?

**Hint:** Compilation proves nothing here. External consumers may depend on the JSON field. Keep the old contract or version it with a migration plan and contract tests.

### Scenario C — Lockfile changed

A policy refactor adds a test helper, yet the lockfile upgrades a production package and several transitive dependencies.

**Question:** What needs checking?

**Hint:** Check which dependencies changed and why, whether the helper package is truly needed, whether versions affect runtime, and whether existing dependencies suffice. Do not blindly revert if the package bump is a valid prerequisite.

### Scenario D — Snapshots updated in bulk

After refactoring, 40 snapshots change due to JSON key order and some error messages.

**Question:** Can you update all snapshots to make tests green?

**Hint:** Separate harmless serialization key order from meaningful error messages/contracts. Read snapshot diffs, check API contracts, and update only approved changes.

### Scenario E — Tests deleted

An old test is deleted because it tested a private helper; no equivalent new test exists.

**Question:** Must the private helper test be kept?

**Hint:** Not necessarily. However, the behavior it guarded must be tested at the new policy/public boundary. Ask for the replacement test and protected cases.

### Scenario F — Generated client changed

A generated client file changes hundreds of lines while the source schema is untouched.

**Question:** What should be investigated?

**Hint:** Check generator version, configuration, environment, and schema sources. If caused solely by a tool version bump, decide whether that is in scope; never accept unexplained artifacts.

### Scenario G — Event publish moved before save

Refactoring swaps the order of event publishing and cancellation record persistence. Tests only assert the function returns status `CANCELLED`.

**Question:** What evidence is missing?

**Hint:** You must check persistence/event ordering, failure paths, and outbox/transaction contracts. Final return values alone do not prove side effects are safe.

### Scenario H — Files outside the module reformatted

A formatter ran at the root and changed 80 unrelated files.

**Question:** Should it stay as-is since formatting does not change behavior?

**Hint:** Check repo conventions and reviewability. If formatting is unnecessary for the goal and obscures logic diffs, propose splitting it into a separate commit/PR or reverting out-of-scope edits after verifying ownership.

## 19. Checklist for Reviewing Diffs for Out-of-Scope Changes

1. **Goal:** Are there a clear change brief and acceptance criteria?
2. **Behavior:** Which behaviors must stay intact? Which may change?
3. **File inventory:** Have modified, added, deleted, renamed, staged, unstaged, and untracked files all been checked?
4. **Hunk rationale:** Does every edit tie directly to the goal?
5. **Callers:** Have callers, consumers, jobs, and external integrations been traced?
6. **Contracts:** Did routes, DTOs, events, errors, schemas, CLIs, or authorization change?
7. **Data:** Did units, rounding, nullability, defaults, migrations, or persistence change?
8. **Side effects:** Were save/publish order, retries, idempotency, and transactions preserved?
9. **Tests:** Do new tests cover the right behaviors? Were assertions deleted, loosened, or skipped?
10. **Artifacts:** Do lockfiles, generated code, snapshots, configs, and build outputs have clear provenance?
11. **Scope creep:** Should any improvements be split into separate tasks?
12. **Evidence:** Which tests ran, which were merely added, and which remain missing?
13. **Review comments:** Do comments state location, impact, and concrete requests?
14. **Ownership:** Are there edits of unclear ownership to verify before altering?
15. **Final diff:** After addressing feedback, were the final diff and working tree re-reviewed?

## Key Takeaways

- **Diff review must start from goals and contracts to preserve**, not just file lists or line counts.
- **An out-of-scope change can break rounding, errors, DTOs, events, authorization, side-effect ordering, or data**, even while existing tests pass.
- **Check staged, unstaged, and untracked files**, group files, and trace consumers; never delete edits of unclear ownership.
- **Classify findings** into bugs to fix, contract changes needing decisions, improvements to split out, or justified supporting changes.
- **Cross-check behavior matrices, test diffs, and operational evidence** to confirm refactoring preserved behavior and did not silently expand scope.
