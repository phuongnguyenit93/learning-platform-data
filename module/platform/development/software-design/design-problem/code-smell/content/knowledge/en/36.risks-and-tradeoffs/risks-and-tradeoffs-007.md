# Avoiding Fixing Multiple Smells at Once, Which Makes Root-Cause Attribution Difficult

A single class can simultaneously exhibit Long Method, Duplicate Code, Feature Envy, and cross-module dependencies. That does not mean you should address all of them in the same change set. If you extract methods, move responsibilities to another class, unify policies, change an API, and alter persistence all at once, and tests fail, it is very hard to tell which edit caused the failure. Conversely, if tests stay green, it is still hard to tell which change actually reduced risk and which only added structural complexity.

A safe refactoring pass requires controlling **change scope and root-cause traceability**. Each slice should have one primary structural goal, a clear behavior or invariant to preserve, a verifiable caller scope, and a clean rollback point. Related smells can still be addressed under one overall plan, but should be split into independently observable and verifiable steps.

This lesson belongs to the **Risks and Trade-offs** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module helps identify Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery, verify them with context, tests, and metrics, and select appropriate refactorings. This lesson focuses on how to **avoid fixing multiple smells simultaneously in ways that obscure root-cause attribution**, while handling cases where smells have technical dependencies on one another.

## 1. Learning Objectives

After this lesson, you can:

- Explain why making multiple structural changes at once reduces the ability to pinpoint regressions.
- Distinguish a smell, a root-cause hypothesis, and a refactoring goal.
- Define small change slices by behavior, invariant, dependency boundary, and callers.
- Separate bug fixes or requirement changes from behavior-preserving refactorings.
- Establish baselines and characterization tests before changing legacy structure.
- Sequence the handling of Long Method, Duplicate Code, Feature Envy, Large Class, and Shotgun Surgery.
- Recognize when multiple changes must be coordinated in one slice due to technical dependencies.
- Use commits, diffs, tests, and reverts to narrow investigation scope.
- Classify test failures as regressions, baseline failures, flaky tests, contract breaks, or environment errors.
- Avoid artificial splits that leave the system unbuildable or violating invariants mid-way.
- Evaluate effectiveness by behavior, change coupling, defects, and traceability rather than just file or line counts.
- Clearly explain trade-offs when a larger-than-expected refactoring slice is necessary.

## 2. Why Not Fix Multiple Smells at Once?

Suppose CheckoutService has a long method containing a discount formula copied in InvoiceService, reads deeply into Customer fields, and calls an internal repository directly. You decide to do all of these at once:

1. Extract Function on the long method.
2. Extract Class for the discount policy.
3. Move Method to Customer.
4. Create a new module API.
5. Change DTOs and schemas.
6. Switch consumers to events.

Each action may make sense in isolation. Yet combining them into one large diff means a failing checkout test could stem from rounding, ownership, DTO mapping, transactions, or event ordering. Reviewers also struggle to tell which parts are refactoring and which accidentally changed behavior.

### 2.1. Three Kinds of Ambiguity Appear

**Causal ambiguity:** multiple changes can produce the same symptom. For instance, a wrong total could stem from Extract Function changing rounding order or a shared policy receiving the wrong input.

**Scope ambiguity:** when a test fails, it is unclear whether the bug originates in the new class, new API, new adapter, or old callers.

**Impact ambiguity:** if performance degrades or regressions spike, you do not know which change caused the side effect.

When multiple variables change simultaneously, before/after comparison loses diagnostic value.

### 2.2. Traceability Examples

| Change Approach | When a Test Fails | Localization Precision |
| --- | --- | --- |
| One slice doing only Extract Function, preserving behavior | Inspect the extracted function and its split caller | High |
| One slice extracting a policy and migrating one consumer | Inspect the policy contract and that consumer | Fairly high |
| One diff changing policy, module API, DTO, and database | Multiple competing causes | Low |
| Multiple smells fixed across small commits, each with evidence | Can pinpoint the exact commit/slice that changed behavior | High |
| Multiple smells fixed in one commit without intermediate tests | Must reconstruct the entire chain of edits | Low |

The goal is not to minimize line counts in every commit at all costs. The goal is to **minimize the number of hypotheses you must investigate when a check fails**.

## 3. Distinguish Smell, Cause, and Action

A smell is a signal to investigate, not an automatic command to refactor.

| Signal | Possible Cause | Actions to Consider |
| --- | --- | --- |
| Long Method | Multiple steps, abstraction levels, or mixed side effects | Extract Function, Decompose Conditional |
| Duplicate Code | One copied policy, or two rules that only look alike superficially | Extract Policy if semantics truly match |
| Feature Envy | Behavior lives far from the data/invariants it uses | Move Method or relocate responsibility |
| Large Class | Multiple independent reasons to change | Extract Class along responsibility axes |
| Shotgun Surgery | One change requires editing many places | Clarify ownership, contracts, and module boundaries |
| Divergent Change | One class changes for unrelated request types | Split responsibilities along axes of change |
| Inappropriate Intimacy | One component knows too much about another's internals | Encapsulation, facade, or narrower public API |

For example, two similar fee-calculation blocks are not automatically Duplicate Code. One may compute estimated fees while the other computes settled amounts with a different rounding rule. Merging them before confirming semantics can cause regressions.

### 3.1. One Smell May Be a Symptom of Another

A Long Method may contain a copied policy. A Large Class may grow because multiple consumers pushed responsibilities into one manager. Shotgun Surgery may result from unclear ownership rather than merely having many files.

Look for the **root cause of pain** rather than counting smells. If one root cause creates three signals, one targeted refactor may relieve all three; still check the impact after each slice.

### 3.2. No Need to Fix Every Smell in One Pass

A class with five smells does not require five immediate refactors. Prioritize by risk, upcoming changes, testability, and dependencies. Record remaining smells to address when evidence or an appropriate window arises.

## 4. Defining a Verifiable Refactoring Slice

A good refactoring slice has six elements:

1. **Structural goal:** e.g., extract discount calculation from CheckoutService.
2. **Behavior to preserve:** identical inputs and state yield identical outputs, errors, and side effects.
3. **Caller scope:** which methods/classes/modules are affected.
4. **Pre-change evidence:** tests, logs, contracts, or business cases.
5. **Post-change verification:** tests capable of catching deviations.
6. **Rollback point:** a commit or change boundary that can be reverted without breaking stable parts.

### 4.1. One Primary Goal Does Not Mean Editing Only One Line

Extracting a method may require creating a new file, updating imports, and adjusting a few callers. Those edits can belong to one slice if they all serve one goal and are verified under one contract.

Conversely, editing only two lines while simultaneously changing rounding rules and database persistence involves two distinct behavior/risk changes.

### 4.2. Write a Clear Goal Statement

A good description:

> Extract pure discount calculation from CheckoutService while keeping results identical across current customer types and thresholds; callers continue receiving the same results.

An overly broad description:

> Clean up CheckoutService, fix smells, and improve checkout architecture.

The first is verifiable. The second specifies neither behavior, scope, nor completion criteria.

## 5. Separate Refactoring from Behavior Changes

Strictly speaking, refactoring changes code structure without changing observable behavior. Bug fixes or requirement changes may be needed in the same area, but must be identified separately.

For instance, existing code uses Math.round, whereas new business rules require Math.floor. Swapping the operator is not a behavior-preserving refactor; it is a rule change.

### 5.1. Separate Two Goals

| Goal | Question | Evidence |
| --- | --- | --- |
| Refactoring | Do identical inputs preserve outputs, errors, and side effects? | Characterization/regression tests |
| Bug fix | In which cases is current behavior wrong? | Bug report, requirements, reproducing test |
| Feature change | What new rule is requested? | Product/domain acceptance criteria |
| Migration | How do old data/contracts transition to new ones? | Compatibility and migration tests |

If both refactoring and a bug fix are needed, they can happen close together while keeping commits, tests, and rationales separate. For example, first extract the calculation preserving the existing formula; then update rounding under a separate ticket.

### 5.2. When Physical Separation Is Impossible

Sometimes a bug can only be fixed safely while extracting a method or changing a contract. In that case:

- Explicitly document old behavior and new behavior.
- Have a test reproducing the bug before fixing.
- Separate structural edits and semantic edits in the diff where feasible.
- If they must share a commit, describe each change and test them separately.
- Do not label the entire change a behavior-preserving refactoring.

Transparency about behavior matters more than forcing every change under one label.

## 6. Baselines and Characterization Tests

Before altering legacy code, record the behavior currently relied upon by consumers. Tests should cover decision-changing cases:

- Valid and invalid inputs.
- Boundary values.
- State transitions.
- Null/empty/missing data.
- Errors and exceptions.
- Side effects and execution order.
- Rounding, timezone, or locale where relevant.
- Authorization and tenant scope.
- Duplicate requests/retries if applicable.

Example:

~~~typescript
function calculateDiscount(
  customerType: string,
  total: number
): number {
  if (customerType === "VIP" && total >= 2_000_000) {
    return Math.floor(total * 0.10);
  }

  if (customerType === "VIP") {
    return Math.floor(total * 0.05);
  }

  if (customerType === "MEMBER" && total >= 1_000_000) {
    return Math.floor(total * 0.03);
  }

  return 0;
}
~~~

Characterization tests capture existing behavior:

~~~typescript
describe("legacy discount behavior", () => {
  it.each([
    ["VIP", 2_000_000, 200_000],
    ["VIP", 1_999_999, 99_999],
    ["MEMBER", 1_000_000, 30_000],
    ["MEMBER", 999_999, 0],
    ["STANDARD", 2_000_000, 0]
  ])("keeps the existing result", (type, total, expected) => {
    expect(calculateDiscount(type, total)).toBe(expected);
  });
});
~~~

These values are illustrative. Before using in a real project, confirm discount rules and rounding with the domain owner.

### 6.1. Tests Must Have Meaningful Assertions

A test asserting only that a function was called does not prove behavior remained unchanged. Verify outputs, state, errors, or side effects observed by callers.

### 6.2. Baselines Need Not Be 100% Green

Record pre-existing failing or flaky tests before refactoring. When a new failure occurs, compare against the baseline to avoid misattributing pre-existing failures to your refactor. Never use a red baseline to dismiss an unclassified new failure.

## 7. Sequencing Related Smells

There is no single fixed sequence for every codebase. A commonly useful approach:

1. Protect behavior with tests.
2. Extract pure logic or a clearly bounded step.
3. Clarify ownership of policies and data.
4. Move responsibilities to the invariant owner.
5. Introduce contracts/module boundaries if coupling evidence warrants.
6. Migrate consumers one by one.
7. Remove duplicate or legacy access paths once no consumers remain.
8. Run regression/integration tests at integration checkpoints.

### 7.1. Why Not Start with Module Boundaries?

If internal logic is still murky, creating a new API may simply wrap a large method and tangled conditionals behind a facade. Understand behavior and responsibilities first. However, if the core pain is cross-module data access, establishing a boundary early may be needed to protect ownership.

### 7.2. Do Not Always Split Methods First

A method may be long because it orchestrates a clear sequential transaction. Indiscriminate Extract Function can produce confusing tiny helpers. Extract only when a block carries a distinct meaning, can be named clearly, and improves readability/testability.

### 7.3. Order Must Follow Real Dependencies

If Move Method requires a new type, introducing the type/contract first makes sense. If consolidating Duplicate Code requires confirming two policies match, test semantics before deleting the copy. Do not follow a rigid checklist while ignoring the dependency graph.

## 8. Case Study: CheckoutService with Multiple Smells

Suppose a commerce system has:

~~~typescript
class CheckoutService {
  async checkout(order: Order, customer: Customer): Promise<void> {
    if (customer.type === "VIP") {
      if (order.total >= 2_000_000) {
        order.discount = Math.floor(order.total * 0.10);
      } else {
        order.discount = Math.floor(order.total * 0.05);
      }
    } else if (
      customer.type === "MEMBER" &&
      order.total >= 1_000_000
    ) {
      order.discount = Math.floor(order.total * 0.03);
    }

    const tax = Math.round(
      (order.total - order.discount) * order.taxRate
    );

    order.finalTotal = order.total - order.discount + tax;

    await database.save(order);

    if (customer.email) {
      await fetch("/notifications/checkout", {
        method: "POST",
        body: JSON.stringify({
          orderId: order.id,
          total: order.finalTotal
        })
      });
    }
  }
}
~~~

The system also has InvoiceService with a similar discount formula. CheckoutService also reads deeply into customer, writes directly to the database, and sends HTTP requests.

Potential smells include:

- **Long Method:** discount calculation, tax, order persistence, and notification in one method.
- **Duplicate Code:** discount logic also appears in invoices.
- **Feature Envy:** some customer-specific decisions may sit in the wrong place.
- **Large Class:** if the class also holds many other workflows.
- **Shotgun Surgery:** changing policy forces edits in both checkout and invoice.

Do not fix all five signals in one diff. First confirm whether the discount policies are truly identical, whether customer owns behavior or only provides data, and whether notifications have a separate contract.

## 9. Sliced Refactoring Plan

### Slice 0 — Record Baseline

- Verify discount, tax, and finalTotal outputs.
- Check save and notification ordering.
- Record exceptions when database or HTTP fails.
- Find callers of checkout and invoice.
- Document pre-existing failing/flaky tests.

**Done criteria:** Behaviors to preserve have tests or confirmed documentation.

### Slice 1 — Extract Discount Calculation

Create a pure function taking customer type and total. Move only the discount formula without changing ownership or module APIs yet.

Run characterization tests and CheckoutService regression tests.

~~~typescript
function discountFor(
  customerType: string,
  total: number
): number {
  if (customerType === "VIP" && total >= 2_000_000) {
    return Math.floor(total * 0.10);
  }

  if (customerType === "VIP") {
    return Math.floor(total * 0.05);
  }

  if (customerType === "MEMBER" && total >= 1_000_000) {
    return Math.floor(total * 0.03);
  }

  return 0;
}
~~~

Do **not** simultaneously move discount to a new module or change rounding rules. The goal is to isolate the calculation and preserve output.

### Slice 2 — Verify Duplicate Code

Compare InvoiceService's formula against the new function:

- Do inputs have the same meaning?
- Is rounding identical?
- Is discount applied before/after tax in both places?
- Are there differences by invoice status or timing?
- Do existing tests confirm the same contract?

If semantics match, migrate one consumer to the shared function. Run tests for that consumer. Then migrate the second consumer in a separate slice.

If semantics differ, keep two separate policies with clear names; do not merge merely because code looks similar.

### Slice 3 — Separate Orchestration from Side Effects

Once calculation is stable, persistence and notification can be separated behind ports:

~~~typescript
interface OrderRepository {
  save(order: Order): Promise<void>;
}

interface CheckoutNotifier {
  notifyCompleted(input: {
    orderId: string;
    total: number;
  }): Promise<void>;
}
~~~

Create seams only if needed to clarify responsibility, testability, or boundaries. Test save and notification ordering, especially when save fails. This is separate from extracting discounts.

### Slice 4 — Confirm Ownership Before Move Method

If logic sits in CheckoutService yet relies heavily on customer policy, determine whether Customer truly owns that rule. If discount depends on order total, campaigns, currency, and customer tier, a DiscountPolicy may be a better owner than the Customer entity.

Move methods based on ownership and invariants, not by counting how many fields a method reads.

### Slice 5 — Shift Module Boundaries if Needed

If Invoice and Checkout import each other's internal policies or query the same table directly, create a small public contract. Migrate consumers one by one, run contract/architecture tests, and only then remove old internal paths.

### Slice 6 — Reassess Remaining Large Class/Shotgun Surgery

After these steps, inspect whether the class still has multiple reasons to change and whether policy changes still force multi-module edits. If new evidence remains, create the next slice. Do not keep splitting classes simply because smells were listed initially.

## 10. One Primary Change Does Not Mean Ignoring Dependencies

Sometimes an action cannot build or preserve invariants if split apart. For example, changing a method signature requires updating both interface and implementation in the same commit. That can be a valid slice because the edits together realize one contract change.

Distinguish:

- **Necessary supporting edits:** updating imports, signatures, implementations, test fixtures, and minimal callers so a single contract works.
- **Independent changes:** altering tax algorithms, changing schemas, moving ownership, and altering event delivery simultaneously when not required for the primary goal.

### 10.1. Use a Dependency Map

~~~mermaid
flowchart TD
    A[Characterization tests] --> B[Extract pure discount function]
    B --> C{Checkout behavior preserved?}
    C -->|No| X[Investigate / revert this slice]
    C -->|Yes| D[Compare invoice policy]
    D --> E{Semantics identical?}
    E -->|No| F[Keep separate policies, name clearly]
    E -->|Yes| G[Migrate one consumer]
    G --> H[Consumer regression tests]
    H --> I[Migrate next consumer]
    I --> J[Assess boundaries and ownership]
~~~

The diagram illustrates a decision flow; not every project must follow this exact sequence. If the dependency graph differs, adjust slices so each step remains verifiable.

### 10.2. When a Larger Slice Is Needed

If changing an interface requires all callers to compile simultaneously, one atomic commit may be needed. Reduce risk by:

- Keeping behavior unchanged.
- Updating the minimal required set of callers.
- Avoiding unrelated bug fixes or schema redesigns.
- Running type checks, contract tests, and consumer tests.
- Ensuring reverting the commit restores a valid state.
- Explicitly documenting required supporting edits.

The smallest unit is not always one file or one method. It is **the smallest unit that can be verified and rolled back safely**.

## 11. Commits and Pull Requests That Aid Traceability

A good commit captures one primary structural goal. Examples:

- Extract discount calculation without changing results
- Move discount policy behind a shared contract
- Route invoice consumer through discount policy
- Add repository port for checkout persistence

Commit titles should state the outcome, not merely technical mechanics.

### 11.1. When to Split Pull Requests?

Split PRs when a change can be reviewed and merged independently, has its own tests and behavior contract, other edits are not ready, reviewers need to evaluate an architectural decision separately, or it can deploy/roll back incrementally without breaking the system.

Keep changes in one PR when edits must ship together for code to compile or when contracts cannot sit in an intermediate state. Even then, separate logical commits inside the PR.

### 11.2. Do Not Create Artificial Commits

Do not create a commit for every single variable rename or test run. Granular, unbuildable, or meaningless commits clutter history. Every commit should be a coherent slice that can be reviewed and understood.

### 11.3. Commits Do Not Replace Tests

A small commit can still be wrong. Diff size aids traceability; tests and reviews provide behavior evidence.

## 12. Strategy When Tests Fail

When a test turns red after a refactor:

1. Stop making further changes.
2. Confirm the test actually ran and was not skipped.
3. Run the failing test in isolation to reproduce.
4. Compare against the baseline.
5. Identify the most recent slice/commit that changed test status.
6. Read the diff and related dependencies.
7. Classify the failure before fixing.
8. Fix the minimal root cause or revert the problematic slice.
9. Re-run the failing test and affected regression suite.
10. Resume only after understanding the failure.

### 12.1. Use git bisect for Large Commit Ranges

If you have a sequence of commits and know the last passing and first failing commit, git bisect can locate the first commit that altered results. This works well when tests are deterministic and repeatable.

Do not use bisect with flaky tests or uncontrolled external dependencies; results will be unreliable.

### 12.2. Revert Is a Diagnostic Tool

If reverting a slice makes tests pass again, that is evidence the slice relates to the regression. It does not prove which specific line is wrong; narrow down within the diff and reproduce with a focused test.

### 12.3. Do Not Change Multiple Things Just to Make Tests Green

If a test fails due to rounding, do not simultaneously tweak naming, repositories, and notifications just to re-run. Fix the specific cause, keep the diff focused, and re-run relevant tests.

## 13. Classify Failures Before Concluding

| Failure | Signal | Handling |
| --- | --- | --- |
| Regression | Behavior changed after a refactor slice | Reproduce, inspect diff, fix or revert |
| Baseline failure | Already failing before starting | Document; do not misattribute to refactor |
| Outdated test expectation | Test locked onto changed implementation | Verify contract, then update test appropriately |
| Contract break | Consumer/provider disagree on input/output | Fix contract/mapping or compatibility |
| Flaky/environment | Fails inconsistently across time or environments | Isolate clock, network, state, and cleanup |
| Concurrency failure | Fails only under parallel runs or contention | Inspect atomicity, locking, and shared resources |
| Build/type failure | Signatures/imports/types out of sync | Complete the contract slice and rebuild |
| Infrastructure failure | DB/service/runner unavailable | Verify environment and re-run in controlled way |

A test turning green on retry does not close a failure until the underlying flakiness is understood.

## 14. Avoid Slicing Too Small or Too Large

### Too Small

- Extracting a helper called once whose name does not clarify intent.
- Creating an interface for a pure private function solely to mock it.
- Committing each import update separately, leaving unbuildable states.
- Running unrelated tests after every formatting tweak.

Consequences: high ceremony, noisy commit history, and higher review overhead.

### Too Large

- Splitting classes and changing APIs, schemas, and events in one diff.
- Changing multiple policies and consumers without intermediate tests.
- Mixing refactors, bug fixes, and feature changes.
- Deleting compatibility paths before verifying all consumers migrated.

Consequences: hard-to-locate regressions, heavy reviews, and risky rollbacks.

### 14.1. Pragmatic Rule

Slice by **one behavior/invariant or one contract boundary**, not by line count. If a slice touches multiple files to serve a single contract, it may be right. If one file contains two independent changes, split them even though it is one file.

## 15. Avoid Introducing New Smells While Removing Old Ones

Fixing smells individually does not mean splitting mechanically. Poor splits can introduce new smells:

- Over-extracting functions creates dozens of generically named helpers.
- Extracting a class that merely forwards every method creates a Middle Man.
- Moving a method to an object that does not own the invariant creates Feature Envy in reverse.
- Consolidating Duplicate Code into CommonUtils creates a God Module.
- Creating a facade exposing all internal entities preserves the same coupling.
- Splitting modules while sharing databases and transactions without clear owners.

After each slice, ask: did the new structure reduce the identified pain, and did it introduce unnecessary dependencies or indirection?

### 15.1. Do Not Chase Zero Smells

Smells are heuristics. A small switch may be clearer than a multi-class hierarchy. Short duplicated logic with different semantics may belong separate. A large class may be a cohesive aggregate. The goal is lowering risk and cost of change, not erasing every pattern matching a catalog.

## 16. Controlling Behavior Across Consecutive Slices

A refactoring chain can preserve behavior at every slice when contracts are clear. Example:

| Slice | Change | Behavior to Preserve | Verification |
| --- | --- | --- | --- |
| 0 | Baseline | Current outputs/errors/side effects | Characterization tests |
| 1 | Extract Function | Same inputs give same discount | Unit + caller regression |
| 2 | Create policy module | Calculation contract unchanged | Policy unit + type check |
| 3 | Migrate Invoice consumer | Invoice output unchanged | Invoice regression |
| 4 | Migrate Checkout consumer | Checkout output and side effects unchanged | Checkout regression |
| 5 | Remove copy | No remaining legacy consumers | Search/call graph + full relevant tests |
| 6 | Extract persistence seam | Transaction/state behavior preserved | Repository integration |

If behavior changes intentionally, clearly flag which slice carries that change and write corresponding acceptance tests.

## 17. Scoped Verification per Smell

| Smell | First Slice to Isolate | Evidence to Verify |
| --- | --- | --- |
| Long Method | Extract one segment with clear name and meaning | Inputs/outputs, branches, exceptions, side effects |
| Duplicate Code | Verify two blocks share semantics | Boundary cases, rounding, version/policy |
| Feature Envy | Move one behavior to the rightful owner | Invariants, caller behavior, dependency direction |
| Large Class | Extract one independent responsibility group | Contracts of old and new classes |
| Shotgun Surgery | Pick one cross-module policy/contract | Consumer tests, import rules, change coupling |

### 17.1. Long Method

Do not shatter a whole method into ten helpers at once. Extract one meaningful step, test caller and helper, then decide the next step.

### 17.2. Duplicate Code

Before merging, compare semantics and test. After merging, migrate one consumer, verify, then migrate the next. Never delete a copy still used by a distinct policy.

### 17.3. Feature Envy

Determine which object owns the invariant before Move Method. If a method depends on both Customer and Order data, it may belong to a separate domain policy rather than bouncing between entities.

### 17.4. Large Class

Select a group of methods with an independent reason to change. Keep a thin facade if needed for existing callers; do not extract every responsibility in one pass without tests for each group.

### 17.5. Shotgun Surgery

This is often a multi-consumer and boundary problem. Pick one contract, migrate one consumer group, and add architecture/contract tests before removing legacy access paths.

## 18. Measuring Traceability and Refactoring Quality

Consider tracking:

- New test failures per slice.
- Time from failure to identifying the responsible commit/reason.
- Files/modules modified in one batch.
- Independent behaviors/contracts changed together.
- Percentage of commits with relevant tests.
- Number of reverts or hotfixes.
- Consumers still relying on old internal APIs.
- Change coupling before/after.
- Regressions in refactored policies.
- Review time and review rounds caused by confusing scope.

There is no universal threshold across projects. A cross-module change can be reasonable if it serves one contract with thorough tests; a tiny change can still be hard to trace if it mutates pervasive global state.

### 18.1. Do Not Optimize Commit Size Metrics

Small commits do not equal high quality. Never split an atomic operation into unbuildable commits merely to keep line counts low. Optimize for understandability, reviewability, testability, and rollback.

### 18.2. Account for the Overhead of Too Many Slices

If every slice requires separate review, CI, and release overhead, costs can mount. Bundle tightly coupled steps when appropriate while keeping one primary goal and clear test evidence.

## 19. Executing Within a Pull Request

A refactoring PR description might state:

**Problem:** Discount policy lives in CheckoutService with a copy in InvoiceService. Every change edits two places, and boundary tests are insufficient.

**Behavior to preserve:** Current customer types, thresholds, rounding, and tax calculation order.

**Slices:**
1. Add characterization tests.
2. Extract pure discount function.
3. Create DiscountPolicy and migrate checkout.
4. Migrate invoice after verifying semantics.
5. Delete the legacy copy and add internal-import prevention rules if needed.

**Validation:**
- Unit tests for discount policy.
- Regression tests for Checkout and Invoice.
- Type check/build.
- Contract/architecture tests if public boundaries changed.

**Risks:** Rounding, missed consumers, tax ordering, and compatibility.

**Done:** All consumers use the owned policy; outputs and side effects remain intact; tests and build pass; no unintended duplicate copies remain.

This structure helps reviewers follow intent and inspect each part of the diff.

## 20. Trade-offs to Weigh

| Choice | Benefits | Costs/Risks |
| --- | --- | --- |
| One smell per slice | Easy traceability and rollback | More review/CI cycles |
| Multiple dependent edits in one slice | Keeps contracts/builds consistent | Larger diff, needs clear tests |
| Separate PRs | Independent review and merge | May need compatibility layers |
| One PR, separate commits | Single coordination point with clear history | Reviewers still must understand the full PR |
| Refactor before bug fix | Can make logic easier to fix | Delays immediate defect mitigation |
| Bug fix before refactor | Limits damage quickly | May require patching inside messy structure |
| Keep temporary copy | Safe per-consumer migration | Temporary duplicate logic remains |
| Delete copy immediately | Eliminates parallel code | Risky if consumers remain or semantics differ |

No choice wins in every scenario. Choose by dependencies, blast radius, testability, and release needs.

## 21. Common Mistakes

### Mistake 1 — Fixing Every Smell Found

An overly broad change obscures causes. Pick smells with clear risks and goals first.

### Mistake 2 — Slicing by File Count

File count does not reflect behavior. Slice by invariants, contracts, and dependencies.

### Mistake 3 — Mixing Bug Fixes into Refactors

Old and new behaviors blur together. Separate tests and commits whenever possible.

### Mistake 4 — Extracting Every Long Block

Creates tiny meaningless helpers. Extract only when names and boundaries clarify intent.

### Mistake 5 — Merging Superficially Similar Code

Rounding, policy versions, or side effects may differ. Verify semantics first.

### Mistake 6 — Moving Methods by Field Count

Reading many fields does not prove ownership of behavior. Check invariants and domain ownership.

### Mistake 7 — Changing Module APIs and All Consumers Together

Hard to tell which consumer broke the contract. Migrate and test group by group.

### Mistake 8 — Deleting Compatibility Paths Too Early

Callers outside search scope may still exist. Inventory consumers before removal.

### Mistake 9 — Over-Fragmented Commits

Unbuildable or purposeless commits frustrate review. Keep slices small yet coherent.

### Mistake 10 — One Giant Commit

Impossible to trace which edit broke tests. Split by goals and boundaries.

### Mistake 11 — Continuing After Tests Turn Red

Expands the causal search space. Stop, reproduce, and resolve first.

### Mistake 12 — Using Retries to Mask Flaky Tests

Unstable tests remain a risk. Control time, randomness, resources, and cleanup.

### Mistake 13 — Measuring Success by LOC

Refactors may add lines while reducing coupling. Measure behavior and cost of change.

### Mistake 14 — Splitting Classes While Keeping Old Dependencies

New classes still call globals or import internals. Check dependency graphs after each slice.

### Mistake 15 — Having No Rollback Point

A cross-module change that cannot be reverted cleanly makes production rollbacks hard. Design migration/compatibility upfront.

## 22. Practice Exercises

### Exercise A — One Class with Four Smells

CheckoutService has Long Method, Duplicate Code, Feature Envy, and direct database calls.

**Hint:** Do not fix everything at once. Capture baseline, extract pure calculation, verify duplicate semantics, migrate consumers, then address persistence seams in another slice.

### Exercise B — Two Similar-Looking Formulas

Checkout uses Math.floor while Invoice uses Math.round.

**Hint:** Do not jump to Duplicate Code. Verify policy and business rules before merging.

### Exercise C — Test Fails After Extract Function

Totals change at a boundary value.

**Hint:** Stop. Compare old/new outputs, inspect rounding and operation order. Do not proceed to Extract Class.

### Exercise D — API Change Forces Updating Many Callers

A public method changes from boolean to a discriminated union.

**Hint:** An atomic slice covering type, implementation, and minimal callers may be required to build. Do not bundle unrelated database or policy changes.

### Exercise E — Move Method and Authorization

A method reads many Customer fields while also checking tenant permissions.

**Hint:** Separate domain policy from authorization boundaries. Do not move the entire method into Customer just because it reads many fields.

### Exercise F — Multiple Consumers Using Shared Policy

Invoice, Checkout, and Report all contain discount copies.

**Hint:** Migrate one consumer at a time after confirming semantics. Keep temporary copies for unmigrated consumers; delete only after locating all callers.

### Exercise G — One PR Changes Schema, API, and Events

Integration tests fail for unclear reasons.

**Hint:** Split the diff across persistence, public API, and event contracts if possible. If atomic changes are unavoidable, test each contract and document dependency order.

### Exercise H — Small Commits That Do Not Build

Each commit moves one import, leaving intermediate commits uncompilable.

**Hint:** Combine supporting edits into one coherent slice. Small commits must be meaningful and verifiable, not just short.

### Exercise I — Test Fails Only in the Full Suite

A new test passes alone yet fails when run with other tests.

**Hint:** Check global state, shared fixtures, clocks, DB cleanup, and parallelism. This may be test interference rather than a logic regression.

### Exercise J — Revert Makes Tests Pass Again

After reverting one commit, the suite turns green.

**Hint:** That commit is tied to the regression. Narrow down the diff and write a reproducing test; reverting alone does not pinpoint the faulty line.

### Exercise K — Urgent Bug Fix in a Large Class

A pricing bug is miscalculating money, and refactoring the whole class takes days.

**Hint:** Mitigate/fix the bug in a small slice with a reproducing test first; refactor once risk is contained. Keep behavior changes explicit.

### Exercise L — Extract Class Creates a Middle Man

The new class simply forwards every method to the old class.

**Hint:** Check responsibilities and contracts. Without meaningful ownership or abstraction, the new class may be unnecessary.

### Exercise M — Shotgun Surgery Where Edits Are Actually Independent

A ticket modifies order status, email templates, and reports.

**Hint:** Check whether they share one contract or merely one ticket. Three separate slices, each with its own tests, may be warranted.

### Exercise N — Migration Cannot Be Split

API and schema must change together to guarantee consistency.

**Hint:** A larger slice may be necessary. Use compatibility/versioning, migration tests, backups, rollback/recovery plans, and clear contract tests; avoid adding unrelated smell cleanups.

## 23. Refactoring Scope Control Checklist

- [ ] I distinguish smells, root causes, and refactoring actions.
- [ ] I define one primary structural goal per slice.
- [ ] I state behaviors/invariants to preserve or intentional behavior changes.
- [ ] I have read related callers, tests, and dependencies.
- [ ] Baselines and pre-existing failures are recorded.
- [ ] Characterization tests protect under-specified behavior.
- [ ] I do not merge code solely because syntax looks similar.
- [ ] I clarify ownership before Move Method or Extract Class.
- [ ] Necessary supporting edits stay within one coherent slice.
- [ ] Independent changes like schemas, APIs, and policies are separated when possible.
- [ ] Each slice has targeted tests and a clear rollback point.
- [ ] I inspect the diff after tests pass.
- [ ] Test failures are reproduced and classified before proceeding.
- [ ] I do not mix bug fixes/feature changes into refactors without flagging them.
- [ ] Consumers are migrated incrementally before deleting compatibility paths.
- [ ] Commits/PRs describe outcomes and evidence.
- [ ] I do not shrink commit size to the point of breaking builds.
- [ ] I do not measure success purely by LOC or number of smells removed.
- [ ] I check dependencies and newly introduced smells after every slice.
- [ ] I document trade-offs whenever a slice must be larger than usual.

## 24. Conclusion

**Avoiding fixing multiple smells at once preserves a clear link between each change and its test results.** Treat smells as signals, find root causes, document behaviors to preserve, and slice work around one primary structural goal. A slice may span multiple files when serving a single contract; what to avoid is mixing independent changes that make regressions hard to trace.

When smells depend on one another, sequence by real dependencies: protect behavior, clarify policies, migrate consumers, and adjust boundaries step by step. When a contract forces coordinated edits, keep them in one atomic slice with clear tests and rollback. When tests turn red, stop expanding scope, reproduce, and narrow the cause. Success means **every change is purposeful, evidenced, and explainable**, not fixing the most smells in one shot.
