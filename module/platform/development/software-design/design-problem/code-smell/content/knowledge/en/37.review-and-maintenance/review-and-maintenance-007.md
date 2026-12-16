# Integrating Appropriate Testing and Automated Checks into the Development Workflow

A team is addressing code smells in the ordering module. Previously, discount calculation logic lived inside a long method, the free shipping rule was duplicated across three callers, and the controller checked order state directly. The team refactored by separating `DiscountPolicy`, `ShippingPolicy`, and domain behavior. Unit tests for the new functions all passed, yet an old checkout flow still used the old shipping rule, and another migration caused integration tests to fail after merge. The refactor looked right at the class level, yet was not protected across the full live flow.

This is why testing and automated checks must be placed properly in the development workflow. **No single test type or single quality gate protects every risk.** Unit tests can verify policies, contract tests can protect how callers consume policies, integration tests check repositories/adapters, and static analysis plus type checking catch structural errors before running the app. CI combines these checks to deliver repeatable, trustworthy feedback.

The lesson **"Integrating Appropriate Testing and Automated Checks into the Development Workflow"** belongs to the **Review and Maintenance** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module teaches how to identify *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy*, and *Shotgun Surgery* to detect responsibility and maintainability risks, then verify with context, tests, and metrics before choosing appropriate refactoring techniques.

**After this lesson**, learners can select test types by risk and boundary; put fast checks into the local feedback loop; design layered CI feedback; use characterization, unit, integration, contract, and end-to-end tests to protect refactorings; select appropriate static analysis, type checking, security, and dependency checks; and maintain quality gates with clear, stable, and owned outcomes.

## 1. Purpose of Automated Testing in the Development Workflow

Automated testing is not just for hitting a coverage number. It helps the team answer these questions:

- Does the change preserve behaviors currently in use?
- Is the new rule applied consistently across all callers?
- Are invariants still protected when state changes?
- Does the adapter fulfill its contract with external systems?
- Does a change in this module break another workflow?
- Does the code violate project conventions, type contracts, or dependency policies?
- Do new dependencies bring vulnerabilities or incompatible licenses?
- Is the tested build artifact the exact one being deployed?

A good workflow provides feedback **early enough to fix cheaply**, yet **deep enough to verify cross-boundary risks**. Not every check needs to run on every file save; nor should an important contract wait until production to be verified.

### Distinguishing Check Types

| Type | Goal | Examples |
| --- | --- | --- |
| Test | Verify observable behavior. | Discount cap, order state transitions. |
| Static analysis | Detect issues by analyzing source without running the program. | Complexity, unused code, unsafe patterns. |
| Formatting/lint | Enforce conventions and catch common mistakes. | Formatting, import order, suspicious expressions. |
| Type checking | Verify consistency of data types and APIs. | Result unions, nullability, interface contracts. |
| Build check | Confirm the app/package compiles or bundles cleanly. | Compile, bundle, generated clients. |
| Security/dependency check | Find vulnerabilities or risky dependencies. | Vulnerability scan, secret scan, license policy. |
| Runtime/observability check | Monitor behavior at runtime. | Error rate, latency, health checks. |

These checks complement one another. Passing lint does not prove behavior is right; passing unit tests does not prove a migration is safe; a green build does not prove a deployment can roll back.

## 2. Selecting Tests by Risk and Boundary

Start from the question: **what could break if this change is wrong?** Then place tests at the closest boundary capable of proving it.

| Risk | Appropriate Check |
| --- | --- |
| Wrong discount or shipping fee formula | Unit tests for policies, boundary values, and rounding. |
| Caller bypasses new policy | Contract/integration tests for key consumers. |
| Invalid state transition | Domain tests and invariant tests. |
| Repository writes wrong data or migration breaks compatibility | Database integration tests and migration tests. |
| Payment/email SDK changes contract | Adapter contract tests or sandbox integration tests. |
| Multiple services coordinate out of order | Application/use-case tests and targeted end-to-end tests. |
| New dependency has known vulnerabilities | Dependency scanning and policy gates. |
| API changed incompatibly | API/schema compatibility checks. |
| Complex method has untested branches | Branch-focused unit tests, property tests if invariants exist. |

Do not pick tests out of habit such as "every change must add an E2E test." The more layers a test crosses, the more valuable it is for certain risks, yet it is also slower and harder to diagnose. Place tests at the boundary suited to what needs protection.

## 3. A Layered Feedback Model

A practical workflow typically has these layers:

1. **While writing code:** formatter, fast lint, per-package type check, relevant unit tests.
2. **Before committing:** small, deterministic, fast pre-commit checks.
3. **When opening a pull request:** build, unit tests, static analysis, coverage diff, or policy checks.
4. **Before merge:** integration/contract tests, migration checks, and risk-based security checks.
5. **Before or after deploy:** smoke tests, health checks, canary/monitoring, and rollback signals.

### Overview Diagram

~~~mermaid
flowchart TD
    A["Write code"] --> B["Local feedback: format, lint, type, unit"]
    B --> C{"Local checks pass?"}
    C -- "No" --> A
    C -- "Yes" --> D["Commit / Pull request"]
    D --> E["CI: build, unit, static analysis"]
    E --> F{"Fast CI passes?"}
    F -- "No" --> A
    F -- "Yes" --> G["Integration, contract, migration checks"]
    G --> H{"Quality gates pass?"}
    H -- "No" --> A
    H -- "Yes" --> I["Review and merge"]
    I --> J["Deploy / smoke / canary"]
    J --> K["Monitor errors and behavior"]
    K --> L{"Regression?"}
    L -- "Yes" --> M["Rollback or forward-fix"]
    L -- "No" --> N["Monitor and maintain"]
~~~

This diagram is a reference model. Small projects can combine stages; multi-service or sensitive-data systems may require additional contract, migration, security, and release gates.

## 4. Characterization Tests: Protecting Behavior Before Refactoring

When legacy code is complex or poorly documented, the team may not fully know current behavior. Before restructuring, write **characterization tests** to record existing behavior on key cases.

For example, a pricing function with multiple branches:

~~~ts
type CustomerTier = "standard" | "gold";
type DeliveryZone = "city" | "remote";

type OrderInput = Readonly<{
  tier: CustomerTier;
  zone: DeliveryZone;
  subtotalVnd: number;
}>;

type ShippingInput = Readonly<{
  zone: DeliveryZone;
  subtotalVnd: number;
}>;

function legacyShippingFee(input: OrderInput): number {
  if (input.subtotalVnd >= 600_000) return 0;
  return input.zone === "city" ? 25_000 : 45_000;
}
~~~

Tests recording current outcomes:

~~~ts
import { expect, it } from "vitest";

it("records current shipping behavior at and below threshold", () => {
  expect(legacyShippingFee({
    tier: "standard",
    zone: "city",
    subtotalVnd: 600_000,
  })).toBe(0);

  expect(legacyShippingFee({
    tier: "gold",
    zone: "remote",
    subtotalVnd: 599_999,
  })).toBe(45_000);
});
~~~

Characterization tests do not assert that old behavior is right. If wrong behavior is uncovered, confirm acceptance criteria with the owner and write tests for intended behavior. Never accidentally turn a bug into a permanent contract just because old tests pass.

## 5. Unit Tests: Checking Policies and Small Invariants

Unit tests fit functions/classes with isolatable input-output behavior or state transitions.

Example discount policy:

~~~ts
type DiscountInput = Readonly<{
  tier: CustomerTier;
  subtotalVnd: number;
}>;

type DiscountPolicy = Readonly<{
  minimumSubtotalVnd: number;
  goldRate: number;
  maximumDiscountVnd: number;
}>;

function calculateDiscount(
  input: DiscountInput,
  policy: DiscountPolicy
): number {
  if (input.subtotalVnd < policy.minimumSubtotalVnd) return 0;

  const rate = input.tier === "gold" ? policy.goldRate : 0;
  return Math.min(
    Math.floor(input.subtotalVnd * rate),
    policy.maximumDiscountVnd
  );
}
~~~

~~~ts
it("does not apply discount below minimum", () => {
  expect(calculateDiscount(
    { tier: "gold", subtotalVnd: 99_999 },
    {
      minimumSubtotalVnd: 100_000,
      goldRate: 0.05,
      maximumDiscountVnd: 50_000,
    }
  )).toBe(0);
});

it("caps discount at maximum", () => {
  expect(calculateDiscount(
    { tier: "gold", subtotalVnd: 2_000_000 },
    {
      minimumSubtotalVnd: 100_000,
      goldRate: 0.05,
      maximumDiscountVnd: 50_000,
    }
  )).toBe(50_000);
});
~~~

Unit tests should verify:
- Boundary values just below, equal to, and just above thresholds.
- Empty, null, or invalid inputs if the contract allows them into the function.
- Rounding, overflow, and units of measurement.
- State transition invariants.
- Typed business outcomes.

Do not mock internal pure helpers just to test line by line. Test the policy contract at a meaningful level.

## 6. Property-Based Tests: Checking Invariants Across Diverse Data

When a general invariant holds, property-based testing can generate varied inputs to uncover edge cases manual examples miss.

Example invariant: discount is non-negative, never exceeds the cap, and never exceeds the subtotal.

~~~ts
import fc from "fast-check";
import { expect, it } from "vitest";

it("discount always stays within valid bounds", () => {
  fc.assert(
    fc.property(
      fc.integer({ min: 0, max: 10_000_000 }),
      fc.constantFrom<CustomerTier>("standard", "gold"),
      (subtotalVnd, tier) => {
        const discount = calculateDiscount(
          { tier, subtotalVnd },
          {
            minimumSubtotalVnd: 100_000,
            goldRate: 0.05,
            maximumDiscountVnd: 50_000,
          }
        );

        expect(discount).toBeGreaterThanOrEqual(0);
        expect(discount).toBeLessThanOrEqual(50_000);
        expect(discount).toBeLessThanOrEqual(subtotalVnd);
      }
    )
  );
});
~~~

Property tests do not replace example tests. They need:
- Domain-appropriate generators.
- Clearly written invariants.
- Seeds/reproduction data when tests fail.
- Reasonable time and case budgets for CI.
- Avoiding weak properties that always pass without catching bugs.

Use property tests when general rules govern ranges, ordering, idempotency, round-trips, or state machines. Do not add a new library merely to test a simple calculation with a handful of boundaries.

## 7. Integration Tests: Verifying How Components Collaborate

A unit test can confirm `ShippingPolicy` returns the right fee, yet cannot prove the checkout service uses that policy. Integration tests verify multiple components working together across real boundaries.

Examples:
- Use case reads an order from a test repository database.
- Application calls discount/shipping policies.
- Repository writes the breakdown.
- Transaction rolls back if a persistence step fails.
- Adapter maps database errors into the proper error contract.

### Test Databases

Use a database engine compatible with production when behavior depends on SQL dialects, isolation, constraints, or migrations. In-memory substitutes may fail to accurately simulate:
- Unique constraints.
- Transaction isolation.
- Locking/concurrency.
- JSON/date/numeric semantics.
- Migration behavior.

When using containerized databases in CI, manage startup, health checks, seed data, and cleanup reliably.

### Do Not Turn Every Unit Test into an Integration Test

If testing a discount function requires booting a DB, queue, and payment sandbox, the test scope is too wide. Separate policy unit tests from repository/use-case integration tests.

## 8. Contract Tests: Protecting How Consumers Use APIs

When multiple modules invoke a shared policy or service, contract tests verify that callers and providers agree on the same contract.

Example shipping quote contract:

~~~ts
type ShippingQuote = Readonly<{
  feeVnd: number;
  tariffVersion: string;
}>;

interface ShippingPolicyPort {
  quote(input: ShippingInput): ShippingQuote;
}
~~~

The contract must clarify:
- Currency unit is VND.
- Whether threshold is computed on pre-discount or post-discount subtotal.
- How unsupported zones are handled.
- How tariff version is returned for auditing.
- Under which cases fee can equal 0.

A contract test can run against the real implementation and adapters/façades that must honor the contract. When using consumer-driven contracts across independent services, store contracts and verify providers whenever APIs/schemas change.

Do not write contract tests for every private helper. Focus on boundaries shared by multiple consumers or carrying compatibility risk.

## 9. End-to-End Tests: Few but Targeted

End-to-end tests verify an entire flow from start to finish across multiple components. They are useful for critical journeys:
- Checkout creating an order and payment attempt.
- Cancelling a paid order through the workflow.
- Publishing events and updating projections.
- Actor authorization at API boundaries.

E2E tests typically:
- Run slower.
- Depend on environment and data.
- Are harder to diagnose than unit tests.
- Flake easily if reliant on timing or external services.

Therefore, select a small set matching business-critical flows. Never substitute E2E tests for unit/contract tests of policies; when E2E fails, the team must tell which layer broke.

### Choosing Scope

| Question | If Yes |
| --- | --- |
| Is this a critical user journey? | Consider E2E. |
| Does risk sit at the contract between two modules? | Integration/contract test usually fits better. |
| Is this a pure formula with boundary values? | Unit/property test. |
| Is this migration or persistence behavior? | Database integration/migration test. |
| Is this API/event compatibility across services? | Contract/schema compatibility test. |

## 10. Static Analysis, Lint, and Type Checking

Source checks can catch issues before tests even run.

### Formatting

Keep formatting consistent so reviewers focus on behavior and structure. Formatters should run automatically locally or in CI; avoid manual reviews over whitespace.

### Lint

Linters can catch:
- Unused variables/imports.
- Suspicious equality or conditions.
- Unawaited promises under certain rules.
- Complexity exceeding configured thresholds.
- Unreachable code paths or risky patterns.
- Unsafe API usages.

Lint rules need owners and rationales. Enabling too many noisy or false-positive rules makes developers ignore warnings.

### Type Checking

Type systems help detect:
- Unhandled nullable values.
- Missing API result branches.
- Mismatched input/output types.
- Incompatible contracts after refactoring.
- Invalid states made too easy to represent.

Discriminated unions let the compiler enforce exhaustive outcome handling by callers:

~~~ts
type OrderStatus = "pending" | "confirmed" | "cancelled" | "shipped";

type CancelResult =
  | { kind: "cancelled"; orderId: string }
  | { kind: "not_found" }
  | { kind: "not_allowed" }
  | { kind: "invalid_state"; currentStatus: OrderStatus };

function describeCancellation(result: CancelResult): string {
  switch (result.kind) {
    case "cancelled":
      return "Order " + result.orderId + " cancelled";
    case "not_found":
      return "Order not found";
    case "not_allowed":
      return "Not allowed";
    case "invalid_state":
      return "Cannot cancel from " + result.currentStatus;
  }
}
~~~

When adding a result variant causes the compiler to flag an incomplete switch, that is useful feedback. However, type checking does not prove business rules are right; it only checks consistency against the modeled types.

## 11. Security and Dependency Checks in the Pipeline

Code smells do not merely hurt maintainability; new abstractions or dependencies can also introduce security risks.

Depending on the system, consider:
- Secret scanning to catch accidentally committed tokens/keys.
- Dependency vulnerability scanning.
- License policy checks for new packages.
- Static application security testing (SAST).
- Container/image scanning.
- Infrastructure-as-code scanning.
- Dynamic security testing in appropriate environments.

### Setting Gates by Risk Level

Not every alert should block merge. A policy needs:
- Clear severity levels.
- Applicability scope.
- An exception approval process.
- Deadlines for temporarily accepted findings.
- Mechanisms to prevent recurring non-actionable alerts.

For instance, a confirmed real secret typically requires immediate action; a dependency advisory unaffected by the version/path in use may need triage before blocking. Never ignore alerts simply because the pipeline produces false positives; tune rules and triage.

## 12. Coverage: Find Blind Spots, Not a Sole Target

Coverage shows which code executed during tests, not whether assertions are meaningful.

Common metrics:
- **Line coverage:** which lines executed.
- **Branch coverage:** which conditional branches were traversed.
- **Function coverage:** which functions were called.
- **Condition coverage:** whether sub-expressions were evaluated across different values, depending on tooling.

A test can invoke a function without checking outputs; coverage rises while regressions still slip through.

### Using Coverage Responsibly

- Inspect coverage diffs for new or modified code.
- Locate untested risky branches.
- Set thresholds suited to the codebase without incentivizing weak assertions.
- Avoid demanding 100% coverage for every module if cost is disproportionate.
- Prioritize money logic, access control, state transitions, and side effects.
- Read tests to verify they fail when behavior breaks.

### Mutation Testing

Mutation testing makes small changes to the implementation (such as inverting conditions or swapping operators) to see if tests catch them. Surviving mutants suggest weak assertions or unverified critical branches.

Mutation testing is time-consuming and may require tuning; use it on high-risk modules or to audit test quality rather than running across the whole repository on every commit.

## 13. Placing Checks at Local, Pre-Commit, and CI Stages

An effective workflow gives feedback close to where mistakes occur.

| Stage | Suggested Checks | Goal |
| --- | --- | --- |
| Editor/on-save | Format, syntax, lightweight lint | Catch errors immediately. |
| Local before commit | Type check, relevant unit tests | Avoid pushing basic errors to PRs. |
| Pre-commit | Format/lint on staged files, light secret scan | Keep commits clean and fast. |
| Pull request | Full build, unit tests, static analysis, coverage diff | Protect changes and reviewers. |
| Required CI before merge | Integration/contract, migration, risk-based security policy | Protect boundaries and compatibility. |
| Post-deploy | Smoke, health, canary, error/latency monitoring | Confirm live running build. |

Pre-commit hooks can be bypassed or differ across machines. CI remains the authoritative merge gate. Never rely solely on local machines.

### Ordering Principles

Order checks so that:
1. Fast and deterministic checks run first.
2. Checks catching common failures run next.
3. Slower checks requiring services/databases or heavy resources run later.
4. E2E and dynamic security run at appropriate stages.

If unit tests take 30 seconds while integration tests take 12 minutes, run unit tests early so developers get quick feedback. Independent jobs can run in parallel once dependencies are ready.

## 14. Multi-Stage CI Pipeline Example

The YAML below is illustrative pseudoconfiguration independent of any specific CI vendor:

~~~yaml
stages:
  - validate
  - unit
  - integration
  - security
  - release

validate:
  checks:
    - format_check
    - lint
    - typecheck
    - compile

unit:
  needs: [validate]
  checks:
    - unit_tests
    - changed_code_coverage

integration:
  needs: [unit]
  checks:
    - repository_integration_tests
    - adapter_contract_tests
    - migration_tests

security:
  needs: [validate]
  checks:
    - secret_scan
    - dependency_scan
    - sast

release:
  needs: [unit, integration, security]
  checks:
    - package_artifact
    - smoke_test
    - deployment_health
~~~

Adapt the pipeline to stack and risk:
- If unit and security scans are independent, run them in parallel.
- If integration needs a database container, spin up an isolated service and clean up.
- Artifacts built once should be reused for deployment to avoid testing one binary and shipping another.
- The release stage may require manual approval depending on the system.
- Do not inject production secrets into test jobs unless tests genuinely require them.

## 15. Quality Gates: What Blocks and Who Owns It?

A quality gate is a condition required before advancing stages. Good gates have:
- Clear name and purpose.
- Explainable pass/fail outcomes.
- An accountable owner when failing.
- Remediation instructions.
- Reasonable execution time.
- Transparent exception handling if needed.

Example gates:

| Gate | Condition | Typical Appropriate Owner |
| --- | --- | --- |
| Format/lint | Zero violations of mandatory rules. | Developer/maintainer |
| Typecheck/build | Packages compile successfully. | Code-owning team |
| Unit tests | Behavior contracts pass. | Author and module owner |
| Integration/contract | Key boundaries stay compatible. | Provider/consumer owners |
| Migration | Migration runs and rollback/forward plan reviewed. | Data/platform owner |
| Security | No findings exceeding severity policy. | Security owner with team |
| Release smoke | Health and critical flows pass. | Release/on-call owner |

Never create a gate without someone responsible for resolving it. A red pipeline lacking a clear owner slows the team and encourages bypassing.

## 16. Flaky Tests and Pipeline Trust

A flaky test that passes and fails unpredictably without code changes erodes trust in CI. Seeing repeated false alarms, developers tend to rerun until green or ignore warnings.

### Common Causes

- Tests depending on wall-clock time or timezones.
- Shared mutable state across tests.
- Test execution order affecting outcomes.
- Fixed sleeps instead of waiting for conditions.
- Unstable external networks/services.
- Shared test data or resources.
- Concurrency and race conditions.
- Incomplete cleanup.

### How to Handle

1. Assign the flaky test an owner and issue.
2. Capture logs, seeds, and environment details to reproduce.
3. Remove time dependencies via clock injection/fake timers where appropriate.
4. Use isolated test data and cleanup.
5. Wait on conditions with timeouts rather than arbitrary sleeps.
6. Isolate tests needing external services into appropriate stages.
7. Never turn CI retries into a permanent solution.

If an important test is currently flaky, quarantine it transparently under policy, keep tracking it, and set a fix deadline. Never silently delete or ignore it.

## 17. Testing Refactorings: Protecting Behavior and Verifying New Structure

When refactoring code smells, tests should cover two layers of goals:

- **Behavioral safety:** outputs, side effects, errors, and contracts stay right.
- **Structural intent:** callers actually use the new policy; duplication is gone from execution paths; dependency direction is right.

Structural intent should not be tested via tests tightly coupled to class names or private methods. Instead use:
- Architecture tests for key dependency rules.
- Contract tests for consumers.
- Static checks forbidding imports from disallowed layers.
- Code reviews and dependency graphs.
- Post-refactor change history.

### Example: Checking Multiple Callers Use One Policy

Instead of copying the formula in controller, mobile flow, and renewal worker, all callers depend on the same port/function. Integration tests confirm each flow receives results from the policy rather than recomputing thresholds locally.

Do not write tests asserting source files lack a specific string if an architecture rule or review checks it more accurately. If writing custom static rules, test the rules to avoid false positives.

## 18. Checking APIs/Schemas and Compatibility

A refactor may keep function outputs intact while altering public contracts:
- Renaming JSON fields.
- Changing event schemas.
- Altering enum values.
- Changing null/default semantics.
- Changing database columns or indexes.
- Changing side-effect ordering relied upon by consumers.

Use:
- Schema validation.
- Consumer/provider contract tests.
- Backward compatibility checks.
- Migration tests.
- Snapshot/version tests when snapshots genuinely protect contracts.

### Expand/Contract Migrations

When changing schemas used by multiple application versions:
1. Add new fields/tables compatibly.
2. Deploy code reading both old and new or dual-writing under control.
3. Backfill and verify data.
4. Switch consumers to the new schema.
5. Drop old fields only when no consumers remain.

CI can run migrations against clean databases and representative data. A migration test on an empty DB does not prove production backfill is safe; plan data verification and monitoring separately.

## 19. Selecting Checks by Code Smell

| Code Smell | Tests/Automated Checks to Prioritize |
| --- | --- |
| **Long Method** | Characterization tests for branches/side effects; unit tests after extracting policies; complexity lint as an investigation signal. |
| **Large Class** | Responsibility-scoped tests; architecture/dependency checks; consumer contract tests. |
| **Duplicate Code** | Contract tests protecting shared behavior; per-consumer tests; static duplication reports to locate clones. |
| **Feature Envy** | Domain behavior tests; dependency/coupling analysis; integration tests confirming the new owner. |
| **Shotgun Surgery** | Consumer/contract tests; change-surface tracking; architecture rules if boundaries are clearly expressible. |

Never turn complexity or duplication metrics into absolute merge gates. They flag areas to review; the team must verify context before refactoring.

### Risk-Based Test Plan Example

For a change moving pricing logic from a controller to `PricingPolicy`:
- Unit: thresholds, caps, rounding, and invalid inputs.
- Characterization: outcomes already in use prior to refactoring.
- Contract: controller and renewal worker share semantics.
- Integration: repository persists the breakdown properly.
- E2E: one critical checkout path running against an appropriate payment sandbox/test double.
- Static/type: no remaining policy imports from wrong layers; result types handled exhaustively.

There is no need to run the entire E2E suite on every internal change if CI uses staged runs; yet there must be a path verifying critical journeys before release.

## 20. Reading CI Results and Handling Failures Properly

When a pipeline fails, do not rerun immediately without knowing the failure category:

| Failure | How to Investigate |
| --- | --- |
| Lint/format | Check rule and file scope; fix source or adjust rule if proven wrong. |
| Typecheck | Read contract mismatch; update implementation/callers intentionally. |
| Unit test | Find failing input and assertion; determine wrong behavior vs. stale expectation. |
| Integration test | Check environment, migrations, fixtures, transactions, and boundaries. |
| Contract test | Compare consumer expectations with provider contract/schema. |
| Security scan | Verify finding, dependency path, and policy; do not dismiss real alerts. |
| Flaky test | Locate source of nondeterminism; save seed/logs; never treat green rerun as a fix. |
| Build failure | Check compile errors, generated files, dependency locks, and artifacts. |

### Distinguishing Code Failures from Infrastructure Failures

A database container failing to start is an infrastructure failure; a data-dropping migration is a code/schema failure. Both turn CI red, yet require different responses. Record failure types to avoid hacking source code around environmental glitches.

### Bounded Retries

Retries can suit transient infrastructure glitches, provided:
- Retries are capped.
- Retry counts and causes are logged.
- Flaky tests are not normalized.
- Deterministic assertion failures are never retried.
- Merges never happen solely because a third run turned green without explanation.

## 21. Keeping the Pipeline Fast and Maintainable

A good pipeline is also software needing maintenance.

- Cache dependencies using lockfiles and reproducible keys.
- Run independent jobs in parallel.
- Run targeted tests only when safe, while keeping full required suites on schedule or pre-release.
- Separate fast suites from slow suites.
- Save test reports, coverage, and failure artifacts.
- Trim log noise; surface the first failure and clear summaries.
- Track pipeline duration and flaky rates.
- Remove duplicate jobs or obsolete gates.
- Keep CI config in version control and review it like code.
- Ensure local instructions match CI.

Never optimize speed by dropping critical tests. Reduce wait times, eliminate duplicate checks, improve isolation, and run checks at the right layer.

## 22. Workflow Example for a Duplicate Code Refactor

Suppose three checkout flows independently compute the free shipping threshold. The team wants to consolidate the rule into `ShippingPolicy`.

### Before Refactoring

- List all three decision sites.
- Record inputs/outputs via characterization tests.
- Identify boundary values and delivery zones.
- Run existing tests and record CI baseline.
- Identify consumers requiring verification.

### During Refactoring

- Create the new function/policy with a clear contract.
- Write unit tests for thresholds and zone fees.
- Migrate one caller first; run contract/integration tests.
- Migrate remaining callers step by step.
- Delete old implementations once unreferenced.
- Run static/type checks to catch stale imports or type mismatches.

### Before Merge

- Full unit suite.
- Integration tests for key callers.
- API/schema compatibility if contracts changed.
- Security/dependency checks if packages were added.
- Review change surface and test evidence.

### After Merge/Deploy

- Smoke test critical checkout.
- Monitor fee calculation errors and support tickets.
- Track the next policy change to verify whether the number of edit sites dropped.

No new framework is required just to run a policy function. The goal is tests and checks that protect the right behaviors, boundaries, and risks.

## 23. Checklist: Putting Appropriate Checks into the Workflow

1. **Are change risks explicitly stated?** Rules, state, integration, data, or security?
2. **Are characterization tests written before refactoring?** Is existing behavior recorded on key cases?
3. **Do unit tests check boundary values and invariants?** Are assertions meaningful?
4. **Are integration tests at the right boundaries?** Are repositories, transactions, and adapters covered?
5. **Do contract tests protect key consumers/providers?** Are schema/API compatibility checks present when needed?
6. **Are E2E tests limited to critical journeys?** Not replacing every unit test?
7. **Are static analysis and lint actionable?** Do rules have owners and are false positives addressed?
8. **Does type checking run in CI?** Are public result variants handled exhaustively?
9. **Are security/dependency checks proportional to risk?** Are severity policies and exception owners defined?
10. **Is local feedback fast enough?** Do developers catch basic errors before opening PRs?
11. **Is CI the authoritative merge check?** Are local hooks not the sole gate?
12. **Are jobs ordered/parallelized sensibly?** Fast deterministic checks first, slow checks later?
13. **Do flaky tests have owners and fix plans?** Do retries avoid hiding bugs?
14. **Are failures easy to diagnose?** Are logs, seeds, artifacts, and reports available?
15. **Are migrations and artifacts verified properly?** Is the tested artifact the deployed artifact?
16. **Do quality gates have accountable owners?** Are remediation steps clear?
17. **Is coverage treated as a signal?** Without optimizing percentages over assertions?
18. **Is the pipeline actively maintained?** Are runtimes, flaky rates, and redundant jobs reviewed?
19. **Are post-deploy smoke/health/monitoring checks in place?** Is critical behavior verified live?
20. **Do checks match the code smell being addressed?** Long Method, Duplicate Code, and Shotgun Surgery require different evidence.

**Conclusion:** A sound testing and automated checking workflow places feedback at the right boundary and the right moment. Use characterization tests to protect legacy behavior, unit tests for policies/invariants, integration and contract tests for consumers, a small set of E2E tests for critical journeys, plus purposeful lint/type/static/security checks. Run fast checks early, deep checks before merge, and smoke/monitoring post-deploy; keep gates deterministic, owned, and easy to diagnose. **Do not measure quality by test count or coverage alone: protect the actual risks of each change and help the team catch errors early at low cost.**
