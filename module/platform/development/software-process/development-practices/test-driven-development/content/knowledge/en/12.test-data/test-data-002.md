# Applying Equivalence Partitioning and Boundary Value Analysis to the Test List

When testing a feature, the number of possible inputs can be huge. Trying every value is time-consuming and still prone to missing error-prone spots. Equivalence partitioning and boundary value analysis help select a smaller, purposeful dataset: each case represents a group of inputs with the same behavior, while values right next to boundaries catch bugs such as mistakenly using `>` instead of `>=`.

These two techniques complement each other. Equivalence partitioning answers the question "which groups of inputs need to be tested?", while boundary value analysis answers "where in those groups are bugs most likely to appear?". When combined, the test list can cover valid data, invalid data, and critical boundaries without enumerating every possible value.

## 1. What Is Equivalence Partitioning?

Equivalence Partitioning divides the input domain into groups such that values within the same group are expected to be processed according to the same rule. Instead of testing every individual value, the tester chooses one or a few representative values for each group.

For example, a system accepts discount percentages from 0 to 100, inclusive of both endpoints. The input can be divided into three partitions:

| Partition | Value range | Expected outcome |
|---|---|---|
| Invalid below | Less than 0 | Reject |
| Valid | From 0 to 100 | Accept |
| Invalid above | Greater than 100 | Reject |

If the function accepts `Integer`, the `null` value may be a separate partition because it does not belong to the numeric domain and may have its own handling rule. If the input is a string, an empty string, a whitespace-only string, and a string that cannot be parsed as a number may also belong to different partitions, depending on the feature's contract.

A good equivalence partition must be based on business rules or the input contract. Do not split partitions merely because values look different. Conversely, if two groups have different outcomes, error messages, or side effects, do not merge them into a single partition.

## 2. What Is Boundary Value Analysis?

Boundary Value Analysis focuses on values lying at the boundary between two partitions. Bugs often occur there because comparison operators are written incorrectly, limits are miscalculated, or measurement units are inconsistent.

For a valid integer range from `0` to `100`, notable boundary points include:

- Immediately below the lower boundary: `-1`.
- At the lower boundary: `0`.
- Immediately above the lower boundary: `1`.
- Immediately below the upper boundary: `99`.
- At the upper boundary: `100`.
- Immediately above the upper boundary: `101`.

This is the three-value approach around each boundary: `b - 1`, `b`, `b + 1` for an integer domain. For continuous domains, you must determine the precision and the smallest meaningful unit. For example, if money is stored in whole dong, the next unit is one dong; if decimals are used, determine business precision and rounding rules before choosing near-boundary values.

Some references use two-value boundary analysis (the value at the boundary and the value immediately inside the valid domain), or three-value analysis (adding the value immediately outside). For critical conditions, especially invalid inputs, the three-value set usually helps verify both sides of the boundary clearly.

## 3. Process for Building a Test List

You can apply the following process to a parameter or a business rule:

1. **Read the input contract.** Note the data type, valid domain, inclusive or exclusive limits, default values, and handling of missing data.
2. **List the rules that change behavior.** For instance, the discount percentage must be within the allowed range; the promo code must still be valid; the account must be in an active state.
3. **Divide into equivalence partitions.** Create the valid partition and each invalid partition with distinct handling. Separate `null`, empty, or malformed inputs when they have different meanings.
4. **Choose representative values.** Pick a value in the middle of each partition to confirm the general behavior of that partition.
5. **Add boundary values.** For each limit, select values immediately below, at, and immediately above the boundary if the data domain permits.
6. **Consider interactions between conditions.** If the outcome depends simultaneously on multiple parameters, identify important combinations or use a decision table to avoid missing interactions.
7. **Remove duplicates and state expectations clearly.** Each test case needs to specify input, preconditions, expected outcome, and why that case is in the list.

Not every partition needs multiple representative values. The goal is to test distinct behaviors and risky boundaries, not to create as many test cases as possible.

## 4. Example: Validating Discount Percentage from 0 to 100

Suppose the rule is that the system accepts only integer discount percentages from 0 to 100, inclusive of 0 and 100. A `null` input is also rejected.

### Identifying Partitions and Boundaries

| ID | Partition or position | Value | Expectation | Reason for selection |
|---|---|---:|---|---|
| P01 | Outside lower boundary | -1 | Reject | Representative of the less-than-0 partition |
| P02 | At lower boundary | 0 | Accept | Verifies the lower boundary is inclusive |
| P03 | Inside valid partition, near lower boundary | 1 | Accept | Verifies the value immediately following 0 |
| P04 | Representative inside valid partition | 50 | Accept | Verifies a typical value |
| P05 | Inside valid partition, near upper boundary | 99 | Accept | Verifies the value immediately preceding 100 |
| P06 | At upper boundary | 100 | Accept | Verifies the upper boundary is inclusive |
| P07 | Outside upper boundary | 101 | Reject | Representative of the greater-than-100 partition |
| P08 | Missing value | `null` | Reject | Checks the no-value input partition |

P02 and P06 are cases likely to catch bugs where an exclusive condition mistakenly drops the endpoints. P01 and P07 test the two invalid partitions. P03, P04, and P05 show that the valid domain works both near the boundaries and in the interior.

### Expressing in JUnit 5

`@ParameterizedTest` lets you run the same behavior with multiple datasets. Each row in `@CsvSource` corresponds to one case in the test list:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.api.Test;

final class DiscountPolicy {
    boolean accepts(Integer percentage) {
        return percentage != null
                && percentage >= 0
                && percentage <= 100;
    }
}

class DiscountPolicyTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @ParameterizedTest(name = "percentage {0} is accepted: {1}")
    @CsvSource({
            "-1, false",
            "0, true",
            "1, true",
            "50, true",
            "99, true",
            "100, true",
            "101, false"
    })
    void acceptsOnlyPercentagesInsideTheInclusiveRange(
            Integer percentage,
            boolean expected) {
        assertEquals(expected, policy.accepts(percentage));
    }

    @Test
    void rejectsMissingPercentage() {
        assertFalse(policy.accepts(null));
    }
}
```

The data rows correspond directly to P01–P07 in the list; the separate test for `null` corresponds to P08. When working with TDD, you can add a new data row or case, observe the test fail because the behavior is not yet supported, implement the minimal change, and rerun the entire test group.

You can replace `@CsvSource` with `@MethodSource` when you need to build complex objects or describe cases with multiple data fields.

## 5. Applying to Other Data Types

### String Length

Suppose a display name must have between 2 and 30 characters. Partitions may include strings shorter than 2, strings from 2 to 30 characters long, and strings longer than 30. Boundary points to test are lengths `1`, `2`, `3`, `29`, `30`, `31`. You must clarify whether the system counts Unicode characters by code point, UTF-16 units, or bytes; an accented character or emoji can occupy multiple units depending on the implementation.

### List of Elements

If a requirement allows a list of 1 to 10 elements, the partitions are an empty list, a list with 1 to 10 elements, and a list with more than 10 elements. Notable boundary values are sizes `0`, `1`, `2`, `9`, `10`, `11`. Beyond size, if ordering, duplicate elements, or `null` elements affect behavior, create separate partitions for those conditions.

### Dates

If a program accepts booking dates from a start date to an end date, check the day before the start date, the exact start date, the day immediately after, the day immediately before the end date, the exact end date, and the day after the end date. You must define the time zone, start/end times of day, and whether the rule includes both endpoints.

### Enums and States

For a status field, each group of statuses with the same behavior can form a partition. For example, `PENDING` and `PROCESSING` statuses may allow cancellation, whereas `COMPLETED` and `CANCELLED` do not. Group by actual rules, then pick a representative for each group. If individual statuses have different transitions, split the partitions or use a more specific state transition table.

## 6. When There Are Multiple Parameters: Avoiding Combinatorial Explosion

A feature may depend on multiple inputs such as customer type, account status, and order value. If each input has three partitions, testing every combination yields (3^3 = 27) cases; with more parameters, the count grows rapidly.

Start by testing each rule independently: every partition of each parameter needs a representative. Then add business-meaningful combinations, such as a locked account even when the order qualifies, or a priority customer with a dedicated limit. If the outcome depends on multiple conditions combined, a decision table helps list combinations and expected outcomes systematically. Pairwise testing can reduce combinations when the goal is to cover every pair of values, though it does not replace known critical combinations or safety rules.

For example, if a discount policy requires both an active account and a percentage within the valid range, test at least one case with a valid percentage on an active account, and one case with a valid percentage on a locked account. Do not test each condition in isolation and assume their integration is guaranteed to work.

## 7. Writing a Reviewable Test List

A test list can be recorded in a table or in the data source of a parameterized test. Either way, each case should include:

- **Case ID:** a stable identifier for discussion and cross-referencing.
- **Covered partition or boundary:** explains why this case is needed.
- **Preconditions:** account status, existing data, or relevant configuration.
- **Input:** concrete values passed in.
- **Expected outcome:** return value, error, or observable effect.
- **Priority:** high priority for critical business boundaries, payment flows, access permissions, and data-loss risks.

During review, check whether each partition has at least one representative case, whether each critical boundary is tested on both sides, and whether special input partitions like `null`, empty, or malformed are included. Remove duplicate cases if they verify the exact same behavior without adding new risk coverage.

## 8. Limitations to Remember

- Equivalence partitioning relies on understanding the requirements. If you misunderstand the rule, the partitioning will also be wrong; clarify requirements before finalizing representative data.
- A single representative value does not prove every value in the partition is correct. Combine with other tests, logic reviews, and property-based testing where appropriate.
- Boundary values are not just minimum and maximum numbers. Boundaries can be date rollovers, item counts, string lengths, permission limits, or expiration timestamps.
- For floating-point numbers, date/times, and Unicode strings, establish precision, time zones, and measurement methods before picking "immediately adjacent" boundary values.
- Data testing does not replace integration testing. A unit test suite can confirm partitioning rules, but you still need to verify that data is read, transformed, and persisted accurately across system boundaries.

## 9. Connecting to the Red–Green–Refactor Cycle

In TDD, the list of equivalence partitions and boundary values helps choose the next behavior to specify. Pick a meaningful case, write the test first, and confirm it fails for the right reason. Then write minimal code for the test to pass. Once related tests are green, refactor both production code and test data structure for readability, then rerun the whole group.

You do not have to write every test case for a feature all at once before implementing. You can build an initial list to see the scope, then execute small slices via Red–Green–Refactor. When requirements change, update partitions, boundaries, and expected outcomes; the test list must reflect the current contract.

A good test list is not the longest one. It is a list where every case has a clear reason, distinct behavioral partitions are represented, important boundaries are verified, and readers can understand why the system must produce that result.
