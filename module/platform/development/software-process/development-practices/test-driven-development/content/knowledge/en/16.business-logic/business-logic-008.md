# Regression Testing When Business Rules Are Added or Changed

Business rules rarely stand still. A pricing policy may add a new customer tier, shipping conditions may change by region, or an approval workflow may introduce an extra check. Every change can affect existing behavior in scenarios not mentioned in the new requirement.

**Regression testing** confirms that previously protected behavior continues to work properly after software changes. When business rules change, regression testing must clarify two groups: the behavior requested to change and the behavior that must stay intact. In Test-Driven Development (TDD), we express those expectations with tests before implementing the change, observe the tests fail for the right reason, and then turn them green through the Red–Green–Refactor cycle.

## 1. Why Can Changing One Rule Break Other Behavior?

A single business rule is often reused across many flows. Changing a free-shipping condition can affect the cart page, checkout step, confirmation email, and revenue reports. Adjusting a price calculation can alter charged amounts, refunds, and data displayed to customers.

Common risks include:

- **New condition alters an old branch:** adding an exception for members might accidentally apply that exception to guest customers.
- **Boundary shifted incorrectly:** changing `>=` to `>` causes values equal to the threshold to be handled differently.
- **Wrong rule application order:** a discount is applied before or after taxes, fees, or caps contrary to the specification.
- **Another flow shares the logic:** changing a shared service can affect APIs, background jobs, or admin interfaces.
- **Legacy data no longer fits:** changing states, configuration, or how rules are stored can cause existing records to be interpreted wrongly.
- **Inconsistent side effects:** the system computes the right new result yet sends notifications, records ledger entries, or updates inventory using the old flow.

Therefore, tests for the new requirement are necessary but insufficient. Nearby behaviors that might be affected must be identified and kept in the regression suite.

## 2. Distinguishing Changing Behavior from Behavior to Preserve

Before modifying code, express the new requirement as observable rules. For each rule, document:

1. **Applicability condition:** which customer type, state, region, timestamp, or input values activate the rule.
2. **Expected outcome:** what return value, amount, state, or effect must occur.
3. **Scope of change:** which cases produce new outcomes as requested.
4. **Scope to preserve:** which existing cases fall outside the change and must keep working as before.
5. **Boundaries and exceptions:** values at the threshold, immediately below/above the threshold, missing data, and excluded cases.

Do not assume every existing behavior is correct. If an old test documents a confirmed bug, the new requirement may need to fix that behavior too. Update expectations deliberately and document the rationale; do not preserve bugs merely because an old test expected the wrong result.

## 3. Example: Adding a Free-Shipping Threshold for Members

Suppose the original policy is:

- Domestic orders receive free shipping when the total is 500,000 VND or more.
- International orders never receive free shipping.

A new requirement adds a perk for members: members receive free domestic shipping when the total is 300,000 VND or more. Guest customers still follow the old 500,000 VND threshold; international shipping still receives no free shipping.

The crucial point is that the new perk applies only to members. Tests for guest customers and international shipping are regression tests: they verify that old rules remain in effect.

### Creating a Decision Table

| Customer type | Destination | Total | Free shipping? | Test role |
|---|---|---:|---|---|
| Member | Domestic | 300,000 | Yes | New lower boundary, included |
| Member | Domestic | 299,999 | No | Immediately below new boundary |
| Member | Domestic | 500,000 | Yes | Old behavior remains valid for members |
| Guest | Domestic | 500,000 | Yes | Old behavior must be preserved |
| Guest | Domestic | 499,999 | No | Old boundary remains preserved |
| Member | International | 500,000 | No | Geographic exclusion still holds |
| Guest | International | 500,000 | No | Geographic exclusion still holds |

This table makes both the new change and the unchanged conditions visible. You can add cases at other thresholds or invalid data if they belong to the feature's contract.

### Writing JUnit 5 Tests Before Modifying Code

Suppose the application has the following data types:

```java
enum CustomerType {
    MEMBER,
    GUEST
}

enum Destination {
    DOMESTIC,
    INTERNATIONAL
}
```

A parameterized test describes the cases in the table:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class ShippingPolicyTest {
    private final ShippingPolicy policy = new ShippingPolicy();

    @ParameterizedTest(name = "{0}, {1}, total {2}: free shipping = {3}")
    @CsvSource({
            "MEMBER, DOMESTIC, 300000, true",
            "MEMBER, DOMESTIC, 299999, false",
            "MEMBER, DOMESTIC, 500000, true",
            "GUEST, DOMESTIC, 500000, true",
            "GUEST, DOMESTIC, 499999, false",
            "MEMBER, INTERNATIONAL, 500000, false",
            "GUEST, INTERNATIONAL, 500000, false"
    })
    void appliesShippingRules(
            CustomerType customerType,
            Destination destination,
            long total,
            boolean expected) {
        assertEquals(
                expected,
                policy.hasFreeShipping(customerType, destination, total));
    }
}
```

Before updating the implementation, the test for members at the 300,000 VND threshold fails because the old code lacks the separate threshold. The guest and international shipping tests check that the change does not break existing rules. During the Red phase, confirm the test fails because of the missing business outcome rather than a JUnit configuration error or bad test data.

### Implementing the Minimal Change

A simple implementation for the new policy:

```java
final class ShippingPolicy {
    private static final long MEMBER_THRESHOLD = 300_000L;
    private static final long GUEST_THRESHOLD = 500_000L;

    boolean hasFreeShipping(
            CustomerType customerType,
            Destination destination,
            long total) {
        if (destination != Destination.DOMESTIC) {
            return false;
        }

        long threshold = customerType == CustomerType.MEMBER
                ? MEMBER_THRESHOLD
                : GUEST_THRESHOLD;

        return total >= threshold;
    }
}
```

Once the tests turn green, you can refactor names or how the policy is organized if needed. Rerun all tests after refactoring to confirm both new and old behaviors are preserved. In a real project, thresholds might come from configuration or regional policies; in that case, test configuration loading and related adapters as well.

## 4. Building a Purposeful Regression Test Suite

There is no need to run every imaginable test case. Determine the impact scope from how code and rules are used:

- **Direct tests for the changed rule:** verify new branches, applicability conditions, and new outcomes.
- **Boundary tests:** check values immediately below, at, and above thresholds or effective timestamps.
- **Tests for unchanged partitions:** verify unaffected customers, states, regions, or transaction types still follow old rules.
- **Condition-interaction tests:** check key combinations where two or more conditions jointly determine the outcome.
- **Side-effect tests:** verify data persistence, payments, notifications, or state updates occur only under the proper conditions.
- **Integration tests at affected boundaries:** confirm configurations, queries, APIs, or serialization remain compatible.

A test case should have a name stating the scenario, meaningful inputs, and expected outcome. For many similar inputs, JUnit 5 `@ParameterizedTest` with `@CsvSource` or `@MethodSource` helps present cases consistently. For multi-step flows or side effects, separate tests can be easier to read than an overly wide data table.

## 5. TDD Workflow for Handling Changes

You can follow this workflow whenever a business rule is added or modified:

1. **Confirm the requirement.** Clarify the new rule, applicability conditions, effective date, exceptions, and handling of existing data.
2. **Find where the rule is used.** Identify use cases, APIs, background jobs, reports, or adapters calling the related logic.
3. **Record current behavior.** Use existing tests or characterization tests to capture important behavior before making changes. If incorrect behavior is found, confirm it is a bug to fix rather than treating it as a contract.
4. **Build a case table.** Partition equivalence classes, select boundary values, and note which tests verify new behavior and which protect old behavior.
5. **Write new tests first.** Pick a small slice of behavior, run the test, and confirm it fails for the right reason.
6. **Minimal implementation.** Update the logic so new tests pass without altering out-of-scope rules.
7. **Refactor and rerun.** Improve design, then rerun focused tests, related component tests, and the appropriate regression suite.
8. **Check boundaries.** Run integration or contract tests if the change affects data, configuration, communication, or side effects.
9. **Review results.** Ensure new tests describe current requirements, old tests remain meaningful, and no expectations were adjusted merely to make tests pass.

## 6. Characterization Tests and Regression Tests

These two test types complement each other but serve different purposes:

| Test type | Goal | When used |
|---|---|---|
| Characterization test | Captures what the current system actually does | When approaching legacy code, incomplete docs, or needing safe structural changes |
| Regression test | Protects behavior established as correct against reappearing bugs | After fixing a bug or changing business rules |

An initial characterization test may capture both right behaviors and existing bugs. Once requirements are understood, decide which behaviors to keep and which to change. The resulting regression tests should assert the intended contract, not merely freeze everything the old version happened to do.

For example, if the old system granted free shipping to a 499,999 VND order due to a rounding bug, do not preserve that expectation just because a characterization test recorded it. Once the requirement confirms the threshold is 500,000 VND, update the test into a regression test expressing the true rule.

## 7. Testing Data and Compatibility When Rules Change

Some changes do not only affect in-memory calculations; they also impact stored data:

- **Policy configuration:** if thresholds or rates move from code to configuration, test default values, missing configuration, malformed values, and configuration loading.
- **Historical data:** determine whether transactions created before the effective date are processed under the old or new rules. Do not automatically apply new rules to old data unless specified.
- **API versioning:** when adding fields or changing enum values, check whether older consumers can still read new data.
- **Rounding and units:** changes to money, tax, or rate calculations require testing near-boundary values and explicit rounding rules.
- **Repeatable jobs:** if a process can run multiple times, verify idempotency to avoid duplicate recording or charging.

For schema or migration changes, write migration tests and integration tests on representative data. Unit tests for business rules cannot prove that a real migration transforms data properly.

## 8. Avoiding Mistakes When Updating a Regression Suite

- **Fixing only red tests:** this can make the new requirement work while missing other flows sharing the same rule.
- **Deleting old tests because they look outdated:** before deleting, identify what behavior the test protects. You may need to update test data or move the test to a new rule instead of removing it outright.
- **Changing expected values to make tests green without justification:** every expectation change must be backed by a business requirement or a confirmed bug.
- **Over-mocking:** tests verifying internal call details can break after refactoring even when results are right. Prefer observable behavior; verify interactions only when they are part of the contract.
- **Running only unit tests:** changes in adapters, queries, configuration, or serialization may require integration testing.
- **Using real-time-dependent data:** current dates, exchange rates, or external configuration can make tests flaky. Pin time and input data in tests.
- **Overly slow test suites:** separate fast tests from integration tests, run the right subset during development, and run the full pipeline per CI policy.

## 9. Pre-Completion Checklist for Changes

Before concluding a business rule change, verify:

1. Are the new rule and its exceptions clearly expressed?
2. Did new tests fail before implementation due to the missing behavior?
3. Are boundary values and key input partitions covered?
4. Is existing behavior outside the scope of change protected by regression tests?
5. Have other flows sharing the rule been reviewed?
6. Do side effects such as persistence, payments, and notifications obey the right conditions?
7. Are integration or contract tests needed for adapters, configuration, or data?
8. Does every expectation change have a clear reason rooted in requirements?
9. Do all relevant tests pass after refactoring?

Regression testing keeps business rule changes under control: new tests prove added behavior, old tests protect behavior that remains valid, and boundary tests confirm components continue working together accurately. Combined with Red–Green–Refactor, the test suite becomes a safety net letting software evolve without accidentally losing existing business commitments.
