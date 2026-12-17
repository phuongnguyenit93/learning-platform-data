# Ordering Cases to Incrementally Eliminate Wrong Assumptions

In the **Test List** chapter of the **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT** module, a test list helps turn what the team believes to be true into verifiable examples. When practicing Test-Driven Development (TDD), the order of test cases determines which assumptions are tested first, what feedback is received early, and which risks are clarified before the code grows further.

A good list does not just record scenarios to check. It also surfaces what the team is uncertain about, why the next case is chosen, and what was learned after each Red–Green–Refactor cycle. The list changes based on evidence: when a test exposes a wrong assumption, update the understanding of the requirement, add the necessary cases, and reorder them.

## Treat Each Test Case as a Question

A useful test case asks a concrete question about system behavior. For example: "When enough seats are available and a customer requests to reserve one seat, does the system create a confirmation and reduce the remaining seats by exactly one?"

This question is clearer than a vague item like "test reservation." It specifies the input condition, the action, and the observable outcome. When the test fails, the developer can pinpoint which assumption was wrong.

An assumption often arises when a requirement is not explicitly stated or the team is inferring how the system works. For instance:

- A reservation request must include at least one seat.
- Each request can reserve at most four seats.
- The system confirms only when remaining seats are sufficient to fulfill the request.
- When a reservation fails, remaining seats are unchanged.
- A confirmation email is sent only after the reservation succeeds.

Distinguish between what is confirmed in the requirement and what is still speculation. If the maximum seat limit has not been confirmed by the responsible stakeholder, record it as a question to clarify rather than turning it into a default rule in the code.

## Building the List from Requirements and Uncertainties

Before ordering cases, read the requirement and describe behaviors in user or business language. For each behavior, identify:

1. **Preconditions:** data, state, or dependencies required before the action.
2. **Action:** the operation performed by the user or caller.
3. **Observable outcome:** return value, persisted state, returned error, or meaningful external interaction.
4. **Assumption to verify:** what the team is uncertain about regarding rules or integration.
5. **Risk if wrong:** consequences and scope of impact if that assumption turns out to be false.

For example, a reservation service might be described as: a customer chooses the number of seats; the system validates the request and remaining seats; if valid, the system creates a reservation and sends a confirmation. From that description, the team can draft an initial list:

| Assumption or Question | Proposed Test Case | Risk if Misunderstood |
|---|---|---|
| Requesting one seat is valid when seats are available | Reserve one seat when seats are available | Basic flow does not work |
| There is a limit on seats per request | Reserve the exact maximum allowed | Wrongly accepting or rejecting at the limit |
| Quantity must be greater than 0 | Try 0 and negative quantities | Invalid data enters the system |
| Enough seats must remain to confirm | Request more than remaining seats | Overbooking beyond capacity |
| Failure does not alter inventory | Check seat count after a rejected request | Data loss or incorrect seat holding |
| Confirmation is sent only after successful booking | Check email sending on both success and failure paths | Customer receives false notification |

This list is a map of questions, not an immutable execution order. As understanding deepens, an assumption may be confirmed, refuted, or need to be split into smaller rules.

## Choosing Order Based on Learning Value

There is no single fixed order that fits every project. Weigh risk level, uncertainty, business value, and the cost of getting feedback. A test case should be prioritized when its outcome could significantly alter the design or subsequent decisions.

A practical ordering approach is:

### 1. Start with a Small but Meaningful Happy Path

Pick the most fundamental behavior to verify the system can execute one complete slice. For the reservation service, that is reserving one seat when sufficient seats are available and receiving a successful result.

This case establishes the primary contract and helps build the test harness. Keep the scope small: there is no need to simultaneously test email sending, payments, concurrency, and every kind of bad input.

### 2. Test High-Risk or Ambiguous Assumptions

After the basic flow, prioritize rules that would cause severe consequences or force design changes if misunderstood. For example, if overbooking could cause substantial damage, test the "must have enough seats" condition early. If concurrent booking handling is unclear, move that question up in the list and determine the appropriate test type.

Do not let an easy-to-write, low-value case crowd out an important question merely out of convenience. Conversely, if a high-risk test requires complex infrastructure, find a small unit test that can verify the core rule first, then add an integration test to verify the real wiring.

### 3. Add Boundaries and Invalid Inputs

Once the main behavior is clear, check transition points: minimum count, maximum count, immediately outside limits, missing values, and malformed data if the contract allows such forms to appear.

These cases catch off-by-one comparison errors and assumptions about input data. They also clarify whether the system rejects via exceptions, validation errors, or another result.

### 4. Verify Interactions and Side Effects

When individual rules have been tested, examine how they combine. With reservations, a request without enough seats must leave inventory unchanged. A confirmation email is sent only after a successful booking. If payment is involved, define the processing order and recovery behavior when one step fails.

This is often where test doubles are needed to control the data store, mail gateway, or payment service in unit tests. Connections to real systems are verified with appropriate integration tests.

### 5. Verify System-Level Risks

Some assumptions can only be confirmed when multiple components operate together, such as two concurrent requests trying to book the last remaining seats. Add integration or concurrency tests to verify the system does not exceed capacity. Do not try to simulate every system-level issue in unit tests when the behavior under verification resides in database transactions or locking mechanisms.

## An Example of Ordering a Test List Cycle by Cycle

Suppose the initial requirements for the reservation service have been confirmed as follows:

- Each request reserves from 1 to 4 seats.
- The system accepts only if remaining seats are enough to satisfy the request.
- On success, remaining seats decrease by the exact number of seats reserved.
- On failure, remaining seats remain unchanged.
- A confirmation email is sent only after the reservation succeeds.

We can order the cases by necessity and information gained:

| Development Order | Test Case | Expected Outcome | Assumption Checked |
|---:|---|---|---|
| 1 | Reserve one seat when three seats remain | Succeeds, two seats remain | Basic flow updates inventory correctly |
| 2 | Reserve four seats when four seats remain | Succeeds, zero seats remain | Upper limit is accepted |
| 3 | Reserve zero or negative seats | Rejected, inventory unchanged | Lower limit and invalid data |
| 4 | Reserve two seats when only one remains | Rejected, one seat remains | Does not overbook capacity |
| 5 | Reservation fails | No confirmation email sent | No erroneous side effects occur |
| 6 | Reservation succeeds | Exactly one confirmation email sent | Notification emitted after success |
| 7 | Two concurrent requests contend for the last seat | Only one request succeeds | Capacity not exceeded under contention |

This order is an initial choice. If the risk of overbooking is an urgent concern, case 4 can be moved ahead of case 2. If the mail-sending mechanism is the unclear integration piece, create a test with a fake or spy to verify the mail contract early. What matters is being able to explain why a particular case is chosen next.

## Working with the Test List in the Red–Green–Refactor Cycle

A test list is only valuable when used within each iteration. For each selected case:

1. **Pick a question:** take the highest-value case the team can verify next.
2. **Write the test:** express the condition, action, and expected outcome.
3. **Run to see Red:** confirm the test fails because the behavior is not yet implemented or is wrong. If it fails due to compilation or configuration errors, fix those first.
4. **Write minimal code for Green:** add only what is needed to satisfy the new case and keep earlier cases passing.
5. **Refactor:** improve structure while the test suite is green, then rerun.
6. **Update the list:** mark the confirmed case, record refuted assumptions, and add new questions if discovered.

For example, the first case can be written in JUnit 5 as follows:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ReservationServiceTest {
    @Test
    void reservesOneSeatWhenCapacityIsAvailable() {
        InMemorySeatInventory inventory = new InMemorySeatInventory(3);
        ReservationService service = new ReservationService(inventory);

        ReservationResult result = service.reserve(1);

        assertEquals(true, result.isSuccessful());
        assertEquals(2, inventory.availableSeats());
    }
}
~~~

The class names **InMemorySeatInventory**, **ReservationService**, and **ReservationResult** illustrate the components in this example. When starting TDD, a class or method may not exist yet; that creates an intentional Red state if the project is already configured to compile and run tests.

After implementing enough for the test to pass, move to the next case. There is no need to write all the code for all seven cases before running. Each time you add a case, observe whether it exposes a new assumption or requires changing previous understanding.

## Recording Status and Evidence

An easy-to-use test list should show which case is under consideration, which ones have tests, and what the latest result is. A lightweight table like the following can be used:

| Case | Priority | Status | Evidence or Notes |
|---|---|---|---|
| Reserve one seat when seats remain | High | Green | Inventory decreases by exactly one |
| Reserve at the exact maximum limit | High | Not started | Need to confirm limit is inclusive of 4 |
| Reserve quantity of 0 | Medium | Not started | Contract requires rejection |
| Reserve exceeding remaining seats | Very high | In progress | Must leave inventory unchanged |
| Do not send email on failure | High | Not started | Need to observe mail-sending interaction |

Status should reflect actual evidence. "Test written" does not equal "verified"; a test case should only be marked complete once it has run and its result matches the contract. If a test is skipped, cannot run, or depends on an unavailable environment, note that condition instead of marking it green.

The test list can be managed in an issue tracker, task board, team document, or directly in development notes. The tool matters less than keeping the list easy to update, having clear ownership, and linking items to corresponding automated tests.

## Keeping Tests Independent of Development Order

The order in which cases are picked in TDD is the order of development and behavior discovery. It does not mean the test suite must run in that order. Each test should prepare its own data, avoid relying on state created by a previous test, and be able to run standalone.

For example, the "reserve one seat" test should not need a "create event" test to run first to populate data. Create the event or seat inventory right in the test's setup using an appropriate fixture or factory. When tests are independent, tooling can execute them in any order or in parallel with consistent results.

Also avoid putting unrelated internal state into assertions. Verify business outcomes such as remaining seats, reservation status, and confirmation interactions. This keeps tests useful when class structures change.

## When Test Results Change Assumptions

A failing test does not always indicate a bug in the code. It can indicate that:

- A requirement was misunderstood or is missing a rule.
- Test data does not represent the case intended to be checked.
- The expected outcome was written incorrectly.
- The current implementation does not yet satisfy the agreed behavior.
- The environment or test double does not accurately reflect the dependency's contract.

Before changing code or assertions, identify the type of issue. If the requirement is unclear, discuss to finalize the behavior and update the test list. If the rule is clear but the code is wrong, fix the code. If a test double diverges from the real contract, adjust the double and consider adding an integration test.

When an assumption is refuted, check whether other cases rely on it. For example, if the team discovers the actual maximum limit is 6 instead of 4, update boundary cases, valid cases, and related documentation. Do not leave an old case representing a changed rule.

## Common Mistakes When Ordering Cases

- **Writing all cases before starting to run tests:** feedback arrives late and many assumptions can be wrong at once.
- **Picking cases solely because they are easy to write:** the team may delay a major risk without reason.
- **Bundling multiple questions into one test:** when it fails, it is hard to tell which assumption caused the problem.
- **Marking complete before running:** list status no longer reflects evidence.
- **Hardcoding test execution order:** creates dependencies between tests and causes hard-to-reproduce failures.
- **Failing to update the list after learning something new:** the team keeps acting on a refuted assumption.
- **Focusing only on unit tests:** risks in transactions, integration, and concurrency may go undetected.

## Review Checklist Before Selecting the Next Case

Before each TDD cycle, ask yourself:

- Which specific assumption or rule is this case testing?
- Is the outcome observable with clear pass criteria?
- Why should this case be checked right now?
- Are there dependencies that need to be controlled with a fake, stub, or mock?
- If the case fails, can we pinpoint the cause without much guesswork?
- Does the result alter the order or content of the remaining cases?
- Do existing tests remain independent and run reliably?

Ordering test cases is a continuous learning activity. Start with a small meaningful behavior, prioritize high-risk or high-uncertainty assumptions, then expand to boundaries, invalid data, interactions, and integration scenarios. After each Red–Green–Refactor cycle, update the list with observed results. This approach helps the team catch misunderstandings early, keep feedback fast, and evolve the design based on evidence.
