# Practicing Pair TDD and Rotating Between Writing Tests and Implementation

Test-Driven Development (TDD) is typically carried out in short cycles: write a failing test, add the minimal code to make the test pass, and then improve the structure while tests stay green. When two developers go through this cycle together, they can share their understanding of requirements, uncover unclear assumptions, and review the design as they work. **Pair TDD** combines pair programming with Red–Green–Refactor; the two people take turns creating test examples and implementing the behavior.

In the module **Practicing Test-Driven Development with the Red–Green–Refactor Cycle**, pair collaboration skills help the team write meaningful tests, get fast feedback, and change code safely. The goal is not for one person to dictate to the other, but to share ownership of behavior, source code, and design quality. Both people need opportunities to think, ask questions, write tests, implement, and refactor.

## What Is Pair TDD?

Pair programming is a way for two people to work together on one task and share responsibility for the outcome. A common organization has two roles:

- **Driver:** the person directly operating the keyboard, editing code, and running commands.
- **Navigator:** the person keeping track of the goal, thinking about the next case, checking assumptions, and guiding at the conceptual level.

In Pair TDD, these two roles coordinate around each Red–Green–Refactor step. One person can be assigned to propose and write the test while the other implements the minimal code; then they switch roles so the other writes the next test and the first implements. Driver/Navigator describes who is typing and who is observing, while the test-writer/implementer roles describe the type of work in the current cycle. Both divisions can be combined flexibly.

For example, in the first cycle, An writes a test expressing that an order reaching the threshold gets free shipping; Binh implements code to turn the test green. In the next cycle, Binh writes a test for an order below the threshold; An implements the handling logic. When reaching the refactor step, both review the structure together and agree on changes. That way, both participate in defining behavior and building the solution.

## Why Rotate Between Writing Tests and Implementation?

If one person always writes tests and the other always implements, the team can form two separate knowledge silos: the test writer understands examples but little about decisions inside the code; the implementer understands structure but participates little in defining the contract. Rotating helps each person see both sides of a requirement.

Common benefits:

- **Clarifying requirements early:** the test writer must turn descriptive statements into testable inputs and outcomes; the implementer can ask back if an example is still ambiguous.
- **Challenging assumptions:** the implementer may notice a test is checking internal details; the test writer may point out an edge case not yet considered.
- **Sharing knowledge:** both understand how tests are organized, how code processes data, and why a design was chosen.
- **Reducing blind spots:** the implementer does not unilaterally decide all behavior; the test writer does not merely verify what the other already built.
- **Improving maintainability:** two people jointly review naming, responsibility boundaries, test doubles, and assertion clarity.
- **Increasing continuity:** when pairs rotate or a member is away, knowledge of both tests and implementation is already shared more broadly.

Pair TDD does not automatically guarantee bug-free code or higher productivity than solo work. Effectiveness depends on task complexity, how rotation works, focus level, and open communication. For very simple tasks or ones needing independent investigation, working individually followed by review may fit better.

## Preparing Before Starting

An effective Pair TDD session needs a small goal and a ready working environment. Before opening the editor, the two people should agree on:

1. **Behavior to complete:** choose a single rule or a small part of a use case, not an entire large feature in one cycle.
2. **Business examples:** identify input data, expected outcomes, and important edge cases.
3. **Tooling:** ensure the test runner, dependencies, and test commands work; agree on how to run an individual test and the full suite.
4. **Conventions:** agree on test naming, Arrange–Act–Assert structure, code formatting, and how to handle disagreements.
5. **Rotation:** decide the switch point, such as after each Red–Green cycle or after a short number of minutes.

If requirements are unclear, record the questions and clarify them before turning assumptions into contracts. Do not use Pair TDD to mask disagreements by letting one person decide alone. The goal is to share the same understanding of behavior before implementing.

## The Pair TDD Process Following Red–Green–Refactor

### 1. Choose a Small Example Together

The navigator may propose the next case, but both need to understand why it matters. For example, with shipping fees:

- Orders from 500,000 VND and up get free shipping.
- Orders under 500,000 VND incur a 30,000 VND fee.
- Negative order values are invalid.

Pick one case per cycle. Do not write the entire test suite and implementation up front because that removes TDD's step-by-step feedback.

### 2. Write the Test First and Observe Red

The person responsible for the test creates a test describing the behavior, runs it, and confirms it fails because the behavior is not yet implemented. The other person inspects the test name, data, and assertion to verify that the example matches the contract.

A first JUnit 5 test might look like:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class ShippingFeeTest {
    @Test
    void waivesFeeWhenSubtotalReachesFreeShippingThreshold() {
        var calculator = new ShippingFeeCalculator();

        int fee = calculator.calculate(500_000);

        assertEquals(0, fee);
    }
}
```

If the class or method does not exist yet, create the minimal structure for the test to compile, then run the test and confirm it fails because the behavior is missing. Missing JUnit dependencies, misconfigured builds, or undiscovered tests are not valid Red states.

The test writer should explain why they chose the exact 500,000 VND threshold. The implementer might ask whether "reaches the threshold" includes the value equal to the threshold. That question helps confirm the contract before writing logic.

### 3. Implement the Minimal Code for Green

The other person takes the implementation and writes just enough code to make the current test pass:

```java
final class ShippingFeeCalculator {
    int calculate(int subtotal) {
        return subtotal >= 500_000 ? 0 : 30_000;
    }
}
```

After re-running, the test must turn green. The test writer checks whether the implementation satisfies the example properly and whether it introduces unnecessary assumptions. There is no need to build fee configuration, regional strategies, or a promotion system ahead of time when no requirement drives them yet.

### 4. Switch Roles in the Next Cycle

Now the person who just implemented proposes and writes the next test; the previous test writer implements. For example, a test for an order below the threshold:

```java
@Test
void chargesStandardFeeBelowFreeShippingThreshold() {
    var calculator = new ShippingFeeCalculator();

    int fee = calculator.calculate(499_999);

    assertEquals(30_000, fee);
}
```

The implementer may notice that the existing code already satisfies the test without changes. This is still a valuable cycle: run the test to confirm the behavior and continue to a new case. Then switch roles again for a test on invalid data.

### 5. Refactor Together When Warranted

When related tests are green, the two people check together whether the code can be made clearer. They can extract the threshold into a named constant, clarify how money is represented, or separate input validation if rules grow further.

```java
final class ShippingFeeCalculator {
    private static final int FREE_SHIPPING_THRESHOLD = 500_000;
    private static final int STANDARD_FEE = 30_000;

    int calculate(int subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("subtotal must not be negative");
        }
        return subtotal >= FREE_SHIPPING_THRESHOLD ? 0 : STANDARD_FEE;
    }
}
```

If adding a check for negative numbers, write a test for that behavior first in the next cycle or before changing the implementation. After refactoring, re-run all related tests to confirm behavior has not changed. If a behavior change is intentional, it needs its own specification test and agreed requirement.

## Example of a Complete Pair TDD Session

Suppose two people are implementing a shipping fee policy. They can rotate as follows:

| Cycle | Test Writer | Implementer | Behavior | Expected Result |
| --- | --- | --- | --- | --- |
| 1 | An | Binh | Order at exact threshold gets free shipping | `500_000 → 0` |
| 2 | Binh | An | Order just below threshold incurs standard fee | `499_999 → 30_000` |
| 3 | An | Binh | Order just above threshold gets free shipping | `500_001 → 0` |
| 4 | Binh | An | Negative subtotal is rejected | `-1 → IllegalArgumentException` |

After each cycle, both read the failing or passing test together and discuss whether it accurately expresses the policy. After completing the four cases, they can refactor constant names, input validation, or class organization. Neither person needs to keep a fixed test or implementation role; what matters is that each practices both.

A complete test suite might look like:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ShippingFeeCalculatorTest {
    private final ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    @Test
    void waivesFeeAtThreshold() {
        assertEquals(0, calculator.calculate(500_000));
    }

    @Test
    void chargesStandardFeeBelowThreshold() {
        assertEquals(30_000, calculator.calculate(499_999));
    }

    @Test
    void waivesFeeAboveThreshold() {
        assertEquals(0, calculator.calculate(500_001));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> calculator.calculate(-1));
    }
}
```

This is the result after the TDD cycles finish, not a test suite to write all at once before implementing. During the session, each test is added individually, observed Red, made Green, and refactored when appropriate.

## Practical Ways to Rotate Roles

No single rotation schedule fits every pair. You can choose one of the following approaches:

| Rotation Style | How It Works | Strengths | Notes |
| --- | --- | --- | --- |
| Switch after each Red–Green cycle | One writes the test, the other implements; next cycle swaps roles | Balances testing and implementation skills | Needs a brief handoff so the incoming role has context |
| Switch after each new test | The next test writer is not necessarily the previous implementer | Natural for tasks with many independent cases | Watch out so one person doesn't stick to one role |
| Switch on short timeboxes | Set a 5–10 minute interval then swap driver/navigator and work type | Useful when the pair is new to Pair TDD | Do not interrupt mid-critical edit; swap at a safe stopping point |
| Ping-pong TDD | Person A writes a failing test; Person B makes it green; Person B writes the next test; Person A makes it green | Clear rotation and encourages small tests | May not fit overly large changes or work needing upfront exploration |

Ping-pong is a very practical variant of Pair TDD. Each person takes turns presenting a failing example and the other implements the minimal behavior. After a few cycles, both refactor together. This makes role rotation easy to observe and prevents one person from always deciding both tests and code.

## Communicating While Working

Pair TDD works well when both people talk about behavior and evidence, not just dictate commands to each other. Some helpful questions:

- "Which rule is this test describing?"
- "Why is this value an edge case?"
- "If the implementation always returned 0, would this test fail?"
- "Is there a simpler implementation to turn the test green?"
- "Does this assertion check the contract or an internal detail?"
- "Do we need another test before refactoring?"
- "Does this change preserve behavior or intentionally change a requirement?"

The person typing should briefly state their intent when changing code. The observer should call out risks or the next case, while avoiding micromanagement that prevents the driver from thinking. When disagreeing, return to examples, requirements, and test results; if still unresolved, record the question and ask the business decision-maker.

## Using the Navigator Effectively

The navigator does not just sit waiting to catch typos. They can:

- Track the current cycle's goal and remind the pair not to expand scope.
- Think one or two edge cases ahead that might change a branch.
- Check whether the test name, expected value, and assertion express the contract accurately.
- Watch cohesion, dependencies, and signs that a class is taking on too many responsibilities.
- Suggest when to refactor once tests protect the behavior.
- Record unclear questions or decisions needing confirmation.
- Monitor whether the test suite stays fast and stable.

The navigator should give the driver space to solve problems independently. If the driver heads down the wrong path, ask about the assumption or offer a hint, then let them evaluate it. The goal is thinking together, not turning the navigator into the sole controller.

## Maintaining Test Quality in Pair TDD

Both people share responsibility for test quality. Before accepting a test, check:

- Does the test name clearly state the behavior and important condition?
- Does the data represent the rule or a boundary value?
- Did the test fail for the right reason before the implementation was added?
- Can the assertion distinguish a right result from a plausible wrong one?
- Is the test independent of execution order, system time, and external services?
- Does the test check observable behavior rather than private methods or internal structure?
- If using a fake, stub, or mock, does the test double serve the right purpose?

Do not write tests merely to raise coverage. A test can execute many lines without a useful assertion. The test writer should explain what bug the test will catch; the implementer should verify the implementation is not merely satisfying an overly weak assertion.

## Pair TDD with Code That Has Dependencies

When a feature needs a repository, HTTP client, clock, or scheduler, the pair should identify boundaries before creating test doubles. Pass dependencies via constructor or parameters so tests can substitute them.

For example, a pricing service that looks up a discount rate from a policy:

```java
interface DiscountLookup {
    int percentageFor(String customerId);
}

final class PriceService {
    private final DiscountLookup discounts;

    PriceService(DiscountLookup discounts) {
        this.discounts = discounts;
    }

    int amountDue(String customerId, int subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("subtotal must not be negative");
        }
        int percentage = discounts.percentageFor(customerId);
        return subtotal - (subtotal * percentage / 100);
    }
}
```

A stub can provide a deterministic discount percentage:

```java
final class StubDiscountLookup implements DiscountLookup {
    private final int percentage;

    StubDiscountLookup(int percentage) {
        this.percentage = percentage;
    }

    @Override
    public int percentageFor(String customerId) {
        return percentage;
    }
}
```

The two people can rotate writing tests for a customer with no discount, a customer with a 10% discount, and invalid inputs. If they need to verify the service sends the right customer ID to the gateway, they can use a spy or mock, but only when the outgoing data is part of the contract. If they need to test real database queries or HTTP communication, add an integration test at the proper adapter; do not try to cram every check into Pair TDD unit tests.

## In-Person and Remote Pair TDD

### Working in Person

Two people can share one machine with one keyboard, or switch who types on each cycle. Make sure the person not on the keyboard can clearly see the test output, diff, and commands being run. Frequent switching keeps both focused and avoids the feeling that one person owns the code while the other merely watches.

### Working Remotely

Remote Pair TDD needs screen-sharing or collaborative IDE tools, stable audio, and clear status synchronization. Some practices:

- Use a shared session or collaborative code tool where edits are visible in real time.
- State clearly who controls the editor and when control will transfer.
- Share the terminal/test output so both observe Red, Green, and refactor results together.
- Take short breaks; do not expect one person to stare at a screen continuously for long stretches.
- If network or tooling has issues, stop at a safe point, record the state, and resume when both can follow along.
- Record key decisions in commit messages, pull requests, or team docs so others can pick up the work.

If using chat for discussion, keep exchanges brief and tied to specific code or tests. Do not let one person quietly write most changes on a separate branch and just send them for the other to review; at that point the activity has shifted from pair programming to solo work plus review.

## Reviewing and Committing After a Pair TDD Session

At the end of a session, both should inspect the diff together and verify:

- New tests accurately reflect the agreed requirements.
- Each important test was observed failing for the behavior being added.
- The implementation adds only the needed logic without unintended scope expansion.
- Refactoring preserved behavior protected by tests.
- No temporary tests, forgotten assertions, debug logs, or dead code remain.
- Related test suites pass and can be re-run on another machine or CI.
- Open decisions or unresolved questions are recorded for follow-up.

Commits should describe behavioral outcomes, for example "Apply free shipping starting at 500,000 VND threshold." If the team uses small per-cycle commits, each commit should be in an understandable and verifiable state. Do not commit an incomplete red-test state to a shared branch unless the team workflow explicitly permits it.

## Common Mistakes in Pair TDD

### One Person Always Writes Tests, the Other Always Implements

Fixed roles fragment knowledge. Set explicit switch points and check whether both actually write both tests and implementation.

### The Navigator Becomes a Dictator

If the navigator reads out every line to type, the driver loses the chance to think. Discuss goals, assumptions, and risks; let the person typing decide how to express the code.

### Writing Tests That Are Too Large

A test covering multiple rules stretches out the Red–Green cycle and obscures what minimal code means. Split behavior into small examples, each cycle verifying one meaningful change.

### Implementing First and Writing Tests Afterward

If the implementer writes code before a test has run red, the pair may end up only creating tests that confirm the existing implementation. Keep the sequence: test first, observe Red, minimal code, Green.

### Refactoring While Tests Are Still Red

Refactoring before having a green baseline makes it hard to tell behavioral errors from structural ones. Make tests green first, then change structure incrementally and re-run tests.

### Arguing About Style Instead of Behavior

Two people may prefer different variable names or structures. Prioritize the contract, readability, and project conventions. If a choice does not affect behavior or maintainability, avoid prolonged debate.

### Not Giving Each Other Time to Think

Constant chatter or switching roles too frequently can break concentration. Pick a pace suited to the task, give the driver room to try a solution, and pause at natural handoff points.

### Testing Only the Happy Path

The test writer should proactively propose edge cases, errors, and invalid conditions. The implementer should also ask whether any important branch remains untested.

## Handling Disagreements Between the Pair

Not every disagreement must be settled by the more experienced person's opinion. You can use this sequence:

1. Clarify what the two people disagree on: requirement, expected result, design, or style.
2. Find concrete input examples that distinguish the two interpretations.
3. Check documentation or ask the business decision-maker if the requirement is unclear.
4. If it is a technical choice, compare the impact on simplicity, testability, and modifiability.
5. Record the decision when it affects other parts or may need revisiting.

If still undecided, keep scope small, avoid adding abstractions based on assumptions, and seek input from the right teammate. The aim is reasoned progress, not forcing one person to give in.

## A Progression Path for Pair Practice

| Stage | Activity | Sign of Success |
| --- | --- | --- |
| 1. Learn the roles | Practice driver/navigator on a simple function | Both know how to transfer control and discuss goals |
| 2. Pair ping-pong | Alternate who writes a failing test and who implements green code | Both perform both roles comfortably |
| 3. Edge cases | Add thresholds, empty data, and invalid inputs | Tests express rules clearly and assertions are strong enough |
| 4. Joint refactoring | Improve naming, responsibilities, and structure together after green tests | No unintended behavior changes; tests stay green |
| 5. Dependencies | Use stubs/fakes for repositories, gateways, or clocks | Pair knows how to choose test doubles by goal |
| 6. Remote pairing | Share IDE, terminal, and hand off control | Both observe state and test output together |
| 7. Self-evaluation | Review diff and give feedback on collaboration | Concrete improvement points for the next session |

## Checklist for a Pair TDD Session

- Both agree on a small behavior and concrete examples before writing code.
- Tests are written before implementation and observed failing for the right reason.
- Test writer and implementer rotate across cycles.
- The driver has space to think; the navigator asks questions and watches for risks.
- Each cycle adds only the minimal code needed to turn the test green.
- Refactoring happens after tests are green and is re-verified.
- Tests have clear names, meaningful data, and sufficiently strong assertions.
- Dependencies are substituted purposefully; not everything is mocked out of habit.
- Requirement disagreements are clarified via examples or confirmed with the owner.
- At session end, both review the diff, run relevant tests, and record needed decisions.

Pair TDD delivers value when two people co-own behavior and design while rotating between tests and implementation. Small Red–Green–Refactor loops create an evidence-based rhythm of discussion; role rotation prevents knowledge from concentrating in one person. When a pair maintains respectful communication, tests describe the contract accurately, and refactoring is protected by the test suite, the team can develop software with faster feedback and better maintainability.
