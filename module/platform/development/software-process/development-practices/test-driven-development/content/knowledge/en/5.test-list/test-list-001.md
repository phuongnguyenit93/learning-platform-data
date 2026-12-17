# Listing Behavioral Variants Before Starting the TDD Cycle

Before writing the first test in Test-Driven Development (TDD), a developer needs to understand which behavior must be protected and which conditions can cause that behavior to change. A requirement often contains multiple conditions: valid inputs, boundary values, current state, dependency outcomes, and possible errors. If you only pick one happy-path example and start writing code, important cases are very easy to miss.

A test list is an intentional enumeration of behavioral variants that need to be verified. It helps turn requirements into concrete examples, choose an implementation order, and track which parts have already been tested. It is a living planning tool alongside the TDD process: after each Red–Green–Refactor cycle, the team can add, merge, or adjust cases as their understanding of the requirement becomes clearer.

## 1. What Questions Does a Test List Answer?

A good test list describes what a user or caller can observe when input conditions change. Each item should specify:

- **Initial condition:** the data, state, or context of the action.
- **Action:** the operation or call being performed.
- **Expected outcome:** the return value, post-action state, or observable effect.
- **Reason to test:** the rule, risk, or failure that could occur.

For example, the statement "confirming a reservation works properly" is too broad. It can be made concrete as: "when a reservation is in the pending state, all requested seats are available, and payment is approved, the reservation transitions to the confirmed state." This item specifies the initial state, conditions, action, and outcome.

A test list is not a list of method names to write, nor is it a mirror of the current class structure. Describe behavior through the observable contract so that the design can change while preserving the meaning of the tests.

## 2. Start from Rules and Behavioral Boundaries

Before listing cases, express the requirement as small rules. A rule should be clear enough to be written as one or a few independent tests.

Example requirement:

> A customer can confirm a reservation when the reservation is valid, all requested seats are available, and payment is approved. The system must not hold a partial set of seats if one seat in the request is no longer available.

This can be broken down into rules:

1. Only a reservation in the pending state can be confirmed.
2. The seat list must have a valid count and contain no duplicate seat IDs.
3. All seats must be available for the request to be accepted.
4. Seat holding must be atomic: either hold all seats, or hold none.
5. When payment is approved, the reservation transitions to the confirmed state.
6. When payment is declined, no partially held seats are left behind.

These rules help define the scope of the test list. If the requirement does not specify what happens when the payment gateway times out, the team needs to record that as a question to be decided rather than guessing an outcome on their own.

## 3. Finding Variants Using Systematic Techniques

You should not rely solely on memory to come up with test cases. The following techniques help uncover situations that are commonly missed.

### Equivalence Partitioning

Equivalence partitioning divides inputs into groups whose values are expected to behave similarly. Instead of testing every value, pick one or a few meaningful representatives for each group.

With an allowed seat count from 1 to 4, the inputs can be partitioned into:

| Input Group | Representative Example | Expected Behavior |
|---|---:|---|
| Valid within the allowed range | 2 | Accept if other conditions are satisfied |
| Below the minimum | 0 | Reject the request |
| Above the maximum | 5 | Reject the request |
| Missing value or invalid structure | `null` if the API accepts it | Return a validation error according to the contract |

A good equivalence class represents the same rule. If two groups can lead to different outcomes, separate them. For instance, an empty list and a list with duplicate seat IDs are both invalid, but they may require different error messages if the contract specifies so.

### Boundary Value Analysis

Defects often cluster at the start point, the end point, and just outside the limits. For a count range of 1 to 4, the values to examine are 0, 1, 4, and 5. The values 1 and 4 test the valid endpoints; 0 and 5 test immediately outside the allowed range.

If a rule has multiple limits, test each boundary separately. For example, when the minimum discount is 0 and the maximum is 100, you need to check 0, 100, a valid value in between, -1, and 101. For time, examine the moment immediately before, exactly at, and immediately after the deadline.

Not every data type has a numeric order. For strings, boundaries can be the maximum length, an empty string, whitespace, or a format immediately before/after a valid pattern. For dates, they can be the last day of a month, leap years, or time zone transitions.

### Decision Tables

A decision table is useful when the outcome depends on a combination of multiple conditions. Each column represents a combination of conditions; each row represents a condition or an outcome.

Simplified example for confirming a reservation:

| Condition / Outcome | Case A | Case B | Case C | Case D |
|---|---:|---:|---:|---:|
| Reservation is pending | Yes | Yes | Yes | No |
| All seats are available | Yes | No | Yes | Yes |
| Payment is approved | Yes | Yes | No | Yes |
| Outcome | Confirm | Reject, do not hold seats | Do not confirm, release temporary hold | Reject due to state |

This table assumes the system has a temporary seat-hold step before completing payment. If the design or business contract defines a different workflow, update the expected outcomes before writing tests. The purpose of the table is to surface condition combinations and unresolved questions.

### States and State Transitions

For an object with a lifecycle, list the current states and permitted actions. Do not only test a successful state; you must define the behavior when an operation arrives at the wrong time.

| Current State | Action | Outcome to Verify |
|---|---|---|
| `PENDING` | Confirm with all valid conditions | Transition to `CONFIRMED` |
| `PENDING` | Confirm when seats are no longer available | Do not confirm and do not partially hold seats |
| `PENDING` | Payment is declined | Do not confirm; handle seat hold according to the agreed rule |
| `CONFIRMED` | Resend confirmation request | Define idempotent/repeat behavior, do not charge or hold seats a second time |
| `CANCELLED` | Confirm | Reject because the state is not allowed |

If the system has many states, you can draw a state transition diagram and create tests for each important transition. You should test valid actions, forbidden actions, and repeated operations.

### Dependencies, Failures, and Side Effects

A behavior may depend on a database, external service, clock, or queue. Consider variants such as:

- A dependency returns success, rejection, or invalid data.
- A dependency throws an exception, loses connection, or times out.
- Data does not exist, has been modified, or is no longer consistent.
- A request is resent after the client does not receive a response.
- The system performs unwanted side effects, such as charging twice or holding seats partially.

Not every unit test needs to simulate every network failure. Choose the failures that fall within the contract of the component under test; real connection boundaries can be verified with integration tests.

## 4. Complete Example: Building a Test List for a Reservation Confirmation Service

Suppose the team agrees on the following business contract for this example:

- A reservation can only be confirmed when it is in the `PENDING` state.
- A request contains from 1 to 4 distinct seat IDs.
- All seats must be available; if one seat is missing, no seats are held.
- When payment is approved, the reservation transitions to `CONFIRMED`.
- When payment is declined, the reservation remains `PENDING` and any temporarily held seats must be released.
- Resending a request for a reservation that is already `CONFIRMED` must not charge or hold seats again.

These are hypothetical rules to illustrate how to build a list. In a real project, confirm the conditions and outcomes against the specification or with the business owner.

### Initial Variant List

| ID | Priority | Condition / Action | Expected Outcome | Risk Group |
|---|---|---|---|---|
| R01 | P0 | `PENDING` reservation, one available seat, payment approved | `CONFIRMED`, seat is held | Main flow |
| R02 | P0 | `PENDING` reservation, multiple available seats, payment approved | All seats are held and reservation is confirmed | Multiple items |
| R03 | P0 | Empty seat list | Reject input, do not call dependencies | Boundary input |
| R04 | P0 | Seat count exceeds maximum | Reject input, do not hold seats | Boundary input |
| R05 | P0 | List contains duplicate seat IDs | Reject request, do not hold seats | Duplicate data |
| R06 | P0 | One seat in the list is unavailable | Do not hold any seats | Atomicity |
| R07 | P0 | Payment declined after temporary seat hold | Reservation remains `PENDING`, release all temporary holds | Dependency rejection |
| R08 | P0 | Reservation is in `CANCELLED` state | Reject, do not call payment | State transition |
| R09 | P1 | Resend request for a `CONFIRMED` reservation | Return confirmed state, do not charge or hold seats again | Idempotency |
| R10 | P1 | Seat inventory or payment gateway times out | Handle according to the agreed timeout/retry policy | Dependency failure |
| R11 | P1 | Two concurrent requests select the same seat | At most one request succeeds | Concurrency contention |
| R12 | P2 | List at the valid minimum and maximum limits | Both endpoints are handled properly | Boundary values |

Priority P0 is reserved for core behavior and errors that can cause invalid state or financial impact. P1 covers resilience and resource contention; P2 can be used for lower-risk variants or additional checks. Priority levels should be based on actual impact, likelihood, and defect cost, not a rigid rule for every project.

R10 explicitly states "according to the agreed policy" because the team has not yet decided whether a timeout should hold or release seats, whether to retry automatically, and whether the client may resend the same request ID. Before turning this item into a test, clarify those decisions. A test with a vague expected outcome cannot guide implementation.

### Grouping the Test List by Rule

Once the initial list is ready, the team can group related cases for easier tracking:

- **Happy path:** R01, R02.
- **Data validation:** R03, R04, R05, R12.
- **Inventory and atomicity:** R06, R11.
- **Payment and dependency failures:** R07, R10.
- **State and repeated requests:** R08, R09.

Grouping helps reveal missing areas of behavior. For example, if the list has many input validation tests but no state tests, the team needs to review the object's lifecycle.

## 5. Choosing an Execution Order Instead of Writing Everything at Once

A test list may contain more cases than need to be implemented immediately. TDD works best when each iteration has a small scope and fast feedback.

One practical way to choose the order:

1. Start with a minimal happy-path flow to establish the basic contract.
2. Add important rejection conditions, especially cases that must not cause side effects.
3. Verify boundary values and different equivalence classes.
4. Add state transitions, repeated requests, and dependency failures based on risk.
5. Add integration or concurrency tests when behavior depends on boundaries between components.

For each selected item, write a test that fails for the right reason, implement the minimal code to make the test pass, and then refactor. Mark an item as tested once there is a reliable automated test; a test passing once is not enough if it depends on unstable data or execution order.

## 6. Turning Variants into JUnit 5 Tests

Cases that share the same structure and differ only in data can use `@ParameterizedTest`. For example, checking the seat count limit:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class SeatCountValidatorTest {
    private final SeatCountValidator validator = new SeatCountValidator();

    @ParameterizedTest
    @CsvSource({
        "1, true",
        "2, true",
        "4, true",
        "0, false",
        "5, false"
    })
    void validatesSeatCount(int count, boolean expected) {
        assertEquals(expected, validator.isValid(count));
    }
}
```

`SeatCountValidator` is an illustrative component. The data list in `@CsvSource` corresponds to representatives of the valid and invalid ranges. Each row still appears as a separate test case in the JUnit report.

Do not merge cases with different meanings into one large test just to reduce the number of methods. A test should have a single, easy-to-understand reason to fail. `@ParameterizedTest` fits when cases share the same assertion structure; different state transitions or side effects should have separate tests to express their intent.

For tests with multiple conditions, you can use `@Nested` to group by rule:

```java
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;

class ReservationServiceTest {
    @Nested
    class WhenReservationIsPending {
        @Test
        void confirmsWhenSeatsAreAvailableAndPaymentIsApproved() {
            // Arrange, Act, Assert
        }

        @Test
        void doesNotPartiallyHoldSeatsWhenOneSeatIsUnavailable() {
            // Arrange, Act, Assert
        }
    }

    @Nested
    class WhenReservationIsCancelled {
        @Test
        void rejectsConfirmation() {
            // Arrange, Act, Assert
        }
    }
}
```

The bodies are omitted because this is an example of organizing a test list into JUnit groups, not a complete implementation. In real tests, prepare explicit fixtures, invoke the action, and verify both the outcome and related effects.

## 7. Verifying Both Outcomes and Side Effects

A test can assert the right return value yet still miss a critical bug. For behavior with dependencies, specify both permitted effects and forbidden effects.

For example, when the seat count is invalid:

- The result must report a validation error according to the contract.
- The seat-holding service must not be called.
- The payment gateway must not be called.
- The reservation state must remain unchanged.

With test doubles, you can verify that dependencies are not invoked in early-exit scenarios. When payment is declined, you can verify that the release-hold request was sent exactly once. These assertions should only be added when the interaction is part of the contract or business risk; avoid checking every internal call because tests will become brittle during refactoring.

## 8. Avoiding Omissions and Overly Large Test Lists

A useful test list needs to balance coverage and maintainability. Some common pitfalls:

- **Listing only happy paths:** easy to miss bad inputs, invalid states, and dependency failures.
- **Listing every possible combination:** the number of cases grows rapidly when multiple conditions combine. Use decision tables, equivalence partitioning, and risk-based prioritization.
- **Duplicating the same rule:** multiple tests with different data that do not verify any new behavior make the test suite slow and hard to maintain.
- **Tying tests to implementation details:** describing internal method calls instead of observable outcomes.
- **Unclear expected outcomes:** statements like "handle appropriately" or "no error" are not specific enough to write assertions.
- **Failing to update the list:** requirements change, yet the test list still reflects old rules.
- **Ignoring side effects:** checking only the returned status while forgetting data, transactions, notifications, or payments that may have been created.

When the number of combinations is large, prioritize combinations that can change a business decision. Pairwise testing can reduce the number of data sets needed when the risk lies mainly in pairwise interactions between conditions; it does not replace tests for known special combinations or critical safety rules.

## 9. Maintaining the Test List Throughout TDD

A test list does not need to be treated as a frozen document before coding begins. When a test fails because an unclear requirement is discovered, update the rules and the list. When a new test fully covers an older case, you can merge or remove the duplicate item. When a regression bug is found, add an item describing the reproduction condition and keep the corresponding automated test.

A simple way to track progress is to use a status for each item:

| Status | Meaning |
|---|---|
| `TODO` | Identified but not yet tested |
| `CLARIFY` | Rule or expected outcome needs clarification |
| `TESTED` | Automated test exists and has been verified to run properly |
| `DEFERRED` | Postponed with a recorded reason |

This status can be managed in issues, design documents, or team notes. There is no need to add a separate tracking system if test names and JUnit reports already give the team clear visibility into progress.

## 10. A Test List Template for a New Requirement

Before the first TDD cycle, create a small table like the following and include only the columns that are genuinely useful:

| ID | Rule / Variant | Initial Condition | Expected Outcome | Priority | Status |
|---|---|---|---|---|---|
| T01 | Happy path | Valid data | Behavior completes properly | P0 | TODO |
| T02 | Low boundary value | At or below limit | Matches contract | P0 | TODO |
| T03 | High boundary value | At or above limit | Matches contract | P0 | TODO |
| T04 | Invalid state | Object does not allow operation | Reject, no side effects | P0 | TODO |
| T05 | Dependency failure | External service rejects or errors | Handle per defined policy | P1 | CLARIFY |
| T06 | Repeated request | Same action resent | Do not create duplicate effects | P1 | TODO |

This is a starter template, not a mandatory checklist to apply verbatim to every feature. Remove irrelevant rows and add variants specific to the business domain.

Before writing the first test, the team should be able to answer three questions: which behavior is core, which conditions can change the outcome, and which observable results prove each rule is satisfied. Once those answers are turned into a clear, prioritized test list, TDD can begin with a small case, get fast feedback, and expand test scope through each Red–Green–Refactor cycle.
