# Running Appropriate Tests After Each Meaningful Group of Changes

Refactoring changes code structure while preserving the behavior that users and systems rely on. Therefore, every meaningful group of changes should be verified before moving on to the next group. If you batch too many edits before running tests, when a test fails it becomes difficult to tell which change broke behavior, broke a contract, or merely exposed a pre-existing bug.

An effective workflow starts by understanding current behavior, selecting tests capable of catching the change's risks, performing a small refactor slice, and re-running the relevant checks. When a slice touches multiple modules, persistence, or public APIs, test scope must expand accordingly. The goal is feedback fast enough to fix errors while causes are fresh, alongside integration-level evidence before wrapping up.

This lesson belongs to the **Refactoring Workflow** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module teaches identifying Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery, verifying with context, tests, and metrics, and then choosing suitable refactorings. This lesson covers **running appropriate tests after each meaningful group of changes**, from initial characterization tests through regression suites and post-integration verification.

## 1. Learning Objectives

After this lesson, you can:

- Explain why refactoring requires frequent verification throughout the change process.
- Define a meaningful group of changes based on behavior, invariants, side effects, or boundaries.
- Record a test baseline beforehand and distinguish pre-existing failures from new regressions.
- Select unit, component, contract, integration, end-to-end, and regression tests by risk scope.
- Write characterization tests when current behavior is under-specified.
- Organize a small refactor loop: change, verify, inspect results, and then proceed.
- Evaluate whether assertions test real behavior or lock onto implementation structure.
- Handle test failures, flaky tests, test timeouts, and environment differences methodically.
- Verify data, API, event, transaction, and concurrency boundaries when refactoring touches them.
- Use CI, coverage, mutation testing, and test duration as supporting evidence.
- Define stop, rollback, and completion conditions for a refactoring effort.
- Avoid running the full suite after every trivial edit or running only one unit test for system-wide changes.

## 2. Why Test After Each Group of Changes?

A refactoring effort can involve multiple operations: Extract Function, Move Method, Extract Class, renaming, replacing dependencies, adding adapters, updating module APIs, and migrating callers. Each operation can look reasonable on its own, yet their combination can alter behavior.

If you make 15 edits before running tests, a failure can stem from:

- An inverted condition when extracting a method.
- Changed side-effect ordering.
- A default value no longer applied.
- A consumer no longer receiving an expected field.
- A transaction split into two parts.
- An exception turned into a success result.
- A lost timezone or rounding rule.
- A test fixture not reflecting real data.

Running checks after each group narrows the search space for root causes. However, "after each group" does not mean running the entire test suite after every variable rename. Group edits into **verifiable behavioral or risk units**.

### 2.1. The basic loop

~~~mermaid
flowchart TD
    A[Understand current behavior and risks] --> B[Choose a meaningful group of changes]
    B --> C[Perform a small refactor slice]
    C --> D[Run appropriate checks]
    D --> E{Checks pass?}
    E -->|Yes| F[Inspect diff and record evidence]
    F --> B
    E -->|No| G[Classify and reproduce failure]
    G --> H[Fix cause or revert change slice]
    H --> D
    F --> I[Run integration / regression checks at right milestones]
~~~

This loop ensures every slice has a checkpoint. When something fails, stop expanding scope until the root cause is understood.

### 2.2. Practical benefits

- Errors are caught close to when they were introduced.
- Smaller diffs are easier to review and roll back.
- The author keeps a clear mental model of the change just made.
- Test failures have fewer competing causes.
- It is clear which tests guard which invariants or contracts.
- Less chance of two wrong edits masking each other so the suite passes by accident.
- Produces evidence for reviewers that behavior stayed intact.

## 3. What Makes a Meaningful Group of Changes?

A meaningful group of changes is a set of edits small enough to grasp, yet complete enough to verify a behavior or boundary. It typically maps to goals like:

- Extracting a pure calculation from a multi-purpose method.
- Moving a method to the class owning the data/invariants.
- Replacing a duplicate copy with a shared policy.
- Injecting a hidden dependency via a constructor or port.
- Migrating one caller from an internal API to a public contract.
- Preserving transaction order while extracting a repository.
- Migrating a consumer to a new DTO/event.
- Replacing conditionals with explicit state transitions.

### 3.1. Too-small groups

Changes like renaming local variables, sorting imports, or fixing typos usually do not need an immediate full-suite run. You can rely on formatters, linters, type checks, or focused tests at appropriate checkpoints.

### 3.2. Too-large groups

A commit changing a schema, changing an API, migrating 6 callers, altering transactions, and deleting an old adapter is hard to diagnose if the suite goes red. Split by boundary or consumer so each part is independently verifiable.

### 3.3. Criteria for defining group boundaries

Before starting, answer:

1. Which behaviors or invariants are being preserved?
2. Which files/modules are expected to change?
3. Which side effects might shift in order or content?
4. Which tests can catch errors in this group?
5. What criteria allow moving to the next group?
6. If it fails, can this group be rolled back on its own?

If you cannot answer the first question, you may not understand the refactoring scope well enough yet.

## 4. Record the Baseline Before Refactoring

A baseline is evidence of code and test status before editing. It enables comparison after each refactoring slice.

Record:

- Which relevant tests currently pass or fail.
- Which tests are skipped or flaky.
- Execution duration of key test groups.
- Current type check, lint, and build status.
- Pre-existing warnings.
- API, event, or file output behaviors to preserve.
- Known defects.
- Relevant metrics if refactoring targets a specific pain point.

### 4.1. Never assume the baseline is always green

A legacy codebase may already have failing tests before you begin. Without recording them, you might mistake old bugs for new regressions or overlook new failures thinking they were pre-existing.

Record:

| Check | Baseline | How to handle |
| --- | --- | --- |
| Unit test A | Pass | Must continue passing |
| Integration test B | Pre-existing fail | Log issue; do not attribute to refactor without evidence |
| Linter | 3 old warnings | Watch whether edits introduce new warnings |
| Type check | Pass | Must continue passing |
| Flaky test C | Unstable | Exclude from pass/fail conclusions until investigated |
| Build | Pass | Re-verify at integration milestones |

### 4.2. Preserve baseline traces

You can record commit SHA, commands run, timestamps, environment, test reports, and known bugs in the PR description or task notes. You do not need a lengthy document for every minor refactor—just enough for reviewers to know which outcomes are new.

## 5. Choose the Right Test Type for the Change

No single test command fits all changes. Pick tests by affected behavior and boundaries.

| Test type | What does it verify? | Example |
| --- | --- | --- |
| **Unit test** | Small rules, isolated functions/classes | Rounding, guard clauses, state transitions |
| **Component test** | A component with controlled dependencies | Application service with fake repository |
| **Contract test** | Both sides obey public contracts | API/event consumers and providers |
| **Integration test** | Real components collaborating properly | Repository with database, adapter with broker |
| **End-to-end test** | Critical end-to-end system workflows | Order creation through payment confirmation |
| **Regression test** | Fixed bugs do not reappear | Test for a specific incident |
| **Architecture test** | Dependency/ownership rules | No importing module internals |
| **Static checks** | Types, formatting, linting, structure | TypeScript compiler, linter |

### 5.1. Unit tests are insufficient when changing persistence

If refactoring only extracts a pure calculation, unit tests may suffice for that slice. If changing SQL, transactions, or mappings, unit tests with fakes do not prove the real database shares the same semantics. You need integration tests for the adapter.

### 5.2. End-to-end tests do not replace focused tests

E2E tests confirm main workflows, yet when they fail, causes can span multiple services, networks, data, or UI. Unit/contract/integration tests pinpoint defects faster.

### 5.3. Architecture tests play a distinct role

If a group of changes introduces new public APIs or moves modules, verify dependency rules, import boundaries, and cycles. Green unit tests do not prove consumers stopped importing internal types.

## 6. Map Changes to Verification Scope

Before each group, pair changes with corresponding tests:

| Group of changes | Minimum tests | Extended tests when needed |
| --- | --- | --- |
| Extract pure function | Function and caller unit tests | Type check, caller regression |
| Move Method | Before/after behavior unit tests | Consumer tests |
| Extract Class | Unit tests for new responsibilities | Component tests |
| Remove Duplicate Code | Shared policy tests | Regression for all consumers |
| Change public API | Provider unit/component tests | Contract and integration tests |
| Change SQL/repository | Use case unit tests with fakes | Database integration/transaction tests |
| Change event schema | Event mapping tests | Contract, replay/compatibility tests |
| Change dependency direction | Related unit tests | Architecture tests / build graph |
| Change side-effect ordering | Order/result/failure tests | Integration/outbox tests |
| Change concurrency handling | Conflict-result unit tests | Integration tests with real database |

This map is not a rigid checklist. A group may require more or fewer test types depending on impact. The aim is stating **why those tests can detect failures in this change**.

## 7. Characterization Tests Before Editing Legacy Code

When current behavior lacks documentation or reliable tests, record behavior with characterization tests. These tests describe what the system actually does for important inputs, even if that behavior looks quirky.

Example fee calculation function:

~~~typescript
function calculateFee(amount: number, customerType: string): number {
  if (customerType === "VIP") {
    return Math.round(amount * 0.015);
  }

  return Math.ceil(amount * 0.025);
}
~~~

Test recording behavior:

~~~typescript
describe("calculateFee legacy behavior", () => {
  it.each([
    [1000, "VIP", 15],
    [1001, "VIP", 15],
    [1000, "STANDARD", 25],
    [1001, "STANDARD", 26]
  ])("preserves the current fee result", (amount, type, expected) => {
    expect(calculateFee(amount, type)).toBe(expected);
  });
});
~~~

This example only illustrates recording outputs; real rounding rules must be confirmed with the business owner.

### 7.1. Characterization tests vs. new-requirement tests

Characterization tests describe current behavior. Requirement tests describe desired behavior. If current behavior contains a bug, do not alter expectations in the same step without marking it as a bug fix.

You can split it as:

1. Record current behavior.
2. Confirm incorrect behavior with evidence.
3. Write new tests for desired behavior.
4. Modify logic to satisfy new tests.
5. Keep characterization tests that remain valid.

### 7.2. Choose high-value inputs

Prioritize:

- Boundary values.
- Key conditional branches.
- Missing or null data.
- Rare yet valid states.
- Errors/exceptions.
- Side effects and ordering.
- Anonymized production data or verified fixtures.

You do not need to capture every conceivable input. Pick cases that clarify contracts and risks.

## 8. The Small Refactor Loop

A practical loop:

### Step 1 — Pick a verifiable goal

Example: extract discount calculation from `CheckoutService` while keeping outputs identical.

### Step 2 — Read callers and tests

Identify inputs, outputs, side effects, nullability, exceptions, and consumers.

### Step 3 — Write or confirm behavior-protecting tests

If existing tests suffice, do not rewrite them for quantity. If boundary cases are missing, add them before changing code.

### Step 4 — Execute a small group of changes

Extract Function, Move Method, or add an adapter. Avoid changing semantics during refactoring when the goal is preserving behavior.

### Step 5 — Run appropriate tests

Run directly related unit/component tests, plus type check or lint if types/style are affected. If boundaries change, add contract/architecture tests.

### Step 6 — Inspect results and diff

Verify tests actually ran against the right files/targets, were not skipped, and did not pass due to wrong filters. Read the diff to catch unintended edits.

### Step 7 — Record and continue

If passing, record which tests ran and proceed to the next group. If failing, stop and resolve before expanding scope.

### 8.1. No need to run all tests after every tiny edit

For example, renaming a local variable might only need type checks or targeted tests at commit time. However, after changing public method signatures, state transitions, or repository contracts, run all affected tests.

Test cadence should balance feedback speed against risk scope. Do not cut corners by skipping essential checks; nor make feedback so slow that developers put off running tests.

## 9. Running Example: Refactoring Discount Calculation

Initial `CheckoutService`:

~~~typescript
class CheckoutService {
  calculateDiscount(
    customer: Customer,
    cart: Cart
  ): number {
    if (customer.type === "VIP") {
      if (cart.total >= 2_000_000) {
        return Math.floor(cart.total * 0.10);
      }
      return Math.floor(cart.total * 0.05);
    }

    if (customer.type === "MEMBER" && cart.total >= 1_000_000) {
      return Math.floor(cart.total * 0.03);
    }

    return 0;
  }
}
~~~

The goal is extracting policy so `CheckoutService` orchestrates checkout while a discount policy owns discount rules.

### 9.1. Group 0 — Baseline

- Run existing unit tests.
- Record pre-existing failing tests.
- Confirm VIP, MEMBER, and regular customer cases.
- Record rounding and boundary values.
- Inspect callers to see whether discount applies before or after tax/shipping.

Do not refactor before understanding semantics of totals and rounding.

### 9.2. Group 1 — Characterization tests

Write tests for:

- VIP below threshold.
- VIP at threshold.
- VIP above threshold.
- MEMBER below threshold.
- MEMBER at threshold.
- Regular customer.
- Cart total of 0.
- Negative cart total if the domain can receive such data.

Run the tests and verify they pass against current code. If tests uncover surprising behavior, record it and ask owners before changing rules.

### 9.3. Group 2 — Extract Function for calculations

Extract each branch into pure functions while keeping identical formulas. Run unit tests for the new functions and characterization tests for `CheckoutService`.

If outputs differ, stop and find the cause; do not continue moving classes before calculations are verified.

### 9.4. Group 3 — Extract Class or Move Method

Create `DiscountPolicy` and move logic into it. Run:

- Unit tests for `DiscountPolicy`.
- Regression tests for `CheckoutService`.
- Type check.
- Tests for other callers if any.

Confirm constructor/wiring does not change behavior or lifecycles.

### 9.5. Group 4 — Migrate consumers

If invoicing or promotion previews also compute discounts, migrate each consumer to the policy. After each consumer, run its own tests and related regressions.

Do not delete old copies until you have verified every consumer uses the new policy and there are no intentional behavioral differences.

### 9.6. Group 5 — Delete old code and verify full scope

Once all consumers have switched:

- Delete duplicate implementations.
- Search for lingering imports/callers.
- Run all related unit/component tests.
- Run contract/integration tests if the policy is a shared API.
- Verify build, type check, lint, and CI.
- Review diff to ensure only intended changes exist.

This forms a complete refactoring cycle because each group has a clear goal and evidence.

## 10. Testing After Changing Side-Effect Ordering

A refactor may accidentally alter ordering:

Before:

1. Check preconditions.
2. Persist order state.
3. Commit transaction.
4. Emit event via outbox.

After refactor:

1. Send event directly.
2. Persist order state.
3. Commit transaction.

These two flows behave differently if the database fails after sending the event.

Tests must verify:

- Events are not published as finalized before the transaction commits.
- Outbox records are written in the same transaction if that is the contract.
- Retries do not emit duplicate events.
- Notifier errors do not wrongly roll back domain state.
- Consumers handle duplicate events safely under at-least-once delivery.

Do not just assert a method was called; verify meaningful state and side effects.

## 11. Testing After Changing Persistence or Queries

When migrating repositories, tests must verify semantics:

- Null/not found.
- Sorting and pagination.
- Filtering.
- Timezone/timestamp mapping.
- Decimal/rounding if storing money.
- Transaction boundaries.
- Unique constraints.
- Optimistic locking.
- Isolation/concurrency.
- Migration and rollback.

Unit tests with fakes verify how the use case reacts to repository results. Integration tests must verify the real SQL adapter satisfies the contract.

### 11.1. Fakes do not prove real databases

An in-memory fake might allow updating twice or return stable insertion order. A real database has unique constraints, isolation levels, and distinct ordering. Never conclude persistence refactoring is safe solely from fake tests.

### 11.2. Testing migrations

If changing schemas or mappings:

1. Run migration on a representative schema.
2. Check legacy data.
3. Verify default/null handling.
4. Check rollback or forward recovery.
5. Run repository integration tests.
6. Confirm older consumers remain supported during transition.

Data migrations may not be fully reversible. When so, prepare backups, dry runs, verification, and clear recovery plans.

## 12. Testing After Changing Public APIs or Module Boundaries

When changing public methods, DTOs, events, or module exports:

- Provider unit tests.
- Consumer tests.
- Contract tests.
- Architecture tests.
- Compatibility tests for older versions.
- Integration tests if serialization/network/database is affected.

Example changing a result from boolean to discriminated union:

~~~typescript
type CancelResult =
  | { ok: true; state: "CANCELLED" }
  | { ok: false; reason: "NOT_FOUND" | "NOT_CANCELLABLE" };
~~~

Consumers must update to handle every variant. Tests should verify mapping and behavior for each result, not just compilation.

### 12.1. Exhaustive checking

TypeScript can help the compiler catch unhandled variants:

~~~typescript
function assertNever(value: never): never {
  throw new Error("Unhandled result: " + String(value));
}

function messageFor(result: CancelResult): string {
  if (result.ok) return "Cancellation accepted";

  switch (result.reason) {
    case "NOT_FOUND":
      return "Order not found";
    case "NOT_CANCELLABLE":
      return "Order cannot be cancelled";
    default:
      return assertNever(result);
  }
}
~~~

Type checking is part of the evidence, yet does not replace contract/integration tests for serialization and consumer runtime behavior.

## 13. Layering Tests for Fast Feedback

A common setup runs fast checks frequently and broader checks at appropriate milestones:

| Moment | Suggested check | Goal |
| --- | --- | --- |
| After small logic edit | Relevant unit tests | Fast feedback on behavior |
| After component change group | Component tests + type check | Verify intra-module coordination |
| After public contract change | Contract tests + consumer tests | Protect compatibility |
| After persistence/integration change | Integration tests | Verify adapters/infrastructure |
| Before merge | Full relevant suite + lint/build | Catch broad regressions |
| Before release | E2E/critical paths + migration/ops checks | Verify workflows and deployment |
| After deploy | Smoke/health checks and telemetry | Catch issues in real environments |

This is not a strict hierarchy. A project may use a testing pyramid, testing trophy, or another structure. What matters is having tests fast enough for logic and realistic enough for boundaries.

### 13.1. Run along the dependency graph

If module A depends on B, changing B can affect A's consumers. Use the project's build/test graph to run the right dependent scope. Do not run tests solely in the edited folder if the public API has broader consumers.

### 13.2. Suites need reasonable feedback times

Unit tests should run quickly and deterministically. Integration/E2E tests can run slower, triggered at appropriate milestones. If all tests are slow, developers defer running them and the feedback loop breaks down.

## 14. Handling Test Failures

When a test turns red after a change group:

### Step 1 — Stop expanding the refactor

Do not start another change group before understanding the failure. This keeps blast radius small.

### Step 2 — Verify the test actually ran

Check test filters, skips, timeouts, environment, fixtures, and outputs. A command exiting 0 without executing target tests is not valid evidence.

### Step 3 — Reproduce

Run the failing test alone, then run its nearest test group. If failure occurs only in the full suite, investigate shared state, order dependencies, or concurrency.

### Step 4 — Classify the failure

| Failure type | Question |
| --- | --- |
| Behavior regression | Did output/state/side effect change unintentionally? |
| Contract break | Do consumer and provider disagree on input/result? |
| Outdated test expectation | Does the test lock implementation instead of behavior? |
| Baseline failure | Did the failure exist before refactoring? |
| Flaky/environment | Does it depend on time, network, timezone, or ordering? |
| Build/type failure | Were signatures, imports, or type contracts broken? |
| Infrastructure failure | Are databases, services, or runners unhealthy? |

### Step 5 — Fix the smallest cause

If the refactor unintentionally changed behavior, restore behavior first before continuing. If an old test is wrong because the contract intentionally changed, update the test only after evidence and requirement confirmation.

### Step 6 — Re-run related and broader tests

After fixing, re-run the failing test, related test group, and broader regression suite at appropriate checkpoints. Do not just re-run the single test once and ignore other consumers.

### 14.1. Never delete or skip tests just to turn CI green

When a test fails, understand why. Deleting tests or adding skips without a replacement plan removes behavioral protection. If a test is obsolete, replace it with a contract test and explain why in review.

### 14.2. Never mechanically update expected outputs to match new code

If outputs change, determine whether it is a bug or a requested behavior change. Behavior-preserving refactoring must never alter expected results just to make tests pass.

## 15. Flaky Tests and Unstable Suites

A flaky test can pass or fail without related code changes. Common causes:

- System clocks or timezones.
- Unseeded/uncontrolled randomness.
- Shared mutable state.
- Parallel tests contending for resources.
- Unstable networks/services.
- Eventual consistency.
- Sleeps based on wall-clock time.
- Incomplete cleanup.
- Test execution order dependencies.

### 15.1. Do not treat test retries as a fix for flakiness

Retrying until green only masks instability. Record flakiness, reproduce, and isolate dependencies. If temporarily quarantined, assign an owner and exit criteria.

### 15.2. Control time and randomness

Inject `Clock`/`RandomSource` or use explicit fake timers/seeds. Date/time tests need explicit timezones. Concurrency tests need proper synchronization rather than arbitrary sleeps.

### 15.3. Test real environments at the right layer

Do not mock networks everywhere when you need to verify TLS, serialization, timeouts, or provider mapping. Keep unit tests deterministic while having integration tests check adapters/infrastructure in controlled environments.

## 16. Assertions Should Verify Behavior, Not Merely Execution

Weak test:

~~~typescript
it("calls the policy", () => {
  const policy = { calculate: jest.fn().mockReturnValue(100) };
  const service = new CheckoutService(policy);

  service.checkout(orderFixture());

  expect(policy.calculate).toHaveBeenCalled();
});
~~~

This test proves the method was called, not that the amount, state, or side effects were right.

Stronger tests verify:

- Discount is calculated accurately for specified inputs.
- Total amount is persisted accurately.
- Order transitions to valid states.
- Payment provider is not invoked when validation fails.
- Events are persisted after commit.
- Appropriate errors/results occur when policies reject.

### 16.1. When interaction assertions are necessary

Some contracts *are* interactions: not calling the provider when denied, sending the right idempotency key, or sending notifications only after successful transitions. In those cases, mocks/spies are valuable. Assert what consumers care about, not call counts on non-contract internal helpers.

### 16.2. Tests should not mirror private structure

If Extract Function breaks tests because a helper name changed, the test may depend on implementation. Test public behavior or component contracts instead of private methods, unless a helper is a logic unit with its own contract.

## 17. Testing When Refactoring Common Smells

| Smell | Change group | Appropriate tests |
| --- | --- | --- |
| **Long Method** | Extract Function, Decompose Conditional | Unit tests for branches/boundaries and caller regression |
| **Large Class** | Extract Class, Move Method | Tests for old/new responsibilities and consumers |
| **Duplicate Code** | Create shared policy, switch consumers | Policy unit tests and regressions for all copies |
| **Feature Envy** | Move Method to proper owner | Behavior tests on owner/caller and invariants |
| **Shotgun Surgery** | Module API, contract, dependency changes | Contract, architecture, and integration tests |
| **Divergent Change** | Split responsibilities along axes of change | Unit tests per policy and regression |
| **Primitive Obsession** | Value objects, enums/unions | Parsers, validation, serialization, and compatibility |
| **Data Class** | Move behavior onto invariant owner | State transitions and invariant tests |
| **Repeated Conditionals** | Policy/state machine | Transition tables and branch tests |
| **Hidden Dependency** | Inject clock/repository/gateway | Unit tests with fakes and integration for adapters |

### 17.1. Long Method

After Extract Function, verify each new function and the caller. Ensure check order, exceptions, and side effects stay unchanged. If extracted methods branch heavily, test boundaries per branch.

### 17.2. Large Class

After Extract Class, test new responsibilities and integration through the public API. Ensure constructor wiring, transactions, and lifecycles did not change. Never test only the new class while neglecting old callers.

### 17.3. Duplicate Code

After unifying logic, run tests for every consumer that previously held a copy. Copies may have differed intentionally; verify semantics before consolidating into one shared policy.

### 17.4. Feature Envy

After Move Method, verify invariants of the data-owning object, permissions, and side effects. Do not move a method solely because it reads many fields; tests must confirm right behavior and ownership.

### 17.5. Shotgun Surgery

After establishing a new boundary, run contract/architecture tests and consumer tests. Verify internal changes no longer force unrelated consumers to edit.

## 18. Coverage, Mutation Testing, and Test Quality

Coverage shows which code executed, not whether assertions are strong enough.

A method with 100% line coverage can still fail to test:

- Output values.
- Wrong state transitions.
- Exception/error semantics.
- Erroneous side effects.
- Event/commit ordering.
- Concurrency conflicts.

### 18.1. Branch coverage

Useful when refactoring conditionals, yet hitting branch coverage does not guarantee every valid input combination is checked. Some combinations need domain tests or property-based tests.

### 18.2. Mutation testing

Mutation testing intentionally introduces small faults—such as flipping conditions or swapping operators—to see whether tests catch them. Surviving mutants suggest weak assertions or missing cases. Mutation scores are not a silver bullet either; check which mutants matter to behavior.

### 18.3. Property-based testing

When general invariants exist, you can generate many inputs and verify properties:

- Allocation sums are non-negative.
- Rejected state transitions do not mutate state.
- Idempotent commands produce no duplicate side effects.
- Encode/decode mappings preserve semantics.
- Sort/filter obey contract order and predicates.

Use property-based tests when they strengthen evidence; do not add frameworks merely to inflate test counts.

## 19. Test Data, Fixtures, and Database State

Refactoring can alter object construction, defaults, or mappings. Fixtures must represent the cases being verified.

- Construct fresh data per test when mutable state exists.
- Use factories/builders with valid defaults.
- Make key fields explicit inside each test case.
- Never use production data holding sensitive info.
- Use transactions/cleanup or isolated schemas for integration tests.
- Never assume query ordering unless the contract guarantees it.
- Check both old and new data if schemas/migrations change.

### 19.1. Test fixtures must not hide invariants

If a builder auto-populates `paymentId`, `paidAt`, and `completedAt` on every order, tests may accidentally build contradictory states. Factories should construct valid states or let tests specify exact state cleanly.

### 19.2. Data seeds must stay stable

Use deterministic IDs, timestamps, and inputs so results reproduce reliably. Randomized tests must log their seed on failure so runs can be replayed.

## 20. CI and Pre-Merge Checks

CI runs the same check suite in a repeatable environment. A pipeline might include:

1. Format/lint.
2. Type check/compile.
3. Unit/component tests.
4. Contract/architecture tests.
5. Integration tests.
6. Build/package.
7. E2E critical paths.
8. Migration/compatibility checks if schemas/APIs changed.
9. Security/static analysis per project policy.

Not every PR needs every step in identical fashion. You can use dependency graphs and risk-based triggers, yet essential checks for public contracts or persistence must never be skipped just because an edit looks small.

### 20.1. Green CI does not replace review

CI does not know the refactoring goal if tests miss behavioral assertions. Reviewers inspect diffs, test intent, side effects, API compatibility, and evidence that the right targets ran.

### 20.2. Skipped or undiscovered tests

A green pipeline that ran zero target tests is not a PASS. Check discovered test counts, filters, skip counts, exit codes, and report artifacts.

### 20.3. Parallel test execution

Parallelization cuts run time, yet can expose shared state or resource collisions. Tests need isolation, unique schemas/temp paths, and cleanup. If tests pass only sequentially, fix the root cause instead of lowering concurrency permanently.

## 21. Stop and Completion Conditions for a Refactor Group

A group of changes is complete when:

- Behavioral/invariant goals are defined.
- Relevant tests actually ran and passed.
- Failing tests are classified and addressed.
- Diff contains no out-of-scope edits.
- APIs/contracts and side effects remain intact.
- Relevant static checks/builds pass.
- Executed tests and remaining baseline failures are documented.
- Reviewers can understand the rationale and evidence.
- No legacy consumers remain coupled to the replaced implementation if removing coupling was the goal.

### 21.1. When should you roll back?

Roll back a change group when:

- Behavior cannot be restored within a small scope.
- A critical invariant breaks without a safe fix.
- Migration/API compatibility is not guaranteed.
- Tests show side effects or data could be written wrongly.
- Change scope grew beyond what can be reviewed/verified.

Rollback is a tool to keep changes small and safe, not a personal failure.

### 21.2. When can tests be updated?

Update expectations only when an intentional behavior change is requested or an old test is proven wrong. Document why and add tests for the new contract. Never change expected values solely because the new implementation returned something else.

## 22. Example Risk-Based Testing Strategies

Extracting a pure calculation into a private helper may require type checks and focused tests at commit milestones. Extracting a shared tax policy requires unit tests, regressions across all consumers, and contract tests if exposed. Changing repository transactions requires database integration tests. Changing event schemas requires compatibility/replay tests. Changing payment handling requires failure, idempotency, concurrency, and critical E2E tests.

Distinguish **diff size** from **blast radius**. A 3-line diff changing an authorization check carries higher risk than a 100-line diff renaming and extracting pure helpers.

## 23. Common Mistakes

### Mistake 1 — Running tests only at the very end

Accumulated changes make regressions hard to localize. Run tests after each meaningful group.

### Mistake 2 — Running the full suite after every trivial edit

Slow feedback causes developers to delay testing. Run focused tests first, expanding by scope and integration milestones.

### Mistake 3 — Running only unit tests when changing the database

Fakes do not verify SQL, transactions, or isolation. Add integration tests.

### Mistake 4 — Running only E2E

E2E is slow and hard to debug. Keep unit/component/contract tests for fast feedback near logic.

### Mistake 5 — Not recording a baseline

Old failing tests get mistaken for new regressions, or new errors get ignored. Record initial status.

### Mistake 6 — Mixing refactoring and bug fixes without distinguishing them

It becomes unclear which behaviors are preserved and which intentionally changed. Separate goals or document new tests clearly.

### Mistake 7 — Changing expected outputs just to turn tests green

Can accidentally legitimize bugs. Verify requirements and semantics before updating expectations.

### Mistake 8 — Mocking everything

Tests verify only calls rather than behavior. Use fakes or state/output assertions when appropriate.

### Mistake 9 — Testing private methods

Implementation refactoring breaks tests even though behavior stayed intact. Prefer public behaviors/contracts.

### Mistake 10 — Retrying flaky tests until they pass

Ignores root causes. Reproduce, isolate dependencies, and assign owners.

### Mistake 11 — Ignoring skipped tests

Pipelines can show green without running critical tests. Check test discovery and reports.

### Mistake 12 — Skipping side-effect ordering checks

Publishing events before commits or sending notifications for failed transitions causes bugs. Test state and interactions per contract.

### Mistake 13 — Looking only at coverage

High coverage does not guarantee strong assertions. Use boundary tests, mutation evidence, and review.

### Mistake 14 — Treating fake databases like real databases

Fakes do not fully simulate isolation, constraints, or query ordering. Add integration tests.

### Mistake 15 — Not testing consumers after API changes

Provider stays green while consumers break at runtime. Run contract/consumer tests and compatibility checks.

### Mistake 16 — Grouping changes by file count

A 1-file group can alter a public contract; a 5-file group might just be a rename. Group by behavior and risk.

### Mistake 17 — Not stopping on red tests

Continuing to refactor enlarges the blast radius. Stop, reproduce, classify, and resolve first.

## 24. Practice Exercises

### Exercise A — Extract Function

You extract a discount calculation into a pure function, touching only one file.

**Hint:** Run unit tests for the function and caller regression tests, focusing on boundaries/rounding. No E2E needed if no boundaries changed.

### Exercise B — Extract Class

You extract `InvoiceRenderer` from `OrderService`, changing constructor wiring.

**Hint:** Run tests for the renderer, `OrderService`, and invoice-generating consumers; run type check/build. If formatting/output is a contract, compare snapshots/golden files.

### Exercise C — Replacing Duplicate Code

Three modules adopt a new shared tax policy.

**Hint:** Test the policy and regressions for all three consumers; verify none of the consumers have intentionally different semantics.

### Exercise D — Changing repositories

You migrate from an ORM repository to a raw SQL adapter.

**Hint:** Use case unit tests with fakes are insufficient. Run contract suites and database integration tests for filtering, transactions, nulls, ordering, and concurrency.

### Exercise E — Changing event schemas

Event `OrderCancelled` renames field `status` to `orderState`.

**Hint:** Test serializer/deserializer, consumer contracts, event versions, and historical data replay. Do not run only producer unit tests.

### Exercise F — Red test after refactoring

A refund test fails after Move Method.

**Hint:** Run the test alone, compare with baseline, inspect callers and side effects. Determine whether it is a logic bug or an implementation-coupled test before editing code.

### Exercise G — Flaky test

A timeout test fails only during the full suite.

**Hint:** Check fake timers/global clocks, shared DB rows, cleanup, and parallel resource contention. Do not rely on retries as a final solution.

### Exercise H — Three-line authorization edit

A tenant condition is moved into a helper.

**Hint:** Small diff yet high impact. Test allowed/denied tenants, resource-not-found, and integration security boundaries.

### Exercise I — Deleting a private helper

A private helper is inlined into its caller.

**Hint:** Test public behavior and relevant type/lint checks. No separate test is needed for the deleted helper.

### Exercise J — Transaction refactor

You split a method saving orders and publishing events into two adapters.

**Hint:** Test transactions, outbox, mid-step failures, retries, and duplicate delivery. Fake unit tests do not prove atomicity.

### Exercise K — Schema migration

You change a decimal column and mapper.

**Hint:** Test legacy data, precision/rounding, forward/rollback migration or recovery, repository integration, and consumer compatibility.

### Exercise L — Baseline test fails

An integration test was already failing before you started.

**Hint:** Record the baseline and reproduce. Do not blame the refactor without evidence; nor ignore new regressions inside that same test.

### Exercise M — Tests pass without discovering cases

A CI command passes, yet the report shows 0 tests executed due to a bad filter.

**Hint:** Invalid PASS. Check test discovery, filters, exit codes, and reports, then re-run with the right target.

### Exercise N — Too-large change group

A PR changes module APIs, schemas, 5 consumers, and transactions all at once.

**Hint:** Split by boundary/consumer so each slice has its own contract/integration tests and independent rollback. Do not slice merely by file count.

## 25. Checklist for Testing After Each Change Group

- [ ] Have I defined the behaviors/invariants to preserve or change?
- [ ] Did I inspect callers and existing tests before editing?
- [ ] Are baseline test/build/lint statuses and known failures recorded?
- [ ] Is the change group small enough to understand and roll back?
- [ ] Does each group have tests matching affected behaviors and boundaries?
- [ ] Do unit tests verify pure logic and boundary cases?
- [ ] Do component/consumer tests verify coordination inside the module?
- [ ] Do contract/architecture tests run when public APIs or dependency boundaries change?
- [ ] Do integration tests run when persistence, transactions, networks, or broker semantics change?
- [ ] Do regression tests guard known bugs?
- [ ] Are tests discovered and actually executed (not skipped or filtered out)?
- [ ] Do assertions check meaningful outputs, states, and side effects?
- [ ] Are test failures reproduced and classified before proceeding?
- [ ] Do flaky tests have investigation/owners rather than just retrying until green?
- [ ] Are test fixtures deterministic without leaking mutable state or implicit timezone dependencies?
- [ ] Is the diff inspected after tests pass to catch unintended edits?
- [ ] Do the full relevant suite, build, and static checks pass at integration milestones?
- [ ] Is API/schema/event compatibility verified when changes occur?
- [ ] Is there a rollback/migration plan proportional to risk?
- [ ] Are executed test commands and results recorded for reviewer verification?

## 26. Conclusion

**Running appropriate tests after each meaningful group of changes keeps refactoring behavior-preserving and catches regressions while root causes remain easy to locate.** Define invariants, record a baseline, pick tests by blast radius, and execute slices small enough to verify independently. Unit tests for logic, contract tests for APIs, integration tests for persistence/adapters, and E2E tests for critical workflows provide evidence at distinct layers.

When tests turn red, stop expanding edits, reproduce, separate baseline errors from regressions, and fix root causes before continuing. When tests turn green, still read the diff and confirm tests genuinely executed. Success is not about running the most tests, but about **appropriate evidence per change, fast enough feedback, and protected behavior at every refactoring step**.
