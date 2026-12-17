# Classifying Normal Cases, Edge Cases, and Invalid Inputs

In the **Behavior Analysis** chapter of module **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT**, selecting test data begins with how the system is expected to respond to each kind of input. When practicing Test-Driven Development (TDD), classifying normal cases, edge cases, and invalid inputs turns requirements into clear examples for writing tests before implementing code.

These three categories help developers see distinct behavioral regions. Normal cases verify the common flow, edge cases examine the transition points of rules, and invalid inputs verify that the system rejects data outside the contract. An edge case may be valid or invalid depending on where it sits relative to the defined limit.

## Understanding the Three Test Case Categories

### Normal Cases

A normal case uses valid data representing how the feature is typically used. The goal is to confirm the main flow works properly under ordinary conditions.

For example, a seat reservation feature allows booking between 1 and 10 seats in one request. A quantity of 4 is a normal case: it sits inside the allowed range, is not near the limits, and represents a common request.

A normal case should have:

- Valid and easy-to-understand input data.
- An expected outcome determined from business rules.
- An observable action or result, such as creating a reservation successfully or returning the accurate total price.

Do not test only one normal flow and conclude the feature is fully tested. The main flow may work while boundary conditions or unusual data still cause failures.

### Edge Cases

An edge case focuses on points near limits, transition points, or special conditions within the data domain. Bugs frequently appear here due to wrong comparison operators, null handling, integer overflow, or incorrect assumptions about limits.

With the rule allowing 1 to 10 seats, 1 and 10 are valid boundaries. The values just outside—0 and 11—confirm the limits are enforced accurately. Both sides of a boundary must be checked because `<`, `<=`, `>`, and `>=` produce different behaviors.

An edge case is not synonymous with bad data. Minimum and maximum values remain valid if the rule defines inclusive endpoints. Conversely, values lying just outside the valid range are invalid inputs, as well as near-boundary cases worth testing.

### Invalid Inputs

Invalid inputs violate the contract or data conditions required by the system. Depending on the design, the system may reject them with an exception, return a validation error, or provide a structured error result.

In the seat reservation example, invalid inputs include:

- Quantities of 0 or negative numbers.
- Quantities greater than 10.
- Unprovided values, such as `null`.
- If an interface accepts string data, empty strings or strings that cannot be parsed as numbers.

The expected response must be clearly defined for each error type. For example, if the contract requires throwing `IllegalArgumentException` when quantity is invalid, tests should verify that exact exception type. If the contract requires returning a validation error, tests should verify the error code or result payload per that contract.

An invalid input does not have to come from a user deliberately entering bad data. It can also arise from integration bugs, legacy data, requests missing fields, or an API caller failing to honor the contract.

## Equivalence Partitioning for Data Selection

Equivalence partitioning divides the input domain into groups where values in the same group are expected to exhibit similar behavior. Instead of trying every value, we pick one or a few representatives from each meaningful group.

With the 1-to-10 seat reservation rule, we can construct the following partitions:

| Partition | Example data | Classification | Expected outcome |
|---|---:|---|---|
| Valid quantity in middle of range | 4 | Normal | Accept |
| Quantity at lower limit | 1 | Valid boundary | Accept |
| Quantity at upper limit | 10 | Valid boundary | Accept |
| Below lower limit | 0, -2 | Invalid boundary / invalid | Reject |
| Above upper limit | 11, 20 | Invalid boundary / invalid | Reject |
| Missing value | `null` | Invalid | Reject |

This table does not mean every value within a partition is always equivalent in all circumstances. If another rule affects the outcome, split the partition further. For instance, valid quantities might be handled differently depending on ticket type or account status. In that case, test data needs to reflect the additional condition as well.

Equivalence partitioning reduces the number of cases to run while covering distinct behaviors. It also surfaces assumptions to confirm with requirement authors: does the allowed range include both endpoints, how are empty/null values handled, and how are errors represented?

## Boundary Value Analysis

Boundary value analysis focuses on values right at or near points where behavior changes. For an integer range from 1 to 10, the commonly used dataset is:

- 0: just below the lower limit.
- 1: the lower limit.
- 2: just above the lower limit.
- 9: just below the upper limit.
- 10: the upper limit.
- 11: just above the upper limit.

These values uncover off-by-one bugs, such as using `>` instead of `>=`. If the data involves floating-point numbers, dates, timestamps, or length-constrained strings, select values appropriate to the data type and rule precision.

Points to ask when reading requirements:

- Are the limits inclusive of the endpoint values?
- How does the system handle `null`, missing, or default values?
- Are there units of measurement or precision rules to consider?
- Are out-of-bounds values rejected, rounded, or capped at the maximum?
- Do other rules change the outcome right at the boundary point?

Do not guess how to handle cases if the requirement does not state it. Add questions to the clarification list, because each interpretation leads to a different contract and a different test suite.

## Applying to TDD with JUnit 5

Suppose the business requirement is: a reservation request must have a quantity from 1 to 10, inclusive of both limits. `null` or out-of-range inputs must be rejected with `IllegalArgumentException`. The validation function returns the quantity when valid.

First, build a test list:

| Behavior | Data | Expected outcome |
|---|---:|---|
| Accept typical quantity | 4 | Return 4 |
| Accept lower boundary | 1 | Return 1 |
| Accept upper boundary | 10 | Return 10 |
| Reject below boundary | 0 | Throw `IllegalArgumentException` |
| Reject above boundary | 11 | Throw `IllegalArgumentException` |
| Reject negative number | -1 | Throw `IllegalArgumentException` |
| Reject missing value | `null` | Throw `IllegalArgumentException` |

### Writing Tests First

Use JUnit 5 to describe the behaviors:

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class SeatReservationValidatorTest {
    private final SeatReservationValidator validator =
        new SeatReservationValidator();

    @Test
    void acceptsTypicalQuantity() {
        assertEquals(4, validator.validateSeats(4));
    }

    @ParameterizedTest
    @ValueSource(ints = {1, 10})
    void acceptsBothInclusiveBoundaries(int seats) {
        assertEquals(seats, validator.validateSeats(seats));
    }

    @ParameterizedTest
    @ValueSource(ints = {0, 11, -1, 20})
    void rejectsQuantitiesOutsideAllowedRange(int seats) {
        assertThrows(
            IllegalArgumentException.class,
            () -> validator.validateSeats(seats)
        );
    }

    @Test
    void rejectsMissingQuantity() {
        assertThrows(
            IllegalArgumentException.class,
            () -> validator.validateSeats(null)
        );
    }
}
~~~

In the Red step, run the tests and confirm they fail because the method is not yet implemented or behavior is incorrect. If the tests fail to compile or are not discovered by the test runner, that is a setup issue to fix first; it does not yet count as evidence for the expected behavior.

### Writing Just Enough Code to Reach Green

A simple implementation meeting the described contract:

~~~java
final class SeatReservationValidator {
    int validateSeats(Integer seats) {
        if (seats == null) {
            throw new IllegalArgumentException("seat quantity is required");
        }

        if (seats < 1 || seats > 10) {
            throw new IllegalArgumentException(
                "seat quantity must be between 1 and 10"
            );
        }

        return seats;
    }
}
~~~

Rerun the tests. The normal case, both valid boundaries, and the invalid inputs must all yield the expected outcomes. After reaching Green, you can refactor variable names, error messages, or extract constants if it improves clarity. Rerun the test suite after each structural change to confirm behavior has not changed.

This example highlights an important point: selecting test data via partitions and boundaries tests both acceptance and rejection conditions. If you only test quantity 4, a buggy implementation that accepts every positive number could still pass the test.

## Testing Multiple Conditions Together

In real systems, a behavior may depend on multiple inputs. For example, seat count, ticket type, and account status together determine reservation eligibility. In such cases, identify each condition and combine values capable of changing the outcome.

A decision table is helpful when multiple conditions interact. For instance, a feature only allows booking when the quantity is valid and the account is active:

| Valid quantity | Active account | Outcome |
|---|---|---|
| Yes | Yes | Allow booking |
| Yes | No | Reject |
| No | Yes | Reject |
| No | No | Reject |

The table helps avoid missing important combinations and clarifies rule order or priority. If there are too many conditions, pick representative combinations or use pairwise techniques to reduce case count, while ensuring high-risk combinations per business requirements are still tested.

Do not multiply every value of every input into a massive dataset. First determine which conditions are independent and which interact, then select combinations that distinguish right behavior from wrong behavior.

## Common Mistakes When Classifying Data

- **Testing only normal data:** the common flow passes while bugs lurk at limits or null values.
- **Confusing valid boundaries with bad data:** if limits are inclusive, values right at the limits must be accepted.
- **Testing only one side of a boundary:** checking the lower limit while forgetting the upper limit can miss wrong conditions.
- **Using too many similar values:** multiple examples in the same partition add little information if they share identical behavior and have no specific risk reason.
- **Not defining responses for invalid inputs:** tests are unclear about whether an exception, validation error, or specific return value is expected.
- **Testing implementation details instead of behavior:** tests should verify observable contracts so they stay useful when code structure changes.

When a test fails, identify which partition and boundary condition the data belongs to. Compare actual results with requirements before editing assertions. If requirements are ambiguous, clarify the rule rather than adjusting tests to match current behavior.

## Review Checklist Before Finishing

Before considering a behavior fully tested, check:

- At least one normal case represents the main flow.
- Limits are identified and both endpoints are checked when there is a range.
- Values just outside the limits are tested.
- `null`, missing data, malformed formats, or invalid states are considered if the input type allows them.
- Specific responses are defined for each kind of invalid input.
- Combinations of conditions are tested when multiple inputs interact.
- Tests have behavior-describing names, are independent, and are repeatable.
- The test suite passes after implementation and after refactoring.

Classifying normal cases, edge cases, and invalid inputs builds a purposeful test list. Combining equivalence partitioning with boundary value analysis lets developers pick fewer examples while still probing error-prone spots. In TDD, each example becomes a small Red–Green–Refactor step, making requirements clearer and keeping system behavior stable as code continues to change.
