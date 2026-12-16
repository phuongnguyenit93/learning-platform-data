# Detecting Implementation-Coupled Tests That Break Frequently During Refactoring

A development team changed the implementation of `OrderService`: they replaced three helper calls with a single pricing function, reshaped an internal object structure, and consolidated data persistence through a repository. The business outcomes remained identical, yet 27 unit tests failed. Upon inspecting the failures, the team discovered that the tests were asserting private method names, internal helper call order, how many times a mock was invoked, and intermediate object shapes that had never been published.

This is a sign of **implementation-coupled tests**: tests tightly bound to how code is currently written, rather than protecting the behavior that users or dependent modules genuinely need. Such tests can fail during valid refactorings, create maintenance overhead, and discourage the team from improving the design.

This lesson belongs to the **Testing and Diagnosis** chapter of the Code Smell module. We will distinguish contract-protecting tests from implementation-probing tests, recognize over-mocking and weak assertions, choose test boundaries, and refactor tests alongside code in small steps. The goal is for tests to **fail when behavior is broken**, while allowing internal restructuring as long as the contract holds.

Not every test with mocks or call verification is bad. If a call is a **committed side effect**—such as sending exactly one payment command under a contract—verifying it can be critical. The issue is whether the test verifies what callers need or locks down an incidental implementation detail.

## Learning Objectives

After this lesson, you will be able to:

1. Identify tests coupled to private method names, helper ordering, internal object shapes, or non-contract call counts.
2. Distinguish behavioral assertions, state assertions, interaction assertions, and implementation-detail assertions.
3. Define boundaries between unit, integration, component, and contract tests.
4. Reduce over-mocking by using pure functions, fake collaborators, and boundary tests.
5. Write tests around inputs/outputs, invariants, errors, and committed side effects.
6. Use mutation testing, coverage, and test failure history as diagnostic evidence rather than ends in themselves.
7. Refactor tests incrementally while preserving behavioral protection and avoiding missed regressions.

## 1. What Is an Implementation-Coupled Test?

An implementation-coupled test fails because the code is organized differently, even when published behavior remains correct.

Example of a test calling a private method directly:

~~~typescript
it("calls the internal tax helper", () => {
  const service = new OrderService();
  const spy = vi.spyOn(service as any, "calculateTax");

  service.calculate(input);

  expect(spy).toHaveBeenCalledTimes(1);
});
~~~

This test locks down the name and internal decomposition `calculateTax`. If refactoring inlines the formula into a pure function, the test fails even though the total amount is still right.

Another example:

~~~typescript
expect(mockRepository.save).toHaveBeenCalledWith({
  id: "O-1",
  subtotal: 100,
  tax: 10,
  discount: 0,
  total: 110,
  internalVersion: 3
});
~~~

If `internalVersion` is merely a serialization detail outside the contract, the assertion couples the test to an internal structure. If `version` is a persistence field committed to the adapter, it may belong in a repository contract test. Context decides.

### 1.1. Four Types of Assertions

| Type | Example | When it has value |
| --- | --- | --- |
| Result (state/output) | Total amount equals 110 | Output is part of the use case contract |
| Invariant | Discount must not exceed subtotal | Domain rule must always hold |
| Interaction | `PaymentPort` receives the right amount and idempotency key | Call is a critical side effect/contract |
| Implementation detail | Private helper X is called exactly once | Only useful if that exact call is an observable contract |

Do not eliminate interaction assertions. Ask: if we change the implementation while preserving the contract, should this test continue to pass? If yes, the assertion may be overly tight.

### 1.2. Good Tests Do Not Mean Checking Only Final Output

Important behavior can manifest through interactions:

- Payment must not be sent when input is invalid.
- When payment is declined, the order must not be marked paid.
- On successful save, an event must be emitted per contract.
- A command with an idempotency key must be sent to the payment port.

These are contracts about side effects and business ordering, not helper details. They should be tested at the appropriate boundary.

## 2. Distinguishing Behavior-Based Tests from Structure-Based Tests

Suppose the system computes pricing for an order:

~~~typescript
type PricingInput = {
  subtotal: number;
  taxRate: number;
  discount: number;
};

function calculateTotal(input: PricingInput): number {
  const tax = Math.floor(input.subtotal * input.taxRate);
  return input.subtotal - input.discount + tax;
}
~~~

A behavior-based test:

~~~typescript
it("calculates the total according to the pricing rule", () => {
  expect(calculateTotal({
    subtotal: 1000,
    taxRate: 0.1,
    discount: 50
  })).toBe(1050);
});
~~~

The test describes meaningful inputs and outputs. The implementation can rename variables, extract functions, introduce value objects, or swap equivalent algorithms while the test stays unchanged.

A structure-based test:

~~~typescript
it("calls calculateTax before subtractDiscount", () => {
  const taxSpy = vi.spyOn(pricing as any, "calculateTax");
  const discountSpy = vi.spyOn(pricing as any, "subtractDiscount");

  pricing.calculateTotal(input);

  expect(taxSpy).toHaveBeenCalledBefore(discountSpy);
});
~~~

If the contract specifies only the final total and says nothing about two helpers, this test locks internal ordering. It will break when an equivalent formula is computed via a single expression or a combined function.

**Exception:** if the business rule genuinely mandates the order in which discount and tax apply, test the outputs for inputs that distinguish the two orders. Do not inspect private helper call order to infer business order.

## 3. Example: A Brittle Test and How to Rewrite It

Assumed contract:

- `subtotal` is a non-negative integer.
- Tax is 10% of `subtotal`, rounded down.
- `discount` is non-negative and does not exceed `subtotal`.
- `Total = subtotal − discount + tax`.
- Invalid inputs are rejected.

### 3.1. Initial Implementation

~~~typescript
class OrderPricing {
  calculate(input: PricingInput): number {
    const tax = this.calculateTax(input.subtotal, input.taxRate);
    const afterDiscount = this.applyDiscount(
      input.subtotal,
      input.discount
    );

    return afterDiscount + tax;
  }

  private calculateTax(subtotal: number, rate: number): number {
    return Math.floor(subtotal * rate);
  }

  private applyDiscount(subtotal: number, discount: number): number {
    return subtotal - discount;
  }
}
~~~

### 3.2. Test Locking Down Helpers

~~~typescript
it("uses the tax helper and discount helper", () => {
  const pricing = new OrderPricing();
  const taxSpy = vi.spyOn(pricing as any, "calculateTax");
  const discountSpy = vi.spyOn(pricing as any, "applyDiscount");

  const total = pricing.calculate({
    subtotal: 1000,
    taxRate: 0.1,
    discount: 50
  });

  expect(taxSpy).toHaveBeenCalledWith(1000, 0.1);
  expect(discountSpy).toHaveBeenCalledWith(1000, 50);
  expect(total).toBe(1050);
});
~~~

The final assertion is valuable. The two spy assertions are only necessary if calling those exact helpers is a separate contract—rarely true for private methods.

### 3.3. Refactored Implementation

~~~typescript
function calculateOrderTotal(input: PricingInput): number {
  validatePricingInput(input);

  const tax = Math.floor(input.subtotal * input.taxRate);
  return input.subtotal - input.discount + tax;
}
~~~

### 3.4. Contract-Based Test

~~~typescript
it("calculates the expected total", () => {
  expect(calculateOrderTotal({
    subtotal: 1000,
    taxRate: 0.1,
    discount: 50
  })).toBe(1050);
});
~~~

The test continues to pass when the implementation removes the two private helpers. We kept the meaningful result assertion and removed the structure-locking assertions.

**Note:** both the before and after examples must share `validatePricingInput` with the corresponding contract; if the initial implementation lacked validation, add tests for invalid inputs and treat that as an intentionally approved behavior change, rather than claiming a pure behavior-preserving refactor.

## 4. Common Test Smells

| Symptom | Why it is suspicious | How to check |
| --- | --- | --- |
| Testing private methods | Locks internal structure | Can this be verified via public behavior? |
| Mocking every dependency | Stops testing integration between parts | Which dependencies genuinely need isolation? |
| Asserting helper call counts | May lock down the algorithm | Is call count a side-effect contract? |
| Overly broad snapshots | Harmless changes break huge snapshots | Does the snapshot focus on public output? |
| Asserting entire internal objects | Test knows too many implementation fields | Which fields belong to the contract? |
| Overly long setup | Test depends on many details and fixtures | Can builders/factories or smaller tests be used? |
| Asserting only "does not throw" | Does not prove output correctness | What expected result/invariant is missing? |
| Test follows same code path as implementation | Can repeat the exact same bug | Is the expected value computed independently? |
| Tests flaky with time/order | Shared state, clock, or concurrency | Isolate state and control the clock? |
| Small change breaks dozens of tests | Tests have overly wide coupling | Classify failures as contract vs implementation? |

## 5. Over-Mocking: When Mocks Hide the Behavior Under Test

Mocks are useful for replacing unstable boundaries such as the network, payment providers, or filesystem. Yet if you mock pure objects, domain policies, and every collaborator, the test may only verify that mocks were called according to the script written by the test itself.

~~~typescript
const tax = { calculate: vi.fn().mockReturnValue(10) };
const discount = { apply: vi.fn().mockReturnValue(50) };
const total = { add: vi.fn().mockReturnValue(1050) };
~~~

The test can pass even if the real formula is wrong, because no real implementation is executed.

### 5.1. When to Use Mocks

- Verifying that a side-effect boundary is called with the right data.
- Simulating timeouts, declines, or hard-to-reproduce errors.
- Isolating a use case from external systems.
- Controlling a nondeterministic collaborator.

### 5.2. When to Use Real Objects or Fakes

- Pure functions and small value objects: use the real implementation.
- Domain policies without I/O: use the real implementation.
- Repositories in use case unit tests: use a stateful fake when it helps verify outcomes.
- Real providers: use separate contract/integration tests, not network calls in every unit test.

### 5.3. Mock at Boundaries, Not Method by Method

Instead of mocking every function inside a pricing module, test real pricing and only fake `PaymentPort`. That way the use case test still verifies that the real total reaches the payment boundary.
## 6. Test Boundaries: Unit, Integration, Component, and Contract

A solid test suite does not try to verify everything at the same layer.

| Test type | Scope | Question to answer |
| --- | --- | --- |
| Unit test | Small function/class, no I/O | Is this rule or transformation correct? |
| Integration test | Multiple real components working together | Are mapping, queries, serialization, and wiring correct? |
| Component test | One component via public boundary, controlled dependencies | Does the component meet its contract with callers? |
| Contract test | Both sides of a protocol | Do consumer and provider understand the same request/response? |
| End-to-end test | User flow through a realistic system | Does the critical workflow operate end to end? |

There is no identical rigid boundary across all architectures. A repository may be tested via integration tests with a temporary database; a service may be tested via component tests over HTTP. What matters is which contract each test proves and avoiding repeating the same detail across layers.

### 6.1. Unit Tests for Policies

A pure pricing function needs no repository, payment, or clock mocks. Test inputs and outputs directly, adding boundary cases and invalid inputs.

### 6.2. Integration Tests for Repositories

If a repository translates domain objects to SQL rows, verify queries, mapping, transactions, and constraints against a compatible database. Mocking `SqlClient` can check the query string sent, yet cannot prove the real schema accepts that query.

### 6.3. Contract Tests for Adapters

If `PaymentPort` has a request/response contract, adapter tests ensure provider mapping is right. A shared contract test suite can run against each adapter, while integration tests verify the real SDK/provider.

### 6.4. Selective End-to-End Tests

Keep a few critical flows such as successful order placement, declined payment, and orders not marked paid when payment fails. Do not use end-to-end tests to verify every pricing formula variant.

## 7. Snapshot Tests and Golden Files

Snapshots can help with structured outputs like HTML, JSON, or UI trees. However, overly broad snapshots easily turn harmless changes into test failures.

Example of snapshotting an entire internal object:

~~~typescript
expect(debugSerialize(orderService)).toMatchSnapshot();
~~~

It may record private state, dependency names, caches, or implementation fields outside the API.

A better-scoped snapshot:

~~~typescript
expect(renderInvoice(invoice)).toMatchSnapshot();
~~~

Here, the rendered output may be a confirmed display contract. Still, consider:

- Does the snapshot contain timestamps, random IDs, or unstable ordering?
- Can reviewers read the diff and tell which changes are approved?
- Is the snapshot so large that important changes are hard to spot?
- Are there complementary semantic assertions for key fields?
- Does the golden file have a clear version and expected source?

Do not bulk-update snapshots just to turn CI green. Inspect every diff, confirm the change matches the contract, and only then accept it.

## 8. Verifying Interactions: What Actually Needs an Assertion?

Suppose an order placement use case calls `PaymentPort`. It may be necessary to verify:

~~~typescript
expect(payment.charge).toHaveBeenCalledWith({
  accountRef: "ACC-1",
  amountVnd: 1050,
  idempotencyKey: "ORDER-1"
});
~~~

This is a meaningful assertion if `PaymentPort` is the payment boundary and requests must carry the exact amount and key.

By contrast, assertions on call counts of `calculateTax`, `applyDiscount`, or `buildIntermediateTotal` can be too tight if those are private helpers. If the contract defines only the final total, merging them or computing via one pure function does not alter the contract.

### 8.1. Call Counts Can Be a Contract

- Must not charge twice for the same identified operation.
- Must not send two confirmation emails for the same event per contract.
- A consumer acknowledges a message only after successful processing.
- A rate-limited API must not be called above quota.

These cases have observable consequences. Call counts of internal helpers rarely carry the same meaning.

### 8.2. Call Order Can Be a Contract

For instance, an order must not be saved as `PAID` before payment is confirmed. Testing side-effect ordering at the use case level can be essential. However, if swapping the order of two pure computations leaves the result unchanged and the contract does not require it, do not lock helper order.

## 9. Tests Independent of Time, Randomness, and Shared State

A test can break due to environment dependencies:

- Calling the real clock and asserting exact timestamps.
- Using random IDs without injecting a generator.
- Sharing database rows between tests.
- Relying on test execution order.
- Reading machine locale/timezone.
- Waiting via fixed sleeps instead of event synchronization.

### 9.1. Inject a Clock When Time Is a Business Input

~~~typescript
interface Clock {
  now(): Date;
}

function isPromotionActive(
  startsAt: Date,
  endsAt: Date,
  clock: Clock
): boolean {
  const now = clock.now();
  return now >= startsAt && now < endsAt;
}
~~~

Tests can use a fake clock:

~~~typescript
const fixedClock: Clock = {
  now: () => new Date("2026-01-10T00:00:00Z")
};
~~~

This abstraction is justified when time affects behavior. There is no need to create a `Clock` interface for every `Date` call just to increase mockability.

### 9.2. Randomness Can Be Controlled via Generators

If a random ID is part of the output under test, inject an ID generator or assert format/invariants rather than relying on a specific random value.

### 9.3. Isolate State

Each test should create its own data, clean up resources, and avoid order dependence. If tests require transaction rollback, database containers, or shared fixtures, document the scope and ensure parallel tests do not contend.

## 10. Mutation Testing and Coverage: Using Them in Their Proper Roles

Code coverage indicates which lines/branches ran during tests; it does not prove assertions can detect bugs. A test can execute 100% of the code while only asserting that the function does not throw.

Mutation testing intentionally introduces small changes into the implementation—such as changing `>` to `>=`, dropping a condition, or swapping addition for subtraction—and checks whether tests detect them.

### 10.1. Mutation Example

~~~typescript
function isDiscountAllowed(discount: number, subtotal: number): boolean {
  return discount <= subtotal;
}
~~~

A mutation may change it to:

~~~typescript
function isDiscountAllowed(discount: number, subtotal: number): boolean {
  return discount < subtotal;
}
~~~

If tests only cover discounts smaller than `subtotal`, the mutant survives because tests do not distinguish `discount` equal to `subtotal`. Add a boundary test:

~~~typescript
expect(isDiscountAllowed(100, 100)).toBe(true);
~~~

The mutant is killed because the test protects the policy at the boundary.

### 10.2. Do Not Optimize Mutation Score Blindly

Some mutants are unobservable or behaviorally equivalent; mutation tools can be slow; a high score does not prove a complete contract; and tests can be over-constrained to kill mutants while coupling to implementation.

Use mutation testing to find assertion gaps in critical logic, not as a single numeric measure of quality.

## 11. Diagnosing a Wave of Test Failures After Refactoring

| Failure type | Question | Remedy |
| --- | --- | --- |
| Expected business output changed | Did the contract intentionally change? | If yes, update spec/tests; if no, fix the regression |
| Private method no longer exists | Was the test checking internal details? | Rewrite via public behavior |
| Mock call order changed | Is side-effect ordering part of the contract? | Keep assertion if consequential; drop if just a helper |
| Snapshot changed many fields | Which fields are public/observable? | Narrow snapshot or use semantic assertions |
| Integration query failed | Did the adapter/schema regress? | Verify against a real compatible DB |
| Flaky timing | Does the test rely on clock/sleep/concurrency? | Control time/events/state |
| Many tests broke on one helper | Does the helper have a shared contract or is it a detail? | Classify boundary and fix tests at the right layer |

### 11.1. Triage Workflow

1. Read the failing assertion and identify what the test claims.
2. Confirm the published behavior before and after refactoring.
3. Check whether the test goes through a public boundary or calls private/internal APIs.
4. See whether multiple tests duplicate the same setup/mock assumptions.
5. Run a narrow test and related integration tests to isolate the failure.
6. If behavior is wrong, fix the implementation; if assertions lock details, update the test; if the contract changed, update the spec deliberately.
7. Never delete assertions or update snapshots solely to make the pipeline green.

## 12. Safe Workflow for Refactoring Tests and Implementations

1. Pick one important behavior: accurate total, declined payment does not save paid status, or lookup does not swallow database failures.
2. Write an independent contract: inputs, outputs, invariants, errors, and committed side effects.
3. Classify assertions: output/invariant, boundary interaction, or private detail.
4. Create behavior-protecting tests before deleting implementation-coupled tests.
5. Replace private method tests with public behavior; replace mocked helper chains with real policies or boundary fakes; narrow snapshots.
6. Refactor implementation incrementally and run relevant tests after each step.
7. Run unit, integration/contract, and then a few critical end-to-end tests.
8. Use mutation/coverage to find assertion gaps in risky logic.
9. Ask: if a private method is renamed or a helper replaced with a pure function, which tests fail?
10. Document behavior changes explicitly if refactoring simultaneously fixes bugs, rounding, errors, or side effects.

## 13. Practice Scenarios

### Scenario A — Private Method Removed

A test calls `calculateTax` directly via `any`. Refactoring merges the calculation into `calculateTotal` and the test fails.

**Analysis:** If `calculateTax` is not a public API, write tests via total amount and boundary inputs. Keep separate tests for a tax policy only if it has an independent contract.

### Scenario B — Mocking Every Collaborator

An `OrderService` test mocks `Pricing`, `Discount`, `Tax`, `Payment`, `Repository`, and `Notifier`. It only asserts each mock was called.

**Analysis:** The test may not be checking any real formula. Use real pricing implementations; fake side-effect boundaries that need isolation; keep interaction assertions for payment/persistence if required by the contract.

### Scenario C — Helper Call Count Changed

A helper was called once before refactoring and twice afterward, yet public results and side effects remain identical.

**Analysis:** If the helper is pure and private, asserting call counts likely locks a detail. If it is a billing or email-sending API, call count may matter and needs boundary testing.

### Scenario D — Payment Called Twice

A refactor accidentally sends two charge requests for one order. The old test checked only the total.

**Analysis:** This is a behavior regression. Add an interaction assertion at `PaymentPort` for exactly one charge per idempotency contract; verify retry semantics too.

### Scenario E — HTML Snapshot Class Order Changed

CSS classes are ordered differently while DOM and behavior are unchanged. The full HTML snapshot fails.

**Analysis:** Check whether class ordering is part of the contract. If not, use semantic DOM assertions or narrowed snapshots; if HTML output must be byte-stable for consumers, keep an appropriate contract test.

### Scenario F — Test Only Asserts Not Throwing

A `validate` function always returns `false`, yet the test only expects it not to throw, so it remains green.

**Analysis:** The assertion does not check the outcome. Add expectations for valid/invalid results, error codes, and boundary values.

### Scenario G — Mutant Survives at Boundary

Discount equal to `subtotal` is untested; mutating `<=` to `<` survives.

**Analysis:** Add boundary tests derived from the specification. Do not raise coverage merely by feeding random inputs without clear expectations.

### Scenario H — Order-Dependent Tests

Test B passes only when Test A runs beforehand because they share an in-memory store.

**Analysis:** Isolate fixtures/state, reset at the proper boundary, or create separate stores. Tests must be independent and able to run in parallel.

### Scenario I — Mocked Repository Misses Wrong SQL Query

Use case unit tests pass because the mock always returns success. A database integration test catches a misspelled column name.

**Analysis:** Unit tests protect orchestration; repository integration tests protect SQL mapping/schema. Do not force mocked unit tests to prove real queries.

### Scenario J — Real Clock Causes Flakiness

A promotion-active test occasionally fails around midnight.

**Analysis:** If time belongs to behavior, inject a clock/fixed instant. Test timezones and start/end boundaries; avoid sleeps.

### Scenario K — API Contract Changed

A public field is added and the response snapshot changes. Consumers require the new field.

**Analysis:** This may be a legitimate contract change. Update schema/contract tests and assess version compatibility; do not label every snapshot failure as brittle.

### Scenario L — Private Method Holds Critical Rules

A complex tax allocation algorithm sits inside a private method with many edge cases.

**Analysis:** You do not necessarily have to expose the private method. Extract a domain policy/value object with a meaningful public contract, test that policy independently, and test integration with the caller.

## 14. Test Review Checklist

- Does the test describe behavior or internal helper names?
- Are expected values independent of the implementation?
- Do assertions verify outputs, invariants, or committed side effects?
- Do mocks replace actual boundaries, or do they replace the very logic under test?
- Do asserted call counts/orders have observable consequences?
- Do snapshots focus on public outputs with reviewable diffs?
- Does the test depend on clock, randomness, timezone, shared state, or execution order?
- Are unit, integration, contract, and end-to-end responsibilities clearly separated?
- Are boundary inputs, error paths, and failure windows tested?
- Are coverage/mutation scores helping spot gaps rather than becoming targets?
- Did refactoring alter behavior; if so, were specs and expectations explicitly updated?
- Are there external public/plugin consumers needing compatibility tests?

A pull request review comment could read:

> **Observation:** several tests spy on private helpers and assert internal method call ordering in `PricingService`.  
> **Risk:** equivalent refactorings break tests even though pricing outputs stay identical; the team may hesitate to improve code.  
> **Suggestion:** protect the pricing contract with expected outputs and boundary cases; keep interaction assertions on `PaymentPort` since charging is a side effect; drop private helper assertions.  
> **Verification:** test valid/invalid pricing, payment decline, exact amount/idempotency key, and repository integration.  
> **Criteria:** changing helper structure must not break tests; changing behavior or breaking side-effect contracts must turn tests red.

## Conclusion

Implementation-coupled tests make suites brittle during refactoring even when protected behavior has not changed. Common signs include testing private methods, mocking too many layers, asserting helper ordering, internal snapshots, and assertions on non-contract fields.

Start from **published behaviors, invariants, errors, and side effects**. Use unit tests for pure policies, integration tests for real coordination, contract tests for protocols, and end-to-end tests for a few critical flows. Mock at boundaries needing isolation; do not lock helper call counts when they are merely implementation choices. Coverage and mutation testing are gap-finding tools, not substitutes for judgment about contracts.

**A good test suite must break when behavior is violated, yet stay standing when internal structure is improved without changing the contract.**
