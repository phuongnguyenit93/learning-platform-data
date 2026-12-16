# Establishing Tests and a Baseline Before Editing

## Lesson Objectives

Refactoring changes internal structure to make code easier to understand, test, and change, while **behavior committed to callers remains unchanged**. If you start editing without knowing how the system currently behaves, the team can accidentally alter business rules, drop an error branch, or break an integration that existing tests do not cover.

The lesson **"Establishing Tests and a Baseline Before Editing"** shows how to create a verifiable reference point before modifying code. This reference point includes behavioral contracts, existing tests, characterization tests for unprotected flows, reproducible test data, and relevant technical metrics to track. After refactoring, the team runs the same checks again and compares against the initial baseline to see what stayed the same, what improved, and what differences need explanation.

This content belongs to the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module helps identify Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to uncover risks in responsibilities and maintainability. Once a code region shows signs of needing refactoring, establishing a baseline helps verify through context, tests, and metrics before choosing the change technique.

After this lesson, you can:

- Define refactoring scope, callers, boundaries, and behavior to preserve.
- Distinguish behavior-preserving refactoring from bug fixes or business requirement changes.
- Read current test status and record pre-existing failures before making edits.
- Write characterization tests from observed behavior when documentation or tests are lacking.
- Choose unit, integration, contract, end-to-end, and smoke tests based on the risk of the code area.
- Prepare representative fixtures, boundary data, and reproducible execution conditions.
- Record a baseline for test results, coverage, complexity, coupling, churn, or performance when appropriate.
- Recognize flaky tests, environment-dependent tests, and the limitations of coverage.
- Compare before and after using the same commands, data, and conditions.
- Decide to stop, narrow scope, or continue refactoring based on evidence.

## 1. Why Do We Need a Baseline Before Editing?

A structural change can affect multiple layers:

- Business results returned to callers.
- Dependency call order and side effects.
- Data persisted or emitted.
- Error handling, timeouts, retries, and cancellation.
- API or message contracts.
- Performance, resources, and response times.
- Buildability, initialization, and testability.

Without a pre-edit baseline, a failing test after refactoring could be caused by an old bug, environment issues, unstable data, or the change just made. Likewise, passing tests do not prove behavior was preserved if tests do not cover critical paths.

A **baseline** is a body of evidence recorded before making changes, sufficient for meaningful comparison afterward. It does not have to be a single number or a massive report. For a small refactor, a baseline may simply consist of:

- Reference commit or working tree state.
- Test commands executed and their results.
- Pre-existing failing tests.
- A few characterization tests protecting key behaviors.
- Representative input fixtures/data.
- A structural metric to improve, such as branch count or class dependencies.

For high-risk refactors, the baseline can also include contract tests, integration tests, output snapshots, traces, performance, and error statistics.

### Not every refactor requires the same level of verification

| Scope of change | Minimum evidence typically useful |
| --- | --- |
| Rename method or internal Extract Method | Related tests, compile/type check, input/output behavior |
| Split a class with multiple responsibilities | Unit tests per responsibility, caller tests, dependency/build check |
| Move logic across modules | Contract/integration tests, architecture rules, consumer tests |
| Change database or cache access | Integration tests, fixtures, transaction/error behavior |
| Change async or event flows | Contract tests, retry/idempotency, integration, and observability |
| Refactor performance-sensitive area | Functional tests, representative workload, latency/resource baseline |

This table is a guide for choosing protection levels, not a mandatory checklist for every project. Base your choice on blast radius and the consequences if behavior changes.

## 2. Identify Whether This Is Refactoring or Behavior Change

Before writing tests, clearly state the objective:

- **Refactoring:** changing structure while keeping published behavior intact.
- **Bug fix:** fixing behavior that violates requirements.
- **Feature/change request:** intentionally adding or altering behavior.
- **Migration:** transitioning data, APIs, or operational structures under a transition contract.

Different work types can appear in the same pull request, but they must be distinguished. If you both refactor and fix a bug, tests must make clear which behaviors are preserved and which new behaviors are expected.

Example: a fee calculation method currently applies the wrong rounding rule. If the goal is refactoring, baseline tests must record the currently accepted contract behavior. If the goal is also to fix the rounding bug, specify the inputs whose output will change and why that change is intentional.

### Pre-edit contract table

| Question | Details to record |
| --- | --- |
| Who calls this code region? | Controllers, jobs, services, event handlers, public APIs |
| What are valid inputs? | Types, bounds, states, and permissions |
| What outputs are committed? | Values, schemas, ordering, status |
| What side effects occur? | DB writes, event publishing, sending emails, gateway calls |
| How are errors represented? | Exceptions, error codes, Result objects, HTTP statuses |
| What consistency is required? | Atomic, eventual consistency, retries |
| What must stay unchanged? | Invariants and observable behavior |
| What is allowed to change? | Internal structure, names, module ownership |

A refactor is only considered behavior-preserving when critical external observations still satisfy the agreed contract. You do not need to preserve private helper call orders or internal object layouts if callers do not depend on them.

## 3. Select Scope and Map Callers

Do not start from a single file if the method is used across multiple boundaries. Before editing, identify:

1. Entry points of the behavior: APIs, commands, UI actions, jobs, events, or CLIs.
2. Direct and indirect callers.
3. Dependencies called by the target code.
4. Data crossing boundaries.
5. Side effects and where state is stored.
6. Existing tests for each caller.
7. External consumers outside the repository if APIs/packages are published.

For example, `EnrollmentManager.confirm()` may be invoked from:

```text
HTTP Controller ─────┐
Admin Job ───────────┼──► EnrollmentManager.confirm()
Payment Event ───────┘
                         │
                         ├──► EnrollmentRepository
                         ├──► PaymentGateway
                         └──► EventPublisher
```

If you only test the HTTP path, jobs and event handlers may be missed. If refactoring moves the method into a new application service, verify that all three callers invoke the right use case and handle results as before.

### Right-sized scope

A scope that is too broad makes it hard to know which test protects which change. A scope that is too narrow can miss callers or external side effects. Choose a behavior that can be described in one sentence, and expand scope only when the dependency graph or callers show it is necessary.

## 4. Check Repository State Before Running Tests

Record the working state before starting:

- Current branch and commit.
- Whether the working tree has uncommitted changes.
- Whether relevant files already have prior modifications.
- What standard test/build commands the project uses.
- Whether tests require specific services or environment variables.

If there are uncommitted changes, do not delete or reset them to create a baseline. Clearly separate pre-existing changes from the refactoring changes you are making.

Examples of common Git commands:

```bash
git status --short
git branch --show-current
git rev-parse HEAD
git diff -- path/to/target
```

These commands are illustrative; use syntax and tooling appropriate to the repository. Record the commit SHA or snapshot as a reference point so others can reproduce the comparison.

### Do not modify production code before knowing initial test status

If you edit code and run tests for the first time together, it is very hard to tell pre-existing failures from failures caused by the refactor. Run relevant checks on the initial state first, save the results, and only then start making changes.

If the test suite is very large, start with related test groups and essential build/type/lint checks. State clearly what was not run; never call a limited baseline "all tests are green."

## 5. Inventory Existing Tests

Classify tests by the type of behavior they protect:

| Test type | Scope | When useful |
| --- | --- | --- |
| Unit test | Isolated function/class or policy | Calculation rules, validation, state transitions |
| Integration test | Multiple components working together | Repositories, transactions, adapters, queues |
| Contract test | Agreement between consumer and provider | APIs, events, plugins, service boundaries |
| End-to-end test | Product flow across layers | Critical use cases from entry point to outcome |
| Smoke test | Ability to start up and perform minimal ops | Build/deploy, config, runtime dependencies |
| Architecture test | Dependency rules and boundaries | Module direction, layers, package cycles |

Not every test type needs to be run for every refactor. Select tests based on risk and the mapped callers.

### Build a behavior protection matrix

| Behavior | Unit | Integration | Contract/E2E | Gaps |
| --- | --- | --- | --- | --- |
| Confirm valid enrollment | Yes | Yes | Yes | None |
| Reject when prerequisite missing | Yes | Not yet | Not yet | Consumer mapping |
| Gateway timeout | Not yet | Yes | Not yet | Retry behavior |
| Duplicate event delivery | Not yet | Yes | Not yet | Idempotency |
| Admin job caller | Not yet | Not yet | Yes | Permissions and audit |

This matrix is not a line-coverage report. It describes the behaviors the team needs to protect and which layer currently tests them.

## 6. Run Pre-Edit Tests and Record Results

Run in an order suited to the project, usually from fast checks to broader checks:

1. Type check or compile.
2. Relevant unit tests.
3. Relevant integration tests.
4. Contract/architecture tests.
5. End-to-end or smoke tests if needed by the scope.
6. Full suite when feasible.

Record:

- Exact command.
- Runtime/tool versions if relevant.
- Exit code.
- Pass/fail/skip counts.
- Execution duration.
- Which tests failed and the main messages.
- Required services, containers, or environment variables.
- Whether tests were retried.

Example baseline table:

| Check | Command | Pre-edit result | Notes |
| --- | --- | --- | --- |
| Type check | `npm run typecheck` | PASS | No errors |
| Unit test | `npm test -- enrollment` | 42 pass, 1 fail | Pre-existing fail: timezone fixture |
| Integration | `npm run test:integration -- enrollment` | PASS | Uses test database |
| Architecture | `npm run test:architecture` | PASS | Current boundaries valid |
| E2E | `npm run test:e2e -- enrollment` | Not run | Missing staging environment |

These numbers are examples. Never invent numbers in a real report; record exact observed results.

### If the baseline already has failing tests

Do not automatically assume every red test after refactoring is a new bug. First:

- Re-run failing tests to see if they are consistent.
- Check history or related issues within allowed scope.
- Determine if failure is caused by behavior, fixture, environment, or flaky timing.
- Record the pre-edit failure.
- If the failure is directly in the refactored region, consider isolating the cause before continuing.
- If it cannot be fixed right away, create enough evidence to distinguish old failures from new ones.

If an old test is failing on the exact behavior the refactor may touch, do not assume it does not matter. Narrow the change or add a reliable check before proceeding.

## 7. Characterization Tests: Recording Existing Behavior

When a code region lacks documentation or tests, **characterization tests** capture observable behavior before changing structure. They are especially useful in legacy code where contracts cannot easily be inferred from method names.

Process:

1. Choose a realistic caller or entry point.
2. Provide representative inputs.
3. Record observed outputs and side effects.
4. Determine which parts are required behavior and which may be bugs.
5. Write tests describing the verified behavior.
6. Run the tests against current code to confirm they reflect the baseline.
7. After refactoring, re-run the tests to check the contract.

Example pricing function:

```ts
type PriceInput = {
  baseAmount: number;
  discountPercent: number;
};

function calculateTotal(input: PriceInput): number {
  const discount =
    input.baseAmount * input.discountPercent / 100;

  return Math.round(input.baseAmount - discount);
}
```

Characterization tests can record outputs for representative cases:

```ts
describe("calculateTotal baseline", () => {
  test("applies a percentage discount", () => {
    expect(
      calculateTotal({
        baseAmount: 100_000,
        discountPercent: 10
      })
    ).toBe(90_000);
  });

  test("rounds a fractional result using the current rule", () => {
    expect(
      calculateTotal({
        baseAmount: 101,
        discountPercent: 10
      })
    ).toBe(91);
  });
});
```

This example uses simple integers for illustration. In real monetary systems, you must define currency units, rounding rules, decimal places, overflow, and decimal types. Do not take this example as a default pricing policy.

### Recording behavior does not mean freezing every bug

If characterization tests uncover behavior confirmed to be a bug, do not turn that bug into a permanent contract. Record:

- Current behavior.
- Desired behavior.
- Requirement evidence or owner decision.
- Which tests will change due to the intentional bug fix.

If refactoring and bug fixing happen together, split the changes or at least separate tests/logic commits so reviewers clearly see what is preserved and what changes behavior.

## 8. Choose Tests by Risk and Boundary

A useful test checks what callers observe, without locking down implementation details.

### Unit tests

Use for small rules and domain state:

- Boundary values.
- Invariants.
- State transitions.
- Validation.
- Policy selection rules.

Unit tests should run fast, have clear data, and have minimal reliance on time or network.

### Integration tests

Use when behavior depends on real interactions:

- Repository queries and persistence.
- Transactions/rollbacks.
- ORM mapping.
- Serialization.
- Adapters calling services or queues.
- Retries and idempotency.

If refactoring moves a method to a new module while using the same repository, integration tests confirm wiring and persistence did not change.

### Contract tests

Use to verify that provider and consumer agree on:

- Request/response schemas.
- Error codes and statuses.
- Event names, versions, and payloads.
- Nullability and optional fields.
- Idempotency, ordering, or retry contracts if applicable.

Contract tests are especially critical when refactoring changes interfaces or moves logic across ports/adapters.

### End-to-end tests

Select a few critical flows to verify from entry point to observable outcome. E2E tests are typically slow and environment-sensitive; do not use them to replace unit/integration tests.

### Architecture tests

Use to protect structural rules:

- Domain does not depend on infrastructure.
- Modules do not import implementations of other modules.
- No prohibited dependency cycles appear.
- Adapters depend only on permitted contracts.
- The composition root assembles implementations.

Architecture tests do not prove business logic is right, but they protect the boundaries the refactor aims to improve.

## 9. Prepare Representative Test Data and Fixtures

A trustworthy baseline needs reproducible data. Choose fixtures covering key branches, not just a single happy path.

Example with enrollment:

| Data group | Cases |
| --- | --- |
| Success | Eligible student, course has capacity |
| Boundary | Course just at capacity limit |
| State | Pending, confirmed, cancelled |
| Permissions | Owner, admin, another tenant |
| Missing data | Missing prerequisite or payment reference |
| Edge data | Amount of 0, maximum quantity |
| Dependency failure | Repository timeout, gateway unavailable |
| Retry | Request re-sent with same idempotency key |
| Concurrency | Two requests updating the same enrollment |

Not all cases belong in one unit test. Split them by boundary and test type.

### Fixtures must be clear and independent

- Use factories/builders to construct valid data.
- Name fixtures after their state and purpose.
- Each test prepares the data it needs.
- Do not depend on test execution order.
- Clean up data after tests if using a database.
- Avoid random IDs or timestamps without a fixed seed.
- Do not share mutable fixtures across parallel tests.

If tests share a dataset, ensure tests do not mutate it in ways that make other tests order-dependent.

## 10. Control Time, Randomness, and Environment

Some tests can produce different results across runs due to:

- `Date.now()` or timezones.
- Random IDs/UUIDs.
- Unstable element ordering.
- Locale and number formatting.
- Environment variables.
- Network latency.
- Changing external data.
- Clock skew between services.
- Concurrency and scheduling.

Before recording a baseline, identify which factors affect results.

### Inject a clock instead of reading time directly

```ts
interface Clock {
  now(): Date;
}

class SystemClock implements Clock {
  now(): Date {
    return new Date();
  }
}

class EnrollmentExpiryPolicy {
  constructor(private readonly clock: Clock) {}

  isExpired(expiresAt: Date): boolean {
    return this.clock.now().getTime() >= expiresAt.getTime();
  }
}
```

Tests can use a fixed clock:

```ts
const fixedClock: Clock = {
  now: () => new Date("2026-01-15T00:00:00.000Z")
};
```

This makes baselines reproducible and allows refactoring to alter structure without shifting observation time.

### Fix randomness where appropriate

If logic needs randomness, inject a random source or seed in tests. Do not weaken production randomness just to make testing easier. Only fix the random source at the test boundary.

### Record required environment details

- Runtime and compiler versions.
- Timezone/locale.
- Database engine/schema version.
- Feature flags.
- Required environment variables (do not record secrets).
- Dependent services and mock/container versions.
- Concurrency/worker configuration.
- Data seeds.

Never store secrets or sensitive personal data in baseline artifacts.

## 11. Test External Dependencies and Side Effects

A refactor may keep outputs identical while changing side effects. Examples:

- Emails sent twice.
- Events published before transaction commit.
- Gateways called again on retry.
- Missing audit logs.
- Cache invalidation no longer occurring.
- Database update ordering changed.

List side effects and define how to verify them.

| Side effect | Test evidence |
| --- | --- |
| Database write | Integration test checking final state and transaction |
| Event publish | Contract test checking schema; integration test checking timing/duplication |
| Email send | Fake adapter checking call count and payload; contract test with provider |
| Payment gateway call | Fake/contract checking amount, currency, idempotency key |
| Audit log write | Test checking required event/audit record |
| Cache invalidation | Test checking key or read result after mutation |

Do not assert implementation details like "private method X was called exactly three times" if that is not a contract. Check observable side effects and required operational guarantees.

### External services need the right level of test double

- **Stub:** returns fixed results to test caller logic.
- **Fake:** simple implementation with realistic behavior.
- **Mock/spy:** verifies calls when count or order is part of the contract.
- **Contract test:** verifies both sides actually agree on schema/protocol.
- **Sandbox/integration:** tests the adapter against a real service in a controlled environment.

Do not mock everything to the point where tests only assert that code calls mocks without verifying meaningful behavior.

## 12. Record Structural and Quality Baselines

Beyond tests, you can record metrics to compare after refactoring:

| Metric | Baseline to record | Notes |
| --- | --- | --- |
| Cyclomatic complexity | Complexity of target method/class | Same tool and config |
| Method length | Lines or statements | Not a standalone quality measure |
| Class size | LOC, method/field counts | Must consider cohesion |
| Dependency count | Direct collaborators/imports | Distinguish type vs. runtime |
| Fan-in/fan-out | Caller and dependency counts | Graph scope must match |
| Duplication | Duplicate block count per tool | Verify semantics before removing |
| Test coverage | Line/branch coverage of target area | Coverage does not prove good assertions |
| Build/test duration | Time in a fixed environment | Record machine/CI variance |
| Latency/resource | p50/p95, memory, CPU if relevant | Use equivalent workload and environment |
| Defect/rework | Related bugs or follow-up fixes | Needs clear window and classification |

Do not collect every metric. Pick metrics tied to the reason for refactoring. If the goal is reducing Shotgun Surgery, line count is not the primary evidence; track the number of files/packages touched for a similar change.

### Choose metrics by smell

| Code smell | Potentially useful pre-edit evidence |
| --- | --- |
| Long Method | Complexity, branch count, tests per outcome, reasons to change |
| Large Class | Number of responsibilities/capabilities, cohesion, collaborators, method groups |
| Duplicate Code | Duplicate block locations, semantics, shared tests, parallel bug-fix history |
| Feature Envy | Accessed fields/methods of other objects, call graph, co-change |
| Shotgun Surgery | Files/packages modified together for one change type, co-change history |

Metrics should support diagnostic questions. Do not pick a metric merely because a tool outputs it.

## 13. Coverage Does Not Equal Behavior Protection

Line coverage shows which lines executed. Branch coverage shows which branches were traversed as measured by the tool. Neither guarantees that tests verified the right outcome.

Example:

```ts
test("calls the method", () => {
  calculateDiscount(100, 10);
});
```

A test can raise line coverage without asserting the result. If a refactor changes output from 90 to 95, the test still passes.

A more valuable test:

```ts
test("applies ten percent discount", () => {
  expect(calculateDiscount(100, 10)).toBe(90);
});
```

When establishing a baseline:

- Record coverage by type (line, branch, function) if used.
- Inspect assertions and test data.
- Identify important uncovered branches.
- Do not chase percentage targets with meaningless tests.
- Check whether tests fail when behavior is mutated incorrectly.

Mutation testing can be used in high-risk areas to see if tests catch small logic changes. It is a supplementary tool, not a requirement for every refactor.

## 14. Snapshots and Golden Masters

Snapshots or golden masters are useful when output is complex and hard to assert manually:

- Large JSON responses.
- Email/PDF contents.
- Serialization.
- Reports.
- Multi-field calculation outputs.

The baseline should store the reference output and the conditions used to generate it. However, snapshots can hide bugs if updated automatically without reviewing diffs.

Before accepting a snapshot:

1. Confirm input data is representative.
2. Strip unstable timestamps/IDs if not part of the contract.
3. Verify output does not contain secrets or sensitive data.
4. Review snapshots like a contract change.
5. Only update snapshots when differences are intentional and explained.

Do not snapshot an entire internal object if callers only observe a subset. That locks down implementation details and makes refactoring harder.

## 15. Performance Baselines When Performance Is a Risk

Not every refactor needs a benchmark. However, if you change:

- Query structure or database call count.
- Search/sorting algorithms.
- Caching or batching.
- Serialization/large object allocations.
- Concurrency, queues, or event processing.
- Hot paths with explicit latency requirements.

then a performance baseline is warranted.

### Choose meaningful measurements

- p50 and p95 latency rather than a single run.
- Throughput under representative load.
- CPU/memory under steady workload.
- Number of queries or round-trips.
- Queue lag or batch processing time.
- Error/timeout rate.

### Keep comparison conditions equivalent

- Same dataset or data with equivalent distribution.
- Same hardware/container limits.
- Same runtime version and configuration.
- Same warm-up.
- Enough runs to understand variance.
- Separate startup time from processing time when appropriate.
- Do not compare a local laptop to a CI runner as if they were the same environment.

One quick benchmark run is not enough to conclude performance improved or degraded. Record methodology and variance, not just the best number.

## 16. Distinguishing Test Failures, Flaky Tests, and Environment Failures

### Consistent test failure

With the same input and environment, the test consistently produces the same failure. This may be a regression or a pre-existing bug.

### Flaky test

A test passes sometimes and fails other times without corresponding code changes. Common causes:

- Race conditions.
- Too-short timeouts.
- Shared state.
- Order dependencies.
- Uncontrolled clock/randomness.
- Unstable network/services.

### Environment failure

The test cannot actually run because a database, credential, service, port, or config is missing. This is not a test assertion failure.

Record these three categories separately in the baseline. If a test is flaky, run controlled repetitions to estimate stability and locate the cause. Do not delete tests or blindly increase timeouts just to make CI green.

## 17. Saving the Baseline for Reproducibility

A useful baseline needs enough information for someone else to re-run it:

```text
Baseline ID:
  [...]

Commit / branch:
  [...]

Refactor scope:
  [...]

Runtime / toolchain:
  [...]

Test commands:
  [...]

Results:
  Unit:
  Integration:
  Contract:
  E2E:
  Architecture:

Known failures:
  [...]

Fixture / seed:
  [...]

Environment:
  [do not include secrets]

Metrics:
  Complexity:
  Coverage:
  Dependency count:
  Performance (if needed):

Behavior contracts:
  [...]

Artifacts:
  [CI run, snapshot, benchmark report]

Limitations:
  [...]
```

Store the baseline where the team can access and review it, such as CI artifacts, pull request descriptions, or task technical docs. If creating a new file in the repository, follow project conventions and approved change scope; this lesson does not require adding a dedicated baseline file type for every task.

## 18. Comparing After Refactoring Using the Same Method

After refactoring:

1. Run the same test commands.
2. Use the same fixtures and seeds.
3. Use the same tools/configs for static metrics.
4. Use the same workload and environment for benchmarks.
5. Compare results against the baseline.
6. Classify every difference.
7. Investigate newly failing tests or newly appearing behaviors.
8. Record improved metrics and any metrics that got worse.
9. Run additional tests for new boundaries.
10. Ensure no critical branches were missed.

Comparison table:

| Check | Before edit | After edit | Conclusion |
| --- | --- | --- | --- |
| Unit test | 42 pass, 1 known fail | 43 pass, 1 known fail | No new regressions |
| Integration | 12 pass | 12 pass | Integration behavior preserved |
| Branch coverage | 71% | 78% | Increased; review assertions |
| Target method complexity | 18 | 7 | Reduced under same tool |
| Dependency count | 8 | 4 | Fewer direct collaborators |
| p95 latency | 120 ms | 123 ms | Minor difference; check variance |

These numbers are illustrative examples. In real reports, record executed results and comparison limitations. Never claim "no regressions" if important tests were not run.

## 19. Practical Example: Refactoring a Long Method

Suppose `calculateInvoice()` validates input, calculates discount, calculates tax, formats the description, and saves the invoice. The goal is to separate responsibilities while preserving the same outputs and side effects.

### Before editing

```ts
type InvoiceInput = {
  subtotal: number;
  discountPercent: number;
  taxPercent: number;
};

type Invoice = {
  subtotal: number;
  discount: number;
  tax: number;
  total: number;
  description: string;
};

async function calculateInvoice(
  input: InvoiceInput,
  repository: InvoiceRepository
): Promise<Invoice> {
  if (input.subtotal < 0) {
    throw new Error("INVALID_SUBTOTAL");
  }

  if (input.discountPercent < 0 || input.discountPercent > 100) {
    throw new Error("INVALID_DISCOUNT");
  }

  if (input.taxPercent < 0 || input.taxPercent > 100) {
    throw new Error("INVALID_TAX");
  }

  const discount =
    Math.round(input.subtotal * input.discountPercent) / 100;

  const taxable = input.subtotal - discount;
  const tax = Math.round(taxable * input.taxPercent) / 100;
  const total = taxable + tax;

  const invoice: Invoice = {
    subtotal: input.subtotal,
    discount,
    tax,
    total,
    description: "Invoice total: " + total
  };

  await repository.save(invoice);
  return invoice;
}
```

The method mixes several responsibility groups. Before extracting, record the baseline:

- Valid and invalid inputs.
- Current rounding rules.
- Output fields and description.
- Number of times `repository.save` is called.
- Validation errors and error precedence order.
- Existing tests and gaps.
- Method complexity/LOC if that is a target metric to reduce.

### Characterization test before refactoring

```ts
test("calculates and persists an invoice using the current rules", async () => {
  const saved: Invoice[] = [];
  const repository: InvoiceRepository = {
    save: async invoice => {
      saved.push(invoice);
    }
  };

  const result = await calculateInvoice(
    {
      subtotal: 1_000,
      discountPercent: 10,
      taxPercent: 10
    },
    repository
  );

  expect(result).toEqual({
    subtotal: 1_000,
    discount: 100,
    tax: 90,
    total: 990,
    description: "Invoice total: 990"
  });

  expect(saved).toEqual([result]);
});
```

This test checks both the output and the persistence side effect. Add tests for validation, edge values, and rounding before extracting if those behaviors are in scope.

### After refactoring

```ts
function validateInvoiceInput(input: InvoiceInput): void {
  if (input.subtotal < 0) {
    throw new Error("INVALID_SUBTOTAL");
  }

  if (input.discountPercent < 0 || input.discountPercent > 100) {
    throw new Error("INVALID_DISCOUNT");
  }

  if (input.taxPercent < 0 || input.taxPercent > 100) {
    throw new Error("INVALID_TAX");
  }
}

function calculateAmounts(input: InvoiceInput) {
  const discount =
    Math.round(input.subtotal * input.discountPercent) / 100;

  const taxable = input.subtotal - discount;
  const tax = Math.round(taxable * input.taxPercent) / 100;

  return {
    discount,
    tax,
    total: taxable + tax
  };
}

function buildInvoice(
  input: InvoiceInput,
  amounts: ReturnType<typeof calculateAmounts>
): Invoice {
  return {
    subtotal: input.subtotal,
    ...amounts,
    description: "Invoice total: " + amounts.total
  };
}

async function calculateInvoice(
  input: InvoiceInput,
  repository: InvoiceRepository
): Promise<Invoice> {
  validateInvoiceInput(input);
  const amounts = calculateAmounts(input);
  const invoice = buildInvoice(input, amounts);
  await repository.save(invoice);
  return invoice;
}
```

The old characterization tests must continue to pass. Separate tests for validation and calculation can be added to protect each responsibility. Splitting methods does not automatically prove a better design; check whether the new functions have clear cohesion and avoid unnecessary abstractions or dependencies.

### A note of caution about error order

If an input has both a negative subtotal and an out-of-range discount, the prior implementation throws `INVALID_SUBTOTAL` because it checks subtotal first. A refactor that changes validation order can alter the observable error code. If callers depend on this order, it is behavior to preserve or must be changed intentionally and documented.

## 20. Checking Commonly Overlooked Behaviors

Before refactoring, specifically inspect the following cases if relevant:

- Null/undefined/empty inputs.
- Boundary values and overflow.
- Invalid domain states.
- Access permissions and tenant boundaries.
- Validation order and error codes.
- Retries, idempotency, and duplicate requests.
- Transaction rollbacks and partial failures.
- Concurrency/race conditions.
- Timezone, locale, rounding, and clock handling.
- Event ordering and duplicate delivery.
- Cache invalidation.
- Logging/auditing/metrics.
- Cancellation and timeouts.
- Serialization/schema compatibility.

You do not need to add tests for every case in every method. Select the cases tied to the contract or refactoring risk.

## 21. When Do You Need to Add Tests Before Refactoring?

Add tests beforehand if:

- There are no tests for the primary behavior.
- Multiple callers use the same method in different ways.
- The code has hard-to-observe side effects.
- Refactoring changes boundaries or ownership.
- Repeated bugs occur in the code region.
- Certain branches only happen on boundary data.
- The team disagrees on current behavior.
- Existing tests only verify implementation details.
- A small change could affect persisted data or public APIs.

Do not write tests just to hit a coverage percentage. Write tests to lock down important behaviors and catch plausible wrong changes.

### Are existing tests sufficient?

Try asking:

- If an output value changes incorrectly, will tests fail?
- If a side effect is dropped, will tests fail?
- If two meaningful steps are swapped, will tests fail?
- If a technical error turns into "not found," will tests fail?
- If an event is sent twice, will tests catch it?
- If a new caller ignores an outcome, will the compiler or tests catch it?

If the answer to these is no, the baseline does not protect enough critical behavior.

## 22. When a Baseline Cannot Be Complete

Some legacy systems lack tests, lack historical data, or depend on services that cannot be spun up locally. In such cases, do not pretend to have a complete baseline.

Proceed in layers:

1. Clearly record which tests were run and which were not.
2. Add characterization tests for reproducible critical flows.
3. Use contract tests or sandboxes for external dependencies if available.
4. Collect permitted logs/traces to understand behavior.
5. Choose a smaller refactoring scope.
6. Create rollback points or small commits to isolate regressions easily.
7. Monitor rollout if changes are deployed in stages.
8. Explicitly document unverified risks.

If critical behavior has no test protection and no alternative way to observe it, consider stopping or narrowing the refactor. Do not rely on "reading the code and thinking it looks equivalent" to claim safety.

## 23. Pre-Edit Checklist

```text
[ ] Refactoring goal and behavior to preserve are described.
[ ] Class/module scope and callers are identified.
[ ] Initial branch, commit, and working tree state are recorded.
[ ] Related tests are listed.
[ ] Baseline tests have been run; pass/fail/skip recorded accurately.
[ ] Pre-existing failures and flaky tests are classified.
[ ] Critical test gaps are identified.
[ ] Characterization tests protect untested behavior.
[ ] Fixtures and boundary data are reproducible.
[ ] Side effects and external contracts are listed.
[ ] Pre-edit metrics are selected aligned with the goal.
[ ] Environment and execution commands are recorded.
[ ] Unverifiable risks are explicitly documented.
```

Not every item applies everywhere. If a relevant item is skipped, record the reason and risk.

## 24. Post-Edit Checklist and Decision Criteria

After refactoring, verify:

```text
[ ] Same test commands were re-run.
[ ] Characterization tests still pass.
[ ] Relevant unit/integration/contract tests pass.
[ ] Known failures remain separated from new regressions.
[ ] Side effects, error mapping, and transactions are preserved.
[ ] Callers and consumers still use the right contract.
[ ] Architecture rules are re-checked.
[ ] Metrics are measured with the same tools/configs.
[ ] Performance is compared under the same workload if relevant.
[ ] Diff contains no out-of-scope changes.
[ ] Intentional differences are explained and tested.
[ ] New tests do not unnecessarily lock down implementation details.
```

### Decision based on results

| Outcome | Action |
| --- | --- |
| Related tests green, behavior preserved, structure improved | Proceed to refactor review |
| New regression found | Stop expanding; identify root cause and fix |
| Only environment tests fail | Restore conditions or document limitation; do not mislabel as regression |
| Flaky tests cause unstable results | Investigate stability before concluding |
| Baseline already failed in target area | Isolate pre-existing failure and add evidence |
| Metrics did not improve or abstractions bloated | Revisit hypothesis and technique choice |
| Behavior needs to change per new requirement | Clearly separate behavior change and new tests |

## 25. Baseline Report Template for Pull Requests

```text
Goal:
  [...]

Scope:
  [module, class, method, callers]

Behavior to preserve:
  [...]

Baseline commit/branch:
  [...]

Environment:
  [runtime, toolchain, config without secrets]

Test commands:
  [...]

Pre-edit results:
  Unit:
  Integration:
  Contract:
  E2E:
  Architecture:

Known failures / flaky:
  [...]

Characterization tests:
  [...]

Fixtures / test data:
  [...]

Side effects and contracts:
  [...]

Pre-edit metrics:
  [...]

Unverified areas:
  [...]

Post-refactor results:
  [...]

Intentional differences:
  [...]

Conclusion:
  [keep / continue / narrow / stop]
```

This template helps reviewers see how the baseline was established and the limits of the conclusion. Never put secrets, tokens, personal data, or sensitive outputs in a pull request.

## 26. Practice Exercise: Extracting Enrollment Confirmation Logic

A legacy service currently checks conditions, charges fees, updates state, and emits an event:

```ts
async function confirmEnrollment(
  enrollmentId: string
): Promise<void> {
  const enrollment = await repository.findById(enrollmentId);

  if (!enrollment) {
    throw new Error("ENROLLMENT_NOT_FOUND");
  }

  if (enrollment.status !== "PENDING") {
    throw new Error("INVALID_ENROLLMENT_STATE");
  }

  if (!enrollment.prerequisitesCompleted) {
    throw new Error("PREREQUISITE_MISSING");
  }

  await paymentGateway.capture({
    enrollmentId,
    amount: enrollment.amount
  });

  enrollment.status = "CONFIRMED";
  await repository.save(enrollment);

  await eventPublisher.publish({
    type: "EnrollmentConfirmed",
    enrollmentId
  });
}
```

Suppose the team wants to split policy validation, payment orchestration, state transition, and event publishing into separate components. Before editing, establish a baseline.

### Questions

1. Identify possible callers and how to find them.
2. List observable behaviors to preserve: outcomes, error codes, side-effect order, and events.
3. Which tests should run first: unit, integration, contract, or E2E? Explain the scope.
4. Write characterization tests for not found, invalid state, and missing prerequisites.
5. How do you verify payment capture is only called when validation passes?
6. How do you confirm the event is published only after state is persisted successfully?
7. If payment succeeds but repository save fails, what baseline or contract decision must be recorded?
8. What should tests do regarding retries to avoid double capture?
9. Which metrics are useful if the goal is reducing service responsibilities and collaborator count?
10. If baseline integration tests fail because the database container did not start, how do you record it?
11. After refactoring, which tests need to be re-run, and what architecture tests might be useful?
12. Name a behavior that should not be frozen if it is confirmed to be a bug requiring a separate fix.

### Reference answers

- Callers could be controllers, admin jobs, event handlers, or commands; search call sites and public APIs.
- Contracts include not found, invalid state, missing prerequisite, payment request, state update, and event payload/order.
- Unit tests guard policies and state transitions; integration tests guard repository/payment adapter/event wiring; contract tests guard gateway/event schemas; E2E checks a critical product flow.
- A fake gateway can record capture count and commands; a fake publisher can record events.
- The event must not be emitted if save fails, if that is the agreed contract.
- Payment succeeding while save fails is a partial failure; check idempotency, retries, outbox/saga, or reconciliation. Do not assume payment rolls back automatically.
- Baseline should record environment failures separately rather than calling them assertion failures.
- Useful metrics include complexity, direct collaborator count, cohesion/responsibility groups, behavior test coverage, and files modified for a similar change.
- If a confirmed bug exists, document the new expected behavior and separate that test/commit from the behavior-preserving refactor.

## 27. Key Takeaways

**Establishing tests and a baseline before editing shows what the system currently does, what must be preserved, and how to spot regressions after refactoring.** A good baseline is not tons of metrics; it is a set of evidence matched to the risk of the change.

Before starting, ask:

1. **Which behaviors are contracts to preserve, and which are bugs or intentional changes?**
2. **Who calls this code area and which side effects must be protected?**
3. **Which outcomes do current tests already cover, and where are the gaps?**
4. **Is the test baseline stable and reproducible?**
5. **Which metrics tie directly to the refactoring goal?**
6. **After editing, how will we re-run the same method to compare?**

Start from behavior and boundaries, build tests protecting what matters, record initial results and their limitations, and only then change structure step by step. **Reliable refactoring is refactoring that can be explained with evidence that behavior is preserved and structure actually improved.**
